"""
This tests all requests made by outlet devices.

All tests inherit from the TestBase class which contains the fixtures
and methods needed to run the tests.

The tests are automatically parametrized by `pytest_generate_tests` in
conftest.py. The two methods that are parametrized are `test_details`
and `test_methods`. The class variables are used to build the list of
devices, test methods and arguments.

The `helpers.call_api` method is patched to return a mock response.
The method, endpoint, headers and json arguments are recorded
in YAML files in the api directory, categorized in folders by
module and files by the class name.

The default is to record requests that do not exist and compare requests
that already exist. If the API changes, set the overwrite argument to True
in order to overwrite the existing YAML file with the new request.

See Also
--------
`utils.TestBase` - Base class for all tests, containing mock objects
`confest.pytest_generate_tests` - Parametrizes tests based on
    method names & class attributes
`call_json_outlets` - Contains API responses
"""

import pytest
import logging
from datetime import UTC, datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo
import pyvesync.const as const
from pyvesync.base_devices.outlet_base import VeSyncOutlet
from pyvesync.device_map import get_device_config
from pyvesync.devices.vesyncoutlet import (
    VeSyncBSDOGPlug,
    VeSyncOutletWHOGPlug,
    energy_history_bounds,
)
from pyvesync.models.vesync_models import ResponseDeviceDetailsModel
from base_test_cases import TestBase
from utils import assert_test, parse_args
import call_json
import call_json_outlets
from call_json import ALL_DEVICE_MAP_DICT, DeviceList
from defaults import build_bypass_v2_response

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

OUTLET_DEV_TYPES = call_json_outlets.OUTLETS
POWER_METHODS = ['get_energy_update']
OUTLET_PARAMS = [[dev, method] for dev in OUTLET_DEV_TYPES for method in POWER_METHODS]

# Fixed clock for energy history requests, so the recorded fromDay/toDay don't change.
FROZEN_NOW = datetime(2023, 10, 19, 12, 0, tzinfo=ZoneInfo('America/New_York'))


