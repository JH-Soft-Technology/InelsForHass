"""Tests of the sensors of the variables from export.pub."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import MagicMock, patch
from xmlrpc.client import Fault

from homeassistant.components.sensor import (
    ATTR_STATE_CLASS,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_FRIENDLY_NAME,
    ATTR_UNIT_OF_MEASUREMENT,
    PERCENTAGE,
    STATE_UNAVAILABLE,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inels_rpc import async_remove_config_entry_device
from custom_components.inels_rpc.const import CONF_VARIABLES, DOMAIN
from custom_components.inels_rpc.coordinator import parse_variables
from custom_components.inels_rpc.diagnostics import async_get_config_entry_diagnostics
from custom_components.inels_rpc.sensor import variable_kind

from .conftest import HOST, PORT

UID = f"{HOST}:{PORT}"
VARIABLES = [
    "Temperature_obyvacka",
    "Humidity_kupelna1",
    "Pocet_pruchodu",
    "Kuchyne_Teplota",
]
PUBLISHED = {
    "Temperature_obyvacka": 21.25,
    "Humidity_kupelna1": 55.0,
    "Pocet_pruchodu": 3,
    "Kuchyne_Teplota": 22.5,
}


class FakeServer:
    """Variables published by the mocked Connection Server."""

    def __init__(self, api: MagicMock, published: dict) -> None:
        self.api = api
        self.published = dict(published)
        self.missing: set[str] = set()
        api.values = {}
        api.fetch_all_devices.side_effect = self.fetch
        api.read.side_effect = self.read
        api.reset_missing.side_effect = self.missing.clear

    def fetch(self, extra_ids=None):
        values = {}
        for var in extra_ids or []:
            if var in self.missing:
                continue
            if var in self.published:
                values[var] = self.published[var]
            else:
                self.missing.add(var)
        self.api.values = values
        return {}

    def read(self, ids):
        for var in ids:
            if var not in self.published:
                raise Fault(8002, "Variable not published")
        return {var: self.published[var] for var in ids}


@pytest.fixture
def server(mock_api: MagicMock) -> FakeServer:
    """Connection Server publishing the variables."""
    return FakeServer(mock_api, PUBLISHED)


async def _setup(
    hass: HomeAssistant, entry: MockConfigEntry, variables: list[str]
) -> MockConfigEntry:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={CONF_VARIABLES: variables})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _refresh(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def test_parse_variables() -> None:
    """Empty lines, spaces and duplicates are dropped, the order is kept."""
    text = " Temperature_a \n\nHumidity_b,Temperature_a\r\n  \nX ,Y"
    assert parse_variables(text) == ["Temperature_a", "Humidity_b", "X", "Y"]
    assert parse_variables("") == []


@pytest.mark.parametrize(
    ("variable", "kind", "name"),
    [
        ("Temperature_obyvacka", "variable_temperature", "obyvacka"),
        ("TEPLOTA_detsky_pokoj", "variable_temperature", "detsky pokoj"),
        ("Obyvak_Temperature", "variable_temperature", "Obyvak"),
        ("humidity_kupelna1", "variable_humidity", "kupelna1"),
        ("Vlhkost_koupelna", "variable_humidity", "koupelna"),
        ("Pocet_pruchodu", None, "Pocet pruchodu"),
        ("Temperature", None, "Temperature"),
        ("Temperatures_x", None, "Temperatures x"),
    ],
)
def test_variable_kind(variable: str, kind: str | None, name: str) -> None:
    """The kind is recognised by the prefix or the suffix, case ignored."""
    result_kind, result_name = variable_kind(variable)
    assert (result_kind.translation_key if result_kind else None) == kind
    assert result_name == name


async def test_sensors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
    mock_api: MagicMock,
) -> None:
    """One sensor per variable in one device, typed by the name."""
    entry = await _setup(hass, mock_config_entry, VARIABLES)
    registry = er.async_get(hass)

    temperature = hass.states.get("sensor.inels_variables_temperature_obyvacka")
    assert temperature.state == "21.25"
    assert temperature.attributes[ATTR_FRIENDLY_NAME] == (
        "iNELS variables Temperature obyvacka"
    )
    assert temperature.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.TEMPERATURE
    assert temperature.attributes[ATTR_UNIT_OF_MEASUREMENT] == UnitOfTemperature.CELSIUS
    assert temperature.attributes[ATTR_STATE_CLASS] == SensorStateClass.MEASUREMENT
    assert temperature.attributes["inels_id"] == "Temperature_obyvacka"
    assert (
        registry.async_get("sensor.inels_variables_temperature_obyvacka").unique_id
        == f"{UID}_var_Temperature_obyvacka"
    )

    humidity = hass.states.get("sensor.inels_variables_humidity_kupelna1")
    assert humidity.state == "55.0"
    assert humidity.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.HUMIDITY
    assert humidity.attributes[ATTR_UNIT_OF_MEASUREMENT] == PERCENTAGE
    assert humidity.attributes[ATTR_STATE_CLASS] == SensorStateClass.MEASUREMENT

    generic = hass.states.get("sensor.inels_variables_pocet_pruchodu")
    assert generic.state == "3"
    assert generic.attributes[ATTR_FRIENDLY_NAME] == "iNELS variables Pocet pruchodu"
    assert ATTR_DEVICE_CLASS not in generic.attributes
    assert ATTR_UNIT_OF_MEASUREMENT not in generic.attributes
    assert generic.attributes[ATTR_STATE_CLASS] == SensorStateClass.MEASUREMENT

    suffix = hass.states.get("sensor.inels_variables_temperature_kuchyne")
    assert suffix.state == "22.5"
    assert suffix.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.TEMPERATURE

    device = dr.async_get(hass).async_get_device(
        identifiers={(DOMAIN, f"{UID}_variables")}
    )
    assert device.name == "iNELS variables"
    assert device.via_device_id is None
    assert {
        ent.entity_id for ent in er.async_entries_for_device(registry, device.id)
    } == {
        "sensor.inels_variables_temperature_obyvacka",
        "sensor.inels_variables_humidity_kupelna1",
        "sensor.inels_variables_pocet_pruchodu",
        "sensor.inels_variables_temperature_kuchyne",
    }

    # the devices keep their entities
    assert hass.states.get("light.kitchen") is not None
    assert entry.state is ConfigEntryState.LOADED


async def test_read_in_the_same_batch(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
    mock_api: MagicMock,
) -> None:
    """The variables are read by the same fetch as the devices."""
    entry = await _setup(hass, mock_config_entry, VARIABLES)
    mock_api.fetch_all_devices.reset_mock()

    server.published["Temperature_obyvacka"] = 23.0
    await _refresh(hass, entry)

    mock_api.fetch_all_devices.assert_called_once_with(extra_ids=VARIABLES)
    mock_api.read.assert_not_called()
    mock_api.read_values.assert_not_called()
    assert hass.states.get("sensor.inels_variables_temperature_obyvacka").state == (
        "23.0"
    )


async def test_without_variables(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_api: MagicMock
) -> None:
    """Without variables the devices are fetched as before 0.6.0."""
    mock_api.fetch_all_devices.assert_called_with()
    assert not hass.states.async_entity_ids("sensor.inels_variables")
    assert (
        dr.async_get(hass).async_get_device(identifiers={(DOMAIN, f"{UID}_variables")})
        is None
    )


async def test_missing_variable(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
    mock_api: MagicMock,
) -> None:
    """Missing variable is unavailable, the others are not affected."""
    del server.published["Humidity_kupelna1"]
    entry = await _setup(hass, mock_config_entry, VARIABLES)

    assert hass.states.get("sensor.inels_variables_humidity_kupelna1").state == (
        STATE_UNAVAILABLE
    )
    assert hass.states.get("sensor.inels_variables_temperature_obyvacka").state == (
        "21.25"
    )
    assert entry.runtime_data.missing_variables == {"Humidity_kupelna1"}


async def test_missing_variable_comes_back(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
    mock_api: MagicMock,
) -> None:
    """A variable added to export.pub is picked up without a reload."""
    del server.published["Humidity_kupelna1"]
    clock = [1000.0]
    with patch(
        "custom_components.inels_rpc.coordinator.monotonic",
        side_effect=lambda: clock[0],
    ):
        entry = await _setup(hass, mock_config_entry, VARIABLES)

        # still missing: retried only once the interval passed, nothing reset
        clock[0] += 60
        await _refresh(hass, entry)
        mock_api.read.assert_not_called()

        clock[0] += timedelta(minutes=10).total_seconds()
        await _refresh(hass, entry)
        mock_api.read.assert_called_once_with(["Humidity_kupelna1"])
        mock_api.reset_missing.assert_not_called()
        state = hass.states.get("sensor.inels_variables_humidity_kupelna1")
        assert state.state == STATE_UNAVAILABLE

        # export.pub fixed
        server.published["Humidity_kupelna1"] = 60.0
        clock[0] += 60
        await _refresh(hass, entry)
        mock_api.reset_missing.assert_not_called()

        clock[0] += timedelta(minutes=10).total_seconds()
        await _refresh(hass, entry)
        mock_api.reset_missing.assert_called_once()

    assert hass.states.get("sensor.inels_variables_humidity_kupelna1").state == "60.0"
    assert entry.runtime_data.missing_variables == set()


async def test_generic_text_value(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
) -> None:
    """Text values have no state class, a temperature without a number is unknown."""
    server.published["Pocet_pruchodu"] = "abc"
    server.published["Temperature_obyvacka"] = "abc"
    await _setup(hass, mock_config_entry, VARIABLES)

    generic = hass.states.get("sensor.inels_variables_pocet_pruchodu")
    assert generic.state == "abc"
    assert ATTR_STATE_CLASS not in generic.attributes
    assert hass.states.get("sensor.inels_variables_temperature_obyvacka").state == (
        "unknown"
    )


async def test_removed_variable(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
    mock_api: MagicMock,
) -> None:
    """A variable removed from the options loses its sensor."""
    entry = await _setup(hass, mock_config_entry, VARIABLES)
    registry = er.async_get(hass)
    assert registry.async_get("sensor.inels_variables_pocet_pruchodu")

    hass.config_entries.async_update_entry(
        entry, options={CONF_VARIABLES: ["Temperature_obyvacka"]}
    )
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert registry.async_get("sensor.inels_variables_pocet_pruchodu") is None
    assert hass.states.get("sensor.inels_variables_pocet_pruchodu") is None
    assert registry.async_get("sensor.inels_variables_temperature_obyvacka")
    mock_api.fetch_all_devices.assert_called_with(extra_ids=["Temperature_obyvacka"])

    # all variables removed: the device goes away too
    hass.config_entries.async_update_entry(entry, options={CONF_VARIABLES: []})
    await hass.async_block_till_done()
    assert registry.async_get("sensor.inels_variables_temperature_obyvacka") is None
    assert (
        dr.async_get(hass).async_get_device(identifiers={(DOMAIN, f"{UID}_variables")})
        is None
    )
    # devices are kept
    assert hass.states.get("light.kitchen") is not None


async def test_variables_device_is_not_stale(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
) -> None:
    """The device of the variables survives the stale device cleanup."""
    entry = await _setup(hass, mock_config_entry, VARIABLES)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    device = dr.async_get(hass).async_get_device(
        identifiers={(DOMAIN, f"{UID}_variables")}
    )
    assert device is not None
    assert not await async_remove_config_entry_device(hass, entry, device)


async def test_data_update_does_not_reload(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
    mock_api: MagicMock,
) -> None:
    """Only a change of the variables reloads the entry from the listener."""
    entry = await _setup(hass, mock_config_entry, VARIABLES)
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        hass.config_entries.async_update_entry(entry, title="Other")
        await hass.async_block_till_done()
        reload.assert_not_called()


async def test_entry_without_unique_id(
    hass: HomeAssistant, server: FakeServer, mock_api: MagicMock
) -> None:
    """A 0.4.x entry left without unique id uses the entry id."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="iNELS",
        data={"host": f"http://{HOST}", "port": PORT, "unit": "CU3"},
        unique_id=None,
        version=1,
        minor_version=2,
        options={CONF_VARIABLES: ["Temperature_obyvacka"]},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    assert (
        registry.async_get("sensor.inels_variables_temperature_obyvacka").unique_id
        == f"{entry.entry_id}_var_Temperature_obyvacka"
    )


async def test_generic_becomes_numeric(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
) -> None:
    """A generic variable without a value at start is a measurement later."""
    del server.published["Pocet_pruchodu"]
    entry = await _setup(hass, mock_config_entry, ["Pocet_pruchodu"])
    state = hass.states.get("sensor.inels_variables_pocet_pruchodu")
    assert state.state == STATE_UNAVAILABLE
    assert ATTR_STATE_CLASS not in state.attributes

    server.published["Pocet_pruchodu"] = 7
    server.missing.clear()
    await _refresh(hass, entry)
    state = hass.states.get("sensor.inels_variables_pocet_pruchodu")
    assert state.state == "7"
    assert state.attributes[ATTR_STATE_CLASS] == SensorStateClass.MEASUREMENT


async def test_diagnostics_variables(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    server: FakeServer,
) -> None:
    """Diagnostics list the variables and their last values."""
    del server.published["Humidity_kupelna1"]
    entry = await _setup(hass, mock_config_entry, VARIABLES[:2])
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["entry"]["options"] == {CONF_VARIABLES: VARIABLES[:2]}
    assert result["variables"] == [
        {"name": "Temperature_obyvacka", "published": True, "value": 21.25},
        {"name": "Humidity_kupelna1", "published": False, "value": None},
    ]
