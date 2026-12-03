"""Manual QHP refresh."""
from homeassistant.components.button import ButtonEntity

from .entity import QhpEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RefreshButton(entry.runtime_data)])


class RefreshButton(QhpEntity, ButtonEntity):
    _attr_translation_key = "refresh_bills"
    _attr_icon = "mdi:refresh"

    def __init__(self, coordinator):
        super().__init__(coordinator, "refresh")
        self._attr_available = True

    @property
    def available(self):
        return True

    async def async_press(self):
        await self.coordinator.async_refresh()
