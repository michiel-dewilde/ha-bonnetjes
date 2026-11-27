"""Config flow: pick the persons who may hand in receipts."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

from .const import CONF_PERSONS, DOMAIN


def _schema(default: list[str]) -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_PERSONS, default=default): EntitySelector(
            EntitySelectorConfig(domain="person", multiple=True)
        ),
    })


class BonnetjesConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="Bonnetjes", data={}, options={CONF_PERSONS: user_input[CONF_PERSONS]})
        return self.async_show_form(step_id="user", data_schema=_schema([]))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return BonnetjesOptionsFlow()


class BonnetjesOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={CONF_PERSONS: user_input[CONF_PERSONS]})
        return self.async_show_form(step_id="init", data_schema=_schema(self.config_entry.options.get(CONF_PERSONS, [])))
