"""Unit tests for setup-time experimental probing and cleanup helpers."""

from __future__ import annotations

import asyncio
import importlib.util
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import types
import unittest
from unittest.mock import AsyncMock, patch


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


aiohttp_stub = types.ModuleType("aiohttp")
aiohttp_stub.ClientConnectorError = Exception
aiohttp_stub.BasicAuth = lambda *args, **kwargs: None
aiohttp_stub.ClientTimeout = lambda *args, **kwargs: None
aiohttp_stub.ClientSession = object
sys.modules["aiohttp"] = aiohttp_stub

homeassistant_pkg = types.ModuleType("homeassistant")
homeassistant_pkg.__path__ = []
sys.modules["homeassistant"] = homeassistant_pkg

components_pkg = types.ModuleType("homeassistant.components")
components_pkg.__path__ = []
sys.modules["homeassistant.components"] = components_pkg

sensor_component = types.ModuleType("homeassistant.components.sensor")
sensor_component.SensorDeviceClass = SimpleNamespace(
    TEMPERATURE="temperature",
    PRESSURE="pressure",
    POWER="power",
    ENERGY="energy",
    TIMESTAMP="timestamp",
)
sensor_component.SensorStateClass = SimpleNamespace(
    MEASUREMENT="measurement",
    TOTAL="total",
    TOTAL_INCREASING="total_increasing",
)
sys.modules["homeassistant.components.sensor"] = sensor_component

config_entries = types.ModuleType("homeassistant.config_entries")
config_entries.ConfigEntry = object
sys.modules["homeassistant.config_entries"] = config_entries

const = types.ModuleType("homeassistant.const")
const.CONF_HOST = "host"
const.CONF_PASSWORD = "password"
const.CONF_USERNAME = "username"
const.Platform = SimpleNamespace(
    SENSOR="sensor",
    SELECT="select",
    NUMBER="number",
    BUTTON="button",
    SWITCH="switch",
    TIME="time",
)
const.PERCENTAGE = "%"
const.UnitOfEnergy = SimpleNamespace(KILO_WATT_HOUR="kWh")
const.UnitOfPower = SimpleNamespace(KILO_WATT="kW", WATT="W")
const.UnitOfPressure = SimpleNamespace(BAR="bar")
const.UnitOfTemperature = SimpleNamespace(CELSIUS="C")
const.UnitOfTime = SimpleNamespace(HOURS="h")
sys.modules["homeassistant.const"] = const

core = types.ModuleType("homeassistant.core")
core.HomeAssistant = object
sys.modules["homeassistant.core"] = core

helpers_pkg = types.ModuleType("homeassistant.helpers")
helpers_pkg.__path__ = []
sys.modules["homeassistant.helpers"] = helpers_pkg

aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
aiohttp_client.async_get_clientsession = lambda hass: None
sys.modules["homeassistant.helpers.aiohttp_client"] = aiohttp_client

device_registry_module = types.ModuleType("homeassistant.helpers.device_registry")
entity_registry_module = types.ModuleType("homeassistant.helpers.entity_registry")
sys.modules["homeassistant.helpers.device_registry"] = device_registry_module
sys.modules["homeassistant.helpers.entity_registry"] = entity_registry_module
helpers_pkg.device_registry = device_registry_module
helpers_pkg.entity_registry = entity_registry_module

update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")


class DataUpdateCoordinator:
    """Minimal coordinator base."""

    def __class_getitem__(cls, item):
        return cls

    def __init__(self, *args, **kwargs) -> None:
        self.hass = args[0]
        self.data = None
        self.update_interval = kwargs.get("update_interval")
        self.refresh_calls = 0

    def async_set_updated_data(self, data) -> None:
        """Store updated coordinator data."""
        self.data = data

    async def async_request_refresh(self) -> None:
        """Record refresh requests."""
        self.refresh_calls += 1


update_coordinator.DataUpdateCoordinator = DataUpdateCoordinator
update_coordinator.UpdateFailed = Exception
sys.modules["homeassistant.helpers.update_coordinator"] = update_coordinator

custom_components_pkg = types.ModuleType("custom_components")
custom_components_pkg.__path__ = [str(REPO_ROOT / "custom_components")]
sys.modules["custom_components"] = custom_components_pkg

integration_pkg = types.ModuleType("custom_components.weishaupt_wtc_lan")
integration_pkg.__path__ = [str(PACKAGE_ROOT)]
sys.modules["custom_components.weishaupt_wtc_lan"] = integration_pkg

load_module("custom_components.weishaupt_wtc_lan.const", PACKAGE_ROOT / "const.py")
load_module("custom_components.weishaupt_wtc_lan.api", PACKAGE_ROOT / "api.py")
sensors = load_module("custom_components.weishaupt_wtc_lan.sensors", PACKAGE_ROOT / "sensors.py")
load_module(
    "custom_components.weishaupt_wtc_lan.heating_circuits",
    PACKAGE_ROOT / "heating_circuits.py",
)
load_module(
    "custom_components.weishaupt_wtc_lan.coordinator",
    PACKAGE_ROOT / "coordinator.py",
)
exceptions = types.ModuleType("homeassistant.exceptions")


class ConfigEntryNotReady(Exception):
    pass


exceptions.ConfigEntryNotReady = ConfigEntryNotReady
sys.modules["homeassistant.exceptions"] = exceptions

integration = load_module(
    "custom_components.weishaupt_wtc_lan", PACKAGE_ROOT / "__init__.py"
)
coordinator_module = sys.modules["custom_components.weishaupt_wtc_lan.coordinator"]


class FakeClient:
    """Fake API client for experimental setup probes."""

    def __init__(self, supported_keys: set[str]) -> None:
        self.supported_keys = supported_keys
        self.params: list[dict] = []

    async def read_parameters(self, params: list[dict]) -> dict:
        self.params = params
        return {
            param["key"]: {"value_int": 0, "value_hex": "00"}
            for param in params
            if param["key"] in self.supported_keys
        }


class AdaptivePowerClient:
    """Fake client for adaptive WTC power probing."""

    def __init__(self, supported_vs: set[int]) -> None:
        self.supported_vs = supported_vs
        self.calls: list[int] = []

    async def read_parameters(self, params: list[dict]) -> dict:
        param = params[0]
        self.calls.append(param["vs"])
        if param["vs"] in self.supported_vs:
            return {
                param["key"]: {
                    "value_int": 0,
                    "value_hex": "00" * param["vs"],
                }
            }
        return {}


class NetworkClient:
    """Fake client for network diagnostics probing."""

    def __init__(
        self,
        *,
        string_values: dict[tuple[int, int, int, int, int], str] | None = None,
        mac_components: list[int] | None = None,
    ) -> None:
        self.params: list[dict] = []
        self.param_batches: list[list[dict]] = []
        self.string_calls: list[dict] = []
        self.string_values = string_values or {}
        self.mac_components = mac_components

    async def read_parameters(self, params: list[dict]) -> dict:
        self.params = params
        self.param_batches.append(params)
        mac_by_key = {
            f"network_mac_component_{index}": value
            for index, value in enumerate(self.mac_components or [], start=1)
        }
        return {
            param["key"]: {
                "value_int": (
                    3
                    if param["key"] == "network_ip_mode"
                    else mac_by_key.get(param["key"], 0xC0A8012A)
                ),
                "value_hex": (
                    "03"
                    if param["key"] == "network_ip_mode"
                    else f"{mac_by_key[param['key']]:04x}"
                    if param["key"] in mac_by_key
                    else "c0a8012a"
                ),
            }
            for param in params
            if param["key"]
            in {
                "network_ip_mode",
                "network_ip_address",
                "network_subnet_mask",
                "network_gateway",
                "network_dns_server",
                *mac_by_key.keys(),
            }
        }

    async def read_string_parameter(self, *args, **kwargs):
        self.string_calls.append(kwargs)
        lookup = (
            kwargs["mi"],
            kwargs["mx"],
            kwargs["ox"],
            kwargs["os_val"],
            kwargs["vs"],
        )
        value = self.string_values.get(lookup)
        if not value:
            return None
        return {
            "value_int": 0,
            "value_hex": value.encode("utf-8").hex(),
            "value_string": value,
        }


class WriteQueueClient:
    """Fake client recording serialized queued writes."""

    def __init__(self) -> None:
        self.writes: list[dict] = []
        self.active_writes = 0
        self.max_active_writes = 0
        self.params: list[dict] = []

    async def write_parameter(self, **kwargs) -> bool:
        self.active_writes += 1
        self.max_active_writes = max(self.max_active_writes, self.active_writes)
        self.writes.append(kwargs)
        await asyncio.sleep(0)
        self.active_writes -= 1
        return True

    async def read_parameters(self, params: list[dict]) -> dict:
        self.params = params
        return {}


class SequenceReadClient:
    """Fake client returning one dynamic read result per coordinator poll."""

    def __init__(self, responses: list[tuple[dict, int]]) -> None:
        self.responses = list(responses)
        self.last_read_failed_batches = 0
        self.params: list[dict] = []

    async def read_parameters(self, params: list[dict]) -> dict:
        self.params = params
        if not self.responses:
            self.last_read_failed_batches = 0
            return {}
        response, failed_batches = self.responses.pop(0)
        self.last_read_failed_batches = failed_batches
        return response


