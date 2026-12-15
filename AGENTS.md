# AGENTS.md

Guidance for AI coding agents (Claude Code, Codex, Cursor, Copilot, etc.) working
in the pyvesync repository. This file is self-contained. The human opening the
pull request is responsible for the result, so follow these rules.

AGENTS.md is the single source of agent instructions. `CLAUDE.md` and
`src/tests/CLAUDE.md` only import the AGENTS.md beside them (`@AGENTS.md`) for
Claude Code. Edit the AGENTS.md files and keep the CLAUDE.md files as wrappers.

## Project overview

pyvesync is an async Python library (Python 3.11+) for controlling VeSync smart
home devices: outlets, wall switches, bulbs, fans, air purifiers, humidifiers,
air fryers and thermostats. It uses `aiohttp` for HTTP and `mashumaro` + `orjson`
for (de)serialization. The public entry point is the `VeSync` manager
(`pyvesync/__init__.py` exports only `VeSync`), used as an async context manager.

Authoritative references (read when the topic comes up):

- [docs/development/contributing.md](docs/development/contributing.md): the full
  contribution guide (rules, code style, PR process, release process).
- [docs/development/capturing.md](docs/development/capturing.md): how API
  request/response shapes are captured from the VeSync app.
- [src/tests/AGENTS.md](src/tests/AGENTS.md): agent guide to the test suite
  (layout, fixtures, parametrization, common tasks). Read it before touching
  `src/tests/`.
- [docs/development/testing.md](docs/development/testing.md) and
  [src/tests/README.md](src/tests/README.md): human-oriented test docs.

## Contribution rules (mandatory)

1. **Follow the intended architecture.** Use the three-tier hierarchy below.
   Device state goes in the base `DeviceState` subclass, device methods on the
   device-type base class, models in `models/`, constants in `pyvesync.const`.
   No hardcoded strings or magic numbers.
2. **Never invent API request/response fields.** Every request/response shape
   must come from a real packet capture. If no capture exists for a behavior, it
   cannot be implemented. Say so instead of guessing.
3. **Real-hardware verification is required before merge.** New device support
   and any device-behavior change must be tested on the physical device, and the
   PR must state the model. Testing through Home Assistant on the physical
   device counts.
   An agent cannot verify hardware: never claim a device works, and flag that a
   human with the device must test it.
4. **Keep each PR's scope focused.** A PR covers one feature, fix or topic.
   Related changes belong together (a group of doc fixes, or a device with its
   timers and features); unrelated or speculative edits go in separate PRs.
5. **Provide diagnostic info** when adding a device/feature or diagnosing a bug:
   model, `product_type`, region, pyvesync and Python version, a
   redacted `DEBUG` log, and `device.last_response`. See contributing.md for the
   per-case lists.

If a request would violate these rules (for example "add support for device X"
with no capture and no hardware to test), do not write speculative code. Explain
the blocker and what is needed to proceed.

## Commands

```bash
# Install dev environment (in a venv)
pip install -e .[dev]

# Tests
pytest                                 # all tests (testpaths = src/tests)
pytest src/tests/test_outlets.py       # one file
PYTEST_CONFIRM=1 pytest --write_api              # write missing YAML fixtures
PYTEST_CONFIRM=1 pytest --write_api --overwrite  # overwrite fixtures (API changed)
# PYTEST_CONFIRM=1 skips the interactive y/N prompt (required without a TTY);
# narrow these runs to the test module you changed.

# Lint, format, type check
ruff check src/pyvesync
ruff format src/pyvesync
mypy src/pyvesync
pylint src/pyvesync
pre-commit run --all-files             # stage changes first

# tox environments (see tox.ini)
tox                  # everything
tox -e 3.11          # pytest (also 3.12, 3.13, 3.14)
tox -e lint          # pylint
tox -e flake8        # flake8 + flake8-docstrings
tox -e mypy          # mypy
tox -e ruff          # ruff check
```

Before handing off a change, run at least `ruff check src/pyvesync`,
`mypy src/pyvesync` and `pytest`.

## Repository layout