class TestOutlets(TestBase):
    """Outlets testing class.

    This class tests outlets device details and methods. The methods are
    parametrized from the class variables using `pytest_generate_tests`.
    The call_json_outlets module contains the responses for the API requests.
    The device is instantiated from the details provided by
    `call_json.DeviceList.device_list_item()`. Inherits from `utils.TestBase`.

    Instance Attributes
    -------------------
    self.manager : VeSync
        Instantiated VeSync object
    self.mock_api : Mock
        Mock with patched `helpers.call_api` method
    self.caplog : LogCaptureFixture
        Pytest fixture for capturing logs

    Class Attributes
    ---------------
    device : str
        Name of device type - outlets
    outlets : list
        List of device types for outlets, this variable is named
        after the device variable value
    base_methods : List[List[str, Dict[str, Any]]]
        List of common methods for all devices
    device_methods : Dict[List[List[str, Dict[str, Any]]]]
        Dictionary of methods specific to device types

    Methods
    --------
    test_details()
        Test the device details API request and response
    test_methods()
        Test device methods API request and response

    Examples
    --------
    >>> device = 'outlets'
    >>> outlets = ['ESW01-USA', 'ESW01-EU', 'ESW01-AU']
    >>> base_methods = [['turn_on'], ['turn_off'], ['update']]
    >>> device_methods = {
        'dev_type': [['method1'], ['method2', {'kwargs': 'value'}]]
        }

    """

    device = 'outlets'
    outlets = call_json_outlets.OUTLETS
    base_methods = [
        ['turn_on'],
        ['turn_off']
    ]
    device_methods = {
        'ESW15-USA': [
            ['turn_on_nightlight'],
            ['turn_off_nightlight'],
            ['get_weekly_energy'],
            ['get_monthly_energy'],
            ['get_yearly_energy']
        ],
        'wifi-switch-1.3': [
            ['get_weekly_energy'],
            ['get_monthly_energy'],
            ['get_yearly_energy']
        ],
        # 'ESW03-USA': [
        #     ['get_weekly_energy'],
        #     ['get_monthly_energy'],
        #     ['get_yearly_energy']
        # ],
        'ESW01-EU': [
            ['get_weekly_energy'],
            ['get_monthly_energy'],
            ['get_yearly_energy']
        ],
        'ESO15-TB': [
            ['get_weekly_energy'],
            ['get_monthly_energy'],
            ['get_yearly_energy']
        ],
        'WHOGPLUG': [
            ['get_weekly_energy'],
            ['get_monthly_energy'],
            ['get_yearly_energy']
        ]
    }

    def test_details(self, setup_entry, method):
        """Test the device details API request and response.

        This method is automatically parametrized by `pytest_generate_tests`
        based on class variables `device` (name of device type - outlets),
        device name (outlets) list of device types.

        Example:
            >>> device = 'outlets'
            >>> outlets = ['ESW01-USA', 'ESW01-EU', 'ESW01-AU']

        See Also
        --------
        `utils.TestBase` class docstring
        `call_json_outlets` module docstring

        Notes
        ------
        The device is instantiated using the `call_json.DeviceList.device_list_item()`
        method. The device details contain the default values set in `utils.Defaults`
        """        # Get response for device details
        details_response = call_json_outlets.DETAILS_RESPONSES[setup_entry]
        if callable(details_response):
            response_dict = details_response()
        else:
            response_dict = details_response
        self.mock_api.return_value = response_dict, 200
        # Get device configuration
        outlet_obj = self.get_device("outlets", setup_entry)
        assert isinstance(outlet_obj, VeSyncOutlet)

        # Call get_details() directly
        method_call = getattr(outlet_obj, method)
        self.run_in_loop(method_call)

        # Parse arguments from mock_api call into dictionary
        all_kwargs = parse_args(self.mock_api)

        # Set both write_api and overwrite to True to update YAML files
        assert assert_test(
            method_call,
            all_kwargs,
            setup_entry,
            write_api=self.write_api,
            overwrite=self.overwrite,
        )

        # Test bad responses
        self.mock_api.reset_mock()
        if setup_entry == 'wifi-switch-1.3':
            self.mock_api.return_value = (None, 400)
        else:
            self.mock_api.return_value = call_json.DETAILS_BADCODE, 200
        self.run_in_loop(outlet_obj.get_details)
        assert 'details' in self.caplog.text

    def test_methods(self, setup_entry: str, method):
        """Test device methods API request and response.

        This method is automatically parametrized by `pytest_generate_tests`
        based on class variables `device` (name of device type - outlets),
        device name (outlets) list of device types, `base_methods` - list of
        methods for all devices, and `device_methods` - list of methods for
        each device type.

        Example:
            >>> base_methods = [['turn_on'], ['turn_off'], ['update']]
            >>> device_methods = {
                'dev_type': [['method1'], ['method2', {'kwargs': 'value'}]]
                }

        Notes
        -----
        The response can be a callable that accepts the `kwargs` argument to
        sync the device response with the API response. In some cases the API
        returns data from the method call, such as `get_yearly_energy`, in other cases the
        API returns a simple confirmation the command was successful.

        See Also
        --------
        `TestBase` class method
        `call_json_outlets` module

        """        # Get method name and kwargs from method fixture
        method_name = method[0]
        if len(method) == 2 and isinstance(method[1], dict):
            method_kwargs = method[1]
        else:
            method_kwargs = {}

        # Set return value for call_api based on METHOD_RESPONSES
        method_response = call_json_outlets.METHOD_RESPONSES[setup_entry][method_name]
        if callable(method_response):
            if method_kwargs:
                resp_dict = method_response(**method_kwargs)
            else:
                resp_dict = method_response()
        else:
            resp_dict = method_response
        self.mock_api.return_value = resp_dict, 200
        # Get device configuration

        outlet_obj = self.get_device("outlets", setup_entry)
        assert isinstance(outlet_obj, VeSyncOutlet)

        # Get method from device object
        method_call = getattr(outlet_obj, method[0])

        # Ensure method runs based on device configuration
        if method[0] == 'turn_on':
            outlet_obj.state.device_status = const.DeviceStatus.OFF
        elif method[0] == 'turn_off':
            outlet_obj.state.device_status = const.DeviceStatus.ON

        # Call method with kwargs if present. Energy history requests depend on
        # the current time, so freeze the clock for them.
        with patch(
            'pyvesync.devices.vesyncoutlet.datetime', wraps=datetime
        ) as mock_datetime:
            mock_datetime.now.return_value = FROZEN_NOW
            if method_kwargs:
                self.run_in_loop(method_call, **method_kwargs)
            else:
                self.run_in_loop(method_call)

        # Parse arguments from mock_api call into dictionary
        all_kwargs = parse_args(self.mock_api)

        # Assert request matches recorded request or write new records
        assert assert_test(
            method_call, all_kwargs, setup_entry, self.write_api, self.overwrite
        )

        # Test bad responses
        self.mock_api.reset_mock()
        if setup_entry == 'wifi-switch-1.3':
            self.mock_api.return_value = (None, 400)
        else:
            self.mock_api.return_value = call_json.DETAILS_BADCODE, 200
        if method[0] == 'turn_on':
            outlet_obj.state.device_status = const.DeviceStatus.OFF
        if method[0] == 'turn_off':
            outlet_obj.state.device_status = const.DeviceStatus.ON
        if 'energy' in method[0]:
            return
        bad_return = self.run_in_loop(method_call)
        assert bad_return is False

    @pytest.mark.parametrize('setup_entry', [d for d in OUTLET_DEV_TYPES])
    def test_power(self, setup_entry):
        """Test outlets power history methods."""
        outlet_obj = self.get_device("outlets", setup_entry)
        assert isinstance(outlet_obj, VeSyncOutlet)
        if not outlet_obj.supports_energy:
            pytest.skip(f"{setup_entry} does not support energy monitoring.")

        if not outlet_obj.supports_energy_history:
            self.run_in_loop(outlet_obj.update_energy)
            assert self.mock_api.call_count == 0
            assert outlet_obj.state.weekly_history is None
            assert outlet_obj.state.monthly_history is None
            assert outlet_obj.state.yearly_history is None
            return

        self.mock_api.side_effect = [
            (dict(call_json_outlets.METHOD_RESPONSES[setup_entry]['get_weekly_energy']), 200),
            (dict(call_json_outlets.METHOD_RESPONSES[setup_entry]['get_monthly_energy']), 200),
            (dict(call_json_outlets.METHOD_RESPONSES[setup_entry]['get_yearly_energy']), 200),

        ]

        self.run_in_loop(outlet_obj.update_energy)
        assert self.mock_api.call_count == 3
        assert outlet_obj.state.weekly_history is not None
        assert outlet_obj.state.monthly_history is not None
        assert outlet_obj.state.yearly_history is not None
        self.mock_api.reset_mock()
        if setup_entry == 'wifi-switch-1.3':
            self.mock_api.return_value = (None, 400)
        else:
            self.mock_api.return_value = call_json.DETAILS_BADCODE, 200

    def test_energy_time_zone_fallback(self):
        """An unknown account time zone falls back to UTC for energy history."""
        outlet_obj = self.get_device("outlets", "WHOGPLUG")
        self.manager.time_zone = 'Not/A_Zone'
        assert outlet_obj._energy_time_zone() is UTC
        self.manager.time_zone = 'Europe/Berlin'
        assert outlet_obj._energy_time_zone() == ZoneInfo('Europe/Berlin')

    def test_wyzyogminiplug_uses_whog_requests(self):
        """A WYZYOGMINIPLUG is a WHOG plug and reads `getOutletStatus` (issue #633)."""
        item = DeviceList.device_list_item(ALL_DEVICE_MAP_DICT['WHOGPLUG'])
        item |= {
            'deviceType': 'WYZYOGMINIPLUG',
            'configModule': 'ZY_WFBO_OTL_WYZYOGMINIPLUG_UN',
        }
        self.manager.devices.clear()
        self.manager.devices.add_device_from_model(
            ResponseDeviceDetailsModel.from_dict(item), self.manager
        )
        outlet = self.manager.devices.outlets[0]
        assert type(outlet) is VeSyncOutletWHOGPlug

        self.mock_api.return_value = (
            build_bypass_v2_response(inner_result=call_json_outlets.WYZYOGMINIPLUG_STATUS),
            200,
        )
        self.run_in_loop(outlet.get_details)
        assert self.mock_api.call_count == 1
        sent = parse_args(self.mock_api)['json_object']['payload']
        assert sent['method'] == 'getOutletStatus'
        assert outlet.state.connection_status == const.ConnectionStatus.ONLINE
        assert outlet.state.device_status == const.DeviceStatus.ON
        assert outlet.state.voltage == 241.32
        assert outlet.state.power == 347.0
        assert outlet.state.current == 1.4373
        assert outlet.state.energy == 1.1707

    def test_wyzyog_hwplug16a_uses_whog_requests(self):
        """A WYZYOG-HWPLUG16A is a WHOG plug and reads `getOutletStatus` (issue #553)."""
        item = DeviceList.device_list_item(ALL_DEVICE_MAP_DICT['WHOGPLUG'])
        item |= {
            'deviceType': 'WYZYOG-HWPLUG16A',
            'configModule': 'ZY_WFBO_OTL_WYZYOG-HWPLUG16A_UN',
        }
        self.manager.devices.clear()
        self.manager.devices.add_device_from_model(
            ResponseDeviceDetailsModel.from_dict(item), self.manager
        )
        assert len(self.manager.devices.outlets) == 1
        outlet = self.manager.devices.outlets[0]
        assert type(outlet) is VeSyncOutletWHOGPlug

        self.mock_api.return_value = (
            build_bypass_v2_response(
                inner_result=call_json_outlets.WYZYOG_HWPLUG16A_STATUS
            ),
            200,
        )
        self.run_in_loop(outlet.get_details)
        assert self.mock_api.call_count == 1
        sent = parse_args(self.mock_api)['json_object']['payload']
        assert sent['method'] == 'getOutletStatus'
        assert outlet.state.connection_status == const.ConnectionStatus.ONLINE
        assert outlet.state.device_status == const.DeviceStatus.ON
        assert outlet.state.voltage == 232.5
        assert outlet.state.power == 47.9
        assert outlet.state.current == 0.206
        assert outlet.state.energy == 1025.06

    def test_hwplug16a_types_stay_bsdog(self):
        """The look-alike BSDOG types HWPLUG16A and HWPLUG16 are not part of #553."""
        for device_type in ('HWPLUG16A', 'HWPLUG16'):
            config = get_device_config(device_type)
            assert config is not None
            assert config.class_name == 'VeSyncBSDOGPlug'
            assert config.setup_entry == 'BSDOG01'

    def test_whogplug_s_module_uses_bsdog_requests(self):
        """A WHOGPLUG on WH_WFBO_OTL_S_WHOGPLUG_UN is a BSDOG plug (issue #599)."""
        item = DeviceList.device_list_item(ALL_DEVICE_MAP_DICT['WHOGPLUG'])
        item |= {
            'deviceType': 'WHOGPLUG',
            'configModule': 'WH_WFBO_OTL_S_WHOGPLUG_UN',
        }
        self.manager.devices.clear()
        self.manager.devices.add_device_from_model(
            ResponseDeviceDetailsModel.from_dict(item), self.manager
        )
        assert len(self.manager.devices.outlets) == 1
        outlet = self.manager.devices.outlets[0]
        assert type(outlet) is VeSyncBSDOGPlug
        assert outlet.supports_energy
        assert not outlet.supports_energy_history

        self.mock_api.return_value = (
            build_bypass_v2_response(inner_result=call_json_outlets.WHOGPLUG_S_PROPERTY),
            200,
        )
        self.run_in_loop(outlet.get_details)
        assert self.mock_api.call_count == 1
        sent = parse_args(self.mock_api)['json_object']['payload']
        assert sent['method'] == 'getProperty'
        assert outlet.state.connection_status == const.ConnectionStatus.ONLINE
        assert outlet.state.device_status == const.DeviceStatus.OFF
        assert outlet.state.voltage == 243.3
        assert outlet.state.power == 0

        self.mock_api.reset_mock()
        self.caplog.clear()
        self.run_in_loop(outlet.update_energy)
        assert self.mock_api.call_count == 0
        assert not [r for r in self.caplog.records if r.levelno >= logging.WARNING]

    def test_whogplug_other_modules_stay_whog(self):
        """WHOGPLUG on DM_WFBO_OTL_WHOGPLUG_UN or an unknown module stays WHOG (#599)."""
        for config_module in ('DM_WFBO_OTL_WHOGPLUG_UN', 'NOT_A_CONFIG_MODULE', None):
            config = get_device_config('WHOGPLUG', config_module)
            assert config is not None
            assert config.class_name == 'VeSyncOutletWHOGPlug'
            assert config.setup_entry == 'WHOGPLUG'

    def test_bsdog02_registry_module_uses_whog_requests(self):
        """A BSDOG02 on BS_WFBO_OTL_BSDOG02_UN is a WHOG plug in the app (#627)."""
        item = DeviceList.device_list_item(ALL_DEVICE_MAP_DICT['BSDOG01'])
        item |= {'deviceType': 'BSDOG02', 'configModule': 'BS_WFBO_OTL_BSDOG02_UN'}
        self.manager.devices.clear()
        self.manager.devices.add_device_from_model(
            ResponseDeviceDetailsModel.from_dict(item), self.manager
        )
        outlet = self.manager.devices.outlets[0]
        assert type(outlet) is VeSyncOutletWHOGPlug
        assert outlet.supports_energy_history

        # WHOGPLUG capture response: no capture exists for this module.
        self.mock_api.return_value = (call_json_outlets.DETAILS_RESPONSES['WHOGPLUG'], 200)
        self.run_in_loop(outlet.get_details)
        sent = parse_args(self.mock_api)['json_object']['payload']
        assert sent['method'] == 'getOutletStatus'
        assert outlet.state.connection_status == const.ConnectionStatus.ONLINE
        assert outlet.state.voltage == call_json_outlets.OUTLET_DETAILS['WHOGPLUG']['voltage']

    def test_bsdog02_other_modules_stay_bsdog(self):
        """BSDOG02 on BS_WFBO_OTL_S_BSDOG02_UN or an unknown module stays BSDOG (#627)."""
        for config_module in ('BS_WFBO_OTL_S_BSDOG02_UN', 'NOT_A_CONFIG_MODULE', None):
            config = get_device_config('BSDOG02', config_module)
            assert config is not None
            assert config.class_name == 'VeSyncBSDOGPlug'
            assert config.setup_entry == 'BSDOG01'


