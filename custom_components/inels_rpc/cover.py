"""Cover platform of the iNELS integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.cover import (
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from pyinels.const import STATE_CLOSED, STATE_CLOSING, STATE_OPENING
from pyinels.device.pyShutter import pyShutter

from . import InelsConfigEntry
from .const import CONF_STOP_OPPOSITE, TYPE_SHUTTER
from .entity import InelsEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InelsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the shutters."""
    coordinator = entry.runtime_data
    async_add_entities(
        InelsShutter(coordinator, pyShutter(dev))
        for dev in coordinator.devices_of_type(TYPE_SHUTTER)
    )


class InelsShutter(InelsEntity, CoverEntity):
    """Shutter driven by the up and down relays.

    The central unit does not report position or tilt angle.
    Open/closed is derived from the last movement
    and can be wrong after a stop or a restart, so the state is assumed and
    both open and close stay available."""

    _attr_name = None
    _attr_assumed_state = True
    _attr_translation_key = "shutter"
    _attr_device_class = CoverDeviceClass.SHUTTER
    device: pyShutter

    @property
    def supported_features(self) -> CoverEntityFeature:
        """Expose each configured tilt direction independently."""
        features = (
            CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP
        )
        if self.device.can_tilt_up:
            features |= CoverEntityFeature.OPEN_TILT
        if self.device.can_tilt_down:
            features |= CoverEntityFeature.CLOSE_TILT
        return features

    @property
    def is_opening(self) -> bool:
        """Return true when the shutter is opening."""
        return self.device.state == STATE_OPENING

    @property
    def is_closing(self) -> bool:
        """Return true when the shutter is closing."""
        return self.device.state == STATE_CLOSING

    @property
    def is_closed(self) -> bool:
        """Return true when the shutter is closed."""
        return self.device.state == STATE_CLOSED

    async def async_open_cover(self, **kwargs: Any) -> None:
        """Open the shutter."""
        await self._async_command(self.device.pull_up)

    async def async_close_cover(self, **kwargs: Any) -> None:
        """Close the shutter."""
        await self._async_command(self.device.pull_down)

    async def async_stop_cover(self, **kwargs: Any) -> None:
        """Stop the shutter."""
        options = self.coordinator.config_entry.options
        if options.get(CONF_STOP_OPPOSITE, False):
            # Keep the direction read and write under one coordinator lock.
            await self._async_write(self.device.stop_with_opposite)
            await self.coordinator.async_request_refresh()
            return
        await self._async_command(self.device.stop)

    async def async_open_cover_tilt(self, **kwargs: Any) -> None:
        """Trigger one upward slat adjustment."""
        await self._async_write(self.device.tilt_up)

    async def async_close_cover_tilt(self, **kwargs: Any) -> None:
        """Trigger one downward slat adjustment."""
        await self._async_write(self.device.tilt_down)

    async def _async_command(self, func: Any) -> None:
        """Write the command and show its result right away."""
        await self._async_write(func)
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
