"""Latest billed month energy and cost."""
from datetime import date
from decimal import Decimal, InvalidOperation

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfEnergy
from .entity import QhpEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities([
        BillSensor(coordinator, "kWh", SensorDeviceClass.ENERGY, UnitOfEnergy.KILO_WATT_HOUR,
                   translation_key="latest_billed_usage"),
        TotalEnergy(coordinator, entry.entry_id),
        OutstandingAmount(coordinator, entry.entry_id),
        AccountNumber(coordinator),
        LastRefresh(coordinator),
        BillingMonth(coordinator),
        LastMeterReading(coordinator),
        PaymentStatus(coordinator),
        BillSensor(coordinator, "penalty", SensorDeviceClass.MONETARY, "CNY",
                   translation_key="latest_billed_late_fee"),
        BillSensor(coordinator, "CNY", SensorDeviceClass.MONETARY, "CNY",
                   translation_key="latest_billed_cost"),
    ])


class BillSensor(QhpEntity, SensorEntity):
    """One value from the most recent available bill."""

    def __init__(self, coordinator, key, device_class, unit, *, translation_key):
        super().__init__(coordinator, key)
        self._key = key
        self._attr_translation_key = translation_key
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self):
        if not self.coordinator.data["bills"]:
            return None
        try:
            value = Decimal(self.coordinator.data["bills"][0][self._key])
        except (InvalidOperation, KeyError, ValueError, TypeError):
            return None
        return value if value.is_finite() else None

    @property
    def extra_state_attributes(self):
        bills = self.coordinator.data["bills"]
        return {
            "billing_month": bills[0]["month"] if bills else None,
            "monthly_bills": {bill["month"]: bill[self._key] for bill in bills},
        }


class BillingMonth(QhpEntity, SensorEntity):
    _attr_translation_key = "latest_billing_period"
    _attr_icon = "mdi:calendar-month"

    def __init__(self, coordinator):
        super().__init__(coordinator, "billing_month")

    @property
    def native_value(self):
        bills = self.coordinator.data["bills"]
        if bills:
            month = bills[0]["month"]
            return f"{month[:4]}-{month[4:]}"
        return None

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        detail = data.get("billing_detail") or {}
        account = self.coordinator.entry.data["settle_acct_no"]
        total = data.get("total_kwh")
        last_refresh = data.get("last_refresh")
        return {
            "account_summary": {
                "provider": self.coordinator.provider,
                "account_label": f"•••• {account[-4:]}",
                "outstanding": data.get("owe"),
                "owe_flag": data.get("owe_flag"),
                "total_kwh": str(total) if total is not None else None,
                "last_refresh": last_refresh.isoformat() if last_refresh else None,
            },
            "monthly_bills": data["bills"],
            "electricity_categories": detail.get("categories", []),
            "tier_details": detail.get("tiers", []),
            "historical_details": data.get("historical_details", {}),
        }


class LastMeterReading(QhpEntity, SensorEntity):
    _attr_translation_key = "last_meter_reading"
    _attr_device_class = SensorDeviceClass.DATE

    def __init__(self, coordinator):
        super().__init__(coordinator, "last_meter_reading")

    @property
    def native_value(self):
        dates = [row["date"] for row in self.readings if row.get("date")]
        return date.fromisoformat(max(dates)) if dates else None

    @property
    def extra_state_attributes(self):
        return {"meter_readings": self.readings}

    @property
    def readings(self):
        return (self.coordinator.data.get("billing_detail") or {}).get("readings", [])


class TotalEnergy(QhpEntity, SensorEntity):
    _attr_translation_key = "total_energy"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_state_class = SensorStateClass.TOTAL

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, "total_energy")

    @property
    def native_value(self):
        return self.coordinator.data["total_kwh"]


class OutstandingAmount(QhpEntity, SensorEntity):
    _attr_translation_key = "outstanding_amount"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "CNY"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, "outstanding")

    @property
    def native_value(self):
        return self.coordinator.data["owe"]


class AccountNumber(QhpEntity, SensorEntity):
    _attr_translation_key = "account_number"

    def __init__(self, coordinator):
        super().__init__(coordinator, "account_number")
        self._attr_native_value = coordinator.entry.data["settle_acct_no"]

    @property
    def available(self):
        return True

    @property
    def extra_state_attributes(self):
        return {"用户编号说明": "短信中的10位用户编号与结算户号不同"}


class LastRefresh(QhpEntity, SensorEntity):
    _attr_translation_key = "last_refresh"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator):
        super().__init__(coordinator, "last_refresh")

    @property
    def native_value(self):
        return self.coordinator.data["last_refresh"]

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        return {
            "billing_statistic_id": data.get("billing_statistic_id"),
            "billing_statistics_status": data.get("billing_statistics_status"),
        }


class PaymentStatus(QhpEntity, SensorEntity):
    _attr_translation_key = "payment_status"

    def __init__(self, coordinator):
        super().__init__(coordinator, "payment_status")

    @property
    def native_value(self):
        flag = self.coordinator.data["owe_flag"]
        if isinstance(flag, bool):
            return "未缴清" if flag else "已缴清"
        return None

    @property
    def extra_state_attributes(self):
        if self.coordinator.data["owe_flag"] is True:
            return {"支付宝缴费链接": "http://p.tb.cn/30j"}
        return {}
