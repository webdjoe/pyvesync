# Enum Utilities

The `pyvesync.utils.enum_utils` module holds `IntEnumMixin`, an `IntEnum` base class for enums whose values come from the API. Looking up a value that has no member returns a member named `UNKNOWN` that keeps the value, instead of raising `ValueError`:

```python
from pyvesync.const import ThermostatFanStatus

status = ThermostatFanStatus(99)
print(status.name, status.value)  # UNKNOWN 99
```

The thermostat enums in `pyvesync.const`, such as `ThermostatFanStatus` and `ThermostatWorkStatusCodes`, use it.

::: pyvesync.utils.enum_utils.IntEnumMixin
    handler: python
    options:
      show_root_heading: true
      show_source: true
      filters:
      - "!^__.*"
