"""Base class for all VeSync devices."""

from __future__ import annotations

import inspect
import logging
import math
import re
import time
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import fields, is_dataclass
from datetime import UTC
from datetime import datetime as dt
from typing import TYPE_CHECKING, Any, cast

import orjson

from pyvesync.const import (
    DEVICE_JSON_REDACT_KEYS,
    DEVICE_JSON_REDACTED_VALUE,
    ON_OFF,
    ConnectionStatus,
    DeviceStatus,
    TemperatureUnits,
)
from pyvesync.models.base_models import ReadingDescriptor, ReadingInfo, setting, status

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from pyvesync import VeSync
    from pyvesync.device_map import DeviceMapTemplate
    from pyvesync.models.vesync_models import ResponseDeviceDetailsModel
    from pyvesync.utils.errors import ResponseInfo
    from pyvesync.utils.helpers import Timer


class VeSyncBaseDevice[VS_STATE_T: 'DeviceState'](ABC):
    """Properties shared across all VeSync devices.

    Abstract Base Class for all VeSync devices. The device class is used solely
    for operational methods and static device properties.

    Parameters:
        details (ResponseDeviceDetailsModel): Device details from API call.
        manager (VeSync): Manager object for API calls.
        feature_map (DeviceMapTemplate): Device configuration map, will be specific
            subclass of DeviceMapTemplate based on device type.

    Attributes:
        state (pyvesync.base_devices.vesyncbasedevice.DeviceState): Device state object.
            Each device has a separate state base class in the base_devices module.
        last_response (ResponseInfo): Last response from API call.
        manager (VeSync): Manager object for API calls.
        device_name (str): Name of device.
        device_image (str): URL for device image.
        cid (str): Device ID.
        connection_type (str): Connection type of device.
        device_type (str): Type of device.
        type (str): Type of device.
        uuid (str): UUID of device, not always present.
        config_module (str): Configuration module of device.
        mac_id (str): MAC ID of device.
        current_firm_version (str): Current firmware version of device.
        latest_firm_version (str | None): Latest firmware version of device.
        device_region (str): Region of device. (US, EU, etc.)
        pid (str | None): Product ID of device, pulled by some devices on update.
        sub_device_no (int): Sub-device number of device.
        product_type (str): Product type of device.
        features (list[str]): Features of device.

    Note:
        Device states are found in the `state` attribute in a subclass of DeviceState
        based on the device type. The `DeviceState` subclass is located in device the
        base_devices module.

        The `last_response` attribute is used to store the last response and error
        information from the API call. See the `pyvesync.utils.errors` module for more
        information.
    """

    __slots__ = (
        '__base_exclusions',
        '__weakref__',
        '_exclude_serialization',
        'cid',
        'config_module',
        'connection_type',
        'current_firm_version',
        'device_image',
        'device_name',
        'device_region',
        'device_type',
        'enabled',
        'features',
        'last_response',
        'latest_firm_version',
        'mac_id',
        'manager',
        'pid',
        'product_type',
        'request_keys',
        'state',
        'sub_device_no',
        'type',
        'uuid',
    )

    state: VS_STATE_T

    def __init__(
        self,
        details: ResponseDeviceDetailsModel,
        manager: VeSync,
        feature_map: DeviceMapTemplate,
    ) -> None:
        """Initialize VeSync device base class."""
        self._exclude_serialization: list[str] = []
        self.enabled: bool = True
        self.last_response: ResponseInfo | None = None
        self.manager = manager
        self.device_name: str = details.deviceName
        self.device_image: str | None = details.deviceImg
        self.cid: str = details.cid
        self.connection_type: str | None = details.connectionType
        self.device_type: str = details.deviceType
        self.type: str | None = details.type
        self.uuid: str | None = details.uuid
        self.config_module: str = details.configModule
        self.mac_id: str | None = details.macID
        self.current_firm_version = details.currentFirmVersion
        self.latest_firm_version: str | None = None
        self.device_region: str | None = details.deviceRegion
        self.pid: str | None = None
        self.sub_device_no: int | None = details.subDeviceNo
        # From feature_map
        self.product_type: str = feature_map.product_type
        self.features: list[str] = feature_map.features

    def __eq__(self, other: object) -> bool:
        """Use device CID and sub-device number to test equality."""
        if not isinstance(other, VeSyncBaseDevice):
            return NotImplemented
        return bool(other.cid == self.cid and other.sub_device_no == self.sub_device_no)

    def __hash__(self) -> int:
        """Use CID and sub-device number to make device hash."""
        return hash(self.cid + str(self.sub_device_no))

    def __str__(self) -> str:
        """Use device info for string representation of class."""
        return (
            f'Device Name: {self.device_name}, '
            f'Device Type: {self.device_type}, '
            f'SubDevice No.: {self.sub_device_no}'
        )

    def __repr__(self) -> str:
        """Representation of device details."""
        return (
            f'DevClass: {self.__class__.__name__}, '
            f'Product Type: {self.product_type}, '
            f'Name:{self.device_name}, '
            f'Device No: {self.sub_device_no}, '
            f'CID: {self.cid}'
        )

    @property
    def is_on(self) -> bool:
        """Return true if device is on."""
        return self.state.device_status in [DeviceStatus.ON, DeviceStatus.RUNNING]

    @property
    def firmware_update(self) -> bool:
        """Return True if firmware update available.

        This is going to be updated.
        """
        return self.latest_firm_version != self.current_firm_version

    async def set_timer(self, duration: int, action: str | None = None) -> bool:
        """Set timer for device.

        This may not be implemented for all devices. Please open an issue
        if there is an error.

        Args:
            duration (int): Duration in seconds.
            action (str | None): Action to take when timer expires, `DeviceStatus.ON`
                or `DeviceStatus.OFF` ('on' or 'off'). Devices that implement it
                default to the opposite of the current power state when None.
                Purifiers support only 'off'.

        Returns:
            bool: True if successful, False otherwise.
        """
        del duration
        del action
        logger.debug('Not implemented - set_timer')
        return False

    async def get_timer(self) -> Timer | None:  # pylint: disable=useless-return
        """Get timer for device from API and set the `state.timer` attribute.

        This may not be implemented for all devices. Please open an issue
        if there is an error.

        Note:
            This method may not be implemented for all devices. Please
            open an issue if there is an error.
        """
        logger.debug('Not implemented - get_timer')
        return None

    async def clear_timer(self) -> bool:
        """Clear timer for device from API.

        This may not be implemented for all devices. Please open an issue
        if there is an error.

        Returns:
            bool: True if successful, False otherwise.
        """
        logger.debug('Not implemented - clear_timer')
        return False

    def set_state(self, state_attr: str, stat_value: Any) -> None:  # noqa: ANN401
        """Set device state attribute."""
        setattr(self, state_attr, stat_value)

    def get_state(self, state_attr: str) -> Any:  # noqa: ANN401
        """Get device state attribute."""
        return getattr(self.state, state_attr)

    @abstractmethod
    async def get_details(self) -> None:
        """Get device details.

        This method is defined in each device class to contain
        the logic to pull the device state from the API and update
        the device's `state` attribute. The `update()` method should
        be called to update the device state.
        """

    async def update(self) -> None:
        """Update device details."""
        await self.get_details()

    def display(self, state: bool = True) -> None:
        """Print formatted static device info to stdout.

        Args:
            state (bool): If True, include state in display, defaults to True.

        Example:
            The first lines of the output. With `state=True`, the state attributes
            follow.
            ```
            Device Name:.................. Living Room Lamp
            Product Type: ................ bulb
            Model: ....................... ESL100
            Subdevice No: ................ None
            Type: ........................ wifi
            CID: ......................... 1234567890abcdef
            ...
            ```
        """
        # noinspection SpellCheckingInspection
        display_list = [
            ('Device Name:', self.device_name),
            ('Product Type: ', self.product_type),
            ('Model: ', self.device_type),
            ('Subdevice No: ', str(self.sub_device_no)),
            ('Type: ', self.type),
            ('CID: ', self.cid),
            ('Config Module: ', self.config_module),
            ('Connection Type: ', self.connection_type),
            ('Features', self.features),
            ('Last Response: ', self.last_response),
        ]
        if self.uuid is not None:
            display_list.append(('UUID: ', self.uuid))

        for line in display_list:
            print(f'{line[0]:.<30} {line[1]}')  # noqa: T201
        if state:
            self.state.display()

    def to_json(
        self, state: bool = True, indent: bool = True, redact: bool = False
    ) -> str:
        """Return device details as a JSON string.

        The output is not redacted unless `redact` is True, whatever the
        manager's `redact` setting. With `redact=True` the `cid` and
        `device_name` values are replaced by `##_REDACTED_##`. `to_dict()` is
        never redacted.

        Args:
            state (bool): If True, include state in JSON output, defaults to True.
            indent (bool): If True, indent JSON output, defaults to True.
            redact (bool): If True, replace the `cid` and `device_name` values,
                defaults to False.

        Returns:
            str: JSON formatted string of device details.
        """
        return self.to_jsonb(state, indent, redact).decode()

    def to_dict(self, state: bool = True) -> dict[str, Any]:
        """Return device information as a dictionary.

        Args:
            state (bool): If True, include state in dictionary, defaults to True.

        Returns:
            dict[str, Any]: Dictionary containing device information.
        """
        device_dict = {
            'device_name': self.device_name,
            'product_type': self.product_type,
            'model': self.device_type,
            'subdevice_no': str(self.sub_device_no),
            'type': self.type,
            'cid': self.cid,
            'features:': self.features,
            'config_module': self.config_module,
            'connection_type': self.connection_type,
            'last_response': self.last_response,
        }
        state_dict = self.state.to_dict() if state else {}
        return device_dict | state_dict

    def to_jsonb(
        self, state: bool = True, indent: bool = True, redact: bool = False
    ) -> bytes:
        """Return device details as JSON bytes.

        The output is not redacted unless `redact` is True, whatever the
        manager's `redact` setting. With `redact=True` the `cid` and
        `device_name` values are replaced by `##_REDACTED_##`.

        Args:
            state (bool): If True, include state in JSON output, defaults to True.
            indent (bool): If True, indent JSON output, defaults to True.
            redact (bool): If True, replace the `cid` and `device_name` values,
                defaults to False.

        Returns:
            bytes: JSON formatted bytes of device details.

        Example:
            Some of the keys in the output of `to_jsonb(redact=True)`.
            ```
            {
              "device_name": "##_REDACTED_##",
              "product_type": "bulb",
              "model": "ESL100",
              "cid": "##_REDACTED_##",
              ...
            }
            ```
        """
        return_dict = self.to_dict(state=state)
        if redact:
            for key in DEVICE_JSON_REDACT_KEYS:
                if return_dict.get(key):
                    return_dict[key] = DEVICE_JSON_REDACTED_VALUE
        if indent:
            return orjson.dumps(
                return_dict,
                option=orjson.OPT_INDENT_2 | orjson.OPT_NON_STR_KEYS,
            )

        return orjson.dumps(return_dict, option=orjson.OPT_NON_STR_KEYS)


