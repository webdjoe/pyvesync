# VeSync Air Purifiers

## Contents

<!-- markdownlint-disable MD052 -->

- Guides
    - [Core 200S, 300S, 400S and 600S](#core-200s-300s-400s-and-600s)
    - [Vital Pet and Vital Pet Pro](#vital-pet-and-vital-pet-pro)
    - [Core 300S MaxAQ / Eleva 300X and Eleva 500X](#core-300s-maxaq--eleva-300x-and-eleva-500x)
        - [Health Protect](#health-protect)
        - [Eleva 500X](#eleva-500x)
- Classes
    - [PurifierState Class][pyvesync.base_devices.purifier_base.PurifierState]
    - [VeSyncAirBypass Purifiers][pyvesync.devices.vesyncpurifier.VeSyncAirBypass] - Core 200S, 300S, 400S and 600S
    - [VeSyncAirBaseV2 Purifiers][pyvesync.devices.vesyncpurifier.VeSyncAirBaseV2] - Vital 100S, Vital 200S and Everest Air
    - [VeSyncAirSprout Purifiers][pyvesync.devices.vesyncpurifier.VeSyncAirSprout] - Sprout models
    - [VeSyncAirVitalPet Purifiers][pyvesync.devices.vesyncpurifier.VeSyncAirVitalPet] - Vital Pet
    - [VeSyncAirVitalPetPro Purifiers][pyvesync.devices.vesyncpurifier.VeSyncAirVitalPetPro] - Vital Pet Pro
    - [VeSyncAirEleva Purifiers][pyvesync.devices.vesyncpurifier.VeSyncAirEleva] - Core 300S MaxAQ / Eleva 300X
    - [VeSyncAirEleva500 Purifiers][pyvesync.devices.vesyncpurifier.VeSyncAirEleva500] - Eleva 500X
    - [VeSyncAirTimerV2 (shared timer base)][pyvesync.devices.vesyncpurifier.VeSyncAirTimerV2] - Shared V2 countdown timer of the Vital Pet and Eleva classes
    - [VeSyncAir131 Purifiers][pyvesync.devices.vesyncpurifier.VeSyncAir131] - LV-PUR131S Purifiers
    - [VeSyncAirRH131 Purifiers][pyvesync.devices.vesyncpurifier.VeSyncAirRH131] - LV-RH131S Purifiers
    - [VeSyncPurifier Base Device][pyvesync.base_devices.purifier_base.VeSyncPurifier] - Abstract base class

::: pyvesync.base_devices.purifier_base.PurifierState
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "PurifierState"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

## Core 200S, 300S, 400S and 600S

The Levoit Core 200S, 300S, 400S and 600S use
[`VeSyncAirBypass`][pyvesync.devices.vesyncpurifier.VeSyncAirBypass].

- On the Core 300S, 400S and 600S (`purifier.supports_air_quality`),
  `update()` reads PM2.5 into `state.pm25` and the air quality level into
  `state.air_quality_level`. The Core 200S has neither.
- Of the Core models, only the Core 200S has the night light
  (`purifier.supports_nightlight`). `set_nightlight_mode()` takes `'on'`,
  `'off'` or `'dim'`, the values in `purifier.nightlight_modes`.
  `turn_on_nightlight()`, `turn_off_nightlight()` and `set_nightlight_dim()`
  set one of them. `state.nightlight_status` holds the setting as a
  `NightlightModes` member (`on`, `off` or `dim`), from `update()` or the last
  successful command.

```python
await purifier.set_nightlight_dim()
print(purifier.state.nightlight_status)  # dim
```

::: pyvesync.devices.vesyncpurifier.VeSyncAirBypass
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirBypass Purifiers"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncpurifier.VeSyncAirBaseV2
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirBaseV2 Purifiers"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncpurifier.VeSyncAirSprout
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirSprout Purifiers"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

## Vital Pet and Vital Pet Pro

The Vital Pet (LAP-P201S-WUS) and the Vital Pet Pro (LAP-P501S) use the same
requests, in
[`VeSyncAirVitalPet`][pyvesync.devices.vesyncpurifier.VeSyncAirVitalPet].
[`VeSyncAirVitalPetPro`][pyvesync.devices.vesyncpurifier.VeSyncAirVitalPetPro]
adds pre-filter self-cleaning, which the Vital Pet does not have.

Neither has an `auto` work mode. Auto mode is one of three auto mode types,
defined in `pyvesync.const.PurifierAutoModeTypes` and listed for the device in
`purifier.auto_mode_types`:

| `PurifierAutoModeTypes` member | Value | App setting |
| --- | --- | --- |
| `ODOR_SHIELD_QUIET` | `odorShieldQuiet` | Auto, Quiet |
| `ODOR_SHIELD_BALANCED` | `odorShieldBalanced` | Auto, Balanced |
| `ODOR_SHIELD_PERFORMANCE` | `odorShieldPerformance` | Auto, Performance |

- `state.mode` is `auto` for all three, and `state.auto_mode_type` holds the
  type the device reports.
- `set_auto_mode_type()` switches to Auto with the given type.
- `set_mode('auto')` and `set_auto_mode()` send the last known type, or
  `ODOR_SHIELD_BALANCED` if none is known yet. The VeSync app's Auto button
  does the same.

```python
from pyvesync.const import PurifierAutoModeTypes

await purifier.set_auto_mode_type(PurifierAutoModeTypes.ODOR_SHIELD_QUIET)
await purifier.set_auto_mode()       # Auto, last known type (else Balanced)
await purifier.turn_off_buzzer()     # mute the button beep (app Mute on)
await purifier.turn_on_auto_clean()  # Vital Pet Pro: start a self-cleaning run
```

On the Vital Pet Pro, `state.auto_clean_status` is True while a self-cleaning
run is active, and `state.auto_clean_remaining` holds the seconds left. On the
Vital Pet, the self-cleaning methods return `False` and send nothing. Timers
can only turn the purifier off.

The buzzer setting is the VeSync app's **Mute** switch. `turn_off_buzzer()`
mutes the button beep (app Mute on), and `turn_on_buzzer()` turns it back on
(app Mute off). The device reports `buzzerSwitch` 1 while muted, which
`state.buzzer_status` shows as `off`.

`purifier.supports_buzzer` is True for both purifiers, and
`purifier.supports_auto_clean` for the Vital Pet Pro only.
`purifier.supports_light_detection` is False for both.

- `state.voc` holds the `VOC` value the device reports, unconverted.
- `set_manual_mode()` sends the last manual speed (`state.fan_set_level`),
  not the reported `fan_level`, which can be 0 in Auto.
- Turning the display on and the child lock re-send settings from the last
  status, as the VeSync app does, so call `update()` first. A display that is
  on a daily schedule (`state.display_on_type` 2) keeps its schedule.
- `set_timer()` sends `addTimerV2` without checking for a running timer, and
  stores the timer with the id the response returns, or 1
  (`DEFAULT_TIMER_ID`) when it returns none. A new timer replaces the running
  one.
- `clear_timer()` sends `delTimerV2` with the id of the known timer
  (`state.timer`), or 1 when no timer is known, without reading the timer list
  first.
- `set_timer()` takes seconds and does not check the length. The Vital Pet's
  manual lists timers of 1 to 24 hours.
- Light detection and filter reset are not supported: neither purifier has a
  light sensor, and no app request to reset the filter is known. Reset the
  Check Filter Indicator on the purifier by holding the Auto Mode button for 3
  seconds.
- Any `LAP-P201S-*` device type maps to the Vital Pet: the device lookup falls
  back to the model prefix. The US LAP-P201S-WUS is the listed model.

::: pyvesync.devices.vesyncpurifier.VeSyncAirVitalPet
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirVitalPet Purifiers"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncpurifier.VeSyncAirVitalPetPro
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirVitalPetPro Purifiers"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

## Core 300S MaxAQ / Eleva 300X and Eleva 500X

The Levoit Core 300S MaxAQ, also sold as the Eleva 300X (LAP-C341S-WUSZ in the
US, LAP-C341S-WEU in the EU), uses
[`VeSyncAirEleva`][pyvesync.devices.vesyncpurifier.VeSyncAirEleva]. The Eleva
500X (LAP-C511S-WUS) uses its subclass
[`VeSyncAirEleva500`][pyvesync.devices.vesyncpurifier.VeSyncAirEleva500]: the
VeSync app sends both models the same requests, so everything in this section
applies to both unless it says otherwise.

- Controls: power, the Auto, Manual and Sleep modes, fan levels 1 to 4,
  display, child lock, light detection, the air quality light ring, off-timers
  and the Health Protect settings below. `purifier.supports_light_detection`
  and `purifier.supports_aqi_light` are True for both models.
- Fan level 4 is what the VeSync app calls **Turbo**. Set it with
  `set_fan_speed(4)` or `set_turbo_mode()`. There is no `turbo` work mode, so
  `state.mode` reads `manual` afterwards. `set_fan_speed()` with no
  argument steps up one level from `state.fan_set_level`, wrapping from 4
  to 1.
- `set_manual_mode()` sends Manual as a work mode, and the purifier resumes its
  manual level (`state.fan_set_level`).
- Readings: `state.pm1`, `state.pm25`, `state.pm10`, `state.aq_percent` (the
  app's AQI) and `state.air_quality_level`. The 500X also reports
  `state.voc` (TVOC) and `state.no2`; both are `None` on the 300X, which
  does not send them. Filters: `state.filter_life`
  (HEPA), `state.carbon_filter_life`, `state.pre_filter_life` and
  `state.filter_remain_day`.
- The US 300X status capture includes the following readings. Their
  availability on the 500X is unverified.
    - `state.pre_filter_last_clean_date` and `state.reset_filter_date` report
      Unix seconds and preserve a reported zero. `state.carbon_filter_reset_date`
      holds the raw value, which appears as zero in the capture. Its unit is
      unverified. `state.total_clean_air` holds the raw value in unknown units.
    - `state.error_code`, `state.error_codes` and `state.schedule_count` hold the
      code, code list and schedule count from the last successful status response.
    - Omitted optional fields read as `None`. The reported EU 300X status omits
      `state.reset_filter_date` and `state.total_clean_air`.
    - A nonzero integer `errorCode` causes the library to reject the status
      response and keep the cached purifier readings. Check
      `purifier.last_response.code` for the response error code.
- `set_aqi_light_mode('bright')` or `set_aqi_light_mode('dim')` sets the light
  ring; `state.aqi_light_mode` holds the reported brightness.
- Timers can only turn the purifier off. They use the shared
  [`VeSyncAirTimerV2`][pyvesync.devices.vesyncpurifier.VeSyncAirTimerV2]
  timer, the same as the Vital Pet family.

**Status lag.** While the VeSync app is closed, `update()` can report the old
value for about 3 minutes after a change. The library therefore sends every
command without checking the cached state: a command is sent even when
`state` already shows the requested value.

### Health Protect

The VeSync app groups these settings under "Personalized Air Purification".
`purifier.supports_health_protect` is True for these models.

| Setting | Methods | What the VeSync app says it does |
| --- | --- | --- |
| Profile (`state.health_protect_profile`) | `set_health_protect_profile()` with `'daily_comfort'`, `'focused_care'` or `'advanced_care'` | Daily Comfort: balanced, everyday purification. Focused Care: prioritizes specific pollutants. Advanced Care: reacts to even the slightest air quality changes. |
| Dynamic Manual (`state.dynamic_manual`) | `toggle_dynamic_manual()`, `turn_on_dynamic_manual()`, `turn_off_dynamic_manual()` | In Manual at a low speed, raises the fan speed when sudden pollution is detected and returns to the previous speed once the air improves. After the user changes the speed back, it does not boost again for 30 minutes. |
| Dynamic Sleep (`state.dynamic_sleep`) | `toggle_dynamic_sleep()`, `turn_on_dynamic_sleep()`, `turn_off_dynamic_sleep()` | The same boost in Sleep mode. |
| Adaptive Start (`state.adaptive_start`) | `toggle_adaptive_start()`, `turn_on_adaptive_start()`, `turn_off_adaptive_start()` | Monitors air quality while the purifier is off, turns purification on, and turns it off again once the air is stable. |
| Quiet Period (`state.quiet_period_switch`, `state.quiet_period_mode`) | `toggle_quiet_period()`, `turn_on_quiet_period()`, `turn_off_quiet_period()`; on the 500X also `set_quiet_period_mode()` and `set_quiet_period_times()` (see [Eleva 500X](#eleva-500x)) | Lowers the fan speed by one level. Light Control turns it on in dim light; Customized follows a daily window (`state.quiet_period_start` to `state.quiet_period_end`, seconds since midnight). |

What this means for `state`, going by the app's descriptions:

- With Dynamic Manual or Dynamic Sleep on, `state.fan_level` can rise above
  `state.fan_set_level` without a command.
- With Adaptive Start on, `state.device_status` can change without a command.
- With the Quiet Period on, `state.fan_level` can be one below
  `state.fan_set_level`.

The profile and the three switches are sent together in one request, as the
app sends them. Each call changes one setting and copies the other three from
the last `update()`. Run `update()` before the first change. Then make
back-to-back changes without an `update()` in between, or wait for the status
to catch up: a lagging `update()` can bring back old values, and the next
call would send them again.

The EU unit (LAP-C341S-WEU) does not report its profile, so
`state.health_protect_profile` is `None` there. Changing a switch then sends
the Daily Comfort profile, as the VeSync app does, which also sets the profile
to Daily Comfort.

```python
await purifier.update()
await purifier.set_health_protect_profile('focused_care')
await purifier.turn_off_dynamic_manual()
await purifier.set_fan_speed(4)          # the app's Turbo
await purifier.set_aqi_light_mode('dim')
```

### Eleva 500X

The 500X (LAP-C511S-WUS) adds two readings, `state.voc` (TVOC) and
`state.no2`, and can change the Quiet Period mode and window.
`purifier.supports_quiet_period_mode` is True for the 500X only.

- `set_quiet_period_mode('light_control')` or
  `set_quiet_period_mode('customized')` changes the mode.
- `set_quiet_period_times(start, end)` changes the Customized window, in
  seconds since midnight (0 to 86399). The captured 300X statuses report
  22:00 to 06:00, `79200` to `21600`.
- Each call sends the switch, mode and window together and copies the values
  it does not change from the last `update()` or the last successful change,
  like the Health Protect settings above. Run `update()` first. Then make
  back-to-back changes without an `update()` in between, or wait for the
  status to catch up: a lagging `update()` can bring back the old mode or
  window, and the next call would send it again.
- `toggle_quiet_period()` still only turns the Quiet Period on or off.

```python
await purifier.update()
await purifier.set_quiet_period_mode('customized')
await purifier.set_quiet_period_times(79200, 22500)   # 22:00 to 06:15
print(purifier.state.voc, purifier.state.no2)
```

No EU 500X device type has been reported; any other `LAP-C511S-*` device type
uses `VeSyncAirEleva500` too. The Eleva 500Z is not supported.

Not supported: auto preferences (the app's `setAutoPreference` request is not
captured), filter reset, the EU unit's button buzzer, changing the Quiet Period
mode or window on the 300X, and timers that turn the purifier on.

::: pyvesync.devices.vesyncpurifier.VeSyncAirEleva
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirEleva Purifiers"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncpurifier.VeSyncAirEleva500
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirEleva500 Purifiers"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncpurifier.VeSyncAirTimerV2
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirTimerV2 (shared timer base)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncpurifier.VeSyncAir131
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAir131 Purifiers"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncpurifier.VeSyncAirRH131
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncAirRH131"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.base_devices.purifier_base.VeSyncPurifier
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncPurifier Base Device"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false
