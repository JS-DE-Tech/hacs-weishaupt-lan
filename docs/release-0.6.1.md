# Weishaupt WTC LAN 0.6.1

This patch improves feedback from the persistent hot-water switch introduced
in 0.6.0. Thanks to [@clemens7haar](https://github.com/clemens7haar) for
[the original switch](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/20),
the report of a temporary state reversal and the follow-up hardware test.
The [original contribution](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/commit/6052f91)
retains its authorship.

## Upgrade and rollback

Back up Home Assistant, update through HACS and restart Home Assistant. For
manual installation replace the entire `custom_components/weishaupt_wtc_lan`
directory. Keep the existing configuration entry. Home Assistant Core
2026.8.0 or later is required. If upgrading from before 0.6.0, first review
the [temperature mapping correction](release-0.6.0.md#upgrade-from-051).

There are no new entities or changes to unique IDs, saved intervals, names
or device assignments in this patch. Existing switch activation is preserved.
The switch remains disabled by default for new installations. To roll back,
restore the complete 0.6.0 integration directory and restart. Software rollback
and disabling the entity both leave the controller's current setting in place.

## Hot-water mode and operating status

| Register (MI/MX/OX/OS) | VS | Meaning |
| --- | ---: | --- |
| `03/00/2520/02` | 1 | Persistent mode, 1 = Ein, 2 = Aus |
| `03/00/2569/02` | 1 | Reported operating status, including 0 = Standby: inaktiv |
| `03/00/252C/02` | 2 | Active target temperature, in tenths of a degree Celsius |
| `03/00/2549/02` | 1 | One-shot hot-water push, separate from the switch |

Enable the switch only after checking that the selected circuit offers exactly
**Ein** and **Aus**. Leave it disabled where the controller has an extra mode
such as **Automatik** or where the mapping is uncertain. Check automations
that target groups or areas before enabling the entity. Firmware and module
support vary. See the [register reference](confirmed-registers.md#domestic-hot-water-registers).

An enabled circuit may be in standby. A dashboard should use the switch
state for its **Ein** and **Aus** buttons, the operating status for the
**Standby** indication, and the measured temperature for the storage reading.
Keep an unavailable switch disabled. The integration does not install a
dashboard. The mode command leaves schedule entries, normal and reduced
temperature settings and the one-shot push register untouched. Actual heating
and pump operation depend on the controller.

## What happens after a command

1. The write queue waits 750 ms to group pending work. A second pending
   hot-water command is rejected. A fresh, valid mode read is required.
   An unchanged target skips the write. Cancellation before dispatch skips
   the command.
2. A change sends one SET. The reply must acknowledge the full address
   including VS. An echoed value must match the one-byte target. Malformed,
   ambiguous or conflicting replies cannot confirm the change.
3. After a matching acknowledgement the coordinator reads the mode after
   10 seconds. An old or missing reading permits one further GET after
   another 5 seconds. The SET is never automatically repeated. If confirmation
   fails, Home Assistant reports an action error and the mode stays unavailable
   until a fresh valid poll. Check the controller before issuing another command.
4. After confirmation and queue drain, a single additional request reads
   the configured status and current target during the existing 10-second
   wait for the full refresh. The switch is already confirmed at this point.
   Missing or invalid responses leave the previous measurements in place.
   A failed early read does not undo confirmation or cancel the full refresh.
   A controller can still return old readings until the next poll.
5. A poll that started before the command cannot overwrite newer targets,
   status or active target temperature. Unrelated measurements, including
   zero, remain usable. A new command supersedes any pending early refresh.
   The limit remains five frames per batch with a 300 ms minimum request gap.

During writes or skipped polls, the last complete five-component clock sample
keeps **Datum Anlage** and **Uhrzeit Anlage** visible. The display advances
on the next valid full poll. An incomplete new clock sample invalidates the
display. The optional timestamp and drift still require fresh measurements.
The integration never writes to the appliance clock.

## Field results

The [contributor's 0.6.0 retest](https://github.com/JS-DE-Tech/hacs-weishaupt-lan/pull/20#issuecomment-7681212274)
on a WTC-GB 15-B K with WEM-SG reported about 22 seconds between each
switch change and the status update. The switch stayed at the selected value.

A separate installation running Home Assistant Core 2026.12.2 was checked
with one manually operated off/on cycle per build. Both builds still had a
0.6.0 manifest during testing. The second used the integration code shipped
in 0.6.1. Times below come from Home Assistant Recorder state changes.

| Delay after confirmed switch change | Earlier build | Updated build |
| --- | ---: | ---: |
| Off to Standby | 22.336 s | 0.476 s |
| On to normal schedule | 22.184 s | 0.453 s |
| Off to active target update | 22.336 s | 0.476 s |
| On to active target update | 22.184 s | 0.454 s |

These intervals exclude the time from the user's action to switch confirmation.
The active target on this installation went from 60 °C to 8 °C and back.
These temperatures are installation-specific. The saved targets and observed
heating circuit modes remained unchanged. Neither cycle showed an unexpected
switch reversal within 13 seconds or during subsequent observations.
Both date and time briefly became unavailable on the earlier build. Neither
sensor recorded an unavailable or unknown state during the updated cycle.

An older poll overwriting a newer state was reproduced with simulated
responses. The field measurements cannot establish the cause of the originally
reported reversal, the raw ACK contents or whether a second GET was needed.
They do not establish timing guarantees for other models, firmware versions
or simultaneous one-shot requests.

## Automated verification

Run `python -m unittest discover -s tests` with IANA time zone data available.
The 156 tests use Home Assistant stubs and simulated gateway replies. They
cover both switch directions, invalid ACKs, stale or missing readback,
communication loss, cancellation, overlapping polls, delayed status reads,
clock availability and valid zero values. These tests do not operate a heater.
