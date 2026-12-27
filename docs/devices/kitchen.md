# VeSync Air Fryers

pyvesync supports these Cosori smart air fryers. All of them are in
`manager.devices.air_fryers` after `get_devices()`.

| Model | Class | Chambers | Preheat | Pause / resume | Unit before first `update()` |
| --- | --- | --- | --- | --- | --- |
| CS137-AF, CS158-AF (3.7 and 5.8 Qt.) | `VeSyncAirFryer158` | 1 | ✔ | ✔ | °F |
| CAF-DC601S TurboBlaze 6 Qt. | `VeSyncTurboBlazeFryer` | 1 | ✔ | | °F |
| CS358-AF Smart 5.8 Qt. (US) | `VeSyncAirFryer358` | 1 | ✔ | | °F |
| CAF-P583S Dual Blaze 6.8 Qt. (KUS, KEU) | `VeSyncDualBlazeFryer` | 1 | | | °F (KUS), °C (KEU) |
| CAF-TF101S Dual Air Fryer | `VeSyncDualAirFryer` | 1, 2, whole, both | | | °C |
| CAF-DC111S-AEU Turbo Tower Pro | `VeSyncDualAirFryer` | 1 (upper), 2 (lower), both | | ✔ | °C |

The CAF-TF102S uses `VeSyncDualAirFryer` and the same chambers, without the
Dry mode. Its mapping comes from the VeSync app and is pending hardware
verification. The CAF-P583S KEU has no packet capture; it is assumed to match
the KUS apart from its Celsius unit. The CAF-DC111S-AEU mapping comes from
the VeSync app and the status captures supplied with PR #536.

The CS358-AF sends the CAF-DC601S requests and adds `cook_from_preheat()`.
Its mapping comes from a packet capture of the VeSync app. Its requests are
the ones PR #557 tested on a CS358-AF (US) in Fahrenheit.

- Only the US model (config module `WiFiBTOnboarding_AirFryer_CS358-AF_US`) is
  supported. A CS358-AF with any other config module is skipped with a
  warning.
