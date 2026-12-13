"""Switch platform for Weishaupt WTC integration.

Exposes the permanent hot-water operating mode (Warmwasser Ein/Aus,
MI 0x03 / OX 0x2520 / OS 0x02, 1 = Ein, 2 = Aus) as a switch.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .heating_circuits import SWITCH_SENSOR_KEYS
from .sensor import (
    _device_identifier,
    _device_model,
    _device_name,
    _is_system_device,
    _register_system_device,
)
from .sensors import WeishauptSensorDefinition

WW_EIN = 1
WW_AUS = 2


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Weishaupt switch entities from a config entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    _register_system_device(hass, entry, coordinator)

    async_add_entities(
        WeishauptWarmwasserSwitch(coordinator=coordinator, sensor_def=sensor_def, entry=entry)
        for sensor_def in coordinator.sensor_definitions
        if sensor_def.key in SWITCH_SENSOR_KEYS
    )


class WeishauptWarmwasserSwitch(CoordinatorEntity, SwitchEntity):
    """Permanent hot-water operating mode (Ein/Aus) as a switch."""

    _attr_has_entity_name = True
    # Persistent setting. Users must explicitly enable this new control.
    _attr_entity_registry_enabled_default = False

    def __init__(
        self,
        coordinator,
        sensor_def: WeishauptSensorDefinition,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._sensor_def = sensor_def
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_{sensor_def.key}"
        self._attr_name = sensor_def.name
        self._attr_icon = sensor_def.icon

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info so the entity is attached to the correct device."""
        group = self._sensor_def.group
        info = DeviceInfo(
            identifiers={
                _device_identifier(self._entry.entry_id, group, self._sensor_def)
            },
            name=_device_name(self.coordinator, group, self._sensor_def),
            manufacturer="Weishaupt",
            model=_device_model(group, self._sensor_def),
        )
        if not _is_system_device(self._entry.entry_id, group, self._sensor_def):
            info["via_device_id"] = self.coordinator.system_device_id
        return info

    @property
    def is_on(self) -> bool | None:
        """Only report a known mode read from the appliance."""
        data = (self.coordinator.data or {}).get(self._sensor_def.key) or {}
        raw = data.get("value_int")
        return {WW_EIN: True, WW_AUS: False}.get(raw) if type(raw) is int else None

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None

    async def _async_write(self, value: int) -> None:
        if not self.available:
            raise HomeAssistantError("Hot-water mode is unavailable")
        try:
            await self.coordinator.async_enqueue_write(self._sensor_def, value)
        except Exception as err:
            raise HomeAssistantError(
                "Could not confirm hot-water mode. Check the controller display."
            ) from err

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Switch hot water on (Betriebsart Ein)."""
        await self._async_write(WW_EIN)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Switch hot water off (Betriebsart Aus)."""
        await self._async_write(WW_AUS)
