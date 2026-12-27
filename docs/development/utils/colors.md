# Color Handlers

The `pyvesync.utils.colors` module provides classes and functions for handling color conversions and representations. It includes the `Color` class, which holds a color in both RGB and HSV form, and the `HSV` and `RGB` dataclasses that hold the values of each color model. The `RGBNightlightColor` class provides the color helpers used by humidifiers with an RGB nightlight. The module is designed for internal use within the library and is not intended for public use.

## Contents

<!-- markdownlint-disable MD052 -->

- [Color class](#color-class)
    - [Color][pyvesync.utils.colors.Color]
    - [HSV][pyvesync.utils.colors.HSV]
    - [RGB][pyvesync.utils.colors.RGB]
- [RGBNightlightColor class](#rgbnightlightcolor-class)

## Color class

This is the primary class that holds the color data and provides methods for conversion between different color models (RGB, HSV). Create it with `Color.from_rgb()` or `Color.from_hsv()`, which validate the values and return `None` if they are out of range. RGB values are 0-255. HSV hue is 0-360, and saturation and value are 0-100.

::: pyvesync.utils.colors.Color
    handler: python
    options:
      show_root_heading: true
      show_source: true
      filters:
      - "!Config"
      - "!^__init*"
      - "!__post_init__"
      - "!__str__"

::: pyvesync.utils.colors.HSV
    handler: python
    options:
      show_root_heading: true
      show_source: true
      filters:
      - "!Config"
      - "!^__init*"
      - "!__post_init__"
      - "!__str__"

::: pyvesync.utils.colors.RGB
    handler: python
    options:
      show_root_heading: true
      show_source: true
      filters:
      - "!Config"
      - "!__post_init__"
      - "!__str__"

## RGBNightlightColor class

Color helpers for devices with an RGB nightlight, such as the OasisMist 4.5L
(`LUH-O451S-WEU`) humidifier. The VeSync app drives the nightlight color from
an 8-color gradient slider and sends brightness-adjusted RGB values (brightness
applied via the HSV value component) rather than a raw color plus a separate
brightness. This class encapsulates that geometry: mapping an arbitrary RGB
color to the slider position (`colorSliderLocation`), applying brightness to a
color, and recovering the full-brightness base color from a dimmed one.

::: pyvesync.utils.colors.RGBNightlightColor
    handler: python
    options:
      show_root_heading: true
      show_source: true
      filters:
      - "!Config"
      - "!^__init*"
      - "!__str__"
