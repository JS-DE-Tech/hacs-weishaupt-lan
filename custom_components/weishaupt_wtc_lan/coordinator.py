"""DataUpdateCoordinator for Weishaupt WTC."""

from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    WeishauptApiClient,
    WeishauptApiError,
    WeishauptConnectionError,
)
from .clock import CLOCK_DATA_KEYS, CLOCK_KEYS, clock_from_poll
from .const import CMD_RESPONSE, WW_MODE_ADDRESS
from .const import DOMAIN, DEFAULT_SCAN_INTERVAL, MIN_SCAN_INTERVAL, MAX_SCAN_INTERVAL
from .heating_circuits import build_polled_sensor_definitions, is_plausible_presence_value
from .sensors import (
    WW_BETRIEBSART_MAP,
    WW_MODE_KEY,
    ExperimentalWtcRegister,
    WeishauptSensorDefinition,
)

_LOGGER = logging.getLogger(__name__)

NETWORK_REFRESH_INTERVAL = timedelta(minutes=10)
WRITE_DEBOUNCE_SECONDS = 0.75
POST_WRITE_SETTLE_SECONDS = 10
WW_DETAIL_KEYS = frozenset({"sg_status_warmwasser", "sg_wwsolltemperatur_aktuell"})

DEBUG_STATE_KEYS = {
    "sg_betriebsart_hk1_vorgabe",
    "sg_betriebsart_hk1_aktuell",
    "sg_status_hk1",
    "hk_betriebsart_vorgabe",
    "hk_betriebsart_aktuell",
    "hk_status",
    "hk3_betriebsart_vorgabe",
    "hk3_betriebsart_aktuell",
    "hk3_status",
    "sg_systembetriebsart",
    "wtc_anlagendruck",
    "wtc_abgastemperatur",
    "wtc_kesseltemperatur",
    "wtc_ruecklauftemperatur",
    "wtc_volumenstrom_vpt",
    "wtc_vorlaufsolltemperatur",
}


def _read_param(sensor: WeishauptSensorDefinition) -> dict[str, Any]:
    """Use the same address and size rules for targeted and full reads."""
    param = {
        "key": sensor.key,
        "mi": sensor.mi,
        "mx": sensor.mx,
        "ox": sensor.ox,
        "os": sensor.os,
        "vs": sensor.vs,
    }
    if sensor.request_vs is not None:
        param["request_vs"] = sensor.request_vs
    return param


@dataclass(frozen=True)
class _QueuedWrite:
    """One queued writable target update."""

    key: str
    mi: int
    mx: int
    ox: int
    os: int
    vs: int
    value_int: int

    @property
    def address(self) -> tuple[int, int, int, int, int]:
        """Return the register-address tuple used for queue coalescing."""
        return (self.mi, self.mx, self.ox, self.os, self.vs)


class WeishauptDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator to manage fetching data from Weishaupt device."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: WeishauptApiClient,
        scan_interval: int = 30,
        sensor_definitions: list[WeishauptSensorDefinition] | None = None,
        active_heating_circuits: list[int] | None = None,
        heating_circuit_names: dict[int, str] | None = None,
        logical_device_names: dict[str, str] | None = None,
        active_device_groups: set[str] | None = None,
        experimental_wtc_registers: list[ExperimentalWtcRegister] | None = None,
        extended_experimental_wtc_registers: list[ExperimentalWtcRegister] | None = None,
        static_data: dict[str, Any] | None = None,
        network_refresh_callback: Callable[[], Awaitable[dict[str, Any]]] | None = None,
    ) -> None:
        """Initialize the coordinator."""
        try:
            scan_interval = int(scan_interval)
        except (TypeError, ValueError):
            scan_interval = DEFAULT_SCAN_INTERVAL
        scan_interval = max(MIN_SCAN_INTERVAL, min(MAX_SCAN_INTERVAL, scan_interval))
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.sensor_definitions = sensor_definitions or []
        self.polled_sensor_definitions = build_polled_sensor_definitions(
            self.sensor_definitions
        )
        self.active_heating_circuits = active_heating_circuits or [1]
        self.heating_circuit_names = heating_circuit_names or {}
        self.logical_device_names = logical_device_names or {}
        self.active_device_groups = active_device_groups or set()
        self.experimental_wtc_registers = experimental_wtc_registers or []
        self.extended_experimental_wtc_registers = (
            extended_experimental_wtc_registers or []
        )
        self.static_data = static_data or {}
        self.network_refresh_callback = network_refresh_callback
        self._last_network_refresh = (
            datetime.now(timezone.utc) if network_refresh_callback is not None else None
        )
        self._last_good_dynamic_data: dict[str, Any] = {}
        self._stopped = False
        self._ww_result: asyncio.Future[bool] | None = None
        self._write_generations: dict[str, int] = {}
        self._write_lock = asyncio.Lock()
        self._write_queue: OrderedDict[
            tuple[int, int, int, int, int], _QueuedWrite
        ] = OrderedDict()
        self._writes_in_flight = 0
        self._write_drain_active = False
        self._write_debounce_task: asyncio.Task | None = None
        self._post_write_refresh_task: asyncio.Task | None = None
        self._post_write_settling = False

    async def async_stop_pending_operations(self) -> None:
        """Stop queued writes and delayed refreshes before an entry is discarded."""
        async with self._write_lock:
            self._stopped = True
            self._write_queue.clear()
            if self._ww_result is not None and not self._ww_result.done():
                self._ww_result.set_result(False)
            self._post_write_settling = False
            tasks = [task for task in (self._write_debounce_task, self._post_write_refresh_task)
                     if task is not None and not task.done()]
            for task in tasks:
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        async with self._write_lock:
            self._write_debounce_task = None
            self._post_write_refresh_task = None
            self._write_drain_active = False

    async def async_enqueue_write(
        self,
        sensor_def: WeishauptSensorDefinition,
        value_int: int,
    ) -> None:
        """Queue a writable target update for debounced serialized delivery."""
        confirmation = None
        queued = _QueuedWrite(
            key=sensor_def.key,
            mi=sensor_def.mi,
            mx=sensor_def.mx,
            ox=sensor_def.ox,
            os=sensor_def.os,
            vs=sensor_def.vs,
            value_int=value_int,
        )
        async with self._write_lock:
            if self._stopped:
                raise WeishauptApiError("Integration has been unloaded")
            if queued.key == WW_MODE_KEY or queued.address[:4] == WW_MODE_ADDRESS[:4]:
                if (
                    queued.key != WW_MODE_KEY
                    or queued.address != WW_MODE_ADDRESS
                    or type(value_int) is not int
                    or value_int not in WW_BETRIEBSART_MAP
                    or self._ww_result is not None
                ):
                    raise WeishauptApiError("Invalid or pending hot-water command")
                confirmation = self._ww_result = asyncio.get_running_loop().create_future()
            # No new poll can start until the queue drains and settles.
            # Invalidate this target in polls that already passed that check.
            self._write_generations[queued.key] = (
                self._write_generations.get(queued.key, 0) + 1
            )
            self._write_queue[queued.address] = queued
            self._cancel_post_write_refresh_locked()
            self._schedule_write_debounce_locked()

        # A cancelled caller cancels its future, not the independent queue
        # worker. After dispatch we still need the readback even if it leaves.
        if confirmation is not None and not await confirmation:
            raise WeishauptApiError("Hot-water command was not confirmed")

    def _schedule_write_debounce_locked(self) -> None:
        """Schedule or reset the short write debounce task."""
        if self._stopped or self._write_drain_active:
            return
        if self._write_debounce_task is not None and not self._write_debounce_task.done():
            self._write_debounce_task.cancel()
        self._write_debounce_task = asyncio.create_task(
            self._async_flush_write_queue_after_debounce()
        )

    def _cancel_post_write_refresh_locked(self) -> None:
        """Cancel a pending delayed post-write refresh."""
        if (
            self._post_write_refresh_task is not None
            and not self._post_write_refresh_task.done()
        ):
            self._post_write_refresh_task.cancel()
        self._post_write_refresh_task = None
        self._post_write_settling = False

    async def _async_flush_write_queue_after_debounce(self) -> None:
        """Wait for coalescing, then drain queued writes one at a time."""
        try:
            await asyncio.sleep(WRITE_DEBOUNCE_SECONDS)
            async with self._write_lock:
                self._write_drain_active = True
            await self._async_drain_write_queue()
        except asyncio.CancelledError:
            raise

    async def _async_drain_write_queue(self) -> None:
        """Send queued writes serially and schedule one delayed refresh."""
        refresh_hot_water = False
        while True:
            async with self._write_lock:
                if self._stopped or not self._write_queue:
                    self._write_debounce_task = None
                    self._write_drain_active = False
                    self._schedule_post_write_refresh_locked(refresh_hot_water)
                    return
                _, queued = self._write_queue.popitem(last=False)
                self._writes_in_flight += 1

            success = False
            try:
                if queued.key == WW_MODE_KEY:
                    success = await self._async_confirm_hot_water(queued)
                else:
                    success = await self._async_send_write(queued)
                    if success:
                        self._apply_acknowledged_target_value(queued)
                if not success:
                    _LOGGER.warning("Write not confirmed for %s", queued.key)
            except Exception:
                _LOGGER.warning("Queued write failed for %s", queued.key, exc_info=True)
            finally:
                async with self._write_lock:
                    if queued.key == WW_MODE_KEY:
                        refresh_hot_water = success
                        if self._ww_result is not None and not self._ww_result.done():
                            self._ww_result.set_result(success)
                        self._ww_result = None
                    self._writes_in_flight -= 1

    async def _async_send_write(self, queued: _QueuedWrite) -> bool:
        return await self.client.write_parameter(
            mi=queued.mi, mx=queued.mx, ox=queued.ox, os_val=queued.os,
            vs=queued.vs, value_int=queued.value_int,
        )

    async def _async_confirm_hot_water(self, queued: _QueuedWrite) -> bool:
        """Require a fresh valid mode, a matching ACK and a settled readback."""
        param = dict(key=queued.key, mi=queued.mi, mx=queued.mx, ox=queued.ox,
                     os=queued.os, vs=queued.vs)

        confirmation = self._ww_result
        if confirmation is None or confirmation.cancelled():
            return False

        async def read_mode(phase: str) -> dict[str, Any] | None:
            # read_parameters validates the entire address and payload length.
            result = (await self.client.read_parameters([param])).get(queued.key)
            raw = result.get("value_int") if result else None
            _LOGGER.debug("Hot-water mode %s: raw=%s target=%s", phase, raw, queued.value_int)
            if type(raw) is int and raw in WW_BETRIEBSART_MAP:
                return result
            return None

        confirmed = None
        try:
            current = await read_mode("preflight")
            if current is None or self._stopped:
                return False
            if confirmation.cancelled() or current["value_int"] == queued.value_int:
                confirmed = current
                return not confirmation.cancelled()
            _LOGGER.debug("Hot-water mode SET: target=%s", queued.value_int)
            acknowledged = await self._async_send_write(queued)
            _LOGGER.debug("Hot-water mode ACK: accepted=%s", acknowledged)
            if not acknowledged:
                return False
            # One stale read was reported after an ACK. Retry only the GET.
            delays = (POST_WRITE_SETTLE_SECONDS, POST_WRITE_SETTLE_SECONDS / 2)
            for attempt, delay in enumerate(delays, start=1):
                await asyncio.sleep(delay)
                observed = await read_mode(f"readback {attempt}")
                if observed and observed["value_int"] == queued.value_int:
                    confirmed = observed
                    return True
            return False
        finally:
            if not self._stopped:
                # A failed second GET must not promote the first stale reply.
                self._publish_target(queued.key, confirmed)

    def _schedule_post_write_refresh_locked(self, refresh_hot_water: bool) -> None:
        """Schedule exactly one quiet-period refresh after the last write."""
        if self._stopped:
            return
        if (
            self._post_write_refresh_task is not None
            and not self._post_write_refresh_task.done()
        ):
            self._post_write_refresh_task.cancel()
        self._post_write_settling = True
        self._post_write_refresh_task = asyncio.create_task(
            self._async_request_refresh_after_write_settle(refresh_hot_water)
        )

    async def _async_refresh_hot_water_details(self) -> None:
        """Read the actual status and active setpoint independently of the mode."""
        sensors = [s for s in self.polled_sensor_definitions if s.key in WW_DETAIL_KEYS]
        if not sensors:
            return
        results = await self.client.read_parameters([_read_param(s) for s in sensors])
        if self._stopped or asyncio.current_task() is not self._post_write_refresh_task:
            return
        details = {}
        for sensor in sensors:
            data = results.get(sensor.key, {})
            raw = data.get("value_int")
            if type(raw) is not int or not is_plausible_presence_value(sensor, data):
                continue
            if sensor.value_map is not None and raw not in sensor.value_map:
                continue
            details[sensor.key] = data
        if details:
            _LOGGER.debug("Early hot-water refresh: %s", sorted(details))
            self._last_good_dynamic_data.update(details)
            self.async_set_updated_data({**(self.data or {}), **details})

    async def _async_request_refresh_after_write_settle(self, refresh_hot_water: bool) -> None:
        """Use the existing quiet period for a small GET without delaying the full poll."""
        try:
            loop = asyncio.get_running_loop()
            deadline = loop.time() + POST_WRITE_SETTLE_SECONDS
            if refresh_hot_water:
                try:
                    async with asyncio.timeout_at(deadline):
                        await self._async_refresh_hot_water_details()
                except Exception:  # A failed optional GET must not prevent the full poll.
                    _LOGGER.warning("Early hot-water refresh failed", exc_info=True)
            if asyncio.current_task() is not self._post_write_refresh_task:
                return
            await asyncio.sleep(max(0, deadline - loop.time()))
            self._post_write_settling = False
            if not self._stopped:
                await self.async_request_refresh()
        finally:
            async with self._write_lock:
                if asyncio.current_task() is self._post_write_refresh_task:
                    self._post_write_refresh_task = None
                    self._post_write_settling = False

    def _apply_acknowledged_target_value(self, queued: _QueuedWrite) -> None:
        """Update coordinator data optimistically after a strictly validated ACK."""
        value_hex = f"{queued.value_int:0{queued.vs * 2}x}"
        data = {
            "vg": (
                f"{CMD_RESPONSE:02x}{queued.mi:02x}{queued.mx:02x}"
                f"{queued.ox:04x}{queued.os:02x}{queued.vs:04x}{value_hex}"
            ),
            "cmd": CMD_RESPONSE,
            "mi": queued.mi,
            "mx": queued.mx,
            "ox": queued.ox,
            "os": queued.os,
            "vs": queued.vs,
            "value_hex": value_hex,
            "value_int": queued.value_int,
        }
        self._publish_target(queued.key, data)

    def _publish_target(self, key: str, data: dict[str, Any] | None) -> None:
        """Publish a single target or invalidate it until a fresh poll."""
        updated = dict(self.data or {})
        if data is None:
            self._last_good_dynamic_data.pop(key, None)
            updated.pop(key, None)
        else:
            self._last_good_dynamic_data[key] = data
            updated[key] = data
        self.async_set_updated_data(self._between_polls(updated))

    def _between_polls(self, values: dict[str, Any]) -> dict[str, Any]:
        """Hold the last complete date/time for display until the next real poll."""
        # A write or skipped poll did not sample the clock. Never mix components
        # across samples or advertise a fresh timestamp/drift measurement here.
        current = self.data or {}
        result = {k: v for k, v in values.items() if k not in CLOCK_DATA_KEYS}
        if all(key in current for key in CLOCK_KEYS):
            result.update((key, current[key]) for key in CLOCK_KEYS)
        return result

    async def _writes_pending_or_settling(self) -> bool:
        """Return True when polling should yield cached data instead of reading."""
        async with self._write_lock:
            return (
                bool(self._write_queue)
                or self._writes_in_flight > 0
                or self._write_drain_active
                or (
                    self._write_debounce_task is not None
                    and not self._write_debounce_task.done()
                )
                or self._post_write_settling
            )

    def _cached_data(self) -> dict[str, Any]:
        """Return static data plus the last good dynamic values."""
        if self._last_good_dynamic_data:
            return self._between_polls({**self.static_data, **self._last_good_dynamic_data})
        return self._between_polls(self.data or self.static_data)

    async def async_refresh_network_diagnostics(
        self,
        *,
        force: bool = False,
        now: datetime | None = None,
    ) -> bool:
        """Refresh cached network diagnostics when due."""
        if self._stopped or self.network_refresh_callback is None:
            return False
        now = now or datetime.now(timezone.utc)
        if (
            not force
            and self._last_network_refresh is not None
            and now - self._last_network_refresh < NETWORK_REFRESH_INTERVAL
        ):
            return False

        try:
            network_data = await self.network_refresh_callback()
        except Exception:  # noqa: BLE001 - keep heating refresh stable on optional diagnostics failure.
            _LOGGER.debug("Network diagnostics refresh failed", exc_info=True)
            self._last_network_refresh = now
            return False

        if network_data:
            self.static_data.update(network_data)
            _LOGGER.debug(
                "Updated cached network diagnostics: keys=%s",
                sorted(network_data),
            )
        else:
            _LOGGER.debug("Network diagnostics refresh returned no values")
        self._last_network_refresh = now
        return bool(network_data)

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from the Weishaupt device."""
        if self._stopped:
            return self._cached_data()
        if await self._writes_pending_or_settling():
            _LOGGER.debug(
                "Skipping coordinator poll while writes are pending or settling"
            )
            return self._cached_data()

        generations = self._write_generations.copy()
        await self.async_refresh_network_diagnostics()
        if self._stopped or generations != self._write_generations:
            _LOGGER.debug("Skipping poll after unload or write during network diagnostics")
            return self._cached_data()
        params = [_read_param(sensor) for sensor in self.polled_sensor_definitions]
        for register in self.experimental_wtc_registers:
            params.append(
                {
                    "key": register.key,
                    "mi": register.mi,
                    "mx": register.mx,
                    "ox": register.ox,
                    "os": register.os,
                    "vs": register.vs,
                }
            )
        for register in self.extended_experimental_wtc_registers:
            params.append(
                {
                    "key": register.key,
                    "mi": register.mi,
                    "mx": register.mx,
                    "ox": register.ox,
                    "os": register.os,
                    "vs": register.vs,
                }
            )

        try:
            started = datetime.now(timezone.utc)
            results = await self.client.read_parameters(params)
            finished = datetime.now(timezone.utc)
        except WeishauptConnectionError as err:
            raise UpdateFailed(f"Connection error: {err}") from err
        except WeishauptApiError as err:
            raise UpdateFailed(f"API error: {err}") from err

        failed_batches = getattr(self.client, "last_read_failed_batches", 0)
        if failed_batches:
            _LOGGER.warning(
                "Weishaupt refresh completed with %s failed read batch(es); retaining last good values where available",
                failed_batches,
            )
        # A slow multi-batch poll can overlap several different writes. Keep
        # independent measurements, including zeros, but never revert a target.
        superseded = {
            key for key, generation in self._write_generations.items()
            if generation != generations.get(key)
        }
        if WW_MODE_KEY in superseded:
            # The earlier poll may also contain pre-switch status and setpoint.
            superseded.update(WW_DETAIL_KEYS)
        if superseded:
            _LOGGER.debug("Ignoring superseded poll targets: %s", sorted(superseded))
            results = {k: v for k, v in results.items() if k not in superseded}
        if WW_MODE_KEY not in superseded:
            # Missing mode data must never leave a cached switch actionable.
            self._last_good_dynamic_data.pop(WW_MODE_KEY, None)
        # Cached values are useful for heating measurements, but mixing two
        # clock samples can change the date or create a fictitious offset.
        self._last_good_dynamic_data.update(
            (key, value) for key, value in results.items() if key not in CLOCK_DATA_KEYS
        )
        config = getattr(self.hass, "config", None)
        clock = clock_from_poll(results, started, finished, getattr(config, "time_zone", None))

        definitions_by_key = {
            sensor_def.key: sensor_def for sensor_def in self.polled_sensor_definitions
        }
        for key in DEBUG_STATE_KEYS:
            sensor_def = definitions_by_key.get(key)
            if sensor_def is None:
                continue
            data = self._last_good_dynamic_data.get(key)
            if data is None:
                _LOGGER.debug(
                    "Coordinator refresh missing key=%s MI=0x%02x MX=0x%02x OX=0x%04x OS=0x%02x VS=%s",
                    key,
                    sensor_def.mi,
                    sensor_def.mx,
                    sensor_def.ox,
                    sensor_def.os,
                    sensor_def.vs,
                )
                continue
            _LOGGER.debug(
                "Coordinator refresh key=%s MI=0x%02x MX=0x%02x OX=0x%04x OS=0x%02x VS=%s response VG=%s raw_value_hex=%s raw_value_int=%s",
                key,
                sensor_def.mi,
                sensor_def.mx,
                sensor_def.ox,
                sensor_def.os,
                sensor_def.vs,
                data.get("vg", ""),
                data.get("value_hex", ""),
                data.get("value_int"),
            )

        return {**self.static_data, **self._last_good_dynamic_data, **clock}
