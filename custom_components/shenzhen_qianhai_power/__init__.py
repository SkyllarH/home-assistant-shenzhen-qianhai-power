"""Shenzhen Qianhai Power integration."""
from homeassistant.const import Platform

from .coordinator import BillCoordinator

PLATFORMS = (Platform.SENSOR, Platform.BUTTON)


async def async_setup_entry(hass, entry):
    coordinator = BillCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass, entry):
    from homeassistant.helpers.storage import Store

    from .coordinator import DOMAIN

    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
