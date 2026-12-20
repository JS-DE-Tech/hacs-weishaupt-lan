# Confirmed Weishaupt CanApiJson Registers

**Integration version 0.6.0** · [Manifest](../custom_components/weishaupt_wtc_lan/manifest.json) · [Register definitions](../custom_components/weishaupt_wtc_lan/sensors.py)

> [!IMPORTANT]
> Version 0.6.0 corrects the flue gas and return temperature sources.
> Existing entity IDs and historical values stay unchanged. Review any
> automation that swapped these readings. See the [upgrade guide](release-0.6.0.md).

This reference distinguishes readings checked on specific installations from
mirrored addresses and experimental candidates. A successful read establishes
that a register responds. Its meaning and scale require separate evidence.
Availability depends on the controller, firmware and installed modules.

## Safety and Protocol Notes

Register discovery uses read-only CanApiJson requests. The hot-water mode entry also includes a contributor-reported switching test.

```text
CM = 0x01  GET numeric value
CM = 0x11  GET string value
```

No write commands were used for register discovery.

```text
CM = 0x03  SET numeric value
CM = 0x13  SET string value
```

The 0.6.0 integration sends at most **five frames** per numeric read request
(`MAX_PARAMS_PER_REQUEST = 5` in [api.py](../custom_components/weishaupt_wtc_lan/api.py)).
The smaller batches address reported errors at position six.

All CanApiJson HTTP requests should be serialized through one shared client
lock. The integration waits at least 300 ms between the completion of one HTTP
request and the start of the next request:

```text
MIN_REQUEST_GAP_SECONDS = 0.3
```

