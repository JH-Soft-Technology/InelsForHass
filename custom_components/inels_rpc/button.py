"""Scene buttons for iNELS shutters."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from pyinels.device.pyShutter import pyShutter

from . import InelsConfigEntry
from .const import TYPE_SHUTTER
from .coordinator import InelsDataUpdateCoordinator
from .entity import InelsEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InelsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Expose one button for each unambiguous shutter scene."""
    coordinator = entry.runtime_data
    shutters = (pyShutter(dev) for dev in coordinator.devices_of_type(TYPE_SHUTTER))
    async_add_entities(
        InelsShutterScene(coordinator, shutter)
        for shutter in shutters
        if shutter.can_activate_scene
    )


class InelsShutterScene(InelsEntity, ButtonEntity):
    """Trigger the shutter scene configured on the controller."""

    _attr_translation_key = "shutter_scene"
    _attr_icon = "mdi:blinds-horizontal"
    device: pyShutter

    def __init__(
        self, coordinator: InelsDataUpdateCoordinator, device: pyShutter
    ) -> None:
        """Share the cover's device while keeping a distinct entity ID."""
        super().__init__(coordinator, device)
        self._attr_unique_id = f"{device.unique_id}_scene"

    async def async_press(self) -> None:
        """Let the controller handle the pulse and reset."""
        await self._async_write(self.device.activate_scene)
