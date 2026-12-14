"""Unit tests for Weishaupt API batching and response isolation."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types
import unittest
import asyncio

REAL_ASYNCIO_SLEEP = asyncio.sleep


REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = REPO_ROOT / "custom_components" / "weishaupt_wtc_lan"


aiohttp_stub = types.ModuleType("aiohttp")


class ClientConnectorError(Exception):
    """Minimal aiohttp connector error."""


class BasicAuth:
    """Minimal aiohttp auth stub."""

    def __init__(self, login: str, password: str) -> None:
        self.login = login
        self.password = password


class ClientTimeout:
    """Minimal aiohttp timeout stub."""

    def __init__(self, total: int | None = None) -> None:
        self.total = total


class ClientSession:
    """Minimal aiohttp session stub."""

    closed = False

    async def close(self) -> None:
        """Close the stub session."""


aiohttp_stub.ClientConnectorError = ClientConnectorError
aiohttp_stub.BasicAuth = BasicAuth
aiohttp_stub.ClientTimeout = ClientTimeout
aiohttp_stub.ClientSession = ClientSession
sys.modules.setdefault("aiohttp", aiohttp_stub)


def load_module(module_name: str, file_path: Path):
    """Load a package module from a file."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


custom_components_pkg = types.ModuleType("custom_components")
custom_components_pkg.__path__ = [str(REPO_ROOT / "custom_components")]
sys.modules.setdefault("custom_components", custom_components_pkg)

integration_pkg = types.ModuleType("custom_components.weishaupt_wtc_lan")
integration_pkg.__path__ = [str(PACKAGE_ROOT)]
sys.modules.setdefault("custom_components.weishaupt_wtc_lan", integration_pkg)

load_module("custom_components.weishaupt_wtc_lan.const", PACKAGE_ROOT / "const.py")
api = load_module("custom_components.weishaupt_wtc_lan.api", PACKAGE_ROOT / "api.py")


class SequenceResponseClient(api.WeishauptApiClient):
    """API client test double returning one response per request."""

    def __init__(self, responses: list[dict | None]) -> None:
        super().__init__("wem-sg", "admin", "Admin123")
        self.responses = list(responses)
        self.payloads: list[dict] = []

    async def _post(self, payload: dict) -> dict | None:
        """Capture the payload and return the next configured response."""
        self.payloads.append(payload)
        return self.responses.pop(0)


class FakeJsonResponse:
    """Minimal aiohttp response object."""

    status = 200

    async def json(self, content_type=None):
        """Return a valid CanApiJson response."""
        return {"CAPI": {"NN": 0}}


class FakePostContext:
    """Async context manager recording concurrent request attempts."""

    def __init__(self, session) -> None:
        self.session = session

    async def __aenter__(self):
        self.session.active_requests += 1
        self.session.max_active_requests = max(
            self.session.max_active_requests,
            self.session.active_requests,
        )
        await REAL_ASYNCIO_SLEEP(0.01)
        return FakeJsonResponse()

    async def __aexit__(self, exc_type, exc, tb):
        self.session.active_requests -= 1
        return False


class FakeSession:
    """Minimal aiohttp session recording post calls."""

    closed = False

    def __init__(self) -> None:
        self.active_requests = 0
        self.max_active_requests = 0
        self.posts = 0

    def post(self, *args, **kwargs):
        """Return a fake post context."""
        self.posts += 1
        return FakePostContext(self)


def capi_batch_response(vgs: list[str | None]) -> dict:
    """Build a CanApiJson batch response."""
    capi = {"NN": len(vgs)}
    for index, frame in enumerate(vgs, start=1):
        if frame is not None:
            capi[f"N{index:02d}"] = {"VG": frame}
    return {"CAPI": capi}


def vg_with_value(
    cmd: int, mi: int, mx: int, ox: int, os_val: int, vs: int, value: int
) -> str:
    """Build a response VG frame with value bytes."""
    return (
        f"{cmd:02x}{mi:02x}{mx:02x}{ox:04x}{os_val:02x}"
        f"{vs:04x}{value:0{vs * 2}x}"
    )


