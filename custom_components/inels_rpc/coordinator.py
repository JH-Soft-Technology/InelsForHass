"""Data update coordinator of the iNELS integration."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import logging
from time import monotonic
from typing import TYPE_CHECKING, Any
from xmlrpc.client import Fault

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from pyinels.api import Api
from pyinels.device import Device

from .const import (
    CONF_VARIABLES,
    DOMAIN,
    PYINELS_ERRORS,
    UPDATE_INTERVAL,
    VARIABLE_RETRY_INTERVAL,
)

if TYPE_CHECKING:
    from . import InelsConfigEntry

_LOGGER = logging.getLogger(__name__)


def build_url(host: str) -> str:
    """Return the Connection Server url, adding http:// when missing."""
    host = host.strip().rstrip("/")
    if "://" in host:
        return host
    return f"http://{host}"


def bare_host(host: str) -> str:
    """Return the host without the scheme and the trailing slash."""
    host = host.strip().rstrip("/")
    if "://" in host:
        host = host.split("://", 1)[1]
    return host


def entry_unique_id(host: str, port: int | str) -> str:
    """Return the unique id of a config entry."""
    return f"{bare_host(host)}:{port}"


def entry_key(entry: InelsConfigEntry) -> str:
    """Return the key of the entry used in the ids of the variables.

    The entry of a 0.4.x installation may have no unique id (when another
    entry already uses the address), the entry id is used then."""
    return entry.unique_id or entry.entry_id


def variable_unique_id(entry: InelsConfigEntry, variable: str) -> str:
    """Return the unique id of the sensor of the variable."""
    return f"{entry_key(entry)}_var_{variable}"


def variables_device_id(entry: InelsConfigEntry) -> str:
    """Return the identifier of the device holding the variable sensors."""
    return f"{entry_key(entry)}_variables"


def parse_variables(text: str) -> list[str]:
    """Split the text into variable names, empty ones and duplicates dropped.

    Names are separated by new lines (commas are accepted as well)."""
    names = (name.strip() for line in text.splitlines() for name in line.split(","))
    return list(dict.fromkeys(name for name in names if name))


class InelsDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any] | None]):
    """Load the devices once and poll their values from the Connection Server."""

    config_entry: InelsConfigEntry

    def __init__(
        self, hass: HomeAssistant, config_entry: InelsConfigEntry, api: Api
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
            always_update=True,
        )
        self.api = api
        self.devices: list[Device] = []
        # Variables from export.pub configured in the options, read in the
        # same call as the devices.
        self.variables: list[str] = list(config_entry.options.get(CONF_VARIABLES, []))
        self.variable_values: dict[str, Any] = {}
        self._missing_variables: set[str] = set()
        self._next_retry = 0.0
        # The XML-RPC proxy of pyinels is shared and not thread safe, every
        # call to the Connection Server (reads and writes) goes through it.
        self.api_lock = asyncio.Lock()

    def devices_of_type(self, inels_type: str) -> list[Device]:
        """Devices of the type which have a value.

        A device without a value has a variable which the Connection Server
        does not publish; pyinels skips such variables until a reload."""
        return [
            dev
            for dev in self.devices
            if dev.type == inels_type and dev.value is not None
        ]

    async def async_api_call(self, func: Callable[..., Any], *args: Any) -> Any:
        """Run a blocking pyinels call, one at a time."""
        async with self.api_lock:
            return await self.hass.async_add_executor_job(func, *args)

    async def _async_setup(self) -> None:
        """Load the list of devices published by the Connection Server."""
        try:
            self.devices = await self.async_api_call(self.api.getAllDevices)
        except PYINELS_ERRORS as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="cannot_connect",
                translation_placeholders={"error": str(err)},
            ) from err
        _LOGGER.debug("Loaded %s devices from the Connection Server", len(self.devices))
        for dev in self.devices:
            if dev.value is None:
                _LOGGER.warning(
                    "Skipping %s (%s), the Connection Server does not publish its value",
                    dev.title,
                    dev.id,
                )

    async def _async_update_data(self) -> dict[str, Any] | None:
        """Read the values of all devices and of the configured variables."""
        try:
            if not self.variables:
                return await self.async_api_call(self.api.fetch_all_devices)
            retry = bool(self._missing_variables) and monotonic() >= self._next_retry
            data, values = await self.async_api_call(self._fetch_with_variables, retry)
        except PYINELS_ERRORS as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        if retry:
            self._next_retry = monotonic() + VARIABLE_RETRY_INTERVAL.total_seconds()
        self._update_variables(values)
        return data

    def _fetch_with_variables(self, retry: bool) -> tuple[Any, dict[str, Any]]:
        """Read the devices and the variables in one call (executor).

        With retry, the variables skipped as not published are read once
        more first; when one of them is published now, pyinels forgets the
        skipped variables, so the fetch reads them again."""
        if retry and any(self._is_published(var) for var in self._missing_variables):
            self.api.reset_missing()
        data = self.api.fetch_all_devices(extra_ids=self.variables)
        return data, self.api.values

    def _is_published(self, variable: str) -> bool:
        """Read one variable which was not published (executor)."""
        try:
            self.api.read([variable])
        except Fault:
            return False
        return True

    def _update_variables(self, values: dict[str, Any]) -> None:
        """Store the values, log the variables which went missing or came back."""
        missing = {var for var in self.variables if var not in values}
        for var in missing - self._missing_variables:
            # pyinels logs the warning, the sensor becomes unavailable
            _LOGGER.debug("Variable %s is not published, sensor unavailable", var)
            if not self._missing_variables:
                self._next_retry = monotonic() + VARIABLE_RETRY_INTERVAL.total_seconds()
        for var in self._missing_variables - missing:
            _LOGGER.info("Variable %s is published by the Connection Server", var)
        self._missing_variables = missing
        self.variable_values = values

    @property
    def missing_variables(self) -> set[str]:
        """Configured variables which the Connection Server does not publish."""
        return set(self._missing_variables)
