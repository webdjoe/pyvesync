"""Base data models for API requests and response.

These models are used to define the structure of the requests and
responses from the API. They use Mashumaro for serialization and
deserialization. The `BaseModelConfig` class and the `Config` classes nested in
the base models set the default options for `orjson` and `Mashumaro`.

Note:
    Dataclasses should follow the naming convention of
    Request/Response + API Name. Internal models can have any descriptive
    name.


Request and response envelopes inherit `RequestBaseModel` or `ResponseBaseModel`
(or `ResponseCodeModel`). The `result` models that the bypass helpers build
inherit `BypassV1Result` or `BypassV2InnerResult` from
[bypass_models][pyvesync.models.bypass_models], and nested objects inherit
`DataClassORJSONMixin`. Use [pyvesync.const][pyvesync.const] to set default
values and import here.

Attributes are inherited from the [const][pyvesync.const] module for
default values.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from time import time
from typing import ClassVar, Literal, NotRequired, TypedDict, Unpack

import orjson
from mashumaro.config import BaseConfig
from mashumaro.mixins.orjson import DataClassORJSONMixin

from pyvesync.const import (
    APP_ID,
    APP_VERSION,
    BYPASS_HEADER_UA,
    CLIENT_TYPE,
    DEFAULT_LANGUAGE,
    DEFAULT_REGION,
    DEFAULT_TZ,
    MOBILE_ID,
    PHONE_BRAND,
    PHONE_OS,
    TERMINAL_ID,
    USER_TYPE,
    Features,
)

RequestHeaders = {
    'User-Agent': BYPASS_HEADER_UA,
    'Content-Type': 'application/json; charset=UTF-8',
}


type Aggregation = Literal['measurement', 'total', 'total_increasing', 'none']


class ReadingInfo(TypedDict):
    """Metadata describing how to interpret a state value."""

    kind: Literal['measurement', 'category', 'setting', 'status']
    aggregation: NotRequired[Aggregation]
    unit: NotRequired[str]
    diagnostic: NotRequired[bool]
    writable: NotRequired[bool]
    options: NotRequired[list[str | int]]


class ReadingDescriptor(ReadingInfo):
    """One available value and its metadata."""

    value: int | float | str | bool


class FieldOptions(TypedDict, total=False):
    """Model-only names and device capabilities used to resolve a reading."""

    name: str
    options_from: str
    writable_from: str
    requires: str
    requires_feature: Features
    writable_feature: Features
    unit_from: str


class ReadingField(ReadingInfo, FieldOptions):
    """Reading metadata on a status dataclass field."""


def setting(
    options: Iterable[str | int] = (),
    *,
    writable: bool = True,
    unit: str | None = None,
    **metadata: Unpack[FieldOptions],
) -> ReadingField:
    """Describe a setting and any known choices in the library's public API."""
    info: ReadingField = {'kind': 'setting', 'writable': writable, **metadata}
    if options:
        info['options'] = list(options)
    if unit is not None:
        info['unit'] = unit
    return info


def status(
    options: Iterable[str | int] = (),
    *,
    unit: str | None = None,
    **metadata: Unpack[FieldOptions],
) -> ReadingField:
    """Describe a discrete state or countdown."""
    info: ReadingField = {'kind': 'status', **metadata}
    if options:
        info['options'] = list(options)
    if unit is not None:
        info['unit'] = unit
    return info


def numeric_info(
    unit: str | None = None, aggregation: Aggregation = 'measurement'
) -> ReadingInfo:
    """Describe a numeric measurement, omitting unverified units."""
    info: ReadingInfo = {'kind': 'measurement', 'aggregation': aggregation}
    if unit is not None:
        info['unit'] = unit
    return info


def nested() -> dict[str, bool]:
    """Expose marked fields of a nested response dataclass."""
    return {'nested': True}


def categorical(name: str, options: Iterable[str]) -> dict[str, object]:
    """Mark a response field as a categorical reading on device.state."""
    return {'categorical': name, 'options': tuple(options)}


def countdown(name: str) -> dict[str, object]:
    """Mark a status field reporting remaining seconds."""
    return {'measurement': name, 'source': name, 'info': status(unit='s')}


def measurement(
    name: str | None = None,
    unit: str | None = None,
    *,
    source: str | None = None,
    diagnostic: bool = False,
    unit_from: str | None = None,
    aggregation: Aggregation = 'measurement',
) -> dict[str, object]:
    """Mark a numeric response field with its normalized state source and metadata."""
    info = numeric_info(unit, aggregation)
    if diagnostic:
        info['diagnostic'] = True
    return {'measurement': name, 'source': source, 'info': info, 'unit_from': unit_from}


class BaseModelConfig(BaseConfig):
    """Base config for dataclasses."""

    orjson_options = orjson.OPT_NON_STR_KEYS


@dataclass
class RequestBaseModel(DataClassORJSONMixin):
    """Base request model for API requests.

    Forbids extra keys in the request JSON.
    """

    class Config(BaseModelConfig):
        """orjson config for dataclasses."""

        forbid_extra_keys = True
        orjson_options = orjson.OPT_NON_STR_KEYS


@dataclass
class ResponseBaseModel(DataClassORJSONMixin):
    """Base response model for API responses.

    Allows extra keys in the response model and
    non-string keys in the JSON.
    """

    class Config(BaseConfig):
        """Config for dataclasses."""

        orjson_options = orjson.OPT_NON_STR_KEYS
        forbid_extra_keys = False


@dataclass
class DefaultValues:
    """Default request fields.

    Attributes for the default values of the request fields
    and static methods for preparing calculated fields.
    """

    _call_number: ClassVar[int] = 0
    userType: str = USER_TYPE
    appVersion: str = APP_VERSION
    clientType: str = CLIENT_TYPE
    appId: str = APP_ID
    phoneBrand: str = PHONE_BRAND
    phoneOS: str = PHONE_OS
    mobileId: str = MOBILE_ID
    deviceRegion: str = DEFAULT_REGION
    countryCode: str = DEFAULT_REGION
    userCountryCode: str = DEFAULT_REGION
    acceptLanguage: str = DEFAULT_LANGUAGE
    timeZone: str = DEFAULT_TZ
    terminalId: str = TERMINAL_ID
    debugMode: bool = False

    @staticmethod
    def traceId() -> str:
        """Trace ID CSRF token."""
        return str(int(time()))

    @staticmethod
    def newTraceId() -> str:
        """Generate a new trace ID."""
        DefaultValues._call_number += 1
        return f'APP{TERMINAL_ID[-5:-1]}{int(time())}-{DefaultValues._call_number:0>5}'


@dataclass
class ResponseCodeModel(ResponseBaseModel):
    """Base model for a response envelope with `traceId`, `code` and `msg`.

    Most response models add a `result` field to this class.
    """

    traceId: str
    code: int
    msg: str | None
