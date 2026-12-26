"""Regression tests for regular and experimental sensor entities."""

from __future__ import annotations

import importlib.util
import copy
import itertools
from datetime import datetime, time, timezone
from pathlib import Path
from types import SimpleNamespace
import sys
import types
import unittest
from unittest.mock import AsyncMock


REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = REPO_ROOT / "custom_components" / "weishaupt_wtc_lan"


def load_module(module_name: str, file_path: Path):
    """Load a package module from a file."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


homeassistant_pkg = types.ModuleType("homeassistant")
homeassistant_pkg.__path__ = []
sys.modules.setdefault("homeassistant", homeassistant_pkg)

components_pkg = types.ModuleType("homeassistant.components")
components_pkg.__path__ = []
sys.modules.setdefault("homeassistant.components", components_pkg)

sensor_component = types.ModuleType("homeassistant.components.sensor")


class SensorEntity:
    """Minimal sensor entity stub."""


class SensorDeviceClass:
    """Return enum member names as strings."""

    def __getattr__(self, name: str) -> str:
        return name


class SensorStateClass:
    """Return enum member names as strings."""

    def __getattr__(self, name: str) -> str:
        return name


sensor_component.SensorEntity = SensorEntity
sensor_component.SensorDeviceClass = SensorDeviceClass()
sensor_component.SensorStateClass = SensorStateClass()
sys.modules["homeassistant.components.sensor"] = sensor_component

select_component = types.ModuleType("homeassistant.components.select")


class SelectEntity:
    """Minimal select entity stub."""


select_component.SelectEntity = SelectEntity
sys.modules["homeassistant.components.select"] = select_component

number_component = types.ModuleType("homeassistant.components.number")
number_component.NumberEntity = type("NumberEntity", (), {})
number_component.NumberMode = SimpleNamespace(SLIDER="slider")
sys.modules["homeassistant.components.number"] = number_component
button_component = types.ModuleType("homeassistant.components.button")
button_component.ButtonEntity = type("ButtonEntity", (), {})
sys.modules["homeassistant.components.button"] = button_component

switch_component = types.ModuleType("homeassistant.components.switch")
switch_component.SwitchEntity = type("SwitchEntity", (), {})
sys.modules["homeassistant.components.switch"] = switch_component
time_component = types.ModuleType("homeassistant.components.time")
time_component.TimeEntity = type("TimeEntity", (), {})
sys.modules["homeassistant.components.time"] = time_component
exceptions = sys.modules.setdefault(
    "homeassistant.exceptions", types.ModuleType("homeassistant.exceptions")
)
exceptions.HomeAssistantError = type("HomeAssistantError", (Exception,), {})

config_entries = types.ModuleType("homeassistant.config_entries")
config_entries.ConfigEntry = object
sys.modules["homeassistant.config_entries"] = config_entries

core = types.ModuleType("homeassistant.core")
core.HomeAssistant = object
core.callback = lambda func: func
sys.modules["homeassistant.core"] = core

const = types.ModuleType("homeassistant.const")
const.PERCENTAGE = "%"
const.UnitOfEnergy = SimpleNamespace(KILO_WATT_HOUR="kWh")
const.UnitOfPower = SimpleNamespace(KILO_WATT="kW", WATT="W")
const.UnitOfPressure = SimpleNamespace(BAR="bar")
const.UnitOfTemperature = SimpleNamespace(CELSIUS="C")
const.UnitOfTime = SimpleNamespace(HOURS="h")
sys.modules["homeassistant.const"] = const

helpers_pkg = types.ModuleType("homeassistant.helpers")
helpers_pkg.__path__ = []
sys.modules["homeassistant.helpers"] = helpers_pkg

device_registry_module = types.ModuleType("homeassistant.helpers.device_registry")
device_registry_module.DeviceInfo = dict
sys.modules["homeassistant.helpers.device_registry"] = device_registry_module
helpers_pkg.device_registry = device_registry_module

entity_platform = types.ModuleType("homeassistant.helpers.entity_platform")
entity_platform.AddEntitiesCallback = object
sys.modules["homeassistant.helpers.entity_platform"] = entity_platform

entity_module = types.ModuleType("homeassistant.helpers.entity")
entity_module.EntityCategory = SimpleNamespace(DIAGNOSTIC="diagnostic", CONFIG="config")
sys.modules["homeassistant.helpers.entity"] = entity_module

update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")


class CoordinatorEntity:
    """Minimal coordinator entity stub."""

    def __class_getitem__(cls, item):
        return cls

    def __init__(self, coordinator) -> None:
        self.coordinator = coordinator

    @property
    def available(self) -> bool:
        return True


update_coordinator.CoordinatorEntity = CoordinatorEntity
sys.modules["homeassistant.helpers.update_coordinator"] = update_coordinator

custom_components_pkg = types.ModuleType("custom_components")
custom_components_pkg.__path__ = [str(REPO_ROOT / "custom_components")]
sys.modules.setdefault("custom_components", custom_components_pkg)

integration_pkg = types.ModuleType("custom_components.weishaupt_wtc_lan")
integration_pkg.__path__ = [str(PACKAGE_ROOT)]
sys.modules.setdefault("custom_components.weishaupt_wtc_lan", integration_pkg)

load_module("custom_components.weishaupt_wtc_lan.const", PACKAGE_ROOT / "const.py")
load_module("custom_components.weishaupt_wtc_lan.parsing", PACKAGE_ROOT / "parsing.py")
sensors = load_module(
    "custom_components.weishaupt_wtc_lan.sensors", PACKAGE_ROOT / "sensors.py"
)
heating_circuits = load_module(
    "custom_components.weishaupt_wtc_lan.heating_circuits",
    PACKAGE_ROOT / "heating_circuits.py",
)

coordinator_module = types.ModuleType("custom_components.weishaupt_wtc_lan.coordinator")
coordinator_module.WeishauptDataUpdateCoordinator = object
sys.modules["custom_components.weishaupt_wtc_lan.coordinator"] = coordinator_module

sensor = load_module(
    "custom_components.weishaupt_wtc_lan.sensor", PACKAGE_ROOT / "sensor.py"
)
select_platform = load_module(
    "custom_components.weishaupt_wtc_lan.select", PACKAGE_ROOT / "select.py"
)
number_platform = load_module(
    "custom_components.weishaupt_wtc_lan.number", PACKAGE_ROOT / "number.py"
)
button_platform = load_module(
    "custom_components.weishaupt_wtc_lan.button", PACKAGE_ROOT / "button.py"
)


switch_platform = load_module(
    "custom_components.weishaupt_wtc_lan.switch", PACKAGE_ROOT / "switch.py"
)
time_platform = load_module(
    "custom_components.weishaupt_wtc_lan.time", PACKAGE_ROOT / "time.py"
)


def sensor_by_key(key: str):
    """Return a sensor definition by key."""
    return next(sensor_def for sensor_def in sensors.ALL_SENSORS if sensor_def.key == key)


class DeviceRegistry:
    """Minimal device registry capturing created devices."""

    def __init__(self) -> None:
        self.created: list[dict] = []
        self.devices: dict[tuple[str, tuple[str, str]], SimpleNamespace] = {}

    def async_get_or_create(self, **kwargs):
        assert "via_device" not in kwargs
        owner = kwargs["config_entry_id"]
        identifier = next(iter(kwargs["identifiers"]))
        key = (owner, identifier)
        parent_id = kwargs.get("via_device_id")
        if parent_id is not None:
            assert isinstance(parent_id, str)
            assert any(
                device.id == parent_id and device.config_entry_id == owner
                for device in self.devices.values()
            )
        if key not in self.devices:
            self.created.append(kwargs)
            self.devices[key] = SimpleNamespace(
                id=f"registry-{len(self.devices)}",
                config_entry_id=owner,
                area_id=None,
                name_by_user=None,
                disabled_by=None,
                **{k: v for k, v in kwargs.items() if k != "config_entry_id"},
            )
        device = self.devices[key]
        for field, value in kwargs.items():
            setattr(device, field, value)
        return device

    def async_get_device_by_identifier(self, identifier, config_entry_id):
        return self.devices.get((config_entry_id, identifier))


class SensorEntityTests(unittest.IsolatedAsyncioTestCase):
    """Test regular and experimental sensor behavior."""

    def setUp(self) -> None:
        self.registry = DeviceRegistry()
        sensor.dr.async_get = lambda hass: self.registry

    def _migration_fixture(self):
        definitions = heating_circuits.build_sensor_definitions(
            [1, 2, 3], {"system", "wtc", "ww"}
        )
        definitions.append(next(
            item for item in sensors.NETWORK_SENSORS
            if item.key == "network_ip_address"
        ))
        register = sensors.EXPERIMENTAL_WTC_REGISTERS[0]
        data = {
            "sg_aussentemperatur": {"value_int": 125, "value_hex": "007d"},
            "wtc_anlagendruck": {"value_int": 149, "value_hex": "0095"},
            "sg_systembetriebsart": {"value_int": 3, "value_hex": "03"},
            "sg_betriebsart_hk1_vorgabe": {"value_int": 2, "value_hex": "02"},
            "hk_betriebsart_vorgabe": {"value_int": 2, "value_hex": "02"},
            "hk3_betriebsart_vorgabe": {"value_int": 2, "value_hex": "02"},
            "sg_wwsolltemperatur_normal": {"value_int": 550, "value_hex": "0226"},
            "sg_wwsolltemperatur_absenk": {"value_int": 400, "value_hex": "0190"},
            "network_ip_address": {"value_int": 0xC0A8012A, "value_hex": "c0a8012a"},
            register.key: {"value_int": 0, "value_hex": "00" * register.vs},
        }
        coordinator = SimpleNamespace(
            sensor_definitions=definitions,
            experimental_wtc_registers=[register],
            extended_experimental_wtc_registers=[],
            heating_circuit_names={1: "Custom HK1", 2: "Custom HK2", 3: "Custom HK3"},
            data=data,
            async_enqueue_write=AsyncMock(),
        )
        entry = SimpleNamespace(
            entry_id="entry-123", data={"host": "wem-sg.local"},
            options={"scan_interval": 60, "hk1_name": "Custom HK1"},
        )
        return coordinator, entry

    async def _add_migration_entities(self, coordinator, entry, platforms):
        hass = SimpleNamespace(data={"weishaupt_wtc_lan": {entry.entry_id: coordinator}})
        added = []
        for platform in platforms:
            def add_entities(entities):
                for entity in entities:
                    info = entity.device_info
                    self.assertNotIn("via_device", info)
                    device = self.registry.async_get_or_create(
                        config_entry_id=entry.entry_id, **info
                    )
                    if info["identifiers"] == {sensor._system_device_identifier(entry.entry_id)}:
                        self.assertNotIn("via_device_id", info)
                    else:
                        self.assertEqual(info["via_device_id"], coordinator.system_device_id)
                        self.assertNotEqual(device.id, coordinator.system_device_id)
                    added.append(entity)
            await platform.async_setup_entry(hass, entry, add_entities)
        return added

    async def test_permanent_hot_water_switch_is_opt_in_and_guarded(self):
        coordinator, entry = self._migration_fixture()
        entities = await self._add_migration_entities(
            coordinator, entry, [sensor, switch_platform, button_platform],
        )
        key = "sg_betriebsart_warmwasser"
        matches = [e for e in entities if e._attr_unique_id == f"{entry.entry_id}_{key}"]
        self.assertEqual(len(matches), 1)
        switch = matches[0]
        self.assertIsInstance(switch, switch_platform.WeishauptWarmwasserSwitch)
        self.assertFalse(switch._attr_entity_registry_enabled_default)
        self.assertIn(("weishaupt_wtc_lan", "entry-123_ww"), switch.device_info["identifiers"])
        for raw in (None, 0, 3, True, 255):
            if raw is not None:
                coordinator.data[key] = {"value_int": raw}
            self.assertIsNone(switch.is_on)
            self.assertFalse(switch.available)
            with self.assertRaises(switch_platform.HomeAssistantError):
                await switch.async_turn_on()
        coordinator.async_enqueue_write.assert_not_awaited()
        coordinator.data[key] = {"value_int": 2}
        self.assertFalse(switch.is_on)
        await switch.async_turn_on()
        coordinator.async_enqueue_write.assert_awaited_once_with(sensor_by_key(key), 1)
        coordinator.data[key] = {"value_int": 1}
        self.assertTrue(switch.is_on)
        coordinator.async_enqueue_write.side_effect = RuntimeError("offline")
        with self.assertRaises(switch_platform.HomeAssistantError):
            await switch.async_turn_off()
        coordinator.async_enqueue_write.assert_awaited_with(sensor_by_key(key), 2)

    async def test_switch_and_mode_poll_follow_the_hot_water_group(self):
        for enabled in (False, True):
            with self.subTest(ww_group=enabled):
                coordinator, entry = self._migration_fixture()
                groups = {"system", "wtc", "ww"} if enabled else {"system", "wtc"}
                coordinator.sensor_definitions = heating_circuits.build_sensor_definitions(
                    [1, 2, 3], groups, include_experimental_hk_candidates=True
                )
                coordinator.extended_experimental_wtc_registers = list(
                    sensors.EXTENDED_EXPERIMENTAL_WTC_REGISTERS
                )
                polled = heating_circuits.build_polled_sensor_definitions(
                    coordinator.sensor_definitions
                )
                modes = [s.key for s in polled if (s.mi, s.mx, s.ox, s.os) == (3, 0, 0x2520, 2)]
                self.assertEqual(modes, ["sg_betriebsart_warmwasser"] if enabled else [])
                entities = await self._add_migration_entities(
                    coordinator, entry,
                    [switch_platform, button_platform, select_platform, number_platform, sensor],
                )
                switches = [e._attr_unique_id for e in entities if isinstance(
                    e, switch_platform.WeishauptWarmwasserSwitch
                )]
                self.assertEqual(switches, [f"{entry.entry_id}_{key}" for key in modes])
                ids = [e._attr_unique_id for e in entities]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertEqual(ids.count(f"{entry.entry_id}_sg_warmwasser_push"), int(enabled))
                coordinator.async_enqueue_write.assert_not_awaited()

    async def test_extended_wtc_is_read_only_and_retains_zeros_and_raw_codes(self):
        catalog = sensors.EXTENDED_EXPERIMENTAL_WTC_REGISTERS
        cases = {
            (7, 0, 0x2534, 0, 2): (1569, 15.69, "%"),
            (7, 0, 0x2536, 0, 2): (758, 758, None),
            (7, 0, 0x250A, 0, 1): (5, 5, None),
            (7, 0, 0x250D, 2, 2): (40, 40, None),
            (7, 0, 0x2523, 2, 2): (10000, 10000, None),
            (7, 0, 0x256B, 2, 1): (45, 45, "%"),
            (7, 0, 0x256C, 2, 1): (75, 75, "%"),
            (9, 1, 0x266A, 2, 1): (9, 9, None),
            (9, 1, 0x2629, 2, 2): (2200, 2200, None),
        }
        self.assertEqual(len(catalog), len(cases))
        coordinator, entry = self._migration_fixture()
        known = {(r.mi, r.mx, r.ox, r.os) for r in (
            *coordinator.sensor_definitions, *sensors.EXPERIMENTAL_WTC_REGISTERS
        )}
        coordinator.experimental_wtc_registers = []
        keys = {r.key for r in catalog}
        normal = await self._add_migration_entities(coordinator, entry, [sensor])
        old_ids = {e._attr_unique_id for e in normal}
        self.assertTrue(old_ids.isdisjoint(f"{entry.entry_id}_{key}" for key in keys))
        coordinator.extended_experimental_wtc_registers = list(catalog)
        additions = await self._add_migration_entities(coordinator, entry, [sensor])
        new = [e for e in additions if e._attr_unique_id not in old_ids]
        self.assertEqual(len(new), 9)
        self.assertEqual(len(keys), 9)
        for entity in new:
            r = entity._register
            address = (r.mi, r.mx, r.ox, r.os)
            self.assertNotIn(address, known)
            known.add(address)
            raw, value, unit = cases[(*address, r.vs)]
            self.assertEqual(entity._attr_entity_category, "diagnostic")
            self.assertTrue(entity._attr_name.startswith("EXP "))
            self.assertEqual(getattr(entity, "_attr_native_unit_of_measurement", None), unit)
            self.assertFalse(entity.available)
            coordinator.data[r.key] = {"value_int": raw}
            self.assertEqual(entity.native_value, value)
            self.assertEqual(entity.extra_state_attributes["raw_unsigned"], raw)
            coordinator.data[r.key] = {"value_int": 0}
            self.assertTrue(entity.available)
            self.assertEqual(entity.native_value, 0)
        coordinator.async_enqueue_write.assert_not_awaited()

    async def test_first_setup_registers_real_parent_id_in_every_platform_order(self):
        """Any platform order must not depend on sensor being first."""
        for platforms in itertools.permutations(
            [sensor, select_platform, number_platform, button_platform, switch_platform, time_platform]
        ):
            with self.subTest(order=[item.__name__ for item in platforms]):
                self.registry = DeviceRegistry()
                coordinator, entry = self._migration_fixture()
                entities = await self._add_migration_entities(coordinator, entry, platforms)
                root = self.registry.async_get_device_by_identifier(
                    ("weishaupt_wtc_lan", "entry-123_sg"), entry.entry_id
                )
                self.assertEqual(coordinator.system_device_id, root.id)
                self.assertNotEqual(root.id, "entry-123_sg")
                unique_ids = [entity._attr_unique_id for entity in entities]
                self.assertEqual(len(unique_ids), len(set(unique_ids)))
                self.assertEqual(len(self.registry.devices), 8)

    async def test_existing_devices_and_entities_survive_reload_with_user_settings(self):
        """Reuse registry IDs, configured names and entity settings across reloads."""
        coordinator, entry = self._migration_fixture()
        # Simulate HA's persisted registry, including a conflicting identifier
        # owned by another ConfigEntry.
        foreign = self.registry.async_get_or_create(
            config_entry_id="foreign-entry",
            identifiers={("weishaupt_wtc_lan", "entry-123_sg")},
        )
        root = self.registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={("weishaupt_wtc_lan", "entry-123_sg")},
        )
        for suffix in ("hk1", "hk", "hk3", "ww", "wtc", "network", "wtc_experimental"):
            self.registry.async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={("weishaupt_wtc_lan", f"entry-123_{suffix}")},
                via_device_id=root.id,
            )
        for device in self.registry.devices.values():
            device.area_id = "boiler-room"
            device.name_by_user = "User device name"
            device.disabled_by = "user"
        registry_before = copy.deepcopy(self.registry.devices)
        config_before = copy.deepcopy((entry.data, entry.options))
        entities_before = {
            "entry-123_sg_betriebsart_warmwasser": {
                "entity_id": "switch.existing_hot_water", "disabled_by": None,
                "name": "Custom hot water", "device_id": self.registry.devices[
                    (entry.entry_id, ("weishaupt_wtc_lan", "entry-123_ww"))
                ].id,
            },
            "entry-123_wtc_anlagendruck": {
                "entity_id": "sensor.existing_pressure", "disabled_by": "user",
                "name": "Custom pressure", "device_id": self.registry.devices[
                    (entry.entry_id, ("weishaupt_wtc_lan", "entry-123_wtc"))
                ].id,
            },
            "entry-123_sg_wwsolltemperatur_normal_number": {
                "entity_id": "number.existing_ww_target", "disabled_by": None,
                "name": "Custom target", "device_id": self.registry.devices[
                    (entry.entry_id, ("weishaupt_wtc_lan", "entry-123_ww"))
                ].id,
            },
        }
        entity_registry = copy.deepcopy(entities_before)
        expected_devices = len(self.registry.devices)
        for _ in range(2):
            # Reload creates a new coordinator, but keeps entry and registry.
            coordinator, _unused_entry = self._migration_fixture()
            entities = await self._add_migration_entities(
                coordinator, entry,
                [number_platform, button_platform, select_platform, sensor, switch_platform],
            )
            self.assertEqual(coordinator.system_device_id, root.id)
            self.assertNotEqual(coordinator.system_device_id, foreign.id)
            self.assertEqual(len(self.registry.devices), expected_devices)
            by_unique_id = {entity._attr_unique_id: entity for entity in entities}
            self.assertEqual(by_unique_id["entry-123_wtc_anlagendruck"].native_value, 1.49)
            self.assertEqual(by_unique_id["entry-123_sg_aussentemperatur"].native_value, 12.5)
            self.assertEqual(by_unique_id["entry-123_sg_systembetriebsart"].current_option, "Automatik")
            for key in (
                "sg_betriebsart_hk1_vorgabe",
                "hk_betriebsart_vorgabe_select",
                "hk3_betriebsart_vorgabe_select",
            ):
                self.assertEqual(by_unique_id[f"entry-123_{key}"].current_option, "Zeitprogramm 1")
            self.assertEqual(by_unique_id["entry-123_sg_wwsolltemperatur_normal_number"].native_value, 55.0)
            self.assertEqual(by_unique_id["entry-123_sg_wwsolltemperatur_absenk_number"].native_value, 40.0)
            for entity in entities:
                unique_id = entity._attr_unique_id
                device = self.registry.async_get_device_by_identifier(
                    next(iter(entity.device_info["identifiers"])), entry.entry_id
                )
                if unique_id in entity_registry:
                    self.assertEqual(entity_registry[unique_id]["device_id"], device.id)
                else:
                    entity_registry[unique_id] = {
                        "entity_id": f"sensor.{unique_id}", "device_id": device.id,
                    }
            for key, original in entities_before.items():
                self.assertEqual(entity_registry[key], original)
            await by_unique_id["entry-123_sg_systembetriebsart"].async_select_option("Sommer")
            await by_unique_id["entry-123_sg_wwsolltemperatur_normal_number"].async_set_native_value(56.0)
            await by_unique_id["entry-123_sg_warmwasser_push"].async_press()
            self.assertEqual(
                [(args[0].key, args[1]) for args, _kwargs in coordinator.async_enqueue_write.call_args_list],
                [("sg_systembetriebsart", 2), ("sg_wwsolltemperatur_normal", 560), ("sg_warmwasser_push", 1)],
            )
        for key, old in registry_before.items():
            device = self.registry.devices[key]
            self.assertEqual(device.id, old.id)
            self.assertEqual(device.area_id, old.area_id)
            self.assertEqual(device.name_by_user, old.name_by_user)
            self.assertEqual(device.disabled_by, old.disabled_by)
            self.assertEqual(getattr(device, "via_device_id", None), getattr(old, "via_device_id", None))
        self.assertEqual((entry.data, entry.options), config_before)

    def test_wtc_display_temperatures_keep_their_ids_and_addresses(self):
        """Check both readings from the same boiler display comparison (#17)."""
        for key, name, ox, os, raw, expected in (
            ("wtc_abgastemperatur", "WTC Abgastemperatur", 0x2537, 0x00, 491, 49.1),
            ("wtc_ruecklauftemperatur", "WTC Rücklauftemperatur", 0x2533, 0x02, 395, 39.5),
        ):
            definition = sensor_by_key(key)
            with self.subTest(key=key):
                self.assertEqual(
                    (definition.mi, definition.mx, definition.ox, definition.os, definition.vs),
                    (0x07, 0x00, ox, os, 2),
                )
                entity = sensor.WeishauptSensorEntity(
                    SimpleNamespace(data={key: {"value_int": raw, "value_hex": f"{raw:04x}"}}),
                    definition,
                    SimpleNamespace(entry_id="entry-123"),
                )
                self.assertEqual(entity._attr_unique_id, f"entry-123_{key}")
                self.assertEqual(entity._attr_name, name)
                self.assertEqual(entity.native_value, expected)

    def test_confirmed_wtc_frames_render_valid_zero_and_counter_values(self) -> None:
        """Confirmed WTC raw values should render expected HA states."""
        keys_and_expected = {
            "wtc_anlagendruck": (149, "0095", 1.49),
            "wtc_kesseltemperatur": (402, "0192", 40.2),
            "wtc_volumenstrom_vpt": (0, "0000", 0),
            "wtc_abgastemperatur": (413, "019d", 41.3),
            "wtc_ruecklauftemperatur": (399, "018f", 39.9),
            "wtc_vorlaufsolltemperatur": (80, "0050", 8.0),
            "wtc_brennerstarts_gesamt": (31261, "7a1d", 31261),
            "wtc_betriebsstunden_gesamt": (5604, "15e4", 5604),
        }
        coordinator = SimpleNamespace(
            data={
                key: {"value_int": raw, "value_hex": raw_hex}
                for key, (raw, raw_hex, _expected) in keys_and_expected.items()
            },
        )
        entry = SimpleNamespace(entry_id="entry-123")

        for key, (_raw, _raw_hex, expected) in keys_and_expected.items():
            entity = sensor.WeishauptSensorEntity(
                coordinator=coordinator,
                sensor_def=sensor_by_key(key),
                entry=entry,
            )
            self.assertTrue(entity.available)
            self.assertEqual(entity.native_value, expected)

    def test_experimental_entity_uses_own_device_and_metadata(self) -> None:
        """Experimental sensors should expose raw signed state and metadata."""
        register = next(
            item
            for item in sensors.EXPERIMENTAL_WTC_REGISTERS
            if item.key == "wtc_experimental_09_01_2612_02_02"
        )
        coordinator = SimpleNamespace(
            data={register.key: {"value_int": 597, "value_hex": "0255"}},
            system_device_id="existing-system-registry-id",
        )
        entity = sensor.WeishauptExperimentalWtcSensorEntity(
            coordinator=coordinator,
            register=register,
            entry=SimpleNamespace(entry_id="entry-123"),
        )

        self.assertTrue(entity.available)
        self.assertEqual(entity._attr_unique_id, "entry-123_" + register.key)
        self.assertEqual(entity.native_value, 597)
        self.assertEqual(
            entity.device_info["identifiers"],
            {("weishaupt_wtc_lan", "entry-123_wtc_experimental")},
        )
        attrs = entity.extra_state_attributes
        self.assertEqual(attrs["raw_hex"], "0255")
        self.assertEqual(attrs["raw_unsigned"], 597)
        self.assertEqual(attrs["raw_signed"], 597)
        self.assertEqual(attrs["scaled_x0_1"], 59.7)
        self.assertEqual(attrs["scaled_x0_01"], 5.97)
        self.assertEqual(attrs["mi"], "0x09")
        self.assertEqual(attrs["ox"], "0x2612")
        self.assertEqual(attrs["confidence"], "candidate")
        self.assertEqual(attrs["probable_unit"], "°C")
        self.assertEqual(attrs["probable_scale"], 0.1)

    def test_hk1_slope_is_read_only(self) -> None:
        definition = sensor_by_key("sg_heizkurvensteilheit_hk1")
        self.assertEqual(
            (definition.mi, definition.mx, definition.ox, definition.os, definition.vs),
            (0x02, 0x00, 0x254B, 0x02, 2),
        )
        self.assertFalse(definition.signed)
        self.assertIsNone(definition.unit)
        self.assertEqual(heating_circuits.device_suffix_for_sensor(definition), "hk1")
        self.assertNotIn(definition.key, heating_circuits.NUMBER_SENSOR_KEYS)
        self.assertFalse(heating_circuits.is_writable_operating_mode_definition(definition))
        polled = heating_circuits.build_polled_sensor_definitions(
            heating_circuits.build_sensor_definitions([1, 2, 3], {"system"})
        )
        self.assertEqual(polled.count(definition), 1)
        for raw, expected in ((85, 8.5), (90, 9.0), (0, 0.0)):
            entity = sensor.WeishauptSensorEntity(
                SimpleNamespace(data={definition.key: {"value_int": raw, "value_hex": f"{raw:04x}"}}),
                definition,
                SimpleNamespace(entry_id="entry-123"),
            )
            self.assertEqual(entity.native_value, expected)
            self.assertEqual(entity._attr_unique_id, "entry-123_sg_heizkurvensteilheit_hk1")

    def test_hk2_mixer_is_normal_readonly_and_not_duplicated(self) -> None:
        """Correlated HK2 values must work without opt-in or inferred HK3 mixers."""
        for opted_in in (False, True):
            definitions = heating_circuits.build_sensor_definitions(
                [1, 2, 3], {"system"},
                include_experimental_hk_candidates=opted_in,
            )
            addresses = [(d.mi, d.mx, d.ox, d.os, d.vs) for d in definitions if d.poll]
            self.assertEqual(len(addresses), len(set(addresses)))
            keys = {d.key for d in definitions}
            self.assertIn("hk_mischerstellung_soll", keys)
            self.assertIn("hk_mischerstellung_ist", keys)
            self.assertNotIn("hk3_mischerstellung_ist", keys)
            for key, ox, observed in (
                ("hk_mischerstellung_soll", 0x2536, 53),
                ("hk_mischerstellung_ist", 0x254F, 52),
            ):
                definition = next(d for d in definitions if d.key == key)
                self.assertEqual((definition.mi, definition.mx, definition.ox, definition.os, definition.vs), (2, 1, ox, 2, 1))
                self.assertIsNone(definition.entity_category)
                self.assertFalse(heating_circuits.is_writable_operating_mode_definition(definition))
                self.assertNotIn(key, heating_circuits.NUMBER_SENSOR_KEYS)
                for raw in (0, observed, 100):
                    entity = sensor.WeishauptSensorEntity(
                        SimpleNamespace(data={key: {"value_int": raw, "value_hex": f"{raw:02x}"}}),
                        definition, SimpleNamespace(entry_id="test"),
                    )
                    self.assertTrue(entity.available)
                    self.assertEqual(entity.native_value, raw)
                    self.assertEqual(entity._attr_native_unit_of_measurement, "%")

    def test_hk1_heating_settings(self) -> None:
        samples = {
            "sg_vorlaufsolltemperatur_heizgrenze_hk1": (
                0x25C7, 2, const.UnitOfTemperature.CELSIUS, [(80, 8.0), (70, 7.0), (0, 0.0)],
            ),
            "sg_frostschutz_aussentemperatur_hk1": (
                0x2554, 2, const.UnitOfTemperature.CELSIUS, [(0, 0.0), (0xFFF6, -1.0)],
            ),
            "sg_aufheizoptimierung_hk1": (
                0x25A3, 1, None, [(0, "Aus"), (1, "Unknown (1)")],
            ),
            "sg_gebaeudebauweise_hk1": (
                0x256E, 1, None, [(2, "leicht"), (3, "Unknown (3)")],
            ),
        }
        polled = heating_circuits.build_polled_sensor_definitions(
            heating_circuits.build_sensor_definitions([1, 2, 3], {"system"})
        )
        for key, (ox, vs, unit, values) in samples.items():
            with self.subTest(key=key):
                definition = sensor_by_key(key)
                self.assertEqual(
                    (definition.mi, definition.mx, definition.ox, definition.os, definition.vs),
                    (0x02, 0x00, ox, 0x02, vs),
                )
                self.assertEqual(definition.unit, unit)
                self.assertEqual(heating_circuits.device_suffix_for_sensor(definition), "hk1")
                self.assertEqual(polled.count(definition), 1)
                self.assertNotIn(key, heating_circuits.NUMBER_SENSOR_KEYS)
                self.assertFalse(heating_circuits.is_writable_operating_mode_definition(definition))
                for raw, expected in values:
                    data = {key: {"value_int": raw, "value_hex": f"{raw:0{vs * 2}x}"}}
                    entity = sensor.WeishauptSensorEntity(
                        SimpleNamespace(data=data), definition, SimpleNamespace(entry_id="entry-123")
                    )
                    self.assertTrue(entity.available)
                    self.assertEqual(entity.native_value, expected)
                    self.assertEqual(entity._attr_unique_id, f"entry-123_{key}")

    def test_hk_pumps_are_normal_readonly_on_their_circuit_devices(self) -> None:
        """Controller pump states belong to HK2/HK3 without an experimental option."""
        for opted_in in (False, True):
            definitions = heating_circuits.build_sensor_definitions(
                [2, 3], {"system"}, include_experimental_hk_candidates=opted_in,
            )
            for key, mx, suffix in (("hk_pumpe_heizkreis", 1, "hk"), ("hk3_pumpe_heizkreis", 2, "hk3")):
                definition = next(d for d in definitions if d.key == key)
                self.assertEqual((definition.mi, definition.mx, definition.ox, definition.os, definition.vs), (2, mx, 0x2546, 2, 1))
                self.assertIsNone(definition.entity_category)
                self.assertNotIn("EXP", definition.name)
                self.assertTrue(definition.entity_registry_enabled_default)
                self.assertFalse(heating_circuits.is_writable_operating_mode_definition(definition))
                for raw, expected in ((0, "Aus"), (1, "Ein")):
                    entity = sensor.WeishauptSensorEntity(
                        SimpleNamespace(data={key: {"value_int": raw, "value_hex": f"{raw:02x}"}}, system_device_id="root"),
                        definition, SimpleNamespace(entry_id="test", data={}),
                    )
                    self.assertTrue(entity.available)
                    self.assertEqual(entity.native_value, expected)
                    self.assertEqual(entity.device_info["identifiers"], {("weishaupt_wtc_lan", f"test_{suffix}")})

    def test_hk1_parallel_shift_is_read_only(self) -> None:
        definition = sensor_by_key("sg_heizkurve_parallelverschiebung_hk1")
        self.assertEqual(
            (definition.mi, definition.mx, definition.ox, definition.os, definition.vs),
            (0x02, 0x00, 0x25AD, 0x02, 2),
        )
        self.assertTrue(definition.signed)
        self.assertEqual(definition.unit, "K")
        self.assertEqual(heating_circuits.device_suffix_for_sensor(definition), "hk1")
        self.assertNotIn(definition.key, heating_circuits.NUMBER_SENSOR_KEYS)
        self.assertFalse(heating_circuits.is_writable_operating_mode_definition(definition))
        polled = heating_circuits.build_polled_sensor_definitions(
            heating_circuits.build_sensor_definitions([1, 2, 3], {"system"})
        )
        self.assertEqual(polled.count(definition), 1)
        for raw, expected in ((85, 8.5), (90, 9.0), (0, 0.0), (80, 8.0), (0xFFFB, -0.5)):
            entity = sensor.WeishauptSensorEntity(
                SimpleNamespace(data={definition.key: {"value_int": raw, "value_hex": f"{raw:04x}"}}),
                definition,
                SimpleNamespace(entry_id="entry-123"),
            )
            self.assertEqual(entity.native_value, expected)
            self.assertEqual(entity._attr_unique_id, "entry-123_sg_heizkurve_parallelverschiebung_hk1")

    def test_hk_candidates_follow_detected_circuits(self) -> None:
        """No HK1 diagnostics or confirmed HK2 mixers on an HK3-only installation."""
        definitions = heating_circuits.build_sensor_definitions(
            [3], {"system"}, include_experimental_hk_candidates=True,
        )
        self.assertFalse(any(d.key.startswith("sg_hk1_candidate_") for d in definitions))
        self.assertFalse(any(d.key.startswith("hk_mischerstellung_") for d in definitions))
        for definition in definitions:
            if "_candidate_" in definition.key:
                self.assertEqual(definition.entity_category, "diagnostic")
                self.assertIn("EXP", definition.name)

    def test_confirmed_combustion_samples_use_regular_boiler_entities(self) -> None:
        """Confirmed samples retain decoding with fresh IDs and no EXP label."""
        samples = {
            "wtc_geblaesedrehzahl": (0x2540, "03e3", 995, "rpm"),
            "wtc_geblaese_ansteuersignal": (0x257E, "0405", 10.29, "%"),
            "wtc_gasventil_ansteuersignal": (0x253F, "0c61", 31.69, "%"),
            "wtc_gas_luft_verhaeltnis": (0x257D, "16f0", 58.72, "%"),
            "wtc_ionisation_soll": (0x2579, "30", 48, "Pkt."),
            "wtc_ionisation_start": (0x257A, "13", 19, "Pkt."),
            "wtc_ionisation_scot_ist": (0x2539, "30", 48, "Pkt."),
            "wtc_ionisation_scot_basis": (0x253A, "5b", 91, "Pkt."),
        }
        definitions = [d for d in sensors.CONFIRMED_WTC_SENSORS if d.mi == 7]
        self.assertEqual({d.key for d in definitions}, set(samples))
        for definition in definitions:
            with self.subTest(key=definition.key):
                ox, raw_hex, expected, unit = samples[definition.key]
                self.assertEqual(
                    (definition.mx, definition.ox, definition.os, definition.vs),
                    (0, ox, 0, len(raw_hex) // 2),
                )
                self.assertFalse(definition.signed)
                self.assertIsNone(definition.entity_category)
                coordinator = SimpleNamespace(
                    data={definition.key: {"value_int": int(raw_hex, 16), "value_hex": raw_hex}},
                    system_device_id="root",
                )
                entity = sensor.WeishauptSensorEntity(
                    coordinator, definition, SimpleNamespace(entry_id="test", data={})
                )
                self.assertEqual(entity._attr_unique_id, "test_" + definition.key)
                self.assertNotIn("candidate", entity._attr_unique_id)
                self.assertNotIn("EXP", entity._attr_name)
                self.assertEqual(entity.native_value, expected)
                self.assertEqual(entity._attr_native_unit_of_measurement, unit)
                self.assertEqual(entity.device_info["identifiers"], {("weishaupt_wtc_lan", "test_wtc")})
                self.assertEqual(entity.extra_state_attributes["confidence"], "confirmed")
                coordinator.data[definition.key] = {"value_int": 0, "value_hex": "00" * definition.vs}
                self.assertTrue(entity.available)
                self.assertEqual(entity.native_value, 0)
                for invalid in sensor.SENTINEL_VALUES.get(definition.vs, set()):
                    coordinator.data[definition.key] = {"value_int": invalid}
                    self.assertFalse(entity.available)
                    self.assertIsNone(entity.native_value)
                coordinator.data = {}
                self.assertFalse(entity.available)
                self.assertIsNone(entity.native_value)

    def test_unsigned_ionisation_does_not_wrap_negative(self) -> None:
        """One-byte SCOT values above 127 must remain unsigned after promotion."""
        definition = sensor_by_key("wtc_ionisation_scot_basis")
        entity = sensor.WeishauptSensorEntity(
            SimpleNamespace(data={definition.key: {"value_int": 200, "value_hex": "c8"}}),
            definition, SimpleNamespace(entry_id="test"),
        )
        self.assertEqual(entity.native_value, 200)
        self.assertFalse(definition.signed)

    async def test_wtc_target_and_electrical_power_are_distinct_read_only_entities(self):
        coordinator, entry = self._migration_fixture()
        coordinator.experimental_wtc_registers = []
        samples = {
            "wtc_brenner_sollleistung_kandidat": (1569, 15.69, "%"),
            "wtc_pumpe_intern_elektrische_leistung_kandidat": (11, 11, "W"),
            "wtc_pumpe_intern_sollleistung": (50, 50, "%"),
        }
        entities = await self._add_migration_entities(
            coordinator, entry, [sensor, select_platform, number_platform, button_platform]
        )
        for key, (raw, expected, unit) in samples.items():
            with self.subTest(key=key):
                matches = [e for e in entities if e._attr_unique_id.startswith("entry-123_" + key)]
                self.assertEqual(len(matches), 1)
                entity = matches[0]
                self.assertIsInstance(entity, sensor.WeishauptSensorEntity)
                self.assertEqual(entity._attr_unique_id, "entry-123_" + key)
                self.assertEqual(entity.device_info["identifiers"], {("weishaupt_wtc_lan", "entry-123_wtc")})
                self.assertEqual(entity._attr_native_unit_of_measurement, unit)
                self.assertFalse(entity.available)
                coordinator.data[key] = {"value_int": raw}
                self.assertEqual(entity.native_value, expected)
                coordinator.data[key] = {"value_int": 0}
                self.assertTrue(entity.available)
                self.assertEqual(entity.native_value, 0)
        coordinator.async_enqueue_write.assert_not_called()

    def test_confirmed_internal_pump_uses_new_id_and_percentage(self) -> None:
        definition = sensor_by_key("wtc_pumpe_intern_sollleistung")
        self.assertEqual(
            (definition.mi, definition.mx, definition.ox, definition.os, definition.vs),
            (0x09, 0x01, 0x2619, 0x02, 1),
        )
        coordinator = SimpleNamespace(data={definition.key: {"value_int": 100, "value_hex": "64"}})
        entity = sensor.WeishauptSensorEntity(coordinator, definition, SimpleNamespace(entry_id="entry-123"))
        self.assertEqual(entity._attr_unique_id, "entry-123_wtc_pumpe_intern_sollleistung")
        self.assertEqual(entity._attr_name, "Pumpenleistung Pumpe intern Sollleistung")
        self.assertEqual(entity._attr_native_unit_of_measurement, "%")
        self.assertEqual(entity.native_value, 100)

    async def test_confirmed_wtc_setup_does_not_require_experimental_options(self) -> None:
        """All nine are regular read-only boiler sensors without opt-in or duplicates."""
        coordinator, entry = self._migration_fixture()
        coordinator.experimental_wtc_registers = []
        coordinator.extended_experimental_wtc_registers = []
        entities = await self._add_migration_entities(
            coordinator, entry, [sensor, select_platform, number_platform, button_platform]
        )
        keys = {d.key for d in sensors.CONFIRMED_WTC_SENSORS}
        self.assertEqual(len(keys), 9)
        selected = [e for e in entities if e._attr_unique_id in {f"entry-123_{key}" for key in keys}]
        self.assertEqual(len(selected), 9)
        for entity in selected:
            self.assertIsInstance(entity, sensor.WeishauptSensorEntity)
            self.assertIsNone(getattr(entity, "_attr_entity_category", None))
            self.assertNotIn("exp", entity._attr_unique_id)
            self.assertFalse(heating_circuits.is_writable_operating_mode_definition(entity._sensor_def))
        self.assertTrue(keys.isdisjoint({r.key for r in sensors.EXPERIMENTAL_WTC_REGISTERS}))
        self.assertTrue(keys.isdisjoint({r.key for r in sensors.EXTENDED_EXPERIMENTAL_WTC_REGISTERS}))
        without_boiler = heating_circuits.build_sensor_definitions([1], {"system"})
        self.assertTrue(keys.isdisjoint({d.key for d in without_boiler}))

    def test_vpt_power_zero_is_valid_for_adaptive_value_sizes(self) -> None:
        """WTC VPT power should expose raw zero as 0.0 kW for VS=4 and VS=2."""
        sensor_def = sensor_by_key("wtc_waermeleistung_vpt")
        entry = SimpleNamespace(entry_id="entry-123")
        for value_size, raw_hex in ((4, "00000000"), (2, "0000")):
            coordinator = SimpleNamespace(
                data={
                    sensor_def.key: {
                        "value_int": 0,
                        "value_hex": raw_hex,
                    }
                },
            )
            entity = sensor.WeishauptSensorEntity(
                coordinator=coordinator,
                sensor_def=types.SimpleNamespace(
                    **{**sensor_def.__dict__, "vs": value_size}
                ),
                entry=entry,
            )
            self.assertTrue(entity.available)
            self.assertEqual(entity.native_value, 0.0)

    def test_device_date_and_clock_time_are_derived_from_components(self) -> None:
        """Separate device date/time sensors should use existing SG components."""
        coordinator = SimpleNamespace(
            data={
                "sg_uhrzeit_stunden": {"value_int": 17, "value_hex": "11"},
                "sg_uhrzeit_minuten": {"value_int": 25, "value_hex": "19"},
                "sg_datum_tag": {"value_int": 11, "value_hex": "0b"},
                "sg_datum_monat": {"value_int": 6, "value_hex": "06"},
                "sg_datum_jahr": {"value_int": 26, "value_hex": "1a"},
            },
        )
        entry = SimpleNamespace(entry_id="entry-123")

        date_entity = sensor.WeishauptSensorEntity(
            coordinator=coordinator,
            sensor_def=sensor_by_key("sg_device_date"),
            entry=entry,
        )
        time_entity = sensor.WeishauptSensorEntity(
            coordinator=coordinator,
            sensor_def=sensor_by_key("sg_device_clock_time"),
            entry=entry,
        )

        self.assertTrue(date_entity.available)
        self.assertEqual(date_entity.native_value, "11.06.2026")
        self.assertTrue(time_entity.available)
        self.assertEqual(time_entity.native_value, "17:25")

    def test_device_date_clock_time_and_combined_timestamp_use_corrected_order(self) -> None:
        """Raw date registers should map year/month/day in validated hardware order."""
        self.assertEqual(sensor_by_key("sg_datum_jahr").os, 0x02)
        self.assertEqual(sensor_by_key("sg_datum_monat").os, 0x03)
        self.assertEqual(sensor_by_key("sg_datum_tag").os, 0x04)
        coordinator = SimpleNamespace(
            data={
                "sg_uhrzeit_stunden": {"value_int": 22, "value_hex": "16"},
                "sg_uhrzeit_minuten": {"value_int": 26, "value_hex": "1a"},
                "sg_datum_jahr": {"value_int": 26, "value_hex": "1a"},
                "sg_datum_monat": {"value_int": 6, "value_hex": "06"},
                "sg_datum_tag": {"value_int": 11, "value_hex": "0b"},
            },
        )
        entry = SimpleNamespace(entry_id="entry-123")
        date_entity = sensor.WeishauptSensorEntity(
            coordinator=coordinator,
            sensor_def=sensor_by_key("sg_device_date"),
            entry=entry,
        )
        clock_entity = sensor.WeishauptSensorEntity(
            coordinator=coordinator,
            sensor_def=sensor_by_key("sg_device_clock_time"),
            entry=entry,
        )
        from custom_components.weishaupt_wtc_lan.clock import clock_from_poll

        now = datetime(2026, 6, 11, 20, 26, tzinfo=timezone.utc)
        coordinator.data = clock_from_poll(coordinator.data, now, now, "Europe/Berlin")
        timestamp_entity = sensor.WeishauptSensorEntity(
            coordinator=coordinator,
            sensor_def=sensor_by_key("sg_device_time"),
            entry=entry,
        )

        self.assertEqual(date_entity.native_value, "11.06.2026")
        self.assertEqual(clock_entity.native_value, "22:26")
        self.assertTrue(timestamp_entity.available)
        self.assertIsInstance(timestamp_entity.native_value, datetime)
        self.assertEqual(timestamp_entity.native_value.isoformat(), "2026-06-11T22:26:00+02:00")
        self.assertEqual(timestamp_entity._attr_unique_id, "entry-123_sg_device_time")
        drift = sensor.WeishauptSensorEntity(coordinator, sensor_by_key("sg_device_clock_drift"), entry)
        self.assertFalse(drift._attr_entity_registry_enabled_default)
        self.assertTrue(drift.available)
        self.assertEqual(drift.native_value, 0)
        coordinator.data = {}
        for entity in (date_entity, clock_entity, timestamp_entity, drift):
            self.assertFalse(entity.available)
            self.assertIsNone(entity.native_value)

    def test_invalid_derived_date_is_unavailable(self) -> None:
        """Invalid component combinations should make the derived date unavailable."""
        entity = sensor.WeishauptSensorEntity(
            coordinator=SimpleNamespace(
                data={
                    "sg_datum_jahr": {"value_int": 26, "value_hex": "1a"},
                    "sg_datum_monat": {"value_int": 2, "value_hex": "02"},
                    "sg_datum_tag": {"value_int": 31, "value_hex": "1f"},
                }
            ),
            sensor_def=sensor_by_key("sg_device_date"),
            entry=SimpleNamespace(entry_id="entry-123"),
        )

        self.assertFalse(entity.available)
        self.assertIsNone(entity.native_value)

    def test_derived_date_time_defaults_and_raw_component_defaults(self) -> None:
        """Derived date/time should be enabled while raw components remain disabled."""
        self.assertTrue(sensor_by_key("sg_device_date").entity_registry_enabled_default)
        self.assertTrue(
            sensor_by_key("sg_device_clock_time").entity_registry_enabled_default
        )
        self.assertFalse(sensor_by_key("sg_device_time").entity_registry_enabled_default)
        for key in (
            "sg_uhrzeit_stunden",
            "sg_uhrzeit_minuten",
            "sg_datum_tag",
            "sg_datum_monat",
            "sg_datum_jahr",
        ):
            self.assertFalse(sensor_by_key(key).entity_registry_enabled_default)

    def test_hk1_target_limits_and_changeover_temperature(self) -> None:
        samples = {
            "sg_vorlaufsolltemperatur_minimal_hk1": (
                0x251B, 2, const.UnitOfTemperature.CELSIUS, [(150, 15.0), (0, 0.0)],
            ),
            "sg_vorlaufsolltemperatur_maximal_hk1": (
                0x251C, 2, const.UnitOfTemperature.CELSIUS, [(800, 80.0)],
            ),
            "sg_sowi_umschalttemperatur_hk1": (
                0x257B, 2, const.UnitOfTemperature.CELSIUS, [(160, 16.0)],
            ),
        }
        polled = heating_circuits.build_polled_sensor_definitions(
            heating_circuits.build_sensor_definitions([1, 2, 3], {"system"})
        )
        for key, (ox, vs, unit, values) in samples.items():
            with self.subTest(key=key):
                definition = sensor_by_key(key)
                self.assertEqual(
                    (definition.mi, definition.mx, definition.ox, definition.os, definition.vs),
                    (0x02, 0x00, ox, 0x02, vs),
                )
                self.assertEqual(definition.request_vs, 1)
                self.assertEqual(definition.unit, unit)
                self.assertEqual(heating_circuits.device_suffix_for_sensor(definition), "hk1")
                self.assertEqual(polled.count(definition), 1)
                self.assertNotIn(key, heating_circuits.NUMBER_SENSOR_KEYS)
                self.assertFalse(heating_circuits.is_writable_operating_mode_definition(definition))
                for raw, expected in values:
                    data = {key: {"value_int": raw, "value_hex": f"{raw:0{vs * 2}x}"}}
                    entity = sensor.WeishauptSensorEntity(
                        SimpleNamespace(data=data), definition, SimpleNamespace(entry_id="entry-123")
                    )
                    self.assertTrue(entity.available)
                    self.assertEqual(entity.native_value, expected)
                    self.assertEqual(entity._attr_unique_id, f"entry-123_{key}")

    def test_network_values_render_on_network_device(self) -> None:
        """Network diagnostics should decode static values and use their own device."""
        ip_def = next(
            item for item in sensors.NETWORK_SENSORS if item.key == "network_ip_address"
        )
        host_def = next(
            item for item in sensors.NETWORK_SENSORS if item.key == "network_hostname"
        )
        cert_def = next(
            item
            for item in sensors.NETWORK_SENSORS
            if item.key == "network_certificate_cn"
        )
        mac_def = next(
            item
            for item in sensors.NETWORK_SENSORS
            if item.key == "network_mac_address"
        )
        coordinator = SimpleNamespace(
            data={
                "network_ip_address": {
                    "value_int": 0xC0A8012A,
                    "value_hex": "c0a8012a",
                },
                "network_hostname": {
                    "value_int": 0,
                    "value_hex": "57454d2d534700",
                    "value_string": "WEM-SG",
                },
                "network_certificate_cn": {
                    "value_int": 0,
                    "value_hex": "77656d2e6578616d706c65",
                    "value_string": "wem.example",
                },
                "network_mac_address": {
                    "value_int": 0,
                    "value_hex": "001122aabbcc",
                    "value_string": "00-11-22-AA-BB-CC",
                },
            },
            logical_device_names={"network": "GATEWAY0"},
            system_device_id="existing-system-registry-id",
        )
        entry = SimpleNamespace(
            entry_id="entry-123",
            data={
                "host": "wem-sg.local",
                "username": "admin",
                "password": "secret",
            },
        )

        ip_entity = sensor.WeishauptSensorEntity(
            coordinator=coordinator,
            sensor_def=ip_def,
            entry=entry,
        )
        host_entity = sensor.WeishauptSensorEntity(
            coordinator=coordinator,
            sensor_def=host_def,
            entry=entry,
        )
        cert_entity = sensor.WeishauptSensorEntity(
            coordinator=coordinator,
            sensor_def=cert_def,
            entry=entry,
        )
        mac_entity = sensor.WeishauptSensorEntity(
            coordinator=coordinator,
            sensor_def=mac_def,
            entry=entry,
        )

        self.assertEqual(ip_entity.native_value, "192.168.1.42")
        self.assertEqual(host_entity.native_value, "WEM-SG")
        self.assertEqual(cert_entity.native_value, "wem.example")
        self.assertEqual(mac_entity.native_value, "00-11-22-AA-BB-CC")
        self.assertEqual(
            ip_entity.device_info["identifiers"],
            {("weishaupt_wtc_lan", "entry-123_network")},
        )
        self.assertEqual(ip_entity.device_info["name"], "Weishaupt Systemgerät Netzwerk")
        self.assertEqual(
            ip_entity.device_info["configuration_url"],
            "http://wem-sg.local/",
        )
        self.assertTrue(ip_entity.device_info["configuration_url"].endswith("/"))
        self.assertNotIn("admin", ip_entity.device_info["configuration_url"])
        self.assertNotIn("secret", ip_entity.device_info["configuration_url"])

    def test_network_entities_enabled_and_ip_mode_mapping(self) -> None:
        """Network diagnostics should be enabled and use confirmed IP mode labels."""
        mode_def = next(
            item for item in sensors.NETWORK_SENSORS if item.key == "network_ip_mode"
        )
        self.assertFalse(any(item.poll for item in sensors.NETWORK_SENSORS))
        for sensor_def in sensors.NETWORK_SENSORS:
            self.assertTrue(sensor_def.entity_registry_enabled_default)
        auto_entity = sensor.WeishauptSensorEntity(
            coordinator=SimpleNamespace(
                data={"network_ip_mode": {"value_int": 3, "value_hex": "03"}}
            ),
            sensor_def=mode_def,
            entry=SimpleNamespace(entry_id="entry-123"),
        )
        manual_entity = sensor.WeishauptSensorEntity(
            coordinator=SimpleNamespace(
                data={"network_ip_mode": {"value_int": 1, "value_hex": "01"}}
            ),
            sensor_def=mode_def,
            entry=SimpleNamespace(entry_id="entry-123"),
        )

        self.assertEqual(auto_entity.native_value, "Automatisch (DHCP)")
        self.assertEqual(manual_entity.native_value, "Manuell")

    def test_system_operating_mode_current_mirrors_existing_data(self) -> None:
        """System operating-mode display should mirror the existing writable register."""
        entity = sensor.WeishauptSensorEntity(
            coordinator=SimpleNamespace(
                data={"sg_systembetriebsart": {"value_int": 2, "value_hex": "02"}}
            ),
            sensor_def=sensor_by_key("sg_systembetriebsart_aktuell"),
            entry=SimpleNamespace(entry_id="entry-123"),
        )

        self.assertTrue(entity.available)
        self.assertEqual(entity.native_value, "Sommer")

    def test_hk1_efficiency_settings(self) -> None:
        samples = {
            "sg_niveauanhebung_aussentemperatur_hk1": (
                0x2581, 2, const.UnitOfTemperature.CELSIUS, [(0xFF38, -20.0), (0, 0.0)],
            ),
            "sg_warmwasserprioritaet_hk1": (
                0x2537, 1, None, [(0, "Vorrang"), (1, "Unknown (1)"), (2, "Unknown (2)")],
            ),
            "sg_raumsolltemperatur_heizgrenze_hk1": (
                0x257C, 1, None, [(1, "Ein"), (0, "Unknown (0)")],
            ),
        }
        polled = heating_circuits.build_polled_sensor_definitions(
            heating_circuits.build_sensor_definitions([1, 2, 3], {"system"})
        )
        for key, (ox, vs, unit, values) in samples.items():
            with self.subTest(key=key):
                definition = sensor_by_key(key)
                self.assertEqual(
                    (definition.mi, definition.mx, definition.ox, definition.os, definition.vs),
                    (0x02, 0x00, ox, 0x02, vs),
                )
                self.assertEqual(definition.unit, unit)
                self.assertEqual(heating_circuits.device_suffix_for_sensor(definition), "hk1")
                self.assertEqual(polled.count(definition), 1)
                self.assertNotIn(key, heating_circuits.NUMBER_SENSOR_KEYS)
                self.assertFalse(heating_circuits.is_writable_operating_mode_definition(definition))
                for raw, expected in values:
                    data = {key: {"value_int": raw, "value_hex": f"{raw:0{vs * 2}x}"}}
                    entity = sensor.WeishauptSensorEntity(
                        SimpleNamespace(data=data), definition, SimpleNamespace(entry_id="entry-123")
                    )
                    self.assertTrue(entity.available)
                    self.assertEqual(entity.native_value, expected)
                    self.assertEqual(entity._attr_unique_id, f"entry-123_{key}")

    def test_experimental_zero_is_valid_and_sentinel_is_unavailable(self) -> None:
        """Raw zero should remain valid while sentinel values are unavailable."""
        zero_register = next(
            item
            for item in sensors.EXPERIMENTAL_WTC_REGISTERS
            if item.key == "wtc_experimental_09_01_2619_02_01"
        )
        coordinator = SimpleNamespace(
            data={zero_register.key: {"value_int": 0, "value_hex": "00"}},
        )
        entity = sensor.WeishauptExperimentalWtcSensorEntity(
            coordinator=coordinator,
            register=zero_register,
            entry=SimpleNamespace(entry_id="entry-123"),
        )
        self.assertTrue(entity.available)
        self.assertEqual(entity.native_value, 0)

        sentinel_register = next(
            item
            for item in sensors.EXPERIMENTAL_WTC_REGISTERS
            if item.key == "wtc_experimental_09_01_2612_02_02"
        )
        coordinator.data = {
            sentinel_register.key: {"value_int": 0x8000, "value_hex": "8000"}
        }
        sentinel_entity = sensor.WeishauptExperimentalWtcSensorEntity(
            coordinator=coordinator,
            register=sentinel_register,
            entry=SimpleNamespace(entry_id="entry-123"),
        )
        self.assertFalse(sentinel_entity.available)
        self.assertIsNone(sentinel_entity.native_value)

    async def test_async_setup_entry_adds_no_experimental_entities_when_disabled(self) -> None:
        """An empty experimental register list should not add entities or device."""
        registry = DeviceRegistry()
        sensor.dr.async_get = lambda hass: registry
        added: list = []
        coordinator = SimpleNamespace(
            sensor_definitions=[],
            experimental_wtc_registers=[],
            extended_experimental_wtc_registers=[],
        )
        hass = SimpleNamespace(data={"weishaupt_wtc_lan": {"entry-123": coordinator}})

        await sensor.async_setup_entry(
            hass,
            SimpleNamespace(entry_id="entry-123"),
            lambda entities: added.extend(entities),
        )

        self.assertEqual(added, [])
        self.assertEqual(len(registry.created), 1)

    async def test_sensor_setup_skips_writable_setpoints_but_keeps_actual_states(self) -> None:
        """Read-only duplicate setpoint sensors should not be created for HK circuits."""
        registry = DeviceRegistry()
        sensor.dr.async_get = lambda hass: registry
        added: list = []
        coordinator = SimpleNamespace(
            sensor_definitions=[
                sensor_by_key("sg_betriebsart_hk1_vorgabe"),
                sensor_by_key("sg_betriebsart_hk1_aktuell"),
                next(item for item in sensors.HK_SENSORS if item.key == "hk_betriebsart_vorgabe"),
                next(item for item in sensors.HK_SENSORS if item.key == "hk_betriebsart_aktuell"),
            ],
            experimental_wtc_registers=[],
            extended_experimental_wtc_registers=[],
        )
        hass = SimpleNamespace(data={"weishaupt_wtc_lan": {"entry-123": coordinator}})

        await sensor.async_setup_entry(
            hass,
            SimpleNamespace(entry_id="entry-123"),
            lambda entities: added.extend(entities),
        )

        self.assertEqual(
            {entity._attr_unique_id for entity in added},
            {
                "entry-123_sg_betriebsart_hk1_aktuell",
                "entry-123_hk_betriebsart_aktuell",
            },
        )

    def test_heating_circuit_candidates_are_optional_readonly_sensors(self) -> None:
        """HK candidates should be added only by option and never as writable controls."""
        disabled = heating_circuits.build_sensor_definitions(
            [1, 2, 3],
            {"system"},
        )
        enabled = heating_circuits.build_sensor_definitions(
            [1, 2, 3],
            {"system"},
            include_experimental_hk_candidates=True,
        )

        disabled_keys = {item.key for item in disabled}
        enabled_by_key = {item.key: item for item in enabled}
        candidate_keys = {
            "sg_hk1_candidate_mischerstellung_soll",
            "sg_hk1_candidate_mischerstellung_ist",
            "sg_hk1_candidate_pumpe_heizkreis",
            "hk3_candidate_mischerstellung_soll",
            "hk3_candidate_mischerstellung_ist",
        }

        self.assertFalse(candidate_keys & disabled_keys)
        self.assertTrue(candidate_keys <= set(enabled_by_key))
        self.assertEqual(
            (
                enabled_by_key["sg_hk1_candidate_mischerstellung_soll"].mi,
                enabled_by_key["sg_hk1_candidate_mischerstellung_soll"].mx,
                enabled_by_key["sg_hk1_candidate_mischerstellung_soll"].ox,
                enabled_by_key["sg_hk1_candidate_mischerstellung_soll"].os,
                enabled_by_key["sg_hk1_candidate_mischerstellung_soll"].vs,
            ),
            (0x02, 0x00, 0x2536, 0x02, 1),
        )
        self.assertEqual(
            (
                enabled_by_key["hk3_pumpe_heizkreis"].mi,
                enabled_by_key["hk3_pumpe_heizkreis"].mx,
                enabled_by_key["hk3_pumpe_heizkreis"].ox,
                enabled_by_key["hk3_pumpe_heizkreis"].os,
                enabled_by_key["hk3_pumpe_heizkreis"].vs,
            ),
            (0x02, 0x02, 0x2546, 0x02, 1),
        )
        self.assertEqual(
            enabled_by_key["hk_mischerstellung_soll"].unit,
            "%",
        )
        for key in candidate_keys:
            self.assertFalse(
                heating_circuits.is_writable_operating_mode_definition(
                    enabled_by_key[key]
                )
            )
            self.assertNotIn(key, heating_circuits.NUMBER_SENSOR_KEYS)

    async def test_select_setup_keeps_writable_hk1_hk2_hk3_setpoints(self) -> None:
        """Writable operating-mode selects should remain for every detected circuit."""
        hk2 = next(item for item in sensors.HK_SENSORS if item.key == "hk_betriebsart_vorgabe")
        hk3 = heating_circuits.build_hk_sensor_definitions(3, 0x02)[0]
        coordinator = SimpleNamespace(
            sensor_definitions=[
                sensor_by_key("sg_betriebsart_hk1_vorgabe"),
                hk2,
                hk3,
                sensor_by_key("sg_systembetriebsart"),
            ],
            data={
                "sg_betriebsart_hk1_vorgabe": {"value_int": 5, "value_hex": "05"},
                "hk_betriebsart_vorgabe": {"value_int": 2, "value_hex": "02"},
                "hk3_betriebsart_vorgabe": {"value_int": 2, "value_hex": "02"},
                "sg_systembetriebsart": {"value_int": 2, "value_hex": "02"},
            },
        )
        added: list = []

        await select_platform.async_setup_entry(
            SimpleNamespace(data={"weishaupt_wtc_lan": {"entry-123": coordinator}}),
            SimpleNamespace(entry_id="entry-123"),
            lambda entities: added.extend(entities),
        )

        self.assertEqual(
            {entity._sensor_def.key for entity in added},
            {
                "sg_betriebsart_hk1_vorgabe",
                "hk_betriebsart_vorgabe",
                "hk3_betriebsart_vorgabe",
                "sg_systembetriebsart",
            },
        )
        hk2_select = next(
            entity for entity in added if entity._sensor_def.key == "hk_betriebsart_vorgabe"
        )
        self.assertEqual(hk2_select.current_option, "Zeitprogramm 1")


class PartyEndTimeTests(unittest.IsolatedAsyncioTestCase):
    """Test the time entity built from the HK1 party end registers."""

    HOUR = "sg_party_ende_stunde_hk1"
    MINUTE = "sg_party_ende_minute_hk1"

    def _entity(self, hour: int | None = 22, minute: int | None = 30):
        data = {}
        if hour is not None:
            data[self.HOUR] = {"value_int": hour}
        if minute is not None:
            data[self.MINUTE] = {"value_int": minute}
        coordinator = SimpleNamespace(data=data, async_enqueue_write=AsyncMock())
        entity = time_platform.WeishauptTimeEntity(
            coordinator=coordinator,
            description=time_platform.TIME_DESCRIPTIONS[0],
            hour_def=sensor_by_key(self.HOUR),
            minute_def=sensor_by_key(self.MINUTE),
            entry=SimpleNamespace(entry_id="entry-123"),
        )
        return entity, coordinator.async_enqueue_write

    def test_addresses(self) -> None:
        for key, os_val in ((self.HOUR, 0x02), (self.MINUTE, 0x03)):
            definition = sensor_by_key(key)
            self.assertEqual(
                (definition.mi, definition.mx, definition.ox, definition.os, definition.vs),
                (0x02, 0x00, 0x2588, os_val, 1),
            )
            self.assertEqual(heating_circuits.heating_circuit_for_sensor(definition), 1)

    def test_reads_time_including_midnight(self) -> None:
        self.assertEqual(self._entity()[0].native_value, time(22, 30))
        midnight = self._entity(0, 0)[0]
        self.assertEqual(midnight.native_value, time(0, 0))
        self.assertTrue(midnight.available)

    def test_missing_or_invalid_values_are_unavailable(self) -> None:
        for hour, minute in ((None, 30), (22, None), (24, 0), (22, 60), (255, 255)):
            with self.subTest(hour=hour, minute=minute):
                entity = self._entity(hour, minute)[0]
                self.assertIsNone(entity.native_value)
                self.assertFalse(entity.available)

    async def test_writes_only_changed_registers(self) -> None:
        for target, expected in (
            (time(22, 45), [(self.MINUTE, 45)]),
            (time(23, 30), [(self.HOUR, 23)]),
            (time(0, 0), [(self.HOUR, 0), (self.MINUTE, 0)]),
            (time(22, 30), []),
        ):
            with self.subTest(target=target):
                entity, write = self._entity()
                await entity.async_set_value(target)
                self.assertEqual(
                    [(call.args[0].key, call.args[1]) for call in write.await_args_list],
                    expected,
                )

    async def test_rejects_times_between_quarter_hours(self) -> None:
        entity, write = self._entity()
        for target in (time(22, 4), time(22, 45, 1)):
            with self.assertRaises(time_platform.HomeAssistantError):
                await entity.async_set_value(target)
        write.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