```text
src/pyvesync/
  vesync.py             VeSync manager: login, device discovery, update, async_call_api()
  auth.py               VeSyncAuth: login flow, token management, optional token file
  const.py              All constants, enums, modes, feature flags, defaults
  device_map.py         *Map dataclasses + *_modules lists mapping API device types to classes
  device_container.py   DeviceContainer (MutableSet) with .outlets, .bulbs, ... accessors
  vesynchome.py         WIP, not implemented: do not build on it (nor models/home_models.py)
  base_devices/         Tier 1: abstract base class + DeviceState subclass per device type
    vesyncbasedevice.py   VeSyncBaseDevice, VeSyncBaseToggleDevice, DeviceState
    outlet_base.py, switch_base.py, bulb_base.py, fan_base.py, purifier_base.py,
    humidifier_base.py, fryer_base.py, thermostat_base.py
  devices/              Tier 2: concrete device classes (vesyncoutlet.py, vesyncpurifier.py, ...)
  models/               mashumaro request/response dataclasses (one module per device type)
  utils/
    device_mixins.py      BypassV1Mixin, BypassV2Mixin, process_bypassv1/v2_result()
    errors.py             VeSyncError hierarchy, ErrorTypes, ErrorCodes, ResponseInfo
    helpers.py            Helpers (process_dev_response(), ...), Validators, Timer
    colors.py             Color types and conversions
    enum_utils.py         IntEnumMixin (unknown values map to an UNKNOWN member)
    logs.py               LibraryLogger with redaction
src/tests/              pytest suite; YAML request fixtures in src/tests/api/
docs/                   MkDocs site (mkdocs.yml); API reference generated by mkdocstrings
```

## Architecture

### Three-tier device hierarchy

1. **Base classes** (`base_devices/`): one abstract base per device type
   (`VeSyncOutlet`, `VeSyncPurifier`, ...), all rooted at `VeSyncBaseDevice`
   (ABC, Generic over its state type). Each module defines a `DeviceState`
   subclass (`OutletState`, `PurifierState`, ...) that holds **all** state for
   that device type. Public properties and methods for a device type are
   declared on the base class, not on the concrete class.
2. **Concrete devices** (`devices/`): a specific model implemented by combining
   an API mixin with the base class. The mixin comes first in the MRO:

   ```python
   class VeSyncOutlet15A(BypassV1Mixin, VeSyncOutlet):      # Bypass V1 API
   class VeSyncOutletWHOGPlug(BypassV2Mixin, VeSyncOutlet): # Bypass V2 API
   ```

   A model that speaks an existing class's protocol with small differences
   subclasses that concrete class and overrides only what differs, rather than
   adding flags to the shared class: `VeSyncBSDOGPlug(VeSyncOutletWHOGPlug)`,
   `VeSyncAirFryer358(VeSyncTurboBlazeFryer)`,
   `VeSyncAirVitalPetPro(VeSyncAirVitalPet)`.

   Mixins provide `call_bypassv1_api()` / `call_bypassv2_api()`. Parse a
   response that carries state with `process_bypassv1_result()` /
   `process_bypassv2_result()` into a model from `models/`. Check a command
   response with `Helpers.process_dev_response()`, which returns `None` on an
   error. A few legacy devices (e.g. `VeSyncOutlet7A`) use their own endpoints
   and no mixin. Follow the pattern of the closest existing device.
