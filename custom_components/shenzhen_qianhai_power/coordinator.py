"""Poll the QHP monthly bills."""
import logging
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.util import dt as dt_util
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from . import api

DOMAIN = "shenzhen_qianhai_power"
_LOGGER = logging.getLogger(__name__)

QUERY_ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError)


def fetch_bills(config):
    """Fetch the most recent 12 billing months in China Standard Time."""
    today = datetime.now(ZoneInfo("Asia/Shanghai"))
    first = today.year * 12 + today.month - 12
    year, month = divmod(first, 12)
    fields = {
        "payType": "05", "settleAcctNo": config["settle_acct_no"],
        "amtYmFrom": config.get("start_month", f"{year:04d}{month + 1:02d}"), "amtYmTo": today.strftime("%Y%m"),
        "pageNo": "1", "pageNum": "10",
    }
    headers = {
        "Cookie": config["cookie"], "bindingNo": config["binding_no"],
        "User-Agent": api.USER_AGENT, "Origin": f"https://{api.HOST}",
        "Referer": f"https://{api.HOST}/wechat/",
    }
    bills, _, _, arrears = api.query(fields, headers)
    bills = sorted(bills, key=lambda bill: bill["month"], reverse=True)
    return {"bills": bills, **arrears}


class BillCoordinator(DataUpdateCoordinator):
    """Share a single polling operation across the two sensors."""

    def __init__(self, hass, entry):
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN,
            update_interval=timedelta(hours=6), always_update=False,
        )
        self.entry = entry
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.ledger = None

    async def _async_update_data(self):
        try:
            data = await self.hass.async_add_executor_job(fetch_bills, dict(self.entry.data))
            if self.ledger is None:
                stored = await self.store.async_load() or {}
                scope = [self.entry.data["settle_acct_no"], self.entry.data.get("start_month", "")]
                self.ledger = stored.get("months", {}) if stored.get("scope") == scope else {}
                self.ledger_scope = scope
            start = self.entry.data.get("start_month", "")
            observed = {}
            for bill in data["bills"]:
                month = bill["month"]
                if month >= start:
                    value = Decimal(bill["kWh"])
                    if value.is_finite():
                        observed[month] = observed.get(month, Decimal(0)) + value
            updated = {**self.ledger, **{month: str(value) for month, value in observed.items()}}
            if updated != self.ledger:
                await self.store.async_save({"scope": self.ledger_scope, "months": updated})
                self.ledger = updated
            data["total_kwh"] = sum((Decimal(value) for value in updated.values()), Decimal(0))
            data["last_refresh"] = dt_util.utcnow()
            return data
        except api.SessionExpired as exc:
            raise ConfigEntryAuthFailed("QHP session expired") from exc
        except (*QUERY_ERRORS, InvalidOperation):
            raise UpdateFailed("Could not retrieve QHP bills") from None
