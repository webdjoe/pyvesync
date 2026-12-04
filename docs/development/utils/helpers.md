# helpers module

The `pyvesync.utils.helpers` module contains utility functions and classes that assist with various tasks within the library. These include converting values, processing states, and managing timers. The module is designed for internal use within the library and is not intended for public use.

## Contents

<!-- markdownlint-disable MD052 -->

- [Timer class](#timer-class)
- [Helper class](#helper-class)
- [Validators Class](#validators-class)
- [Converters Class](#converters-class)
- [Oscillation Classes](#oscillation-classes)
    - [OscillationCoordinates][pyvesync.utils.helpers.OscillationCoordinates]
    - [OscillationRange][pyvesync.utils.helpers.OscillationRange]

## Timer class

Holds a device timer in `state.timer`. See [Timers](../timers.md).

::: pyvesync.utils.helpers.Timer
    handler: python
    options:
      show_root_heading: true
      show_source: true
      filters:
      - "!^_"

## Helper class

Contains common methods and attributes used by other pyvesync modules.

::: pyvesync.utils.helpers.Helpers
    handler: python
    options:
      show_root_heading: true
      show_category_heading: true
      show_root_toc_entry: true
      members_order: "source"
      inherited_members: false
      show_source: true
      filters:
      - "!Config"
      - "!^__.*"
      - "!^_.*"
      - "!req_body"

## Validators Class

Contains common method to validate numerical values.

::: pyvesync.utils.helpers.Validators
    handler: python
    options:
      show_root_heading: true
      show_category_heading: true
      show_root_toc_entry: true
      inherited_members: false
      show_source: true
      filters:
      - "!Config"
      - "!^__.*"
      - "!^_.*"

## Converters Class

Converts units: color temperature between Kelvin and percent, temperature between Celsius, Fahrenheit and Kelvin, and time between minutes and seconds.

::: pyvesync.utils.helpers.Converters
    handler: python
    options:
      show_root_heading: true
      show_category_heading: true
      show_root_toc_entry: true
      inherited_members: false
      show_source: true
      filters:
      - "!^_.*"

## Oscillation Classes

Dataclasses that hold the fan oscillation state, `state.oscillation_coordinates` and `state.oscillation_range`.

::: pyvesync.utils.helpers.OscillationCoordinates
    handler: python
    options:
      show_root_heading: true
      show_if_no_docstring: true
      show_source: true
      filters:
      - "!^_.*"

::: pyvesync.utils.helpers.OscillationRange
    handler: python
    options:
      show_root_heading: true
      show_if_no_docstring: true
      show_source: true
      filters:
      - "!^_.*"
