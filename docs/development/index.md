# pyvesync Library Development

This is a community driven library, so contributions are welcome! Due to the size of the library and variety of API calls and devices there are guidelines that need to be followed to ensure the continued development and maintainability.

There is a new nomenclature for product types that defines the device class. The
`device.product_type` attribute is set from the device's entry in the `device_map` module (see [Device Map](#device-map)), not from the VeSync API. Each product type has its own base class, device module and `DeviceContainer` property. The currently supported product types are:

1. `outlet` - Outlet devices
2. `switch` - Wall switches
3. `fan` - Fans (not air purifiers or humidifiers)
4. `purifier` - Air purifiers (not humidifiers)
5. `humidifier` - Humidifiers (not air purifiers)
6. `bulb` - Light bulbs (not dimmers or switches)
7. `air fryer` - Air fryers
8. `thermostat` - Thermostats

The values are defined in `pyvesync.const.ProductTypes`, which also includes `kitchen thermometer`.

## Contents

- [Architecture](#architecture)
- [Adding a Device or Feature](#adding-a-device-or-feature)
- [Naming conventions](#naming-conventions)
    - [On/Off States](#onoff-states)
    - [Named Modes and Levels](#named-modes-and-levels)
- [Library Utils Module](#library-utils-module)
    - [helpers module](#helpers-module)
- [STRONG Typing of responses and requests](#strong-typing-of-responses-and-requests)
    - [Base Models](#base-models)
    - [Request and Response Serialization/Deserialization with Mashumaro](#request-and-response-serializationdeserialization-with-mashumaro)
- [Constants](#constants)
- [Device Map](#device-map)
- [Authentication](#authentication)
- [Device Container](#device-container)
- [Custom Exceptions](#custom-exceptions)
- [VeSync API's](#vesync-apis)
    - [General Response Structure](#general-response-structure)
    - [Bypass V1](#bypass-v1)
    - [Bypass V2](#bypass-v2)

## Architecture

The `pyvesync.vesync.VeSync` class, also referred to as the `manager` is the central control for the entire library. This is the only class that should be directly instantiated.

The `VeSync` instance contains the authentication information and holds the device objects. The `VeSync` class has the method `async_call_api` which should be used for all API calls. It is as you might have guessed asynchronous. The session can either be passed in when instantiating the manager or generated internally.

Devices are built in three tiers:

1. **Base classes** in `pyvesync.base_devices`: one abstract base class per product type, such as `VeSyncOutlet` or `VeSyncPurifier`, derived from `VeSyncBaseDevice`. The public methods and properties of a product type are declared here. All product types except air fryers and thermostats derive from `VeSyncBaseToggleDevice`.
2. **Device classes** in `pyvesync.devices`: a model's class combines an API mixin from `pyvesync.utils.device_mixins` with the base class, mixin first, such as `VeSyncOutlet15A(BypassV1Mixin, VeSyncOutlet)`. A model that differs only slightly from an existing class subclasses that class.
3. **Device map** in `pyvesync.device_map`: each entry maps the API device types to a class, its features and its options. See [Device Map](#device-map).

AGENTS.md describes the tiers in more detail under [Three-tier device hierarchy](https://github.com/webdjoe/pyvesync/blob/dev/AGENTS.md#three-tier-device-hierarchy).

The base class for the device state is also located in the `base_devices` module. The device state is a class that contains all the attributes for that device type. The state is updated when `update()` is called. All attributes should be kept in the device base state class. Which features a model supports is declared by the feature flags in its `device_map` entry. The `IntFlag.NOT_SUPPORTED` and `StrFlag.NOT_SUPPORTED` values in `pyvesync.const` are deprecated and should not be used for new attributes.

## Adding a Device or Feature

Every request and response a device or feature uses must come from a packet capture of the VeSync app. The steps are in:

- [Adding a New Device](contributing.md#adding-a-new-device) in the contributing guide, which also covers adding a feature to an existing device type.
- [Capturing](capturing.md), for capturing the app's API calls or sharing a device with a maintainer.
- [Testing](testing.md), for recording the request fixtures and running the tests.

To ask for a device without writing the code, open an issue with the Device Request template. A packet capture or a shared device is required.

## Naming conventions

All attributes and methods should be named using snake_case and follow the naming convention outlined below.

### On/Off States

A state that is strictly on or off can be a bool named for the feature, such as `child_lock`. A state that can take more than two values, such as a night light that is on, off or dim, or a setting that is on, off or auto, must hold an enum member from the `pyvesync.const` module, such as `NightlightModes`, never a bool or a raw string. States that have a string value, such as "on" or "off", end in `_status`, for example `device_status`, `connection_status` or `nightlight_status`, and use a `StrEnum` constant from the `pyvesync.const` module.

The general method to act on an on/off attribute is named `toggle_<attribute>` and takes `toggle: bool | None = None`. `True` or `False` sets the state, and `None` flips the current state. For example, `toggle_switch` or `toggle_light_detection`.

The methods that specifically turn a feature on or off are named `turn_on_<attribute>` and `turn_off_<attribute>`. They take no arguments and call `toggle_<attribute>(True)` or `toggle_<attribute>(False)`. For example, `turn_on_child_lock` or `turn_off_light_detection`. Power uses `turn_on` and `turn_off`. The older `turn_<attribute>_on` names are deprecated aliases.

With the exception of Air Fryers and Thermostats, all devices inherit from the `VeSyncBaseToggleDevice` class, which includes the `toggle_switch`, `turn_on` and `turn_off` methods.

### Named Modes and Levels

Mode attributes such as `mode` hold a `StrEnum` value defined in the `pyvesync.const` module. Level attributes such as `fan_level` and `mist_level` are integers, checked against the levels in the device's `device_map` entry.

To change a mode or level, the methods are named `set_<attribute>`. `set_mode(mode)` takes a mode string or `StrEnum` member. Level setters take an integer: `set_fan_speed(speed)` and `set_mist_level(level)`. Common modes also have shortcuts named `set_<mode>_mode()`, such as `set_sleep_mode()` and `set_auto_mode()`, which call `set_mode()`.

## Library Utils Module

There are several helper methods and utilities that are provided for convenience:

### helpers module

The helpers module contains the classes that are used throughout the library. The `Validators` class contains methods to validate the input values for the API calls. The `Helpers` class contains methods to help with the API calls, the `Converters` class converts units such as color temperature and temperature, and the `Timer` class holds a device timer (see [Timers](timers.md)). The `OscillationCoordinates` and `OscillationRange` dataclasses hold fan oscillation state. See [helpers module](utils/helpers.md).

## STRONG Typing of responses and requests

All data coming in or going out should be strongly typed by a dataclass or TypedDict. The data models are located in the `pyvesync.models` module. Responses are parsed into models, and request bodies are built from request models. Most Bypass V2 request `data` payloads are still plain dicts; they will be migrated to models, and new code builds them from a `RequestBaseModel` subclass. The `pyvesync.models.base_models` contains the `DefaultValues` class that is used to hold the constant values that do not change with each API call. It can also contain class or static methods that do not accept any arguments.

The helper function `pyvesync.utils.helpers.Helpers.get_class_attributes` is used to fill the values of the API calls by looking up class attributes, such as `token` in the `VeSync` instance and `cid` in the device instance. It accepts a tuple of keys and pulls the values of each key as they are found in the passed object:

```python
from pyvesync.utils.helpers import Helpers

keys = ('token', 'accountId', 'cid', 'timeZone', 'countryCode')
manager_dict = Helpers.get_class_attributes(manager, keys)
# manager_dict = {"accountId": "ACCOUNT_ID", "countryCode": "US",
#                 "timeZone": "America/New_York", "token": "AUTH_TOKEN"}
device_dict = Helpers.get_class_attributes(device, keys)
# device_dict = {"cid": "DEVICE CID"}
```

It can also handle class methods for items such as traceId which need to be calculated each API call:

```python
keys = ('traceId',)
default_dict = Helpers.get_class_attributes(DefaultValues, keys)
# {"traceId": "TIMESTAMP"}

# It can also handle underscores and different capitalization schemes
# It will always return the format of the key being passed in:
keys = ("trace_id", "AccountID")
request_dict = Helpers.get_class_attributes(DefaultValues, keys)
# {"trace_id": "TIMESTAMP"}
manager_dict = Helpers.get_class_attributes(manager, keys)
# {"AccountID": "ACCOUNT ID"}
```

Some request keys name a value held by an attribute with a different name. These keys are looked up through an alias map: `userCountryCode` returns `country_code`, `deviceId` returns `cid`, `homeTimeZone` returns `time_zone` and `configModel` returns `config_module`:

```python
keys = ("deviceId", "configModel")
device_dict = Helpers.get_class_attributes(device, keys)
# {"deviceId": "DEVICE CID", "configModel": "CONFIG MODULE"}
```

### Base Models

The data models are located in the `models` package, in separate modules. The `base_models` module contains the `DefaultValues` dataclass, which holds the request values that do not change between API calls, so that they stay consistent. The `base_models` module also contains base models that can be inherited for easy configuration and common fields.

`RequestBaseModel` - the base for request models. It forbids extra keys.

`ResponseBaseModel` - this sets the orjson option `OPT_NON_STR_KEYS`, which lets orjson serialize dictionary keys that are not strings, and allows extra keys in the response. Only the keys that are needed can be defined.

```python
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
```

`ResponseCodeModel` - Inherits from `ResponseBaseModel` and contains the base keys in most API responses:

```python
@dataclass
class ResponseCodeModel(ResponseBaseModel):
    """Model for the 'result' field in response."""
    traceId: str
    code: int
    msg: str | None

```

### Request and Response Serialization/Deserialization with Mashumaro

pyvesync uses Mashumaro with orjson for data models and serializing/deserializing data structures. The models are located in the `pyvesync.models` package. These models should be used to deserialize all API responses. The `base_models.DefaultValues` should be used to define constant and calculated fields throughout each API call. See [Base Models](#base-models) for the helper base classes that simplify models.

Models for each device should be kept in the `pyvesync/models` folder with the appropriate device name:

- `bulb_models`
- `humidifier_models`
- `purifier_models`
- `outlet_models`
- `switch_models`
- `fan_models`
- `fryer_models`
- `thermostat_models`
- `bypass_models` - request and response models for both the Bypass V1 and V2 APIs
- `vesync_models` - login and device list models

There are multiple levels to some requests with nested dictionaries. These must be defined in different classes:

```python
# The ResponseESL100CWDetail inherits from ResponseCodeModel
@dataclass
class ResponseESL100CWDetail(ResponseCodeModel):
    """Response model for Etekcity bulb details."""

    result: ResponseESL100CWDetailResult


@dataclass
class ResponseESL100CWLight(ResponseBaseModel):
    """ESL100CW Tunable Bulb Device Detail Response."""

    brightness: int | None
    action: str = 'on'
    colorTempe: int = 0


@dataclass
class ResponseESL100CWDetailResult(ResponseBaseModel):
    """Result model for ESL100CW Tunable bulb details."""

    light: ResponseESL100CWLight
```

This model parses the following json response:

```python
from pyvesync.models.bulb_models import ResponseESL100CWDetail

api_response = {
    "traceId": "12345678",
    "code": 0,
    "msg": "success",
    "module": None,
    "stacktrace": None,
    "result": {
        "light": {
            "action": "on",
            "brightness": 5,
            "colorTempe": 0
        }
    }
}

# In the library this dictionary is the response returned by the API call, e.g.
# api_response, status_code = await manager.async_call_api(url, "post", request, headers)

response_model = ResponseESL100CWDetail.from_dict(api_response)

result = response_model.result
light_model = result.light
print(light_model.action)  # prints: on
print(light_model.brightness)  # prints: 5
print(light_model.colorTempe)  # prints: 0
```

## Constants

All constants should be located in the `pyvesync.const` module, including default values. There should not be any constants defined in the code. Use `enum.StrEnum` or `enum.IntEnum` for Enum values. There are three established exceptions: option tables shared by several device map entries are private constants in `device_map.py` (such as `_CS158_COOK_MODES`), the bypass path prefixes are in `utils/device_mixins.py`, and `ErrorTypes` and `ErrorCodes` are in `utils/errors.py`.

All device modes and feature names are defined in this module.

A state that can take more than two values uses an `IntEnum` or `StrEnum`, because a bool only allows two states. See [On/Off States](#onoff-states).

The `IntFlag` and `StrFlag` classes are **deprecated**. They were used to define attributes in the state class that may not be supported by all devices. New code should declare supported features with the feature flags in the `device_map` entry instead.

```python
class IntFlag(IntEnum):
    """DEPRECATED. Integer flag to indicate if a device is not supported.

    This is used by data models as a default value for feature attributes
    that are not supported by all devices.

    The default value is -999.
    """
    NOT_SUPPORTED = -999

    def __str__(self) -> str:
        """Return string representation of IntFlag."""
        return str(self.name)


class StrFlag(StrEnum):
    """DEPRECATED. String flag to indicate if a device is not supported.

    This is used by data models as a default value for feature attributes
    that are not supported by all devices.

    The default value is "not_supported".
    """
    NOT_SUPPORTED = "not_supported"
```

The string states that support 'on' and 'off' have helper methods that allow for
easy conversion from bool and int values:

```python
from pyvesync.const import DeviceStatus

api_int = 1
api_bool = True

device.state.device_status = DeviceStatus.from_int(api_int)
assert device.state.device_status == DeviceStatus.ON

device.state.device_status = DeviceStatus.from_bool(api_bool)
assert device.state.device_status == DeviceStatus.ON

api_int = int(device.state.device_status)
assert api_int == 1

api_bool = bool(device.state.device_status)
assert api_bool == True

```

**Note that this only works for on/off values.**

## Device Map

All features and configuration options for devices are held in the `pyvesync.device_map` module. Older versions of pyvesync held the device configuration in each device module, all of these have moved to the `device_map` module. Each product type has a dataclass structure that is used to define all of the configuration options for each type. The `device_map.get_device_config(device_type: str, config_module: str | None = None)` method looks up the configuration dataclass instance: first by the `configModule` value, for entries that list it in `config_modules`, then by the `deviceType` value in the device list response. If no entry lists the device type and it contains more than one `-`, the last `-` segment is dropped and the first entry with a device type that contains the rest, ignoring case, is returned. For example, a `LAP-C341S-*` device type that no entry lists matches the `LAP-C341S` entry.

There are also methods for each device to return the device configuration with the correct type, such as `get_outlet()`, `get_switch()`, `get_bulb()`, `get_fan()`, `get_purifier()`, `get_humidifier()`, `get_air_fryer()` and `get_thermostat()`. For example, `get_outlet()` returns the configuration for the outlet device. These match the `deviceType` only: they ignore `config_modules`, so they can return a different entry than `get_device_config()` for a device whose config module is listed. They use the same prefix fallback. The configuration is a dataclass that contains all of the attributes for that device type. The configuration is used to define the attributes in the device state class.

## Authentication

The two primary authentication attributes are `manager.token` and `manager.account_id`. These are used to authenticate all API calls, in combination with other attributes. The `country_code` and `time_zone` attributes are also used in the majority of calls. `login()` sets the token, account ID and country code from the login response; `set_credentials()` and `load_credentials_from_file()` set them from saved credentials. The `time_zone` comes only from the `VeSync` constructor argument (default `America/New_York`); the library does not change it after login.

## Device Container

Devices are held in the `pyvesync.device_container.DeviceContainer` class in the `manager.devices` attribute. Each `VeSync` manager creates and owns its own `DeviceContainer`. The class inherits from `MutableSet` so it contains unique objects, with the ability to add and remove devices using the `add`, `remove` and `clear` methods. However, these methods only accept device objects. To simplify removing devices, there is the `remove_by_cid(cid: str)` method.

To get devices by device name, use the `get_by_name(name: str)` method. There are two convenience methods, `add_new_devices(device_list_result, manager)` and `remove_stale_devices(device_list_result)`, that accept the device list response model.

The `DeviceContainer` object has a property for each product type that returns a list of devices. For example, `DeviceContainer.outlets` returns a list of all outlets product type devices.

## Custom Exceptions

The custom exceptions inherit from [`VeSyncError`][pyvesync.utils.errors.VeSyncError]. Device methods don't catch the exceptions raised by `async_call_api()`, so they must be handled by the user. `async_call_api()` raises:

- [`VeSyncServerError`][pyvesync.utils.errors.VeSyncServerError] - The API returned a code indicating a server-side error, or the request could not reach the API or timed out. An aiohttp connection error or timeout is raised as `VeSyncServerError`, with the original exception as its cause.
- [`VeSyncRateLimitError`][pyvesync.utils.errors.VeSyncRateLimitError] - The API's rate limit has been exceeded.
- [`VeSyncAPIStatusCodeError`][pyvesync.utils.errors.VeSyncAPIStatusCodeError] - The API returned a non-200 HTTP status code.
- [`VeSyncInvalidCredentialsError`][pyvesync.utils.errors.VeSyncInvalidCredentialsError] - The API rejected the username or password.
- [`VeSyncTwoFactorRequiredError`][pyvesync.utils.errors.VeSyncTwoFactorRequiredError] - Automatic re-login requires a second factor.
- [`VeSyncLoginError`][pyvesync.utils.errors.VeSyncLoginError] - The two-factor challenge ended or was cleared while automatic re-login was paused.
- [`VeSyncTokenError`][pyvesync.utils.errors.VeSyncTokenError] - The API rejected the token. The manager first logs in again and resends the request once with the new token, so this reaches the caller only when the re-login fails, the re-login limit is reached, or the new token is rejected too. If the re-login is rejected because of the username or password, `VeSyncInvalidCredentialsError` is raised instead, and automatic re-login stops until `login()` succeeds.

An `aiohttp.ClientResponseError` is re-raised unchanged. A response with any other error code is returned, not raised: device methods log it, store it in `device.last_response` and return `False`.

[`VeSyncAPIResponseError`][pyvesync.utils.errors.VeSyncAPIResponseError] is raised when `login()`, `send_2fa_email_code()`, `complete_2fa_login()`, `set_device_trust()`, `get_devices()`, or `check_firmware()` receives an invalid API response. `set_device_trust()` also raises it if VeSync rejects the trust request.

Login exceptions:

- [`VeSyncLoginError`][pyvesync.utils.errors.VeSyncLoginError] - The login failed. `login()` returns `True` or raises; it does not return `False`. `VeSyncLoginError.code` holds the original numeric API error code, or `None` if unavailable.
- [`VeSyncInvalidCredentialsError`][pyvesync.utils.errors.VeSyncInvalidCredentialsError] - A subclass of `VeSyncLoginError`, raised when the username or password is incorrect.
- [`VeSyncTwoFactorRequiredError`][pyvesync.utils.errors.VeSyncTwoFactorRequiredError] - A `VeSyncLoginError` raised when login or automatic re-login requires a second factor. Automatic re-login pauses. Complete the challenge on the same manager or call `login()` to start over.
- [`VeSyncTwoFactorError`][pyvesync.utils.errors.VeSyncTwoFactorError] - A `VeSyncLoginError` raised when VeSync rejects a two-factor verification request or challenge token. The `.reason` attribute holds a [`TwoFactorErrorReason`][pyvesync.utils.errors.TwoFactorErrorReason], and `.code` preserves the original API error code.

`update_all_devices()`, which `update()` calls, logs errors for individual devices and continues with the others. If automatic re-login stops, it waits for all device updates to finish before raising the login error. It raises `VeSyncInvalidCredentialsError` for rejected credentials, `VeSyncTwoFactorRequiredError` for a pending challenge, or `VeSyncLoginError` if the challenge ended or was cleared.

See [errors.py](./utils/errors.md) for a complete list of error codes and exceptions.

## VeSync API's

The vesync API is typically one of two different types. Most devices use the Bypass V2 API. The older Bypass V1 API is used by the ESW01, ESW03, ESW15 and outdoor outlets, the wall and dimmer switches, the ESL100 and ESL100CW bulbs and the LV-PUR131S air purifier. Three classes don't use a mixin: the 7A outlet uses its own endpoints, and the Valceno bulb and the CS158-AF air fryer build their own Bypass V2 and Bypass V1 requests.

The `pyvesync.utils.device_mixins` module contains mixins for common device API's and helper methods. This allows for easy reuse of code and keeps the device modules clean(er).

### General Response Structure

The general response structure for API calls is as follows:

```json
{
    "traceId": "TIMESTAMP",
    "code": 0,
    "msg": "request success",
    "module": null,
    "stacktrace": null
}
```

The error code contains information from the API call on whether the request was successful or details on the error. The `code` value is parsed by the library and stored in `device.last_response` attribute.

### Bypass V1

The `BypassV1Mixin` class is used for generally older devices, such as bulbs, switches, outlets and the first air purifier model (LV-PUR131S). The API calls use the `post` method and the base endpoint path `/cloud/v1/deviceManaged/`. The final path segment can either be `bypass` or a specific function, such as `PowerCtl`.

#### Bypass V1 Request Structure

When the final path segment is not `bypass`, e.g. `/cloud/v1/deviceManaged/deviceDetail`, the method key of the API call is the same as the last path segment:

```json
{
    "method": "deviceDetail",
    "acceptLanguage": "en_US",
    "appVersion": "1.0.0",
    "phoneBrand": "Android",
    "phoneOS": "Android 10",
    "accountID": "1234567890",
    "cid": "deviceCID",
    "configModule": "configModule",
    "debugMode": false,
    "traceId": "1234567890",
    "timeZone": "America/New_York",
    "token": "abcdefg1234567",
    "userCountryCode": "+1",
    "uuid": "1234567890",
    "configModel": "configModule",
    "deviceId": "deviceCID"
}
```

There can also be additional keys in the body of the request, such as `"status": "on"`. There are not any nested dictionaries in the request body.

For API calls that have the `bypass` path, the structure is slightly different. The value of the outer `method` key is `bypass` and the request contains the `jsonCmd` key, containing the details of the request:

```json
{
    "method": "bypass",
    "acceptLanguage": "en_US",
    "appVersion": "1.0.0",
    "phoneBrand": "Android",
    "phoneOS": "Android 10",
    "accountID": "1234567890",
    "cid": "deviceCID",
    "configModule": "configModule",
    "debugMode": false,
    "traceId": "1234567890",
    "timeZone": "America/New_York",
    "token": "abcdefg1234567",
    "userCountryCode": "+1",
    "uuid": "1234567890",
    "configModel": "configModule",
    "deviceId": "deviceCID",
    "jsonCmd": {
        "getLightStatus": "get"
    }
}
```

#### Bypass V1 Response Structure

Responses for the Bypass V1 API calls have the following structure with the `result` value containing the response information:

```json
{
    "traceId": "TIMESTAMP",
    "code": 0,
    "msg": "request success",
    "module": null,
    "stacktrace": null,
    "result": {
        "light": {
            "action": "off",
            "brightness": 30,
            "colorTempe": 5
        }
    }
}
```

#### Bypass V1 Device Mixin

The `pyvesync.utils.device_mixins.BypassV1Mixin` class contains boilerplate code for the devices that use the Bypass V1 api. The mixin contains the `call_bypassv1_api` method that builds the request and calls the api. The method accepts the following parameters:

```python
async def call_bypassv1_api(
    self,
    request_model: type[RequestBypassV1],  # Model for the request body
    update_dict: dict | None = None,  # Allows additional keys to be provided in the request body
    method: str = "bypass",  # Method value in request body
    endpoint: str = "bypass",  # Last segment of API path
) -> dict | None: ...
```

The `process_bypassv1_result` function is used to parse the response, check for errors and build the response model from the value of the `result` key. It returns `None` if the response contains an error. The function accepts the following parameters:

```python
def process_bypassv1_result[T_MODEL: DataClassORJSONMixin](
    device: VeSyncBaseDevice,
    logger: Logger,
    method: str,
    resp_dict: dict | None,
    model: type[T_MODEL],  # Response model built from the `result` value
) -> T_MODEL | None: ...
```

This is an example of the implementation:

```python
import logging

from pyvesync.base_devices import VeSyncBulb
from pyvesync.models.bulb_models import (
    RequestESL100Detail,
    ResponseESL100DetailResult,
)
from pyvesync.utils.device_mixins import BypassV1Mixin, process_bypassv1_result

logger = logging.getLogger(__name__)


class VSDevice(BypassV1Mixin, VeSyncBulb):
    """Example device that uses the Bypass V1 API."""

    async def get_details(self) -> None:
        """Get the details of the device."""
        # The method and the last path segment are both `deviceDetail`
        response = await self.call_bypassv1_api(
            RequestESL100Detail,
            method="deviceDetail",
            endpoint="deviceDetail",
        )

        # process_bypassv1_result makes the appropriate logs if there is an error
        result = process_bypassv1_result(
            self, logger, "get_details", response, ResponseESL100DetailResult
        )
```

**NOTE** The `process_bypassv1_result` function is not necessary for API calls that perform an action and return the simple response shown above with the `code` and `msg` keys and no `result` key. Use `Helpers.process_dev_response` to check those responses.

### Bypass V2

The Bypass V2 API is used for newer devices, such as humidifiers. The API calls use the `post` method and the base endpoint path `/cloud/v2/deviceManaged/bypassV2`. The final path segment is always `bypassV2`.

#### Bypass V2 Request Structure

The bypass V2 request structure is very similar between API calls. The outer `method` key is always `bypassV2`. The payload always has the `method`, `data` and `source` keys, and the `source` key always contains the value `APP`. The payload `method` and `data` keys change. Some air fryers also send `subDeviceNo` and `subDeviceType` in the payload, passed with the `payload_update` argument of `call_bypassv2_api()`.

```json
{
    "acceptLanguage": "en",
    "accountID": "ACCOUNTID",
    "appVersion": "VeSync 5.5.60",
    "cid": "deviceCID",
    "configModule": "configModule",
    "debugMode": false,
    "method": "bypassV2",
    "phoneBrand": "SM-A5070",
    "phoneOS": "Android 12",
    "timeZone": "America/New_York",
    "token": "TOKEN",
    "traceId": "1743902977493",
    "userCountryCode": "US",
    "deviceId": "deviceCID",
    "configModel": "configModule",
    "payload": {
        "data": {},
        "method": "getPurifierStatus",
        "source": "APP"
    }
}
```

#### Bypass V2 Response Structure

The response structure has a relatively similar structure for all calls with a nested result dictionary, containing an additional `code` key and often a `device_error_code` key that provide information on errors that are specific to the device. Some devices omit `device_error_code`, so response models should make it optional:

```json
{
    "traceId": "TIMESTAMP",
    "code": 0,
    "msg": "request success",
    "module": null,
    "stacktrace": null,
    "result": {
        "traceId": "TIMESTAMP",
        "code": 0,
        "result": {
            "enabled": true,
            "filter_life": 98,
            "mode": "manual",
            "level": 4,
            "air_quality": 1,
            "air_quality_value": 2,
            "display": true,
            "child_lock": false,
            "configuration": {
                "display": true,
                "display_forever": true,
                "auto_preference": {
                    "type": "efficient",
                    "room_size": 1050
                }
            },
            "extension": {
                "schedule_count": 0,
                "timer_remain": 0
            },
            "device_error_code": 0
        }
    }
}
```

#### Bypass V2 Device Mixin

The `pyvesync.utils.device_mixins.BypassV2Mixin` class contains boilerplate code for the devices that use the Bypass V2 api. The mixin contains the `call_bypassv2_api` method that builds the request and calls the api. The method accepts the following parameters:

```python
async def call_bypassv2_api(
    self,
    payload_method: str,  # Value of method in the payload key
    data: dict | None = None,  # Dictionary to be passed in the payload data key
    method: str = "bypassV2",  # Allows the outer method value to be changed
    endpoint: str = "bypassV2",  # Allows the last segment of API path to be changed
    payload_update: dict | None = None,  # Additional keys to add to the payload
) -> dict | None: ...
```

The `process_bypassv2_result` function is used to parse the response, check for errors and build the response model from the inner `result` value. It returns `None` if the response contains an error. The function accepts the following parameters:

```python
def process_bypassv2_result[T_MODEL: DataClassORJSONMixin](
    device: VeSyncBaseDevice,
    logger: Logger,
    method: str,
    resp_dict: dict | None,
    model: type[T_MODEL],  # Response model built from the inner `result` value
) -> T_MODEL | None: ...
```

This is an example of how it is used:

```python
import logging

from pyvesync.base_devices import VeSyncPurifier
from pyvesync.models.purifier_models import PurifierCoreDetailsResult
from pyvesync.utils.device_mixins import BypassV2Mixin, process_bypassv2_result

logger = logging.getLogger(__name__)


class VSDevice(BypassV2Mixin, VeSyncPurifier):
    """VeSync Purifier device class."""

    async def get_details(self) -> None:
        """Get the details of the device."""
        response = await self.call_bypassv2_api(
            payload_method="getPurifierStatus",
            data={},
        )

        # process_bypassv2_result makes the appropriate logs if there is an error
        result = process_bypassv2_result(
            self, logger, "get_details", response, PurifierCoreDetailsResult
        )
```

**NOTE** The `process_bypassv2_result` function is not necessary for API calls that perform an action and return the simple response shown above with the `code` and `msg` keys and no `result` key. Use `Helpers.process_dev_response` to check those responses.