def params(count: int) -> list[dict[str, int | str]]:
    """Return synthetic read parameters."""
    return [
        {
            "key": f"key_{index}",
            "mi": 0x09,
            "mx": 0x01,
            "ox": 0x2600 + index,
            "os": 0x02,
            "vs": 2,
        }
        for index in range(count)
    ]


class ApiClientTests(unittest.IsolatedAsyncioTestCase):
    """Test CanApiJson read behavior."""

    async def test_captured_combustion_responses_exclude_device_errors(self) -> None:
        """Real CM05 frames must never become valid zero/one combustion readings."""
        raw_frames = [
            "020700253900000130", "020700253a0000015b",
            "020700257900000130", "020700257a00000113",
            "050700253d0000020001", "050700257b0000020001",
        ]
        requested = [
            {"key": key, "mi": 7, "mx": 0, "ox": ox, "os": 0, "vs": size}
            for key, ox, size in (
                ("actual", 0x2539, 1), ("base", 0x253A, 1),
                ("target", 0x2579, 1), ("start", 0x257A, 1),
                ("offset", 0x253D, 2), ("flame_time", 0x257B, 1),
            )
        ]
        client = SequenceResponseClient([
            capi_batch_response(list(reversed(raw_frames[:5]))),
            capi_batch_response(raw_frames[5:]),
        ])
        result = await client.read_parameters(requested)
        self.assertEqual({key: value["value_int"] for key, value in result.items()},
                         {"actual": 48, "base": 91, "target": 48, "start": 19})
        self.assertEqual([payload["CAPI"]["NN"] for payload in client.payloads], [5, 1])
        for payload in client.payloads:
            for key, value in payload["CAPI"].items():
                if key != "NN":
                    self.assertTrue(value["VG"].startswith("01"))

    async def test_wtc_power_mixed_get_sizes_and_zero(self) -> None:
        """A two-byte pump GET expects only one response byte (#14)."""
        requested = [
            {"key": "burner", "mi": 7, "mx": 0, "ox": 0x2542, "os": 0, "vs": 2},
            {"key": "watts", "mi": 9, "mx": 1, "ox": 0x261B, "os": 2, "vs": 1, "request_vs": 2},
            {"key": "percent", "mi": 9, "mx": 1, "ox": 0x2619, "os": 2, "vs": 1},
        ]
        client = SequenceResponseClient([
            capi_batch_response(["020901261902000132", "020901261b0200010b", "02070025420000020621"]),
            capi_batch_response(["02070025420000020000", "020901261b02000100"]),
            capi_batch_response(["020901261b020002000b", "020901261b020001000b", "020901261b0000010b"]),
        ])
        result = await client.read_parameters(requested)
        self.assertEqual(
            {key: frame["value_int"] for key, frame in result.items()},
            {"burner": 1569, "watts": 11, "percent": 50},
        )
        self.assertEqual(client.payloads[0]["CAPI"]["N02"]["VG"], "010901261b0200020000")
        zero = await client.read_parameters(requested[:2])
        self.assertEqual({key: value["value_int"] for key, value in zero.items()},
                         {"burner": 0, "watts": 0})
        self.assertEqual(await client.read_parameters(requested[1:2]), {})

    async def test_post_calls_are_serialized(self) -> None:
        """Concurrent _post calls should run one HTTP request at a time."""
        session = FakeSession()
        client = api.WeishauptApiClient("wem-sg", "admin", "Admin123", session=session)
        original_gap = api.MIN_REQUEST_GAP_SECONDS
        api.MIN_REQUEST_GAP_SECONDS = 0
        try:
            await asyncio.gather(client._post({"one": 1}), client._post({"two": 2}))
        finally:
            api.MIN_REQUEST_GAP_SECONDS = original_gap

        self.assertEqual(session.posts, 2)
        self.assertEqual(session.max_active_requests, 1)

    async def test_post_respects_minimum_request_gap(self) -> None:
        """A request should wait for the remaining configured inter-request gap."""
        session = FakeSession()
        client = api.WeishauptApiClient("wem-sg", "admin", "Admin123", session=session)
        original_gap = api.MIN_REQUEST_GAP_SECONDS
        api.MIN_REQUEST_GAP_SECONDS = 0.02
        client._last_request_completed = api.time.monotonic() - 0.005
        sleeps: list[float] = []
        original_sleep = api.asyncio.sleep

        async def fake_sleep(seconds: float) -> None:
            sleeps.append(seconds)

        api.asyncio.sleep = fake_sleep
        try:
            await client._post({"ID": "12345678"})
        finally:
            api.asyncio.sleep = original_sleep
            api.MIN_REQUEST_GAP_SECONDS = original_gap

        self.assertEqual(len(sleeps), 1)
        self.assertGreater(sleeps[0], 0)
        self.assertLessEqual(sleeps[0], 0.02)

    async def test_read_batches_never_use_sixth_slot(self) -> None:
        """Simulate a WEM-SG returning CM05/0001 for N06 (#19)."""
        requested = params(13)
        requested[5].update(ox=0x2619, vs=1)
        batch_sizes = []

        class SixthSlotClient(SequenceResponseClient):
            async def _post(self, payload):
                request = payload["CAPI"]
                batch_sizes.append(request["NN"])
                frames = []
                for index in range(1, request["NN"] + 1):
                    vg = request[f"N{index:02d}"]["VG"]
                    if index == 6:
                        frames.append(f"{api.CMD_ERROR:02x}" + vg[2:12] + "00020001")
                    else:
                        size = int(vg[12:16], 16)
                        frames.append(f"{api.CMD_RESPONSE:02x}" + vg[2:16] + f"{50:0{size*2}x}")
                return capi_batch_response(frames)

        client = SixthSlotClient([])
        results = await client.read_parameters(requested)
        self.assertEqual(set(results), {param["key"] for param in requested}, batch_sizes)
        self.assertEqual(batch_sizes, [5, 5, 3])
        self.assertEqual(client.last_read_failed_batches, 0)
        self.assertTrue(all(result["value_int"] == 50 for result in results.values()))
        self.assertEqual(api.MIN_REQUEST_GAP_SECONDS, 0.3)

    async def test_read_parameters_splits_batches_at_five_dense_frames(self) -> None:
        """Read batches should contain no more than five densely numbered frames."""
        requested = params(7)
        frames = [
            vg_with_value(api.CMD_RESPONSE, p["mi"], p["mx"], p["ox"], p["os"], p["vs"], 2)
            for p in requested
        ]
        client = SequenceResponseClient([
            capi_batch_response(frames[:5]),
            capi_batch_response(frames[5:]),
        ])

        result = await client.read_parameters(requested)

        self.assertEqual(len(result), 7)
        self.assertEqual([p["CAPI"]["NN"] for p in client.payloads], [5, 2])
        self.assertEqual(list(client.payloads[0]["CAPI"]), ["NN", "N01", "N02", "N03", "N04", "N05"])
        self.assertEqual(list(client.payloads[1]["CAPI"]), ["NN", "N01", "N02"])

    async def test_cmd_error_does_not_discard_valid_frames_or_zero(self) -> None:
        """One CMD_ERROR should not discard valid responses in the same batch."""
        requested = params(6)
        response_frames = [
            vg_with_value(api.CMD_RESPONSE, 0x09, 0x01, 0x2600, 0x02, 2, 149),
            vg_with_value(api.CMD_ERROR, 0x09, 0x01, 0x2601, 0x02, 2, 0),
            vg_with_value(api.CMD_RESPONSE, 0x09, 0x01, 0x2602, 0x02, 2, 0),
            vg_with_value(api.CMD_RESPONSE, 0x09, 0x01, 0x2603, 0x02, 2, 597),
            vg_with_value(api.CMD_RESPONSE, 0x09, 0x01, 0x2604, 0x02, 2, 1),
            vg_with_value(api.CMD_RESPONSE, 0x09, 0x01, 0x2605, 0x02, 2, 2),
        ]
        client = SequenceResponseClient([
            capi_batch_response(response_frames[:5]),
            capi_batch_response(response_frames[5:]),
        ])

        result = await client.read_parameters(requested)

        self.assertNotIn("key_1", result)
        self.assertEqual(result["key_0"]["value_int"], 149)
        self.assertEqual(result["key_2"]["value_int"], 0)
        self.assertEqual(result["key_3"]["value_int"], 597)
        self.assertEqual(result["key_4"]["value_int"], 1)
        self.assertEqual(result["key_5"]["value_int"], 2)
        self.assertEqual(len(result), 5)

    async def test_read_string_parameter_decodes_supported_device_name(self) -> None:
        """String read should decode a supported NUL-terminated device name."""
        value_hex = "57454d2d5347202000" + ("00" * 7)
        client = SequenceResponseClient(
            [
                capi_batch_response(
                    [
                        (
                            f"{api.CMD_RESPONSE_STRING:02x}0600250e00"
                            f"{16:04x}{value_hex}"
                        )
                    ]
                )
            ]
        )

        result = await client.read_string_parameter(0x06, 0x00, 0x250E, 0x00, 16)

        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["value_string"], "WEM-SG")
        self.assertEqual(client.payloads[0]["CAPI"]["NN"], 1)
        self.assertIn(f"{api.CMD_GET_STRING:02x}", client.payloads[0]["CAPI"]["N01"]["VG"][:2])

    async def test_read_string_parameter_returns_none_when_unsupported(self) -> None:
        """Unsupported string reads should not fail setup."""
        client = SequenceResponseClient(
            [
                capi_batch_response(
                    [vg_with_value(api.CMD_ERROR, 0x06, 0x00, 0x250E, 0x00, 16, 0)]
                )
            ]
        )

        result = await client.read_string_parameter(0x06, 0x00, 0x250E, 0x00, 16)

        self.assertIsNone(result)

    async def test_request_vs_changes_only_get_size(self) -> None:
        """Read HK1 limits with one byte and match shuffled two-byte replies."""
        requested = [
            {"key": key, "mi": 2, "mx": 0, "ox": ox, "os": 2, "vs": 2, "request_vs": 1}
            for key, ox in (("min", 0x251B), ("max", 0x251C), ("sowi", 0x257B))
        ]
        requested.extend(params(1))
        client = SequenceResponseClient([capi_batch_response([
            "02090126000200020000",
            "020200257b02000200a0",
            "020200251c0200020320",
            "020200251b0200020096",
        ])])
        result = await client.read_parameters(requested)
        self.assertEqual(
            {key: frame["value_int"] for key, frame in result.items()},
            {"min": 150, "max": 800, "sowi": 160, "key_0": 0},
        )
        self.assertEqual(
            [client.payloads[0]["CAPI"][f"N{i:02d}"]["VG"] for i in range(1, 5)],
            ["010200251b02000100", "010200251c02000100",
             "010200257b02000100", "01090126000200020000"],
        )

    async def test_request_vs_rejects_wrong_address_size_or_payload(self) -> None:
        """A correct request size is never a substitute for the response size."""
        requested = [{
            "key": "min", "mi": 2, "mx": 0, "ox": 0x251B,
            "os": 2, "vs": 2, "request_vs": 1,
        }]
        for vg in (
            "020300251b0200020096", "020201251b0200020096",
            "020200251c0200020096", "020200251b0300020096",
            "020200251b02000196", "020200251b020002",
            "020200251b02000296", "020200251b020002000096",
            "050200251b0200020001",
        ):
            with self.subTest(vg=vg):
                client = SequenceResponseClient([capi_batch_response([vg])])
                self.assertEqual(await client.read_parameters(requested), {})

    async def test_malformed_frames_and_batch_keep_valid_neighbors(self) -> None:
        requested = params(api.MAX_PARAMS_PER_REQUEST + 1)
        requested[0]["request_vs"] = None
        client = SequenceResponseClient([
            {"CAPI": {"NN": 4, "N01": {"VG": "02090126000200020000"},
                      "N02": None, "N03": {"VG": "0209012602020002"}, "N04": {"VG": 1}}},
            {"CAPI": None},
        ])
        with self.assertLogs(api.__name__, level="WARNING"):
            result = await client.read_parameters(requested)
        self.assertEqual(set(result), {"key_0"})
        self.assertEqual(result["key_0"]["value_int"], 0)
        self.assertEqual(client.payloads[0]["CAPI"]["N01"]["VG"], "01090126000200020000")
        self.assertEqual(client.last_read_failed_batches, 1)

    async def test_set_size_and_ack_are_independent_of_get_size(self) -> None:
        """The mock SET path still uses exactly the supplied size and value."""
        client = SequenceResponseClient([
            capi_batch_response(["040200253302000103"]),
            capi_batch_response(["04020025330200020003"]),
        ])
        self.assertTrue(await client.write_parameter(2, 0, 0x2533, 2, 1, 3))
        self.assertFalse(await client.write_parameter(2, 0, 0x2533, 2, 1, 3))
        for payload in client.payloads:
            self.assertEqual(payload["CAPI"]["N01"]["VG"], "030200253302000103")

    async def test_hot_water_ack_must_be_unambiguous_and_well_formed(self) -> None:
        """Only CM04 at the requested address can acknowledge this SET."""
        header = "0403002520020001"
        ack = header + "02"
        for reply in (
            None, {"CAPI": None}, {"CAPI": {"N01": None}},
            {"CAPI": {"N01": {"VG": 2}}},
            {"CAPI": {"NN": 0, "N01": {"VG": ack}}},
            capi_batch_response([ack, "05030025200200020001"]),
            *(capi_batch_response([vg]) for vg in (
                "020300252002000102", "050300252002000102",
                "040200252002000102", "040301252002000102",
                "040300254902000102", "040300252000000102",
                "04030025200200020002", header + "01", header + "2",
                header + "0002", header + "+2", header + " 2", header + "zz",
            )),
        ):
            with self.subTest(reply=reply):
                client = SequenceResponseClient([reply])
                self.assertFalse(await client.write_parameter(3, 0, 0x2520, 2, 1, 2))
                self.assertEqual(len(client.payloads), 1)

        # A header-only ACK has no echo. The coordinator still needs a GET.
        for vg in (header, ack):
            client = SequenceResponseClient([capi_batch_response([vg])])
            self.assertTrue(await client.write_parameter(3, 0, 0x2520, 2, 1, 2))
            self.assertEqual(client.payloads[0]["CAPI"]["N01"]["VG"], "030300252002000102")

    async def test_hot_water_get_rejects_conflicting_frames_and_preserves_zero(self):
        mode = dict(key="mode", mi=3, mx=0, ox=0x2520, os=2, vs=1)
        pump = dict(key="pump", mi=3, mx=0, ox=0x2551, os=2, vs=1)
        for frames in (
            ["020300252002000101", "020300252002000102"],
            ["020300252002000102", "020300252002000101"],
            ["0203002520020001+1"], ["0203002520020001 2"],
            ["0203002520020002" + "0001"], ["0203002520020001"],
            ["02030025200200010001"], ["020300254902000101"],
        ):
            with self.subTest(frames=frames):
                client = SequenceResponseClient([
                    capi_batch_response([*frames, "020300255102000100"])
                ])
                result = await client.read_parameters([mode, pump])
                self.assertEqual(set(result), {"pump"})
                self.assertEqual(result["pump"]["value_int"], 0)

    async def test_write_parameter_rejects_ack_address_mismatch(self) -> None:
        """Write ACK validation should reject mismatched register addresses."""
        client = SequenceResponseClient(
            [
                capi_batch_response(
                    [vg_with_value(api.CMD_ACK, 0x02, 0x00, 0x2534, 0x02, 1, 3)]
                )
            ]
        )

        success = await client.write_parameter(
            mi=0x02,
            mx=0x00,
            ox=0x2533,
            os_val=0x02,
            vs=1,
            value_int=3,
        )

        self.assertFalse(success)


if __name__ == "__main__":
    unittest.main()
