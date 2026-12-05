# Quick Start Guide

This is a quick start guide to get you up and running with the library. Each device has its own properties and methods that can be found on the specific [device pages](./devices/index.md).

## Installing

### On Linux

You can install the library using pip or from source. The library is compatible with Python 3.11 and higher.

Before either method of installation, make sure you have python 3.11 or later and the following packages installed:

```bash
sudo apt install python3-venv python3-pip git
```

#### Install from source

These are the directions for installing the library from source in a folder in the `$HOME` directory. Change the first line `cd ~` to the directory you want to install the library in if `$HOME` is not suitable.

The git checkout line is used to switch to the appropriate branch. If you want the latest release, use `master` and skip this line. The `dev` branch is the latest development branch and may contain breaking changes.

```bash
cd ~
git clone https://github.com/webdjoe/pyvesync.git
cd pyvesync
git checkout dev
```

Then create a new virtual environment and install the library.

```bash
# Starting in the pyvesync directory
# Check Python version is 3.11 or higher - or python3.11 --version
python3 --version
# Create a new venv - or use python3.11 -m venv venv
python3 -m venv venv
# Activate the virtual environment
source venv/bin/activate
# Install the library
pip install .
```

#### Install via pip from github

This method installs the library or a specific branch from the repository. The `BRANCHNAME` is the name of the branch you want to install.

```bash
cd ~
mkdir pyvesync && cd pyvesync

# Check Python version is 3.11 or higher - or python3.11 --version
python3 --version
# Create a new venv
python3 -m venv venv
# Activate the venv on linux
source venv/bin/activate

# Install branch to be tested into new virtual environment:
pip install git+https://github.com/webdjoe/pyvesync.git@dev

# Install a PR that has not been merged using the PR number:
pip install git+https://github.com/webdjoe/pyvesync.git@refs/pull/{PR_NUMBER}/head

# Or if you are installing the latest release:
pip install pyvesync
```

### On Windows

You can install the library using pip or from source. The library is compatible with Python 3.11 and higher.
The instructions are similar to the Linux instructions with a few differences.

