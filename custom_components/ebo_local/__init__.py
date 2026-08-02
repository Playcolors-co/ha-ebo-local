"""EBO Local — a local-first Home Assistant integration for the Enabot EBO Air 2.

Skeleton only. The first real capability is Stage 0 (local SD recordings over the Kalay tunnel);
control over UDP 32761 comes later and is gated on getting the device token from the robot's flash.
See ../../ROADMAP.md.

Kept deliberately minimal so the next session starts from a clean, valid component rather than a
blank page.
"""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

# Nothing shipped yet — platforms get added as stages land (Stage 0 will likely add a media source /
# a "recordings" surface rather than a classic entity platform).
PLATFORMS: list[Platform] = []


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up one robot from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {}
    if PLATFORMS:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Tear down a config entry."""
    ok = True
    if PLATFORMS:
        ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return ok
