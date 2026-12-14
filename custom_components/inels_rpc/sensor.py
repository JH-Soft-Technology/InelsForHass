"""Sensor platform of the iNELS integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from pyinels.device.pyTherm import pyTherm

from . import InelsConfigEntry
from .const import DOMAIN, MANUFACTURER, TYPE_THERM
from .coordinator import (
    InelsDataUpdateCoordinator,
    variable_unique_id,
    variables_device_id,
)
from .entity import InelsEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: InelsConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the room temperature sensors and the sensors of the variables."""
    coordinator = entry.runtime_data
    async_add_entities(
        InelsTemperatureSensor(coordinator, pyTherm(dev))
        for dev in coordinator.devices_of_type(TYPE_THERM)
    )
    async_add_entities(
        InelsVariableSensor(coordinator, entry, variable)
        for variable in coordinator.variables
    )


class InelsTemperatureSensor(InelsEntity, SensorEntity):
    """Room temperature measured by the heat control."""

    _attr_translation_key = "room_temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    device: pyTherm

    @property
    def native_value(self) -> float | None:
        """Return the measured temperature."""
        return self.device.current_temperature


@dataclass(frozen=True, kw_only=True)
class VariableKind:
    """Kind of a variable recognised by the prefix (or suffix) of its name."""

    affixes: tuple[str, ...]
    translation_key: str
    device_class: SensorDeviceClass
    unit: str


VARIABLE_KINDS = (
    VariableKind(
        affixes=("temperature", "teplota"),
        translation_key="variable_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        unit=UnitOfTemperature.CELSIUS,
    ),
    VariableKind(
        affixes=("humidity", "vlhkost"),
        translation_key="variable_humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        unit=PERCENTAGE,
    ),
)


def variable_kind(variable: str) -> tuple[VariableKind | None, str]:
    """Return the kind of the variable and its name without the affix.

    Temperature_obyvacka and Obyvacka_Temperature are both a temperature
    named obyvacka (case is ignored); other variables have no kind and keep
    the whole name. Underscores are shown as spaces."""
    lower = variable.lower()
    for kind in VARIABLE_KINDS:
        for affix in kind.affixes:
            if lower.startswith(f"{affix}_") and len(variable) > len(affix) + 1:
                return kind, variable[len(affix) + 1 :].replace("_", " ").strip()
            if lower.endswith(f"_{affix}") and len(variable) > len(affix) + 1:
                return kind, variable[: -len(affix) - 1].replace("_", " ").strip()
    return None, variable.replace("_", " ").strip()


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class InelsVariableSensor(CoordinatorEntity[InelsDataUpdateCoordinator], SensorEntity):
    """Value of a variable published in export.pub of the Connection Server."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: InelsDataUpdateCoordinator,
        entry: InelsConfigEntry,
        variable: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.variable = variable
        self._attr_unique_id = variable_unique_id(entry, variable)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, variables_device_id(entry))},
            translation_key="variables",
            manufacturer=MANUFACTURER,
            model="export.pub",
        )
        self._attr_extra_state_attributes = {"inels_id": variable}

        kind, name = variable_kind(variable)
        self._kind = kind
        if kind is None:
            self._attr_name = name
        else:
            # Temperature_kupelna and Humidity_kupelna would get the same
            # name, the kind is added back through the translation.
            self._attr_translation_key = kind.translation_key
            self._attr_translation_placeholders = {"name": name}
            self._attr_device_class = kind.device_class
            self._attr_native_unit_of_measurement = kind.unit
            self._attr_suggested_display_precision = 1
        # a generic variable is a measurement once it has a numeric value
        self._numeric = kind is not None or _is_number(self._raw_value)

    @property
    def _raw_value(self) -> Any:
        return self.coordinator.variable_values.get(self.variable)

    @property
    def available(self) -> bool:
        """Unavailable when the Connection Server does not publish the variable."""
        return super().available and self._raw_value is not None

    @property
    def state_class(self) -> SensorStateClass | None:
        """Measurement for numeric values."""
        if self._numeric:
            return SensorStateClass.MEASUREMENT
        return None

    @property
    def native_value(self) -> Any:
        """Return the value of the variable."""
        value = self._raw_value
        if self._kind is not None and not _is_number(value):
            return None
        return value

    @callback
    def _handle_coordinator_update(self) -> None:
        """Remember that the generic variable is numeric, then write state."""
        if not self._numeric and _is_number(self._raw_value):
            self._numeric = True
        super()._handle_coordinator_update()