3. **Device map** (`device_map.py`): each product type has a `*Map` dataclass
   (`OutletMap`, `PurifierMap`, ...) and a `*_modules` list. An entry maps the
   API `dev_types` strings to `class_name`, `setup_entry`, display names,
   `features` (enums from `const`) and type-specific config such as modes and
   levels. `get_device_config()` and the `get_<type>()` helpers look entries up.
   An entry can also list `config_modules`: `get_device_config()` matches those
   exact `configModule` values first and falls back to `dev_types`. List a module
   only when it needs a different entry than its `deviceType` (issues #599, #627).
   The `get_<type>()` helpers match `deviceType` only.

### Models and constants

- Models are mashumaro dataclasses at three levels. Request and response
  envelopes subclass `RequestBaseModel` / `ResponseBaseModel` (or
  `ResponseCodeModel`) from `models/base_models.py`. The `result` model that
  `process_bypassv1_result()` / `process_bypassv2_result()` build normally subclasses
  `BypassV1Result` / `BypassV2InnerResult` from `models/bypass_models.py`.
  Nested objects subclass `DataClassORJSONMixin`.
- Field names match the API's JSON keys exactly, which is why `models/` relaxes
  ruff naming rules (N802, N803, N804, N815). The exceptions use snake_case
  names with `field_options(alias='jsonKey')`: `thermostat_models.py` and
  `ResponseESL100DetailResult.brightness`.
- Every constant, mode, default and feature flag lives in `pyvesync.const`, as a
  `StrEnum` / `IntEnum` where applicable. Use `DeviceStatus.ON`, not `'on'`.
  Established exceptions: option tables shared by several device-map entries
  are private constants in `device_map.py` (`_CS158_COOK_MODES`), the bypass
  path prefixes are in `utils/device_mixins.py`, and `ErrorTypes` /
  `ErrorCodes` are in `utils/errors.py`.
- Requests are strongly typed. Bypass V1 calls pass a `RequestBypassV1`
  subclass to `call_bypassv1_api()`, and other endpoints build a
  `RequestBaseModel` subclass. Build Bypass V2 `data` from a `RequestBaseModel`
  subclass and pass `.to_dict()`, as `PurifierV2TimerPayloadData` and
  `FryerDualStartCookData` do. Most existing Bypass V2 `data` payloads are still
  dict literals; they will be migrated to models, so don't copy them into new
  code.
- State attribute types: an attribute that is strictly on/off can be a bool
  named for the feature (`child_lock`). One that can take more than two values
  (a night light that is on/off/dim, a setting that is on/off/auto) holds an
  enum member from `const` (`NightlightModes`), never a bool or a raw string.
  String-valued state attributes end in `_status` (`display_status`,
  `nightlight_status`).

### Method naming

| Pattern                                    | Use                                               | Example                                                |
| ------------------------------------------ | ------------------------------------------------- | ------------------------------------------------------ |
| `turn_on()` / `turn_off()`                 | Power only                                        | Call `toggle_switch()` internally                      |
| `turn_on_<state>()` / `turn_off_<state>()` | Named binary state, no arguments                  | `turn_on_child_lock()` calls `toggle_child_lock(True)` |
| `toggle_<state>(toggle)`                   | `True`/`False` sets it; `None` (default) flips it | `toggle_child_lock()`, `toggle_light_detection()`      |
| `set_<attribute>(value)`                   | Non-binary state                                  | `set_brightness()`, `set_fan_speed()`, `set_mode()`    |
| `set_<mode>_mode()`                        | Shortcut for one mode                             | `set_sleep_mode()` calls `set_mode(...)`               |
| `get_<data>()`                             | Fetch data from the API                           | `get_details()`, `get_timer()`, `get_monthly_energy()` |

Older names (`child_lock_on()`, `turn_rgb_backlight_on()`, `auto_mode()`,
`change_fan_speed()`) are deprecated aliases; don't use them in new code. To rename a public method, keep
the old name as a wrapper decorated with `@deprecated('Use new_name() instead.')`
from `typing_extensions`, which calls the new method. Don't delete it.

Base-class methods that not every device implements are stubs: `del` unused
args, `logger.debug()` whether the feature is unsupported (its
`supports_<feature>` property is False) or not configured, `return False`.
Concrete classes override them, and declare `__slots__ = ()`.

## Adding a new device

Only proceed with a packet capture for every request/response involved (rule 2).
A complete addition touches:

1. `device_map.py`: add a `*Map` entry to the right `*_modules` list.
2. `devices/vesync<type>.py`: reuse an existing class if the API is identical,
   subclass the closest concrete class if it differs only slightly, or add a
   new class (mixin + base class).
3. `models/<type>_models.py`: add request/response models for new payloads.
4. `src/tests/call_json_<type>.py`: add the `get_details()` response to
   `DETAILS_RESPONSES[setup_entry]`, plus any non-default `METHOD_RESPONSES`.
5. `src/tests/test_<type>.py`: add device-specific methods to `device_methods`
   if the device has methods beyond `base_methods`. Air fryers differ; see the
   air fryer section of `src/tests/AGENTS.md`.
6. Run `PYTEST_CONFIRM=1 pytest src/tests/test_<type>.py --write_api` to record
   YAML fixtures, check them against the capture, then run `pytest` to confirm.
7. Docs: add a `:::` block for the class in `docs/devices/<type>.md`, and list
   the model in `docs/supported_devices.md` and the README device list.
8. In the PR, state that hardware testing (with the model) must be done by a
   human with the device.

New *features* on an existing device type:

1. Add a member to the type's features enum in `const` (`PurifierFeatures`,
   `FanFeatures`, ...).
2. Add a `supports_<feature>` property to the base class
   (`return PurifierFeatures.LIGHT_DETECT in self.features`).
3. Add the state attribute to the `DeviceState` subclass.
4. Add the method to the base class as a stub that checks `supports_<feature>`.
5. Implement it in the concrete class(es) that support it.
6. List the feature in the `features` of each supporting device-map entry.

## Testing

Tests verify the exact API requests each device method sends. Summary below;
details in [src/tests/AGENTS.md](src/tests/AGENTS.md).

- **`TestBase`** (`base_test_cases.py`) patches `VeSync.async_call_api()`. Each
  call is captured (url, method, json_object, headers), scrubbed by
  `api_scrub()`, and compared with `src/tests/api/<module>/<setup_entry>.yaml`.
  Used by all `test_<type>.py` device tests.
- **`TestApiFunc`** patches `aiohttp.ClientSession` with `AiohttpMockSession`
  (`aiohttp_mocker.py`) to exercise the full HTTP cycle. Used for login,
  re-login and credentials (`test_auth.py`). `test_x_vesync_api_responses.py`
  (a current test, not legacy) tests `async_call_api()` error handling the same
  way, with its own local `TestApiFunc` class.
