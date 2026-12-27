# pyvesync V3.0 Changes

**BREAKING CHANGES** - The release of pyvesync 3.0 comes with many improvements and new features, but as a result there are many breaking changes. The structure has been completely refactored, so please read through the documentation and thoroughly test before deploying.

The goal is to standardize the library across all devices to allow easier and consistent maintainability moving forward. The original library was created 8 years ago for supporting only a few outlets, it was not designed for supporting 20+ different devices.

Some of the changes are:

- Asynchronous network requests with aiohttp
- Strong typing of all network requests and responses.
- New `product_type` nomenclature to map with API.
- Base classes for all product types for easier `isinstance` checks.
- Standardized the API for all device to follow a common naming convention.
- Custom exceptions and error (code) handling for API responses.
- `last_response` attribute on device instances to hold information on the last API response.
- [`DeviceContainer`][pyvesync.device_container.DeviceContainer] object holds all devices in a mutable set structure with additional convenience methods and properties for managing devices. This is located in the `VeSync.devices` attribute.
- Custom exceptions for better error handling - [`VeSyncError`][pyvesync.utils.errors.VeSyncError], [`VeSyncAPIResponseError`][pyvesync.utils.errors.VeSyncAPIResponseError], [`VeSyncLoginError`][pyvesync.utils.errors.VeSyncLoginError], [`VeSyncRateLimitError`][pyvesync.utils.errors.VeSyncRateLimitError]
- Device state has been separated from the device object and is now managed by the device specific subclasses of [`DeviceState`][pyvesync.base_devices.vesyncbasedevice.DeviceState]. The state object is located in the `state` attribute of the device object.
- [`const`][pyvesync.const] module to hold all library constants.
- [`device_map`][pyvesync.device_map] module holds all device type mappings and configuration.
- Support for the US and EU API regions. The region is chosen from the account's country code, and login switches to the account's region if the API reports that it is in the other one.

If you submit a PR please ensure that it follows all conventions outlined in [CONTRIBUTING](./development/contributing.md).

## Contents

