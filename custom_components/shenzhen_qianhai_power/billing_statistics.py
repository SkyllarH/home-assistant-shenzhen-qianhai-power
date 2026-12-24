"""Publish billed electricity consumption as Recorder long-term statistics."""
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import logging
from zoneinfo import ZoneInfo

from homeassistant.components.recorder.statistics import (
    StatisticMeanType,
    async_add_external_statistics,
)
from homeassistant.const import UnitOfEnergy
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util.unit_conversion import EnergyConverter

_LOGGER = logging.getLogger(__name__)
SHANGHAI = ZoneInfo("Asia/Shanghai")


def monthly_statistics(ledger):
    """Assign each bill's consumption to the first day of its billing month."""
    records = []
    cumulative = Decimal(0)
    for month, value in sorted(ledger.items()):
        try:
            start = datetime.strptime(month + "01", "%Y%m%d").replace(
                hour=12, tzinfo=SHANGHAI
            )
            consumption = Decimal(value)
        except (TypeError, ValueError, InvalidOperation):
            continue
        if not consumption.is_finite() or consumption < 0:
            continue
        previous = float(cumulative)
        # Cover both day and hour views, including the first available month.
        for baseline in (
            start.replace(hour=0) - timedelta(hours=1),
            start - timedelta(hours=1),
        ):
            records.append({"start": baseline, "state": previous, "sum": previous})
        cumulative += consumption
        total = float(cumulative)
        records.append({"start": start, "state": total, "sum": total})
    return records


class BillingStatistics:
    """Submit a stable series for one account and starting month."""

    def __init__(self, hass, domain, entry_id, account, start_month, provider_name):
        self.hass = hass
        account_key = sha256(account.encode()).hexdigest()[:16]
        self.statistic_id = (
            f"{domain}:billing_energy_{entry_id.lower()}_{account_key}"
        )
        name = f"{provider_name} 账期用电量"
        if start_month:
            self.statistic_id += f"_{start_month}"
            name += f"（自 {start_month[:4]}-{start_month[4:]}）"
        self.metadata = {
            "statistic_id": self.statistic_id,
            "source": domain,
            "name": name,
            "unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
            "unit_class": EnergyConverter.UNIT_CLASS,
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
        }
        self.submitted = None

    def async_submit(self, ledger):
        if ledger == self.submitted:
            return "submitted"
        records = monthly_statistics(ledger)
        if not records:
            return "waiting"
        try:
            async_add_external_statistics(self.hass, self.metadata, records)
        except (HomeAssistantError, ValueError):
            _LOGGER.warning("账期用电量统计提交失败，下次刷新时重试")
            return "error"
        self.submitted = dict(ledger)
        return "submitted"