- **Parametrization**: `conftest.py:pytest_generate_tests()` reads class
  attributes. `device = 'outlets'` makes it read `cls.outlets` (setup entries
  derived from `device_map.outlet_modules`); `base_methods` run on every device;
  `device_methods` maps a setup entry to extra methods. It generates
  `test_details` and `test_methods` with IDs like `outlets.ESW15-USA.['turn_on']`.
  In the same class it also runs any other test that takes a `setup_entry`
  argument (and doesn't parametrize it itself) once per device, with IDs like
  `outlets.ESW15-USA`. Classes without a `device` attribute aren't parametrized.
- **Fixtures**: a missing fixture fails the test. `--write_api` writes YAML only
  for methods that have none. Use `--write_api --overwrite` only when an
  existing request has genuinely changed, and review the YAML diff. Never edit
  fixtures by hand to make a test pass. In non-interactive shells these flags
  require `PYTEST_CONFIRM=1`, otherwise the run aborts.
- Response helpers live in `defaults.py` (`build_bypass_v1_response()`,
  `build_bypass_v2_response()`, `FunctionResponses*`). `xtest_x_*.py` files are
  legacy and not collected.
- Air fryers are registered in `call_json.ALL_DEVICE_MAP_MODULES` but don't
  use the generic `test_details` / `test_methods`. `test_fryers.py` records
  `update()` requests in `api/vesynckitchen/`; the control methods are tested
  in `test_fryer_captures.py`, `test_fryer_units.py`,
  `test_fryer_chambers.py` and `test_fryer_resilience.py`, which assert on
  request bodies, parsed state and the device map directly and write no YAML.
  See the air fryer section of `src/tests/AGENTS.md`.
- Coverage gap: thermostats have no test module or YAML fixtures, and aren't
  registered in `call_json.ALL_DEVICE_MAP_MODULES`.

## Code style

Config: `ruff.toml`, `mypy.ini`, `.pylintrc`, `setup.cfg` (flake8). Ruff and the
pre-commit hooks apply to `src/pyvesync` only (check-yaml and check-toml check
every YAML and TOML file); `src/tests` is excluded.

- Ruff `select = ["ALL"]` with a short ignore list; line length 90; 4-space indent.
- Single quotes for strings, double quotes for docstrings.
- Google-style docstrings on all public classes, methods and functions
  (overridden methods may omit them). A class docstring's `Attributes:` lists
  only what the class adds or narrows; the docs build merges in the parent
  classes' attributes (`scripts/docs_handler.py`) and generates the methods
  table, so don't copy parent items or add a `Methods:` section.
- `from __future__ import annotations` at the top of every module (package
  `__init__.py` files excepted); full type hints with `X | None` (never
  `Optional` / `Union`); type-only imports behind `if TYPE_CHECKING:`.
- Imports grouped: `__future__`, stdlib, third-party, local.
- Logging: `logger = logging.getLogger(__name__)` with `%s` arguments, never
  f-strings in log calls. f-strings elsewhere. Six modules name the
  logger `_LOGGER` (`vesyncpurifier.py`, `vesyncswitch.py`, `vesyncthermostat.py`,
  `thermostat_base.py`, `helpers.py`, `colors.py`); use the name the module
  already has.
- `__slots__` on state classes, device classes and `VeSync`.
- Naming: PascalCase classes, snake_case functions/properties, UPPER_SNAKE_CASE
  constants, UPPER enum members.
- Match the surrounding code; do not reformat or refactor unrelated code.

## Git and PR workflow

- Branch from and target **`dev`**. `master` is release-only: merges there
  publish to PyPI and deploy docs.
- PR titles must use Conventional Commits (`feat:`, `fix:`, `docs:`,
  `refactor:`, `test:`, `chore:`), enforced by CI.
- Fill in `.github/PULL_REQUEST_TEMPLATE.md`, including the real-hardware section.
- Do not bump `version` in `pyproject.toml` in feature or fix PRs; that happens
  in the release PR to `master`.
- CI (`.github/workflows/RunTest.yaml`) runs ruff check, pylint, mypy and
  pytest on Python 3.11–3.14; mkdocs build runs only on PRs to `master`. The
  pre-commit mypy hook runs without the package's dependencies installed, so CI
  is the full type check.

### Never commit

These are local or sensitive files. Stage specific paths instead of using
`git add -A`:

- `creds.json`, `.vesync_auth` (credentials and tokens)
- `*.log`, `models.json`, `tasks.md`, `tools/`
- `docs/superpowers/`, `docs/development/reviews/`
- `.claude/settings.local.json`, `.mcp.json`

Redact tokens, account IDs, emails and device identifiers from any log, capture
or `last_response` output before it goes into an issue, PR or fixture.
