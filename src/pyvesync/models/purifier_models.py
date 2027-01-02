"""Data models for VeSync Purifiers.

These models inherit from `ResponseBaseModel` and `RequestBaseModel` from the
`base_models` module.

The `InnerPurifierBaseResult` class is used as a base class for the inner purifier
result models. Each device class parses its status with its own concrete result
class. Do not deserialize through `InnerPurifierBaseResult`: its discriminator tries
the subclasses in order, and a status can match more than one of them (a Core 300S
MaxAQ status parses as `PurifierVitalPetProResult`).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from mashumaro.config import BaseConfig
from mashumaro.types import Discriminator

from pyvesync.const import ON_OFF, AirQualityLevel, PurifierFeatures
from pyvesync.models.base_models import (
    RequestBaseModel,
    ResponseBaseModel,
    categorical,
    measurement,
    nested,
    setting,
    status,
)
from pyvesync.models.bypass_models import (
    BypassV1Result,
    BypassV2InnerResult,
    RequestBypassV1,
)


def _air_quality() -> dict[str, object]:
    return categorical('air_quality_string', (str(level) for level in AirQualityLevel))


@dataclass
class InnerPurifierBaseResult(BypassV2InnerResult):
    """Base class for inner purifier results model."""

    class Config(BaseConfig):  # type: ignore[override]
        """Configure the results model to use subclass discriminator."""

        discriminator = Discriminator(include_subtypes=True)


@dataclass
class PurifierVitalDetailsResult(InnerPurifierBaseResult):
    """Vital 100S/200S and Everest Purifier Result Model."""

    powerSwitch: int
    filterLifePercent: int = field(
        metadata=measurement('filter_life', '%', diagnostic=True)
    )
    workMode: str = field(metadata=setting(name='mode', options_from='modes'))
    manualSpeedLevel: int = field(
        metadata=setting(name='fan_set_level', options_from='fan_levels')
    )
    fanSpeedLevel: int = field(metadata=status(name='fan_level'))
    AQLevel: int = field(metadata=_air_quality())
    PM25: int = field(metadata=measurement(unit='μg/m³'))
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    childLockSwitch: int = field(metadata=setting(name='child_lock'))
    screenSwitch: int = field(metadata=setting(ON_OFF, name='display_set_status'))
    lightDetectionSwitch: int = field(
        metadata=setting(ON_OFF, requires_feature=PurifierFeatures.LIGHT_DETECT)
    )
    environmentLightState: int = field(
        metadata=status(
            ON_OFF,
            name='light_detection_status',
            requires_feature=PurifierFeatures.LIGHT_DETECT,
        )
    )
    scheduleCount: int
    timerRemain: int
    efficientModeTimeRemain: int
    errorCode: int
    autoPreference: V2AutoPreferences | None = field(default=None, metadata=nested())
    fanRotateAngle: int | None = None
    filterOpenState: int | None = field(default=None, metadata=status())
    PM1: int | None = field(default=None, metadata=measurement(unit='μg/m³'))
    PM10: int | None = field(default=None, metadata=measurement(unit='μg/m³'))
    AQPercent: int | None = None


@dataclass
class V2AutoPreferences:
    """Vital 100S/200S Auto Preferences."""

    autoPreferenceType: str = field(
        metadata=setting(
            options_from='auto_preferences', writable_from='auto_preferences'
        )
    )
    roomSize: int = field(
        metadata=setting(name='auto_room_size', writable_from='auto_preferences')
    )


@dataclass
class PurifierSproutResult(InnerPurifierBaseResult):
    """Sprout Purifier Result Model."""

    powerSwitch: int
    workMode: str = field(metadata=setting(name='mode', options_from='modes'))
    manualSpeedLevel: int | None = field(
        metadata=setting(name='fan_set_level', options_from='fan_levels')
    )
    fanSpeedLevel: int | None = field(metadata=status(name='fan_level'))
    PM1: int | None = field(metadata=measurement(unit='μg/m³'))
    PM25: int | None = field(metadata=measurement(unit='μg/m³'))
    PM10: int | None = field(metadata=measurement(unit='μg/m³'))
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    childLockSwitch: int = field(metadata=setting(name='child_lock'))
    screenSwitch: int = field(metadata=setting(ON_OFF, name='display_set_status'))
    scheduleCount: int
    timerRemain: int
    humidity: int | None = field(metadata=measurement(unit='%'))
    AQI: int | None = field(metadata=measurement(source='aq_percent'))
    AQLevel: int | None = field(metadata=_air_quality())
    temperature: int | None
    VOC: int | None = field(metadata=measurement())
    CO2: int | None = field(metadata=measurement(unit='ppm'))
    errorCode: int
    nightlight: PurifierNightlight | None = field(default=None, metadata=nested())
    autoPreference: V2AutoPreferences | None = field(default=None, metadata=nested())


@dataclass
class PurifierVitalPetProResult(InnerPurifierBaseResult):
    """Vital Pet (LAP-P201S) and Vital Pet Pro (LAP-P501S) status result model.

    The `getPurifierStatus` result. The Vital Pet reports no
    `autoCleanPreference`.

    `odorLevel`, `resetFilterDate`, `cumulativeCleanAir` and `totalCleanAir`
    are parsed but not used: their meaning or unit is not known.
    """

    powerSwitch: int
    workMode: str = field(metadata=setting(name='mode', options_from='modes'))
    manualSpeedLevel: int = field(
        metadata=setting(name='fan_set_level', options_from='fan_levels')
    )
    fanSpeedLevel: int = field(metadata=status(name='fan_level'))
    AQLevel: int = field(metadata=_air_quality())
    PM25: int = field(metadata=measurement(unit='μg/m³'))
    filterLifePercent: int = field(
        metadata=measurement('filter_life', '%', diagnostic=True)
    )
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    screenSwitch: int = field(metadata=setting(ON_OFF, name='display_set_status'))
    childLockSwitch: int = field(
        metadata=setting(name='child_lock', writable_from='_can_set_child_lock')
    )
    scheduleCount: int
    timerRemain: int
    errorCode: int
    VOC: int | None = field(default=None, metadata=measurement())
    # VeSync app Mute switch: 1 = muted, 0 = beep on
    buzzerSwitch: int | None = field(
        default=None,
        metadata=setting(
            ON_OFF, name='buzzer_status', writable_feature=PurifierFeatures.BUZZER
        ),
    )
    filterRemainDay: int | None = field(
        default=None, metadata=measurement(unit='d', diagnostic=True)
    )
    filterOpenState: int | None = field(default=None, metadata=status())
    screenPreference: PurifierScreenPreference | None = None
    childLockPreference: PurifierChildLockPreference | None = None
    autoCleanPreference: PurifierAutoCleanPreference | None = field(
        default=None, metadata=nested()
    )
    errorCodes: list[int] | None = None
    odorLevel: int | None = None
    resetFilterDate: int | None = None
    cumulativeCleanAir: int | None = None
    totalCleanAir: int | None = None


@dataclass
class PurifierElevaAutoPreference(ResponseBaseModel):
    """Auto preference in the Eleva status response.

    Separate from `V2AutoPreferences` because the device reports no `roomSize`.
    """

    autoPreferenceType: str = field(
        metadata=setting(
            options_from='auto_preferences', writable_from='auto_preferences'
        )
    )


@dataclass
class PurifierQuietPeriod(ResponseBaseModel):
    """Quiet Period in the Eleva status response.

    `modeIdx` is `PurifierQuietPeriodMode`. The times are the Customized
    window, in seconds since midnight.
    """

    quietPeriodSwitch: int
    modeIdx: int
    startTime: int | None = None
    endTime: int | None = None


@dataclass
class PurifierElevaResult(InnerPurifierBaseResult):
    """Eleva 300X (LAP-C341S) and Eleva 500X (LAP-C511S) status result model.

    The 300X is also sold as the Core 300S MaxAQ. The `getPurifierStatus`
    result. The required fields are in both the US capture and the EU status
    (issue #545). The EU unit reports no `group`, so the Health Protect fields
    are optional. The 500X also reports `VOC` and `NO2`; the 300X does not.

    Parse with this class, as `VeSyncAirEleva.get_details()` does. The status
    also has every field `PurifierVitalPetProResult` requires, so parsing
    through `InnerPurifierBaseResult` returns that model instead.

    `carbonFilterResetDate`, `preFilterLastCleanDate`, `curFilterCert`,
    `authenticatedTsInSec`, `resetFilterDate`, `totalCleanAir`,
    `dataScheduleRules`, `sensorInfos`, `supportTrendType` and `buzzerSwitch`
    are not modelled; they are ignored because `forbid_extra_keys` is False.
    """

    powerSwitch: int
    filterLifePercent: int = field(
        metadata=measurement('filter_life', '%', diagnostic=True)
    )
    workMode: str = field(metadata=setting(name='mode', options_from='modes'))
    manualSpeedLevel: int = field(
        metadata=setting(name='fan_set_level', options_from='fan_levels')
    )
    fanSpeedLevel: int = field(metadata=status(name='fan_level'))
    AQLevel: int = field(metadata=_air_quality())
    PM25: int = field(metadata=measurement(unit='μg/m³'))
    screenState: int = field(metadata=status(ON_OFF, name='display_status'))
    childLockSwitch: int = field(metadata=setting(name='child_lock'))
    screenSwitch: int = field(metadata=setting(ON_OFF, name='display_set_status'))
    lightDetectionSwitch: int = field(
        metadata=setting(ON_OFF, requires_feature=PurifierFeatures.LIGHT_DETECT)
    )
    environmentLightState: int = field(
        metadata=status(
            ON_OFF,
            name='light_detection_status',
            requires_feature=PurifierFeatures.LIGHT_DETECT,
        )
    )
    timerRemain: int
    scheduleCount: int
    errorCode: int
    filterRemainDay: int | None = field(
        default=None, metadata=measurement(unit='d', diagnostic=True)
    )
    carbonFilterLifePercent: int | None = field(
        default=None, metadata=measurement('carbon_filter_life', '%', diagnostic=True)
    )
    preFilterLifePercent: int | None = field(
        default=None, metadata=measurement('pre_filter_life', '%', diagnostic=True)
    )
    PM1: int | None = field(default=None, metadata=measurement(unit='μg/m³'))
    PM10: int | None = field(default=None, metadata=measurement(unit='μg/m³'))
    AQI: int | None = field(default=None, metadata=measurement(source='aq_percent'))
    VOC: int | None = field(default=None, metadata=measurement())
    NO2: int | None = field(default=None, metadata=measurement())
    aqiLightMode: int | None = None
    group: int | None = None
    standbyGuardSwitch: int | None = None
    manualGuardSwitch: int | None = None
    sleepGuardSwitch: int | None = None
    autoPreference: PurifierElevaAutoPreference | None = field(
        default=None, metadata=nested()
    )
    quietPeriod: PurifierQuietPeriod | None = None
    errorCodes: list[int] | None = None


@dataclass
class PurifierScreenPreference(ResponseBaseModel):
    """Display preference in the Vital Pet and Vital Pet Pro status response."""

    screenOnType: int
    screenStartTime: int | None = None
    screenEndTime: int | None = None


@dataclass
class PurifierChildLockPreference(ResponseBaseModel):
    """Auto child lock preference in the Vital Pet and Vital Pet Pro status response."""

    childLockAutoSwitch: int
    childLockAutoSwitchTime: int


@dataclass
class PurifierAutoCleanPreference(ResponseBaseModel):
    """Self-cleaning state in the Vital Pet Pro status response.

    `autoCleanState` is 1 while a run is active and 0 when idle; the
    times are in seconds.
    """

    autoCleanState: int = field(
        metadata=setting(
            name='auto_clean_status', writable_feature=PurifierFeatures.AUTO_CLEAN
        )
    )
    autoCleanRemainTime: int | None = field(
        default=None, metadata=status(name='auto_clean_remaining', unit='s')
    )
    autoCleanTotalTime: int | None = field(
        default=None, metadata=status(name='auto_clean_total', unit='s')
    )
    previousCleanTime: int | None = None


@dataclass
class PurifierNightlight(ResponseBaseModel):
    """Purifier Nightlight Response Dict."""

    nightLightSwitch: bool = field(metadata=status(ON_OFF, name='nightlight_status'))
    brightness: int = field(metadata=status(name='nightlight_brightness'))
    colorTemperature: int


@dataclass
class PurifierCoreDetailsResult(InnerPurifierBaseResult):
    """Purifier inner Result Dict."""

    enabled: bool
    filter_life: int = field(metadata=measurement(unit='%', diagnostic=True))
    mode: str = field(metadata=setting(options_from='modes'))
    level: int
    device_error_code: int | None = None
    levelNew: int | None = field(
        default=None, metadata=setting(name='fan_set_level', options_from='fan_levels')
    )
    air_quality: int | None = field(default=None, metadata=_air_quality())
    display: bool | None = None
    child_lock: bool | None = field(default=None, metadata=setting())
    configuration: PurifierCoreDetailsConfig | None = field(
        default=None, metadata=nested()
    )
    extension: dict | None = None
    air_quality_value: int | None = field(
        default=None, metadata=measurement('pm25', 'μg/m³')
    )
    night_light: str | None = field(
        default=None,
        metadata=setting(
            name='nightlight_status',
            options_from='nightlight_modes',
            writable_feature=PurifierFeatures.NIGHTLIGHT,
        ),
    )
    fan_rotate: str | None = None


# Purifier Timer Models


@dataclass
class PurifierModifyTimerResult(InnerPurifierBaseResult):
    """Purifier inner Add Timer Result Dict."""

    id: int


@dataclass
class PurifierGetTimerResult(InnerPurifierBaseResult):
    """Purifier inner Timer Result Dict."""

    timers: list[ResponsePurifierTimerItems] | None


@dataclass
class ResponsePurifierTimerItems(ResponseBaseModel):
    """Purifier Timer Items Response Dict."""

    id: int
    remain: int
    total: int
    action: str


@dataclass
class PurifierV2TimerPayloadData(RequestBaseModel):
    """Purifier Timer Payload Data Request Dict."""

    enabled: bool
    startAct: list[PurifierV2TimerActionItems]
    tmgEvt: PurifierV2EventTiming | None = None
    type: int = 0
    subDeviceNo: int = 0
    repeat: int = 0


@dataclass
class PurifierV2TimerActionItems(RequestBaseModel):
    """Purifier Timer Action Items Request Dict."""

    type: str
    act: int
    num: int = 0


@dataclass
class PurifierV2EventTiming(RequestBaseModel):
    """Purifier Event Timing Request Dict."""

    clkSec: int


@dataclass
class PurifierV2AutoPreferenceData(RequestBaseModel):
    """Payload data of the camel-case `setAutoPreference` request."""

    autoPreferenceType: str
    roomSize: int


# Internal Purifier Details Models


@dataclass
class PurifierCoreDetailsConfig(ResponseBaseModel):
    """Config dict in Core purifier details response."""

    display: bool = field(metadata=setting(ON_OFF, name='display_set_status'))
    display_forever: bool
    auto_preference: None | PurifierCoreAutoConfig = field(
        default=None, metadata=nested()
    )


@dataclass
class PurifierCoreAutoConfig(ResponseBaseModel):
    """Auto configuration Core dict in purifier details response."""

    type: str = field(
        metadata=setting(
            name='auto_preference_type',
            options_from='auto_preferences',
            writable_from='auto_preferences',
        )
    )
    room_size: int = field(
        metadata=setting(name='auto_room_size', writable_from='auto_preferences')
    )


@dataclass
class PurifierDetailsExtension(ResponseBaseModel):
    """Extension dict in purifier details response for Core 200/300/400."""

    schedule_count: int
    timer_remain: int


# LV - PUR131S Purifier Models


@dataclass
class RequestPurifier131(RequestBypassV1):
    """Purifier 131 Request Dict."""

    status: str | None = None


@dataclass
class RequestPurifier131Mode(RequestBypassV1):
    """Purifier 131 Request Dict."""

    mode: str


@dataclass
class RequestPurifier131Level(RequestBypassV1):
    """Purifier 131 Request Dict."""

    level: int


@dataclass
class Purifier131Result(BypassV1Result):
    """Purifier 131 Details Response Dict."""

    screenStatus: str = field(metadata=setting(ON_OFF, name='display_set_status'))
    activeTime: int
    levelNew: int
    level: int | None = field(
        metadata=setting(name='fan_set_level', options_from='fan_levels')
    )
    mode: str = field(metadata=setting(options_from='modes'))
    airQuality: str = field(metadata=_air_quality())
    deviceName: str
    deviceStatus: str
    connectionStatus: str
    filterLife: Purifier131Filter | None = field(
        default=None, metadata=measurement('filter_life', '%', diagnostic=True)
    )


@dataclass
class Purifier131Filter(ResponseBaseModel):
    """Filter details model for LV PUR131."""

    change: bool
    useHour: int
    percent: int


@dataclass
class PurifierRH131Result(BypassV2InnerResult):
    """Purifier RH131 Details Response Dict."""

    enabled: bool
    filter_life: int = field(metadata=measurement(unit='%', diagnostic=True))
    mode: str = field(metadata=setting(options_from='modes'))
    level: int = field(metadata=setting(name='fan_set_level', options_from='fan_levels'))
    air_quality: int = field(metadata=_air_quality())
    display: bool = field(metadata=setting(ON_OFF, name='display_set_status'))
    child_lock: bool = field(metadata=setting())
    buzzer: bool
    configuration: dict
    extension: PurifierRH131DetailsExtension | None = None


@dataclass
class PurifierRH131DetailsExtension(ResponseBaseModel):
    """Extension dict in RH131 purifier details response."""

    schedule_count: int
    timer_remain: int
