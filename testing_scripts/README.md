# pyvesync testing script

This script can be used to test the function of the `pyvesync` library and log output to a file for better support with issues. It supports testing the library's functionality with various devices and configurations.

## Setup and Installation

### From Repository

1. Clone the repo branch `dev` or replace `dev` with the branch you wish to test:

   ```bash
   git clone -b dev --single-branch https://github.com/webdjoe/pyvesync.git
   ```

2. Navigate to the repository directory: `cd pyvesync`

   Optionally create a virtual environment:

   ```bash
   python -m venv venv
   source venv/bin/activate  # On Powershell use `venv\Scripts\activate.ps1`
   ```

3. Install the current branch:

   ```bash
   pip install -e .
   ```

4. Run the testing script:

   ```bash
   python testing_scripts/vs_test_script.py --email <your_email> --password <your_password> [optional arguments]
    ```

### Just run the script

1. Create a directory and navigate to it:

   ```bash
   mkdir pyvesync_testing
   cd pyvesync_testing
   ```

2. Create a virtual environment:

   ```bash
    python -m venv venv
    source venv/bin/activate  # On Powershell use `venv\Scripts\activate.ps1`
    ```

3. Install the `pyvesync` library branch `dev` or replace `dev` with the branch you wish to test:

   ```bash
   pip install git+https://github.com/webdjoe/pyvesync.git@dev

   # Or install from a PR
   pip install git+https://github.com/webdjoe/pyvesync.git@refs/pull/<PR_NUMBER>/head
   ```

4. Download the `vs_test_script.py` file from the `testing_scripts` directory of the repository and place it in your current directory using a browser or `wget`/`curl` command:

   ```bash
   wget https://raw.githubusercontent.com/webdjoe/pyvesync/dev/testing_scripts/vs_test_script.py
   ```

5. Run the testing script:

   ```bash
    python vs_test_script.py --email <your_email> --password <your_password> [optional arguments]
    ```

### Running in VS Code or other IDE's

The script can be run directly in an IDE like Visual Studio Code. Open the `vs_test_script.py` file and edit the `USERNAME` and `PASSWORD` variables at the top of the file with your VeSync account credentials, along with any of the other configuration variables listed below. Then run the script using the IDE's debug command.

## Configuration

**WARNING**: The script will try to return the device to original state after testing, but it is not guaranteed to restore all states.

You can configure the script by modifying the following variables in the `vs_test_script.py` file:

- `USERNAME`: Your VeSync account email.
- `PASSWORD`: Your VeSync account password.
- `REGION`: Country of the VeSync account in ISO 3166 Alpha-2 format.
- `TEST_DEVICES`: Set to `True` to test device functionality.
- `TEST_TIMERS`: Set to `True` to test timer functionality.
- `TEST_DEV_TYPE`: Specific device type to test (Options are "bulbs", "switches", "outlets", "humidifiers", "air_purifiers", "fans").

The `OUTPUT_FILE` variable has no effect. Set the log file with the `--output-file` argument, which defaults to `vesync.log` in the current directory.

CONFIGURING VIA COMMAND LINE:

You can also configure the script via command line arguments. Use `testing_scripts/vs_test_script.py` as the path if you are using the repository method:

```bash
python vs_test_script.py \
   --email <your_email> \
   --password <your_password> \
   --country-code <country_code> \
   --test_devices \
   --test_timers \
   --output-file <output_file> \
   --test_dev_type <device_type>
```

- `--country-code`: Country of the VeSync account in ISO 3166 Alpha-2 format, defaults to US.
- `--test_devices`: Include device methods in the test.
- `--test_timers`: Include timer methods in the test.
- `--output-file`: Relative or absolute path to the log file, defaults to `vesync.log`. The directory must exist.
- `--test_dev_type`: Run the device methods for one device type only. Use it instead of `--test_devices`, which runs them for every type. Options: "bulbs", "switches", "outlets", "humidifiers", "air_purifiers", "fans".

## Logging

The script's own messages are printed to the console and written to the log file set by `--output-file`. The pyvesync debug log, with every API request and response (redacted), is written to the log file only.

## Device configurations script

`device_configurations.py` is a helper for developers. It logs in, requests the VeSync app's device configuration list, prints the models parsed from it, and writes them to `models.json` in the current directory (`models.json` is gitignored; do not commit it). Set `USERNAME` and `PASSWORD` at the top of the file before running it; it logs in with the country code `US`. It needs `aiofiles`, which `pip install -e .[dev]` installs.

```bash
python testing_scripts/device_configurations.py
```

## Dumping status for an unsupported humidifier

`dump_humidifier_status.py` helps gather the information needed to add a new humidifier. It works even when the device is not in pyvesync's device map:

1. Logs in and prints every device in the account's raw device list (name, `deviceType`, `configModule`, firmware).
2. For each device whose `deviceType` matches `--filter` (a regex, default `S451S`), sends a raw `bypassV2` `getHumidifierStatus` call and prints the full JSON result, noting whether pyvesync recognised the device.
3. Prints the pyvesync-parsed state for matching devices that are supported.
4. Writes a redacted copy (`cid`, `uuid`, `macID`, account IDs and tokens removed) to `--output` (default `vesync_dump.json`) for attaching to a GitHub issue.

```bash
python testing_scripts/dump_humidifier_status.py --email <your_email> --password <your_password> --filter S451S --output vesync_dump.json
```