class VeSyncBaseToggleDevice[VS_STATE_T: 'DeviceState'](VeSyncBaseDevice[VS_STATE_T]):
    """Base class for VeSync devices that can be toggled on and off.

    Parameters:
        details (ResponseDeviceDetailsModel): Device details from API call.
        manager (VeSync): Manager object for API calls.
        feature_map (DeviceMapTemplate): Device configuration map, will be specific
            subclass of DeviceMapTemplate based on device type.

    Note:
        Device states are found in the `state` attribute in a subclass of DeviceState
        based on the device type. The `DeviceState` subclass is located in device the
        base_devices module.

        The `last_response` attribute is used to store the last response and error
        information from the API call. See the `pyvesync.utils.errors` module for more
        information.
    """

    __slots__ = ()

    @abstractmethod
    async def toggle_switch(self, toggle: bool | None = None) -> bool:
        """Toggle device power on or off.

        Args:
            toggle (bool | None): True to turn on, False to turn off, None to toggle.

        Returns:
            bool: True if successful, False otherwise.
        """

    async def turn_on(self) -> bool:
        """Turn device on."""
        return await self.toggle_switch(True)

    async def turn_off(self) -> bool:
        """Turn device off."""
        return await self.toggle_switch(False)


type StateField = tuple[str, ReadingInfo]
type Reading = tuple[str, int | float | None, ReadingInfo]