- Temperatures are 170-400 °F in 10 °F steps, or 75-205 °C in 5 °C steps as
  on the CS158-AF. A request is rounded to the nearest step (see
  [Temperature limits](#temperature-limits)). The app's Celsius preset
  defaults are not all multiples of 5, so those are sent rounded: Steak's
  204 °C is sent as 205 °C and Manual's 177 °C as 175 °C.
- Keep Warm reports `keeping`, which maps to `COOKING`, as on the CAF-P583S.
  No capture shows it; PR #557 saw it on the fryer.
- Cook times must be 1-60 minutes in whole minutes, as in the app's picker
  (see [Cook time limits](#cook-time-limits)).
- A recipe is sent with its mode's own recipe ID, name and type, as the app
  sends it. Another fryer's preset, such as `AirFryerPresets.custom`, starts
  the CS358-AF's Manual mode.
- `current_temp` is always `None`: the fryer reports 0.
- Cloud pause and resume are not supported.
- A `preheat_time` only turns preheat on. The fryer chooses the preheat
  length, and the next `update()` reports it; until then the state shows the
  `preheat_time` you passed.
- A program loaded in the app is read from its active step.

Every fryer has `set_mode()`, `set_mode_from_recipe()`, `end()` and
`update()`. `stop()` and `resume()` are implemented for the CS137/CS158 and
the CAF-DC111S-AEU, `cook_from_preheat()` for the CS137/CS158 and the
CS358-AF; on the other fryers they log a message and return `False` without
sending a request. Air fryers have no on/off command and no `turn_on()` /
`turn_off()`; the CS137/CS158 `toggle_switch()` is deprecated and sends no
request.

## Contents

<!-- markdownlint-disable MD052 -->

- Guides
    - [Quick start](#quick-start)
    - [Cooking](#cooking)
    - [Recipes](#recipes)
        - [Start on the appliance (`ready_start`)](#start-on-the-appliance-ready_start)
    - [Controlling a cook](#controlling-a-cook)
    - [Reading status](#reading-status)
    - [Chambers](#chambers)
        - [Different recipes per chamber (CAF-DC111S-AEU)](#different-recipes-per-chamber-caf-dc111s-aeu)
    - [Cook modes](#cook-modes)
    - [Temperature limits](#temperature-limits)
    - [Cook time limits](#cook-time-limits)
    - [Temperature units](#temperature-units)
- [API reference](#api-reference)
    - [FryerState Class][pyvesync.base_devices.fryer_base.FryerState]
    - [VeSyncAirFryer158][pyvesync.devices.vesynckitchen.VeSyncAirFryer158] - CS137-AF and CS158-AF
    - [VeSyncTurboBlazeFryer][pyvesync.devices.vesynckitchen.VeSyncTurboBlazeFryer] - TurboBlaze CAF-DC601S
    - [VeSyncDualBlazeFryer][pyvesync.devices.vesynckitchen.VeSyncDualBlazeFryer] - Dual Blaze CAF-P583S-KUS
    - [VeSyncDualBlazeFryerEU][pyvesync.devices.vesynckitchen.VeSyncDualBlazeFryerEU] - Dual Blaze CAF-P583S-KEU
    - [VeSyncAirFryer358][pyvesync.devices.vesynckitchen.VeSyncAirFryer358] - CS358-AF
    - [VeSyncDualAirFryer][pyvesync.devices.vesynckitchen.VeSyncDualAirFryer] - CAF-TF101S, CAF-TF102S and CAF-DC111S-AEU
    - [VeSyncFryer Base Class][pyvesync.base_devices.fryer_base.VeSyncFryer] - Abstract base class

## Quick start

```python
import asyncio
from pyvesync import VeSync


async def main():
    async with VeSync(username="EMAIL", password="PASSWORD") as manager:
        await manager.login()
        await manager.get_devices()

        fryer = manager.devices.air_fryers[0]
        await fryer.update()
        print(fryer.state.cook_status, fryer.temp_unit)

        # Set up 15 minutes at 400 °F (converted on Celsius fryers). The fryer
        # waits for its Start/Pause button; ready_start=False starts at once.
        if await fryer.set_mode(15 * 60, 400, temp_unit='f'):
            print(fryer.state.cook_time_remaining)

        await fryer.end()


asyncio.run(main())
```

Every control method returns `True` when the device accepted the command and
`False` otherwise. A rejected argument (unsupported chamber, cook mode,
temperature, time or unit) returns `False` before any request is sent, with a
log message saying why. An error code from the fryer, or a response pyvesync
can't read, is logged: a control method returns `False`, and `update()` keeps
the last state (see below). Errors in the API call itself are raised, as on
every device: a connection failure or timeout raises `VeSyncServerError`, and
HTTP status, authentication, rate-limit and server errors raise too (see
[Errors and Exceptions](../development/utils/errors.md)).
`manager.update_all_devices()` catches and logs these for each device, and
raises only a rejected re-login (`VeSyncInvalidCredentialsError`).

A failed or unreadable `update()` (no response, an error code, an unknown
cook status, an out-of-range step) logs a message and leaves the chamber
state as it was, so a command afterwards still sees the last known phase.
On the dual-chamber fryers (CAF-TF101S/TF102S, CAF-DC111S-AEU) both
chambers take the connection status and update time from the response, and
a chamber with an unknown status keeps its state.
A reported temperature unit pyvesync does not recognise is logged and the
current unit kept.

A command the fryer refuses returns `False` and leaves the state as it was;
`fryer.last_response` names the reason. For example, the CAF-DC111S-AEU can
refuse a Sync cook (`chamber=BOTH`) with `BYPASS_SYNC_FINISH_FAIL_1` (open
the other basket), `BYPASS_SYNC_FINISH_FAIL_2` (reduce the cooking time of
the current basket) or `BYPASS_AVATAR_SYNC_FAIL` (Sync cannot start while
cooking).

## Cooking

```python
async def set_mode(
    self,
    cook_time: int,
    cook_temp: int,
    *,
    temp_unit: TemperatureUnits | str | None = None,
    preheat_time: int | None = None,
    cook_mode: str | None = None,
    chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1,
    ready_start: bool = True,
) -> bool: ...
```

- `cook_time` and `preheat_time` are in **seconds**, as whole numbers. A
  fraction of a `preheat_time` is always dropped. A fraction of a `cook_time`
  is dropped too, except on the fryers with per-mode time limits, which reject
  it.
  `cook_time` must be at least 1 second. The CS137/CS158 API counts in whole
  minutes, so pyvesync rounds the time down to the minute (90 s is sent as
  1 minute) and rejects a `cook_time` under 60 s. The CAF-TF101S/TF102S,
  CAF-DC111S-AEU and CS358-AF also check each mode's range and step (see
  [Cook time limits](#cook-time-limits)). Other fryers have no upper limit: a
  longer time is sent as given and the fryer may refuse it.
- `cook_temp` is in the fryer's `temp_unit`, or in `temp_unit` if you pass
  one (see [Temperature units](#temperature-units)).
- With no `cook_mode`, the fryer's default preset is used: Manual Cooking on
  the CS137/CS158, Manual (`Custom`, recipe ID 11) on the CS358-AF and Air
  Fry on the others. Only the preset's mode, recipe ID, name and type are
  sent; the time and temperature are yours. See [Cook modes](#cook-modes) for
  the other modes.
- The temperature is rounded to the nearest step of the mode, never
  rejected for being off-step, and then checked against the mode's range
  (see [Temperature limits](#temperature-limits)).
- `preheat_time` starts a preheat phase on fryers with preheat. There it must
  be 0 (no preheat) or at least one API time unit: 1 second, or 60 seconds on
  the CS137/CS158, which also rounds it down to whole minutes. A negative or
  shorter time returns `False` without a request. On the CAF-DC601S, as on
  the CS358-AF, the request has no preheat length: a `preheat_time` above 0
  only turns preheat on, and the state shows the `preheat_time` you passed
  until the next `update()`. The CAF-P583S and the dual-chamber fryers
  (CAF-TF101S/TF102S, CAF-DC111S-AEU) have no preheat and drop it. The
  dual-chamber fryers' `set_mode()` drops it silently; `set_mode()` on the
  CAF-P583S, and `set_mode_from_recipe()` on any of these fryers, logs it at
  debug level.
- `ready_start` (default `True`) sends the cook without starting it: the fryer
  waits for its Start/Pause button. `ready_start=False` starts it at once. See
  [Start on the appliance](#start-on-the-appliance-ready_start).

After a successful command the chamber's state is set from the request
(status, set time, remaining time, temperature and mode), and the remaining
times count down locally. The next `update()` replaces them with what the
device reports.

## Recipes

`get_mode_recipe(cook_mode)` returns a cook mode's preset at the VeSync app's
default time and temperature, as an `AirFryerPresetRecipe`, or `None` if the
fryer has no such mode. Pass it to `set_mode_from_recipe()`, changing the
time, temperature or preheat first if needed:

```python
from dataclasses import replace
from pyvesync.const import AirFryerCookModes

recipe = fryer.get_mode_recipe(AirFryerCookModes.ROAST)
if recipe is not None:
    recipe = replace(recipe, cook_time=25 * 60, preheat_time=3 * 60)
    await fryer.set_mode_from_recipe(recipe)
```

`AirFryerPresetRecipe` holds `recipe_name`, `cook_mode`, `recipe_id`,
`recipe_type`, `target_temp`, `temp_unit` (`'f'` or `'c'`), `cook_time` and
`preheat_time` (both in seconds; `preheat_time` is optional). The recipe's
temperature is converted to the fryer's unit if needed, rounded and checked
against the limits of the recipe's `cook_mode`. The times are checked as for
`set_mode()`. The recipe's `cook_mode` must be one of the fryer's modes (see
[Cook modes](#cook-modes)); otherwise the method returns `False` without a
request. Its mode, ID, name and type are sent as given (the CS358-AF sends
its mode's own ID, name and type), so start from `get_mode_recipe()` rather
than inventing them. `cook_mode` is the API mode
string (`'AirFry'`, `'poultry'`) or an `AirFryerCookModes` key; the API mode
string is what is sent. A recipe `temp_unit` that does not start with `c` or
`f` returns `False` without a request.

`fryer.default_preset` is the recipe `set_mode()` copies when no `cook_mode`
is given. Each fryer has its own copy, so changing it affects only that
fryer. Its own time and temperature are pyvesync defaults and can differ
from `get_mode_recipe()` for the same mode; use `get_mode_recipe()` for the
app's defaults.

### Start on the appliance (`ready_start`)

`set_mode()`, `set_mode_from_recipe()` and `set_chamber_modes()` take
`ready_start`, which defaults to `True` on every fryer. The request then sends
`readyStart` true: the fryer receives and shows the settings, and starts when
its Start/Pause button is pressed. In the EU the VeSync app starts cooks this
way, referring to IEC/EN 60335-1 and IEC/EN 60335-2-9. Pass
`ready_start=False` to start the cook at once, without the button.

While it waits, the fryer reports `READY`. The CS137/CS158 has no `ready`
status: it reports `COOK_STOP`, or `PREHEAT_STOP` for a program with preheat,
with the time not counting down. After a successful request the chamber state
is set to that status locally; the next `update()` replaces it with what the
fryer reports.

On the CS137/CS158 the waiting state has the paused statuses, so `can_resume`
is True and `end()` sends the matching cook or preheat command. Its status has
no field that tells a waiting cook from a paused one. `resume()` sends the
app's resume of a paused cook (`cookStatus` `cooking`, or `preheatStatus`
`heating` for a preheat) and sets `COOKING` or `HEATING` locally with the full
time.

On the other fryers a `READY` chamber is not paused, so `can_resume` is False.
`resume()` returns `False` without a request, except on the CAF-DC111S-AEU:
it sends `resumeWork` and leaves the chamber `READY` until the next
`update()`.

No capture shows whether either resume starts a waiting cook without the
button. The VeSync app never sends one while the fryer waits: its waiting
screens ask for the button on the fryer and offer only Stop.

Both values were tested on the CAF-DC111S-AEU. In the VeSync app's captures,
every start with `readyStart` true waits for the button: the CAF-TF101S,
CAF-DC601S, CAF-P583S-KUS and CS358-AF report `ready`, and the CS137/CS158
reports `cookStop` or `preheatStop`. The CS137/CS158 captures with false start
at once.

## Controlling a cook

| Method | What it does | Fryers |
| --- | --- | --- |
| `end(chamber)` | Ends the cook or preheat and returns the chamber to standby. | All |
| `stop(chamber)` | Pauses the cook or preheat. | CS137/CS158, CAF-DC111S-AEU |
| `resume(chamber)` | Resumes a paused cook or preheat. | CS137/CS158, CAF-DC111S-AEU |
| `cook_from_preheat(chamber)` | Starts the cook once preheat has finished (`PREHEAT_END`). | CS137/CS158, CS358-AF |

On the CS137/CS158, `end()`, `stop()` and `resume()` use the last known
status (from `update()` or the last successful command) to choose between the
cook and preheat commands. Paused, basket-out and preheat-finished count as in
a phase.

- `stop()` and `resume()` are always sent: the preheat command during a
  preheat phase, otherwise the cook command (also in standby). They don't
  check whether the fryer is already paused or running.
- `end()` returns `False` without a request when the fryer is in neither a
  cook nor a preheat phase (standby, or `APPOINTING`, so a scheduled cook
  cannot be cancelled).
- Every successful command sets the state to the phase it sent (`stop()`
  gives `COOK_STOP` or `PREHEAT_STOP`, `resume()` gives `COOKING` or
  `HEATING`), so the next command picks the matching one without an
  `update()`. The remaining time carries over, so `resume()` while running
  does not restart the countdown.

Call `update()` first if the fryer may have changed state on its own.

The CAF-DC111S-AEU pauses and resumes with `pauseWork` / `resumeWork` and a
`chamber` (the app has no pause button, the fryer's panel does). `stop(1)` or
`stop(2)` pauses one chamber while the other keeps cooking; `BOTH` pauses
both in one request. A paused chamber reports `cookStop` with its remaining
time held, and during a Sync cook the other chamber's `HOLD` wait stops too.
pyvesync sets only the chambers it paused to `COOK_STOP`: after `stop(1)`, a
chamber in `HOLD` stays `HOLD` locally and its wait keeps counting down until
the next `update()`. `stop(BOTH)` sets both cooking chambers, including one
in `HOLD`, to `COOK_STOP`.
`resume()` continues from the held time. Verified on firmware 2.0.02 (MCU
1.0.10). A `READY` chamber stays `READY` locally after `stop()` or `resume()`;
no capture shows either while the fryer waits for its button. The TF101S/TF102S
have no `RESUMABLE` feature, so `stop()` and `resume()` return `False` without
a request there.

On the dual-chamber fryers, pulling a basket out pauses that chamber
(`pullOut`) and pushing it back in resumes it; no TF101S capture of this
exists yet.

## Reading status

`update()` polls the device. Single-chamber fryers keep their status in
`fryer.state`; dual-chamber fryers have `state_chamber_1` and
`state_chamber_2` (`state` is `state_chamber_1`), and `get_chamber_state()`
returns the state for one chamber. All times are in seconds and all
temperatures in the fryer's `temp_unit`.

| Attribute | Meaning |
| --- | --- |
| `cook_status` | An `AirFryerCookStatus` member (see below). |
| `cook_mode`, `recipe` | The API mode string and recipe name of the current or last cook (`cook_mode` is kept in standby). After a local command, `recipe` is set only on the dual-chamber fryers; the other fryers fill it on `update()`. |
| `cook_set_temp`, `current_temp` | The set and measured temperatures. The dual-chamber fryers' status has no measured-temperature field, so `current_temp` stays `None`. The CS358-AF reports 0, so its `current_temp` is also `None`. In standby, `current_temp` is `None` except on the CAF-P583S, whose standby status carries the sensor reading. |
| `cook_set_time`, `preheat_set_time` | The set cook and preheat times. The CS137/CS158 reports no cook time during preheat, so its `cook_set_time` is `None` after an `update()` in a preheat status, and right after a default `ready_start=True` preheat start. |
| `cook_time_remaining`, `preheat_time_remaining` | Remaining cook and preheat time, counting down from the last update while running (and during `HOLD` while the other chamber cooks, where `cook_time_remaining` is the wait before the chamber starts). `None` outside that phase. |
| `total_time_remaining` | Time until the cook finishes, preheat included. `None` in standby, and on the CS137/CS158 during preheat, which reports no cook time (once an `update()` has run, or right after a default `ready_start=True` preheat start). |
| `is_cooking`, `is_preheating`, `is_running` | `is_cooking` is True in `COOKING`, `is_preheating` in `HEATING`, `is_running` in either. All three are False in `READY`, where nothing heats until the Start button is pressed. To treat a waiting program as active, check `is_in_cook_mode` or `cook_status`. |
| `is_in_cook_mode`, `is_in_preheat_mode` | True in any cook or preheat status, running or not (for example `COOK_STOP`, `COOK_END`, `PREHEAT_END`), and with the basket out during that phase. |
| `can_resume` | True when paused (`COOK_STOP` or `PREHEAT_STOP`), which includes a CS137/CS158 `ready_start` program that waits for the button. False in `READY`. |

`AirFryerCookStatus` values (from `pyvesync.const`). Not every fryer reports
every status:

| Member | Meaning |
| --- | --- |
| `STANDBY` | Idle. |
| `HEATING` | Preheating. |
| `PREHEAT_STOP` | Preheat paused. On the CS137/CS158 also a preheat waiting for the start button (`ready_start`). |
| `PREHEAT_END` | Preheat finished, waiting for `cook_from_preheat()` (CS137/CS158, CS358-AF). |
| `COOKING` | Cooking. |
| `COOK_STOP` | Cook paused. On the CS137/CS158 also a cook waiting for the start button (`ready_start`). |
| `PULL_OUT` | Basket pulled out. |
| `COOK_END` | Cook finished. |
| `READY` | Set up and waiting to start on the fryer (`ready_start`). Counts as cook mode; `is_running` is False. Not reported by the CS137/CS158, which uses `COOK_STOP` or `PREHEAT_STOP`. |
| `APPOINTING` | Waiting for a delayed start set in the app (CS137/CS158). pyvesync cannot set one. |
| `HOLD` | Sync cook with different times: this chamber waits so both finish together (CAF-DC111S-AEU). `cook_time_remaining` is the wait and `total_time_remaining` includes the cook; both count down only while the other chamber is cooking, and stop while it is paused. Counts as cook mode; `is_running` is False. Start one with `set_chamber_modes()`, the app or the fryer; pyvesync's `BOTH` sends the same settings to both chambers, so it does not report this status. `quit_sync()` ends the wait: the chamber starts at once with its full cook time. |

The CAF-P583S and CS358-AF status maps map `keeping` (keep-warm) to
`COOKING`; no capture of it exists yet. `COMPLETED` and `UNKNOWN` are in the enum but no supported
fryer reports them.

The CAF-TF101S and CAF-TF102S also map `HOLD` and `COOK_END`. That follows the
VeSync app; no capture or report shows either status on these models.

Each state's `to_dict()` / `to_json()` gives all of these values at once.

## Chambers

Every fryer method that targets a basket takes a `chamber` argument, an
`AirFryerChamber` member (from `pyvesync.const`) or its integer value. The
values match the API's `workChamber` / `chamber` fields.

| Member | Value | Meaning |
| --- | --- | --- |
| `CHAMBER_1` | 1 | Chamber 1 (left; upper on the CAF-DC111S-AEU). The default, and the only chamber on single-basket fryers. |
| `CHAMBER_2` | 2 | Chamber 2 (right; lower on the CAF-DC111S-AEU). Dual-chamber fryers only. |
| `WHOLE` | 3 | The merged basket with the divider removed. CAF-TF101S/TF102S only (`WHOLE_CHAMBER` feature). |
| `BOTH` | 4 | Both chambers with the same settings, sent as the app's Sync mode (both chambers finish together). Dual-chamber fryers only. |

`supported_chambers` lists the chambers a fryer accepts, and `is_dual_chamber`
is True for dual-basket models.

On a dual-chamber fryer:

```python
from pyvesync.const import AirFryerChamber

await fryer.set_mode(600, 200, chamber=AirFryerChamber.CHAMBER_2)
await fryer.set_mode_from_recipe(recipe, chamber=AirFryerChamber.BOTH)
await fryer.end(AirFryerChamber.BOTH)

await fryer.update()
chamber_state = fryer.get_chamber_state(AirFryerChamber.CHAMBER_2)
if chamber_state is not None:
    remaining = chamber_state.cook_time_remaining
```

A chamber the fryer does not support makes the method return `False` without
sending a request. `get_chamber_state()` returns `None` (with a debug log)
for `BOTH`, which names two states (read `state_chamber_1` and
`state_chamber_2` instead), and for a chamber the fryer does not support.

`sync_chambers` and `work_chamber` are read-only. `update()` sets both from
the device; `sync_chambers` is also set by a successful start, `end(BOTH)`
or `quit_sync()`.
They are the same on the fryer and on both chamber states, and on
single-chamber fryers they are always `False` and `None`.

- `sync_chambers` is True only when the device reports the app's Sync mode
  (both chambers finish together). The app's Match mode reports False. A
  successful `set_mode()` or `set_mode_from_recipe()` also sets it (True for
  `BOTH`, False otherwise), as does `set_chamber_modes()` (True for `SYNC`,
  False for `MATCH` and `OFF`), and `end(BOTH)` and `quit_sync()` clear it.
- `work_chamber` is the chamber the device reports as active. It is `None`
  when the fryer is idle, and always `None` on single-chamber fryers. Besides
  `update()`, a successful `WHOLE` start sets it to `WHOLE`, any other start
  clears a `WHOLE` value, and a successful `end(WHOLE)` or `end(BOTH)` clears
  it.

To cook both chambers, pass `chamber=AirFryerChamber.BOTH`. During a Sync
cook, `end()` with one chamber sends an end for that chamber only; use
`end(AirFryerChamber.BOTH)` to end both. During a whole-basket cook
(`work_chamber` is `WHOLE`), `end()` with the default `CHAMBER_1` ends the
whole basket.

### Different recipes per chamber (CAF-DC111S-AEU)

`set_chamber_modes()` starts a cook in both chambers from recipes. With the
default `ready_start=True` both chambers are `READY` until the start button is
pressed, each with its own cook time. It needs the
`AirFryerFeatures.CHAMBER_MODES` feature, which only the CAF-DC111S-AEU has;
other fryers return `False` without a request.

- `AirFryerSyncType.SYNC` (the default) takes one recipe per chamber: the first
  for the upper basket, the second for the lower. They can differ in mode,
  temperature and time. Once the cook runs, the shorter recipe waits in `HOLD`
  so both finish together.
- `AirFryerSyncType.OFF` takes one recipe per chamber, and each runs on its
  own time.
- `AirFryerSyncType.MATCH` takes one recipe and uses it for both chambers.

`quit_sync()` leaves Sync during a Sync cook: the chamber that waits in
`HOLD` starts at once with its full cooking time. A successful call clears
`sync_chambers`; call `update()` afterwards for the reported chamber states.
It needs the same `CHAMBER_MODES` feature; other fryers return `False`
without a request.

```python
from dataclasses import replace
from pyvesync.const import AirFryerSyncType

first = fryer.get_mode_recipe('AirFry')
second = fryer.get_mode_recipe('Bake')
if first is not None and second is not None:
    first = replace(first, target_temp=180, temp_unit='c', cook_time=180)
    second = replace(second, target_temp=160, temp_unit='c', cook_time=300)
    await fryer.set_chamber_modes(first, second, sync_type=AirFryerSyncType.SYNC)

    # Or start one recipe in both chambers instead
    await fryer.set_chamber_modes(second, sync_type=AirFryerSyncType.MATCH)
```

Both recipes are checked before any request, so an invalid second recipe does
not start the first. A refused command leaves both chamber states unchanged.
`set_mode(..., chamber=BOTH)` is unchanged and sends the same settings to both
chambers.

## Cook modes

`cook_modes` lists each fryer's presets from the VeSync app, keyed by
`AirFryerCookModes` (from `pyvesync.const`). Each entry holds the mode string
the API uses, the preset's recipe ID and name, its default time and
temperatures, and its temperature limits. `get_cook_mode()` looks one up by
key or by API mode string.

| Fryer | Modes |
| --- | --- |
| CS137/CS158 | `CUSTOM` (Manual Cooking, the default), `STEAK`, `CHICKEN`, `SEAFOOD`, `BACON`, `VEGETABLES`, `ROOT_VEGETABLES`, `FROZEN`, `DESSERTS`, `SHRIMP`, `BREAD`, `FRENCH_FRIES` |
| CAF-DC601S | `AIRFRY` (default), `ROAST`, `BROIL`, `FROZEN`, `REHEAT`, `BAKE`, `DRY`, `PROOF`, `WARM` |
| CS358-AF | `CUSTOM` (Manual, the default), `STEAK`, `CHICKEN`, `SEAFOOD`, `BACON`, `FROZEN`, `FRENCH_FRIES`, `VEGETABLES`, `SHRIMP`, `BAKE`, `TOAST` |
| CAF-P583S | `AIRFRY` (default), `BROIL`, `ROAST`, `BAKE`, `CHICKEN`, `STEAK`, `SEAFOOD`, `VEGETABLES`, `FRENCH_FRIES`, `FROZEN`, `REHEAT` |
| CAF-TF101S | `AIRFRY` (default), `ROAST`, `BAKE`, `GRILL`, `REHEAT`, `DRY` |
| CAF-TF102S | `AIRFRY` (default), `ROAST`, `BAKE`, `GRILL`, `REHEAT` |
| CAF-DC111S-AEU | `AIRFRY` (default), `BAKE`, `ROAST`, `GRILL`, `REHEAT`, `DRY`, `PROOF` |

`set_mode(..., cook_mode=...)` accepts an `AirFryerCookModes` key or the API
mode string, and sends that preset's recipe ID, name and type. With no `cook_mode`
it sends the fryer's default preset. `set_mode(cook_mode=...)` with a mode the
fryer does not have returns `False` without sending a request.

`set_mode_from_recipe()` sends the recipe's own `cook_mode` and checks its
temperature against that mode's limits. A recipe whose `cook_mode` the fryer
does not have returns `False` without a request.

```python
from pyvesync.const import AirFryerCookModes

# Bake exists on the CAF-DC601S, CS358-AF, CAF-P583S, CAF-TF101S/TF102S and
# CAF-DC111S-AEU
await fryer.set_mode(1200, 330, temp_unit='f', cook_mode=AirFryerCookModes.BAKE)

# The preset at its app defaults, for set_mode_from_recipe()
recipe = fryer.get_mode_recipe(AirFryerCookModes.BAKE)
if recipe is not None:
    await fryer.set_mode_from_recipe(recipe)
```

## Temperature limits

Each cook mode has its own temperature range and step in both Celsius and
Fahrenheit, taken from the VeSync app. `temp_limits(cook_mode)` returns them
in the fryer's current `temp_unit`; with no mode, or a mode the fryer does
not have, it returns the default mode's limits.

```python
limits = fryer.temp_limits('Grill')  # CAF-TF101S/TF102S Grill
print(limits.min_temp, limits.max_temp, limits.step)
```

A requested temperature is rounded to the nearest multiple of its mode's
step, then checked against its mode's range. Off-step temperatures are
always rounded, never rejected. Rounding uses Python's `round()`, so a value exactly halfway
between two steps goes to the even multiple: with a 10° step, 395 becomes 400
but 385 becomes 380. A temperature outside the range makes the method return
`False` without sending a request.

`min_temp` and `max_temp` are the widest span across all of the fryer's
modes, for display. A temperature inside that span can still be outside the
range of the mode you cook with; check `temp_limits(cook_mode)` before
calling `set_mode()`. `temperature_step` is the default mode's step.

One range differs from the app on purpose: on the CAF-DC111S-AEU the app
stops Bake at 125 °C (260 °F), but the manual and the fryer's panel allow
80 °C (175 °F). pyvesync uses 80–205 °C (175–400 °F); 80 °C was verified on
the device.

## Cook time limits

The CAF-DC111S-AEU limits each mode's cook time to the range and step in the
VeSync app:

| Mode | Range | Step |
| --- | --- | --- |
| AirFry, Bake, Roast, Grill, Reheat | 1-60 minutes | 1 minute |
| Dry | 30 minutes-24 hours | 30 minutes |
| Proof | 15 minutes-12 hours | 15 minutes |

The CAF-TF101S and CAF-TF102S have their own limits, also from the app. The
CAF-TF102S has no Dry mode.

| Mode | Range | Step |
| --- | --- | --- |
| AirFry, Reheat | 1-60 minutes | 1 minute |
| Roast, Bake | 1 minute-4 hours | 1 minute |
| Grill | 1-30 minutes | 1 minute |
| Dry | 30 minutes-48 hours | 30 minutes |

The CS358-AF limits every mode to 1-60 minutes in 1-minute steps, as the app's
picker does.

Times are still given in **seconds**. A time outside the range or off the step
makes the method return `False` without sending a request. Unlike a
temperature, a time is never rounded, because that would silently change how
long the food cooks. A whole number given as a float or string (`600.0`,
`'600'`) is accepted; a fraction or a boolean is not.

Other fryers have no per-mode time limits and check only the minimum described
under [Cooking](#cooking).

## Temperature units

The fryer's `temp_unit` comes from each `update()`. Before the first update it
is the device map's default for that model or region. Temperatures in the
state, and `cook_temp` passed to `set_mode()`, are in this unit.

Pass `temp_unit` to give `cook_temp` in another unit; pyvesync converts it to
the device unit before sending:

```python
await fryer.set_mode(600, 390, temp_unit='f')  # sent as 200 C on a Celsius fryer
```

`temp_unit` accepts a `TemperatureUnits` member or a string starting with
`c` or `f` (`'c'`, `'celsius'`, `'F'`, ...). Any other string makes the method
return `False` without sending a request.

A unit changed on the device between `update()` and a command is not
detected; call `update()` first if the unit may have changed.

pyvesync converts with the formula (`TemperatureUnits.to_celsius` /
`to_fahrenheit`) and then rounds to the cook mode's step. The VeSync app
instead pairs each mode's Celsius and Fahrenheit lists by position, so a
converted temperature can be one step away from what the app shows for the
same input. Pass `cook_temp` in the device's own unit to avoid conversion.

## API reference

<!-- markdownlint-disable MD052 -->

- [FryerState Class][pyvesync.base_devices.fryer_base.FryerState]
- [VeSyncAirFryer158][pyvesync.devices.vesynckitchen.VeSyncAirFryer158] - CS137-AF, CS158-AF
- [VeSyncTurboBlazeFryer][pyvesync.devices.vesynckitchen.VeSyncTurboBlazeFryer] - CAF-DC601S
- [VeSyncDualBlazeFryer][pyvesync.devices.vesynckitchen.VeSyncDualBlazeFryer] - CAF-P583S-KUS
- [VeSyncDualBlazeFryerEU][pyvesync.devices.vesynckitchen.VeSyncDualBlazeFryerEU] - CAF-P583S-KEU
- [VeSyncAirFryer358][pyvesync.devices.vesynckitchen.VeSyncAirFryer358] - CS358-AF
- [VeSyncDualAirFryer][pyvesync.devices.vesynckitchen.VeSyncDualAirFryer] - CAF-TF101S, CAF-TF102S, CAF-DC111S-AEU
- [VeSyncFryer Abstract Base Class][pyvesync.base_devices.fryer_base.VeSyncFryer]

::: pyvesync.devices.vesynckitchen
    options:
        show_root_heading: true
        members: false

::: pyvesync.base_devices.fryer_base.FryerState
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "FryerState"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynckitchen.VeSyncAirFryer158
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirFryer158 (CS137/CS158)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynckitchen.VeSyncTurboBlazeFryer
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncTurboBlazeFryer (CAF-DC601S)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynckitchen.VeSyncDualBlazeFryer
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncDualBlazeFryer (CAF-P583S-KUS)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynckitchen.VeSyncDualBlazeFryerEU
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncDualBlazeFryerEU (CAF-P583S-KEU)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynckitchen.VeSyncAirFryer358
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirFryer358 (CS358-AF)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynckitchen.VeSyncDualAirFryer
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncDualAirFryer (CAF-TF101S/TF102S, CAF-DC111S-AEU)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.base_devices.fryer_base.VeSyncFryer
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncFryer Base Class"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false
