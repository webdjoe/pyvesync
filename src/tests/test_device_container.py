"""Unit tests for pyvesync.device_container.DeviceContainer name lookup."""

import pytest

from pyvesync import VeSync
from pyvesync.models.vesync_models import ResponseDeviceDetailsModel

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
