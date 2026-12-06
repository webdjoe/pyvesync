"""Unit tests for pyvesync.device_container.DeviceContainer."""

from unittest.mock import patch

import pytest

from pyvesync import VeSync
from pyvesync.device_container import DeviceContainer
from pyvesync.models.vesync_models import (
    ResponseDeviceDetailsModel,
    ResponseDeviceListModel,
)

from call_json import ALL_DEVICE_MAP_DICT, DeviceList
from defaults import TestDefaults

SETUP_ENTRY = 'ESW15-USA'


def _add_device(manager: VeSync, name: str, cid: str) -> None:
    """Add an outlet with the given name and cid to the manager's container."""
    config = DeviceList.device_list_item(ALL_DEVICE_MAP_DICT[SETUP_ENTRY])
    config['deviceName'] = name
    config['cid'] = cid
    manager.devices.add_device_from_model(
        ResponseDeviceDetailsModel.from_dict(config), manager
    )


@pytest.fixture
def manager():
    """Return a manager whose container holds devices with similar names."""
    vs = VeSync(TestDefaults.email, TestDefaults.password)
    for idx, name in enumerate(
        ['Living Room', 'Bedroom Fan', 'Basement Fan', 'Lamp', 'Light']
    ):
        _add_device(vs, name, f'{TestDefaults.cid(SETUP_ENTRY)}{idx}')
    return vs


@pytest.mark.parametrize(
    'query',
    ['living room', 'LIVING ROOM', 'Living-Room', 'livingroom', ' living_room '],
)
def test_fuzzy_ignores_case_and_punctuation(manager, query):
    """Fuzzy lookup ignores case, spaces and punctuation."""
    device = manager.devices.get_by_name(query, fuzzy=True)
    assert device is not None
    assert device.device_name == 'Living Room'


@pytest.mark.parametrize(
    'name', ['Bedroom Fan', 'Basement Fan', 'Lamp', 'Light']
)
def test_fuzzy_returns_the_matching_device(manager, name):
    """Names that share capital letters are not confused with each other."""
    device = manager.devices.get_by_name(name.lower(), fuzzy=True)
    assert device is not None
    assert device.device_name == name


def test_fuzzy_no_match_returns_none(manager):
    """A fuzzy lookup for a name that isn't there returns None."""
    assert manager.devices.get_by_name('Kitchen', fuzzy=True) is None
    assert manager.devices.get_by_name('', fuzzy=True) is None


def test_exact_lookup_is_case_sensitive(manager):
    """Without fuzzy, only the exact name matches."""
    assert manager.devices.get_by_name('Living Room').device_name == 'Living Room'
    assert manager.devices.get_by_name('living room') is None


def _device_list(*configs: dict) -> ResponseDeviceListModel:
    """Build a device list response holding the given device configs."""
    return ResponseDeviceListModel.from_dict(
        {
            'code': 0,
            'msg': 'Success',
            'traceId': TestDefaults.trace_id,
            'result': {
                'list': list(configs),
                'total': len(configs),
                'pageSize': 100,
                'pageNo': 1,
            },
        }
    )


def _config(setup_entry: str, cid: str, sub_device_no: int | None = None) -> dict:
    """Return a device list item for a setup entry with the given cid."""
    config = DeviceList.device_list_item(ALL_DEVICE_MAP_DICT[setup_entry])
    config['cid'] = cid
    if sub_device_no is not None:
        config['subDeviceNo'] = sub_device_no
    return config


def test_refresh_does_not_rebuild_existing_devices():
    """A device already in the container is not constructed again."""
    vs = VeSync(TestDefaults.email, TestDefaults.password)
    device_list = _device_list(
        _config(SETUP_ENTRY, 'cid-one'), _config(SETUP_ENTRY, 'cid-two')
    )
    vs.process_devices(device_list)
    existing = set(map(id, vs.devices))
    with patch.object(
        DeviceContainer,
        '_build_device_instance',
        autospec=True,
        side_effect=DeviceContainer._build_device_instance,
    ) as build:
        for _ in range(3):
            vs.process_devices(device_list)
    assert build.call_count == 0
    assert set(map(id, vs.devices)) == existing


def test_refresh_adds_only_new_devices():
    """A refresh builds the devices that are new and keeps the others."""
    vs = VeSync(TestDefaults.email, TestDefaults.password)
    vs.process_devices(_device_list(_config(SETUP_ENTRY, 'cid-one')))
    first = next(iter(vs.devices))
    with patch.object(
        DeviceContainer,
        '_build_device_instance',
        autospec=True,
        side_effect=DeviceContainer._build_device_instance,
    ) as build:
        vs.process_devices(
            _device_list(
                _config(SETUP_ENTRY, 'cid-one'), _config(SETUP_ENTRY, 'cid-two')
            )
        )
    assert build.call_count == 1
    assert {dev.cid for dev in vs.devices} == {'cid-one', 'cid-two'}
    assert any(dev is first for dev in vs.devices)


def test_sub_devices_with_one_cid_are_each_added():
    """Sub-devices that share a cid are separate devices."""
    vs = VeSync(TestDefaults.email, TestDefaults.password)
    device_list = _device_list(
        _config('ESO15-TB', 'cid-outdoor', 1), _config('ESO15-TB', 'cid-outdoor', 2)
    )
    vs.process_devices(device_list)
    vs.process_devices(device_list)
    assert sorted(dev.sub_device_no for dev in vs.devices) == [1, 2]
