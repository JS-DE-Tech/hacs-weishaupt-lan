# Weishaupt WTC LAN 0.6.0

## Upgrade from 0.5.1

Home Assistant Core 2026.8.0 or newer is required. Back up Home Assistant, update through HACS and restart Home Assistant. For manual installation replace the entire `custom_components/weishaupt_wtc_lan` directory. Keep the existing configuration entry.

The integration retains existing names, unique IDs and device identifiers, including obsolete HK2/HK3 sensor registry records. Existing automations keep their entity references. **Review automations that previously compensated for the flue-gas and return-temperature mix-up.** The corrected values start after the update. Historical states keep their original values. No migration rewrites history.

| Existing entity | Corrected data source | Unit |
|---|---|---|
| WTC Abgastemperatur | `07/00/2537/00` | 0.1 °C per count |
| WTC Rücklauftemperatur | `07/00/2533/02` | 0.1 °C per count |

The name and source of `Kesseltemperatur` are unchanged. Display comparisons suggest that it tracks VPT flow temperature. The separate boiler flow reading below is experimental.

## Up to 25 additional entities

Availability depends on the connected modules, firmware and enabled options.

| Device | Count | Additions |
|---|---:|---|
| HK1 | 12 | Heating curve slope and parallel shift, heating-limit flow target, frost threshold, heat-up optimization, building construction, minimum and maximum flow targets, summer/winter threshold, outdoor temperature level raise, hot-water priority and room-target heating limit |
| Boiler | 2 | Burner output target in % and internal pump electrical power in W. The pump target in % stays separate. |
| System | 1 | Clock drift in seconds with one-minute resolution, disabled by default. A positive value means the device is ahead of Home Assistant. |
| WTC Experimental Diagnostics | 9 | Optional read-only candidates listed below |
| Domestic hot water | 1 | Persistent hot-water mode switch, disabled by default |

Clock readings use the Home Assistant time zone. Missing bytes, a clock change, a midnight crossing, an ambiguous or nonexistent local time, or a poll longer than 60 seconds can prevent publication of a combined timestamp and drift. The integration does not set the appliance clock.

## Experimental WTC readings

Enable both existing experimental WTC options in the integration to probe these registers. Only responding entries are added. All nine are read-only diagnostics under **WTC Experimental Diagnostics**. Some systems may report fewer values. The controller display and a register response at the same time are needed to confirm the proposed interpretations. The export service `weishaupt_wtc_lan.export_experimental_snapshot` includes the raw values for comparison.

| Candidate | MI/MX/OX/OS | Display in Home Assistant |
|---|---|---|
| Burner actual output | `07/00/2534/00` | Provisional %, raw × 0.01 |
| Boiler flow temperature | `07/00/2536/00` | Raw |
| Burner anti-cycling time | `07/00/250A/00` | Raw |
| Heating differential | `07/00/250D/02` | Raw |
| Maximum heating output | `07/00/2523/02` | Raw |
| Minimum heating pump output | `07/00/256B/02` | % |
| Maximum heating pump output | `07/00/256C/02` | % |
| Heating pump control mode | `09/01/266A/02` | Raw code. Code 9 was observed with Konstantdruck Stufe 2 on one controller. |
| Maximum VPT flow | `09/01/2629/02` | Raw |

The extended option was empty in 0.5.1. Installations with both options already enabled will automatically probe these candidates. To avoid additional experimental reads, turn off the extended option. Existing fan sensors remain on the boiler.

## Persistent hot-water switch

The new **Warmwasser** switch is disabled in the entity registry by default. Enable it only if you intend to change the persistent hot-water mode. The controller's schedule still determines when heating occurs in the enabled mode. The pump status and one-shot push button remain separate. Disabling the entity in Home Assistant does not undo a change already made on the controller.

A contributor tested the address on a WTC-GB 15-B. Check the mode on your own controller before relying on automation. A fresh valid read of `03/00/2520/02` is required. An unchanged target skips the write. A change requires a matching acknowledgement and a readback after 10 seconds. A stale response triggers a second read after another 5 seconds. The command is never resent automatically. Other queued commands can be delayed during verification. If confirmation fails, check the actual mode at the controller before issuing any new command.

## Polling and rollback

Reads use a maximum of five frames per batch. The minimum request spacing remains 300 ms. The default polling interval stays at 30 seconds, the allowed range remains 30–600 seconds and saved intervals are retained. The change addresses reported errors at position six. Long-term performance depends on the gateway and enabled registers.

To roll back, restore the complete 0.5.1 integration directory and restart without removing the config entry. The previous temperature mapping will return. Check the controller's hot-water mode before rolling back, as earlier versions have no persistent switch.

## Validation and contributions

Automated tests use Home Assistant stubs and simulated gateway replies. The release includes the work of @ChristophKomenda (#9–#14, #18, #19), @mathiaslehmann (#17) and @clemens7haar (#20). The additional WTC diagnostics and the guarded switch still require field validation across devices. No live appliance was controlled during release preparation.
