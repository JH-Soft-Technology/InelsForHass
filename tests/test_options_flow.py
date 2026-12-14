"""Tests of the options flow of the iNELS integration."""

from __future__ import annotations

from unittest.mock import MagicMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from pyinels.exception import ApiException

from custom_components.inels_rpc.const import CONF_VARIABLES


def _read_values(published: dict):
    """read_values of pyinels: the published variables only."""
    return lambda ids: {var: published[var] for var in ids if var in published}


async def _start(hass: HomeAssistant, entry: MockConfigEntry) -> dict:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "variables"
    return result


async def test_options_save(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_api: MagicMock
) -> None:
    """Names are saved without empty lines and duplicates, entry is reloaded."""
    mock_api.read_values.side_effect = _read_values(
        {"Temperature_obyvacka": 21.5, "Humidity_kupelna1": 50.0}
    )
    mock_api.values = {"Temperature_obyvacka": 21.5, "Humidity_kupelna1": 50.0}
    mock_api.getAllDevices.reset_mock()

    result = await _start(hass, init_integration)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_VARIABLES: "Temperature_obyvacka\n\n  Humidity_kupelna1 \n"
            "Temperature_obyvacka\n"
        },
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert init_integration.options == {
        CONF_VARIABLES: ["Temperature_obyvacka", "Humidity_kupelna1"]
    }
    mock_api.read_values.assert_called_once_with(
        ["Temperature_obyvacka", "Humidity_kupelna1"]
    )
    # reloaded
    assert init_integration.state is ConfigEntryState.LOADED
    mock_api.getAllDevices.assert_called_once()
    assert init_integration.runtime_data.variables == [
        "Temperature_obyvacka",
        "Humidity_kupelna1",
    ]
    assert hass.states.get("sensor.inels_variables_temperature_obyvacka").state == (
        "21.5"
    )


async def test_options_current_values(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, mock_api: MagicMock
) -> None:
    """The form shows the configured variables."""
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry, options={CONF_VARIABLES: ["A_1", "B_2"]}
    )
    result = await _start(hass, mock_config_entry)
    schema = result["data_schema"].schema
    key = next(key for key in schema if key == CONF_VARIABLES)
    assert key.description == {"suggested_value": "A_1\nB_2"}


async def test_options_empty(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_api: MagicMock
) -> None:
    """Empty input removes the variables without reading the server."""
    result = await _start(hass, init_integration)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_VARIABLES: " \n\n"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert init_integration.options == {CONF_VARIABLES: []}
    mock_api.read_values.assert_not_called()

    # the field left out by the frontend
    result = await _start(hass, init_integration)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert init_integration.options == {CONF_VARIABLES: []}


async def test_options_not_published(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_api: MagicMock
) -> None:
    """Variables not published are listed and nothing is saved."""
    mock_api.read_values.side_effect = _read_values({"Temperature_obyvacka": 21.5})

    result = await _start(hass, init_integration)
    user_input = {CONF_VARIABLES: "Temperature_obyvacka\nNeni_1\nNeni_2"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "variables_not_published"}
    assert result["description_placeholders"]["variables"] == "Neni_1, Neni_2"
    assert init_integration.options == {}
    # the input is kept in the form
    key = next(key for key in result["data_schema"].schema if key == CONF_VARIABLES)
    assert key.description == {"suggested_value": user_input[CONF_VARIABLES]}

    mock_api.read_values.side_effect = _read_values(
        {"Temperature_obyvacka": 21.5, "Neni_1": 1}
    )
    mock_api.values = {"Temperature_obyvacka": 21.5, "Neni_1": 1}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_VARIABLES: "Temperature_obyvacka\nNeni_1"}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert init_integration.options == {
        CONF_VARIABLES: ["Temperature_obyvacka", "Neni_1"]
    }


async def test_options_errors(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_api: MagicMock
) -> None:
    """Connection and unexpected errors are shown in the form."""
    result = await _start(hass, init_integration)

    mock_api.read_values.side_effect = ApiException("read", "boom")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_VARIABLES: "Temperature_obyvacka"}
    )
    assert result["errors"] == {"base": "cannot_connect"}

    mock_api.read_values.side_effect = RuntimeError("boom")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_VARIABLES: "Temperature_obyvacka"}
    )
    assert result["errors"] == {"base": "unknown"}
    assert init_integration.options == {}
