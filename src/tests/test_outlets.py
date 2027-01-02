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
    thing_model_daily_energy,
    thing_model_energy_bounds,
)
from pyvesync.models.outlet_models import (
    ELECConsumeRecord,
    ResponseELECConsumeByPeriod,
    ResponseEnergyResult,
)
from pyvesync.models.vesync_models import ResponseDeviceDetailsModel
from base_test_cases import TestBase
from utils import assert_test, parse_args
import call_json
import call_json_outlets
from call_json import ALL_DEVICE_MAP_DICT, DeviceList
from defaults import build_bypass_v1_response, build_bypass_v2_response

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

OUTLET_DEV_TYPES = call_json_outlets.OUTLETS
POWER_METHODS = ['get_energy_update']
OUTLET_PARAMS = [[dev, method] for dev in OUTLET_DEV_TYPES for method in POWER_METHODS]

# Fixed clock for energy history requests, so the recorded fromDay/toDay don't change.
FROZEN_NOW = datetime(2023, 10, 19, 12, 0, tzinfo=ZoneInfo('America/New_York'))

# The WYSMTOD16A getELECConsumeByPeriod capture (Dev Info ZY_WFBO_OTL_WYSMTOD16A_UN,
# app 5.1.50). Its startTs/endTs are a hand-repair typo, 100,000,000 too low; these
# are the corrected values. CAPTURE_NOW is endTs, 20:54:15 CEST.
CAPTURE_NOW = datetime.fromtimestamp(1715280855, ZoneInfo('Europe/Oslo'))
CAPTURE_MIDNIGHT = 1715205600
CAPTURE_KEYS = {
    'acceptLanguage', 'accountID', 'cid', 'clientInfo', 'clientType',
    'clientVersion', 'configModule', 'debugMode', 'method', 'osInfo',
    'subDeviceNo', 'terminalId', 'timeZone', 'token', 'traceId',
    'userCountryCode', 'deviceId', 'configModel', 'endTs', 'startTs',
}

