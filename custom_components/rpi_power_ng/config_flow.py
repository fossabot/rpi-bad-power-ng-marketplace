"""Config flow for Raspberry Pi Power Supply Checker NG."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from rpi_bad_power_ng import new_under_voltage
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    OptionsFlowWithReload,
)
from homeassistant.core import callback

from .const import (
    CONF_ENABLE_PMIC,
    CONF_SCAN_INTERVAL,
    DEFAULT_ENABLE_PMIC,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    NAME,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigFlowResult


class RpiPowerNGConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Raspberry Pi Power Supply Checker NG."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,  # noqa: ARG004
    ) -> RpiPowerNGOptionsFlow:
        """Return the options flow handler."""
        return RpiPowerNGOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        under_voltage = await self.hass.async_add_executor_job(new_under_voltage)
        if under_voltage is None:
            return self.async_abort(reason="no_devices_found")

        if user_input is not None:
            return self.async_create_entry(title=NAME, data={})

        return self.async_show_form(step_id="user")


class RpiPowerNGOptionsFlow(OptionsFlowWithReload):
    """Handle options for Raspberry Pi Power Supply Checker NG."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage polling interval and PMIC telemetry options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        current_interval = int(
            self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        current_pmic = bool(
            self.config_entry.options.get(CONF_ENABLE_PMIC, DEFAULT_ENABLE_PMIC)
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current_interval): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
                ),
                vol.Required(CONF_ENABLE_PMIC, default=current_pmic): bool,
            }
        )
        # HA 2026.10+ aliases voluptuous to probatio at runtime, while 2026.3-2026.9
        # use real voluptuous; keep voluptuous import for cross-version compatibility.
        return self.async_show_form(step_id="init", data_schema=schema)  # type: ignore[arg-type]
