# pyvesync Library

[![PyPI version](https://img.shields.io/pypi/v/pyvesync.svg)](https://pypi.org/project/pyvesync/) [![Open Source? Yes!](https://badgen.net/badge/Open%20Source%20%3F/Yes%21/blue?icon=github)](https://github.com/webdjoe/pyvesync) [![PyPI license](https://img.shields.io/pypi/l/pyvesync.svg)](https://github.com/webdjoe/pyvesync/blob/master/LICENSE) <!-- omit in toc -->

pyvesync is an asynchronous python library that interacts with devices that are connected to the VeSync app. The library can pull state details and perform actions to devices once they are set up in the app. This is not a local connection, the pyvesync library connects to the VeSync cloud API, which reads and sends commands to the device, so internet access is required for both the device and library. There is no current method to control locally.

## Contents

- [Installation](#installation)
- [Quick Start](#quick-start)
- [How the Library Works](#how-the-library-works)
    - [Product Types](#product-types)
- [Supported Devices](#supported-devices)
- [General Usage](#general-usage)
    - [VeSync Manager](#vesync-manager)
    - [Getting Devices](#getting-devices)
    - [Debugging and Getting Help](#debugging-and-getting-help)
    - [Logging to a File](#logging-to-a-file)
    - [Authentication](#authentication)
- [Device Usage](#device-usage)
    - [Device State](#device-state)
    - [Timers](#timers)
- [Serializing/Deserializing devices and state](#serializingdeserializing-devices-and-state)
- [Custom Exceptions](#custom-exceptions)
- [Upgrading from pyvesync 2](#upgrading-from-pyvesync-2)
- [Questions or Help?](#questions-or-help)
    - [New Devices](#new-devices)
- [Development](#development)

## Installation

pyvesync requires Python 3.12 or later. Install the latest release from PyPI:

```bash
pip install pyvesync
```

See [Installing](./usage.md#installing) to install from source, from a branch or from a pull request, on Linux and Windows.

## Quick Start

```python
import asyncio
from pyvesync import VeSync


async def main():
    async with VeSync(username="EMAIL", password="PASSWORD") as manager:
        # Returns True, or raises an exception if the login fails
        await manager.login()
        # Fetches the device list and updates the state of every device
        await manager.update()

        # manager.devices holds every device
        for device in manager.devices:
            print(device)  # Device name and type
            print(device.state)  # Device state

        # Each product type also has its own list
        for outlet in manager.devices.outlets:
            await outlet.turn_on()
            print(outlet.is_on, outlet.state.device_status)


if __name__ == "__main__":
    asyncio.run(main())
```

See the [Usage](./usage.md) documentation for a quick start guide on how to use the library, and the [device pages](./devices/index.md) for the methods and state attributes of each product type.

## How the Library Works

1. **The manager.** The [`VeSync`][pyvesync.vesync.VeSync] object is the primary class that is referred to as the `manager` because it provides all the methods and properties to control the library. This should be the only class that is directly instantiated. It is an asynchronous context manager: it closes the `aiohttp.ClientSession` it created on exit. If you pass in your own `session`, the library does not close it. See [Asynchronous operation](./pyvesync3.md#asynchronous-operation).
2. **Logging in.** `login()` uses the username and password to get a token. It returns `True` or raises an exception. The token can be saved and loaded on the next run instead of logging in. If the API rejects the token, the library logs in again and repeats the call once. See [Authentication](./authentication.md).
3. **Getting devices.** `update()` fetches the device list, creates an object for each supported device, removes the devices that are no longer in the list, and then updates the state of every device. The library does not poll: call `manager.update()` or `device.update()` when you want the current state. See [Getting Devices](#getting-devices).
4. **The device container.** `manager.devices` is a [`DeviceContainer`][pyvesync.device_container.DeviceContainer], which acts as a set of every device. It has a property for each [product type](#product-types) that returns a list of those devices, and `get_by_name()` to look a device up by name. See [DeviceContainer](./development/device_container.md).
5. **Devices.** A device object holds the static details of the device (`device_name`, `device_type`, `product_type`, `cid`, `features`) and the methods that control it. Every device of a product type derives from the same base class, which declares the public methods and properties of that product type. A `supports_<feature>` property, such as `purifier.supports_buzzer`, tells you whether a model has a feature. See [Device Usage](#device-usage) and the [device pages](./devices/index.md).
6. **State.** The state of a device is held in `device.state`, a separate object that is updated when the device is updated. Each product type has its own subclass of [`DeviceState`][pyvesync.base_devices.vesyncbasedevice.DeviceState], which holds the attributes of every device of that type, so some attributes may not be supported by a given device. See [Device State](#device-state).
7. **Commands.** The methods that send a command, such as `turn_on()` or `set_brightness()`, are coroutines that return `True` on success. They return `False` when the API returns an error code for the device, and store the response information in `device.last_response`, a [`ResponseInfo`][pyvesync.utils.errors.ResponseInfo] object.
8. **Errors.** Errors that are not specific to a device, such as a failed login, a connection or server error, or a rate limit, are raised as exceptions that inherit from [`VeSyncError`][pyvesync.utils.errors.VeSyncError]. See [Custom Exceptions](#custom-exceptions).

### Product Types

`device.product_type` holds the product type, which comes from the library's [`device_map`][pyvesync.device_map]. It decides the device's base class and the `manager.devices` property that lists it.

| Product type | `manager.devices` property | Base class | Documentation |
| ------------ | -------------------------- | ---------- | ------------- |
| `outlet` | `outlets` | [`VeSyncOutlet`][pyvesync.base_devices.outlet_base.VeSyncOutlet] | [Outlets](./devices/outlets.md) |
| `switch` | `switches` | [`VeSyncSwitch`][pyvesync.base_devices.switch_base.VeSyncSwitch] | [Switches](./devices/switches.md) |
| `bulb` | `bulbs` | [`VeSyncBulb`][pyvesync.base_devices.bulb_base.VeSyncBulb] | [Bulbs](./devices/bulbs.md) |
| `fan` | `fans` | [`VeSyncFanBase`][pyvesync.base_devices.fan_base.VeSyncFanBase] | [Fans](./devices/fans.md) |
| `purifier` | `air_purifiers` | [`VeSyncPurifier`][pyvesync.base_devices.purifier_base.VeSyncPurifier] | [Purifiers](./devices/air_purifiers.md) |
| `humidifier` | `humidifiers` | [`VeSyncHumidifier`][pyvesync.base_devices.humidifier_base.VeSyncHumidifier] | [Humidifiers](./devices/humidifiers.md) |
| `air fryer` | `air_fryers` | [`VeSyncFryer`][pyvesync.base_devices.fryer_base.VeSyncFryer] | [Air Fryers](./devices/kitchen.md) |
| `thermostat` | `thermostats` | [`VeSyncThermostat`][pyvesync.base_devices.thermostat_base.VeSyncThermostat] | [Thermostats](./devices/thermostats.md) |

Air fryers and thermostats have no `turn_on()`, `turn_off()` or `toggle_switch()`. Wall dimmers are switches, not bulbs.

## Supported Devices

See [Supported Devices](supported_devices.md) for a complete list of supported devices and models, with the device class and the features of each model.

## General Usage

### VeSync Manager

The `VeSync` class has the following parameters, `username` and `password` are mandatory:

```python
import asyncio
from pyvesync import VeSync

# To enable debug logging:
import logging
vs_logger = logging.getLogger("pyvesync")
vs_logger.setLevel(logging.DEBUG)
logging.basicConfig()  # Send log records to the console

async def main():
    async with VeSync(
        username="user",
        password="password",
        country_code="US",  # Optional - country Code to select correct server
        # session=session,  # Optional - an aiohttp.ClientSession that you close
        time_zone="America/New_York",  # Optional - Timezone, defaults to America/New_York
        redact=True  # Optional - Redact sensitive information from logs
        ) as manager:

        # VeSync object is now instantiated
        # login() returns True, or raises an exception if the login fails
        await manager.login()
        # Redaction can also be changed after instantiation
        manager.redact = True

        # Get devices
        await manager.get_devices()
        # Device objects are now instantiated, but do not have state
        await manager.update() # Pulls in state and updates all devices

        # Or iterate through devices and update individually
        for device in manager.devices:
            await device.update()

        # Or update a product type of devices:
        for outlet in manager.devices.outlets:
            await outlet.update()

if __name__ == "__main__":
    asyncio.run(main())

```

To reuse the token and account ID between runs instead of logging in every time, see [Authentication](#authentication).

### Getting Devices

Once logged in, the next call should be to the `update()` method which:

- calls the `get_devices()` method to retrieve the list of devices from the server
- Removes stale devices that are not present in the new API call
- Adds new devices to the device list attributes
- Instantiates all new device classes
- Updates all devices via the device instance `device.update()` method

```python
# Get/Update Devices from server - populate device lists
await manager.update()

# Device instances are now located in the devices attribute:

devices = manager.devices  # Mutable set-like class

# The entire container can be iterated over:
for device in manager.devices:
    print(device)


# Or iterate over specific device types:
for outlet in manager.devices.outlets:
    print(outlet)
```

Updating all devices without pulling a device list:

```python
await manager.update_all_devices()
```

The devices attribute is a [`DeviceContainer`][pyvesync.device_container.DeviceContainer] object that holds all devices in a mutable set-like structure. Each product type is a read-only property of the `devices` attribute that returns a list of device instances, as listed under [Product Types](#product-types). To get a device by its name, use `get_by_name()`:

```python
device = manager.devices.get_by_name("My Device")  # None if there is no device with that name
```

### Debugging and Getting Help

The library has built-in debug logging that can be enabled by setting the log level of the `pyvesync` logger to `DEBUG`. Every API call is then logged with its full request and response headers and bodies. Sensitive values are redacted while `redact` is on (the default). Python drops the records unless a logging handler is configured, so call `logging.basicConfig()` to print them to the console, or log to a file as shown below.

```python
import logging
from pyvesync import VeSync
# To enable debug logging:

vs_logger = logging.getLogger("pyvesync")
vs_logger.setLevel(logging.DEBUG)
logging.basicConfig()  # Send log records to the console

async def main():
    async with VeSync(username="EMAIL", password="PASSWORD") as manager:
        await manager.login()
        await manager.update()
```

### Logging to a File

Since debug logging can output a lot of information, there is a helper function to log to a file. This will automatically set the logging level to `DEBUG` and log all API calls and responses to the specified file. It also prints the log to stdout by default; pass `stdout=False` to log only to the file.

```python
from pyvesync import VeSync

async def main():
    async with VeSync(username="EMAIL", password="PASSWORD") as manager:
        # Sets the pyvesync logger to DEBUG and logs to the file.
        # Can be an absolute path or relative to the current working directory
        manager.log_to_file("debug.log", stdout=True)  # stdout=False to skip the console

        await manager.login()
        await manager.get_devices()
```

`manager.debug` is a read-only property that reports whether debug logging was on at the last API call. The library checks the logger level before each request.

See [Logging](./development/utils/logging.md) for what is redacted, and [Diagnostic Information to Include](./development/contributing.md#diagnostic-information-to-include) for what to attach to an issue.

### Authentication

The `VeSync` object requires username and password to be instantiated, but once logged in the token and account_id can be stored and reused to prevent logging in every time. The `VeSync.auth` attribute holds the authentication logic and credentials with the `pyvesync.auth.VeSyncAuth` class. Username and password are required because the token can expire after a period of time. See the [Authentication](./authentication.md) and [VeSync](./development/vesync_api.md) documentation for more details.

```python
from pyvesync import VeSync
from pyvesync.utils.errors import VeSyncLoginError, VeSyncServerError


async def main():
    async with VeSync(username="EMAIL", password="PASSWORD") as manager:
        # login() returns True or raises an exception
        try:
            await manager.login()  # Login with username and password
        except VeSyncLoginError as exc:  # Includes VeSyncInvalidCredentialsError
            print(f"Login failed: {exc}")
            return
        except VeSyncServerError as exc:  # Server error, or the API was unreachable
            print(f"VeSync API error: {exc}")
            return

        # Save credentials to file
        await manager.save_credentials("/path/to/token_file")
        # With None, the credentials are saved to the file they were loaded
        # from, or to .vesync_auth in the current working directory

        # Load credentials from file
        await manager.load_credentials_from_file("/path/to/token_file")
        # Calling with no argument will load the .vesync_auth file from the current working directory and then the user's home directory.

        # Or set credentials directly
        creds = {
            "token": "your_token",
            "account_id": "your_account_id",
            "country_code": "US",  # Account country, ISO 3166 Alpha-2
            "region": "US",  # API region, "US" or "EU" (uppercase)
        }
        manager.set_credentials(**creds)

        # Output credentials as JSON string
        manager.output_credentials_json()
        # or as a dictionary
        manager.output_credentials_dict()

        # No login needed if token is valid
        # await manager.login()
```

## Device Usage

Devices and their attributes and methods can be accessed via the device lists in the manager instance.

One device is simple to access, an outlet for example:

```python
for outlet in manager.devices.outlets:
    print(outlet)
    print(outlet.device_name)
    print(outlet.device_type)
    print(outlet.sub_device_no)
    print(outlet.state)
```

Method names follow one pattern on every device: `turn_on()` and `turn_off()` for power, `toggle_<feature>()` and `turn_on_<feature>()` / `turn_off_<feature>()` for on/off features, `set_<attribute>(value)` for other settings, and `get_<data>()` to fetch data from the API. See [Naming conventions](./development/index.md#naming-conventions).

The last response information is stored in the `last_response` attribute of the device and returns the [`ResponseInfo`][pyvesync.utils.errors.ResponseInfo] object.

```python
# Get the last response information
print(outlet.last_response)
ResponseInfo(
    name="SUCCESS",
    error_type=ErrorTypes.SUCCESS,  # StrEnum from ErrorTypes class
    message="Success",
    critical_error=False,
    operational_error=False,
    device_online=True,
    code=0,
    response_data={...},  # The API response
)
```

### Device State

All device state information is stored in a separate object in the `device.state` attribute. Each device has its own state class that inherits from the `pyvesync.base_devices.vesyncbasedevice.DeviceState` class. The state object is updated when the device is updated, so it will always be the most recent state of the device. Each product type has its own state class that hold all available attribute for every device type supported for that product type. For example, purifiers have the `PurifierState` class, which holds all attributes, some of which may not be supported by all devices.

```python
print(outlet.state.device_status)
DeviceStatus.ON  # StrEnum representing the "on" state

print(outlet.state.connection_status)
ConnectionStatus.ONLINE  # StrEnum representing the "online" state

print(outlet.state.voltage)
120.0  # Voltage of the device

```

For a full listing of available device attributes and methods, see the individual device documentation:

1. [Outlets](./devices/outlets.md)
2. [Bulbs](./devices/bulbs.md)
3. [Switches](./devices/switches.md)
4. [Purifiers](./devices/air_purifiers.md)
5. [Humidifiers](./devices/humidifiers.md)
6. [Fans](./devices/fans.md)
7. [Air Fryers](./devices/kitchen.md)
8. [Thermostats](./devices/thermostats.md)

The attributes and methods that every device has are listed in [VeSyncDevice Base](./development/vesync_device_base.md).

### Timers

Devices with a countdown timer have `set_timer()`, `get_timer()` and `clear_timer()`. The timer is held in `device.state.timer`, which is `None` when no timer is known. See [Timers](./usage.md#timers) for an example, and the [Timers](./development/timers.md) page for how each device family handles timers.

## Serializing/Deserializing devices and state

All devices have the `to_json()` and `to_jsonb()` methods which will serialize the device and state to a JSON string or binary json string. The output is not redacted unless the method is called with `redact=True`, which replaces the device `cid` and `device_name` with `##_REDACTED_##`.

```python

device = manager.devices.outlets[0]
print(device.to_json(state=True, indent=True))  # JSON string
# Setting `state=False` will only serialize the attributes in the device class and not the state class

print(device.to_jsonb(state=True))  # Binary JSON string

# State classes also have the `to_json()` and `to_jsonb()` methods but this does not include any device information, such as device_name, device_type, etc.
print(device.state.to_json(indent=True))  # JSON string
```

Devices and state objects can also output to a dictionary using the `to_dict()` method. State objects can also output a tuple of `(name, value)` pairs with `as_tuple()`. This is useful for logging or debugging.

```python
device = manager.devices.outlets[0]
dev_dict = device.to_dict(state=True)  # Dictionary of device and state attributes
dev_dict["device_name"]  # Get the device name from the dictionary
dev_dict["device_status"] # Returns device status as a StrEnum
```

## Custom Exceptions

Most exceptions are raised to the user and must be handled by the user. The custom exceptions inherit from [`VeSyncError`][pyvesync.utils.errors.VeSyncError]:

- [`VeSyncLoginError`][pyvesync.utils.errors.VeSyncLoginError] - The login failed. Unexpected errors during login are also raised as `VeSyncLoginError`. `login()` returns `True` or raises. `VeSyncLoginError.code` holds the original numeric API error code, or `None` if unavailable.
- [`VeSyncInvalidCredentialsError`][pyvesync.utils.errors.VeSyncInvalidCredentialsError] - A `VeSyncLoginError` raised when the username or password is incorrect. During an automatic re-login it also stops further re-logins until `login()` succeeds.
- [`VeSyncTwoFactorRequiredError`][pyvesync.utils.errors.VeSyncTwoFactorRequiredError] - A `VeSyncLoginError` raised when login or automatic re-login requires a second factor. Automatic re-login pauses. Complete the challenge on the same manager or call `login()` to start over.
- [`VeSyncTwoFactorError`][pyvesync.utils.errors.VeSyncTwoFactorError] - A `VeSyncLoginError` raised when VeSync rejects a two-factor verification request or challenge token. The `.reason` attribute holds a [`TwoFactorErrorReason`][pyvesync.utils.errors.TwoFactorErrorReason], and `.code` preserves the original API error code.
- [`VeSyncTokenError`][pyvesync.utils.errors.VeSyncTokenError] - The API rejected the token. The library first logs in again with the username and password and repeats the call once. The error is raised only if that login fails, the re-login limit has been reached, or the API rejects the new token too. See [Authentication](./authentication.md).
- [`VeSyncServerError`][pyvesync.utils.errors.VeSyncServerError] - The API returned a code indicating there is a server-side error, or the request could not reach the API or timed out. During login, a rate limit or a non-200 status code is also raised as `VeSyncServerError`.
- [`VeSyncRateLimitError`][pyvesync.utils.errors.VeSyncRateLimitError] - The API's rate limit has been exceeded.
- [`VeSyncAPIStatusCodeError`][pyvesync.utils.errors.VeSyncAPIStatusCodeError] - The API returned a non-200 status code.
- [`VeSyncAPIResponseError`][pyvesync.utils.errors.VeSyncAPIResponseError] - Raised when `login()`, `send_2fa_email_code()`, `complete_2fa_login()`, `set_device_trust()`, `get_devices()`, or `check_firmware()` receives an invalid API response. `set_device_trust()` also raises it if VeSync rejects the trust request.

Connection errors and timeouts are raised as [`VeSyncServerError`][pyvesync.utils.errors.VeSyncServerError], with the aiohttp exception chained as its cause. An `aiohttp.ClientResponseError` is re-raised unchanged.

Where errors are handled by the library:

- `update_all_devices()`, which `update()` calls, logs errors for individual devices and continues with the others. If automatic re-login stops, it waits for all device updates to finish before raising the login error. It raises `VeSyncInvalidCredentialsError` for rejected credentials, `VeSyncTwoFactorRequiredError` for a pending challenge, or `VeSyncLoginError` if the challenge ended or was cleared.
- Device methods return `False` when the API returns an error code for the device, and store the response information in `device.last_response`. The exceptions above are still raised.

See [Custom Exceptions](./development/index.md#custom-exceptions) in the development documentation for where each exception is raised, and the [errors](./development/utils/errors.md) documentation for a complete list of error codes and exceptions.

## Upgrading from pyvesync 2

pyvesync 3.0 restructured the whole library to standardize it across all devices, so code written for pyvesync 2 must be updated. The changes that affect existing code are:

- Asynchronous API calls through aiohttp. `VeSync` is an asynchronous context manager and every method that calls the API must be awaited.
- [`DeviceContainer`][pyvesync.device_container.DeviceContainer] object holds all devices in a mutable set structure with additional convenience methods and properties for managing devices. This is located in the `VeSync.devices` attribute.
- Device state has been separated from the device object and is now managed by the device specific subclasses of [`DeviceState`][pyvesync.base_devices.vesyncbasedevice.DeviceState]. The state object is located in the `state` attribute of the device object.
- Device Classes have been refactored to be more consistent and easier to manage. No more random property and method names for different types of the same device.
- Custom exceptions for better error handling. The custom exceptions inherit from [`VeSyncError`][pyvesync.utils.errors.VeSyncError].
- Values outside the accepted range, such as RGB colors or fan levels, are no longer adjusted. The method returns `False` and the operation is not performed.
- `VeSync` no longer accepts `debug` as a constructor argument. Set the level of the `pyvesync` logger instead.
- Authentication logic has been moved to the [`auth`][pyvesync.auth.VeSyncAuth] module and is now handled by the `VeSync.auth` attribute. This can store and load credentials, so login is not required every time.
- [`const`][pyvesync.const] module to hold all library constants, and [`device_map`][pyvesync.device_map] module to hold all device type mappings and configuration.

See [pyvesync V3](./pyvesync3.md) for more details.

## Questions or Help?

If you have a bug or enhancement request for the pyvesync library, please submit an [issue](https://github.com/webdjoe/pyvesync/issues).

Have a general functionality question? Check out [discussions](https://github.com/webdjoe/pyvesync/discussions). To request a new device, see [New Devices](#new-devices) below.

For home assistant issues, please submit on that repository.

### New Devices

To request a new device, open an issue with the [device request template](https://github.com/webdjoe/pyvesync/issues/new?template=device-request.yml). A packet capture or a shared device is required: either provide packet captures, or share the device temporarily with a maintainer. The iOS and Android VeSync app implements certificate pinning to prevent standard MITM intercepts, so capturing requires running the app on a rooted Android emulator with frida. This is a complex process that has had varying levels of success. If you are successful in capturing packets, please capture all functionality, including the device list and configuration screen. Redact accountId and token keys or contact me for a more secure way to share. See the [Packet Capturing for New Device Support](./development/capturing.md) document for more details.

## Development

For details on the structure and architecture of the library, see the [Development](./development/index.md) documentation. To contribute, read the [contributing guide](./development/contributing.md), which covers the contribution rules, adding a device, code style and the pull request process, and [Testing](./development/testing.md) for the test suite.
