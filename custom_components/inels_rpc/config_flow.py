"""Config flow of the iNELS integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig
import voluptuous as vol
from pyinels.api import Api

from .const import (
    CONF_STOP_OPPOSITE,
    CONF_UNIT,
    CONF_VARIABLES,
    DEFAULT_PORT,
    DEFAULT_UNIT,
    DOMAIN,
    PYINELS_ERRORS,
    TITLE,
)
from .coordinator import bare_host, build_url, entry_unique_id, parse_variables

_LOGGER = logging.getLogger(__name__)

DESCRIPTION_PLACEHOLDERS = {
    "docs_url": "https://github.com/JH-Soft-Technology/InelsForHass"
}

PORT_VALIDATOR = vol.All(vol.Coerce(int), vol.Range(min=1, max=65535))


def _user_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_HOST, default=defaults.get(CONF_HOST, vol.UNDEFINED)
            ): str,
            vol.Required(
                CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)
            ): PORT_VALIDATOR,
            vol.Required(CONF_UNIT, default=defaults.get(CONF_UNIT, DEFAULT_UNIT)): str,
        }
    )


def _reconfigure_schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults[CONF_HOST]): str,
            vol.Required(CONF_PORT, default=defaults[CONF_PORT]): PORT_VALIDATOR,
        }
    )


async def _async_validate(flow: ConfigFlow, host: str, port: int) -> dict[str, str]:
    """Ping the Connection Server, return the form errors."""
    api = Api(build_url(host), str(port), DEFAULT_UNIT)
    try:
        if not await flow.hass.async_add_executor_job(api.ping):
            raise CannotConnect
    except (CannotConnect, *PYINELS_ERRORS):
        return {"base": "cannot_connect"}
    except Exception:  # pylint: disable=broad-except
        _LOGGER.exception("Unexpected exception")
        return {"base": "unknown"}
    return {}


VARIABLES_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_STOP_OPPOSITE, default=False): bool,
        vol.Optional(CONF_VARIABLES, default=""): TextSelector(
            TextSelectorConfig(multiline=True)
        ),
    }
)


class InelsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for iNELS."""

    VERSION = 1
    MINOR_VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> InelsOptionsFlow:
        """Return the options flow."""
        return InelsOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = bare_host(user_input[CONF_HOST])
            port = user_input[CONF_PORT]
            await self.async_set_unique_id(entry_unique_id(host, port))
            self._abort_if_unique_id_configured()

            errors = await _async_validate(self, host, port)
            if not errors:
                return self.async_create_entry(
                    title=f"{TITLE} ({host})",
                    data={**user_input, CONF_HOST: host},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_user_schema(user_input or {}),
            errors=errors,
            description_placeholders=DESCRIPTION_PLACEHOLDERS,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address of the Connection Server."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = bare_host(user_input[CONF_HOST])
            port = user_input[CONF_PORT]
            unique_id = entry_unique_id(host, port)
            if unique_id != entry.unique_id:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

            errors = await _async_validate(self, host, port)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=unique_id,
                    data_updates={CONF_HOST: host, CONF_PORT: port},
                )

        defaults = user_input or {
            CONF_HOST: bare_host(entry.data[CONF_HOST]),
            CONF_PORT: entry.data[CONF_PORT],
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_reconfigure_schema(defaults),
            errors=errors,
            description_placeholders=DESCRIPTION_PLACEHOLDERS,
        )


class InelsOptionsFlow(OptionsFlow):
    """Configure sensor variables and shutter stop behavior."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Start with the variables."""
        return await self.async_step_variables()

    async def async_step_variables(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Variables read from the Connection Server, one per line."""
        errors: dict[str, str] = {}
        placeholders = {**DESCRIPTION_PLACEHOLDERS, "variables": ""}
        if user_input is not None:
            variables = parse_variables(user_input.get(CONF_VARIABLES, ""))
            errors, missing = await self._async_validate(variables)
            if not errors:
                options = dict(self.config_entry.options)
                options[CONF_VARIABLES] = variables
                if user_input.get(CONF_STOP_OPPOSITE):
                    options[CONF_STOP_OPPOSITE] = True
                else:
                    options.pop(CONF_STOP_OPPOSITE, None)
                return self.async_create_entry(data=options)
            placeholders["variables"] = ", ".join(missing)
            suggested = user_input
        else:
            suggested = {
                CONF_STOP_OPPOSITE: self.config_entry.options.get(
                    CONF_STOP_OPPOSITE, False
                ),
                CONF_VARIABLES: "\n".join(
                    self.config_entry.options.get(CONF_VARIABLES, [])
                ),
            }

        return self.async_show_form(
            step_id="variables",
            data_schema=self.add_suggested_values_to_schema(
                VARIABLES_SCHEMA, suggested
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def _async_validate(
        self, variables: list[str]
    ) -> tuple[dict[str, str], list[str]]:
        """Read the variables once, return the errors and the missing ones."""
        if not variables:
            return {}, []
        data = self.config_entry.data
        api = Api(
            build_url(data[CONF_HOST]),
            str(data[CONF_PORT]),
            data.get(CONF_UNIT, DEFAULT_UNIT),
        )
        try:
            values = await self.hass.async_add_executor_job(api.read_values, variables)
        except PYINELS_ERRORS:
            return {"base": "cannot_connect"}, []
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception("Unexpected exception")
            return {"base": "unknown"}, []
        missing = [var for var in variables if var not in values]
        if missing:
            return {"base": "variables_not_published"}, missing
        return {}, []


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""
