# VeSync Bulbs

## Contents

<!-- markdownlint-disable MD052 -->

See each device class for available attributes and methods:

- [BulbState Class][pyvesync.base_devices.bulb_base.BulbState]
- [Etekcity Smart Bulb ESL100][pyvesync.devices.vesyncbulb.VeSyncBulbESL100] - dimmable
- [Etekcity Smart Bulb ESL100CW][pyvesync.devices.vesyncbulb.VeSyncBulbESL100CW] - dimmable, color temperature
- [Etekcity Smart Bulb ESL100MC][pyvesync.devices.vesyncbulb.VeSyncBulbESL100MC] - dimmable, multicolor
- [Valceno Smart Bulb XYD0001][pyvesync.devices.vesyncbulb.VeSyncBulbValcenoA19MC] - dimmable, color temperature, multicolor
- [VeSyncBulb Abstract Base Class][pyvesync.base_devices.bulb_base.VeSyncBulb]

The ESL100 and ESL100CW sections hide the color methods those bulbs don't
support. The base class lists every method.

::: pyvesync.base_devices.bulb_base.BulbState
    options:
        filters:
            - "!^_.*"
        summary:
            functions: false
        group_by_category: true
        toc_label: "BulbState"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncbulb.VeSyncBulbESL100
    options:
        filters:
            - "!^_.*"
            - "!color*"
            - "!rgb*"
            - "!hsv*"
        summary:
            functions: false
        group_by_category: true
        toc_label: "Etekcity Dimmable ESL100"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncbulb.VeSyncBulbESL100CW
    options:
        filters:
            - "!^_.*"
            - "!^set_color_mode$"
            - "!rgb*"
            - "!hsv*"
        summary:
            functions: false
        group_by_category: true
        toc_label: "Etekcity Tunable ESL100CW"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncbulb.VeSyncBulbESL100MC
    options:
        filters:
            - "!^_.*"
        summary:
            functions: false
        group_by_category: true
        toc_label: "Etekcity Multicolor ESL100MC"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncbulb.VeSyncBulbValcenoA19MC
    options:
        filters:
            - "!^_.*"
        summary:
            functions: false
        group_by_category: true
        toc_label: "Valceno Multicolor Bulb"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.base_devices.bulb_base.VeSyncBulb
    options:
        filters:
            - "!^_.*"
        summary:
            functions: false
        group_by_category: true
        toc_label: "VeSyncBulb Base Class"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false