# getELECConsumePerMonthLastYear results that are malformed in one month. Each starts
# with a valid capture month, so a partial year would show.
YEAR_CAPTURE_MONTH = call_json_outlets.WHOPLUG_YEAR_ENERGY_HISTORY['ELECConsumeList'][-1]
YEAR_MALFORMED_RESULTS = {
    'result_null': None,
    'result_string': 'error',
    'list_null': {'ELECConsumeList': None},
    'row_string': {'ELECConsumeList': [YEAR_CAPTURE_MONTH, '2023-10']},
    'row_null': {'ELECConsumeList': [YEAR_CAPTURE_MONTH, None]},
    'no_month': {'ELECConsumeList': [YEAR_CAPTURE_MONTH, {'ELECConsume': 0.0281}]},
    'no_energy': {'ELECConsumeList': [YEAR_CAPTURE_MONTH, {'month': '2023-11'}]},
    'energy_null': {
        'ELECConsumeList': [YEAR_CAPTURE_MONTH, {'month': '2023-11', 'ELECConsume': None}]
    },
    'energy_text': {
        'ELECConsumeList': [YEAR_CAPTURE_MONTH, {'month': '2023-11', 'ELECConsume': 'n/a'}]
    },
    'month_null': {
        'ELECConsumeList': [YEAR_CAPTURE_MONTH, {'month': None, 'ELECConsume': 0.0281}]
    },
    'month_slash': {
        'ELECConsumeList': [YEAR_CAPTURE_MONTH, {'month': '2023/11', 'ELECConsume': 0.0281}]
    },
    'month_13': {
        'ELECConsumeList': [YEAR_CAPTURE_MONTH, {'month': '2023-13', 'ELECConsume': 0.0281}]
    },
}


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
        ],
        'BSDOG01': [
            ['get_weekly_energy'],
            ['get_monthly_energy'],
            ['get_yearly_energy']
        ],
        'WHOGPLUG_S': [
            ['get_weekly_energy'],
            ['get_monthly_energy'],
            ['get_yearly_energy']
        ],
        'WYLDR16A1081': [
            ['get_weekly_energy'],
            ['get_monthly_energy'],
            ['get_yearly_energy']
        ]
    }

    def test_nightlight_command_after_missing_status(self):
        """A missing status clears the previous value until a command succeeds."""
        entry = "ESW15-USA"
        outlet = self.get_device("outlets", entry)
        self.mock_api.return_value = call_json_outlets.DETAILS_RESPONSES[entry], 200
        self.run_in_loop(outlet.update)
        assert "nightlight_status" in outlet.state.readings

        details = dict(call_json_outlets.OUTLET_DETAILS[entry])
        del details["nightLightStatus"]
        del details["energy"]
        self.mock_api.return_value = build_bypass_v1_response(result_dict=details), 200
        self.run_in_loop(outlet.update)
        assert "nightlight_status" not in outlet.state.readings

        self.mock_api.return_value = call_json_outlets.METHOD_RESPONSES[entry]["turn_on_nightlight"], 200
        self.run_in_loop(outlet.turn_on_nightlight)
        assert outlet.state.readings["nightlight_status"]["value"] == "on"
        assert "energy" not in outlet.state.readings

    @pytest.mark.parametrize(
        "entry, optional", [("ESW03", ("power", "voltage", "energy")), ("ESW15-USA", ("energy",))]
    )
    def test_optional_outlet_readings(self, entry, optional):
        outlet = self.get_device("outlets", entry)
        details = dict(call_json_outlets.OUTLET_DETAILS[entry])
        for value in (0, None, 0):
            for key in optional:
                if value is None:
                    del details[key]
                else:
                    details[key] = value
            self.mock_api.return_value = build_bypass_v1_response(result_dict=details), 200
            self.run_in_loop(outlet.update)
            readings = outlet.state.readings
            for key in optional:
                assert getattr(outlet.state, key) == 0
                if value is None:
                    assert key not in readings
                else:
                    assert readings[key]["value"] == value
                    assert "unit" in readings[key]

    @pytest.mark.parametrize("bad", ["invalid", "xy:1000", "1000:", "1000:1000:bad", "nan", "inf"])
    def test_7a_invalid_readings(self, bad):
        entry = "wifi-switch-1.3"
        outlet = self.get_device("outlets", entry)
        details = call_json_outlets.OUTLET_DETAILS[entry]
        for key in ("power", "voltage"):
            self.mock_api.return_value = (details | {key: bad}, 200)
            self.run_in_loop(outlet.update)
            assert str(getattr(outlet.state, key)) == str(outlet.parse_energy_detail(bad))
            readings = outlet.state.readings
            assert key not in readings
            expected = {"power": "W", "voltage": "V", "energy": "kWh"}
            del expected[key]
            assert {
                name: r["unit"] for name, r in readings.items() if r["kind"] == "measurement"
            } == expected

            self.mock_api.return_value = (details | {"power": "0:0", "voltage": 0}, 200)
            self.run_in_loop(outlet.update)
            readings = outlet.state.readings
            assert readings["power"]["value"] == readings["voltage"]["value"] == 0
            assert readings["power"]["unit"] == "W"
            assert readings["voltage"]["unit"] == "V"

        self.mock_api.return_value = (details, 200)
        self.run_in_loop(outlet.update)
        assert outlet.state.readings["power"]["value"] == 1
        assert outlet.state.readings["voltage"]["value"] == 120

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

        if setup_entry == "ESW15-USA":
            readings = outlet_obj.state.readings
            assert readings["nightlight_status"]["options"] == outlet_obj.nightlight_modes
            assert readings["nightlight_brightness"]["value"] == 50
        if setup_entry == "BSDOG01":
            assert outlet_obj.state.readings["protectionStatus"]["value"] == "normal"
            assert "options" not in outlet_obj.state.readings["protectionStatus"]
            assert outlet_obj.state.readings["power"]["value"] == outlet_obj.state.power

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

        if method[0] in ("turn_on_nightlight", "turn_off_nightlight"):
            reading = outlet_obj.state.readings["nightlight_status"]
            assert reading["value"] == outlet_obj.state.nightlight_status
            assert reading["writable"]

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

    def test_whog_current_and_nonfinite_readings(self):
        outlet = self.get_device('outlets', 'WHOGPLUG')
        details = dict(call_json_outlets.OUTLET_DETAILS['WHOGPLUG'])
        for value in ('nan', 'inf', '-inf', 0):
            details.update(current=value, energy=value)
            self.mock_api.return_value = build_bypass_v2_response(inner_result=details), 200
            self.run_in_loop(outlet.get_details)
            readings = outlet.state.readings
            assert readings["protectionStatus"]["options"] == ["on", "off"]
            for key, unit in [('current', 'A'), ('energy', 'kWh')]:
                if value == 0:
                    aggregation = "measurement" if key == "current" else "total_increasing"
                    assert readings[key]["aggregation"] == aggregation
                    assert readings[key]["value"] == 0
                    assert readings[key]["unit"] == unit
                else:
                    assert key not in readings
            assert readings['voltage']['value'] == details['voltage']
        del details['current']
        self.mock_api.return_value = build_bypass_v2_response(inner_result=details), 200
        self.run_in_loop(outlet.get_details)
        assert 'current' not in outlet.state.readings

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
        assert outlet.state.readings['current']['value'] == 1.4373
        assert outlet.state.readings['current']['unit'] == 'A'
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
        assert outlet.supports_energy_history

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
        responses = call_json_outlets.METHOD_RESPONSES['WHOGPLUG_S']
        self.mock_api.side_effect = [
            (dict(responses['get_weekly_energy']), 200),
            (dict(responses['get_monthly_energy']), 200),
            (dict(responses['get_yearly_energy']), 200),
        ]
        with patch(
            'pyvesync.devices.vesyncoutlet.datetime', wraps=datetime
        ) as mock_datetime:
            mock_datetime.now.return_value = FROZEN_NOW
            self.run_in_loop(outlet.update_energy)
        assert self.mock_api.call_count == 3
        assert [c.args[0] for c in self.mock_api.call_args_list] == [
            '/iot/api/energy/v1/getELECConsumeByPeriod',
            '/iot/api/energy/v1/getELECConsumeByPeriod',
            '/cloud/v1/outlet/getELECConsumePerMonthLastYear',
        ]
        assert outlet.state.weekly_history.totalEnergy is not None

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

    def test_wyldr16a1080_is_thing_model_plug(self):
        """WYLDR16A1080 uses the BSDOG class and thing-model energy history (#549)."""
        item = DeviceList.device_list_item(ALL_DEVICE_MAP_DICT['WYLDR16A1081'])
        # Own cid: Helpers.get_device_attributes is cached per device (see below).
        item |= {
            'cid': 'WYLDR16A1080-CID',
            'deviceType': 'WYLDR16A1080',
            'configModule': 'ZY_WFBO_OTL_WYLDR16A1080_UN',
        }
        self.manager.devices.clear()
        self.manager.devices.add_device_from_model(
            ResponseDeviceDetailsModel.from_dict(item), self.manager
        )
        assert len(self.manager.devices.outlets) == 1
        outlet = self.manager.devices.outlets[0]
        assert type(outlet) is VeSyncBSDOGPlug
        assert outlet.supports_energy
        assert outlet.supports_energy_history

        # No capture of this model: the response is the WYLDR16A1081 test data.
        self.mock_api.return_value = (
            call_json_outlets.DETAILS_RESPONSES['WYLDR16A1081'],
            200,
        )
        self.run_in_loop(outlet.get_details)
        sent = parse_args(self.mock_api)['json_object']['payload']
        assert sent['method'] == 'getProperty'
        assert outlet.state.connection_status == const.ConnectionStatus.ONLINE

        self.mock_api.reset_mock()
        self.mock_api.return_value = (
            dict(call_json_outlets.METHOD_RESPONSES['WYLDR16A1081']['get_weekly_energy']),
            200,
        )
        self.run_in_loop(outlet.get_weekly_energy)
        all_kwargs = parse_args(self.mock_api)
        assert all_kwargs['url'] == '/iot/api/energy/v1/getELECConsumeByPeriod'
        assert all_kwargs['json_object']['configModule'] == 'ZY_WFBO_OTL_WYLDR16A1080_UN'
        assert outlet.state.weekly_history is not None

    def test_bsdog_weekly_energy_matches_capture(self):
        """The week request matches the WYSMTOD16A capture key for key."""
        item = DeviceList.device_list_item(ALL_DEVICE_MAP_DICT['BSDOG01'])
        # Own cid: Helpers.get_device_attributes is cached per device, and devices
        # hash by cid, so the BSDOG01 cid would return another test's configModule.
        item |= {
            'cid': 'WYSMTOD16A-CID',
            'deviceType': 'WYSMTOD16A',
            'configModule': 'ZY_WFBO_OTL_WYSMTOD16A_UN',
        }
        self.manager.devices.clear()
        self.manager.devices.add_device_from_model(
            ResponseDeviceDetailsModel.from_dict(item), self.manager
        )
        outlet = self.manager.devices.outlets[0]
        assert type(outlet) is VeSyncBSDOGPlug
        self.manager.time_zone = 'Europe/Oslo'

        self.mock_api.return_value = (
            build_bypass_v1_response(
                result_dict=call_json_outlets.THING_MODEL_HOURLY_ENERGY
            ),
            200,
        )
        with patch(
            'pyvesync.devices.vesyncoutlet.datetime', wraps=datetime
        ) as mock_datetime:
            mock_datetime.now.return_value = CAPTURE_NOW
            self.run_in_loop(outlet.get_weekly_energy)

        all_kwargs = parse_args(self.mock_api)
        assert all_kwargs['url'] == '/iot/api/energy/v1/getELECConsumeByPeriod'
        assert all_kwargs['method'] == 'post'
        body = all_kwargs['json_object']
        assert set(body) == CAPTURE_KEYS
        assert body['startTs'] == 1714687200
        assert body['endTs'] == 1715280855
        assert body['method'] == 'getELECConsumeByPeriod'
        assert body['subDeviceNo'] == 0
        assert body['timeZone'] == 'Europe/Oslo'
        assert body['configModule'] == body['configModel'] == 'ZY_WFBO_OTL_WYSMTOD16A_UN'
        assert body['deviceId'] == body['cid']
        assert outlet.state.weekly_history.totalEnergy == 0.9578

    def test_bsdog_energy_error_keeps_history(self):
        """A failed or malformed response raises nothing and keeps the stored history."""
        null_result = build_bypass_v1_response()
        null_result['result'] = None
        for response in (
            None,
            call_json.DETAILS_BADCODE,
            build_bypass_v1_response(result_dict={}),
            null_result,
            build_bypass_v1_response(result_dict={'ELECConsumeList': None}),
        ):
            outlet = self.get_device('outlets', 'BSDOG01')
            stored = ResponseEnergyResult(energyInfos=[], totalEnergy=1.5)
            outlet.state.weekly_history = stored
            self.mock_api.reset_mock()
            self.mock_api.return_value = (
                dict(response) if response is not None else None,
                200,
            )
            self.run_in_loop(outlet.get_weekly_energy)
            assert self.mock_api.call_count == 1
            assert outlet.state.weekly_history is stored

    def test_bsdog_energy_empty_list_stores_zero_days(self):
        """An empty ELECConsumeList stores seven zero days, as the app shows."""
        outlet = self.get_device('outlets', 'BSDOG01')
        self.mock_api.return_value = (
            build_bypass_v1_response(result_dict={'ELECConsumeList': []}),
            200,
        )
        self.run_in_loop(outlet.get_weekly_energy)
        assert self.mock_api.call_count == 1
        history = outlet.state.weekly_history
        assert [i.energyKWH for i in history.energyInfos] == [0] * 7
        assert history.totalEnergy == 0

    def test_whog_energy_totals_are_plain_sums(self):
        """WHOG totals are the sums of the days or months the API returns (#549).

        The responses have no energy total (`total` is the number of days), and Home
        Assistant reads `totalEnergy`.
        """
        outlet = self.get_device('outlets', 'WHOGPLUG')
        responses = call_json_outlets.METHOD_RESPONSES['WHOGPLUG']
        self.mock_api.side_effect = [
            (dict(responses['get_weekly_energy']), 200),
            (dict(responses['get_monthly_energy']), 200),
            (dict(responses['get_yearly_energy']), 200),
        ]
        self.run_in_loop(outlet.update_energy)
        assert self.mock_api.call_count == 3
        # WHOGPLUG capture: seven days that sum to 0.0982 kWh, twelve months to 0.0281.
        week_days = call_json_outlets.WHOPLUG_ENERGY_HISTORY_COMMON['energyInfos']
        months = call_json_outlets.WHOPLUG_YEAR_ENERGY_HISTORY['ELECConsumeList']
        weekly = outlet.state.weekly_history
        assert [i.energyKWH for i in weekly.energyInfos] == [d['energy'] for d in week_days]
        assert weekly.totalEnergy == 0.0982
        assert outlet.state.monthly_history.totalEnergy == 0.0982
        yearly = outlet.state.yearly_history
        assert [i.energyKWH for i in yearly.energyInfos] == [m['ELECConsume'] for m in months]
        assert yearly.totalEnergy == 0.0281
        readings = outlet.state.readings
        assert {
            key: r["value"] for key, r in readings.items() if r["kind"] == "measurement"
        } == {
            "energy_weekly": 0.0982, "energy_monthly": 0.0982, "energy_yearly": 0.0281,
        }
        for key in ("energy_weekly", "energy_monthly", "energy_yearly"):
            assert readings[key]["unit"] == "kWh"
            assert readings[key]["aggregation"] == "none"

    def test_bsdog_yearly_total_is_plain_sum(self):
        """The thing-model year total is the sum of the months the API returns (#549)."""
        outlet = self.get_device('outlets', 'BSDOG01')
        # No thing-model yearly capture: the WHOGPLUG capture response (same APK DTO).
        self.mock_api.return_value = (
            dict(call_json_outlets.METHOD_RESPONSES['BSDOG01']['get_yearly_energy']),
            200,
        )
        self.run_in_loop(outlet.get_yearly_energy)
        assert outlet.state.yearly_history.totalEnergy == 0.0281

    def test_whog_energy_totals_empty_lists(self):
        """Empty day or month lists give a zero total, not None."""
        outlet = self.get_device('outlets', 'WHOGPLUG')
        self.mock_api.return_value = (
            build_bypass_v2_response(inner_result={'energyInfos': [], 'total': 0}),
            200,
        )
        self.run_in_loop(outlet.get_weekly_energy)
        assert outlet.state.weekly_history.totalEnergy == 0
        self.mock_api.return_value = (
            build_bypass_v1_response(result_dict={'ELECConsumeList': []}),
            200,
        )
        self.run_in_loop(outlet.get_yearly_energy)
        assert outlet.state.yearly_history.energyInfos == []
        assert outlet.state.yearly_history.totalEnergy == 0

    @pytest.mark.parametrize('entry', ['WHOGPLUG', 'BSDOG01'])
    def test_yearly_energy_month_timestamps(self, entry):
        """Each month is stamped 23:59:59 UTC on its last day, with the API value."""
        outlet = self.get_device('outlets', entry)
        self.mock_api.return_value = (
            build_bypass_v1_response(
                result_dict=call_json_outlets.WHOPLUG_YEAR_ENERGY_HISTORY
            ),
            200,
        )
        self.run_in_loop(outlet.get_yearly_energy)
        months = outlet.state.yearly_history.energyInfos
        assert len(months) == 12
        assert months[0].timestamp == 1669852799  # 2022-11-30 23:59:59 UTC
        assert months[3].timestamp == 1677628799  # 2023-02-28 23:59:59 UTC
        assert months[-1].timestamp == 1698796799  # 2023-10-31 23:59:59 UTC
        assert months[-1].energyKWH == 0.0281
        assert outlet.state.yearly_history.totalEnergy == 0.0281

    @pytest.mark.parametrize('entry', ['WHOGPLUG', 'BSDOG01'])
    @pytest.mark.parametrize(
        'result', list(YEAR_MALFORMED_RESULTS.values()), ids=list(YEAR_MALFORMED_RESULTS)
    )
    def test_yearly_energy_malformed_keeps_history(self, entry, result):
        """A malformed yearly response raises nothing, logs, and keeps the stored year."""
        outlet = self.get_device('outlets', entry)
        stored = ResponseEnergyResult(energyInfos=[], totalEnergy=1.5)
        outlet.state.yearly_history = stored
        response = build_bypass_v1_response()
        response['result'] = result
        self.mock_api.return_value = (response, 200)
        self.run_in_loop(outlet.get_yearly_energy)
        assert self.mock_api.call_count == 1
        assert outlet.state.yearly_history is stored
        assert 'get_yearly_energy' in self.caplog.text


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


