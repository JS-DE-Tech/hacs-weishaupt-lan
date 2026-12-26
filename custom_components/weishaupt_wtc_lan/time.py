"""Time platform for Weishaupt WTC integration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import time
import logging

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .sensor import (
    _device_identifier,
    _device_model,
    _device_name,
    _is_system_device,
    _register_system_device,
)
from .sensors import WeishauptSensorDefinition

_LOGGER = logging.getLogger(__name__)

# The controller plans in quarter hours. Rejecting other values also keeps
# half-typed times from the frontend off the controller's limited memory.
MINUTE_STEP = 15


@dataclass(frozen=True)
class WeishauptTimeDescription:
    """A time of day that the controller stores in two one-byte registers."""

    key: str
    name: str
    hour_key: str
    minute_key: str
    icon: str


TIME_DESCRIPTIONS = (
    WeishauptTimeDescription(
        key="sg_party_ende_hk1",
        name="Party/Heizpause Ende HK1",
        hour_key="sg_party_ende_stunde_hk1",
        minute_key="sg_party_ende_minute_hk1",
        icon="mdi:clock-end",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Weishaupt time entities from a config entry."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    _register_system_device(hass, entry, coordinator)

    definitions = {
        sensor_def.key: sensor_def for sensor_def in coordinator.sensor_definitions
    }
    async_add_entities(
        [
            WeishauptTimeEntity(
                coordinator=coordinator,
                description=description,
                hour_def=definitions[description.hour_key],
                minute_def=definitions[description.minute_key],
                entry=entry,
            )
            for description in TIME_DESCRIPTIONS
            if description.hour_key in definitions
            and description.minute_key in definitions
        ]
    )


class WeishauptTimeEntity(CoordinatorEntity, TimeEntity):
    """Representation of an hour and minute register pair."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator,
        description: WeishauptTimeDescription,
        hour_def: WeishauptSensorDefinition,
        minute_def: WeishauptSensorDefinition,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the time entity."""
        super().__init__(coordinator)
        self._hour_def = hour_def
        self._minute_def = minute_def
        self._entry = entry

        self._attr_unique_id = f"{entry.entry_id}_{description.key}_time"
        self._attr_name = description.name
        self._attr_icon = description.icon

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info so the entity is attached to its heating circuit."""
        group = self._hour_def.group
        info = DeviceInfo(
            identifiers={
                _device_identifier(self._entry.entry_id, group, self._hour_def)
            },
            name=_device_name(self.coordinator, group, self._hour_def),
            manufacturer="Weishaupt",
            model=_device_model(group, self._hour_def),
        )
        if not _is_system_device(self._entry.entry_id, group, self._hour_def):
            info["via_device_id"] = self.coordinator.system_device_id
        return info

    def _raw_value(self, sensor_def: WeishauptSensorDefinition) -> int | None:
        """Return the last raw register value, including a valid zero."""
        data = (self.coordinator.data or {}).get(sensor_def.key)
        return data.get("value_int") if data else None

    @property
    def available(self) -> bool:
        """Return True if both registers hold a valid time."""
        return super().available and self.native_value is not None

    @property
    def native_value(self) -> time | None:
        """Return the stored time of day."""
        hour = self._raw_value(self._hour_def)
        minute = self._raw_value(self._minute_def)
        if hour is None or minute is None or hour > 23 or minute > 59:
            return None
        return time(hour, minute)

    async def async_set_value(self, value: time) -> None:
        """Write only the registers that change."""
        if value.minute % MINUTE_STEP or value.second:
            raise HomeAssistantError(
                f"{self._attr_name}: only quarter hours are allowed, for example 22:45"
            )
        for sensor_def, raw_value in (
            (self._hour_def, value.hour),
            (self._minute_def, value.minute),
        ):
            if self._raw_value(sensor_def) == raw_value:
                continue
            _LOGGER.debug("Queue %s=%s", sensor_def.key, raw_value)
            await self.coordinator.async_enqueue_write(sensor_def, raw_value)