def _status_field(data: object, name: str) -> object:
    """Read a status field from the raw response or its parsed model."""
    return data.get(name) if isinstance(data, dict) else getattr(data, name, None)


def _reading_name(field_name: str) -> str:
    """Convert workMode to work_mode while keeping PM25 and CO2 together."""
    return re.sub(
        r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', '_', field_name
    ).lower()


def _temperature_unit(value: object) -> str | None:
    """Only label recognized temperature codes and names."""
    if isinstance(value, str):
        for scale in TemperatureUnits:
            if value.strip().lower() in (scale.code, scale.label):
                return f'°{scale.code.upper()}'
    return None


class DeviceState:
    """Base dataclass to hold device state.

    Args:
        device (VeSyncBaseDevice): Device object.
        details (ResponseDeviceDetailsModel): Device details from API call.
        feature_map (DeviceMapTemplate): Device configuration map, will be specific
            subclass of DeviceMapTemplate based on device type.

    Attributes:
        active_time (int): Active time of device, defaults to None.
        connection_status (str): Connection status of device.
        device (VeSyncBaseDevice): Device object.
        device_status (str): Device status.
        features (list[str]): Features of device.
        last_update_ts (int): Last update timestamp in UTC, defaults to None.
        timer (Timer | None): Timer running on the device, None if there is none.

    Note:
        This cannot be instantiated directly. It should be inherited by the state class
        of a specific product type.
    """

    __slots__ = (
        '__base_exclusions',
        '_active_time_reported',
        '_categorical_sources',
        '_discovery_values',
        '_exclude_serialization',
        '_measurement_sources',
        '_registered_model',
        '_reported',
        '_state_sources',
        '_timer',
        '_timer_deadline',
        'active_time',
        'connection_status',
        'device',
        'device_status',
        'features',
        'last_update_ts',
    )

    def __init__(
        self,
        device: VeSyncBaseDevice,
        details: ResponseDeviceDetailsModel,
        feature_map: DeviceMapTemplate,
    ) -> None:
        """Initialize device state."""
        self.__base_exclusions: list[str] = [
            'manager',
            'device',
            'state',
            'readings',
        ]
        self._exclude_serialization: list[str] = []
        self.device = device
        self.device_status: str = details.deviceStatus or DeviceStatus.UNKNOWN
        self.connection_status: str = details.connectionStatus or ConnectionStatus.UNKNOWN
        self.features = feature_map.features
        self.last_update_ts: int | None = None
        self._active_time_reported = False
        self.active_time: int | None = None
        self._timer: Timer | None = None
        self._timer_deadline: float | None = None
        self._registered_model: type | None = None
        self._reported: set[str] = set()
        self._state_sources: dict[str, Mapping[str, Any]] = {}
        self._measurement_sources: dict[str, tuple[str, ReadingInfo]] = {}
        self._categorical_sources: dict[str, tuple[str, ...]] = {}
        self._discovery_values: dict[str, int | float | str] = {}

    @property
    def timer(self) -> Timer | None:
        """Return the timer available for device commands."""
        return self._timer

    @timer.setter
    def timer(self, timer: Timer | None) -> None:
        self._timer = timer
        self._timer_deadline = None

    def _bind_timer(self, data: object) -> None:
        """Count down a reported duration without creating a commandable timer."""
        remaining = _status_field(data, 'timerRemain')
        if remaining is None:
            remaining = _status_field(_status_field(data, 'extension'), 'timer_remain')
        if isinstance(remaining, str) and remaining.isdecimal():
            remaining = int(remaining)
        if isinstance(remaining, int) and not isinstance(remaining, bool):
            self._timer_deadline = time.monotonic() + remaining
        elif self._timer_deadline is not None:
            # An omitted countdown must not revive an older command timer.
            self._timer_deadline = 0

    def _timer_remaining(self) -> int:
        if self._timer_deadline is not None:
            return math.ceil(self._timer_deadline - time.monotonic())
        if self.timer is not None and self.timer.running:
            return self.timer.time_remaining
        return 0

    def set_active_time(self, value: int | None) -> None:
        """Keep legacy zero defaults separate from a reported active time."""
        self._active_time_reported = value is not None
        self.active_time = value or 0

    def set_measurement_sources(self, result: object, *, raw: dict | None = None) -> None:
        """Bind marked fields from a status response or a model backed by live state."""
        if not is_dataclass(result):
            raise TypeError('Expected a status dataclass')
        self._bind_timer(raw if raw is not None else result)
        self._reported.clear()
        self._state_sources.clear()
        self._measurement_sources.clear()
        self._categorical_sources.clear()
        self._discovery_values.clear()
        if isinstance(result, type):
            self._registered_model = result
            for item in fields(result):
                self._bind_field(item.name, item.metadata, None, result)
        else:
            self._bind_response(result, raw, root=True)

    def mark_setting_updated(self, *names: str) -> None:
        """Rebind live settings after a successful command updates their values."""
        if self._registered_model is None:
            return
        for item in fields(self._registered_model):
            meta = item.metadata
            name = meta.get('name') or _reading_name(item.name)
            if meta.get('kind') == 'setting' and name in names:
                self._state_sources[name] = meta

    def bind_nested_readings(self, result: object) -> None:
        """Refresh a nested group after a command without resetting other readings."""
        self._bind_response(result, None, root=False)

    def _bind_response(self, result: object, raw: dict | None, *, root: bool) -> None:
        if not is_dataclass(result) or isinstance(result, type):
            return
        for item in fields(result):
            meta = item.metadata
            value = getattr(result, item.name)
            child = None
            if value is None:
                if (
                    type(result) is not self._registered_model
                    or meta.get('kind') != 'setting'
                ):
                    continue
                name = meta.get('name') or _reading_name(item.name)
                if raw is not None and getattr(self, name, None) is not None:
                    continue
            else:
                if raw is not None:
                    child = raw.get(meta.get('alias', item.name), raw.get(item.name))
                    if child is None:
                        continue
                if root:
                    self._reported.add(item.name)
            self._bind_field(item.name, meta, value, result)
            if meta.get('nested') and (raw is None or isinstance(child, dict)):
                self._bind_response(value, child, root=False)

    def _bind_field(
        self, field_name: str, meta: Mapping[str, Any], value: object, result: object
    ) -> None:
        if not ('categorical' in meta or 'measurement' in meta or 'kind' in meta):
            return
        name = (
            meta.get('categorical')
            or meta.get('measurement')
            or meta.get('name')
            or _reading_name(field_name)
        )
        if (
            not meta.get('source')
            and isinstance(value, (int, float, str))
            and inspect.getattr_static(self, name, None) is None
        ):
            self._discovery_values[name] = value
        if 'categorical' in meta:
            self._categorical_sources[name] = meta['options']
            return
        if meta.get('unit_from'):
            unit = _temperature_unit(getattr(result, meta['unit_from'], None))
            if unit:
                if 'measurement' in meta:
                    meta = {**meta, 'info': {**meta['info'], 'unit': unit}}
                else:
                    meta = {**meta, 'unit': unit}
        if 'measurement' in meta:
            self._measurement_sources[name] = (meta.get('source') or name, meta['info'])
        else:
            self._state_sources[name] = meta

    def _capability(self, name: str) -> object:
        """Read current device options, including options defined by the state."""
        try:
            return getattr(self.device, name)
        except AttributeError:
            return getattr(self, name, None)

    def _state_fields(self) -> Iterator[StateField]:
        for name, meta in self._state_sources.items():
            if (
                'requires_feature' in meta
                and meta['requires_feature'] not in self.features
            ):
                continue
            if 'requires' in meta and not self._capability(meta['requires']):
                continue
            info = cast(
                'ReadingInfo',
                {key: meta[key] for key in ReadingInfo.__annotations__ if key in meta},
            )
            if 'writable_feature' in meta:
                info['writable'] = meta['writable_feature'] in self.features
            if 'writable_from' in meta:
                info['writable'] = bool(self._capability(meta['writable_from']))
            options = (
                self._capability(meta['options_from'])
                if 'options_from' in meta
                else meta.get('options')
            )
            if options and isinstance(options, Iterable):
                info['options'] = list(options)
            yield name, info
        if self._active_time_reported:
            yield 'active_time', status()
        if isinstance(self.device, VeSyncBaseToggleDevice) and self.device_status in (
            DeviceStatus.ON,
            DeviceStatus.OFF,
        ):
            yield 'device_status', setting(ON_OFF)

    @property
    def readings(self) -> dict[str, ReadingDescriptor]:
        """Return fresh descriptors for available readings and controls."""
        result: dict[str, ReadingDescriptor] = {}
        for name, info in self._state_fields():
            value = getattr(self, name, self._discovery_values.get(name))
            if value is None or (isinstance(value, float) and not math.isfinite(value)):
                continue
            result[name] = ReadingDescriptor(value=value, **info)
        remaining = self._timer_remaining()
        if remaining > 0:
            timer_info: ReadingInfo = status(unit='s')
            result['timer_remaining'] = ReadingDescriptor(value=remaining, **timer_info)
        for name, value, info in self._readings():
            if value is None or (isinstance(value, float) and not math.isfinite(value)):
                continue
            result[name] = ReadingDescriptor(value=value, **info)
        for name, category, options in self._categories():
            result[name] = {'value': category, 'kind': 'category', 'options': options}
        return result

    def __str__(self) -> str:
        """Return device state as string."""
        return (
            f'{self.device.device_name}, {self.device.product_type}, '
            f'Device Status:{self.device_status}, '
            f'Connection Status: {self.connection_status}'
        )

    def __repr__(self) -> str:
        """Return device state as string."""
        return (
            f'{self.device.device_name}, Device Status:{self.device_status}, '
            f'Connection Status: {self.connection_status}'
        )

    def update_ts(self) -> None:
        """Update last update timestamp as UTC timestamp."""
        self.last_update_ts = int(dt.now(tz=UTC).timestamp())

    @staticmethod
    def __predicate(attr: Any) -> bool:  # noqa: ANN401
        """Check if attribute should be serialized."""
        return (
            callable(attr)
            or inspect.ismethod(attr)
            or inspect.isbuiltin(attr)
            or inspect.isfunction(attr)
            or inspect.isroutine(attr)
            or inspect.isclass(attr)
        )

    def _serialize(self) -> dict[str, Any]:
        """Get dictionary of state attributes."""
        state_dict: dict[str, Any] = {}
        excluded = {*self.__base_exclusions, *self._exclude_serialization}
        for attr_name in dir(self):
            if attr_name.startswith('_') or attr_name in excluded:
                continue
            try:
                attr_value = getattr(self, attr_name)
            except AttributeError:
                continue
            if not self.__predicate(attr_value):
                state_dict[attr_name] = attr_value
        return state_dict

    def to_json(self, indent: bool = False) -> str:
        """Dump state to JSON string.

        Args:
            indent (bool): If True, indent JSON output, defaults to False.

        Returns:
            str: JSON formatted string of device state.
        """
        return self.to_jsonb(indent=indent).decode()

    def to_jsonb(self, indent: bool = False) -> bytes:
        """Convert state to JSON bytes."""
        if indent:
            return orjson.dumps(
                self._serialize(), option=orjson.OPT_NON_STR_KEYS | orjson.OPT_INDENT_2
            )
        return orjson.dumps(self._serialize(), option=orjson.OPT_NON_STR_KEYS)

    def to_dict(self) -> dict[str, Any]:
        """Convert state to dictionary."""
        return self._serialize()

    def as_tuple(self) -> tuple[tuple[str, Any], ...]:
        """Convert state to tuple of (name, value) tuples."""
        return tuple((k, v) for k, v in self._serialize().items())

    def display(self) -> None:
        """Print formatted state to stdout."""
        for name, val in self._serialize().items():
            print(f'{name:.<30} {val}')  # noqa: T201

    def _readings(self) -> Iterator[Reading]:
        for name, (source, info) in self._measurement_sources.items():
            value = getattr(self, source, self._discovery_values.get(name))
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                yield name, value, info

    def _categories(self) -> Iterator[tuple[str, str | int, list[str | int]]]:
        for name, options in self._categorical_sources.items():
            value = getattr(self, name, self._discovery_values.get(name))
            if isinstance(value, (str, int)):
                yield name, value, list(options)
