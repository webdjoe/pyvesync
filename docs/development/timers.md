# Timers

Most VeSync devices have a countdown timer that turns the device on or off
when it ends. This page describes how pyvesync models timers, which APIs the
devices use, and what is known about how the devices handle them.

## Public interface

Every device has three timer methods, declared on
[`VeSyncBaseDevice`][pyvesync.base_devices.vesyncbasedevice.VeSyncBaseDevice].
Devices without timer support keep the base-class stubs, which log a debug
message and return `False` or `None`.

| Method | Purpose |
| ------ | ------- |
| `get_timer()` | Read the timer from the API and set `state.timer` |
| `set_timer(duration, action=None)` | Start a timer of `duration` seconds |
| `clear_timer()` | Cancel the running timer |

The timer is held in `state.timer`, a
[`Timer`][pyvesync.utils.helpers.Timer] object, or `None` when no timer is
known. `Timer` holds the `timer_duration` in seconds, the `action` (`on` or
`off`) and the timer `id`. It counts down locally from the last update:
`time_remaining`, `running` and `done` are computed from the time the timer
was last set or read (`update_ts()`).

The Classic 200S, Classic 300S, Dual 200S, LV600S (LUH-A602S), OasisMist 4.5L
(LUH-O451S and LUH-O601S) and OasisMist 1000S humidifier classes don't count
down correctly yet, and will be corrected separately: `set_timer()` stores the timer with no time remaining,
so it reads as done at once, and `get_timer()` stores the full timer length
instead of the time remaining.

`state.timer` is set in up to three ways, depending on the device:

1. `get_timer()` reads the timer list and keeps the first timer.
2. `set_timer()` stores the new timer after the API accepts it.
3. Some devices report the remaining seconds in their status (`timerRemain`),
   so `update()` builds or refreshes the timer while it runs. On the
   [`VeSyncAirTimerV2`][pyvesync.devices.vesyncpurifier.VeSyncAirTimerV2]
   purifiers, a status timer keeps the id and duration of a timer set earlier,
   and becomes `None` when the status reports 0. The Vital 100S, Vital 200S
   and Everest Air purifiers, the tower fan, and the Superior 6000S and LV600S
   (LUH-A603S) humidifiers store a new timer with the remaining seconds as its
   duration and id 1, and don't clear `state.timer` when the status reports 0.

## Timer APIs

Each device family uses one of these request sets. The request and response
shapes are in `models/bypass_models.py` and the device modules.

| Family | Read | Add | Cancel | Timer id |
| ------ | ---- | --- | ------ | -------- |
| Bypass V1 cloud (ESW15 and outdoor outlets, wall and dimmer switches, ESL100 bulbs) | `timer/getTimers` | `timer/addTimer` (`counterTime`, `action`) | `timer/deleteTimer` (`timerId`) | Large id assigned by the cloud |
| 7A outlet | `GET /v2/device/{cid}/timer` | `POST /v2/device/{cid}/timer` | `DELETE /v2/device/{cid}/timer/{id}` | Assigned by the cloud |
| Bypass V2, V1-style timer (Core purifiers, ESW10 outlet, Classic 200S, Classic 300S, Dual 200S, LUH-A602S, LUH-O451S and LUH-M101S humidifiers) | `getTimer` | `addTimer` (`action`, `total`) | `delTimer` (`id`) | 1 |
| Bypass V2, V2 timer (Vital Pet, Vital Pet Pro, Core 300S MaxAQ and Eleva 500X purifiers, LV600S LUH-A603S humidifier) | `getTimerV2` | `addTimerV2` (`startAct`, `total`) | `delTimerV2` (`id`) | 1 (`VeSyncAirTimerV2` purifiers: the id the add response returns, else 1) |
| Bypass V2, Vital 100S, Vital 200S, EverestAir and Sprout Air purifiers | `getTimer` | `addTimerV2` (`startAct`, `tmgEvt.clkSec`) | `delTimerV2` (`id`, `subDeviceNo`) | 1 |

The tower fan (LTF-F422S) uses its own `getTimer`, `setTimer` and
`clearTimer` requests.

Two classes differ from the app captures and will be corrected separately:
the Vital, EverestAir and Sprout classes read the timer with `getTimer`
instead of `getTimerV2` and send the timer length as `tmgEvt.clkSec` instead
of `total`, and the LUH-M101S class uses the V1-style requests although an EU
capture shows the V2 timer requests.

## Single-timer devices

The VeSync app handles a single timer on every timer screen. It reads the
timer list, uses the first timer, and shows either that timer with a Cancel
button or the page to add one. It never adds a timer while one is running.
It shows the timer with the id the add response returns, and cancels the
loaded or added timer by its id. When it has no id, it sends id 1.

Bypass V2 devices hold one timer slot. In every capture its id is 1:

- Adding a timer returns id 1.
- Adding a second timer while the first is running returns id 1 and
  replaces the running timer. The list then holds only the new timer.
- Deleting id 1 succeeds, also when no timer is running.

For these devices [`DEFAULT_TIMER_ID`][pyvesync.const.DEFAULT_TIMER_ID] (1)
is the fallback id. A device that follows the app does not read the timer
list before adding or cancelling a timer:

- `set_timer()` sends the add request without checking for a running timer.
  It stores the timer with the id the add response returns, or
  `DEFAULT_TIMER_ID` when the response has none.
- `clear_timer()` sends the cancel request with the id of the known timer
  (`state.timer`), or `DEFAULT_TIMER_ID` when no timer is known, and sets
  `state.timer` to `None` on success.
- A status poll that reports a running timer keeps the known id. With no
  known timer it stores one with `DEFAULT_TIMER_ID`.

The purifiers built on the shared
[`VeSyncAirTimerV2`][pyvesync.devices.vesyncpurifier.VeSyncAirTimerV2] class
follow this: the Vital Pet family (Vital Pet LAP-P201S and Vital Pet Pro
LAP-P501S), the Core 300S MaxAQ (LAP-C341S) and the Eleva 500X (LAP-C511S).
The LV600S (LUH-A603S) humidifier follows it in part: it doesn't read the
timer list before adding or cancelling a timer, and `clear_timer()` sends id 1
when no timer is known, but a status poll doesn't keep the known id. Other
device families are being moved to it one family at a time.

Bypass V1 cloud devices and the 7A outlet use large ids assigned by the
cloud, so `DEFAULT_TIMER_ID` does not apply to them. They need the id from
`set_timer()` or `get_timer()` before `clear_timer()` can cancel a timer.

## Adding timer support to a device

Only implement the timer requests that have been captured from the VeSync app
(see [Capturing](capturing.md)). When the device uses one of the request sets
above, follow the closest existing device class. For a bypass V2 device with
one timer slot, store the id the add response returns (else
`DEFAULT_TIMER_ID`), cancel by the stored id (else `DEFAULT_TIMER_ID`), and do
not read the timer list in `set_timer()` or `clear_timer()`.
