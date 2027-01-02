"""Data models for VeSync Humidifier devices.

These models inherit from `ResponseBaseModel` and `RequestBaseModel` from the
`base_models` module.

The `InnerHumidifierBaseResult` class is used as a base class for the inner humidifier
result models. No discriminator is configured: each device class passes its own
result subclass to `process_bypassv2_result()`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from mashumaro import field_options
from mashumaro.config import BaseConfig

from pyvesync.const import ON_OFF, DryingModes, HumidifierFeatures, RGBNightlightMode
from pyvesync.models.base_models import (
    ResponseBaseModel,
    ResponseCodeModel,
    countdown,
    measurement,
    nested,
    setting,
    status,
)


@dataclass
class ResponseHumidifierBase(ResponseCodeModel):
    """Humidifier Base Response Dict."""

    result: OuterHumidifierResult


@dataclass
class OuterHumidifierResult(ResponseBaseModel):
    """Humidifier Result Dict."""

    code: int
    result: InnerHumidifierBaseResult


@dataclass
class InnerHumidifierBaseResult(ResponseBaseModel):
    """Base class for inner humidifier results model.

    All inner results models inherit from this class. No discriminator is
    configured; each device class deserializes its own subclass.
    """

    class Config(BaseConfig):  # type: ignore[override]
        """Allow deserialization by field name as well as by alias."""

        allow_deserialization_not_by_alias = True


class BypassV2InnerErrorResult(InnerHumidifierBaseResult):
    """Inner Error Result Model."""

    msg: str


# Inner Result models for individual devices inherit from InnerHumidifierBaseResult
# and are used to parse the response from the API.
# Each device class passes its own subclass to process_bypassv2_result().


@dataclass
class RGBNightLight(ResponseBaseModel):
    """RGB Night Light Model for Humidifiers."""

    action: str = field(
        metadata=setting(
            ON_OFF,
            name='rgb_nightlight_status',
            requires_feature=HumidifierFeatures.RGB_NIGHTLIGHT,
        )
    )
    colorMode: str = field(
        metadata=status(
            RGBNightlightMode,
            name='rgb_nightlight_color_mode',
            requires_feature=HumidifierFeatures.RGB_NIGHTLIGHT,
        )
    )
    brightness: int = field(
        metadata=setting(
            name='rgb_nightlight_brightness',
            unit='%',
            requires_feature=HumidifierFeatures.RGB_NIGHTLIGHT,
        )
    )
    red: int
    green: int
    blue: int
    speed: int = 0
    colorSliderLocation: int = 0


@dataclass
class ClassicLVHumidResult(InnerHumidifierBaseResult):
    """Classic 200S Humidifier Result Model.

    Inherits from InnerHumidifierBaseResult.
    """

    enabled: bool
    mist_virtual_level: int = field(metadata=setting(options_from='mist_levels'))
    mist_level: int = field(metadata=status())
    mode: str = field(metadata=setting(options_from='mist_modes'))
    display: bool = field(
        metadata={
            **field_options(alias='indicator_light_switch'),
            **status(ON_OFF, name='display_status'),
        }
    )
    water_lacks: bool = field(metadata=status())
    humidity: int | None = field(default=None, metadata=measurement(unit='%'))
    humidity_high: bool = field(default=False, metadata=status())
    automatic_stop_reach_target: bool = field(
        default=False, metadata=status(name='auto_stop_target_reached')
    )
    water_tank_lifted: bool = field(default=False, metadata=status())
    warm_enabled: bool = False
    warm_level: int | None = field(
        default=None,
        metadata=setting(
            name='warm_mist_level',
            options_from='warm_mist_levels',
            requires_feature=HumidifierFeatures.WARM_MIST,
        ),
    )
    night_light_brightness: int | None = field(
        default=None,
        metadata=setting(
            name='nightlight_brightness',
            unit='%',
            requires_feature=HumidifierFeatures.NIGHTLIGHT,
            writable_feature=HumidifierFeatures.NIGHTLIGHT_BRIGHTNESS,
        ),
    )
    configuration: ClassicConfig | None = field(default=None, metadata=nested())
    rgbNightLight: RGBNightLight | None = field(default=None, metadata=nested())


@dataclass
class ClassicConfig(ResponseBaseModel):
    """Classic 200S Humidifier Configuration Model."""

    auto_target_humidity: int = field(default=0, metadata=setting(unit='%'))
    display: bool = field(
        default=False,
        metadata={
            **field_options(alias='indicator_light_switch'),
            **setting(ON_OFF, name='display_set_status'),
        },
    )
    automatic_stop: bool = field(
        default=False,
        metadata=setting(
            name='automatic_stop_config', writable_feature=HumidifierFeatures.AUTO_STOP
        ),
    )

    class Config(BaseConfig):  # type: ignore[override]
        """Allow deserialization by field name as well as by alias."""

        allow_deserialization_not_by_alias = True
        forbid_extra_keys = False


@dataclass
class LV600SConfig(ResponseBaseModel):
    """LV 600S Humidifier Configuration Model."""

    auto_target_humidity: int = 0
    display: bool = False


@dataclass
class LV600SExtension(ResponseBaseModel):
    """LV 600S Humidifier Configuration Model."""

    timer_remain: int = 0
    schedule_count: int = 0


@dataclass
class LV600SHumidResult(InnerHumidifierBaseResult):
    """LV600S Humidifier Result Model.

    Inherits from InnerHumidifierBaseResult.
    """

    automatic_stop_reach_target: bool
    display: bool
    enabled: bool
    humidity: int = field(metadata=measurement(unit='%'))
    humidity_high: bool
    mist_level: int
    mist_virtual_level: int
    mode: str
    water_lacks: bool
    water_tank_lifted: bool
    extension: LV600SExtension | None = None
    configuration: LV600SConfig | None = None


# Models for the VeSync Superior 6000S Humidifier


@dataclass
class Superior6000SResult(InnerHumidifierBaseResult):
    """Superior 6000S Humidifier Result Model.

    Inherits from InnerHumidifierBaseResult.
    """

    powerSwitch: int
    humidity: int = field(metadata=measurement(unit='%'))
    targetHumidity: int = field(metadata=setting(name='auto_target_humidity', unit='%'))
    virtualLevel: int = field(
        metadata=setting(name='mist_virtual_level', options_from='mist_levels')
    )
    mistLevel: int = field(metadata=status())
    workMode: str = field(metadata=setting(name='mode', options_from='mist_modes'))
    waterLacksState: int = field(metadata=status(name='water_lacks'))
    waterTankLifted: int = field(metadata=status())
    autoStopSwitch: int = field(
        metadata=setting(
            name='automatic_stop_config', writable_feature=HumidifierFeatures.AUTO_STOP
        )
    )
    autoStopState: int = field(metadata=status(name='auto_stop_target_reached'))
    screenSwitch: int = field(metadata=setting(ON_OFF, name='display_set_status'))
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    scheduleCount: int
    timerRemain: int
    errorCode: int
    autoPreference: int
    childLockSwitch: int = field(metadata=setting(name='child_lock'))
    filterLifePercent: int = field(
        metadata=measurement('filter_life', '%', diagnostic=True)
    )
    temperature: int = field(metadata=measurement(unit='°F'))
    dryingMode: DryingModeModel | None = field(default=None, metadata=nested())


@dataclass
class DryingModeModel(ResponseBaseModel):
    """Drying Mode Model for Superior 6000S Humidifier."""

    dryingLevel: int = field(
        metadata=status(
            name='drying_mode_level', requires_feature=HumidifierFeatures.DRYING_MODE
        )
    )
    autoDryingSwitch: int = field(
        metadata=setting(
            ON_OFF,
            name='drying_mode_auto_switch',
            requires_feature=HumidifierFeatures.DRYING_MODE,
        )
    )
    dryingState: int = field(
        metadata=status(
            DryingModes,
            name='drying_mode_status',
            requires_feature=HumidifierFeatures.DRYING_MODE,
        )
    )
    dryingRemain: int = field(metadata=countdown('drying_mode_time_remain'))


# Models for the Levoit 1000S Humidifier


@dataclass
class Levoit1000SResult(InnerHumidifierBaseResult):
    """Levoit 1000S Humidifier Result Model."""

    powerSwitch: int
    humidity: int = field(metadata=measurement(unit='%'))
    targetHumidity: int = field(metadata=setting(name='auto_target_humidity', unit='%'))
    virtualLevel: int = field(
        metadata=setting(name='mist_virtual_level', options_from='mist_levels')
    )
    mistLevel: int = field(metadata=status())
    workMode: str = field(metadata=setting(name='mode', options_from='mist_modes'))
    waterLacksState: int = field(metadata=status(name='water_lacks'))
    waterTankLifted: int = field(metadata=status())
    autoStopSwitch: int = field(
        metadata=setting(
            name='automatic_stop_config', writable_feature=HumidifierFeatures.AUTO_STOP
        )
    )
    autoStopState: int = field(metadata=status(name='auto_stop_target_reached'))
    screenSwitch: int = field(metadata=setting(ON_OFF, name='display_set_status'))
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    scheduleCount: int
    timerRemain: int
    errorCode: int
    nightLight: Levoit1000SNightLight | None = field(default=None, metadata=nested())


@dataclass
class Levoit1000SNightLight(ResponseBaseModel):
    """Night Light Model for Levoit 1000S Humidifier."""

    nightLightSwitch: int = field(
        metadata=setting(
            ON_OFF,
            name='nightlight_status',
            writable_feature=HumidifierFeatures.NIGHTLIGHT,
        )
    )
    brightness: int = field(
        metadata=setting(
            name='nightlight_brightness',
            unit='%',
            writable_feature=HumidifierFeatures.NIGHTLIGHT_BRIGHTNESS,
        )
    )


@dataclass
class SproutHumidifierResult(InnerHumidifierBaseResult):
    """Sprout Humidifier Result Model."""

    powerSwitch: int
    humidity: int = field(metadata=measurement(unit='%'))
    targetHumidity: int = field(metadata=setting(name='auto_target_humidity', unit='%'))
    virtualLevel: int = field(
        metadata=setting(name='mist_virtual_level', options_from='mist_levels')
    )
    mistLevel: int = field(metadata=status())
    workMode: str = field(metadata=setting(name='mode', options_from='mist_modes'))
    waterLacksState: int = field(metadata=status(name='water_lacks'))
    waterTankLifted: int = field(metadata=status())
    autoStopSwitch: int = field(
        metadata=setting(
            name='automatic_stop_config', writable_feature=HumidifierFeatures.AUTO_STOP
        )
    )
    autoStopState: int = field(metadata=status(name='auto_stop_target_reached'))
    screenSwitch: int = field(metadata=setting(ON_OFF, name='display_set_status'))
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    autoModePreference: int
    autoPreference: int
    waterShortageDryingSwitch: int = field(
        metadata=status(ON_OFF, name='water_lacks_drying_switch')
    )
    childLockSwitch: int = field(metadata=setting(name='child_lock'))
    filterLifePercent: int = field(
        metadata=measurement('filter_life', '%', diagnostic=True)
    )
    hepaFilterLifePercent: int = field(
        metadata=measurement('hepa_filter_life', '%', diagnostic=True)
    )
    temperature: int = field(metadata=measurement())
    lampSwitch: int
    lampType: int
    dumpedState: int
    roomSize: int
    supportLampAct: int
    lastDryingCompletedTime: int
    afterDryLastHumidityTime: int
    sensorContent: SproutSensorcontent | None = None
    breathingLamp: SproutBreathinglamp | None = None
    guardingInfo: SproutGuardinginfo | None = None
    dryingMode: DryingModeModel | None = field(default=None, metadata=nested())
    nightLight: SproutNightlight | None = field(default=None, metadata=nested())


@dataclass
class SproutSensorcontent(ResponseBaseModel):
    """Sprout Humidifier Sensor Content Model."""

    selfSensorMac: str
    selfSenorBattery: int
    selfSensorStatus: str


@dataclass
class SproutNightlight(ResponseBaseModel):
    """Sprout Humidifier Night Light Model."""

    nightLightSwitch: int = field(
        metadata=setting(
            ON_OFF,
            name='nightlight_status',
            writable_feature=HumidifierFeatures.NIGHTLIGHT,
        )
    )
    brightness: int = field(
        metadata=setting(
            name='nightlight_brightness',
            unit='%',
            writable_feature=HumidifierFeatures.NIGHTLIGHT_BRIGHTNESS,
        )
    )
    colorTemperature: int = field(metadata=status(name='nightlight_color_temp', unit='K'))


@dataclass
class SproutBreathinglamp(ResponseBaseModel):
    """Sprout Humidifier Breathing Lamp Model."""

    breathingLampSwitch: int
    colorTemperature: int
    timeInterval: int
    brightnessStart: int
    brightnessEnd: int


@dataclass
class SproutGuardinginfo(ResponseBaseModel):
    """Sprout Humidifier Guarding Info Model."""

    guarding: int
    remainTS: int


@dataclass
class LV600SResult(InnerHumidifierBaseResult):
    """LV600S (LUH-A603S) Humidifier Result Model.

    Uses the newer API format with powerSwitch, workMode, etc.
    Includes warm mist support via warmPower and warmLevel.
    """

    powerSwitch: int
    humidity: int = field(metadata=measurement(unit='%'))
    targetHumidity: int = field(metadata=setting(name='auto_target_humidity', unit='%'))
    virtualLevel: int = field(
        metadata=setting(name='mist_virtual_level', options_from='mist_levels')
    )
    mistLevel: int = field(metadata=status())
    workMode: str = field(metadata=setting(name='mode', options_from='mist_modes'))
    waterLacksState: int = field(metadata=status(name='water_lacks'))
    waterTankLifted: int = field(metadata=status())
    autoStopSwitch: int = field(
        metadata=setting(
            name='automatic_stop_config', writable_feature=HumidifierFeatures.AUTO_STOP
        )
    )
    autoStopState: int = field(metadata=status(name='auto_stop_target_reached'))
    screenSwitch: int = field(metadata=setting(ON_OFF, name='display_set_status'))
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    scheduleCount: int
    timerRemain: int
    errorCode: int
    totalWorkTime: int = 0
    warmPower: bool = field(
        default=False,
        metadata=status(
            name='warm_mist_enabled', requires_feature=HumidifierFeatures.WARM_MIST
        ),
    )
    warmLevel: int = field(
        default=0,
        metadata=setting(
            name='warm_mist_level',
            options_from='warm_mist_levels',
            requires_feature=HumidifierFeatures.WARM_MIST,
        ),
    )