class EntityRegistry:
    """Minimal entity registry."""

    def __init__(self, entries: list[SimpleNamespace]) -> None:
        self.entries = entries
        self.removed: list[str] = []
        self.updated: list[tuple[str, dict]] = []

    def async_remove(self, entity_id: str) -> None:
        self.removed.append(entity_id)
        self.entries = [entry for entry in self.entries if entry.entity_id != entity_id]

    def async_get_entity_id(self, domain: str, platform: str, unique_id: str):
        for entry in self.entries:
            if (
                getattr(entry, "domain", domain) == domain
                and getattr(entry, "platform", platform) == platform
                and getattr(entry, "unique_id", None) == unique_id
            ):
                return entry.entity_id
        return None

    def async_get(self, entity_id: str):
        for entry in self.entries:
            if entry.entity_id == entity_id:
                return entry
        return None

    def async_update_entity(self, entity_id: str, **kwargs) -> None:
        self.updated.append((entity_id, kwargs))
        entry = self.async_get(entity_id)
        if entry is not None and "disabled_by" in kwargs:
            entry.disabled_by = kwargs["disabled_by"]


class DeviceRegistry:
    """Minimal device registry."""

    def __init__(self, device) -> None:
        self.device = device
        self.removed: list[str] = []

    def async_get_device_by_identifier(self, identifier, config_entry_id):
        if (
            self.device
            and identifier in self.device.identifiers
            and self.device.config_entry_id == config_entry_id
        ):
            return self.device
        return None

    def async_remove_device(self, device_id: str) -> None:
        self.removed.append(device_id)


def sensor_definition_by_key(key: str):
    """Return a sensor definition by key."""
    return next(item for item in sensors.ALL_SENSORS if item.key == key)


