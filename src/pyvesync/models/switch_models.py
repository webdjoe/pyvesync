"""Data models for VeSync switches.

These models inherit from `ResponseBaseModel` and `RequestBaseModel` from the
`base_models` module.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import orjson
from mashumaro.config import BaseConfig

from pyvesync.const import ON_OFF
from pyvesync.models.base_models import ResponseBaseModel, ResponseCodeModel, setting
from pyvesync.models.bypass_models import RequestBypassV1


@dataclass
class ResponseSwitchDetails(ResponseCodeModel):
    """Dimmer and Wall Switch Details Response Dict."""

    result: InternalDimmerDetailsResult | InternalSwitchResult | None = None


@dataclass
class InternalSwitchResult(ResponseBaseModel):
    """Wall switch details result model."""

    deviceStatus: str
    connectionStatus: str
    activeTime: int


@dataclass
class InternalDimmerDetailsResult(ResponseBaseModel):
    """Dimmer Details Result Dict."""

    devicename: str
    brightness: int = field(metadata=setting(unit='%', requires='supports_dimmable'))
    indicatorlightStatus: str = field(
        metadata=setting(
            ON_OFF, name='indicator_status', requires='supports_indicator_light'
        )
    )
    rgbStatus: str = field(
        metadata=setting(
            ON_OFF, name='backlight_status', requires='supports_backlight_color'
        )
    )
    rgbValue: DimmerRGB
    deviceStatus: str
    connectionStatus: str
    activeTime: int = 0
    timer: Any | None = None
    schedule: Any | None = None
    deviceImg: str | None = None


@dataclass
class DimmerRGB:
    """Dimmer RGB Color Dict."""

    red: int
    green: int
    blue: int


@dataclass
class RequestSwitchBase(RequestBypassV1):
    """Base switch and dimmer request model.

    Inherits from RequestBypassV1 to include the common fields for all requests.
    """


@dataclass
class RequestDimmerBrightness(RequestBypassV1):
    """Dimmer brightness request model (`dimmerBrightnessCtl`)."""

    brightness: str


@dataclass
class RequestDimmerDetails(RequestBypassV1):
    """Dimmer Details Request Dict."""


@dataclass
class RequestSwitchStatus(RequestBypassV1):
    """Wall switch power request model (`deviceStatus`)."""

    status: str
    switchNo: int


@dataclass
class RequestDimmerStatus(RequestBypassV1):
    """Dimmer status request model.

    Used for the power switch, indicator light and RGB backlight requests.
    """

    status: str
    rgbValue: dict | None = None

    class Config(BaseConfig):  # type: ignore[override]
        """Omit None and default values, such as an unset `rgbValue`."""

        omit_none = True
        omit_default = True
        orjson_options = orjson.OPT_NON_STR_KEYS
