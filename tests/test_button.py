"""Shutter scene integration tests with synthetic server responses."""

from unittest.mock import MagicMock

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pyinels.api import Api
import pytest

LEGACY = 'shutters:\nname="Blind" up="A" down="B"'
V2 = 'shutters_v2:\nname="Blind" Fully_Up="A" Fully_Down="B" Scene="Trigger"'


async def setup_shutters(hass, entry, mock_api, raw):
    """Parse room definitions with the library and register the entities."""
    api = Api("http://localhost", 8001, "CU3")
    api.getRooms = MagicMock(return_value=["Room"])
    api.getRoomDevicesRaw = MagicMock(return_value=raw)
    api.read = MagicMock(return_value={"A": 0, "B": 0})
    api.write = MagicMock()
    mock_api.getAllDevices.return_value = api.getAllDevices()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return api


@pytest.mark.parametrize(
    ("raw", "model"),
    [
        (LEGACY, "shutters"),
        (V2.split(" Scene")[0], "shutters_v2"),
        (LEGACY + "\n" + V2, "shutters_v2"),
        (V2 + "\n" + LEGACY, "shutters_v2"),
    ],
)
async def test_shutter_model(hass, mock_config_entry, mock_api, raw, model):
    """Preserve the cover identity and display the server format."""
    await setup_shutters(hass, mock_config_entry, mock_api, raw)
    assert hass.states.async_entity_ids("cover") == ["cover.blind"]
    cover = er.async_get(hass).async_get("cover.blind")
    assert cover.unique_id == "A_B"
    assert dr.async_get(hass).async_get(cover.device_id).model == model
    attrs = hass.states.get("cover.blind").attributes
    assert attrs["inels_source_type"] == model
    assert attrs["inels_type"] == "pyShutter"
    assert attrs["device_class"] == "shutter"


async def test_scene_button(hass, mock_config_entry, mock_api):
    """One press sends one trigger on the existing cover device."""
    api = await setup_shutters(hass, mock_config_entry, mock_api, LEGACY + "\n" + V2)
    registry = er.async_get(hass)
    (button,) = hass.states.async_entity_ids("button")
    cover = registry.async_get("cover.blind")
    assert cover.device_id
    assert hass.states.get(button).attributes["inels_source_type"] == "shutters_v2"
    assert registry.async_get(button).device_id == cover.device_id
    assert registry.async_get(button).unique_id == "A_B_scene"
    assert registry.async_get(button).translation_key == "shutter_scene"
    api.write.assert_not_called()
    target = {"entity_id": button}
    await hass.services.async_call("button", "press", target, blocking=True)
    (device,) = mock_api.getAllDevices.return_value
    api.write.assert_called_once_with(device, {"Trigger": 1})
    assert device.value == {"A": 0, "B": 0}
    api.write.side_effect = OSError("Offline")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("button", "press", target, blocking=True)


@pytest.mark.parametrize(
    "raw",
    [LEGACY, V2.replace("Trigger", ""), V2 + "\n" + V2.replace("Trigger", "Other")],
)
async def test_no_button_without_unique_scene(hass, mock_config_entry, mock_api, raw):
    """Missing or conflicting scenes leave the cover available."""
    await setup_shutters(hass, mock_config_entry, mock_api, raw)
    assert hass.states.get("cover.blind") is not None
    assert not hass.states.async_entity_ids("button")
