"""Poll the QHP monthly bills."""
import logging
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import partial
from zoneinfo import ZoneInfo

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.util import dt as dt_util
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from . import api
from .billing_statistics import BillingStatistics

DOMAIN = "shenzhen_qianhai_power"
_LOGGER = logging.getLogger(__name__)

QUERY_ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError)


def fetch_bills(config, *, include_detail=False):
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
    bills, _, _, arrears = api.query(fields, headers, include_detail=include_detail)
    bills = sorted(bills, key=lambda bill: bill["month"], reverse=True)
    monthly = {}
    for bill in bills:
        month = bill["month"]
        totals = monthly.setdefault(month, {"month": month, "kWh": None, "CNY": None, "penalty": None})
        for key in ("kWh", "CNY", "penalty"):
            value = api.number(bill[key])
            if value is not None:
                totals[key] = str(Decimal(totals[key] or "0") + value)
    return {"bills": list(monthly.values()), **arrears}


class BillCoordinator(DataUpdateCoordinator):
    """Share account polling and submit the monthly energy ledger."""

    def __init__(self, hass, entry):
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN,
            update_interval=timedelta(hours=6), always_update=False,
        )
        self.entry = entry
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.ledger = None
        self.billing_statistics = BillingStatistics(
            hass, DOMAIN, entry.entry_id,
            entry.data["settle_acct_no"], entry.data.get("start_month", ""),
        )

    async def _async_update_data(self):
        try:
            data = await self.hass.async_add_executor_job(
                partial(fetch_bills, dict(self.entry.data), include_detail=True)
            )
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
                    value = bill["kWh"]
                    if value is not None:
                        observed[month] = value
            updated = {**self.ledger, **observed}
            if updated != self.ledger:
                await self.store.async_save({"scope": self.ledger_scope, "months": updated})
                self.ledger = updated
            data["total_kwh"] = sum((Decimal(value) for value in updated.values()), Decimal(0))
            data["billing_statistic_id"] = self.billing_statistics.statistic_id
            data["billing_statistics_status"] = self.billing_statistics.async_submit(updated)
            data["last_refresh"] = dt_util.utcnow()
            return data
        except api.SessionExpired as exc:
            raise ConfigEntryAuthFailed("QHP session expired") from exc
        except (*QUERY_ERRORS, InvalidOperation):
            raise UpdateFailed("Could not retrieve QHP bills") from None
