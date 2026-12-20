# Weishaupt WTC LAN for Home Assistant

<p align="left">
  <img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/system.png"
       alt="Weishaupt WTC heating system"
       width="620">
</p>

[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Custom%20Integration-41BDF5?logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)
[![HACS](https://img.shields.io/badge/HACS-Custom%20Repository-41BDF5)](https://hacs.xyz/)
[![Protocol](https://img.shields.io/badge/protocol-local%20CanApiJson-success)](#protocol)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/blob/main/LICENSE)
[![Support via PayPal](https://img.shields.io/badge/Support%20via-PayPal-0070BA?logo=paypal&logoColor=white)](https://paypal.me/JensSaffrich)

Local Home Assistant integration for Weishaupt heating systems. The integration
communicates directly with the Weishaupt system device (SG) over the local LAN
and reads heating data through the CanApiJson JSON interface. No cloud
connection is required.

## Example Home Assistant Dashboard

This custom dashboard uses Weishaupt WTC LAN entities to show boiler and
hot water temperatures, heat output and pump activity alongside a diagram
of the heating circuits.

<a href="docs/images/home-assistant-dashboard.png">
  <img src="docs/images/home-assistant-dashboard.png"
       alt="Home Assistant dashboard showing a WTC-GW 25-B boiler, hot water tank and three heating circuits. Open the full-size screenshot."
       width="480">
</a>

The dashboard and its “NOT AUS” button are not part of the integration.
Some readings and controls may require additional sensors or automations.

> [!WARNING]
> Use this integration at your own risk. Some entities can write values to the heating system. Always verify changes directly on your installation.

## Version 0.6.1

The persistent **Warmwasser** switch now requests operating status and the
active temperature target as soon as the mode is confirmed and the write
queue drains. In one field test, status followed the confirmed switch by
0.48 seconds when turning off and 0.45 seconds when turning on. The
confirmation step itself still takes time. The device date and time remain
visible during writes. No entity migration is needed.

See the [0.6.1 upgrade guide, register checks and field results](docs/release-0.6.1.md).

### Upgrading from a version before 0.6.0

Existing sensor names and unique IDs stay unchanged. **WTC Abgastemperatur**
and **WTC Rücklauftemperatur** now use the correct registers. Review automations
that previously compensated for the swapped values. Historical states are unchanged.

Version 0.6.0 added up to 25 entities, including 12 HK1 settings, two boiler
readings, optional clock drift, nine opt-in WTC diagnostics and a persistent
hot-water switch. See the [upgrade and validation guide](docs/release-0.6.0.md).

## Disclaimer

This is an independent, community-developed integration with no affiliation to Weishaupt GmbH.

Starting with version `v0.3.0`, the integration can write selected values to the heating system, including operating modes and domestic-hot-water actions. Incorrect values or unexpected device behavior may cause loss of heating, loss of hot water, malfunction, or other damage.

The authors and contributors accept no responsibility or liability for damage, malfunction, data loss, voided warranty, or any other consequence arising from the use of this integration.

## Supported Hardware

Tested and intended for:

- Weishaupt Systemgerät 2.5 / 2.6
- Article numbers: `48301122172`, `48301122242`, `48301122512`, `48301122522`
- Heating systems controlled through the Weishaupt Systemgerät, including WTC gas boilers and installations with additional heating-circuit modules

Other installations may work, but register availability depends on the installed modules and firmware.

## Prerequisites

1. Connect the Weishaupt Systemgerät to the local network using RJ-45.
2. Enable the JSON interface in the Systemgerät settings. **
3. Determine the IP address or hostname of the Systemgerät.
4. Use the configured HTTP Basic Authentication credentials.

Default values on many installations:

```text
Hostname: wem-sg
Username: admin
Password: Admin123
```

Example test URL:

```text
http://admin:Admin123@wem-sg/ajax/CanApiJson.json
```

> [!IMPORTANT]
> To use this integration, the WEM Portal connection must be disabled. The Weishaupt Systemgerät does not allow simultaneous use of the WEM Portal cloud service and the local CanApiJson interface.

### **Enable the JSON Interface

The CanApiJson interface is disabled by default on many installations and must be enabled directly on the Weishaupt Systemgerät.

#### Step 1 — Open the service menu

From the home screen, navigate to the service menu (wrench icon).

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_01.png" width="400">

Select the installer/service level.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_02.png" width="400">

#### Step 2 — Log in as installer

Enter the installer password.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_03.png" width="400">

After successful login, the installer menu will be displayed.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_04.png" width="400">

#### Step 3 — Open commissioning settings

Select **Commissioning**.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_05.png" width="400">

Navigate to **Network**.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_06.png" width="400">

#### Step 4 — Enable the JSON interface

Open **JSON Interface**.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_07.png" width="400">

Set **JSON Interface** to **On**.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_08.png" width="400">

The JSON interface is now enabled.

#### Step 5 — Disable WEM Portal

Return to the user settings menu.

Open **Settings**.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_09.png" width="400">

Select **WEM Portal**.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_10.png" width="400">

Disable the WEM Portal connection.

<img src="https://raw.githubusercontent.com/JS-DE-Tech/hacs-weishaupt-lan/main/docs/images/enable_json_11.png" width="400">

> [!IMPORTANT]
> The local CanApiJson interface used by this integration only works when the WEM Portal connection is disabled.
>
> If WEM Portal is enabled, the Systemgerät reserves the communication channel for the cloud connection and Home Assistant will not be able to communicate with the controller.
>
> You must choose either:
>
> - **WEM Portal (Cloud Access)**, or
> - **Home Assistant via CanApiJson (Local Access)**
>
> Simultaneous operation is not supported by the Systemgerät firmware.

#### Verify Connectivity

After enabling the JSON interface and disabling WEM Portal, verify that:

- The Systemgerät is connected to the local network.
- Home Assistant can reach the Systemgerät IP address.
- TCP port 80 is reachable from the Home Assistant host.
- The configured IP address in the integration matches the Systemgerät.

Once these requirements are met, the integration can be added to Home Assistant.

## Installation

Minimum Home Assistant Core version: **2026.8.0**. For existing installations,
see the [device registry migration, validation and rollback guide](docs/device-registry-migration.md).

### HACS — Custom Repository

1. Open HACS in Home Assistant.
2. Go to **Integrations**.
3. Open the menu in the upper-right corner.
4. Select **Custom repositories**.
5. Add this repository URL and select **Integration** as the category.
6. Install **Weishaupt WTC LAN**.
7. Restart Home Assistant.

The local `icon.png` is included for repository and HACS presentation. It does
not automatically create a native Home Assistant frontend brand icon for the
custom domain `weishaupt_wtc_lan`.

### Manual Installation

1. Copy the folder:

   ```text
   custom_components/weishaupt_wtc_lan
   ```

   to:

   ```text
   /config/custom_components/
   ```

2. Restart Home Assistant.

## Configuration

1. Go to **Settings** → **Devices & Services**.
2. Select **Add Integration**.
3. Search for **Weishaupt WTC LAN**.
4. Enter the IP address or hostname of the Systemgerät.
5. Optionally adjust the username, password, polling interval, and experimental diagnostics toggles.
6. Review the detected heating-circuit display names and edit them if needed.

The polling interval can be configured from **30 to 600 seconds** in steps of **10 seconds**.

Recommended polling intervals:

- Normal operation without experimental sensors: **30 seconds**
- Curated experimental sensors enabled: **60 seconds or slower**
- Extended experimental diagnostics enabled: **120 seconds or slower**

The same options can be changed later from the integration options. Saving the options reloads the integration so the new polling interval, display names, and diagnostic options take effect without removing the integration.

Heating-circuit names are display names only. Entity unique IDs, device identifiers, and CanApiJson register addresses remain stable when names are changed.

## Request Safety and Write Settling

All CanApiJson HTTP requests are serialized through one shared client lock. The
integration keeps a conservative minimum gap of **300 ms** between completed
requests and the next request start. Regular read batches remain capped at five
VG frames.

The coordinator queues writes centrally and debounces them for **750 ms**.
Select, number and one-shot button requests keep the latest pending value
for each register. A second persistent hot-water command is rejected while
one is pending. The queue sends commands one at a time in order.

Once the queue drains, including any hot-water verification, the integration
waits **10 seconds** before requesting a full refresh. New polls use cached
measurements during this period and while writes are pending. A poll already
in progress cannot overwrite a target queued since it started. Selects and
numbers reflect acknowledged settings immediately. The persistent hot-water
switch waits for a matching readback. After confirmation and queue drain,
one early GET reads the actual hot-water status and active setpoint together
during the existing 10-second wait. Only configured registers are requested.
The switch does not predict either value. A failed early read leaves the
confirmed mode intact and the full refresh scheduled. An older poll cannot
replace those two readings with values from before the command.

If a later dynamic read batch times out or returns no data, previously valid
dynamic values are preserved. This avoids unrelated entities becoming
unavailable because one batch failed temporarily. A missing hot-water mode
makes the new switch unavailable. A full poll with incomplete clock data
invalidates the date and time together.

## Optional Experimental WTC Diagnostics

The integration can optionally expose a separate read-only diagnostics device
containing selected unconfirmed WTC registers.

Enable this feature from the integration options:

```text
Enable experimental read-only WTC sensors
```

The experimental sensors are intended for real-hardware correlation testing.
They expose raw values, address metadata, confidence hints, and derived raw
attributes but do not provide write support.

The feature is disabled by default. When disabled, no experimental device,
entities, setup probes, or polling requests are added.

A second option is available for a broader explicitly curated catalog:

```text
Enable extended experimental read-only WTC sensors
```

This option is also disabled by default and is only evaluated when the curated
experimental option is enabled. The extended catalog is capped at 100 explicitly
listed entities. Version 0.6.0 adds nine read-only WTC candidates to this
extended catalog. Only supported registers are exposed. These are separate
from the nine readings promoted to the regular boiler device in 0.5.1.
See the [registers and validation limits](docs/release-0.6.0.md).

For correlation work, call the Home Assistant service:

```text
weishaupt_wtc_lan.export_experimental_snapshot
```

It writes JSON and CSV files under:

```text
/config/weishaupt_wtc_lan_diagnostics/
```

The snapshot includes regular WTC values, network diagnostics when available,
curated experimental values, and extended experimental values when enabled. It
does not export passwords, authorization headers, tokens, cookies, or other
credentials.

## Device Detection and Naming

The integration organizes entities into separate logical Home Assistant devices.

When available, the local read-only inventory file:

```text
/sd/systable.csv
```

is used to detect installed modules and to derive default display names. Name
resolution is:

```text
explicit non-empty user override
-> detected systable.csv name
-> generic fallback
```

Detected heating-circuit names are stored separately from manual overrides as a
small parsed mapping, for example `{ "1": "Plattenwaermetauscher" }`. The raw
`systable.csv` file is not stored. Opening the integration options refreshes the
mapping when the file can be fetched; if the refresh fails, the last successful
detected names remain available.

The parser supports explicit HK markers, confirmed metadata fields that expose
`MI=0x02` with `MX=0x00`, `0x01`, or `0x02`, and the real local metadata format
confirmed on the validated installation:

```text
M02_*.BIN;<display name>;<circuit number>
```

Only `M02_*.BIN` rows are interpreted as heating-circuit display names, so a
warm-water row such as `M03_*.BIN;Warmwasserspeicher;1` is not treated as HK1.
The same inventory can also provide optional logical display names for the
Systemgeraet, Warmwasser, network device, and WTC boiler while keeping stable
device identifiers and entity unique IDs unchanged.

Observed example from a real installation:

| Logical device | Display name from the installation |
|---|---|
| HK1 | `Plattenwaermetauscher` |
| HK2 | `Fussbodenheizung` |
| HK3 | `Heizkoerper` |
| Domestic hot water | `Warmwasserspeicher` |
| Network | `GATEWAY0` |
| Boiler | `WE0` |

External heating circuits are only created when the corresponding CanApiJson module returns plausible responses.

Optional modules such as Solar are only created when inventory detection and setup-time probing indicate that the module is actually present. Registry entries are retained when a device stops responding.

## Devices and Entities

### Systemgerät

The Systemgerät device contains system-wide values:

- system operating mode
- current system operating-mode display
- outdoor temperature
- heating demand
- domestic-hot-water demand
- plate heat exchanger temperature
- upper and lower buffer-storage temperatures
- selected cascade values
- CANopen error/warning diagnostic block
- separate diagnostic device date and clock-time values
- optional device timestamp and clock drift (both disabled by default)

The SG clock is interpreted in the Home Assistant time zone. Clock sensors
require all five components from one refresh. A poll spanning local midnight,
an offset change or more than 60 seconds is discarded for clock purposes.
Ambiguous and nonexistent local times are unavailable. Other failed batches
do not invalidate a complete sample.

While a write is pending, a skipped poll or a single-target update keeps
the last complete date and time on display. The displayed clock advances
on the next valid full poll. The optional timestamp and drift still require
a fresh measurement. Clock components from different polls are never combined.

`sg_device_clock_drift` compares the device time with the midpoint of the
refresh rounded down to the minute. A positive value means the device is
ahead. The unit is seconds, with one-minute resolution. Polling latency can
account for a one-minute difference. No extra reads or clock writes are sent.

The clock tests use the IANA time zone database. On Windows, install
`tzdata` in the test environment or point `PYTHONTZPATH` to an existing
zoneinfo directory.

`Datum Anlage` and `Uhrzeit Anlage` are derived from the existing raw
Systemgeraet date/time component registers and are enabled by default. The raw
component entities remain disabled by default. Validated date byte order is:

```text
01/00/2563/02 -> year offset
01/00/2563/03 -> month
01/00/2563/04 -> day
```

### HK1 — Integrated Heating Circuit

HK1 is exposed as its own logical Home Assistant device.
The read-only heating curve slope (`02/00/254B/02`, two bytes, unsigned)
is dimensionless. On a WTC-GW 15-B the author of [#9](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/9)
matched raw 85 and 90 to 8.5 and 9.0 on the display.

Stable technical addressing:

```text
MI = 0x02
MX = 0x00
```

The read-only heating curve parallel shift uses `02/00/25AD/02` (signed,
two bytes, × 0.1 K). [#10](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/10)
reports a display comparison of 8.5 → 8.0 → 8.5 K on a WTC-GW 15-B.
Negative offsets have only been tested in software.

Entities include:

- operating mode: configured and current
- summer/winter changeover
- current status
- room target temperatures: comfort, normal, reduced, current
- measured room temperature (Raumisttemperatur) from the assigned room unit
- flow target temperatures: comfort, normal, reduced, special level, current
- current flow temperature

The measured room temperature was verified on HK1 with a WEM-RG1.
Home Assistant shows the sensor as unavailable if the controller reports
`0x8000`. A reading of 0 °C is valid. For HK2 and HK3, the integration uses
the corresponding circuit address. These addresses are covered by software
tests and still need hardware verification.

The following read-only HK1 settings were compared with a WTC-GW 15-B
display in [#11](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/11).
Other enum values retain their numeric code as `Unknown (n)`.

| HK1 setting | Address | Size | Observed value |
|---|---|---|---|
| Flow target heating limit | `02/00/25C7/02` | 2 bytes × 0.1 °C | 8.0 → 7.0 → 8.0 °C |
| Frost protection outdoor temperature | `02/00/2554/02` | 2 signed bytes × 0.1 °C | 0.0 °C |
| Heating optimization | `02/00/25A3/02` | 1 byte | 0 = Aus |
| Building construction | `02/00/256E/02` | 1 byte | 2 = leicht |

### HK2 and HK3 — External Heating Circuits

External EM-HK heating circuits are detected automatically and exposed as separate logical Home Assistant devices.

Technical addressing:

```text
HK2: MI = 0x02, MX = 0x01
HK3: MI = 0x02, MX = 0x02
```

HK2 intentionally retains the historic technical key prefix `hk_`, for example
`hk_betriebsart_vorgabe`, to preserve existing unique IDs, dashboards, and
automations. The display name still identifies the device as HK2.

Entities include:

- operating mode: configured and current
- summer/winter changeover
- current status
- room target temperatures: comfort, normal, reduced, current
- measured room temperature (Raumisttemperatur) from the assigned room unit
- flow target temperatures: comfort, normal, reduced, special level, current
- current flow temperature

### Domestic Hot Water

Domestic hot water is exposed as a separate logical Home Assistant device.

Entities include:

- current status
- one-shot hot-water push button
- normal target-temperature slider: **50 to 60 °C** in **1 °C** steps
- reduced target-temperature slider: **8 to 60 °C** in **1 °C** steps
- current target temperature
- current hot-water temperature
- circulation return temperature
- hot-water pump status
- permanent hot-water on/off switch (Betriebsart Warmwasser, MI `0x03` / OX `0x2520` / OS `0x02`, 1 = Ein, 2 = Aus)

The persistent switch is disabled by default. A contributor verified the mode
register on a WTC-GB 15-B. The switch checks the current mode before sending a
command and waits for an acknowledgement and delayed readback. See the
[hot-water switch guide](docs/release-0.6.1.md#hot-water-mode-and-operating-status).

Only enable the switch after checking that the controller offers exactly
**Ein** and **Aus** for the selected hot-water circuit. Leave it disabled
on controllers with an additional **Automatik** mode or an unverified
mapping. An enabled switch can be targeted by existing area or group actions.
Check these before enabling it. An unconfirmed change raises an action error
and leaves the switch unavailable until a fresh valid poll. Check the
controller before trying again. Disabling the entity does not restore the
previous setting.

The existing hot-water push register is a one-shot action and must not be used as a permanent on/off switch.

### WTC Boiler

The WTC boiler device contains boiler-specific runtime values:

- WTC operating phase
- burner operating phase
- flow target temperature
- boiler temperature
- return temperature
- flue-gas temperature
- VPT volume flow
- system pressure
- VPT thermal output
- remaining time until maintenance
- maintenance interval
- burner starts total
- burner operating hours total
- previous-day heat quantity:
  - total
  - heating
  - domestic hot water

The flue-gas-temperature and return-temperature registers were empirically confirmed on real hardware.

`VPT thermal output` is probed adaptively during setup. The integration tries
the confirmed address with `VS=4` first and falls back to `VS=2` for devices
that return a shorter response. A raw value of `0` remains a valid `0.0 kW`
state.

The regular WTC boiler device also exposes the empirically confirmed
`Burner Starts Total` and `Burner Operating Hours Total` counters. Mirrored
counter addresses exist on tested hardware, but the integration uses only
`09/01/2920/00` and `09/01/2921/00` for these regular entities until the
resettable-vs-lifetime distinction is verified further.

Two additional read-only measurements from [#14](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/14)
use the regular WTC refresh. No separate switch or timer is required.
The configured interval (30–600 seconds, default 30) is retained, including
an existing 60-second selection.

| Measurement | Address | GET / reply bytes | Sample on one WTC-GW 15-B |
|---|---|---|---|
| Burner target output | `07/00/2542/00` | 2 / 2 | 1569 × 0.01 % = 15.69 % |
| Internal pump electrical power | `09/01/261B/02` | 2 / 1 | 11 W |

The pump command remains a separate percentage at `09/01/2619/02`.
Fan speed and fan control use the existing sensors. The new keys retain
the PR's `_kandidat` suffix for registry compatibility. Local display
comparison and sustained batch testing are pending.

The maintenance values are read-only diagnostics. They were empirically
confirmed on tested hardware but are not used for reset or write operations.

### Weishaupt Systemgeraet Netzwerk

When at least one network value responds, the integration creates a separate
read-only `Weishaupt Systemgeraet Netzwerk` device attached to the Systemgeraet
device. The stable device identifier remains `<entry_id>_network`.

Entities include:

- Gerätename, from the optional read-only `06/00/250E/00 VS=16 GETS` string
  read when supported
- Zertifikat-CN, from the optional read-only `06/00/2511/00 VS=50 GETS` string
  read when supported
- MAC-Adresse, derived from six read-only `06/00/250C/01..06 VS=2` components
- IP mode
- IP address
- subnet mask
- gateway
- DNS server

Network values are read immediately during integration setup or reload and are
kept as cached coordinator data. During normal operation they are synchronized
at most once every 10 minutes, outside the ordinary heating-system polling
batch. A temporary network diagnostic read failure keeps the last successful
value. Network diagnostic entities are enabled by default in the entity
registry. IP mode raw value `1` is confirmed as `Manuell`; raw value `3` is
confirmed as `Automatisch (DHCP)`.

The configured device name and certificate CN use optional string-read probes.
They are created only when the string read returns a non-empty value, and string
read failure never fails setup. `06/00/2505/00` is a web UI write address and is
not used by the integration. The MAC address is exposed only when all six
components are available; the six component registers are not visible entities.

No network write support is implemented. Credentials, passwords, usernames,
cookies, tokens, and HTTP authorization data are not exposed.

The Home Assistant network device exposes a native configuration link to
`http://<configured-host>/`. Opening that local Systemgeraet web page remains an
explicit user action and may show the browser's normal authentication prompt.

### Solar

The Solar device is only created when a corresponding module is detected and setup-time probing returns plausible values.

Entities include:

- collector temperature
- lower storage temperature
- solar yield:
  - total
  - today
  - previous day

If all known Solar registers are missing or return only sentinel values, the Solar device is not created.

## Writable Controls

### Heating-Circuit Operating Mode

Each detected heating circuit exposes a writable **Operating Mode Target** select with the following values:

- Standby
- Time Program 1
- Time Program 2
- Time Program 3
- Summer
- Comfort
- Normal
- Reduced

### System Operating Mode

The Systemgerät exposes a writable **System Operating Mode** select with the confirmed values:

- Standby
- Summer
- Automatic

The Systemgeraet also exposes `Systembetriebsart aktuell`, a read-only mirror
sensor derived from the same confirmed `sg_systembetriebsart` coordinator data.
It does not add another protocol read.

Legacy HK2/HK3 operating-mode target sensor records are retained on reload.
The writable HK1/HK2/HK3 selects and distinct actual-state sensors remain.

### Write Validation

Writes are accepted as successful only when the device returns a matching CanApiJson acknowledgement.

The integration rejects:

- error responses
- missing responses
- normal read responses instead of acknowledgements
- address mismatches
- value mismatches

Always verify write operations directly on the heating system after changing operating modes.

## Confirmed CanApiJson Runtime Registers

The following registers were confirmed through real read-only API responses on tested hardware.
Manual information menu numbers are cross-referenced to Home Assistant entities
and CanApiJson addresses in
[`docs/manual-reference-map.md`](docs/manual-reference-map.md).

| Value | MI | MX | OX | OS | VS | Scaling |
|---|---:|---:|---:|---:|---:|---|
| System operating mode | `0x01` | `0x00` | `0x261E` | `0x00` | `1` | enum |
| HK operating mode target | `0x02` | circuit index | `0x2533` | `0x02` | `1` | enum |
| Outdoor temperature | `0x01` | `0x00` | `0x26B1` | `0x02` | `2` | × 0.1 °C |
| Plate heat exchanger temperature | `0x01` | `0x00` | `0x261F` | `0x02` | `2` | × 0.1 °C |
| Boiler temperature | `0x07` | `0x00` | `0x2532` | `0x00` | `2` | × 0.1 °C |
| Flue-gas temperature | `0x07` | `0x00` | `0x2537` | `0x00` | `2` | × 0.1 °C |
| Return temperature | `0x07` | `0x00` | `0x2533` | `0x02` | `2` | × 0.1 °C |
| Flow target temperature | `0x07` | `0x00` | `0x2545` | `0x00` | `2` | × 0.1 °C |
| VPT volume flow | `0x09` | `0x01` | `0x2613` | `0x02` | `2` | l/h |
| System pressure | `0x09` | `0x01` | `0x2614` | `0x02` | `2` | × 0.01 bar |
| VPT thermal output | `0x09` | `0x01` | `0x2631` | `0x02` | device-dependent response size | × 0.01 kW |
| Previous-day heat quantity: heating | `0x09` | `0x01` | `0x2626` | `0x02` | `4` | × 0.01 kWh |
| Previous-day heat quantity: hot water | `0x09` | `0x01` | `0x2627` | `0x02` | `4` | × 0.01 kWh |
| Previous-day heat quantity: total | `0x09` | `0x01` | `0x2628` | `0x02` | `4` | × 0.01 kWh |
| Burner Starts Total | `0x09` | `0x01` | `0x2920` | `0x00` | `2` | count |
| Burner Operating Hours Total | `0x09` | `0x01` | `0x2921` | `0x00` | `2` | h |

## Local Metadata Export

For troubleshooting heating-circuit name detection, call:

```text
weishaupt_wtc_lan.export_local_metadata
```

The service is read-only with respect to the heating system. It fetches
`/sd/systable.csv` and writes timestamped files under:

```text
/config/weishaupt_wtc_lan_diagnostics/local_metadata/
```

The JSON summary contains parsed heating-circuit names, persisted detected
names, whether detected-name usage is enabled, and the resolved display names.
It does not export passwords, authorization headers, tokens, cookies, or HTTP
credentials.

## Protocol Reliability Notes

The integration uses the Weishaupt CanApiJson protocol, a CAN-bus-like protocol transported as JSON over HTTP POST requests to:

```text
/ajax/CanApiJson.json
```

Read requests are sent in batches of up to **five** CanApiJson frames.

Testing on real hardware showed that larger mixed batches may cause individual frames to return `CMD_ERROR`, even when the same registers can be read successfully in smaller batches.

One WEM-SG returned errors at N06 (#19). Five-frame batches avoid that slot
and may increase the duration of a full refresh. Compare failed batches,
individual frame errors, fresh values and full cycle times at the same scan
interval, with the same enabled sensors and equivalent restart conditions.

Valid raw zero values are preserved as measurements. Only known sentinel values are treated as unavailable:

```text
0x8000
0xFFFF
0x80000000
0xFFFFFFFF
```

Examples of valid zero values:

```text
VPT volume flow = 0 l/h
VPT thermal output = 0 kW
```

## Read-only Discovery Tools

The repository includes bundled read-only PowerShell tools in:

```text
discoverytool/
```

These tools are intended for diagnostics, register verification, and structured protocol research. They do not change heating-system settings.

> [!IMPORTANT]
> On installations where the WEM cloud connection and the local JSON interface are mutually exclusive, disable the cloud connection and enable the local JSON interface before running the tools.

### WTC Snapshot and Focused Discovery Package

Use:

```text
discoverytool/weishaupt-wtc-readonly-package.zip
```

This package contains two separate read-only tools:

1. A quick WTC snapshot tool that reads:
   - confirmed Systemgerät, hydraulic, and WTC values
   - plausible WTC candidates derived from portal screenshots
   - all previously discovered native WTC response objects

2. A focused extended WTC discovery scan for:
   - burner starts
   - burner operating hours
   - pump data
   - ionization values
   - gas-valve values
   - fan speed and fan-control values
   - additional WTC and WE0 portal parameters

The focused scan uses:

```text
MI = 0x07, MX = 0x00
MI = 0x09, MX = 0x01
OX = 0x2400 to 0x2AFF
OS = 0x00 to 0x0F
VS = 1, 2, 4
```

### Broad Structured Discovery Package

Use:

```text
discoverytool/weishaupt_discovery_skript.zip
```

This package performs a broader structured read-only scan across confirmed installation modules. It exports CSV and JSONL result files for later analysis.

### Discovery Tool Documentation

Additional usage instructions are provided in:

```text
discoverytool/README.md
```

### Safety Properties

The bundled discovery tools:

- use only read-only CanApiJson GET requests
- send no SET commands
- use batches of up to five CanApiJson frames
- preserve valid raw zero values
- support checkpoint-based continuation for longer scans
- export results for offline analysis


## Version 0.5.1: confirmed WTC readings and offline-start recovery

Nine readings are now regular read-only sensors under the boiler device: fan speed, fan control, gas-valve control, gas/air ratio, four ionisation readings and internal pump target percentage. They have no EXP label and do not require experimental options. The owner explicitly requested **new regular entity IDs without EXP** for these nine readings. Other existing entity identities are unchanged. Old EXP registry/history records are retained rather than automatically deleted.

If the boiler is switched off during startup, setup now retries automatically and retains registry records instead of deleting unresponsive devices. See [0.5.1 installation and recovery](docs/release-0.5.1.md).

See [confirmed readings and entity identity](docs/confirmed-wtc-readings.md) for the exact registers, confirmation source and migration behavior. The section below describes the already-published 0.5.0 state.

## Version 0.5.0 field-validated additions

Detected HK2 now exposes **Mischerstellung Soll** and **Mischerstellung Ist** as normal read-only percentage sensors. Controller-reported positions were compared with the physical display. HK1/HK3 mixers are not inferred.

HK2/HK3 pump status sensors are added directly to their existing circuit devices without an EXP prefix or opt-in. They show controller-reported state, not an electrical or rotation measurement. ON has been observed; the existing OFF mapping still lacks a matching physical OFF capture. The optional heating-circuit candidate setting exposes the HK1 pump and unconfirmed HK1/HK3 mixer positions as diagnostics. To inspect the eight new combustion candidates, enable both experimental WTC options. They appear on **WTC Experimental Diagnostics**, retain raw-value metadata and use an **EXP** display-name prefix and explicitly remain candidates. Existing unique IDs remain unchanged. These options are off by default and add no writable heating controls.

See [field-validation evidence and limitations](docs/field-validation-0.5.0.md) for addresses, scaling, unsupported readings and the remaining checks. The 0.4.7 device-registry fixes and existing identifiers are retained.

## Experimental Register Research

Additional read-only WTC, heating-circuit, domestic-hot-water, and diagnostic parameters are currently being investigated.

Experimental candidate sensors can be enabled from the integration options for
field validation. Candidate sensors are read-only and remain unconfirmed until
they are correlated against real hardware.

Portal screenshots and structured local discovery scans indicate additional potentially useful values, including:

- burner starts
- burner operating hours
- pump modulation
- ionization signal values
- gas-valve values
- fan speed and fan-control values
- outdoor-temperature minimum and maximum
- heating-curve parameters
- heating-circuit optimization values
- domestic-hot-water loading strategy
- legionella-protection settings
- fault-memory values

Some of these values have already been discovered as raw CanApiJson objects but are not yet exposed as Home Assistant entities because their exact meaning, scaling, or behavior has not been confirmed sufficiently on real hardware.

## Protocol Research

This implementation is based on the research and documentation published in:

[BorgNumberOne/Weishaupt_CanApiJson](https://github.com/BorgNumberOne/Weishaupt_CanApiJson)

## Project History

This repository is based on the original:

[kraiz/hassio-weishaupt](https://github.com/kraiz/hassio-weishaupt)

created by Lars Kreisz.

This fork is maintained and extended by Jens Saffrich (JS TechSector).

Major enhancements include:

- support for multiple heating circuits
- separate logical Home Assistant devices
- domestic-hot-water temperature controls
- writable heating-circuit operating-mode selects
- writable system operating-mode select
- automatic module detection
- heating-circuit naming from the local inventory
- improved optional-module detection and stale-device cleanup
- additional empirically confirmed WTC boiler parameters
- bundled read-only PowerShell snapshot and discovery packages
- stricter handling of CanApiJson responses
- correct handling of sentinel values and valid zero values
- configurable polling interval
- improved Home Assistant entity and device organization

## License

MIT