- [Asynchronous operation](#asynchronous-operation)
- [VeSync Class Signature](#vesync-class-signature)
- [Product Types](#product-types)
- [Custom Exceptions](#custom-exceptions)
- [Device Last Response Information](#device-last-response-information)
- [Input Validation](#input-validation)
- [Strong Typing with Mashumaro](#strong-typing-with-mashumaro)
    - [Making API Calls](#making-api-calls)
- [Device Container](#device-container)
- [Device Base Classes](#device-base-classes)
- [Device Configuration with device_map module](#device-configuration-with-device_map-module)
- [Constants](#constants)

## Asynchronous operation

Library is now asynchronous, using aiohttp as a replacement for requests. The `pyvesync.VeSync` class is an asynchronous context manager. A `aiohttp.ClientSession` can be passed or created internally.

```python
import asyncio
from pyvesync.vesync import VeSync

async def main():
    async with VeSync("user", "password", country_code="US") as manager:
        await manager.login()  # Returns True, or raises an exception if the login fails
        await manager.get_devices() # Instantiates supported devices in device list
        await manager.update() # Updates the state of all devices

        for outlet in manager.devices.outlets:
            # The outlet object contain all action methods and static device attributes
            await outlet.update()
            await outlet.turn_off()
            outlet.display() # Print static device information, name, type, CID, etc.

            # State of object held in `device.state` attribute
            print(outlet.state)
            state_json = outlet.state.to_json() # Returns JSON string of device state
            state_bytes = outlet.state.to_jsonb() # Returns bytes of device state

            # to view the response information of the last API call
            print(outlet.last_response)
            # Prints a ResponseInfo object containing error code,
            # and other response information


if __name__ == "__main__":
    asyncio.run(main())
```

Or pass in your own session. The library does not close a session that is passed in, so create it with `async with`:

```python
import asyncio
import aiohttp
from pyvesync.vesync import VeSync

async def main():
    async with aiohttp.ClientSession() as session:
        async with VeSync("user", "password", session=session) as manager:
            await manager.login()
            await manager.update()


if __name__ == "__main__":
    asyncio.run(main())
```

If using `async with` is not ideal, the `__aenter__()` and `__aexit__()` methods need to be called manually:

```python
manager = VeSync("user", "password")

await manager.__aenter__()

...

await manager.__aexit__(None, None, None)
```

pyvesync will close the `ClientSession` that was created by the library on `__aexit__`. If a session is passed in as an argument, the library does not close it. If a session is passed in and not closed, aiohttp will generate an error on exit:

```text
2025-02-16 14:41:07 - ERROR - asyncio - Unclosed client session
2025-02-16 14:41:07 - ERROR - asyncio - Unclosed connector
```

## VeSync Class Signature

The VeSync signature is:

```python
VeSync(
    username: str,
    password: str,
    country_code: str = DEFAULT_REGION,  # "US"
    session: ClientSession | None = None,
    time_zone: str = DEFAULT_TZ,  # "America/New_York"
    redact: bool = True,
    )
```

The VeSync class no longer accepts `debug` as a constructor parameter. Instead, set the level of the `pyvesync` logger, and configure a logging handler so the records are printed. `manager.debug` is a read-only property that reports whether debug logging was on at the last API call; the library checks the logger level before each request:

```python

import logging
vs_logger = logging.getLogger("pyvesync")
vs_logger.setLevel(logging.DEBUG)
logging.basicConfig()  # Send log records to the console
```

## Product Types

There is a new nomenclature for product types that defines the device class. The
`device.product_type` attribute defines the product type, which comes from the library's [`device_map`][pyvesync.device_map]. The product type is used to determine the device class and module. The currently supported product types are:

1. `outlet` - Outlet devices
2. `switch` - Wall switches
3. `fan` - Fans (not air purifiers or humidifiers)
4. `purifier` - Air purifiers (not humidifiers)
5. `humidifier` - Humidifiers (not air purifiers)
6. `bulb` - Light bulbs (not dimmers or switches)
7. `air fryer` - Air fryers
8. `thermostat` - Thermostats

See [Supported Devices](./supported_devices.md) for a complete list of supported devices and models.

## Custom Exceptions

Most exceptions are raised to the user and must be handled by the user. The custom exceptions inherit from `pyvesync.utils.errors.VeSyncError`.

Connection errors and timeouts are raised as [VeSyncServerError][pyvesync.utils.errors.VeSyncServerError], with the aiohttp exception chained as its cause. An `aiohttp.ClientResponseError` is re-raised unchanged.

Custom Exceptions that any API call can raise:

- [VeSyncServerError][pyvesync.utils.errors.VeSyncServerError] - The API returned a code indicating there is a server-side error, or the request could not reach the API or timed out.
- [VeSyncRateLimitError][pyvesync.utils.errors.VeSyncRateLimitError] - The API's rate limit has been exceeded.
- [VeSyncAPIStatusCodeError][pyvesync.utils.errors.VeSyncAPIStatusCodeError] - The API returned a non-200 status code.
- [VeSyncTokenError][pyvesync.utils.errors.VeSyncTokenError] - The API rejected the token. The library first logs in again with the username and password and repeats the call once. The error is raised only if that login fails, the re-login limit has been reached, or the API rejects the new token too. See [Authentication](./authentication.md).
- [VeSyncInvalidCredentialsError][pyvesync.utils.errors.VeSyncInvalidCredentialsError] - The API rejected the username or password.
- [VeSyncTwoFactorRequiredError][pyvesync.utils.errors.VeSyncTwoFactorRequiredError] - Automatic re-login requires a second factor.
- [VeSyncLoginError][pyvesync.utils.errors.VeSyncLoginError] - The two-factor challenge ended or was cleared while automatic re-login was paused.

`login()` returns `True` or raises an exception. The following exceptions can occur during login or two-factor authentication.

- [VeSyncLoginError][pyvesync.utils.errors.VeSyncLoginError] - The login failed. Unexpected errors during login are also raised as `VeSyncLoginError`. `send_2fa_email_code()` and `complete_2fa_login()` propagate `VeSyncRateLimitError` and `VeSyncAPIStatusCodeError` directly. `VeSyncLoginError.code` holds the original numeric API error code, or `None` if unavailable.
- [VeSyncInvalidCredentialsError][pyvesync.utils.errors.VeSyncInvalidCredentialsError] - A `VeSyncLoginError` raised when the username or password is incorrect. During an automatic re-login it also stops further re-logins until `login()` succeeds.
- [VeSyncTwoFactorRequiredError][pyvesync.utils.errors.VeSyncTwoFactorRequiredError] - A `VeSyncLoginError` raised when login or automatic re-login requires a second factor. Automatic re-login pauses. Complete the challenge on the same manager or call `login()` to start over.
- [VeSyncTwoFactorError][pyvesync.utils.errors.VeSyncTwoFactorError] - A `VeSyncLoginError` raised when VeSync rejects a two-factor verification request or challenge token. The `.reason` attribute holds a [`TwoFactorErrorReason`][pyvesync.utils.errors.TwoFactorErrorReason], and `.code` preserves the original API error code.
- [VeSyncServerError][pyvesync.utils.errors.VeSyncServerError] - The API returned a server error, or could not be reached. `login()` also raises it for a non-200 status code or a rate limit.
- [VeSyncAPIResponseError][pyvesync.utils.errors.VeSyncAPIResponseError] - Raised when `login()`, `send_2fa_email_code()`, `complete_2fa_login()`, `set_device_trust()`, `get_devices()`, or `check_firmware()` receives an invalid API response. `set_device_trust()` also raises it if VeSync rejects the trust request.

Where errors are handled by the library:

- `update_all_devices()`, which `update()` calls, logs errors for individual devices and continues with the others. If automatic re-login stops, it waits for all device updates to finish before raising the login error. It raises `VeSyncInvalidCredentialsError` for rejected credentials, `VeSyncTwoFactorRequiredError` for a pending challenge, or `VeSyncLoginError` if the challenge ended or was cleared.
- Device methods return `False` when the API returns an error code for the device, and store the response information in `device.last_response`. The exceptions above are still raised.

See [errors](./development/utils/errors.md) documentation for a complete list of error codes and exceptions.

## Device Last Response Information

If no exception is raised by the API, the response code and message of the last API call is stored in the `device.last_response` attribute. This is a [`ResponseInfo`][pyvesync.utils.errors.ResponseInfo] object that contains the following attributes:

```python
ResponseInfo(
    name="SUCCESS",
    error_type=ErrorTypes.SUCCESS,
    message="Success",
    critical_error=False,
    operational_error=False,
    device_online=True,
    code=0,
    response_data={...},  # The API response
)
```

The ResponseInfo object is populated from the API response and source code.

## Input Validation

When values that are required to be in a range are input, such as RGB/HSV colors, fan levels, etc. the library will no longer automatically adjust values outside of that range. The function performing the operation will just return False, with a debug message in the log. This is to minimize complexity and utility of the underlying code. If an invalid input is provided, the library should not assume to correct it.

For example, setting bulb RGB color:

**OLD OPERATION** - Entering values outside the accepted range were corrected to the nearest extreme and the operation is performed.

```python
set_rgb = await bulb.set_rgb(300,0,-50)
assert set_rgb == True # Bulb was set to the min/max RGB 255,0,0
```

**NEW OPERATION** - invalid values return false and operation is not performed.

```python
set_rgb = await bulb.set_rgb(300,0,-50)
assert set_rgb == False
```

All methods that set RGB/HSV color now require all three inputs, red/green/blue or hue/saturation/value. I do not see the use in updating `red`, `green` or `blue`/`hue`, `saturation` or `value` individually. If you have a strong need for this, please open an issue with a detailed use case.

## Strong Typing with Mashumaro

All API requests and responses must be deserialized with a mashumaro dataclass. The dataclass is used to validate the response and ensure that the data is in the expected format. Requests are also serialized with a dataclass model to ensure that there are no breaking changes when changes are made to the library.

The data models are located in the `models` folder in separate models. The [`base_models`][pyvesync.models.base_models] module contains a dataclass holding the default values that do not change between library changes. The `base_models` module is imported into all other models to ensure that the default values stay consistent. The `base_models` module also contains base models that can be inherited for easy configuration and common fields.

```python
@dataclass
class ResponseBaseModel(DataClassORJSONMixin):
    """Base response model for API responses."""

    class Config(BaseConfig):
        """orjson config for dataclasses."""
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

Models for each device should be kept in the `pyvesync/models` folder with the appropriate device name:

- [`bypass_models`][pyvesync.models.bypass_models] - See [`Development`](./development/index.md) for more information on bypass devices.
- [`bulb_models`][pyvesync.models.bulb_models]
- [`humidifier_models`][pyvesync.models.humidifier_models]
- [`purifier_models`][pyvesync.models.purifier_models]
- [`outlet_models`][pyvesync.models.outlet_models]
- [`switch_models`][pyvesync.models.switch_models]
- [`fan_models`][pyvesync.models.fan_models]
- [`fryer_models`][pyvesync.models.fryer_models]
- [`thermostat_models`][pyvesync.models.thermostat_models]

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
import orjson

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

# Response will already be in bytes, so this is unnecessary
response_bytes = orjson.dumps(api_response, option=orjson.OPT_NON_STR_KEYS)

response_model = ResponseESL100CWDetail.from_json(response_bytes)

result = response_model.result
light_model = result.light
print(light_model.action)  # prints: on
print(light_model.brightness)  # prints: 5
print(light_model.colorTempe)  # prints: 0
```

### Making API Calls

The helper function `pyvesync.utils.helpers.Helpers.get_class_attributes` is used to fill the values of the API calls by looking up class attributes, such as `token` in the `VeSync` instance and `cid` in the device instance. It accepts a tuple of keys and pulls the values of each key as they are found in the passed object:

```python
from pyvesync.utils.helpers import Helpers

keys = ('token', 'accountId', 'cid', 'timeZone', 'countryCode')
manager_dict = Helpers.get_class_attributes(manager, keys)
# request_dict = {"token": "AUTH_TOKEN", "accountId": "ACCOUNT_ID"}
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

## Device Container

Devices are held in the [DeviceContainer][pyvesync.device_container.DeviceContainer] class in the `manager.devices` attribute. Each `VeSync` manager creates and owns its own `DeviceContainer` instance. The class inherits from `MutableSet` so it contains unique objects, with the ability to add and remove devices using the `add`, `remove` and `clear` methods. However, these methods only accept device objects. To simplify removing devices, there is the `remove_by_cid(cid: str)` method.

To get devices by device name, use the `get_by_name(name: str)` method. There are two convenience methods `add_new_devices` and `remove_stale_devices` that accept the device list response model.

The `DeviceContainer` object has a property for each product type that returns a list of devices. For example, `DeviceContainer.outlets` returns a list of all outlets product type devices.

See [DeviceContainer](./development/device_container.md) for more information on the device container.

```python
import asyncio
from pyvesync import VeSync

async def main():
    async with VeSync("user", "password") as manager:
        assert len(manager.devices) == 0 # No devices yet
        await manager.login()

        await manager.get_devices() # Pulls in devices
        assert len(manager.devices) > 0 # Devices are now in the container

        for device in manager.devices:
            print(device) # Prints all devices in the container

        await manager.update()  # Pull state into devices

        # also holds the product types as properties

        outlets = manager.devices.outlets  # list of VeSyncOutlet objects
        switches = manager.devices.switches # list of VeSyncSwitch objects
        fans = manager.devices.fans  # list of VeSyncFanBase objects
        bulbs = manager.devices.bulbs  # list of VeSyncBulb objects
        humidifiers = manager.devices.humidifiers # list of VeSyncHumidifier objects
        air_purifiers = manager.devices.air_purifiers # list of VeSyncPurifier objects


if __name__ == '__main__':
    asyncio.run(main())
```

## Device Base Classes

The device classes are now all inherited from their own product type specific base class. All base classes still inherit from [`vesyncbasedevice`][pyvesync.base_devices.vesyncbasedevice.VeSyncBaseDevice]. The base class provides the common functionality for all devices and the device classes provide the specific functionality for each device. The `pyvesync.base_devices` module contains the base classes for all devices in their respective modules by product type. The base state class is [`DeviceState`][pyvesync.base_devices.vesyncbasedevice.DeviceState]. Both `VeSyncBaseDevice` and `DeviceState` are inherited by device and their state classes.

The base module should hold all properties and methods that are common to all devices. The base module also contains the base devices state class. The base device state class holds all state attributes for all underlying devices.

## Device Configuration with device_map module

All features and configuration options for devices are held in the `pyvesync.device_map` module. Older versions of pyvesync held the device configuration in each device module, all of these have moved to the `device_map` module. Each product type has a dataclass structure that is used to define all of the configuration options for each type. The `device_map.get_device_config(device_type: str, config_module: str | None = None)` method looks up the configuration dataclass instance: first by the `configModule` value, for entries that list it in `config_modules`, then by the `deviceType` value in the device list response.

## Constants

All constants should be located in the [const][pyvesync.const] module, including default values. There should not be any constants defined in the code. Use `enum.StrEnum` or `enum.IntEnum` for Enum values.

All device modes and feature names are defined in this module.

`IntEnum` and `StrEnum` are preferred for device status and state because boolean only allows for two states. There is no way to tell if the state is not yet known or unsupported.

The `IntFlag` and `StrFlag` classes are used to define attributes in the state class that may not be supported by all devices.

```python
class IntFlag(IntEnum):
    """Integer flag to indicate if a device is not supported.

    This is used by data models as a default value for feature attributes
    that are not supported by all devices.

    The default value is -999.
    """
    NOT_SUPPORTED = -999

    def __str__(self) -> str:
        """Return string representation of IntFlag."""
        return str(self.name)


class StrFlag(StrEnum):
    """String flag to indicate if a device is not supported.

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
