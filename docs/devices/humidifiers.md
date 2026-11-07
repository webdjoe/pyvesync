# VeSync Humidifiers

## Contents

<!-- markdownlint-disable MD052 -->

- Guides
    - [Modes and target humidity](#modes-and-target-humidity)
- Classes
    - [HumidifierState Class][pyvesync.base_devices.humidifier_base.HumidifierState]
    - [BreathingLampState Class][pyvesync.base_devices.humidifier_base.BreathingLampState] - Sprout Humidifier breathing lamp
    - [VeSync 200S/300S Humidifiers][pyvesync.devices.vesynchumidifier.VeSyncHumid200300S] - Classic 300S, Dual 200S, LV600S (LUH-A602S), OasisMist 4.5L and OasisMist 600S
    - [VeSync Classic 200S Humidifier][pyvesync.devices.vesynchumidifier.VeSyncHumid200S] - The 200S/300S class with its own `toggle_display()`
    - [VeSync Superior 6000S Humidifiers][pyvesync.devices.vesynchumidifier.VeSyncSuperior6000S]
    - [VeSync Superior Studio 450S Humidifiers][pyvesync.devices.vesynchumidifier.VeSyncSuperiorStudio450S] - The 6000S class that also reads live state from the device list
    - [VeSync OasisMist 1000S Humidifiers][pyvesync.devices.vesynchumidifier.VeSyncHumid1000S]
    - [VeSync Sprout Humidifiers][pyvesync.devices.vesynchumidifier.VeSyncSproutHumid]
    - [VeSync LV600S (LUH-A603S) Humidifiers][pyvesync.devices.vesynchumidifier.VeSyncLV600S]
    - [VeSync Humidifier Base Class][pyvesync.base_devices.humidifier_base.VeSyncHumidifier] - Abstract humidifier base class

## Modes and target humidity

`humidifier.mist_modes` maps each mode the model has to the string the API
uses. Pass the mode name (a `HumidifierModes` value: `'auto'`, `'sleep'`,
`'manual'`, or `'humidity'` on the Superior 6000S) to `set_mode()`.
`set_auto_mode()`, `set_manual_mode()` and `set_sleep_mode()` return `False`
when the model doesn't have that mode. `state.mode` holds the name of the mode
the device reports; a mode that isn't in `mist_modes` is logged as a warning and
reads as `None`.

The API strings differ by model. Auto sends `humidity` on the LV600S
(LUH-A602S and LUH-A603S) and `autoPro` on the Superior 6000S, the Superior
Studio 450S and the Sprout Humidifier. Manual sends `fan` on the Superior Studio
450S, which reports its manual mode under that name. The Superior 6000S also
has a separate Humidity mode.

The Superior Studio 450S does not accept a mist level in Auto mode. The device
refuses `set_mist_level()` and the method returns `False`, with `last_response`
holding `BYPASS_CANNOT_SET_LEVEL`. Call `set_manual_mode()` first.

`set_humidity()` sets the target humidity, which must be within
`humidifier.target_minmax`:

| Models | Target humidity |
| --- | --- |
| LV600S (LUH-A602S, LUH-A603S), OasisMist 4.5L (LUH-O451S), OasisMist 600S (LUH-O601S), OasisMist 1000S (LUH-M101S) | 40-80 % |
| All other humidifiers | 30-80 % |

A target outside the range returns `False` without a request.

::: pyvesync.base_devices.humidifier_base.HumidifierState
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "HumidifierState"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.base_devices.humidifier_base.BreathingLampState
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "BreathingLampState"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: false
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynchumidifier.VeSyncHumid200300S
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSync 200S/300S"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynchumidifier.VeSyncHumid200S
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSync Classic 200S"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynchumidifier.VeSyncSuperior6000S
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSync Superior 6000S"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynchumidifier.VeSyncSuperiorStudio450S
    options:
        toc_label: "VeSync Superior Studio 450S"
        filters:
            - "!^_.*"
        summary:
            functions: false
        group_by_category: true
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: true

::: pyvesync.devices.vesynchumidifier.VeSyncHumid1000S
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSync OasisMist 1000S"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynchumidifier.VeSyncSproutHumid
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSync Sprout Humidifier"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesynchumidifier.VeSyncLV600S
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSync LV600S (LUH-A603S)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.base_devices.humidifier_base.VeSyncHumidifier
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncHumidifier Base"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false
