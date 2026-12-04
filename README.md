# pyvesync [![PyPI version](https://img.shields.io/pypi/v/pyvesync.svg)](https://pypi.org/project/pyvesync/) [![Open Source? Yes!](https://badgen.net/badge/Open%20Source%20%3F/Yes%21/blue?icon=github)](https://github.com/webdjoe/pyvesync) [![PyPI license](https://img.shields.io/pypi/l/pyvesync.svg)](https://github.com/webdjoe/pyvesync/blob/master/LICENSE) <!-- omit in toc -->

pyvesync is a library to manage VeSync compatible [smart home devices](#supported-devices)

<a href="https://webdjoe.github.io/pyvesync/latest"><img src="https://raw.githubusercontent.com/webdjoe/pyvesync/master/docs/assets/docs.svg" alt="pyvesync documentation"></a>

**Check out the new [pyvesync documentation](https://webdjoe.github.io/pyvesync/latest/) for usage and full API details.**

## Supported Product Types

1. Outlets
2. Switches
3. Fans
4. Air Purifiers
5. Humidifiers
6. Bulbs
7. Air Fryers
8. Thermostats

See the [supported devices](https://webdjoe.github.io/pyvesync/latest/supported_devices/) page for a complete list of supported devices and device types.

## pyvesync v3 Features

**BREAKING CHANGES** - The release of pyvesync 3.0 comes with many improvements and new features, but as a result there are many breaking changes. The structure has been completely refactored, so please read through the README and thoroughly test before deploying.

The goal is to standardize the library across all devices to allow easier and consistent maintainability moving forward. The original library was created 8 years ago for supporting only a few outlets, it was not designed for supporting 20+ different devices.

Some of the changes are:

- Asynchronous network requests with aiohttp.
- Strong typing of all network requests and responses.
- Created base classes for all devices for easier `isinstance` checks.
- Separated the instantiated devices to a `DeviceContainer` class that acts as a mutable set with convenience methods.
- Standardized the API for all device to follow a common naming convention. No more devices with different names for the same functionality.
- Implemented custom exceptions and error (code) handling for API responses.
- `const` module to hold all library constants
- Added the `device_map` module to hold the mapping and features of devices.

See [pyvesync V3](https://webdjoe.github.io/pyvesync/latest/pyvesync3/) for more information on the changes.

### Asynchronous operation

Library is now asynchronous, using aiohttp as a replacement for requests. The `pyvesync.VeSync` class is an asynchronous context manager. A `aiohttp.ClientSession` can be passed or created internally.

```python
import asyncio
from pyvesync import VeSync

async def main():
    async with VeSync(
        username="user",
        password="password",
        country_code="US",  # Optional - country Code to select correct server
        time_zone="America/New_York",  # Optional - Timezone, defaults to America/New_York
        redact=True  # Optional - Redact sensitive information from logs
        ) as manager:

        # Redact mode is enabled by default, set to False to disable
        manager.redact = False

        # To print logs to file
        manager.log_to_file("pyvesync.log")

        # Returns True, or raises an exception if the login fails
        await manager.login()
        await manager.get_devices() # Instantiates supported devices in device list
        await manager.update() # Updates the state of all devices

        # manager.devices is a DeviceContainer object
        # manager.devices.outlets is a list of VeSyncOutlet objects
        # manager.devices.switches is a list of VeSyncSwitch objects
        # manager.devices.fans is a list of VeSyncFanBase objects
        # manager.devices.bulbs is a list of VeSyncBulb objects
        # manager.devices.humidifiers is a list of VeSyncHumidifier objects
        # manager.devices.air_purifiers is a list of VeSyncPurifier objects
        # manager.devices.air_fryers is a list of VeSyncFryer objects
        # manager.devices.thermostats is a list of VeSyncThermostat objects

        for outlet in manager.devices.outlets:
            # The outlet object contain all action methods and static device attributes
            await outlet.update()
            await outlet.turn_off()
            outlet.display() # Print static device information, name, type, CID, etc.

            # State of object held in `device.state` attribute
            print(outlet.state)
            state_json = outlet.to_json(state=True)  # Returns JSON string of device state
            state_bytes = outlet.to_jsonb(state=True)  # Returns JSON bytes of device state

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
from pyvesync import VeSync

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

### VeSync Class Signature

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

### Product Types

There is a new nomenclature for product types that defines the device class. The
`device.product_type` attribute defines the product type, which comes from the library's device map (`pyvesync.device_map`). The product type is used to determine the device class and module. The currently supported product types are:

1. `outlet` - Outlet devices
2. `switch` - Wall switches
3. `fan` - Fans (not air purifiers or humidifiers)
4. `purifier` - Air purifiers (not humidifiers)
5. `humidifier` - Humidifiers (not air purifiers)
6. `bulb` - Light bulbs (not dimmers or switches)
7. `air fryer` - Air fryers
8. `thermostat` - Thermostats

See [Supported Devices](#supported-devices) for a complete list of supported devices and models.

### Custom Exceptions

Most exceptions are raised to the user and must be handled by the user. The custom exceptions inherit from `pyvesync.utils.errors.VeSyncError`.

Connection errors and timeouts are raised as `VeSyncServerError`, with the aiohttp exception chained as its cause. An `aiohttp.ClientResponseError` is re-raised unchanged.

Custom Exceptions that any API call can raise:

- `pyvesync.utils.errors.VeSyncServerError` - The API returned a code indicating there is a server-side error, or the request could not reach the API or timed out.
- `pyvesync.utils.errors.VeSyncRateLimitError` - The API's rate limit has been exceeded.
- `pyvesync.utils.errors.VeSyncAPIStatusCodeError` - The API returned a non-200 status code.
- `pyvesync.utils.errors.VeSyncTokenError` - The API rejected the token. The library first logs in again with the username and password and repeats the call once. The error is raised only if that login fails, the re-login limit has been reached, or the API rejects the new token too.
- `pyvesync.utils.errors.VeSyncInvalidCredentialsError` - The API rejected the username or password.

Login API Exceptions - `login()` returns `True` or raises one of these:

- `pyvesync.utils.errors.VeSyncLoginError` - The login failed. Other errors during login, such as a rate limit or a non-200 status code, are also raised as `VeSyncLoginError`.
- `pyvesync.utils.errors.VeSyncInvalidCredentialsError` - A `VeSyncLoginError` raised when the username or password is incorrect. During an automatic re-login it also stops further re-logins until `login()` succeeds.
- `pyvesync.utils.errors.VeSyncServerError` - The API returned a server error, or could not be reached.
- `pyvesync.utils.errors.VeSyncAPIResponseError` - The response from the API was not in an expected format. This is raised only by `login()`, `get_devices()` and `check_firmware()`.

Where errors are handled by the library:

- `update_all_devices()`, which `update()` calls, logs an error updating one device and continues with the others. It raises only `VeSyncInvalidCredentialsError`, after all devices are updated, when an automatic re-login was rejected.
- Device methods return `False` when the API returns an error code for the device, and store the response information in `device.last_response`. The exceptions above are still raised.

See the [errors](https://webdjoe.github.io/pyvesync/latest/development/utils/errors/) documentation for a complete list of error codes and exceptions.

The `raise_api_errors()` function is called for every API response and checks the response code. It can raise the following exceptions:

- `VeSyncServerError` - The API returned a code indicating there is a server-side error.
- `VeSyncRateLimitError` - The API's rate limit has been exceeded.
- `VeSyncInvalidCredentialsError` - The API rejected the username or password.

A token error is raised as `VeSyncTokenError` before `raise_api_errors()` is called, and a non-200 status code as `VeSyncAPIStatusCodeError`.

## Installation

Install the latest version from pip:

```bash
pip install pyvesync
```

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

## Usage

```python
import asyncio
from pyvesync import VeSync

async def main():
    async with VeSync("user", "password") as manager:
        await manager.login()
        await manager.update()

        # Acts as a set of device instances
        device_container = manager.devices

        outlets = device_container.outlets  # List of outlet instances
        outlet = outlets[0]
        await outlet.update()
        await outlet.turn_off()
        outlet.display()

        # Iterate over entire device list
        for device in device_container:
            device.display()


if __name__ == "__main__":
    asyncio.run(main())
```

If you want to reuse your token and account_id between runs. The `VeSync.auth` object holds the credentials and helper methods to save and load credentials. See the [Authentication Documentation](https://webdjoe.github.io/pyvesync/latest/authentication) for more details.

```python
import asyncio
from pyvesync import VeSync

async def main():
    async with VeSync("user", "password") as manager:

        # If credentials are stored in a file, it can be loaded
        # with no path, .vesync_auth is read from the current directory,
        # then from the home directory
        await manager.load_credentials_from_file()
        # or the file path can be passed
        await manager.load_credentials_from_file("/path/to/token_file")

        # Or credentials can be passed directly
        manager.set_credentials(
            token="your_token",
            account_id="your_account_id",
            country_code="US",  # Account country, ISO 3166 Alpha-2
            region="US",  # API region, "US" or "EU" (uppercase)
        )

        # No login needed if token is valid
        # await manager.login()

        # To store credentials to a file after login
        await manager.save_credentials("/path/to/token_file")
        # With None, the file they were loaded from is written,
        # or .vesync_auth in the current directory
        # await manager.save_credentials(None)

        # Output credentials as JSON string
        print(manager.output_credentials_json())
        # Output credentials as dictionary
        print(manager.output_credentials_dict())

        await manager.update()

        # Acts as a set of device instances
        device_container = manager.devices

        outlets = device_container.outlets  # List of outlet instances
        outlet = outlets[0]
        await outlet.update()
        await outlet.turn_off()
        outlet.display()

        # Iterate over entire device list
        for device in device_container:
            device.display()


if __name__ == "__main__":
    asyncio.run(main())
```

Devices are stored in the `VeSync.devices` attribute, which is a `DeviceContainer` instance that acts as a mutable set. The `DeviceContainer` has properties for each product type that return lists of device instances:

```python
await manager.login()  # Asynchronous
await manager.update()  # Asynchronous


# Acts as set with read-only properties that return product type lists
# manager.devices is the DeviceContainer instance

# manager.devices.outlets -> [VeSyncOutletInstances]
# manager.devices.switches -> [VeSyncSwitchInstances]
# manager.devices.fans -> [VeSyncFanInstances]
# manager.devices.bulbs -> [VeSyncBulbInstances]
# manager.devices.air_purifiers -> [VeSyncPurifierInstances]
# manager.devices.humidifiers -> [VeSyncHumidifierInstances]
# manager.devices.air_fryers -> [VeSyncAirFryerInstances]
# manager.devices.thermostats -> [VeSyncThermostatInstances]

# Get device by device name
dev_name = "My Device"
for device in manager.devices:
  if device.device_name == dev_name:
    my_device = device
    device.display()

# Turn on switch by switch name
switch_name = "My Switch"
for switch in manager.devices.switches:
  if switch.device_name == switch_name:
    await switch.turn_on()   # Asynchronous
```

See the [device documentation](https://webdjoe.github.io/pyvesync/latest/devices/) for more information on the device classes and their methods/states.

## Debug mode and redact

There are two independent settings that control logging output:

- **Debug logging** - set the `pyvesync` logger level to `DEBUG`. Every API call is then logged with its full request and response headers and bodies. The read-only `manager.debug` property reports whether debug logging was on at the last API call; the library checks the logger level before each request.
- **`redact`** - the `redact` argument (default `True`) replaces tokens, account IDs, and the values of other sensitive keys (`token`, `tk`, `authorizeCode`, `password`, `email`, `accountId`, `authKey`, `uuid`, `cid`, `deviceId`, `terminalId`, `nickName`) with `##_REDACTED_##` so logs can be shared safely. It applies to the debug log and to the request details logged with an API error. It does not apply to `device.to_json()` and `device.to_jsonb()`: their output is not redacted unless they are called with `redact=True`, which replaces the device `cid` and `device_name`.

### Debug to the console

Setting the `pyvesync` logger to `DEBUG` turns on debug logging, but Python drops the records unless a logging handler is configured. Call `logging.basicConfig()` to print them to the console, or use `log_to_file()` below. `redact` stays on so tokens are not exposed:

```python
import logging
import asyncio
from pyvesync import VeSync

logger = logging.getLogger("pyvesync")
logger.setLevel(logging.DEBUG)
logging.basicConfig()  # Send log records to the console


async def main():
    async with VeSync("user", "password") as manager:
        manager.redact = True  # True by default
        await manager.login()
        await manager.update()

        outlet = manager.devices.outlets[0]
        await outlet.update()
        await outlet.turn_off()
        outlet.display()


if __name__ == "__main__":
    asyncio.run(main())
```

### Debug to a file (recommended for sharing with issues)

The `log_to_file()` method is the simplest way to capture a full debug log. It sets the `pyvesync` logger to `DEBUG` **and** attaches a file handler in one call, so you do not need to configure logging yourself. It also prints to the console by default; pass `stdout=False` to log only to the file. Keep `redact=True` (the default) so the log is safe to attach to a GitHub issue:

```python
import asyncio
from pyvesync import VeSync


async def main():
    # redact=True is the default - sensitive values are scrubbed from the log
    async with VeSync("user", "password", redact=True) as manager:
        # Enables DEBUG logging and writes it to pyvesync.log
        # stdout=True (the default) also prints the log to the console
        manager.log_to_file("pyvesync.log", stdout=True)

        await manager.login()
        await manager.update()

        outlet = manager.devices.outlets[0]
        await outlet.update()
        await outlet.turn_off()
        outlet.display()


if __name__ == "__main__":
    asyncio.run(main())
```

## Contribution Expectations

Contributions — from humans and AI coding assistants alike — must follow three rules. These keep the library correct and maintainable. See the [contributing guide](https://webdjoe.github.io/pyvesync/latest/development/contributing) for full detail.

1. **Follow the intended architecture.** New devices are added through the three-tier hierarchy (base class → concrete device + API mixin → device map), with state in the device's `DeviceState` subclass, models in `models/`, and constants in `pyvesync.const`. API request/response shapes must come from a real packet capture — never invented.
2. **Verify on real hardware before merge.** New device support and any change to device behavior must be tested on the physical device, and the pull request must state the model tested. Testing through Home Assistant on the physical device counts.
3. **Keep each pull request focused.** A PR covers one feature, fix or topic. Related changes can go together; PRs that mix unrelated changes will be asked to be split before review.

> **Using an AI assistant?** Agent instructions live in [`AGENTS.md`](https://github.com/webdjoe/pyvesync/blob/master/AGENTS.md), which Codex and most tools read directly; [`CLAUDE.md`](https://github.com/webdjoe/pyvesync/blob/master/CLAUDE.md) imports it for Claude Code. Point your assistant at it and the [contributing guide](https://webdjoe.github.io/pyvesync/latest/development/contributing). You are responsible for the result: it must follow the architecture, must not fabricate API fields, must not be submitted without real-device testing, and must stay focused on one feature, fix or topic.

## Feature Requests

Before filing an issue to request a new feature or device, please ensure that you will take the time to test the feature thoroughly on the physical device, either with a script or through Home Assistant. In order to test a new feature with a script, clone the branch and install into a new virtual environment.

```bash
mkdir python_test && cd python_test

# Check Python version is 3.11 or higher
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

## Device Requests

If you would like to request a new device to be added to the library, please open an issue with the [device request template](https://github.com/webdjoe/pyvesync/issues/new?template=device-request.yml). Be sure to include the device model number and a link to the product page. A packet capture or a shared device is required: either provide packet captures, or share the device temporarily with a maintainer. See the [Packet Capturing for New Device Support](https://webdjoe.github.io/pyvesync/latest/development/capturing) document for more details.

## Contributing

All [contributions](https://webdjoe.github.io/pyvesync/latest/development/contributing) are welcome.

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
