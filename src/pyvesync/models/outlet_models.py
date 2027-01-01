"""Data models for VeSync outlets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Annotated

from mashumaro.config import BaseConfig
from mashumaro.mixins.orjson import DataClassORJSONMixin
from mashumaro.types import Alias

from pyvesync.const import ON_OFF
from pyvesync.models.base_models import (
    DefaultValues,
    RequestBaseModel,
    ResponseBaseModel,
    ResponseCodeModel,
    measurement,
    setting,
    status,
)
from pyvesync.models.bypass_models import (
    BypassV1Result,
    BypassV2InnerResult,
    RequestBypassV1,
)


@dataclass
class Response7AOutlet(ResponseBaseModel):
    """Response model for 7A outlet."""

    activeTime: int
    energy: float = field(
        metadata=measurement(unit='kWh', aggregation='total_increasing')
    )
    deviceStatus: str
    power: float | str = field(metadata=measurement(unit='W'))
    voltage: float | str = field(metadata=measurement(unit='V'))


@dataclass
class ResponseEnergyHistory(ResponseCodeModel):
    """Response model for energy history."""

    result: ResponseEnergyResult


@dataclass
class ResponseEnergyResult(BypassV2InnerResult):
    """Response model for energy result."""

    energyInfos: list[EnergyInfo]
    energyConsumptionOfToday: float | None = None
    costPerKWH: float | None = None
    maxEnergy: float | None = None
    totalEnergy: float | None = None


@dataclass
class EnergyInfo:
    """Energy Info list items."""

    timestamp: int
    energyKWH: Annotated[float, Alias('energy')]
    money: float | None = None

    class Config(BaseConfig):
        """Allow deserialization not by alias."""

        allow_deserialization_not_by_alias = True


@dataclass
class Response10ADetails(DataClassORJSONMixin):
    """Response model for Etekcity outlet details."""

    code: int
    msg: str | None
    deviceStatus: str
    connectionStatus: str
    activeTime: int
    power: float
    voltage: float
    energy: float | None = None
    nightLightStatus: str | None = None
    nightLightAutoMode: str | None = None
    nightLightBrightness: int | None = None


@dataclass
class RequestESW03Status(RequestBypassV1):
    """Request model for Etekcity 10A outlet status."""

    status: str


@dataclass
class ResponseESW03Details(BypassV1Result):
    """Response model for Etekcity 10A outlet details."""

    activeTime: int
    deviceStatus: str
    connectionStatus: str
    power: float | None = field(default=None, metadata=measurement(unit='W'))
    voltage: float | None = field(default=None, metadata=measurement(unit='V'))
    energy: float | None = field(
        default=None, metadata=measurement(unit='kWh', aggregation='total_increasing')
    )


@dataclass
class ResponseOldEnergy(ResponseCodeModel):
    """Response model for old energy history."""

    energyConsumptionOfToday: float
    costPerKWH: float
    maxEnergy: float
    totalEnergy: float
    data: list[float]


@dataclass
class Response15ADetails(ResponseCodeModel):
    """Response for 15A Outlets."""

    result: Response15AOutletResult


@dataclass
class Response15AOutletResult(ResponseBaseModel):
    """Response model for 15A outlet."""

    deviceStatus: str
    connectionStatus: str
    activeTime: int
    power: float = field(metadata=measurement(unit='W'))
    voltage: float = field(metadata=measurement(unit='V'))
    energy: float | None = field(
        default=None, metadata=measurement(unit='kWh', aggregation='total_increasing')
    )
    nightLightStatus: str | None = field(
        default=None,
        metadata=setting(
            name='nightlight_status',
            options_from='nightlight_modes',
            requires='supports_nightlight',
        ),
    )
    nightLightAutoMode: str | None = field(
        default=None,
        metadata=status(name='nightlight_automode', requires='supports_nightlight'),
    )
    nightLightBrightness: int | None = field(
        default=None,
        metadata=status(name='nightlight_brightness', requires='supports_nightlight'),
    )


@dataclass
class Request15ADetails(RequestBypassV1):
    """Request data model for 15A outlet Details."""


@dataclass
class RequestOutdoorStatus(RequestBypassV1):
    """Request model for outlet status."""

    status: str
    switchNo: str


@dataclass
class RequestEnergyHistory(RequestBaseModel):
    """Request model for energy history."""

    acceptLanguage: str
    appVersion: str
    accountID: str
    method: str
    phoneBrand: str
    phoneOS: str
    timeZone: str
    token: str
    traceId: str
    userCountryCode: str
    debugMode: bool
    homeTimeZone: str
    uuid: str


@dataclass
class Request15AStatus(RequestBypassV1):
    """Request data model for 15A outlet.

    Inherits from RequestBypassV1.
    """

    status: str


@dataclass
class Request15ANightlight(RequestBypassV1):
    """Nightlight request data model for 15A Outlets.

    Inherits from RequestBypassV1.
    """

    mode: str


@dataclass
class ResponseOutdoorDetails(ResponseCodeModel):
    """Response model for outdoor outlet."""

    result: ResponseOutdoorOutletResult


@dataclass
class ResponseOutdoorOutletResult(ResponseBaseModel):
    """Response model for outdoor outlet."""

    deviceStatus: str
    connectionStatus: str
    activeTime: int
    power: float = field(metadata=measurement(unit='W'))
    voltage: float = field(metadata=measurement(unit='V'))
    energy: float = field(
        metadata=measurement(unit='kWh', aggregation='total_increasing')
    )
    subDevices: list[ResponseOutdoorSubDevices]


@dataclass
class ResponseOutdoorSubDevices(ResponseBaseModel):
    """Response model for outdoor energy."""

    subDeviceNo: int
    defaultName: str
    subDeviceName: str
    subDeviceStatus: str


@dataclass
class ResponseBSDGO1Details(ResponseCodeModel):
    """Response model for BSDGO1 outlet."""

    result: ResponseBSDGO1OutletResult


@dataclass
class ResponseWHOGResult(BypassV2InnerResult):
    """Response model for WHOG outlet."""

    enabled: bool
    voltage: float | None = field(default=None, metadata=measurement(unit='V'))
    power: float | None = field(default=None, metadata=measurement(unit='W'))
    energy: float | None = field(
        default=None, metadata=measurement(unit='kWh', aggregation='total_increasing')
    )
    current: float | None = field(default=None, metadata=measurement(unit='A'))
    highestVoltage: float | None = field(
        default=None, metadata=status(name='voltageUpperThreshold')
    )
    voltagePtStatus: bool | None = field(
        default=None, metadata=status(ON_OFF, name='protectionStatus')
    )


@dataclass
class ResponseBSDGO1OutletResult(BypassV2InnerResult):
    """Response model for BSDGO1 outlet."""

    powerSwitch_1: int
    realTimeVoltage: float | None = field(
        default=None, metadata=measurement('voltage', unit='V')
    )
    realTimePower: float | None = field(
        default=None, metadata=measurement('power', unit='W')
    )
    electricalEnergy: float | None = field(
        default=None,
        metadata=measurement('energy', unit='kWh', aggregation='total_increasing'),
    )
    voltageUpperThreshold: float | None = field(
        default=None, metadata=status(name='voltageUpperThreshold')
    )
    protectionStatus: str | None = field(
        default=None, metadata=status(name='protectionStatus')
    )
    currentUpperThreshold: float | None = field(
        default=None, metadata=status(name='currentUpperThreshold')
    )


@dataclass
class Timer7AItem(ResponseBaseModel):
    """Timer item for 7A outlet."""

    timerID: str
    counterTimer: int
    action: str
    timerStatus: str


@dataclass
class ResultESW10Details(ResponseBaseModel):
    """Response model for ESW10 outlet."""

    enabled: bool


@dataclass
class RequestWHOGYearlyEnergy(RequestBypassV1):
    """Request model for WHOG yearly energy history."""

    subDeviceNo: int = 0

    def __post_serialize__(self: RequestWHOGYearlyEnergy, d: dict) -> dict:
        """Remove unneeded keys after serialization."""
        d.pop('uuid', None)
        return d


@dataclass
class ELECConsumeMonth(ResponseBaseModel):
    """One month of a `getELECConsumePerMonthLastYear` response.

    `month` is `YYYY-MM` and `ELECConsume` is the month's energy in kWh.
    """

    month: str
    ELECConsume: float


@dataclass
class ResultELECConsumePerMonthLastYear(ResponseBaseModel):
    """Result of a `getELECConsumePerMonthLastYear` (yearly energy) response."""

    ELECConsumeList: list[ELECConsumeMonth]


@dataclass
class RequestELECConsumeByPeriod(RequestBaseModel):
    """Request model for thing-model plug week and month energy history.

    The keys are those of a `getELECConsumeByPeriod` capture from a WYSMTOD16A
    (config module `ZY_WFBO_OTL_WYSMTOD16A_UN`, VeSync app 5.1.50). The app builds
    this body from `GlobalParams.getDeviceParamsV2()`, not from the bypassV2 context,
    so it has `clientInfo`, `osInfo` and `terminalId` instead of `appVersion`,
    `phoneBrand` and `phoneOS`.
    """

    acceptLanguage: str
    accountID: str
    cid: str
    configModule: str
    debugMode: bool
    method: str
    timeZone: str
    token: str
    userCountryCode: str
    deviceId: str
    configModel: str
    startTs: int
    endTs: int
    subDeviceNo: int = 0
    clientInfo: str = DefaultValues.phoneBrand
    clientType: str = DefaultValues.clientType
    clientVersion: str = f'VeSync {DefaultValues.appVersion}'
    osInfo: str = DefaultValues.phoneOS
    terminalId: str = DefaultValues.terminalId
    traceId: str = field(default_factory=DefaultValues.newTraceId)


@dataclass
class ELECConsumeRecord(ResponseBaseModel):
    """One hourly record of a thing-model plug's energy history, in kWh."""

    recordTimeStamp: int
    electricalEnergy: float


@dataclass
class ResultELECConsumeByPeriod(ResponseBaseModel):
    """Result of a `getELECConsumeByPeriod` response."""

    ELECConsumeList: list[ELECConsumeRecord]


@dataclass
class ResponseELECConsumeByPeriod(ResponseCodeModel):
    """Response model for `getELECConsumeByPeriod`."""

    result: ResultELECConsumeByPeriod
