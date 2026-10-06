# pyvesync [![PyPI version](https://img.shields.io/pypi/v/pyvesync.svg)](https://pypi.org/project/pyvesync/) [![Open Source? Yes!](https://badgen.net/badge/Open%20Source%20%3F/Yes%21/blue?icon=github)](https://github.com/webdjoe/pyvesync) [![PyPI license](https://img.shields.io/pypi/l/pyvesync.svg)](https://github.com/webdjoe/pyvesync/blob/master/LICENSE) <!-- omit in toc -->

pyvesync is an asynchronous Python library for controlling VeSync smart home devices: outlets, wall switches, bulbs, fans, air purifiers, humidifiers, air fryers and thermostats from Etekcity, Levoit, Cosori and other brands. See the [supported devices](#supported-devices).

The library connects to the VeSync cloud API, which reads the state of the devices and sends commands to them. Devices must be set up in the VeSync app first, and both the device and the library need internet access. There is no local control.

<a href="https://webdjoe.github.io/pyvesync/latest"><img src="https://raw.githubusercontent.com/webdjoe/pyvesync/master/docs/assets/docs.svg" alt="pyvesync documentation"></a>

**The [pyvesync documentation](https://webdjoe.github.io/pyvesync/latest/) has the usage guides and the full API reference.**

## Contents <!-- omit in toc -->

- [Installation](#installation)
- [Quick Start](#quick-start)
- [How the Library Works](#how-the-library-works)
    - [Product Types](#product-types)
- [Usage](#usage)
    - [Finding and Controlling Devices](#finding-and-controlling-devices)
    - [Reading State and Responses](#reading-state-and-responses)
    - [Saving and Reusing the Login Token](#saving-and-reusing-the-login-token)
    - [Errors and Exceptions](#errors-and-exceptions)
- [Debug Logging and Redaction](#debug-logging-and-redaction)
- [Supported Devices](#supported-devices)
- [Upgrading from pyvesync 2](#upgrading-from-pyvesync-2)
- [Device and Feature Requests](#device-and-feature-requests)
    - [Testing a Branch or Pull Request](#testing-a-branch-or-pull-request)
- [Contributing](#contributing)
- [Contributors](#contributors)

## Installation

pyvesync requires Python 3.12 or later. Install the latest release from PyPI:

```bash
pip install pyvesync
```

The [Quick Start Guide](https://webdjoe.github.io/pyvesync/latest/usage/) covers installing from source, from a branch or from a pull request, on Linux and Windows.

## Quick Start

```python
import asyncio
from pyvesync import VeSync


async def main():
    async with VeSync(
        username="EMAIL",
        password="PASSWORD",
        country_code="US",  # Optional - account country, selects the correct server
        time_zone="America/New_York",  # Optional - defaults to America/New_York
    ) as manager:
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

The [Quick Start Guide](https://webdjoe.github.io/pyvesync/latest/usage/) has more examples, and the [device pages](https://webdjoe.github.io/pyvesync/latest/devices/) list the methods and state attributes of each product type.

## How the Library Works

1. **The manager.** `VeSync` is the only class you create. It holds the login, the HTTP session and the devices. It is an asynchronous context manager: it closes the `aiohttp.ClientSession` it created on exit. If you pass in your own `session`, the library does not close it. See [VeSync](https://webdjoe.github.io/pyvesync/latest/development/vesync_api/) and [Asynchronous operation](https://webdjoe.github.io/pyvesync/latest/pyvesync3/#asynchronous-operation).
2. **Logging in.** `login()` uses the username and password to get a token. It returns `True` or raises an exception. The token can be saved and loaded on the next run instead of logging in. If the API rejects the token, the library logs in again and repeats the call once. See [Authentication](https://webdjoe.github.io/pyvesync/latest/authentication/).
3. **Getting devices.** `update()` fetches the device list, creates an object for each supported device, removes the devices that are no longer in the list, and then updates the state of every device. `get_devices()` runs the device list step alone, and `update_all_devices()` the state step alone. The library does not poll: call `manager.update()` or `device.update()` when you want the current state.
4. **The device container.** `manager.devices` is a `DeviceContainer`, which acts as a set of every device. It has a property for each [product type](#product-types) that returns a list of those devices, and `get_by_name()` to look a device up by name. See [DeviceContainer](https://webdjoe.github.io/pyvesync/latest/development/device_container/).
5. **Devices.** A device object holds the static details of the device (`device_name`, `device_type`, `product_type`, `cid`, `features`) and the methods that control it. Every device of a product type derives from the same base class, which declares the public methods and properties of that product type. A `supports_<feature>` property, such as `purifier.supports_buzzer`, tells you whether a model has a feature. See the [device pages](https://webdjoe.github.io/pyvesync/latest/devices/).
6. **State.** The state of a device is held in `device.state`, a separate object that is updated when the device is updated. Each product type has its own state class, which holds the attributes of every device of that type, so some attributes may not be supported by a given device.
7. **Commands.** The methods that send a command, such as `turn_on()` or `set_brightness()`, are coroutines that return `True` on success. They return `False` when the API returns an error code for the device, and store the response information in `device.last_response`.
8. **Errors.** Errors that are not specific to a device, such as a failed login, a connection or server error, or a rate limit, are raised as exceptions. See [Errors and Exceptions](#errors-and-exceptions).

### Product Types

`device.product_type` holds the product type, which comes from the library's device map (`pyvesync.device_map`). It decides the device's base class and the `manager.devices` property that lists it.

| Product type | `manager.devices` property | Base class         | Documentation                                                                    |
| ------------ | -------------------------- | ------------------ | -------------------------------------------------------------------------------- |
| `outlet`     | `outlets`                  | `VeSyncOutlet`     | [Outlets](https://webdjoe.github.io/pyvesync/latest/devices/outlets/)            |
| `switch`     | `switches`                 | `VeSyncSwitch`     | [Switches](https://webdjoe.github.io/pyvesync/latest/devices/switches/)          |
| `bulb`       | `bulbs`                    | `VeSyncBulb`       | [Bulbs](https://webdjoe.github.io/pyvesync/latest/devices/bulbs/)                |
| `fan`        | `fans`                     | `VeSyncFanBase`    | [Fans](https://webdjoe.github.io/pyvesync/latest/devices/fans/)                  |
| `purifier`   | `air_purifiers`            | `VeSyncPurifier`   | [Air Purifiers](https://webdjoe.github.io/pyvesync/latest/devices/air_purifiers/) |
| `humidifier` | `humidifiers`              | `VeSyncHumidifier` | [Humidifiers](https://webdjoe.github.io/pyvesync/latest/devices/humidifiers/)    |
| `air fryer`  | `air_fryers`               | `VeSyncFryer`      | [Air Fryers](https://webdjoe.github.io/pyvesync/latest/devices/kitchen/)         |
| `thermostat` | `thermostats`              | `VeSyncThermostat` | [Thermostats](https://webdjoe.github.io/pyvesync/latest/devices/thermostats/)    |

Air fryers and thermostats have no `turn_on()`, `turn_off()` or `toggle_switch()`. Wall dimmers are switches, not bulbs. The models of each product type are listed under [Supported Devices](#supported-devices).

## Usage

The snippets in this section run inside `async with VeSync(...) as manager:`, after `login()` and `update()`.

### Finding and Controlling Devices

```python
# Turn on a switch by name
for switch in manager.devices.switches:
    if switch.device_name == "My Switch":
        await switch.turn_on()

# Or look a device up by name across every product type
device = manager.devices.get_by_name("My Device")
if device is not None:
    device.display()  # Print the device details and state
```

Method names follow one pattern on every device: `turn_on()` and `turn_off()` for power, `toggle_<feature>()` and `turn_on_<feature>()` / `turn_off_<feature>()` for on/off features, `set_<attribute>(value)` for other settings, and `get_<data>()` to fetch data from the API. The [device pages](https://webdjoe.github.io/pyvesync/latest/devices/) list the methods of each product type. Devices with a countdown timer have `set_timer()`, `get_timer()` and `clear_timer()`; see [Timers](https://webdjoe.github.io/pyvesync/latest/usage/#timers).

### Reading State and Responses

```python
outlet = manager.devices.outlets[0]
await outlet.update()  # Update this device only

status = outlet.state.device_status  # DeviceStatus.ON, a StrEnum equal to "on"
online = outlet.state.connection_status  # ConnectionStatus.ONLINE
voltage = outlet.state.voltage

if not await outlet.turn_off():
    # ResponseInfo object with the error code, message and API response
    print(outlet.last_response)

state_json = outlet.to_json(state=True, indent=True)  # Device details and state as a JSON string
state_dict = outlet.to_dict(state=True)  # The same as a dictionary
```

The output of `to_json()` and `to_jsonb()` is not redacted unless they are called with `redact=True`, which replaces the device `cid` and `device_name`. See [Quick Start Guide](https://webdjoe.github.io/pyvesync/latest/usage/#running-the-library) for the serialization methods of devices and state objects.

### Saving and Reusing the Login Token

The username and password are always required, but the token can be stored and reused so that the library does not log in on every run. Loading a token marks the manager as logged in, so `update()` and the device methods work without calling `login()`.

```python
import asyncio
from pyvesync import VeSync


async def main():
    async with VeSync("EMAIL", "PASSWORD") as manager:
        # Returns False if the file is not found or the credentials are incomplete.
        # With no path, .vesync_auth is read from the current directory,
        # then from the home directory
        if not await manager.load_credentials_from_file("/path/to/token_file"):
            await manager.login()
            await manager.save_credentials("/path/to/token_file")

        await manager.update()


if __name__ == "__main__":
    asyncio.run(main())
```

Credentials can also be passed directly with `manager.set_credentials(token, account_id, country_code, region)`, where `region` is the API region, `"US"` or `"EU"` (uppercase), and read back with `manager.output_credentials_json()` or `manager.output_credentials_dict()`. See [Authentication](https://webdjoe.github.io/pyvesync/latest/authentication/) for the credentials file, automatic re-login and its limits.

### Errors and Exceptions

Most exceptions are raised to the user and must be handled by the user. The custom exceptions inherit from `pyvesync.utils.errors.VeSyncError`:

- `VeSyncLoginError` - The login failed. Unexpected errors during login are also raised as `VeSyncLoginError`.
- `VeSyncInvalidCredentialsError` - A `VeSyncLoginError` raised when the username or password is incorrect.
- `VeSyncTwoFactorRequiredError` - A `VeSyncLoginError` raised when login or automatic re-login requires a second factor. Automatic re-login pauses. Complete the challenge on the same manager or call `login()` to start over.
- `VeSyncTwoFactorError` - A `VeSyncLoginError` raised when VeSync rejects a two-factor verification request or challenge token. The `.reason` attribute holds a `TwoFactorErrorReason`, and `.code` preserves the original API error code.
- `VeSyncTokenError` - The API rejected the token. The library first logs in again with the username and password and repeats the call once. The error is raised only if that login fails, the re-login limit has been reached, or the API rejects the new token too.
- `VeSyncServerError` - The API returned a code indicating there is a server-side error, or the request could not reach the API or timed out. During login, a rate limit or a non-200 status code is also raised as `VeSyncServerError`.
- `VeSyncRateLimitError` - The API's rate limit has been exceeded.
- `VeSyncAPIStatusCodeError` - The API returned a non-200 status code.
- `VeSyncAPIResponseError` - Raised when `login()`, `send_2fa_email_code()`, `complete_2fa_login()`, `set_device_trust()`, `get_devices()`, or `check_firmware()` receives an invalid API response. `set_device_trust()` also raises it if VeSync rejects the trust request.

Connection errors and timeouts are raised as `VeSyncServerError`, with the aiohttp exception chained as its cause. An `aiohttp.ClientResponseError` is re-raised unchanged.

```python
from pyvesync.utils.errors import VeSyncError, VeSyncLoginError

try:
    await manager.login()
    await manager.update()
except VeSyncLoginError as exc:  # Includes VeSyncInvalidCredentialsError
    print(f"Login failed: {exc}")
except VeSyncError as exc:  # Any other pyvesync exception
    print(f"VeSync API error: {exc}")
```

Where errors are handled by the library:

- `update_all_devices()`, which `update()` calls, logs errors for individual devices and continues with the others. If automatic re-login stops, it waits for all device updates to finish before raising the login error. It raises `VeSyncInvalidCredentialsError` for rejected credentials, `VeSyncTwoFactorRequiredError` for a pending challenge, or `VeSyncLoginError` if the challenge ended or was cleared.
- Device methods return `False` when the API returns an error code for the device, and store the response information in `device.last_response`. The exceptions above are still raised.

See [Custom Exceptions](https://webdjoe.github.io/pyvesync/latest/development/#custom-exceptions) for where each exception is raised, and the [errors](https://webdjoe.github.io/pyvesync/latest/development/utils/errors/) documentation for a complete list of error codes and exceptions.

## Debug Logging and Redaction

There are two independent settings that control logging output:

- **Debug logging** - set the `pyvesync` logger level to `DEBUG`. Every API call is then logged with its full request and response headers and bodies. The read-only `manager.debug` property reports whether debug logging was on at the last API call; the library checks the logger level before each request.
- **`redact`** - the `redact` argument (default `True`) replaces tokens, account IDs, and the values of other sensitive keys (`token`, `tk`, `authorizeCode`, `password`, `email`, `accountId`, `authKey`, `uuid`, `cid`, `deviceId`, `terminalId`, `nickName`) with `##_REDACTED_##` so logs can be shared safely. It applies to the debug log and to the request details logged with an API error. It does not apply to `device.to_json()` and `device.to_jsonb()`: their output is not redacted unless they are called with `redact=True`, which replaces the device `cid` and `device_name`. It can also be changed after the manager is created with `manager.redact = False`.

The `log_to_file()` method is the simplest way to capture a full debug log. It sets the `pyvesync` logger to `DEBUG` **and** attaches a file handler in one call, so you do not need to configure logging yourself. It also prints to the console by default; pass `stdout=False` to log only to the file. Keep `redact=True` (the default) so the log is safe to attach to a GitHub issue:

```python
import asyncio
from pyvesync import VeSync


async def main():
    # redact=True is the default - sensitive values are scrubbed from the log
    async with VeSync("EMAIL", "PASSWORD", redact=True) as manager:
        # Enables DEBUG logging and writes it to pyvesync.log
        # stdout=True (the default) also prints the log to the console
        manager.log_to_file("pyvesync.log", stdout=True)

        await manager.login()
        await manager.update()

        outlet = manager.devices.outlets[0]
        await outlet.turn_off()
        outlet.display()


if __name__ == "__main__":
    asyncio.run(main())
```

To print the debug log to the console without a file, set the logger level yourself. Python drops the records unless a logging handler is configured, so call `logging.basicConfig()` as well:

```python
import logging

logging.getLogger("pyvesync").setLevel(logging.DEBUG)
logging.basicConfig()  # Send log records to the console
```

See [Logging](https://webdjoe.github.io/pyvesync/latest/development/utils/logging/) for more details.

<!--SUPPORTED DEVICES START-->

## Supported Devices

<!--SUPPORTED OUTLETS START-->

### Outlets (Etekcity, Greensun, WYLDR and Sagewe)

1. Etekcity Voltson Smart WiFi Outlet - Round (7A model, device type `wifi-switch-1.3`)
2. Etekcity Voltson Smart WiFi Outlet - Round (10A models ESW01-USA, ESW01-EU, ESW03-USA, ESW03-EU)
3. Etekcity Voltson Smart WiFi Outlet - Round (10A models ESW10-USA, ESW10-EU)
4. Etekcity Voltson Smart WiFi Outlet - Rectangle (15A model ESW15-USA)
5. Etekcity Two Plug Outdoor Outlet (ESO15-TB) (Each plug is a separate `VeSyncOutlet` object, energy readings are for both plugs combined)
6. BSDOG / Greensun Smart Outlet Series (BSDOG01, BSDOG02, WYSMTOD16A, WM-PLUG and more). A BSDOG02 on config module `BS_WFBO_OTL_BSDOG02_UN` uses the WHOG class.
7. WHOGPLUG / Greensun Smart Plug (WHOGPLUG, WYZYOGMINIPLUG, WYZYOG-HWPLUG16A). A WHOGPLUG on config module `WH_WFBO_OTL_S_WHOGPLUG_UN` uses the BSDOG class.
8. WYLDR Smart Plug (WYLDR16A1080, WYLDR16A1081)
9. Sagewe 15A Smart Plug with Energy Monitoring (F3s202-USVC)

<!--SUPPORTED OUTLETS END-->

<!--SUPPORTED SWITCHES START-->

### Wall Switches

1. Etekcity Smart WiFi Light Switch (model ESWL01)
2. Etekcity WiFi 3-Way Switch (model ESWL03)
3. Etekcity WiFi Dimmer Switch (model ESWD16)

<!--SUPPORTED SWITCHES END-->

### Levoit Air Purifiers

1. LV-PUR131S
2. LV-RH131S
3. Core 200S
4. Core 300S
5. Core 400S
6. Core 600S
7. Vital 100S / 200S
8. Everest Air
9. Sprout Air Purifier
10. Vital Pet Pro (LAP-P501S)
11. Vital Pet (LAP-P201S-WUS)
12. Core 300S MaxAQ / Eleva 300X (LAP-C341S)
13. Eleva 500X (LAP-C511S)

### Etekcity / Valceno Bulbs

1. Soft White Dimmable Smart Bulb (ESL100)
2. Cool to Soft White Tunable Dimmable Bulb (ESL100CW)
3. Multicolor Dimmable Bulb (ESL100MC)
4. Valceno Multicolor Bulb (XYD0001)

### Levoit Humidifiers

1. Classic 200S
2. Dual 200S
3. Classic 300S
4. LV600S (LUH-A602S / LUH-A603S)
5. OasisMist 4.5L (LUH-O451S) and OasisMist 600S (LUH-O601S)
6. OasisMist 1000S
7. Superior 6000S
8. Sprout Humidifier

### Levoit Fans

1. 42 in. Tower Fan (LTF-F422S Series)
2. Pedestal Fan (LPF-R432S Series)

### Cosori Air Fryers

1. Cosori 3.7 Quart Air Fryer (CS137-AF)
2. Cosori 5.8 Quart Air Fryer (CS158-AF)
3. Cosori TurboBlaze 6 Quart Air Fryer (CAF-DC601S)
4. Cosori Dual Blaze 6.8 Quart Air Fryer (CAF-P583S)
5. Cosori Dual Air Fryer (CAF-TF101S)
6. Cosori Dual Air Fryer (CAF-TF102S) - mapped from the VeSync app, pending hardware verification
7. Cosori Turbo Tower Pro Smart Air Fryer (CAF-DC111S-AEU)
8. Cosori Smart 5.8 Quart Air Fryer (CS358-AF) (US)

### Thermostats

1. Aura Thermostat (LTM-A401S-WUS)

<!--SUPPORTED DEVICES END-->

See the [supported devices](https://webdjoe.github.io/pyvesync/latest/supported_devices/) page for the device class and the features of each model.

## Upgrading from pyvesync 2

pyvesync 3.0 restructured the whole library to standardize it across all devices, so code written for pyvesync 2 must be updated. The changes that affect existing code are:

- All network requests are asynchronous, using aiohttp. `VeSync` is an asynchronous context manager and every method that calls the API must be awaited.
- Devices are held in `manager.devices`, a `DeviceContainer`, with a property for each product type.
- Device state has been separated from the device object and is held in `device.state`.
- The API of all devices follows a common naming convention. No more devices with different names for the same functionality.
- Errors are raised as custom exceptions, and `device.last_response` holds the information on the last API response.
- Values outside the accepted range, such as RGB colors or fan levels, are no longer adjusted. The method returns `False` and the operation is not performed.
- `VeSync` no longer accepts `debug` as a constructor argument. Set the level of the `pyvesync` logger instead.

See [pyvesync V3](https://webdjoe.github.io/pyvesync/latest/pyvesync3/) for the full list of changes, the `VeSync` class signature and the structure of the library.

## Device and Feature Requests

If you would like to request a new device to be added to the library, please open an issue with the [device request template](https://github.com/webdjoe/pyvesync/issues/new?template=device-request.yml). Be sure to include the device model number and a link to the product page. A packet capture or a shared device is required: either provide packet captures, or share the device temporarily with a maintainer. See the [Packet Capturing for New Device Support](https://webdjoe.github.io/pyvesync/latest/development/capturing) document for more details.

For humidifiers that use the `bypassV2` API, the [dump_humidifier_status.py](./testing_scripts/dump_humidifier_status.py) script logs the raw device list entry and the `getHumidifierStatus` response for any device type, even one not yet in the device map, and writes a redacted JSON file. Attach it to the issue alongside the packet capture or shared device; it does not replace them:

```bash
python testing_scripts/dump_humidifier_status.py --email <email> --password <password> --filter <model, e.g. S451S>
```

Before filing an issue to request a new feature or device, please ensure that you will take the time to test the feature thoroughly on the physical device, either with a script or through Home Assistant.

Have a bug or a general question? Submit an [issue](https://github.com/webdjoe/pyvesync/issues) or check out [discussions](https://github.com/webdjoe/pyvesync/discussions). For Home Assistant issues, please submit on that repository.

### Testing a Branch or Pull Request

In order to test a new feature with a script, install the branch into a new virtual environment.

```bash
mkdir python_test && cd python_test

# Check Python version is 3.12 or higher
python3 --version # or python --version
# Create a new venv
python3 -m venv pyvesync-venv
# Activate the venv on linux
source pyvesync-venv/bin/activate
# or ....
pyvesync-venv\Scripts\activate.ps1 # on powershell
pyvesync-venv\Scripts\activate.bat # on command prompt

# Install branch to be tested into new virtual environment:
pip install git+https://github.com/webdjoe/pyvesync.git@BRANCHNAME

# Install a PR that has not been merged:
pip install git+https://github.com/webdjoe/pyvesync.git@refs/pull/PR_NUMBER/head
```

Test functionality with a script, please adjust methods and logging statements to the device you are testing.

See [testing_scripts](https://github.com/webdjoe/pyvesync/blob/master/testing_scripts/README.md) for a test script that covers outlets, switches, bulbs, fans, air purifiers and humidifiers (not air fryers or thermostats).

```python
import asyncio
import logging
from pyvesync import VeSync

vs_logger = logging.getLogger("pyvesync")
vs_logger.setLevel(logging.DEBUG)

logger = logging.getLogger('pyvesync_test')
logger.setLevel(logging.DEBUG)

logging.basicConfig()  # Send log records to the console

USERNAME = "YOUR USERNAME"
PASSWORD = "YOUR PASSWORD"

DEVICE_NAME = "Device"  # Device to test

async def test_device():
    # Instantiate VeSync class and login
    async with VeSync(USERNAME, PASSWORD, redact=True) as manager:
        await manager.login()

        # Pull and update devices
        await manager.update()

        for dev in manager.devices:
            # Print all device info
            logger.debug(dev.device_name)
            dev.display()

            # Find correct device
            if dev.device_name.lower() != DEVICE_NAME.lower():
                logger.debug("%s is not %s, continuing", dev.device_name, DEVICE_NAME)
                continue

            logger.debug('-------------- %s -----------------', dev.device_name)
            dev.display()

            # Test device methods
            logger.debug("Device is on: %s", dev.is_on)

            logger.debug("Turning on")
            await dev.turn_on()
            logger.debug("Device is on: %s", dev.is_on)

            logger.debug("Turning off")
            await dev.turn_off()
            logger.debug("Device is on: %s", dev.is_on)

            # Display all device info as JSON, with the cid and name redacted for sharing
            logger.debug(dev.to_json(state=True, indent=True, redact=True))
            dev_dict = dev.to_dict(state=True)

if __name__ == "__main__":
    logger.debug("Testing device")
    asyncio.run(test_device())
```

## Contributing

All [contributions](https://webdjoe.github.io/pyvesync/latest/development/contributing) are welcome. The [Development](https://webdjoe.github.io/pyvesync/latest/development/) documentation describes the structure of the library and the VeSync API.

Contributions — from humans and AI coding assistants alike — must follow three rules. These keep the library correct and maintainable. See the [contributing guide](https://webdjoe.github.io/pyvesync/latest/development/contributing) for full detail.

1. **Follow the intended architecture.** New devices are added through the three-tier hierarchy (base class → concrete device + API mixin → device map), with state in the device's `DeviceState` subclass, models in `models/`, and constants in `pyvesync.const`. API request/response shapes must come from a real packet capture — never invented.
2. **Verify on real hardware before merge.** New device support and any change to device behavior must be tested on the physical device, and the pull request must state the model tested. Testing through Home Assistant on the physical device counts.
3. **Keep each pull request focused.** A PR covers one feature, fix or topic. Related changes can go together; PRs that mix unrelated changes will be asked to be split before review.

> **Using an AI assistant?** Agent instructions live in [`AGENTS.md`](https://github.com/webdjoe/pyvesync/blob/master/AGENTS.md), which Codex and most tools read directly; [`CLAUDE.md`](https://github.com/webdjoe/pyvesync/blob/master/CLAUDE.md) imports it for Claude Code. Point your assistant at it and the [contributing guide](https://webdjoe.github.io/pyvesync/latest/development/contributing). You are responsible for the result: it must follow the architecture, must not fabricate API fields, must not be submitted without real-device testing, and must stay focused on one feature, fix or topic.

This project is licensed under [MIT](https://github.com/webdjoe/pyvesync/blob/master/LICENSE).

## Contributors

This is an open source project and cannot exist without the contributions of its community. Thank you to all the contributors who have helped make this project better!

A special thanks for helping with V3 go live:

| [<img src="https://github.com/cdninja.png" width="60px;"/><br /><sub><a href="https://github.com/cdninja">cdninja</a></sub>](https://github.com/cdninja) | [<img src="https://github.com/sapuseven.png" width="60px;"/><br /><sub><a href="https://github.com/sapuseven">sapuseven</a></sub>](https://github.com/sapuseven) | [<img src="https://github.com/sdrapha.png" width="60px;"/><br /><sub><a href="https://github.com/sdrapha">sdrapha</a></sub>](https://github.com/sdrapha) |
| :------- | :------- | :------- |

And to all of those that contributed to the project:

<a href="https://github.com/webdjoe/pyvesync/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=webdjoe/pyvesync" />
</a>

Made with [contrib.rocks](https://contrib.rocks).
