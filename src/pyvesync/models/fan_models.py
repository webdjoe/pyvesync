"""Data models for VeSync Fans.

The result models inherit from `BypassV2InnerResult` from the `bypass_models` module.
Nested objects inherit from `DataClassORJSONMixin`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from mashumaro.mixins.orjson import DataClassORJSONMixin

from pyvesync.const import ON_OFF
from pyvesync.models.base_models import measurement, nested, setting, status
from pyvesync.models.bypass_models import (
    BypassV2InnerResult,
)


@dataclass
class TowerFanResult(BypassV2InnerResult):
    """Tower Fan Result Model."""

    powerSwitch: int
    workMode: str = field(metadata=setting(name='mode', options_from='modes'))
    manualSpeedLevel: int = field(
        metadata=setting(name='fan_set_level', options_from='fan_levels')
    )
    fanSpeedLevel: int = field(metadata=status(name='fan_level'))
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    screenSwitch: int = field(metadata=setting(ON_OFF, name='display_set_status'))
    oscillationSwitch: int = field(
        metadata=setting(
            ON_OFF, name='oscillation_set_status', requires='supports_oscillation'
        )
    )
    oscillationState: int = field(
        metadata=status(
            ON_OFF, name='oscillation_status', requires='supports_oscillation'
        )
    )
    muteSwitch: int = field(
        metadata=setting(ON_OFF, name='mute_set_status', writable_from='supports_mute')
    )
    muteState: int = field(metadata=status(ON_OFF, name='mute_status'))
    timerRemain: int
    temperature: int
    errorCode: int
    scheduleCount: int
    displayingType: int | None = field(
        default=None, metadata=setting(ON_OFF, requires='supports_displaying_type')
    )
    sleepPreference: FanTowerSleepPreferences | None = field(
        default=None, metadata=nested()
    )


@dataclass
class FanSleepPreferences(DataClassORJSONMixin):
    """Base model for the fan `sleepPreference` field."""


@dataclass
class FanTowerSleepPreferences(FanSleepPreferences):
    """Tower fan `sleepPreference` field model."""

    sleepPreferenceType: str = field(metadata=status(options_from='sleep_preferences'))
    oscillationSwitch: int = field(
        metadata=status(ON_OFF, name='sleep_oscillation_switch')
    )
    fallAsleepRemain: int
    autoChangeFanLevelSwitch: int = field(
        metadata=status(ON_OFF, name='sleep_change_fan_level')
    )


@dataclass
class FanPedestalSleepPreferences(FanSleepPreferences):
    """Pedestal fan `sleepPreference` field model."""

    sleepPreferenceType: str = field(metadata=status(options_from='sleep_preferences'))
    oscillationState: int = field(
        metadata=status(ON_OFF, name='sleep_oscillation_switch')
    )
    fallAsleepRemain: int
    initFanSpeedLevel: int = field(metadata=status(name='sleep_change_fan_level'))


@dataclass
class PedestalFanResult(BypassV2InnerResult):
    """Pedestal Fan Result Model."""

    powerSwitch: int
    workMode: str = field(metadata=setting(name='mode', options_from='modes'))
    fanSpeedLevel: int = field(metadata=status(name='fan_level'))
    temperature: int = field(metadata=measurement(source='_pedestal_temperature'))
    muteSwitch: int = field(
        metadata=setting(ON_OFF, name='mute_set_status', writable_from='supports_mute')
    )
    muteState: int
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    screenSwitch: int = field(
        metadata=setting(ON_OFF, name='display_set_status', writable=False)
    )
    horizontalOscillationState: int = field(
        metadata=setting(
            ON_OFF,
            name='horizontal_oscillation_status',
            requires='supports_horizontal_oscillation',
        )
    )
    verticalOscillationState: int = field(
        metadata=setting(
            ON_OFF,
            name='vertical_oscillation_status',
            requires='supports_vertical_oscillation',
        )
    )
    childLock: int = field(metadata=status())
    errorCode: int
    oscillationCoordinate: OscillationCoordinatesModel | None = None
    oscillationRange: OscillationRangeModel | None = None
    sleepPreference: FanPedestalSleepPreferences | None = field(
        default=None, metadata=nested()
    )


@dataclass
class OscillationCoordinatesModel(DataClassORJSONMixin):
    """Oscillation Coordinates Model."""

    yaw: int
    pitch: int


@dataclass
class OscillationRangeModel(DataClassORJSONMixin):
    """Oscillation Range Model."""

    left: int
    right: int
    top: int
    bottom: int