The coordinator queues writes and debounces rapid changes for 750 ms.
It retains the latest pending target for each register and processes writes
one at a time. Ordinary writes trigger a full refresh after a 10-second
settling period. The [persistent hot-water mode](#domestic-hot-water-registers)
has its own readback checks.

```text
WRITE_DEBOUNCE_SECONDS = 0.75
POST_WRITE_SETTLE_SECONDS = 10
```

During pending writes and the post-write settling window, ordinary polling reads
are skipped and the last-good coordinator data is reused. Strictly acknowledged
configured target values may be reflected optimistically in coordinator data,
but actual-state mirrors must wait for a later real poll.

Dynamic read results are merged into a last-good cache. A transient failed or
empty batch must not remove previously valid values returned by an earlier
cycle. Network diagnostics keep their separate setup/reload path and 10-minute
refresh throttle.

Recommended polling intervals:

| Scenario | Recommendation |
|---|---:|
| Normal operation without experimental sensors | 30 seconds |
| Curated experimental sensors enabled | 60 seconds or slower |
| Extended experimental diagnostics enabled | 120 seconds or slower |

Valid raw zero values must be preserved as measurements.

Examples:

```text
0 l/h
0 kW
```

Check the response width before interpreting unavailable values. An empty payload is missing data.

| Response size | Numeric sensor sentinels |
|---|---|
| 2 bytes | `0x8000`, `0xFFFF` |
| 4 bytes | `0x80000000`, `0xFFFFFFFF` |

## Register Format

Compact addresses use `MI/MX/OX/OS` in hexadecimal. `VS` is the byte count.
Where the request and response differ, `GET → reply` gives both lengths.
The integration uses `request_vs` for the GET frame and checks the response
address, `vs` and payload length against the sensor definition.

| Field | Meaning |
|---|---|
| `MI` | Module index |
| `MX` | Module instance |
| `OX` | Object index |
| `OS` | Object sub-index |
| `VS` | Value size in bytes |

Manual information menu references are mapped to the current Home Assistant
entities and CanApiJson addresses in
[manual-reference-map.md](manual-reference-map.md).

Example request:

```text
01090126140200020000
```

Decoded:

| Field | Value |
|---|---|
| Command | `0x01` |
| MI | `0x09` |
| MX | `0x01` |
| OX | `0x2614` |
| OS | `0x02` |
| VS | `2` |

## Systemgerät Registers

| Key | Description | MI | MX | OX | OS | VS | Scaling / Mapping | Status |
|---|---|---:|---:|---:|---:|---:|---|---|
| `sg_systembetriebsart` | System operating mode | `0x01` | `0x00` | `0x261E` | `0x00` | `1` | `1=Standby`, `2=Summer`, `3=Automatic` | Confirmed |
| `sg_aussentemperatur` | Outdoor temperature | `0x01` | `0x00` | `0x26B1` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `sg_waermeanforderung_heizung` | Heating demand | `0x01` | `0x00` | `0x259C` | `0x01` | `2` | × `0.1 °C` | Confirmed |
| `sg_waermeanforderung_warmwasser` | Domestic-hot-water demand | `0x01` | `0x00` | `0x259D` | `0x01` | `2` | × `0.1 °C` | Confirmed |
| `sg_plattenwaermetauschertemperatur_b2` | Plate heat exchanger temperature | `0x01` | `0x00` | `0x261F` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `sg_pufferspeicher_temperatur_oben` | Upper buffer-storage temperature | `0x01` | `0x00` | `0x2560` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `sg_pufferspeicher_temperatur_unten` | Lower buffer-storage temperature | `0x01` | `0x00` | `0x2561` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `sg_canopen_fehlerblock` | CANopen error/warning diagnostic block | `0x01` | `0x00` | `0x263F` | `0x00` | `8` | raw hex | Confirmed |

### System Operating Mode Mapping

| Raw value | Display value |
|---:|---|
| `1` | Standby |
| `2` | Summer |
| `3` | Automatic |

Confirmed real response:

```text
020100261e00000102
```

Decoded:

```text
raw = 2
System operating mode = Summer
```

## Heating-Circuit Registers

The shared heating-circuit registers use the following module and instance numbers.

| Heating circuit | MI | MX |
|---|---:|---:|
| HK1 | `0x02` | `0x00` |
| HK2 | `0x02` | `0x01` |
| HK3 | `0x02` | `0x02` |

Observed display names from `/sd/systable.csv` on tested hardware:

| Heating circuit | Display name |
|---|---|
| HK1 | `Plattenwaermetauscher` |
| HK2 | `Fussbodenheizung` |
| HK3 | `Heizkoerper` |

The integration stores only the parsed detected-name mapping, not the complete
raw `systable.csv` file. Manual overrides are stored separately. Name resolution
uses non-empty manual override first, then the last successfully detected
mapping, then the generic `Heizkreis 1` / `Heizkreis 2` / `Heizkreis 3`
fallbacks. Display-name changes do not change entity unique IDs, device
identifiers, or register addresses.

The parser supports explicit HK markers, header/address metadata where
`MI=0x02` and `MX=0x00`, `0x01`, or `0x02`, and the real local metadata format
confirmed on the tested installation:

```text
M02_*.BIN;<display name>;<circuit number>
```

Only `M02_*.BIN` rows are interpreted as heating-circuit display names, and the
final column must be circuit number `1`, `2`, or `3`. This prevents the domestic
hot-water row `M03_*.BIN;Warmwasserspeicher;1` from being misclassified as HK1.

The real metadata also provides optional logical device display names:

| Module file | Logical device |
|---|---|
| `M01_*.BIN` | Systemgeraet |
| `M03_*.BIN` | Warmwasser |
| `M06_*.BIN` | Netzwerk |
| `M07_*.BIN` | WTC Kessel |

The table lists the suffixes used by HK2 (`hk_`) and HK3 (`hk3_`).
HK1 uses `sg_` keys such as `sg_betriebsart_hk1_vorgabe`. These internal
keys are independent of the display names in Home Assistant.

| HK2/HK3 key suffix | Description | OX | OS | VS | Scaling / Mapping | Status |
|---|---|---:|---:|---:|---|---|
| `betriebsart_vorgabe` | Operating-mode target | `0x2533` | `0x02` | `1` | enum | Confirmed |
| `sowi_umschaltung` | Summer/winter changeover | `0x2582` | `0x02` | `1` | boolean | Confirmed |
| `betriebsart_aktuell` | Current operating mode | `0x257E` | `0x04` | `1` | enum | Confirmed |
| `status` | Current heating-circuit status | `0x257E` | `0x05` | `1` | enum | Confirmed |
| `raumsolltemperatur_komfort` | Comfort room target temperature | `0x253B` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `raumsolltemperatur_normal` | Normal room target temperature | `0x253A` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `raumsolltemperatur_absenk` | Reduced room target temperature | `0x2539` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `raumsolltemperatur_aktuell` | Current room target temperature | `0x2558` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `raumisttemperatur` | Measured room temperature | `0x258B` | `0x02` | `2` | signed × `0.1 °C` | HK1 confirmed, HK2/HK3 software-tested |
| `vorlaufsolltemperatur_komfort` | Comfort flow target temperature | `0x256B` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `vorlaufsolltemperatur_normal` | Normal flow target temperature | `0x256A` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `vorlaufsolltemperatur_absenk` | Reduced flow target temperature | `0x2569` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `vorlaufsolltemperatur_sonderniveau` | Special-level flow target temperature | `0x252C` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `vorlaufsolltemperatur_aktuell` | Current flow target temperature | `0x2559` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `vorlaufisttemperatur` | Current flow temperature | `0x2507` | `0x02` | `2` | × `0.1 °C` | Confirmed |

### Measured room temperature

On a WTC-GW 25-B with a WEM-RG1 assigned to HK1, two readings from
`010200258b0200020000` matched the display as the room sensor warmed up.

| Response VG | Raw | Display |
|---|---:|---:|
| `020200258b02000200cf` | 207 | 20.7 °C |
| `020200258b02000200d4` | 212 | 21.2 °C |

The sensor uses the heating circuit address (`MI=02`, `MX=00/01/02` for
HK1/HK2/HK3). A missing reading or `0x8000` makes the entity unavailable.
Raw zero represents 0.0 °C.

### Read-only HK1 settings in 0.6.0

All twelve settings use `MI=02` and `MX=00`. The display checks in
[#9](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/9),
[#10](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/10),
[#11](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/11),
[#12](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/12) and
[#13](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/13)
cover individual settings and codes. Other controllers may return different values.

| Setting | MI/MX/OX/OS | GET → reply (bytes) | Conversion or observed mapping |
|---|---|---|---|
| Heating curve slope | `02/00/254B/02` | 2 → 2 | Unsigned × 0.1 |
| Parallel shift | `02/00/25AD/02` | 2 → 2 | Signed × 0.1 K |
| Flow target at the heating limit | `02/00/25C7/02` | 2 → 2 | Unsigned × 0.1 °C |
| Frost protection threshold | `02/00/2554/02` | 2 → 2 | Signed × 0.1 °C |
| Heat-up optimization | `02/00/25A3/02` | 1 → 1 | 0 = Aus |
| Building construction | `02/00/256E/02` | 1 → 1 | 2 = leicht |
| Minimum flow target | `02/00/251B/02` | 1 → 2 | Signed × 0.1 °C, e.g. 150 → 15.0 °C |
| Maximum flow target | `02/00/251C/02` | 1 → 2 | Signed × 0.1 °C, e.g. 800 → 80.0 °C |
| Summer/winter switching temperature | `02/00/257B/02` | 1 → 2 | Signed × 0.1 °C, e.g. 160 → 16.0 °C |
| Outdoor level raise threshold | `02/00/2581/02` | 2 → 2 | Signed × 0.1 °C |
| Domestic hot water priority | `02/00/2537/02` | 1 → 1 | 0 = Vorrang |
| Room target heating limit | `02/00/257C/02` | 1 → 1 | 1 = Ein |

The switching **state** still comes from `02/00/2582/02`. The level raise
threshold stays numeric even where the controller displayed “Aus” at
−20.0 °C. Unmapped setting codes appear as `Unknown (n)`.

### Heating-circuit pumps and mixers

These regular read-only readings were added in 0.5.0. All use one byte.
See the [display comparisons](field-validation-0.5.0.md) for the observed values.

| Key | MI/MX/OX/OS | Meaning |
|---|---|---|
| `hk_mischerstellung_soll` | `02/01/2536/02` | HK2 mixer target (%) |
| `hk_mischerstellung_ist` | `02/01/254F/02` | HK2 reported mixer position (%) |
| `hk_pumpe_heizkreis` | `02/01/2546/02` | HK2 pump state |
| `hk3_pumpe_heizkreis` | `02/02/2546/02` | HK3 pump state |

The controller reported `1` (on) for both pumps. The `0` (off) mapping
still needs a simultaneous display check. The HK1 pump and HK1/HK3 mixer
positions remain optional read-only candidates.

### Heating-Circuit Target Operating Mode Mapping

| Raw value | Display value |
|---:|---|
| `1` | Standby |
| `2` | Time Program 1 |
| `3` | Time Program 2 |
| `4` | Time Program 3 |
| `5` | Summer |
| `6` | Comfort |
| `7` | Normal |
| `8` | Reduced |

Confirmed HK3 response:

```text
020202253302000102
```

Decoded:

```text
raw = 2
HK3 operating-mode target = Time Program 1
```

## Domestic-Hot-Water Registers

| Key | Description | MI | MX | OX | OS | VS | Scaling / Mapping | Status |
|---|---|---:|---:|---:|---:|---:|---|---|
| `sg_status_warmwasser` | Domestic-hot-water status | `0x03` | `0x00` | `0x2569` | `0x02` | `1` | enum | Confirmed |
| `sg_warmwasser_push` | One-shot domestic-hot-water push action | `0x03` | `0x00` | `0x2549` | `0x02` | `1` | boolean | Confirmed |
| `sg_wwsolltemperatur_normal` | Normal domestic-hot-water target temperature | `0x03` | `0x00` | `0x2539` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `sg_wwsolltemperatur_absenk` | Reduced domestic-hot-water target temperature | `0x03` | `0x00` | `0x2538` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `sg_wwsolltemperatur_aktuell` | Current domestic-hot-water target temperature | `0x03` | `0x00` | `0x252C` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `sg_warmwassertemperatur` | Current domestic-hot-water temperature | `0x03` | `0x00` | `0x2529` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `sg_ruecklauftemperatur_zirkulation` | Circulation return temperature | `0x03` | `0x00` | `0x2557` | `0x02` | `2` | × `0.1 °C` | Confirmed |
| `sg_pumpe_warmwasser` | Domestic-hot-water pump | `0x03` | `0x00` | `0x2551` | `0x02` | `1` | boolean | Confirmed |
| `sg_betriebsart_warmwasser` | Persistent hot-water mode | `0x03` | `0x00` | `0x2520` | `0x02` | `1` | 1 = Ein, 2 = Aus | Contributor test on a WTC-GB 15-B ([#20](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/20)) |

The optional **Warmwasser** switch is disabled by default. It controls
the persistent mode. The controller's schedule still determines heating times.
The push button requests one heating cycle and the pump sensor reports pump state.

For the persistent mode, the integration checks a fresh reading first and
skips an unchanged target. After a matching acknowledgement it reads back
the mode after 10 seconds. If needed, it reads once more 5 seconds later.
It never automatically resends the command. A mode ACK must have the matching
address and VS. If it echoes the target, the echo must be exactly one byte.
An ACK alone cannot set the switch state. Ambiguous replies or a failed
confirmation leave the mode unavailable until a fresh valid poll.

The [contributor's 0.6.0 retest](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/20#issuecomment-7681212274)
confirmed both directions on a WTC-GB 15-B K. The stale-read retry still needs
a field trace. Verify the mapping on each controller and firmware. The
[WTC-GW 15–32-C manual, section 6.5.4](https://www.weishaupt.de/uploads/tx_weishaupt_documents/documents/83334701.pdf#page=56)
lists a third mode. Leave this binary switch disabled on such installations.
After confirmation, the integration requests status (`03/00/2569/02`, VS 1)
and the active setpoint (`03/00/252C/02`, VS 2) together during the wait
for a full refresh. A late poll cannot undo these readings. The switch
value alone cannot predict the setpoint, pump operation or a standby state.
See the [0.6.1 timing measurements and limitations](release-0.6.1.md#field-results).

## WTC Boiler Registers

The table uses the corrected 0.6.0 mapping. Earlier releases assigned
`07/00/2537/00` to return temperature and `07/00/2533/02` to flue gas.

| Key | Description | MI | MX | OX | OS | VS | Scaling / Mapping | Status |
|---|---|---:|---:|---:|---:|---:|---|---|
| `wtc_betriebsphase` | WTC operating phase | `0x09` | `0x01` | `0x2639` | `0x00` | `1` | enum | Confirmed |
| `wtc_betriebsphase_brenner` | Burner operating phase | `0x07` | `0x00` | `0x2541` | `0x00` | `1` | enum | Confirmed |
| `wtc_vorlaufsolltemperatur` | Flow target temperature | `0x07` | `0x00` | `0x2545` | `0x00` | `2` | × `0.1 °C` | Confirmed |
| `wtc_kesseltemperatur` | Boiler temperature | `0x07` | `0x00` | `0x2532` | `0x00` | `2` | × `0.1 °C` | Confirmed |
| `wtc_abgastemperatur` | Flue-gas temperature | `0x07` | `0x00` | `0x2537` | `0x00` | `2` | × `0.1 °C` | Empirically confirmed |
| `wtc_ruecklauftemperatur` | Return temperature | `0x07` | `0x00` | `0x2533` | `0x02` | `2` | × `0.1 °C` | Empirically confirmed |
| `wtc_volumenstrom_vpt` | VPT volume flow | `0x09` | `0x01` | `0x2613` | `0x02` | `2` | `l/h` | Confirmed |
| `wtc_anlagendruck` | System pressure | `0x09` | `0x01` | `0x2614` | `0x02` | `2` | × `0.01 bar` | Confirmed |
| `wtc_waermeleistung_vpt` | VPT thermal output | `0x09` | `0x01` | `0x2631` | `0x02` | device-dependent response size | × `0.01 kW` | Confirmed |
| `wtc_tageswaermemenge_vortag_heizen` | Previous-day heat quantity: heating | `0x09` | `0x01` | `0x2626` | `0x02` | `4` | × `0.01 kWh` | Confirmed |
| `wtc_tageswaermemenge_vortag_ww` | Previous-day heat quantity: domestic hot water | `0x09` | `0x01` | `0x2627` | `0x02` | `4` | × `0.01 kWh` | Confirmed |
| `wtc_tageswaermemenge_vortag_gesamt` | Previous-day heat quantity: total | `0x09` | `0x01` | `0x2628` | `0x02` | `4` | × `0.01 kWh` | Confirmed |
| `wtc_zeit_bis_wartung` | Remaining time until maintenance | `0x09` | `0x01` | `0x2641` | `0x00` | `2` | `h` | Empirically confirmed |
| `wtc_wartungsintervall` | Maintenance interval | `0x09` | `0x01` | `0x2642` | `0x00` | `2` | `h` | Empirically confirmed |
| `wtc_brennerstarts_gesamt` | Burner starts total | `0x09` | `0x01` | `0x2920` | `0x00` | `2` | count | Empirically confirmed |
| `wtc_betriebsstunden_gesamt` | Burner operating hours total | `0x09` | `0x01` | `0x2921` | `0x00` | `2` | `h` | Empirically confirmed |

`wtc_waermeleistung_vpt` is probed with `VS=4` first and `VS=2` as a fallback.
Both sizes use the same confirmed address and preserve raw `0` as valid
`0.0 kW`.

The maintenance values were correlated against a real installation display
showing roughly `4997 h` remaining and a `5000 h` interval. They are read-only
diagnostics only; the integration does not expose reset or write operations for
maintenance.

### Regular WTC readings added in 0.5.1 and 0.6.0

The [nine owner-confirmed readings](confirmed-wtc-readings.md) include
internal pump target, fan speed and control, gas valve control, gas/air
ratio and four ionisation signals. Since 0.5.1 these are regular read-only
boiler sensors independent of the experimental options.

Two more read-only boiler sensors were added in 0.6.0 based on
[#14](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/14).
Their internal keys retain the original `_kandidat` suffix.

| Key | MI/MX/OX/OS | GET → reply (bytes) | Meaning and scale |
|---|---|---|---|
| `wtc_brenner_sollleistung_kandidat` | `07/00/2542/00` | 2 → 2 | Burner target, × 0.01 % |
| `wtc_pumpe_intern_elektrische_leistung_kandidat` | `09/01/261B/02` | 2 → 1 | Internal pump electrical power, × 1 W |

The pump target at `09/01/2619/02` is a percentage. Electrical power uses
watts. The boiler's VPT heat output at `09/01/2631/02` uses kilowatts.

### Confirmed Real WTC Responses

| Description | Request | Response | Decoded |
|---|---|---|---|
| System pressure | `01090126140200020000` | `02090126140200020095` | `1.49 bar` |
| Boiler temperature | `01070025320000020000` | `02070025320000020192` | `40.2 °C` |
| VPT volume flow | `01090126130200020000` | `02090126130200020000` | `0 l/h` |
| Return temperature | `01070025330200020000` | `0207002533020002018f` | `39.9 °C` |
| Flue-gas temperature | `01070025370000020000` | `0207002537000002019d` | `41.3 °C` |
| Flow target temperature | `01070025450000020000` | `02070025450000020050` | `8.0 °C` |

For field validation, compare both temperatures in the same polling cycle with
**Info → WTC → Kesselregler**. Two installations reported the swap in
[#17](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/17).
One WTC-GB display also showed the VPT flow temperature at the value read
from `07/00/2532/00`. The boiler flow temperature differed. This observation
needs independent verification. The boiler sensor is unchanged.

## Mirrored Counter Registers

The total-counter values were observed at multiple mirrored register addresses.

### Burner Starts

| MI | MX | OX | OS | Observed value |
|---:|---:|---:|---:|---:|
| `0x09` | `0x01` | `0x2901` | `0x00` | `31261` |
| `0x09` | `0x01` | `0x2920` | `0x00` | `31261` |
| `0x07` | `0x00` | `0x2A01` | `0x00` | `31261` |
| `0x07` | `0x00` | `0x2A20` | `0x00` | `31261` |

### Burner Operating Hours

| MI | MX | OX | OS | Observed value |
|---:|---:|---:|---:|---:|
| `0x09` | `0x01` | `0x2900` | `0x00` | `5604` |
| `0x09` | `0x01` | `0x2921` | `0x00` | `5604` |
| `0x07` | `0x00` | `0x2A00` | `0x00` | `5604` |
| `0x07` | `0x00` | `0x2A21` | `0x00` | `5604` |

The tested portal displayed resettable and lifetime counters with identical values. Therefore, the exact distinction between the mirrored addresses still requires additional verification.

The integration uses the following addresses for lifetime counters.

```text
Burner starts total:
MI = 0x09
MX = 0x01
OX = 0x2920
OS = 0x00
VS = 2

Burner operating hours total:
MI = 0x09
MX = 0x01
OX = 0x2921
OS = 0x00
VS = 2
```

## Optional Experimental WTC Diagnostics

When the integration option `Enable experimental read-only WTC sensors` is
enabled, setup probes the following curated WTC candidates. Candidates that
return `CMD_RESPONSE` are exposed on the separate `WTC Experimental Diagnostics`
device. Candidates that return `CMD_ERROR` are skipped.

The following table covers the original curated catalog. It exposes raw
values for comparison. Support for an address alone does not establish a
physical unit or a writable setting.

| Address | VS | Notes |
|---|---:|---|
| `09/01/2610/02` | `2` | Candidate temperature-related WTC value, probable scale `0.1 C` |
| `09/01/2611/02` | `2` | Candidate temperature-related WTC value, probable scale `0.1 C` |
| `09/01/2612/02` | `2` | Candidate temperature-related WTC value, probable scale `0.1 C` |
| `09/01/2615/02` | `2` | Probable VPT flow temperature, probable scale `0.1 C` |
| `09/01/2619/02` | `1` | Legacy raw diagnostic for the address also used by the regular pump target sensor (%) |
| `09/01/263A/02` | `2` | Curated experimental candidate |
| `09/01/2679/00` | `2` | Curated experimental candidate |
| `09/01/268A/00` | `4` | Curated experimental candidate |
| `09/01/268B/00` | `4` | Curated experimental candidate |
| `09/01/268C/00` | `4` | Curated experimental candidate |
| `09/01/268D/00` | `2` | Curated experimental candidate |
| `09/01/268E/00` | `2` | Curated experimental candidate |
| `09/01/268F/00` | `2` | Curated experimental candidate |
| `09/01/2902/00` | `2` | Curated experimental candidate |
| `09/01/2903/00` | `2` | Curated experimental candidate |
| `09/01/2904/00` | `1` | Curated experimental candidate |
| `09/01/2905/00` | `1` | Curated experimental candidate |
| `09/01/2908/00` | `2` | Curated experimental candidate |
| `09/01/2922/00` | `1` | Curated experimental candidate |

Curated diagnostics report signed raw integers. The confidence, probable
unit and scale appear as attributes. Use the regular pump target sensor
for the percentage at `09/01/2619/02`.

Raw experimental `0` or `1` values are not automatically classified as binary
states. Confirmed binary/state-like values can keep explicit mappings such as
`Ein` / `Aus`, but unconfirmed candidates remain raw diagnostics.

### Extended Experimental Catalog

The catalog was empty in 0.5.1. In 0.6.0, enabling **both** WTC experimental
options probes the nine candidates below. Only supported responses create
entities on `WTC Experimental Diagnostics`. Both options default to off.

All nine are **read-only diagnostics**. The labels describe the proposed
meanings. Only the three percentages below have a native scale. The other
states remain raw until validated.

| Candidate | MI/MX/OX/OS | VS | Home Assistant state |
|---|---|---:|---|
| Actual burner output | `07/00/2534/00` | 2 | Unsigned × 0.01 % |
| Boiler flow temperature | `07/00/2536/00` | 2 | Signed raw |
| Burner anti-cycling time | `07/00/250A/00` | 1 | Unsigned raw |
| Heating switching differential | `07/00/250D/02` | 2 | Unsigned raw |
| Maximum burner output in heating mode | `07/00/2523/02` | 2 | Unsigned raw |
| Minimum pump output in heating mode | `07/00/256B/02` | 1 | Unsigned × 1 % |
| Maximum pump output in heating mode | `07/00/256C/02` | 1 | Unsigned × 1 % |
| Pump control mode | `09/01/266A/02` | 1 | Raw code |
| Maximum VPT flow | `09/01/2629/02` | 2 | Unsigned raw |

One WTC-GW showed “Konstantdruck Stufe 2” for pump control code `9`.
Other codes remain unverified. Instantaneous VPT flow at `09/01/2613/02`
cannot establish the maximum flow setting.

## Network Diagnostic Registers

These values were confirmed through the local web-interface JavaScript and read-only requests.

| Description | MI | MX | OX | OS | VS | Scaling / Mapping |
|---|---:|---:|---:|---:|---:|---|
| IP mode | `0x06` | `0x00` | `0x2507` | `0x00` | `1` | `1` = Manuell, `3` = Automatisch (DHCP) |
| IP address | `0x06` | `0x00` | `0x2508` | `0x00` | `4` | IPv4 |
| Subnet mask | `0x06` | `0x00` | `0x2509` | `0x00` | `4` | IPv4 |
| Gateway | `0x06` | `0x00` | `0x250A` | `0x00` | `4` | IPv4 |
| DNS server | `0x06` | `0x00` | `0x250B` | `0x00` | `4` | IPv4 |
| MAC component 1 | `0x06` | `0x00` | `0x250C` | `0x01` | `2` | derived MAC byte |
| MAC component 2 | `0x06` | `0x00` | `0x250C` | `0x02` | `2` | derived MAC byte |
| MAC component 3 | `0x06` | `0x00` | `0x250C` | `0x03` | `2` | derived MAC byte |
| MAC component 4 | `0x06` | `0x00` | `0x250C` | `0x04` | `2` | derived MAC byte |
| MAC component 5 | `0x06` | `0x00` | `0x250C` | `0x05` | `2` | derived MAC byte |
| MAC component 6 | `0x06` | `0x00` | `0x250C` | `0x06` | `2` | derived MAC byte |
| Gerätename / NBNS | `0x06` | `0x00` | `0x250E` | `0x00` | `16` | string GETS |
| Zertifikat-CN | `0x06` | `0x00` | `0x2511` | `0x00` | `50` | string GETS |

The configured network device name is probed with the protocol string-read
command at `06/00/250E/00 VS=16 GETS` and exposed as `Gerätename` only when the
device returns a non-empty supported string response. `06/00/2505/00` is a web
UI write address and is not used.

`Zertifikat-CN` is probed with `06/00/2511/00 VS=50 GETS` and is also skipped
safely when unsupported or empty.

The six MAC components are probed during setup/reload and during the throttled
network-diagnostics synchronization. The integration exposes one derived
`MAC-Adresse` diagnostic in `XX-XX-XX-XX-XX-XX` format and does not create
visible component entities. If any component is missing or invalid during the
initial read, the derived MAC entity is skipped safely. If a later refresh fails,
the last successful MAC value is retained.

Network diagnostics are read immediately on setup or reload, then synchronized
at most once every 10 minutes outside the ordinary heating-system polling batch.
Successful values are merged into cached coordinator data; missing optional
values do not remove previous visible states. No network write support,
password-related registers, usernames, cookies, Authorization headers, or tokens
are exposed.

The logical network device keeps the stable `<entry_id>_network` identifier and
the display name `Weishaupt Systemgeraet Netzwerk`. Its Home Assistant device
info includes the local configuration URL `http://<configured-host>/` without
credentials.

## Derived Device Date and Time

The integration derives these diagnostic values from the same five Systemgerät components.

| Derived key | Source components | Format |
|---|---|---|
| `sg_device_date` | `sg_datum_tag`, `sg_datum_monat`, `sg_datum_jahr` | `DD.MM.YYYY` |
| `sg_device_clock_time` | `sg_uhrzeit_stunden`, `sg_uhrzeit_minuten` | `HH:MM` |
| `sg_device_time` | All five fresh date and time components | Timezone-aware timestamp |
| `sg_device_clock_drift` | Device timestamp minus the start of the minute containing the poll midpoint | Signed seconds |

Each of the following raw components uses one byte.

| Raw component key | Address | Meaning |
|---|---|---|
| `sg_datum_jahr` | `01/00/2563/02` | year offset, for example `26` -> `2026` |
| `sg_datum_monat` | `01/00/2563/03` | month |
| `sg_datum_tag` | `01/00/2563/04` | day |
| `sg_uhrzeit_stunden` | `01/00/2562/02` | hour |
| `sg_uhrzeit_minuten` | `01/00/2562/03` | minute |

The optional drift entity is disabled by default. The timestamp and drift
use all five fresh bytes from one poll and the Home Assistant time zone.
The poll must finish within 60 seconds without crossing midnight or a UTC
offset change. Missing, invalid or ambiguous local times yield no new sample.
Positive drift means the controller is ahead of the poll midpoint rounded
down to the minute.

These components were readable via `SRC=DDC`. Reported write tests for year,
minute and combined hour/minute returned `CMD_ERROR`. The integration does
not set the device clock.

No extra protocol reads are added for these derived sensors. `sg_device_date`
and `sg_device_clock_time` are enabled by default. The raw component entities
and the backward-compatible combined timestamp remain available as diagnostic
entities and are disabled by default.

## System Operating-Mode Mirror

`sg_systembetriebsart_aktuell` is a read-only mirror of the confirmed
`sg_systembetriebsart` coordinator data. It exposes the same decoded mapping and
does not add another protocol read.

## Snapshot Export Workflow

The service `weishaupt_wtc_lan.export_experimental_snapshot` writes one JSON
and one CSV file under `/config/weishaupt_wtc_lan_diagnostics/`.

Snapshots include timestamp, integration version, host identifier without
credentials, regular WTC values, network diagnostics when available, curated
experimental values, and extended experimental values when enabled. They do not
export passwords, authorization headers, HTTP Basic credentials, tokens, or
cookies.

## Local Metadata Export Workflow

The service `weishaupt_wtc_lan.export_local_metadata` writes timestamped
read-only local metadata under
`/config/weishaupt_wtc_lan_diagnostics/local_metadata/`.

The export includes `/sd/systable.csv` when it can be fetched and a JSON summary
with parsed names, persisted detected names, whether detected-name usage is
enabled, and resolved display names. It excludes passwords, authorization
headers, tokens, cookies, and HTTP credentials.

## Broad Experimental Candidates

The following questions remain open beyond the regular readings above.
Use read-only comparisons to check the interpretation on each installation.

### System and Heating Circuits

- Outdoor temperature history and damping, including mixed values
- Heat demand for individual circuits and HK2/HK3 equivalents of the HK1 settings
- HK1 pump status, HK1/HK3 mixer positions and a simultaneous HK2/HK3 pump-off check
- Optimization corrections, party, heating pause, holiday and screed programs

### Domestic Hot Water

- Additional operating modes beyond the persistent on/off setting
- Loading strategy, switching differential and maximum loading time
- Legionella protection configuration and solar loading shutdown threshold

### WTC / WE0

- Resettable counters versus lifetime totals and service dates
- The nine extended diagnostics, particularly pump control codes and maximum VPT flow
- Internal three-way valve state, gas valve offset, flame formation time and gas pressure
- Decoded fault memory

## Source and Research References

Protocol research and initial register documentation:

```text
https://github.com/BorgNumberOne/Weishaupt_CanApiJson
```

Original Home Assistant integration:

```text
https://github.com/kraiz/hassio-weishaupt
```

This fork extends the original integration with additional device separation, reliability fixes, confirmed WTC values, and bundled read-only discovery tools.

