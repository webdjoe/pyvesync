# VeSync Outlets

## Contents

<!-- markdownlint-disable MD052 -->

- Guides
    - [Energy history](#energy-history)
- Classes
    - [Outlet State Object][pyvesync.base_devices.outlet_base.OutletState]
    - [Etekcity 7A Round Outlet][pyvesync.devices.vesyncoutlet.VeSyncOutlet7A]
    - [Etekcity 10A Round Outlet (ESW01 / ESW03, USA / EU)][pyvesync.devices.vesyncoutlet.VeSyncOutlet10A]
    - [Etekcity 15A Rectangle Outlet][pyvesync.devices.vesyncoutlet.VeSyncOutlet15A]
    - [Etekcity 15A Outdoor Dual Outlet][pyvesync.devices.vesyncoutlet.VeSyncOutdoorPlug]
    - [Etekcity 10A Round Outlet (ESW10, USA / EU)][pyvesync.devices.vesyncoutlet.VeSyncESW10USA]
    - [Thing-model Smart Plugs][pyvesync.devices.vesyncoutlet.VeSyncBSDOGPlug] - the
      BSDOG01 series (BSDOG01, BSDOG02, WYSMTOD16A, WM-PLUG, JXUK13APLUG, HWPLUG16A,
      FY-PLUG, HWPLUG16), the WYLDR16A1080 / WYLDR16A1081, and a Greensun WHOGPLUG on
      config module `WH_WFBO_OTL_S_WHOGPLUG_UN`
    - [WHOG Smart Plugs][pyvesync.devices.vesyncoutlet.VeSyncOutletWHOGPlug] - the
      Greensun WHOGPLUG, WYZYOGMINIPLUG and WYZYOG-HWPLUG16A, the Sagewe F3s202-USVC,
      and a BSDOG02 on config module `BS_WFBO_OTL_BSDOG02_UN`
    - [VeSyncOutlet Base Class][pyvesync.base_devices.outlet_base.VeSyncOutlet]
- [Energy history functions](#energy-history-functions)

## Energy history

Every outlet except the ESW10 has energy history (`outlet.supports_energy_history`).
`get_weekly_energy()`, `get_monthly_energy()` and `get_yearly_energy()` store a
`ResponseEnergyResult` in `state.weekly_history`, `state.monthly_history` or
`state.yearly_history`, and `update_energy()` gets all three. Its `energyInfos`
list has one entry per day or month (`timestamp` and `energyKWH`), and
`totalEnergy` is the total in kWh.

The Etekcity 7A, 10A, 15A and outdoor outlets use `getLastWeekEnergy`,
`getLastMonthEnergy` and `getLastYearEnergy`, and store the result as the API
returns it.

The WHOG and thing-model plugs request the same windows as the VeSync app, in
the account time zone (`manager.time_zone`). If that time zone can't be loaded
(for example, on Windows without the `tzdata` package), UTC is used.

| Class | Week and month | Year |
| --- | --- | --- |
| `VeSyncOutletWHOGPlug` | `getEnergyHistory` with day-aligned `fromDay` / `toDay` bounds (`energy_history_bounds`): the last 7 or 30 days, including today. | `getELECConsumePerMonthLastYear` |
| `VeSyncBSDOGPlug` | `getELECConsumeByPeriod` from local midnight 6 or 29 days ago up to now (`thing_model_energy_bounds`). The hourly readings are added up into the last 7 or 30 days, including today, as the app does (`thing_model_daily_energy`). | `getELECConsumePerMonthLastYear` |

- These responses carry no energy total, so `totalEnergy` is the plain sum of
  the days or months the API returned, rounded to 4 decimals
  (`energy_history_total`).
- Each month of the yearly history is stamped 23:59:59 UTC on its last day.
- If the yearly response, or any month in it, is malformed, the error is logged
  and the stored yearly history is kept, so a partial year is never stored.

::: pyvesync.base_devices.outlet_base.OutletState
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "OutletState"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncoutlet.VeSyncOutlet7A
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSync 7A Outlet"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncoutlet.VeSyncOutlet10A
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncOutlet 10A Round (ESW01 / ESW03)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncoutlet.VeSyncOutlet15A
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncOutlet 15A Rectangle"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncoutlet.VeSyncOutdoorPlug
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSync Outdoor Outlet"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncoutlet.VeSyncESW10USA
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncOutlet 10A Round (ESW10)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncoutlet.VeSyncBSDOGPlug
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncOutlet Thing-model Plugs (BSDOG01, WYLDR)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.devices.vesyncoutlet.VeSyncOutletWHOGPlug
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncOutlet WHOG Plugs (WHOGPLUG, Sagewe)"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

::: pyvesync.base_devices.outlet_base.VeSyncOutlet
    options:
        filters:
            - "!^_.*"
        summary:
            functions: true
        group_by_category: true
        toc_label: "VeSyncOutlet Base Class"
        show_root_heading: true
        show_root_toc_entry: true
        show_category_heading: true
        show_source: true
        show_if_no_docstring: true
        inherited_members: true
        docstring_options:
            ignore_init_summary: true
        merge_init_into_class: false

## Energy history functions

The WHOG and thing-model plug classes build their energy history requests and
totals with these functions from `pyvesync.devices.vesyncoutlet`.

::: pyvesync.devices.vesyncoutlet.energy_history_bounds
    options:
        show_root_heading: true
        show_root_toc_entry: true
        show_source: true
        heading_level: 3

::: pyvesync.devices.vesyncoutlet.thing_model_energy_bounds
    options:
        show_root_heading: true
        show_root_toc_entry: true
        show_source: true
        heading_level: 3

::: pyvesync.devices.vesyncoutlet.thing_model_daily_energy
    options:
        show_root_heading: true
        show_root_toc_entry: true
        show_source: true
        heading_level: 3

::: pyvesync.devices.vesyncoutlet.energy_history_total
    options:
        show_root_heading: true
        show_root_toc_entry: true
        show_source: true
        heading_level: 3