Before either method of installation, make sure you have python 3.11 or later and have git installed. You can download git from [git-scm.com](https://git-scm.com/downloads).

#### Windows from source

This method installs the library from source in a folder in the user profile directory (`$env:USERPROFILE` in PowerShell). Change the first line `cd $env:USERPROFILE` to the directory you want to install the library in if the user profile directory is not suitable.

```powershell
cd $env:USERPROFILE
git clone "https://github.com/webdjoe/pyvesync.git"
cd pyvesync
git checkout dev

# Check python version is 3.11 or higher
python --version # or python3 --version
# Create a new venv
python -m venv venv
# Activate the virtual environment
.\venv\Scripts\activate.ps1 # If you are using PowerShell
.\venv\Scripts\activate.bat # If you are using cmd.exe

# Install the library
pip install .
```

#### Windows via pip from github

This method installs the library or a specific branch from the repository. The `BRANCHNAME` is the name of the branch you want to install.

```powershell
cd $env:USERPROFILE
mkdir pyvesync; cd pyvesync
python --version # Check python version is 3.11 or higher
python -m venv venv # Create a new venv
.\venv\Scripts\activate.ps1 # Activate the venv on PowerShell
# OR
.\venv\Scripts\activate.bat # Activate the venv on cmd.exe

# Install branch to be tested into new virtual environment:
pip install git+https://github.com/webdjoe/pyvesync.git@dev
# Install a PR that has not been merged using the PR number:
pip install git+https://github.com/webdjoe/pyvesync.git@refs/pull/{PR_NUMBER}/head
# Or if you are installing the latest release:
pip install pyvesync
```

## Running the Library

The `pyvesync.VeSync` object is the main entrypoint of the library. It is an asynchronous context manager, so it must be used with `async with`. The `VeSync` object is the main object that is used to interact with the library. It is responsible for logging in, getting devices, and updating devices. It is referred to as `manager` in the examples.

```python
import asyncio
import logging
from pyvesync import VeSync

async def main():
    # To enable debugging, set the pyvesync logger to DEBUG
    # (manager.debug is read-only and reports whether debug logging
    # was on at the last API call)
    logging.getLogger("pyvesync").setLevel(logging.DEBUG)
    logging.basicConfig()  # Send log records to the console

    # Create a new VeSync object
    async with VeSync(username="EMAIL", password="PASSWORD") as manager:

        # Login to the VeSync account
        # Returns True, or raises an exception if the login fails
        await manager.login()

        # Get devices
        await manager.get_devices()

        # Update all devices
        await manager.update()

        # OR Iterate through devices and update individually
        for device in manager.devices.outlets:
            await device.update()

if __name__ == "__main__":
    asyncio.run(main())
```

Devices are held in the `manager.devices` attribute, which is the instance of [`DeviceContainer`][pyvesync.device_container.DeviceContainer] that acts as a mutable set. The entire device list can be iterated over or there are properties for each product type that return a list of those device instances. For example, to get all the outlets, use `manager.devices.outlets` or `manager.devices.air_purifiers`.

```python
import asyncio
from pyvesync import VeSync
from pyvesync.const import DeviceStatus  # This is a device constant StrEnum

USER = "EMAIL"
PASSWORD = "PASSWORD"

async def main():
    async with VeSync(username=USER, password=PASSWORD) as manager:
        await manager.login() # Login to the VeSync account, raises an exception on failure
        await manager.get_devices() # Get devices
        await manager.update() # Update all devices
        for device in manager.devices:
            print(device) # Print the device name and type
            await device.update() # Update the device state, this is not required if `manager.update()` has already been called.
            print(device.state) # Print the device state

        # Air fryers and thermostats have no turn_on() or toggle_switch(),
        # so the power methods are shown on a product type list
        for outlet in manager.devices.outlets:
            print(outlet)
            await outlet.update() # Update the outlet state this is not required if `manager.update()` has already been called.
            await outlet.turn_on() # Turn on the outlet
            await outlet.turn_off() # Turn off the outlet

            # Toggle the outlet state - with no argument the current state is flipped
            await outlet.toggle_switch() # Toggle the outlet state

            await outlet.set_timer(10, DeviceStatus.OFF) # Set a timer to turn off the outlet in 10 seconds

if __name__ == "__main__":
    asyncio.run(main())
```

For more information on the device methods and properties, see the [device pages](./devices/index.md).

### Timers

Devices with a countdown timer have `set_timer()`, `get_timer()` and `clear_timer()`. The timer is held in `device.state.timer`, which is `None` when no timer is known. Most devices hold one timer at a time.

```python
from pyvesync.const import DeviceStatus

await purifier.set_timer(1800, DeviceStatus.OFF)  # Turn off in 30 minutes
timer = purifier.state.timer
if timer is not None:
    print(timer.time_remaining, timer.action, timer.running)
await purifier.get_timer()    # Read the timer from the API into state.timer
await purifier.clear_timer()  # Cancel the timer
```

`time_remaining` counts down locally from the last time the timer was set or read. Devices that report the remaining time in their status also refresh it on `update()`. See [Timers](./development/timers.md) for how each device family handles timers.

All devices have the ability to serialize the attributes and state with the `to_json()` and `to_jsonb()` methods. The `to_json()` method returns a JSON string, while the `to_jsonb()` method returns the same JSON as `bytes`. The `to_jsonb()` method is useful for storing the device state in a database or sending it to an API.

The output is not redacted by default, whatever the manager's `redact` setting. Pass `redact=True` to replace the device `cid` and `device_name` with `##_REDACTED_##`, for example before posting the output in an issue: `outlet.to_json(state=True, indent=True, redact=True)`.

```python
import asyncio

async def main():
    # I've excluded creating the manager, login and get_devices for simplicity.
    for outlet in manager.devices.outlets:
        print(outlet.to_json(state=True, indent=True)) # Print the JSON string of the outlet state
        print(outlet.to_jsonb(state=True)) # Print the JSON bytes of the outlet and state
        # Setting `state=False` will only show the static device attributes

        # State objects also have these methods, without the `state` argument
        print(outlet.state.to_json(indent=True)) # Print the JSON string of the outlet state
        print(outlet.state.to_jsonb()) # Print the JSON bytes of the outlet state

if __name__ == "__main__":
    asyncio.run(main())
```

The `to_dict()` method is available on both devices and state objects and returns a dictionary of the attributes. The device version takes a `state` argument like `to_json()`. The `as_tuple()` method is only available on state objects and returns a tuple of `(name, value)` pairs.

```python
device_dict = outlet.to_dict(state=True) # Returns a dictionary of the outlet attributes
state_dict = outlet.state.to_dict() # Returns a dictionary of the state attributes
state_tuple = outlet.state.as_tuple() # Returns a tuple of the state attributes
```

## Device Specific Usage

The [device pages](./devices/index.md) describe the properties and methods of each product type.
