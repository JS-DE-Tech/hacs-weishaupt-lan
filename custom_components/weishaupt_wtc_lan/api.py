"""API client for Weishaupt WTC CanApiJson protocol."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any

import aiohttp

from .const import (
    API_ENDPOINT,
    CMD_ACK,
    CMD_ERROR,
    CMD_GET,
    CMD_GET_STRING,
    CMD_RESPONSE,
    CMD_RESPONSE_STRING,
    CMD_SET,
    SRC_DDC,
    WW_MODE_ADDRESS,
)

_LOGGER = logging.getLogger(__name__)

REQUEST_ID = "12345678"
# Some WEM-SG gateways reject otherwise valid reads at N06 (#19).
MAX_PARAMS_PER_REQUEST = 5
MIN_REQUEST_GAP_SECONDS = 0.3
SYSTABLE_PATH = "/sd/systable.csv"


VG_ADDRESS_FIELDS = ("mi", "mx", "ox", "os", "vs")


class WeishauptApiError(Exception):
    """Exception for Weishaupt API errors."""


class WeishauptConnectionError(WeishauptApiError):
    """Exception for connection errors."""


class WeishauptAuthError(WeishauptApiError):
    """Exception for authentication errors."""


class ProbeStatus:
    """Presence probe result values."""

    PRESENT = "present"
    ABSENT = "absent"
    UNKNOWN = "unknown"


def build_vg_frame(cmd: int, mi: int, mx: int, ox: int, os_val: int, vs: int) -> str:
    """Build a VG hex frame string for a CanApiJson request.

    Format: CM(1B) MI(1B) MX(1B) OX(2B) OS(1B) VS(2B)
    """
    return f"{cmd:02x}{mi:02x}{mx:02x}{ox:04x}{os_val:02x}{vs:04x}00"


def build_read_vg(mi: int, mx: int, ox: int, os_val: int, vs: int) -> str:
    """Build a VG read request frame (CMD=0x01 GET)."""
    # For read, we pad with zeros for the value area
    padding = "00" * vs
    return f"{CMD_GET:02x}{mi:02x}{mx:02x}{ox:04x}{os_val:02x}{vs:04x}{padding}"


def build_read_string_vg(mi: int, mx: int, ox: int, os_val: int, vs: int = 64) -> str:
    """Build a VG string read request frame."""
    padding = "00" * vs
    return f"{CMD_GET_STRING:02x}{mi:02x}{mx:02x}{ox:04x}{os_val:02x}{vs:04x}{padding}"


def build_write_vg(
    mi: int, mx: int, ox: int, os_val: int, vs: int, value_hex: str
) -> str:
    """Build a VG write request frame (CMD=0x03 SET) including value area."""
    return f"{CMD_SET:02x}{mi:02x}{mx:02x}{ox:04x}{os_val:02x}{vs:04x}{value_hex}"


def parse_vg_response(vg: str) -> dict[str, Any]:
    """Parse a VG response frame.

    Returns dict with keys: cmd, mi, mx, ox, os, vs, value_hex, value_int
    """
    if not isinstance(vg, str) or not re.fullmatch(r"[0-9A-Fa-f]+", vg):
        raise WeishauptApiError("Invalid VG hex data")
    if len(vg) < 16:
        raise WeishauptApiError(f"VG frame too short: {vg}")

    cmd = int(vg[0:2], 16)
    mi = int(vg[2:4], 16)
    mx = int(vg[4:6], 16)
    ox = int(vg[6:10], 16)
    os_val = int(vg[10:12], 16)
    vs = int(vg[12:16], 16)

    value_hex = vg[16:]
    value_int = int(value_hex, 16) if value_hex else 0

    return {
        "vg": vg,
        "cmd": cmd,
        "mi": mi,
        "mx": mx,
        "ox": ox,
        "os": os_val,
        "vs": vs,
        "value_hex": value_hex,
        "value_int": value_int,
    }


def parse_string_vg_response(vg: str) -> dict[str, Any]:
    """Parse a VG string response frame and decode the NUL-terminated payload."""
    parsed = parse_vg_response(vg)
    value_hex = parsed.get("value_hex", "")
    try:
        value_bytes = bytes.fromhex(value_hex)
    except ValueError as err:
        raise WeishauptApiError(f"Invalid string VG payload: {vg}") from err
    value_bytes = value_bytes.split(b"\x00", 1)[0]
    parsed["value_string"] = value_bytes.decode("utf-8", errors="replace").strip()
    return parsed


def _param_address(param: dict[str, Any]) -> tuple[int, int, int, int, int]:
    """Return the VG address tuple for a requested parameter."""
    return tuple(int(param[field]) for field in VG_ADDRESS_FIELDS)


def _parsed_address(parsed: dict[str, Any]) -> tuple[int, int, int, int, int]:
    """Return the VG address tuple for a parsed response."""
    return tuple(int(parsed[field]) for field in VG_ADDRESS_FIELDS)


def _format_address(values: dict[str, Any]) -> str:
    """Format a VG address for diagnostic logging."""
    return (
        f"MI=0x{int(values['mi']):02x} "
        f"MX=0x{int(values['mx']):02x} "
        f"OX=0x{int(values['ox']):04x} "
        f"OS=0x{int(values['os']):02x} "
        f"VS={int(values['vs'])}"
    )


def _response_frame_keys(response_capi: dict[str, Any]) -> list[str]:
    """Return response frame keys in numeric order, excluding NN."""
    return sorted(
        (
            key
            for key in response_capi
            if key.startswith("N") and key[1:].isdigit()
        ),
        key=lambda item: int(item[1:]),
    )


def _single_frame_reply(capi: dict[str, Any]) -> bool:
    """Reject ambiguous replies to a dedicated mode GET or SET."""
    return (
        str(capi.get("NN", 1)) in ("1", "01")
        and _response_frame_keys(capi) == ["N01"]
    )


class WeishauptApiClient:
    """Client to interact with Weishaupt WTC CanApiJson API."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        """Initialize the API client."""
        self._host = host
        self._username = username
        self._password = password
        self._session = session
        self._own_session = session is None
        self._base_url = f"http://{host}{API_ENDPOINT}"
        self._request_lock = asyncio.Lock()
        self._last_request_completed: float | None = None
        self.last_read_failed_batches = 0

    async def _wait_for_request_slot_locked(self) -> None:
        """Respect the minimum inter-request gap while holding the request lock."""
        if self._last_request_completed is None:
            return
        elapsed = time.monotonic() - self._last_request_completed
        remaining = MIN_REQUEST_GAP_SECONDS - elapsed
        if remaining > 0:
            await asyncio.sleep(remaining)

    async def _ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session."""
        if self._session is None or self._session.closed:
            auth = aiohttp.BasicAuth(self._username, self._password)
            self._session = aiohttp.ClientSession(auth=auth)
            self._own_session = True
        return self._session

    async def close(self) -> None:
        """Close the session."""
        if self._own_session and self._session and not self._session.closed:
            await self._session.close()

    async def _post(self, payload: dict) -> dict:
        """Post a JSON payload to the Weishaupt device."""
        async with self._request_lock:
            await self._wait_for_request_slot_locked()
            session = await self._ensure_session()
            headers = {
                "Connection": "keep-alive",
                "Referer": f"http://{self._host}/",
                "Content-Type": "application/json",
            }

            try:
                async with session.post(
                    self._base_url,
                    json=payload,
                    headers=headers,
                    auth=aiohttp.BasicAuth(self._username, self._password),
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as response:
                    if response.status == 401:
                        raise WeishauptAuthError(
                            "Authentication failed. Check username/password."
                        )
                    if response.status != 200:
                        raise WeishauptApiError(
                            f"Unexpected HTTP status: {response.status}"
                        )
                    return await response.json(content_type=None)
            except aiohttp.ClientConnectorError as err:
                raise WeishauptConnectionError(
                    f"Cannot connect to Weishaupt device at {self._host}: {err}"
                ) from err
            except asyncio.TimeoutError as err:
                raise WeishauptConnectionError(
                    f"Timeout connecting to Weishaupt device at {self._host}"
                ) from err
            finally:
                self._last_request_completed = time.monotonic()

    async def fetch_systable_csv(self) -> str | None:
        """Fetch the read-only device system table if the web UI exposes it."""
        async with self._request_lock:
            await self._wait_for_request_slot_locked()
            session = await self._ensure_session()
            url = f"http://{self._host}{SYSTABLE_PATH}"
            headers = {
                "Connection": "keep-alive",
                "Referer": f"http://{self._host}/",
            }

            try:
                async with session.get(
                    url,
                    headers=headers,
                    auth=aiohttp.BasicAuth(self._username, self._password),
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as response:
                    if response.status == 401:
                        raise WeishauptAuthError(
                            "Authentication failed. Check username/password."
                        )
                    if response.status != 200:
                        _LOGGER.debug(
                            "systable.csv unavailable from device: HTTP %s",
                            response.status,
                        )
                        return None
                    return await response.text(errors="replace")
            except aiohttp.ClientConnectorError as err:
                _LOGGER.debug("Cannot fetch systable.csv from %s: %s", self._host, err)
                return None
            except asyncio.TimeoutError:
                _LOGGER.debug("Timeout fetching systable.csv from %s", self._host)
                return None
            finally:
                self._last_request_completed = time.monotonic()

    async def test_connection(self) -> bool:
        """Test if we can connect and authenticate to the device."""
        # Try reading a simple register (Betriebsart HK1 - reg 100)
        vg = build_read_vg(mi=0x02, mx=0x00, ox=0x2533, os_val=0x02, vs=0x01)
        payload = {
            "ID": REQUEST_ID,
            "SRC": SRC_DDC,
            "CAPI": {"NN": 1, "N01": {"VG": vg}},
        }
        try:
            result = await self._post(payload)
            return bool(result and "CAPI" in result)
        except WeishauptApiError:
            raise
        except Exception as err:
            _LOGGER.error("Connection test failed: %s", err)
            return False

    async def read_parameters(self, params: list[dict[str, int]]) -> dict[str, Any]:
        """Read multiple parameters from the device.

        Args:
            params: Each parameter has mi, mx, ox, os, vs and a unique key.
                Optional request_vs overrides the GET size and padding only.
                Matching uses the full address including the expected vs.

        Returns:
            Dict mapping key -> parsed response value dict
        """
        results = {}
        failed_batches = 0

        # Split into batches of MAX_PARAMS_PER_REQUEST
        for batch_start in range(0, len(params), MAX_PARAMS_PER_REQUEST):
            batch = params[batch_start : batch_start + MAX_PARAMS_PER_REQUEST]
            capi = {"NN": len(batch)}
            address_to_param = {_param_address(param): param for param in batch}
            request_vgs: dict[str, str] = {}
            matched_keys: set[str] = set()

            for i, param in enumerate(batch):
                request_vs = param.get("request_vs")
                vg = build_read_vg(
                    mi=param["mi"],
                    mx=param["mx"],
                    ox=param["ox"],
                    os_val=param["os"],
                    vs=param["vs"] if request_vs is None else request_vs,
                )
                capi[f"N{i + 1:02d}"] = {"VG": vg}
                request_vgs[param["key"]] = vg
                _LOGGER.debug(
                    "Read request %s key=%s %s VG=%s",
                    f"N{i + 1:02d}",
                    param.get("key", ""),
                    _format_address(param),
                    vg,
                )

            payload = {
                "ID": REQUEST_ID,
                "SRC": SRC_DDC,
                "CAPI": capi,
            }

            try:
                response = await self._post(payload)
            except WeishauptApiError as err:
                _LOGGER.error("Failed to read batch: %s", err)
                failed_batches += 1
                continue

            if not response:
                _LOGGER.warning("Empty response from device for payload: %s", payload)
                failed_batches += 1
                continue

            if not isinstance(response, dict) or not isinstance(response.get("CAPI"), dict):
                _LOGGER.warning("Missing or invalid CAPI in response: %s", response)
                failed_batches += 1
                continue

            response_capi = response["CAPI"]
            if (
                len(batch) == 1
                and WW_MODE_ADDRESS in address_to_param
                and not _single_frame_reply(response_capi)
            ):
                failed_batches += 1
                continue
            seen_mode = False
            for response_key in _response_frame_keys(response_capi):
                frame = response_capi[response_key]
                vg_str = frame.get("VG") if isinstance(frame, dict) else None
                if not isinstance(vg_str, str) or not vg_str:
                    _LOGGER.debug("No VG in response for %s", response_key)
                    continue

                try:
                    parsed = parse_vg_response(vg_str)
                except (ValueError, WeishauptApiError) as err:
                    _LOGGER.debug(
                        "Failed to parse VG response for %s: %s",
                        response_key,
                        err,
                    )
                    continue

                # Never let the last of multiple mode frames decide a switch.
                # CM05 may carry a two-byte error code regardless of GET size.
                if (
                    WW_MODE_ADDRESS in address_to_param
                    and _parsed_address(parsed)[:4] == WW_MODE_ADDRESS[:4]
                ):
                    if seen_mode:
                        key = address_to_param[WW_MODE_ADDRESS]["key"]
                        results.pop(key, None)
                        matched_keys.discard(key)
                        continue
                    seen_mode = True

                # Check for error response
                if parsed["cmd"] == CMD_ERROR:
                    _LOGGER.debug(
                        "Error response for %s %s response VG=%s raw_value_hex=%s raw_value_int=%s",
                        response_key,
                        _format_address(parsed),
                        vg_str,
                        parsed.get("value_hex", ""),
                        parsed.get("value_int"),
                    )
                    continue

                # Check it's a proper response
                if parsed["cmd"] == CMD_RESPONSE:
                    # An empty payload is not a valid zero. Check the actual
                    # bytes here, leaving string reads and write ACKs alone.
                    if len(parsed["value_hex"]) != 2 * parsed["vs"]:
                        _LOGGER.debug("Invalid numeric response length for %s", response_key)
                        continue
                    param = address_to_param.get(_parsed_address(parsed))
                    if param is None:
                        _LOGGER.debug(
                            "Unmatched read response %s %s response VG=%s raw_value_hex=%s raw_value_int=%s",
                            response_key,
                            _format_address(parsed),
                            vg_str,
                            parsed.get("value_hex", ""),
                            parsed.get("value_int"),
                        )
                        continue

                    results[param["key"]] = parsed
                    matched_keys.add(param["key"])
                    _LOGGER.debug(
                        "Read response %s key=%s %s response VG=%s raw_value_hex=%s raw_value_int=%s",
                        response_key,
                        param["key"],
                        _format_address(parsed),
                        vg_str,
                        parsed.get("value_hex", ""),
                        parsed.get("value_int"),
                    )

            for param in batch:
                if param["key"] not in matched_keys:
                    _LOGGER.debug(
                        "Missing read response for key=%s %s request VG=%s",
                        param["key"],
                        _format_address(param),
                        request_vgs.get(param["key"], ""),
                    )

        self.last_read_failed_batches = failed_batches
        return results

    async def read_string_parameter(
        self,
        mi: int,
        mx: int,
        ox: int,
        os_val: int,
        vs: int = 64,
    ) -> dict[str, Any] | None:
        """Read one string parameter if the device supports string GET."""
        vg = build_read_string_vg(mi=mi, mx=mx, ox=ox, os_val=os_val, vs=vs)
        payload = {
            "ID": REQUEST_ID,
            "SRC": SRC_DDC,
            "CAPI": {"NN": 1, "N01": {"VG": vg}},
        }

        try:
            response = await self._post(payload)
        except WeishauptApiError as err:
            _LOGGER.debug("String read failed: %s", err)
            return None

        if not response or "CAPI" not in response:
            return None
        vg_str = response["CAPI"].get("N01", {}).get("VG", "")
        if not vg_str:
            return None

        try:
            parsed = parse_string_vg_response(vg_str)
        except (ValueError, WeishauptApiError) as err:
            _LOGGER.debug("Failed to parse string VG response: %s", err)
            return None

        if parsed["cmd"] != CMD_RESPONSE_STRING:
            return None
        expected = (mi, mx, ox, os_val, vs)
        if _parsed_address(parsed) != expected:
            _LOGGER.debug(
                "String read response address mismatch: expected=%s got=%s",
                expected,
                _parsed_address(parsed),
            )
            return None
        return parsed

    async def has_heating_circuit(self, mx: int) -> bool:
        """Return True when an external heating circuit answers a probe read.

        External EM-HK modules use MI=0x02 and MX=0x01 for HK2, MX=0x02 for
        HK3. A circuit is considered present only when the device returns a
        normal CMD_RESPONSE for the Betriebsart Vorgabe register.
        """
        key = f"_probe_hk_mx_{mx}"
        results = await self.read_parameters(
            [
                {
                    "key": key,
                    "mi": 0x02,
                    "mx": mx,
                    "ox": 0x2533,
                    "os": 0x02,
                    "vs": 1,
                }
            ]
        )
        return key in results

    async def probe_parameter(
        self,
        mi: int,
        mx: int,
        ox: int,
        os_val: int,
        vs: int,
    ) -> tuple[str, dict[str, Any] | None]:
        """Probe one register and classify the response for device detection."""
        vg = build_read_vg(mi=mi, mx=mx, ox=ox, os_val=os_val, vs=vs)
        payload = {
            "ID": REQUEST_ID,
            "SRC": SRC_DDC,
            "CAPI": {"NN": 1, "N01": {"VG": vg}},
        }

        try:
            response = await self._post(payload)
        except WeishauptApiError as err:
            _LOGGER.debug("Presence probe failed: %s", err)
            return ProbeStatus.UNKNOWN, None

        if not response or "CAPI" not in response:
            return ProbeStatus.UNKNOWN, None

        response_capi = response["CAPI"]
        vg_str = response_capi.get("N01", {}).get("VG", "")
        if not vg_str:
            return ProbeStatus.UNKNOWN, None

        try:
            parsed = parse_vg_response(vg_str)
        except (ValueError, WeishauptApiError) as err:
            _LOGGER.debug("Failed to parse presence probe response: %s", err)
            return ProbeStatus.UNKNOWN, None

        if parsed["cmd"] == CMD_RESPONSE:
            return ProbeStatus.PRESENT, parsed
        if parsed["cmd"] == CMD_ERROR:
            return ProbeStatus.ABSENT, parsed
        return ProbeStatus.UNKNOWN, parsed

    async def write_parameter(
        self,
        mi: int,
        mx: int,
        ox: int,
        os_val: int,
        vs: int,
        value_int: int,
    ) -> bool:
        """Write a single parameter value to the device.

        Returns True on success, False on failure.
        """
        # Encode value_int as big-endian hex with vs bytes
        value_hex = f"{value_int:0{vs * 2}x}"
        vg = build_write_vg(
            mi=mi, mx=mx, ox=ox, os_val=os_val, vs=vs, value_hex=value_hex
        )

        payload = {
            "ID": REQUEST_ID,
            "SRC": SRC_DDC,
            "CAPI": {"NN": 1, "N01": {"VG": vg}},
        }

        try:
            response = await self._post(payload)
        except WeishauptApiError as err:
            _LOGGER.error("Failed to write parameter: %s", err)
            raise

        if not response:
            _LOGGER.debug("Empty response from device for write request")
            return False

        if not isinstance(response, dict) or not isinstance(response.get("CAPI"), dict):
            _LOGGER.debug("Missing or invalid CAPI in write response")
            return False

        response_capi = response["CAPI"]
        is_mode = (mi, mx, ox, os_val, vs) == WW_MODE_ADDRESS
        if is_mode and not _single_frame_reply(response_capi):
            _LOGGER.debug("Ambiguous hot-water write response")
            return False

        frame = response_capi.get("N01")
        vg_str = frame.get("VG") if isinstance(frame, dict) else None
        if not isinstance(vg_str, str) or not vg_str:
            _LOGGER.debug("No valid VG in write response for N01")
            return False

        try:
            parsed = parse_vg_response(vg_str)
        except (ValueError, WeishauptApiError) as err:
            _LOGGER.debug("Failed to parse VG write response: %s", err)
            return False

        if parsed["cmd"] == CMD_ERROR:
            _LOGGER.debug("Error response for write VG")
            return False

        if parsed["cmd"] != CMD_ACK:
            _LOGGER.debug(
                "Unexpected write response command 0x%02x for MI=0x%02x MX=0x%02x OX=0x%04x",
                parsed["cmd"],
                mi,
                mx,
                ox,
            )
            return False

        expected = {
            "mi": mi,
            "mx": mx,
            "ox": ox,
            "os": os_val,
            "vs": vs,
        }
        mismatches = [
            field for field, value in expected.items() if parsed.get(field) != value
        ]
        if mismatches:
            _LOGGER.debug(
                "Write ACK address mismatch for MI=0x%02x MX=0x%02x OX=0x%04x fields=%s",
                mi,
                mx,
                ox,
                ",".join(mismatches),
            )
            return False

        # Header-only ACKs do not echo a value. When a mode echo exists it
        # must contain exactly one byte, even if a longer integer compares equal.
        if parsed["value_hex"] and (
            parsed["value_int"] != value_int
            or (is_mode and len(parsed["value_hex"]) != 2 * vs)
        ):
            _LOGGER.debug(
                "Write ACK value mismatch for MI=0x%02x MX=0x%02x OX=0x%04x",
                mi,
                mx,
                ox,
            )
            return False

        return True
