"""Shared device and entity behavior."""
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import DOMAIN


class QhpEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        entry = coordinator.entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=coordinator.provider_name,
            manufacturer=(
                "深圳前海蛇口自贸区供电有限公司" if coordinator.provider == "qianhai" else None
            ),
            serial_number=entry.data["settle_acct_no"],
        )