def test_thing_model_energy_bounds():
    """Local midnight minus 6 or 29 days, to now (APK ss1.i1.x2; capture corrected)."""
    assert thing_model_energy_bounds(CAPTURE_NOW, 7) == (1714687200, 1715280855)
    assert thing_model_energy_bounds(CAPTURE_NOW, 30) == (1712700000, 1715280855)


def test_thing_model_daily_energy_capture_rows():
    """Hourly capture rows sum into the app's day buckets (APK ss1.i1.z1)."""
    records = ResponseELECConsumeByPeriod.from_dict(
        build_bypass_v1_response(result_dict=call_json_outlets.THING_MODEL_HOURLY_ENERGY)
    ).result.ELECConsumeList
    week = thing_model_daily_energy(records, CAPTURE_MIDNIGHT, 7)
    assert [i.timestamp for i in week.energyInfos] == [
        CAPTURE_MIDNIGHT - n * 86400 for n in range(7)
    ]
    assert [i.energyKWH for i in week.energyInfos] == [0.1458, 0, 0, 0, 0, 0, 0.812]
    assert week.totalEnergy == 0.9578
    month = thing_model_daily_energy(records, CAPTURE_MIDNIGHT, 30)
    assert len(month.energyInfos) == 30
    assert month.energyInfos[7].energyKWH == 0.0799  # the 00:00 row of the week start
    assert month.totalEnergy == 1.0377


def test_thing_model_daily_energy_midnight_record():
    """A record stamped at local midnight counts for the day before, as in the app."""
    records = [
        ELECConsumeRecord(recordTimeStamp=CAPTURE_MIDNIGHT, electricalEnergy=1.0),
        ELECConsumeRecord(recordTimeStamp=CAPTURE_MIDNIGHT + 3600, electricalEnergy=2.0),
    ]
    week = thing_model_daily_energy(records, CAPTURE_MIDNIGHT, 7)
    assert [i.energyKWH for i in week.energyInfos[:2]] == [2.0, 1.0]


def test_thing_model_daily_energy_empty():
    """No records gives zero days, as the app shows, not a missing history."""
    week = thing_model_daily_energy([], CAPTURE_MIDNIGHT, 7)
    assert [i.energyKWH for i in week.energyInfos] == [0] * 7
    assert week.totalEnergy == 0
