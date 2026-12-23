"""Config flow for the CH592 OTA integration."""

from __future__ import annotations

import re

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import callback

from .const import (
    CONF_AUTO_INSTALL,
    CONF_FIRMWARE,
    CONF_MANIFEST,
    CONF_TIER1_LIMIT,
    CONF_TIER1_PRICE,
    CONF_TIER2_LIMIT,
    CONF_TIER2_PRICE,
    CONF_TIER3_PRICE,
    DEFAULT_AUTO_INSTALL,
    DEFAULT_DEVICE_NAME,
    DEFAULT_FIRMWARE,
    DEFAULT_TIER1_LIMIT_M3,
    DEFAULT_TIER1_PRICE,
    DEFAULT_TIER2_LIMIT_M3,
    DEFAULT_TIER2_PRICE,
    DEFAULT_TIER3_PRICE,
    DOMAIN,
)

MAC_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")


def _float_option(options, key: str, default: float) -> float:
    try:
        return float(options.get(key, default))
    except (TypeError, ValueError):
        return float(default)


class Ch592OtaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the initial configuration."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors: dict[str, str] = {}

        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper()
            if not MAC_RE.match(address):
                errors["base"] = "invalid_address"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input.get(CONF_NAME, "").strip() or DEFAULT_DEVICE_NAME,
                    data={CONF_ADDRESS: address},
                    options={
                        CONF_FIRMWARE: user_input.get(CONF_FIRMWARE, "").strip()
                        or DEFAULT_FIRMWARE
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): str,
                    vol.Optional(CONF_NAME, default=DEFAULT_DEVICE_NAME): str,
                    vol.Optional(CONF_FIRMWARE, default=DEFAULT_FIRMWARE): str,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Ch592OtaOptionsFlow()


class Ch592OtaOptionsFlow(config_entries.OptionsFlow):
    """Allow firmware source and tiered tariff settings to be changed."""

    async def async_step_init(self, user_input=None):
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                tier1 = float(user_input[CONF_TIER1_LIMIT])
                tier2 = float(user_input[CONF_TIER2_LIMIT])
                if tier1 < 0 or tier2 < 0 or tier2 < tier1:
                    raise ValueError("invalid tier limits")
                for key in (CONF_TIER1_PRICE, CONF_TIER2_PRICE, CONF_TIER3_PRICE):
                    if float(user_input[key]) < 0:
                        raise ValueError("negative price")
            except (KeyError, TypeError, ValueError):
                errors["base"] = "invalid_tariff"
            else:
                return self.async_create_entry(data=user_input)

        current = user_input or self.config_entry.options
        return self.async_show_form(
            step_id="init",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_FIRMWARE,
                        default=current.get(CONF_FIRMWARE, DEFAULT_FIRMWARE),
                    ): str,
                    vol.Optional(
                        CONF_MANIFEST,
                        default=current.get(CONF_MANIFEST, ""),
                    ): str,
                    vol.Optional(
                        CONF_AUTO_INSTALL,
                        default=current.get(CONF_AUTO_INSTALL, DEFAULT_AUTO_INSTALL),
                    ): bool,
                    vol.Optional(
                        CONF_TIER1_LIMIT,
                        default=_float_option(
                            current, CONF_TIER1_LIMIT, DEFAULT_TIER1_LIMIT_M3
                        ),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0)),
                    vol.Optional(
                        CONF_TIER2_LIMIT,
                        default=_float_option(
                            current, CONF_TIER2_LIMIT, DEFAULT_TIER2_LIMIT_M3
                        ),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0)),
                    vol.Optional(
                        CONF_TIER1_PRICE,
                        default=_float_option(
                            current, CONF_TIER1_PRICE, DEFAULT_TIER1_PRICE
                        ),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0)),
                    vol.Optional(
                        CONF_TIER2_PRICE,
                        default=_float_option(
                            current, CONF_TIER2_PRICE, DEFAULT_TIER2_PRICE
                        ),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0)),
                    vol.Optional(
                        CONF_TIER3_PRICE,
                        default=_float_option(
                            current, CONF_TIER3_PRICE, DEFAULT_TIER3_PRICE
                        ),
                    ): vol.All(vol.Coerce(float), vol.Range(min=0)),
                }
            ),
        )