class TestEnergyHistoryBounds:
    """fromDay/toDay for WHOGPLUG getEnergyHistory, as the VeSync app computes them.

    toDay is midnight UTC on the local date, using the standard UTC offset
    (no DST). fromDay is 6 days (week) or 29 days (month) earlier.
    """

    WEEK = const.ENERGY_HISTORY_OFFSET_WHOGPLUG[const.EnergyIntervals.WEEK]
    MONTH = const.ENERGY_HISTORY_OFFSET_WHOGPLUG[const.EnergyIntervals.MONTH]
    BERLIN = ZoneInfo('Europe/Berlin')
    NEW_YORK = ZoneInfo('America/New_York')

    def test_matches_capture(self):
        """The WHOGPLUG capture (Europe/Berlin) returned buckets 1697155200..1697673600."""
        now = datetime(2023, 10, 19, 10, 0, tzinfo=self.BERLIN)
        assert energy_history_bounds(now, self.WEEK) == (1697155200, 1697673600)

    def test_month(self):
        """The month window is 29 days, so 30 daily buckets."""
        now = datetime(2023, 10, 19, 10, 0, tzinfo=self.BERLIN)
        assert energy_history_bounds(now, self.MONTH) == (1695168000, 1697673600)

    def test_dst_uses_standard_offset(self):
        """During DST, 00:30 local time is still the previous day, like the app."""
        now = datetime(2023, 10, 19, 0, 30, tzinfo=self.BERLIN)  # CEST
        assert energy_history_bounds(now, self.WEEK)[1] == 1697587200  # 2023-10-18

    def test_standard_time(self):
        """Outside DST, 00:30 local time is already the new day."""
        now = datetime(2023, 12, 1, 0, 30, tzinfo=self.BERLIN)  # CET
        assert energy_history_bounds(now, self.WEEK)[1] == 1701388800  # 2023-12-01

    def test_negative_offset(self):
        """Time zones west of UTC use the local date, not the UTC date."""
        now = datetime(2023, 10, 19, 22, 0, tzinfo=self.NEW_YORK)  # 02:00Z Oct 20
        assert energy_history_bounds(now, self.WEEK)[1] == 1697673600  # 2023-10-19