class IntegrationHelperTests(unittest.IsolatedAsyncioTestCase):
    """Test setup helper behavior."""

    def setUp(self) -> None:
        """Use short write timings for tests."""
        self._original_write_debounce = coordinator_module.WRITE_DEBOUNCE_SECONDS
        self._original_post_write_settle = coordinator_module.POST_WRITE_SETTLE_SECONDS
        coordinator_module.WRITE_DEBOUNCE_SECONDS = 0.01
        coordinator_module.POST_WRITE_SETTLE_SECONDS = 0.03

    def tearDown(self) -> None:
        """Restore production write timings."""
        coordinator_module.WRITE_DEBOUNCE_SECONDS = self._original_write_debounce
        coordinator_module.POST_WRITE_SETTLE_SECONDS = self._original_post_write_settle

    async def test_offline_setup_retries_before_registry_or_discovery_changes(self) -> None:
        entry = SimpleNamespace(
            entry_id="entry",
            data={"host": "test", "username": "u", "password": "p"},
            options={},
        )
        for result in (False, integration.WeishauptApiError("unreachable")):
            client = SimpleNamespace(
                test_connection=AsyncMock(), fetch_systable_csv=AsyncMock()
            )
            if isinstance(result, Exception):
                client.test_connection.side_effect = result
            else:
                client.test_connection.return_value = result
            hass = SimpleNamespace(data={"unchanged": True})
            with (
                patch.object(integration, "WeishauptApiClient", return_value=client),
                patch.object(integration, "async_get_clientsession", return_value=None),
            ):
                with self.assertRaises(integration.ConfigEntryNotReady):
                    await integration.async_setup_entry(hass, entry)
            client.fetch_systable_csv.assert_not_awaited()
            self.assertEqual(hass.data, {"unchanged": True})

    async def test_connection_recovers_on_subsequent_setup_attempt(self) -> None:
        client = SimpleNamespace(test_connection=AsyncMock(side_effect=[False, True]))
        with self.assertRaises(integration.ConfigEntryNotReady):
            await integration._async_require_setup_connection(client)
        await integration._async_require_setup_connection(client)
        self.assertEqual(client.test_connection.await_count, 2)

    def test_known_devices_retry_on_error_or_missing_response(self) -> None:
        lookup = unittest.mock.Mock(
            return_value=SimpleNamespace(id="existing", name_by_user="unchanged")
        )
        registry = SimpleNamespace(async_get_device_by_identifier=lookup)
        with patch.object(integration.dr, "async_get", return_value=registry):
            for suffix in ("hk", "hk3", "network", "wtc", "ww", "sol"):
                for status in (integration.ProbeStatus.ABSENT, integration.ProbeStatus.UNKNOWN):
                    with self.assertRaises(integration.ConfigEntryNotReady):
                        integration._require_known_device_response(
                        object(), SimpleNamespace(entry_id="entry"), suffix, status
                    )
                    lookup.assert_called_with((integration.DOMAIN, f"entry_{suffix}"), "entry")
            integration._require_known_device_response(
                object(), SimpleNamespace(entry_id="entry"), "hk",
                integration.ProbeStatus.PRESENT,
            )
            lookup.return_value = None
            integration._require_known_device_response(
                object(), SimpleNamespace(entry_id="other"), "hk",
                integration.ProbeStatus.ABSENT,
            )

    async def test_wtc_power_uses_the_regular_poll_once_per_cycle(self):
        """Keep the saved interval and poll each WTC address exactly once."""
        expected = {
            (7, 0, 0x2542, 0): ("wtc_brenner_sollleistung_kandidat", 2, 2),
            (9, 1, 0x261B, 2): ("wtc_pumpe_intern_elektrische_leistung_kandidat", 2, 1),
            (9, 1, 0x2619, 2): ("wtc_pumpe_intern_sollleistung", 1, 1),
            (7, 0, 0x2540, 0): ("wtc_geblaesedrehzahl", 2, 2),
            (7, 0, 0x257E, 0): ("wtc_geblaese_ansteuersignal", 2, 2),
        }
        for interval in (30, 60, 600):
            client = FakeClient({item[0] for item in expected.values()})
            client.read_parameters = AsyncMock(wraps=client.read_parameters)
            coordinator = integration.WeishauptDataUpdateCoordinator(
                hass=object(), client=client, scan_interval=interval,
                sensor_definitions=integration.build_sensor_definitions([1], {"wtc"}),
            )
            self.assertEqual(coordinator.update_interval, timedelta(seconds=interval))
            for cycle in (1, 2):
                result = await coordinator._async_update_data()
                self.assertEqual(client.read_parameters.await_count, cycle)
                for address, sizes in expected.items():
                    matches = [
                        (p["key"], p.get("request_vs", p["vs"]), p["vs"])
                        for p in client.params
                        if (p["mi"], p["mx"], p["ox"], p["os"]) == address
                    ]
                    self.assertEqual(matches, [sizes])
                    self.assertEqual(result[sizes[0]]["value_int"], 0)

    def test_persisted_scan_interval_is_clamped_in_actual_coordinator(self) -> None:
        for stored, expected in ((10, 30), (0, 30), (30, 30), (120, 120), (900, 600), ("60", 60), (None, 30), ("invalid", 30)):
            coordinator = integration.WeishauptDataUpdateCoordinator(
                hass=object(), client=WriteQueueClient(), scan_interval=stored,
            )
            self.assertEqual(coordinator.update_interval, timedelta(seconds=expected))

    async def test_unload_discards_queued_writes_and_rejects_stale_entity(self) -> None:
        client = WriteQueueClient()
        definition = sensor_definition_by_key("sg_systembetriebsart")
        coordinator = integration.WeishauptDataUpdateCoordinator(hass=object(), client=client)
        hass = SimpleNamespace(
            data={integration.DOMAIN: {"entry": coordinator}},
            config_entries=SimpleNamespace(async_unload_platforms=AsyncMock(return_value=True)),
        )
        await coordinator.async_enqueue_write(definition, 3)
        self.assertTrue(await integration.async_unload_entry(hass, SimpleNamespace(entry_id="entry")))
        await asyncio.sleep(0.05)
        self.assertEqual(client.writes, [])
        self.assertEqual(coordinator.refresh_calls, 0)
        self.assertNotIn("entry", hass.data[integration.DOMAIN])
        with self.assertRaises(coordinator_module.WeishauptApiError):
            await coordinator.async_enqueue_write(definition, 1)
        await coordinator.async_stop_pending_operations()  # idempotent

    async def test_failed_unload_keeps_coordinator_operational(self) -> None:
        client = WriteQueueClient()
        definition = sensor_definition_by_key("sg_systembetriebsart")
        coordinator = integration.WeishauptDataUpdateCoordinator(hass=object(), client=client)
        hass = SimpleNamespace(
            data={integration.DOMAIN: {"entry": coordinator}},
            config_entries=SimpleNamespace(async_unload_platforms=AsyncMock(return_value=False)),
        )
        self.assertFalse(await integration.async_unload_entry(hass, SimpleNamespace(entry_id="entry")))
        await coordinator.async_enqueue_write(definition, 3)
        await asyncio.sleep(0.05)
        self.assertEqual(len(client.writes), 1)
        self.assertIs(hass.data[integration.DOMAIN]["entry"], coordinator)
        await coordinator.async_stop_pending_operations()

    async def test_stop_cancels_inflight_write_and_does_not_send_next(self) -> None:
        client = WriteQueueClient()
        started = asyncio.Event()
        cancelled = asyncio.Event()
        async def blocked_write(**kwargs):
            client.writes.append(kwargs)
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        client.write_parameter = blocked_write
        coordinator = integration.WeishauptDataUpdateCoordinator(hass=object(), client=client)
        await coordinator.async_enqueue_write(sensor_definition_by_key("sg_systembetriebsart"), 3)
        await coordinator.async_enqueue_write(sensor_definition_by_key("sg_betriebsart_hk1_vorgabe"), 2)
        await asyncio.wait_for(started.wait(), 1)
        await coordinator.async_stop_pending_operations()
        self.assertTrue(cancelled.is_set())
        self.assertEqual(len(client.writes), 1)
        self.assertEqual(coordinator._writes_in_flight, 0)
        self.assertEqual(coordinator.refresh_calls, 0)
        self.assertIsNone(coordinator._post_write_refresh_task)

    async def test_stop_cancels_delayed_refresh(self) -> None:
        client = WriteQueueClient()
        coordinator_module.POST_WRITE_SETTLE_SECONDS = 0.1
        coordinator = integration.WeishauptDataUpdateCoordinator(hass=object(), client=client)
        await coordinator.async_enqueue_write(sensor_definition_by_key("sg_systembetriebsart"), 3)
        await asyncio.sleep(0.03)
        self.assertEqual(len(client.writes), 1)
        await coordinator.async_stop_pending_operations()
        await asyncio.sleep(0.12)
        self.assertEqual(coordinator.refresh_calls, 0)

    async def test_settled_refresh_can_poll_from_separate_task(self) -> None:
        client = WriteQueueClient()
        definition = sensor_definition_by_key("sg_systembetriebsart")
        coordinator = integration.WeishauptDataUpdateCoordinator(hass=object(), client=client, sensor_definitions=[definition])
        refreshed = asyncio.Event()
        async def refresh():
            await asyncio.create_task(coordinator._async_update_data())
            refreshed.set()
        coordinator.async_request_refresh = refresh
        await coordinator.async_enqueue_write(definition, 3)
        await asyncio.wait_for(refreshed.wait(), 1)
        self.assertTrue(client.params)
        await coordinator.async_stop_pending_operations()

    async def test_quick_repeated_writes_to_same_register_are_coalesced(self) -> None:
        """Only the newest pending value for the same register should be sent."""
        client = WriteQueueClient()
        sensor_def = sensor_definition_by_key("sg_systembetriebsart")
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=client,
            sensor_definitions=[sensor_def],
        )

        await coordinator.async_enqueue_write(sensor_def, 1)
        await coordinator.async_enqueue_write(sensor_def, 3)
        await asyncio.sleep(0.05)

        self.assertEqual(len(client.writes), 1)
        self.assertEqual(client.writes[0]["value_int"], 3)
        self.assertEqual(coordinator.data[sensor_def.key]["value_int"], 3)

    async def test_different_register_writes_are_sent_serially_in_order(self) -> None:
        """Different target registers should keep insertion order and not overlap."""
        client = WriteQueueClient()
        first = sensor_definition_by_key("sg_systembetriebsart")
        second = sensor_definition_by_key("sg_betriebsart_hk1_vorgabe")
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=client,
            sensor_definitions=[first, second],
        )

        await coordinator.async_enqueue_write(first, 1)
        await coordinator.async_enqueue_write(second, 2)
        await asyncio.sleep(0.05)

        self.assertEqual(
            [item["ox"] for item in client.writes],
            [first.ox, second.ox],
        )
        self.assertEqual(client.max_active_writes, 1)

    async def test_write_settle_requests_one_delayed_refresh(self) -> None:
        """Writes should not request an immediate full refresh."""
        client = WriteQueueClient()
        sensor_def = sensor_definition_by_key("sg_systembetriebsart")
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=client,
            sensor_definitions=[sensor_def],
        )

        await coordinator.async_enqueue_write(sensor_def, 1)
        await asyncio.sleep(0.02)
        self.assertEqual(coordinator.refresh_calls, 0)

        await asyncio.sleep(0.05)
        self.assertEqual(coordinator.refresh_calls, 1)

    async def test_new_write_resets_post_write_settle_timer(self) -> None:
        """A later write should cancel the earlier delayed refresh timer."""
        client = WriteQueueClient()
        first = sensor_definition_by_key("sg_systembetriebsart")
        second = sensor_definition_by_key("sg_betriebsart_hk1_vorgabe")
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=client,
            sensor_definitions=[first, second],
        )

        await coordinator.async_enqueue_write(first, 1)
        await asyncio.sleep(0.025)
        await coordinator.async_enqueue_write(second, 2)
        await asyncio.sleep(0.02)
        self.assertEqual(coordinator.refresh_calls, 0)

        await asyncio.sleep(0.05)
        self.assertEqual(coordinator.refresh_calls, 1)

    async def test_polling_is_skipped_while_writes_pending_or_settling(self) -> None:
        """Ordinary polling should return cached data during write protection windows."""
        coordinator_module.POST_WRITE_SETTLE_SECONDS = 0.2
        client = WriteQueueClient()
        sensor_def = sensor_definition_by_key("sg_systembetriebsart")
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=client,
            sensor_definitions=[sensor_def],
            static_data={"network_ip_address": {"value_int": 0x0A000001}},
        )
        coordinator.data = {"cached": {"value_int": 1}}

        await coordinator.async_enqueue_write(sensor_def, 1)
        pending_data = await coordinator._async_update_data()
        for _ in range(10):
            if sensor_def.key in (coordinator.data or {}):
                break
            await asyncio.sleep(0.01)
        settling_data = await coordinator._async_update_data()

        self.assertEqual(client.params, [])
        self.assertEqual(pending_data["cached"]["value_int"], 1)
        self.assertEqual(settling_data[sensor_def.key]["value_int"], 1)

    async def test_acknowledged_target_value_is_reflected_without_mirrors(self) -> None:
        """ACKed target values should update only the written target key."""
        client = WriteQueueClient()
        target = sensor_definition_by_key("sg_systembetriebsart")
        mirror = sensor_definition_by_key("sg_systembetriebsart_aktuell")
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=client,
            sensor_definitions=[target, mirror],
        )
        coordinator.data = {
            "sg_device_time": {"timestamp": datetime.now(timezone.utc)},
            "sg_device_clock_drift": {"value_int": 0},
        }

        await coordinator.async_enqueue_write(target, 3)
        await asyncio.sleep(0.05)

        self.assertEqual(coordinator.data[target.key]["value_int"], 3)
        self.assertNotIn(mirror.key, coordinator.data)
        self.assertNotIn("sg_device_time", coordinator.data)
        self.assertNotIn("sg_device_clock_drift", coordinator.data)

    async def test_coordinator_forwards_get_override_only_when_configured(self):
        normal = sensor_definition_by_key("wtc_anlagendruck")
        special = replace(normal, key="test_override", ox=0x261B, vs=1, request_vs=2)
        client = SequenceReadClient([({}, 0)])
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(), client=client, sensor_definitions=[normal, special],
        )
        await coordinator._async_update_data()
        self.assertNotIn("request_vs", client.params[0])
        self.assertEqual(client.params[0]["vs"], 2)
        self.assertEqual(client.params[1]["request_vs"], 2)
        self.assertEqual(client.params[1]["vs"], 1)

    async def test_previous_dynamic_values_survive_failed_later_batch(self) -> None:
        """A later partial read failure should retain previous valid dynamic values."""
        sensor_def = sensor_definition_by_key("sg_systembetriebsart")
        client = SequenceReadClient(
            [
                (
                    {
                        sensor_def.key: {
                            "value_int": 2,
                            "value_hex": "02",
                        }
                    },
                    0,
                ),
                ({}, 1),
            ]
        )
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=client,
            sensor_definitions=[sensor_def],
        )

        first = await coordinator._async_update_data()
        second = await coordinator._async_update_data()

        self.assertEqual(first[sensor_def.key]["value_int"], 2)
        self.assertEqual(second[sensor_def.key]["value_int"], 2)

    def _make_clock_coordinator(self, responses, timezone_name="Europe/Berlin"):
        """Create a coordinator with deterministic clock test data."""
        hass = SimpleNamespace(
            config=SimpleNamespace(time_zone=timezone_name)
        )

        clock_keys = (
            "sg_datum_jahr",
            "sg_datum_monat",
            "sg_datum_tag",
            "sg_uhrzeit_stunden",
            "sg_uhrzeit_minuten",
        )

        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=hass,
            client=SequenceReadClient(responses),
            sensor_definitions=[
                sensor_definition_by_key(key)
                for key in (*clock_keys, "sg_device_time", "sg_device_clock_drift")
            ],
        )

        return coordinator

    def _clock_read_results(self):
        """Return a complete set of fresh clock registers."""
        values = {
            "sg_datum_jahr": 26,
            "sg_datum_monat": 11,
            "sg_datum_tag": 26,
            "sg_uhrzeit_stunden": 12,
            "sg_uhrzeit_minuten": 0,
        }

        return {
            key: {
                "value_int": value,
                "value_hex": f"{value:02x}",
            }
            for key, value in values.items()
        }

    async def _poll_clock_at_fixed_time(self, coordinator):
        """Run a deterministic coordinator poll."""
        reference = datetime(
            2026, 11, 26, 11, 0, 30,
            tzinfo=timezone.utc,
        )

        with patch.object(coordinator_module, "datetime") as mocked:
            mocked.now.return_value = reference
            return await coordinator._async_update_data()

    async def test_clock_drift_survives_unrelated_batch_failure(self):
        """Complete fresh clock data survives unrelated batch failures."""
        coordinator = self._make_clock_coordinator([
            (self._clock_read_results(), 1),
        ])

        result = await self._poll_clock_at_fixed_time(coordinator)

        self.assertCountEqual([p["key"] for p in coordinator.client.params], self._clock_read_results())
        self.assertEqual(
            result["sg_device_clock_drift"]["value_int"],
            0,
        )

    async def test_clock_drift_never_uses_cached_components(self):
        """Missing fresh components must invalidate cached drift."""
        complete = self._clock_read_results()
        incomplete = dict(complete)
        incomplete.pop("sg_uhrzeit_minuten")

        coordinator = self._make_clock_coordinator([
            (complete, 0),
            (incomplete, 1),
        ])

        first = await self._poll_clock_at_fixed_time(coordinator)
        second = await self._poll_clock_at_fixed_time(coordinator)

        self.assertIn("sg_device_clock_drift", first)
        self.assertNotIn("sg_uhrzeit_minuten", second)
        self.assertNotIn("sg_device_time", second)
        self.assertNotIn("sg_device_clock_drift", second)

    async def test_clock_drift_recovers_after_incomplete_poll(self):
        """Fresh clock data should restore drift availability."""
        complete = self._clock_read_results()
        incomplete = dict(complete)
        incomplete.pop("sg_datum_tag")

        coordinator = self._make_clock_coordinator([
            (complete, 0),
            (incomplete, 0),
            (complete, 0),
        ])

        first = await self._poll_clock_at_fixed_time(coordinator)
        second = await self._poll_clock_at_fixed_time(coordinator)
        third = await self._poll_clock_at_fixed_time(coordinator)

        self.assertIn("sg_device_clock_drift", first)
        self.assertNotIn("sg_device_clock_drift", second)
        self.assertNotIn("sg_device_time", second)
        self.assertEqual(third["sg_device_time"]["timestamp"].isoformat(), "2026-11-26T12:00:00+01:00")

        self.assertEqual(
            third["sg_device_clock_drift"]["value_int"],
            0,
        )

    async def test_clock_drift_removed_while_writes_pending(self):
        """Cached drift must not survive a write protection window."""
        coordinator = self._make_clock_coordinator([
            (self._clock_read_results(), 0),
        ])

        first = await self._poll_clock_at_fixed_time(coordinator)

        self.assertIn("sg_device_clock_drift", first)

        coordinator.data = first

        with patch.object(
            coordinator,
            "_writes_pending_or_settling",
            new=AsyncMock(return_value=True),
        ):
            result = await coordinator._async_update_data()

        self.assertNotIn("sg_device_clock_drift", result)
        self.assertNotIn("sg_device_time", result)
        for key, reading in self._clock_read_results().items():
            self.assertEqual(result[key], reading)

        self.assertNotIn(
            "sg_device_clock_drift",
            coordinator._last_good_dynamic_data,
        )

    async def test_clock_display_survives_write_but_not_incomplete_next_poll(self):
        complete = self._clock_read_results()
        incomplete = dict(complete)
        incomplete.pop("sg_uhrzeit_minuten")
        coordinator = self._make_clock_coordinator([(complete, 0), (incomplete, 1)])
        self.addAsyncCleanup(coordinator.async_stop_pending_operations)
        coordinator.data = await self._poll_clock_at_fixed_time(coordinator)
        coordinator.client.write_parameter = AsyncMock(return_value=True)
        await coordinator.async_enqueue_write(sensor_definition_by_key("sg_systembetriebsart"), 3)
        await coordinator._write_debounce_task
        for snapshot in (coordinator.data, await coordinator._async_update_data()):
            for key, reading in complete.items():
                self.assertEqual(snapshot[key], reading)
            self.assertTrue(coordinator_module.CLOCK_DATA_KEYS.isdisjoint(
                coordinator._last_good_dynamic_data
            ))
        await coordinator._post_write_refresh_task
        coordinator.data = await self._poll_clock_at_fixed_time(coordinator)
        for snapshot in (coordinator.data, coordinator._cached_data()):
            self.assertTrue(coordinator_module.CLOCK_DATA_KEYS.isdisjoint(snapshot))

    async def test_clock_drift_invalid_timezone_is_unavailable(self):
        """An invalid configured timezone must not produce drift."""
        coordinator = self._make_clock_coordinator(
            [(self._clock_read_results(), 0)],
            timezone_name="Invalid/Timezone",
        )

        result = await self._poll_clock_at_fixed_time(coordinator)

        self.assertNotIn("sg_device_clock_drift", result)

    async def test_probe_experimental_registers_keeps_only_supported_candidates(self) -> None:
        """Setup probe should keep CMD_RESPONSE candidates and skip errors."""
        supported = {
            "wtc_experimental_09_01_2612_02_02",
            "wtc_experimental_09_01_2619_02_01",
            "wtc_experimental_09_01_2904_00_01",
        }
        client = FakeClient(supported)

        registers = await integration._async_probe_experimental_wtc_registers(client)

        self.assertEqual({register.key for register in registers}, supported)
        self.assertEqual(len(client.params), 19)

    async def test_adaptive_wtc_power_keeps_vs4_zero_when_supported(self) -> None:
        """Adaptive WTC power probing should preserve raw zero for VS=4."""
        sensor_def = next(
            item
            for item in sensors.WTC_SENSORS
            if item.key == "wtc_waermeleistung_vpt"
        )
        client = AdaptivePowerClient({4})

        result = await integration._async_probe_wtc_power_definition(
            client,
            sensor_def,
        )

        self.assertEqual(result.vs, 4)
        self.assertEqual(client.calls, [4])

    async def test_adaptive_wtc_power_falls_back_to_vs2(self) -> None:
        """Adaptive WTC power probing should try VS=2 after VS=4 errors."""
        sensor_def = next(
            item
            for item in sensors.WTC_SENSORS
            if item.key == "wtc_waermeleistung_vpt"
        )
        client = AdaptivePowerClient({2})

        result = await integration._async_probe_wtc_power_definition(
            client,
            sensor_def,
        )

        self.assertEqual(result.vs, 2)
        self.assertEqual(client.calls, [4, 2])

    async def test_network_probe_skips_unsupported_optional_strings(self) -> None:
        """Network probing should keep numeric values when optional strings fail."""
        client = NetworkClient()
        supported, static_data = await integration._async_probe_network_sensors(
            client
        )

        self.assertEqual(
            {item.key for item in supported},
            {
                "network_ip_mode",
                "network_ip_address",
                "network_subnet_mask",
                "network_gateway",
                "network_dns_server",
            },
        )
        self.assertEqual(static_data["network_ip_address"]["value_int"], 0xC0A8012A)
        self.assertNotIn("network_hostname", static_data)
        self.assertNotIn("network_certificate_cn", static_data)
        self.assertNotIn("network_mac_address", static_data)

    async def test_network_probe_uses_confirmed_readonly_queries(self) -> None:
        """Network probing should use confirmed GET, GETS, and MAC component queries."""
        client = NetworkClient(
            string_values={
                (0x06, 0x00, 0x250E, 0x00, 16): "GATEWAY0",
                (0x06, 0x00, 0x2511, 0x00, 50): "wem.example.local",
            },
            mac_components=[0x00, 0x11, 0x22, 0xAA, 0xBB, 0xCC],
        )

        supported, static_data = await integration._async_probe_network_sensors(
            client
        )

        numeric_queries = {
            (param["key"], param["mi"], param["mx"], param["ox"], param["os"], param["vs"])
            for param in client.param_batches[0]
        }
        self.assertEqual(
            numeric_queries,
            {
                ("network_ip_mode", 0x06, 0x00, 0x2507, 0x00, 1),
                ("network_ip_address", 0x06, 0x00, 0x2508, 0x00, 4),
                ("network_subnet_mask", 0x06, 0x00, 0x2509, 0x00, 4),
                ("network_gateway", 0x06, 0x00, 0x250A, 0x00, 4),
                ("network_dns_server", 0x06, 0x00, 0x250B, 0x00, 4),
            },
        )
        self.assertEqual(
            {
                (call["mi"], call["mx"], call["ox"], call["os_val"], call["vs"])
                for call in client.string_calls
            },
            {
                (0x06, 0x00, 0x250E, 0x00, 16),
                (0x06, 0x00, 0x2511, 0x00, 50),
            },
        )
        self.assertEqual(
            {
                (param["key"], param["mi"], param["mx"], param["ox"], param["os"], param["vs"])
                for param in client.param_batches[1]
            },
            {
                (f"network_mac_component_{index}", 0x06, 0x00, 0x250C, index, 2)
                for index in range(1, 7)
            },
        )
        self.assertEqual(static_data["network_hostname"]["value_string"], "GATEWAY0")
        self.assertEqual(
            static_data["network_certificate_cn"]["value_string"],
            "wem.example.local",
        )
        self.assertEqual(
            static_data["network_mac_address"]["value_string"],
            "00-11-22-AA-BB-CC",
        )
        self.assertIn("network_mac_address", {item.key for item in supported})
        self.assertLessEqual(max(len(batch) for batch in client.param_batches), 6)

    async def test_network_probe_skips_empty_device_name(self) -> None:
        """Empty device-name strings should skip the optional diagnostic safely."""
        client = NetworkClient(
            string_values={(0x06, 0x00, 0x250E, 0x00, 16): "   "},
        )

        supported, static_data = await integration._async_probe_network_sensors(
            client
        )

        self.assertNotIn("network_hostname", static_data)
        self.assertNotIn("network_hostname", {item.key for item in supported})

    async def test_network_probe_skips_missing_mac_component(self) -> None:
        """Missing MAC components should skip the derived MAC entity safely."""
        client = NetworkClient(mac_components=[0x00, 0x11, 0x22, 0xAA, 0xBB])

        supported, static_data = await integration._async_probe_network_sensors(
            client
        )

        self.assertNotIn("network_mac_address", static_data)
        self.assertNotIn("network_mac_address", {item.key for item in supported})

    async def test_network_probe_skips_invalid_mac_component(self) -> None:
        """Out-of-range MAC components should skip the derived MAC entity safely."""
        client = NetworkClient(mac_components=[0x00, 0x11, 0x22, 0xAA, 0xBB, 0x100])

        supported, static_data = await integration._async_probe_network_sensors(
            client
        )

        self.assertNotIn("network_mac_address", static_data)
        self.assertNotIn("network_mac_address", {item.key for item in supported})

    async def test_network_static_data_is_not_polled_by_coordinator(self) -> None:
        """Network definitions should remain static and out of refresh batches."""
        network_defs = [
            item for item in sensors.NETWORK_SENSORS
            if item.key in {"network_ip_address", "network_mac_address"}
        ]
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=FakeClient(set()),
            sensor_definitions=network_defs,
            static_data={
                "network_ip_address": {
                    "value_int": 0x0A6401E6,
                    "value_hex": "0a6401e6",
                },
                "network_mac_address": {
                    "value_int": 0,
                    "value_hex": "001122aabbcc",
                    "value_string": "00-11-22-AA-BB-CC",
                },
            },
        )

        data = await coordinator._async_update_data()

        self.assertEqual(data["network_ip_address"]["value_int"], 0x0A6401E6)
        self.assertEqual(
            data["network_mac_address"]["value_string"],
            "00-11-22-AA-BB-CC",
        )
        self.assertEqual(coordinator.client.params, [])

    async def test_network_refresh_retains_cached_mac_on_later_failure(self) -> None:
        """Later MAC refresh failures should keep the last valid cached value."""
        async def empty_network_refresh() -> dict:
            return {}

        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=FakeClient(set()),
            sensor_definitions=[],
            static_data={
                "network_mac_address": {
                    "value_int": 0,
                    "value_hex": "001122aabbcc",
                    "value_string": "00-11-22-AA-BB-CC",
                },
            },
            network_refresh_callback=empty_network_refresh,
        )
        coordinator._last_network_refresh = datetime(2026, 6, 12, tzinfo=timezone.utc)

        refreshed = await coordinator.async_refresh_network_diagnostics(
            now=datetime(2026, 6, 12, 0, 11, tzinfo=timezone.utc)
        )

        self.assertFalse(refreshed)
        self.assertEqual(
            coordinator.static_data["network_mac_address"]["value_string"],
            "00-11-22-AA-BB-CC",
        )

    async def test_network_refresh_is_throttled_for_regular_updates(self) -> None:
        """Network refresh should run at most once per ten minutes."""
        calls = 0

        async def network_refresh() -> dict:
            nonlocal calls
            calls += 1
            return {"network_dns_server": {"value_int": 0x0A640001, "value_hex": "0a640001"}}

        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(),
            client=FakeClient(set()),
            sensor_definitions=[],
            static_data={},
            network_refresh_callback=network_refresh,
        )
        coordinator._last_network_refresh = datetime.now(timezone.utc)
        await coordinator._async_update_data()
        self.assertEqual(calls, 0)
        self.assertEqual(coordinator.client.params, [])

        coordinator._last_network_refresh = datetime(2026, 6, 12, tzinfo=timezone.utc)

        skipped = await coordinator.async_refresh_network_diagnostics(
            now=datetime(2026, 6, 12, 0, 9, 59, tzinfo=timezone.utc)
        )
        refreshed = await coordinator.async_refresh_network_diagnostics(
            now=datetime(2026, 6, 12, 0, 10, 1, tzinfo=timezone.utc)
        )

        self.assertFalse(skipped)
        self.assertTrue(refreshed)
        self.assertEqual(calls, 1)
        self.assertIn("network_dns_server", coordinator.static_data)

    async def test_network_refresh_runs_on_setup_and_reload_probe(self) -> None:
        """Setup/reload probes should immediately read network diagnostics."""
        setup_client = NetworkClient()
        reload_client = NetworkClient()

        await integration._async_probe_network_sensors(setup_client)
        await integration._async_probe_network_sensors(reload_client)

        self.assertEqual(len(setup_client.param_batches), 2)
        self.assertEqual(len(reload_client.param_batches), 2)

    async def test_snapshot_export_writes_json_and_csv_without_credentials(self) -> None:
        """Snapshot export should write local files without credentials."""
        sensor_def = next(
            item
            for item in sensors.WTC_SENSORS
            if item.key == "wtc_brennerstarts_gesamt"
        )
        coordinator = SimpleNamespace(
            data={sensor_def.key: {"value_int": 7, "value_hex": "0007"}},
            sensor_definitions=[sensor_def],
            experimental_wtc_registers=[],
            extended_experimental_wtc_registers=[],
        )
        entry = SimpleNamespace(
            entry_id="entry-123",
            data={
                "host": "wem-sg.local",
                "username": "admin",
                "password": "Admin123",
            },
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            hass = SimpleNamespace(
                config=SimpleNamespace(
                    path=lambda *parts: str(Path(tmpdir, *parts))
                )
            )

            paths = await integration._async_export_experimental_snapshot(
                hass,
                entry,
                coordinator,
            )

            json_text = Path(paths["json_path"]).read_text(encoding="utf-8")
            csv_text = Path(paths["csv_path"]).read_text(encoding="utf-8")
            payload = json.loads(json_text)
            self.assertEqual(payload["host_identifier"], "wem-sg.local")
            self.assertIn("wtc_brennerstarts_gesamt", json_text)
            self.assertIn("wtc_brennerstarts_gesamt", csv_text)
            self.assertNotIn("Admin123", json_text + csv_text)

    async def test_local_metadata_export_writes_systable_and_summary_without_credentials(self) -> None:
        """Metadata export should save raw metadata and a credential-free summary."""
        class MetadataClient:
            async def fetch_systable_csv(self) -> str:
                return "name;mi;mx\nPlattenwaermetauscher;0x02;0x00\n"

        coordinator = SimpleNamespace(
            client=MetadataClient(),
            heating_circuit_names={1: "Plattenwaermetauscher"},
        )
        entry = SimpleNamespace(
            entry_id="entry-123",
            data={
                "host": "wem-sg.local",
                "username": "admin",
                "password": "Admin123",
                "detected_heating_circuit_names": {"1": "Persisted HK1"},
            },
            options={},
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            hass = SimpleNamespace(
                config=SimpleNamespace(
                    path=lambda *parts: str(Path(tmpdir, *parts))
                )
            )

            paths = await integration._async_export_local_metadata(
                hass,
                entry,
                coordinator,
            )

            self.assertIn("systable_csv_path", paths)
            summary_text = Path(paths["summary_json_path"]).read_text(encoding="utf-8")
            self.assertIn("Plattenwaermetauscher", summary_text)
            self.assertNotIn("Admin123", summary_text)

    async def test_cleanup_retains_existing_device_even_when_probes_mark_it_inactive(
        self,
    ) -> None:
        """Probe-based cleanup must never remove existing registry records."""
        device = SimpleNamespace(
            id="device-1",
            config_entry_id="entry-123",
            identifiers={("weishaupt_wtc_lan", "entry-123_wtc_experimental")},
        )
        entries = [
            SimpleNamespace(
                entity_id="sensor.experimental",
                config_entry_id="entry-123",
            )
        ]
        entity_registry = EntityRegistry(entries)
        device_registry = DeviceRegistry(device)
        integration.er.async_get = lambda hass: entity_registry
        integration.dr.async_get = lambda hass: device_registry
        integration.er.async_entries_for_device = (
            lambda registry, device_id: list(registry.entries)
        )

        await integration._async_cleanup_inactive_devices(
            hass=object(),
            entry=SimpleNamespace(entry_id="entry-123"),
            inactive_suffixes={"wtc_experimental"},
        )

        self.assertEqual(entity_registry.removed, [])
        self.assertEqual(device_registry.removed, [])

    async def test_cleanup_skips_device_with_foreign_entities(self) -> None:
        """Cleanup should not remove devices containing unrelated entities."""
        device = SimpleNamespace(
            id="device-1",
            config_entry_id="entry-123",
            identifiers={("weishaupt_wtc_lan", "entry-123_wtc_experimental")},
        )
        entries = [
            SimpleNamespace(
                entity_id="sensor.foreign",
                config_entry_id="other-entry",
            )
        ]
        entity_registry = EntityRegistry(entries)
        device_registry = DeviceRegistry(device)
        integration.er.async_get = lambda hass: entity_registry
        integration.dr.async_get = lambda hass: device_registry
        integration.er.async_entries_for_device = (
            lambda registry, device_id: list(registry.entries)
        )

        await integration._async_cleanup_inactive_devices(
            hass=object(),
            entry=SimpleNamespace(entry_id="entry-123"),
            inactive_suffixes={"wtc_experimental"},
        )

        self.assertEqual(entity_registry.removed, [])
        self.assertEqual(device_registry.removed, [])

    async def test_cleanup_lookup_is_scoped_to_owning_config_entry(self) -> None:
        """A matching identifier in another entry must never be removed."""
        device = SimpleNamespace(
            id="foreign-device", config_entry_id="other-entry",
            identifiers={("weishaupt_wtc_lan", "entry-123_wtc_experimental")},
        )
        entity_registry = EntityRegistry([])
        device_registry = DeviceRegistry(device)
        integration.er.async_get = lambda hass: entity_registry
        integration.dr.async_get = lambda hass: device_registry
        integration.er.async_entries_for_device = lambda registry, device_id: []
        await integration._async_cleanup_inactive_devices(
            object(), SimpleNamespace(entry_id="entry-123"), {"wtc_experimental"}
        )
        self.assertEqual(device_registry.removed, [])
        self.assertEqual(entity_registry.removed, [])

    async def test_reenable_only_integration_disabled_default_entities(self) -> None:
        """Default-enabled diagnostics should be re-enabled only for integration-disabled entries."""
        entries = [
            SimpleNamespace(
                entity_id="sensor.date",
                unique_id="entry-123_sg_device_date",
                config_entry_id="entry-123",
                domain="sensor",
                platform="weishaupt_wtc_lan",
                disabled_by="integration",
            ),
            SimpleNamespace(
                entity_id="sensor.user_disabled",
                unique_id="entry-123_network_ip_address",
                config_entry_id="entry-123",
                domain="sensor",
                platform="weishaupt_wtc_lan",
                disabled_by="user",
            ),
        ]
        entity_registry = EntityRegistry(entries)
        integration.er.async_get = lambda hass: entity_registry

        await integration._async_reenable_integration_default_entities(
            object(),
            SimpleNamespace(entry_id="entry-123"),
            {"sg_device_date", "network_ip_address"},
        )

        self.assertEqual(entity_registry.updated, [("sensor.date", {"disabled_by": None})])
        self.assertIsNone(entries[0].disabled_by)
        self.assertEqual(entries[1].disabled_by, "user")

    def _hot_water_fixture(self, *modes, ack=True):
        definition = sensor_definition_by_key("sg_betriebsart_warmwasser")
        client = WriteQueueClient()
        client.read_parameters = AsyncMock(side_effect=[
            {} if raw is None else {definition.key: {"value_int": raw}}
            for raw in modes
        ])
        client.write_parameter = AsyncMock(return_value=ack)
        coordinator = integration.WeishauptDataUpdateCoordinator(
            hass=object(), client=client, sensor_definitions=[definition],
        )
        coordinator.data = {definition.key: {"value_int": 1}}
        self.addAsyncCleanup(coordinator.async_stop_pending_operations)
        return coordinator, client, definition

    def _hot_water_with_details(self):
        coordinator, client, mode = self._hot_water_fixture()
        status = "sg_status_warmwasser"
        setpoint = "sg_wwsolltemperatur_aktuell"
        coordinator.polled_sensor_definitions.extend(
            sensor_definition_by_key(key) for key in (status, setpoint)
        )
        coordinator.data.update({status: {"value_int": 1}, setpoint: {"value_int": 600}})
        coordinator._last_good_dynamic_data.update(coordinator.data)
        coordinator.data.update(self._clock_read_results())
        return coordinator, client, mode, status, setpoint

    async def test_hot_water_reads_real_details_before_full_refresh_in_both_directions(self):
        for before, target, state, temp in ((1, 2, 0, 80), (2, 1, 2, 450)):
            with self.subTest(target=target):
                coordinator, _, mode, status, setpoint = self._hot_water_with_details()
                coordinator.client = client = integration.WeishauptApiClient("test", "", "")
                header = "03002520020001"
                client._post = AsyncMock(side_effect=[
                    {"CAPI": {"NN": 1, "N01": {"VG": f"02{header}{before:02x}"}}},
                    {"CAPI": {"NN": 1, "N01": {"VG": f"04{header}{target:02x}"}}},
                    {"CAPI": {"NN": 1, "N01": {"VG": f"02{header}{target:02x}"}}},
                    {"CAPI": {"NN": 2,
                              "N01": {"VG": f"020300252c020002{temp:04x}"},
                              "N02": {"VG": f"0203002569020001{state:02x}"}}},
                ])
                with patch.object(
                    coordinator, "async_set_updated_data", wraps=coordinator.async_set_updated_data
                ) as publish:
                    await coordinator.async_enqueue_write(mode, target)
                    await asyncio.sleep(0)
                    self.assertEqual(coordinator.refresh_calls, 0)
                    self.assertEqual(publish.call_count, 2)
                    for call in publish.call_args_list:
                        for key, reading in self._clock_read_results().items():
                            self.assertEqual(call.args[0][key], reading)
                self.assertEqual(client._post.await_count, 4)
                self.assertEqual(client._post.await_args.args[0]["CAPI"], {
                    "NN": 2, "N01": {"VG": "010300256902000100"},
                    "N02": {"VG": "010300252c0200020000"},
                })
                for snapshot in (coordinator.data, await coordinator._async_update_data()):
                    self.assertEqual(snapshot[mode.key]["value_int"], target)
                    self.assertEqual(snapshot[status]["value_int"], state)
                    self.assertEqual(snapshot[setpoint]["value_int"], temp)
                await coordinator._post_write_refresh_task
                self.assertEqual(coordinator.refresh_calls, 1)

    async def test_hot_water_optional_detail_failure_keeps_confirmation_and_refresh(self):
        for details in (asyncio.TimeoutError(), {}, {"sg_status_warmwasser": {"value_int": 255},
                                                    "sg_wwsolltemperatur_aktuell": {"value_int": 0x8000}}):
            with self.subTest(details=details):
                coordinator, client, mode, status, setpoint = self._hot_water_with_details()
                client.read_parameters.side_effect = [
                    {mode.key: {"value_int": 1}}, {mode.key: {"value_int": 2}}, details,
                ]
                await coordinator.async_enqueue_write(mode, 2)
                await coordinator._post_write_refresh_task
                self.assertEqual(coordinator.refresh_calls, 1)
                client.write_parameter.assert_awaited_once()
                self.assertEqual(coordinator.data[mode.key]["value_int"], 2)
                self.assertEqual(coordinator.data[status]["value_int"], 1)
                self.assertEqual(coordinator.data[setpoint]["value_int"], 600)

    async def test_hot_water_no_early_detail_read_after_failed_ack(self):
        coordinator, client, mode, _, _ = self._hot_water_with_details()
        client.read_parameters.side_effect = [{mode.key: {"value_int": 1}}]
        client.write_parameter.return_value = False
        with self.assertRaises(integration.WeishauptApiError):
            await coordinator.async_enqueue_write(mode, 2)
        await coordinator._post_write_refresh_task
        client.read_parameters.assert_awaited_once()
        self.assertNotIn(mode.key, coordinator.data)
        for key, reading in self._clock_read_results().items():
            self.assertEqual(coordinator.data[key], reading)
        self.assertEqual(coordinator.refresh_calls, 1)

    async def test_hot_water_old_full_poll_cannot_revert_early_details(self):
        coordinator, client, mode, status, setpoint = self._hot_water_with_details()
        started, release = asyncio.Event(), asyncio.Event()
        old = dict(coordinator.data)

        async def old_poll(_params):
            started.set()
            await release.wait()
            return old

        client.read_parameters = old_poll
        poll = asyncio.create_task(coordinator._async_update_data())
        await asyncio.wait_for(started.wait(), 1)
        client.read_parameters = AsyncMock(side_effect=[
            {mode.key: {"value_int": 1}}, {mode.key: {"value_int": 2}},
            {status: {"value_int": 0}, setpoint: {"value_int": 80}},
        ])
        await coordinator.async_enqueue_write(mode, 2)
        await coordinator._post_write_refresh_task
        release.set()
        result = await asyncio.wait_for(poll, 1)
        self.assertEqual(result[mode.key]["value_int"], 2)
        self.assertEqual(result[status]["value_int"], 0)
        self.assertEqual(result[setpoint]["value_int"], 80)

    async def test_hot_water_slow_detail_read_does_not_block_full_poll(self):
        coordinator, client, mode, status, _ = self._hot_water_with_details()
        cancelled = asyncio.Event()

        async def read(params):
            if len(params) == 1:
                return {mode.key: {"value_int": 2 if client.write_parameter.await_count else 1}}
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        client.read_parameters = read
        await coordinator.async_enqueue_write(mode, 2)
        await asyncio.wait_for(coordinator._post_write_refresh_task, 1)
        self.assertTrue(cancelled.is_set())
        self.assertEqual(coordinator.data[status]["value_int"], 1)
        self.assertEqual(coordinator.refresh_calls, 1)
        self.assertFalse(coordinator._post_write_settling)

    async def test_new_write_discards_cancelled_hot_water_detail_reply(self):
        coordinator, client, mode, status, _ = self._hot_water_with_details()
        started = asyncio.Event()

        async def read(params):
            if len(params) == 1:
                return {mode.key: {"value_int": 2 if client.write_parameter.await_count else 1}}
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                # Model a transport that returns a response despite cancellation.
                return {status: {"value_int": 0}}

        client.read_parameters = read
        await coordinator.async_enqueue_write(mode, 2)
        await asyncio.wait_for(started.wait(), 1)
        previous = coordinator._post_write_refresh_task
        await coordinator.async_enqueue_write(sensor_definition_by_key("sg_systembetriebsart"), 3)
        await coordinator._write_debounce_task
        await asyncio.wait_for(previous, 1)
        await coordinator._post_write_refresh_task
        self.assertEqual(coordinator.data[status]["value_int"], 1)
        self.assertEqual(coordinator.refresh_calls, 1)

    async def test_hot_water_verifies_both_directions_through_the_api(self):
        """Exercise frame encoding, matching, queue and publication together."""
        for before, target in ((1, 2), (2, 1)):
            with self.subTest(target=target):
                coordinator, _, mode = self._hot_water_fixture()
                coordinator.data = {
                    mode.key: {"value_int": before},
                    "sg_device_clock_drift": {"value_int": 0},
                    "sg_pumpe_warmwasser": {"value_int": 0},
                }
                coordinator.client = client = integration.WeishauptApiClient("test", "", "")
                header = "03002520020001"
                get = "01" + header + "00"
                write = "03" + header + f"{target:02x}"
                client._post = AsyncMock(side_effect=[
                    {"CAPI": {"NN": 1, "N01": {"VG": vg}}} for vg in (
                        f"02{header}{before:02x}", f"04{header}{target:02x}",
                        f"02{header}{before:02x}", f"02{header}{target:02x}",
                    )
                ])
                with patch.object(
                    coordinator, "async_set_updated_data", wraps=coordinator.async_set_updated_data
                ) as publish:
                    await coordinator.async_enqueue_write(mode, target)
                    publish.assert_called_once()
                self.assertEqual(
                    [call.args[0]["CAPI"] for call in client._post.await_args_list],
                    [{"NN": 1, "N01": {"VG": vg}} for vg in (get, write, get, get)],
                )
                self.assertEqual(coordinator.data[mode.key]["value_int"], target)
                self.assertEqual(coordinator.data["sg_pumpe_warmwasser"]["value_int"], 0)
                self.assertNotIn("sg_device_clock_drift", coordinator.data)

    async def test_hot_water_ambiguous_preflight_never_reaches_set(self):
        for capi in (
            {"NN": 2, "N01": {"VG": "020300252002000101"},
             "N02": {"VG": "020300252002000102"}},
            {"NN": 0, "N01": {"VG": "020300252002000101"}},
            {"NN": 1, "N01": {"VG": "05030025200200020001"}},
            {"NN": 1, "N01": {"VG": "0203002520020001+1"}},
        ):
            with self.subTest(capi=capi):
                coordinator, _, mode = self._hot_water_fixture()
                coordinator.client = client = integration.WeishauptApiClient("test", "", "")
                client._post = AsyncMock(return_value={"CAPI": capi})
                with self.assertRaises(integration.WeishauptApiError):
                    await coordinator.async_enqueue_write(mode, 2)
                client._post.assert_awaited_once()
                self.assertEqual(client._post.await_args.args[0]["CAPI"]["N01"]["VG"],
                                 "010300252002000100")
                self.assertNotIn(mode.key, coordinator.data)

    async def test_hot_water_write_interrupted_does_not_retry_or_block_next_target(self):
        coordinator, client, mode = self._hot_water_fixture(1)
        other = sensor_definition_by_key("sg_systembetriebsart")
        client.write_parameter.side_effect = [
            coordinator_module.WeishauptConnectionError("lost ACK"), True,
        ]
        pending = asyncio.create_task(coordinator.async_enqueue_write(mode, 2))
        await asyncio.sleep(0)
        await coordinator.async_enqueue_write(other, 3)
        with self.assertRaises(integration.WeishauptApiError):
            await asyncio.wait_for(pending, timeout=1)
        self.assertNotIn(mode.key, coordinator.data)
        self.assertEqual(coordinator.data[other.key]["value_int"], 3)
        self.assertEqual(
            [call.kwargs["ox"] for call in client.write_parameter.await_args_list],
            [mode.ox, other.ox],
        )
        client.read_parameters.assert_awaited_once()

    async def test_hot_water_failed_retry_never_publishes_first_stale_reply(self):
        for last in (1, None, 0, 3, 255, True, 2.0, "2", asyncio.TimeoutError()):
            with self.subTest(last=last):
                coordinator, client, mode = self._hot_water_fixture()
                old = {mode.key: {"value_int": 1}}
                coordinator._last_good_dynamic_data.update(old)
                final = last if isinstance(last, Exception) else {mode.key: {"value_int": last}}
                client.read_parameters.side_effect = [old, old, final]
                with self.assertRaises(integration.WeishauptApiError):
                    await coordinator.async_enqueue_write(mode, 2)
                client.write_parameter.assert_awaited_once()
                self.assertEqual(client.read_parameters.await_count, 3)
                self.assertNotIn(mode.key, coordinator.data)
                self.assertNotIn(mode.key, coordinator._cached_data())

    async def test_hot_water_missing_after_disconnect_recovers_on_a_new_poll(self):
        coordinator, _, mode = self._hot_water_fixture()
        coordinator.client = client = integration.WeishauptApiClient("test", "", "")
        client._post = AsyncMock(side_effect=[
            {"CAPI": {"NN": 1, "N01": {"VG": "020300252002000101"}}},
            {"CAPI": {"NN": 1, "N01": {"VG": "040300252002000102"}}},
            coordinator_module.WeishauptConnectionError("offline"),
            coordinator_module.WeishauptConnectionError("offline"),
            {"CAPI": {"NN": 1, "N01": {"VG": "020300252002000102"}}},
        ])
        with self.assertRaises(integration.WeishauptApiError):
            await coordinator.async_enqueue_write(mode, 2)
        self.assertNotIn(mode.key, await coordinator._async_update_data())
        self.assertEqual(client._post.await_count, 4)
        await asyncio.wait_for(coordinator._post_write_refresh_task, timeout=1)
        self.assertEqual(coordinator.refresh_calls, 1)
        fresh = await coordinator._async_update_data()
        self.assertEqual(fresh[mode.key]["value_int"], 2)
        self.assertEqual(
            [call.args[0]["CAPI"]["N01"]["VG"][:2] for call in client._post.await_args_list],
            ["01", "03", "01", "01", "01"],
        )

    async def test_hot_water_address_cannot_bypass_queue_guards(self):
        coordinator, client, mode = self._hot_water_fixture()
        for definition, value in (
            (replace(mode, key="alias"), 2), (replace(mode, key="alias", vs=2), 2),
            (replace(mode, ox=0x2549), 1), (mode, True), (mode, 2.0),
        ):
            with self.subTest(definition=definition.key, value=value):
                with self.assertRaises(integration.WeishauptApiError):
                    await coordinator.async_enqueue_write(definition, value)
        self.assertFalse(coordinator._write_queue)
        client.write_parameter.assert_not_awaited()
        client.read_parameters.assert_not_awaited()

    async def test_hot_water_cancelled_before_set_does_not_send_late_command(self):
        coordinator, client, mode = self._hot_water_fixture()
        started, release = asyncio.Event(), asyncio.Event()

        async def preflight(_params):
            started.set()
            await release.wait()
            return {mode.key: {"value_int": 1}}

        client.read_parameters = preflight
        pending = asyncio.create_task(coordinator.async_enqueue_write(mode, 2))
        await asyncio.wait_for(started.wait(), timeout=1)
        pending.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await pending
        release.set()
        await asyncio.wait_for(coordinator._write_debounce_task, timeout=1)
        client.write_parameter.assert_not_awaited()
        self.assertIsNone(coordinator._ww_result)

    async def test_hot_water_cancelled_after_set_still_verifies_without_resending(self):
        coordinator, client, mode = self._hot_water_fixture()
        started, release = asyncio.Event(), asyncio.Event()

        async def read(_params):
            if not client.write_parameter.await_count:
                return {mode.key: {"value_int": 1}}
            started.set()
            await release.wait()
            return {mode.key: {"value_int": 2}}

        client.read_parameters = read
        pending = asyncio.create_task(coordinator.async_enqueue_write(mode, 2))
        await asyncio.wait_for(started.wait(), timeout=1)
        pending.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await pending
        with self.assertRaises(integration.WeishauptApiError):
            await coordinator.async_enqueue_write(mode, 1)
        release.set()
        await asyncio.wait_for(coordinator._write_debounce_task, timeout=1)
        client.write_parameter.assert_awaited_once()
        self.assertEqual(coordinator.data[mode.key]["value_int"], 2)

    async def test_hot_water_ack_then_stale_read_retries_only_the_read(self):
        coordinator, client, definition = self._hot_water_fixture(1, 1, 2)
        await coordinator.async_enqueue_write(definition, 2)
        client.write_parameter.assert_awaited_once_with(
            mi=3, mx=0, ox=0x2520, os_val=2, vs=1, value_int=2,
        )
        self.assertEqual(client.read_parameters.await_count, 3)
        for args in client.read_parameters.await_args_list:
            self.assertEqual(args.args[0], [dict(
                key=definition.key, mi=3, mx=0, ox=0x2520, os=2, vs=1,
            )])
        self.assertEqual(coordinator.data[definition.key]["value_int"], 2)

    async def test_hot_water_already_set_skips_set(self):
        coordinator, client, definition = self._hot_water_fixture(1)
        await coordinator.async_enqueue_write(definition, 1)
        client.write_parameter.assert_not_awaited()

    async def test_hot_water_preflight_rejects_missing_or_unknown_mode(self):
        for raw in (None, 0, 3, 255):
            coordinator, client, definition = self._hot_water_fixture(raw)
            with self.assertRaises(integration.WeishauptApiError):
                await coordinator.async_enqueue_write(definition, 2)
            client.write_parameter.assert_not_awaited()
            self.assertNotIn(definition.key, coordinator.data)

    async def test_hot_water_unconfirmed_write_raises_without_retrying_set(self):
        for ack, responses in ((False, [1]), (True, [1, 1, 1]), (True, [1, None, None])):
            coordinator, client, definition = self._hot_water_fixture(*responses, ack=ack)
            with self.assertRaises(integration.WeishauptApiError):
                await coordinator.async_enqueue_write(definition, 2)
            client.write_parameter.assert_awaited_once()
            self.assertNotEqual(coordinator.data.get(definition.key, {}).get("value_int"), 2)

    async def test_hot_water_freshness_and_no_overlapping_commands(self):
        coordinator, client, definition = self._hot_water_fixture(1, None, 2, 1)
        coordinator.data = await coordinator._async_update_data()
        self.assertIn(definition.key, coordinator.data)
        coordinator.data = await coordinator._async_update_data()
        self.assertNotIn(definition.key, coordinator.data)
        with self.assertRaises(integration.WeishauptApiError):
            await coordinator.async_enqueue_write(definition, 0)
        first = asyncio.create_task(coordinator.async_enqueue_write(definition, 1))
        await asyncio.sleep(0)
        with self.assertRaises(integration.WeishauptApiError):
            await coordinator.async_enqueue_write(definition, 2)
        await asyncio.wait_for(first, timeout=1)
        self.assertEqual(coordinator.data[definition.key]["value_int"], 1)
        self.assertEqual(client.write_parameter.await_count, 1)

    async def test_hot_water_unload_releases_waiter(self):
        coordinator, client, definition = self._hot_water_fixture(1)
        pending = asyncio.create_task(coordinator.async_enqueue_write(definition, 2))
        await asyncio.sleep(0)
        await coordinator.async_stop_pending_operations()
        with self.assertRaises(integration.WeishauptApiError):
            await asyncio.wait_for(pending, timeout=1)
        client.write_parameter.assert_not_awaited()

    async def test_hot_water_poll_started_before_write_cannot_revert_readback(self):
        coordinator, client, definition = self._hot_water_fixture()
        started, release = asyncio.Event(), asyncio.Event()

        async def old_poll(_params):
            started.set()
            await release.wait()
            return {definition.key: {"value_int": 1}}

        client.read_parameters = old_poll
        poll = asyncio.create_task(coordinator._async_update_data())
        await started.wait()
        client.read_parameters = AsyncMock(side_effect=[
            {definition.key: {"value_int": raw}} for raw in (1, 2)
        ])
        await coordinator.async_enqueue_write(definition, 2)
        release.set()
        result = await poll
        self.assertEqual(result[definition.key]["value_int"], 2)

    async def test_poll_delayed_in_network_diagnostics_yields_to_hot_water(self):
        coordinator, client, mode = self._hot_water_fixture(1, 2)
        started, release = asyncio.Event(), asyncio.Event()

        async def diagnostics():
            started.set()
            await release.wait()
            return {}

        coordinator.network_refresh_callback = diagnostics
        poll = asyncio.create_task(coordinator._async_update_data())
        await asyncio.wait_for(started.wait(), timeout=1)
        await coordinator.async_enqueue_write(mode, 2)
        release.set()
        result = await asyncio.wait_for(poll, timeout=1)
        self.assertEqual(result[mode.key]["value_int"], 2)
        self.assertEqual(client.read_parameters.await_count, 2)

    async def test_old_poll_cannot_reenable_unconfirmed_mode(self):
        coordinator, client, mode = self._hot_water_fixture()
        started, release = asyncio.Event(), asyncio.Event()

        async def old_poll(_params):
            started.set()
            await release.wait()
            return {mode.key: {"value_int": 1}}

        client.read_parameters = old_poll
        poll = asyncio.create_task(coordinator._async_update_data())
        await asyncio.wait_for(started.wait(), timeout=1)
        client.read_parameters = AsyncMock(side_effect=[
            {mode.key: {"value_int": 1}}, {}, {},
        ])
        with self.assertRaises(integration.WeishauptApiError):
            await coordinator.async_enqueue_write(mode, 2)
        release.set()
        self.assertNotIn(mode.key, await asyncio.wait_for(poll, timeout=1))
        self.assertNotIn(mode.key, coordinator._cached_data())

    async def test_stale_poll_cannot_revert_other_ack_in_same_hot_water_queue(self):
        coordinator, client, mode = self._hot_water_fixture()
        other = sensor_definition_by_key("sg_systembetriebsart")
        pump = sensor_definition_by_key("sg_pumpe_warmwasser")
        coordinator.polled_sensor_definitions.extend([other, pump])
        started, release = asyncio.Event(), asyncio.Event()

        async def old_poll(_params):
            started.set()
            await release.wait()
            return {
                mode.key: {"value_int": 1}, other.key: {"value_int": 1},
                pump.key: {"value_int": 0},
            }

        client.read_parameters = old_poll
        poll = asyncio.create_task(coordinator._async_update_data())
        await asyncio.wait_for(started.wait(), timeout=1)
        client.read_parameters = AsyncMock(side_effect=[
            {mode.key: {"value_int": raw}} for raw in (1, 2)
        ])
        await coordinator.async_enqueue_write(other, 3)
        await coordinator.async_enqueue_write(mode, 2)
        release.set()
        result = await asyncio.wait_for(poll, timeout=1)
        self.assertEqual(result[mode.key]["value_int"], 2)
        self.assertEqual(result[other.key]["value_int"], 3)
        self.assertEqual(result[pump.key]["value_int"], 0)

    async def test_hot_water_unload_during_readback_aborts_confirmation(self):
        coordinator, client, mode = self._hot_water_fixture()
        started = asyncio.Event()

        async def read(_params):
            if not client.write_parameter.await_count:
                return {mode.key: {"value_int": 1}}
            started.set()
            await asyncio.Event().wait()

        client.read_parameters = read
        pending = asyncio.create_task(coordinator.async_enqueue_write(mode, 2))
        await asyncio.wait_for(started.wait(), timeout=1)
        await coordinator.async_stop_pending_operations()
        with self.assertRaises(integration.WeishauptApiError):
            await asyncio.wait_for(pending, timeout=1)
        client.write_parameter.assert_awaited_once()
        self.assertEqual(coordinator.data[mode.key]["value_int"], 1)
        self.assertEqual(coordinator.refresh_calls, 0)

    async def test_setup_preserves_legacy_hk_sensors_and_user_names(self) -> None:
        """Even obsolete HK2/HK3 sensor records belong to the user."""
        entries = [
            SimpleNamespace(
                entity_id=f"sensor.my_{key}", unique_id=f"entry-123_{key}",
                config_entry_id="entry-123", domain="sensor",
                platform=integration.DOMAIN, name=f"My {key}", disabled_by="user",
            )
            for key in ("hk_betriebsart_vorgabe", "hk3_betriebsart_vorgabe")
        ]
        registry = EntityRegistry(entries)
        before = [vars(item).copy() for item in entries]
        hass = SimpleNamespace(
            data={}, config_entries=SimpleNamespace(async_forward_entry_setups=AsyncMock())
        )
        entry = SimpleNamespace(
            entry_id="entry-123", options={},
            data={"host": "test", "username": "u", "password": "p"},
        )
        client = SimpleNamespace(
            test_connection=AsyncMock(return_value=True),
            fetch_systable_csv=AsyncMock(return_value=None),
            read_parameters=AsyncMock(return_value={}),
        )
        with (
            patch.object(integration, "WeishauptApiClient", return_value=client),
            patch.object(integration, "async_get_clientsession", return_value=None),
            patch.object(integration.er, "async_get", return_value=registry, create=True),
            patch.object(integration, "_require_known_device_response"),
            patch.object(integration, "_async_detect_heating_circuit", return_value=integration.ProbeStatus.PRESENT),
            patch.object(integration, "_async_detect_device_group", return_value=integration.ProbeStatus.PRESENT),
            patch.object(integration, "_async_probe_network_sensors", return_value=([], {})),
            patch.object(integration, "_async_register_services"),
            patch.object(integration.WeishauptDataUpdateCoordinator, "async_config_entry_first_refresh", new=AsyncMock(), create=True),
        ):
            self.assertTrue(await integration.async_setup_entry(hass, entry))
        self.assertEqual(registry.removed, [])
        self.assertEqual(registry.updated, [])
        self.assertEqual([vars(item) for item in registry.entries], before)


class WarmwasserSwitchDefinitionTests(unittest.TestCase):
    """Permanent hot-water on/off definition (MI 0x03 / OX 0x2520)."""

    def _definition(self):
        matches = [
            sensor_def
            for sensor_def in sensors.SG_SENSORS
            if sensor_def.key == "sg_betriebsart_warmwasser"
        ]
        self.assertEqual(len(matches), 1)
        return matches[0]

    def test_address_and_value_map(self) -> None:
        sensor_def = self._definition()
        self.assertEqual(
            (sensor_def.mi, sensor_def.mx, sensor_def.ox, sensor_def.os, sensor_def.vs),
            (0x03, 0x00, 0x2520, 0x02, 1),
        )
        self.assertEqual(sensor_def.value_map, {1: "Ein", 2: "Aus"})
        self.assertTrue(sensor_def.poll)

    def test_switch_is_grouped_with_warm_water_and_not_a_select(self) -> None:
        heating_circuits = sys.modules[
            "custom_components.weishaupt_wtc_lan.heating_circuits"
        ]
        sensor_def = self._definition()
        self.assertIn(sensor_def.key, heating_circuits.SWITCH_SENSOR_KEYS)
        self.assertEqual(heating_circuits.device_suffix_for_sensor(sensor_def), "ww")
        self.assertFalse(
            heating_circuits.is_writable_operating_mode_definition(sensor_def)
        )

    def test_switch_platform_is_registered(self) -> None:
        self.assertIn("switch", integration.PLATFORMS)


if __name__ == "__main__":
    unittest.main()
