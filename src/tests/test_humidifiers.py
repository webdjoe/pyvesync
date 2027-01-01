"""
This tests requests for Humidifiers.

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
`call_json_fans` - Contains API responses
"""

import logging
from copy import deepcopy
from dataclasses import asdict
import pytest
import pyvesync.const as const
from pyvesync.const import HumidifierFeatures, HumidifierModes
from pyvesync.device_map import get_humidifier
from pyvesync.base_devices.humidifier_base import VeSyncHumidifier
from base_test_cases import TestBase
from utils import assert_test, parse_args
from defaults import TestDefaults, build_bypass_v2_response
import call_json_humidifiers


logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

DEFAULT_COLOR = TestDefaults.color
DEFAULT_COLOR_RGB = dict(asdict(DEFAULT_COLOR.rgb))
DEFAULT_COLOR_HSV = dict(asdict(DEFAULT_COLOR.hsv))
RGB_SET = {
    "red": 50,
    "green": 200,
    "blue": 255,
}
HSV_SET = {
    "hue": 200,
    "saturation": 50,
    "value": 100,
}


class TestHumidifiers(TestBase):
    """Humidifier testing class.

    This class tests Humidifier product details and methods. The methods are
    parametrized from the class variables using `pytest_generate_tests`.
    The call_json_fans module contains the responses for the API requests.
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

    Class Variables
    ---------------
    device : str
        Name of product class - humidifiers
    humidifers : list
        List of setup_entry's for humidifiers, this variable is named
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
    >>> device = 'humidifiers'
    >>> humidifiers = call_json_fans.HUMID_MODELS
    >>> base_methods = [['turn_on'], ['turn_off'], ['update']]
    >>> device_methods = {
        'ESWD16': [['method1'], ['method2', {'kwargs': 'value'}]]
        }

    """

    device = "humidifiers"
    humidifiers = call_json_humidifiers.HUMIDIFIERS
    base_methods = [
        ["turn_on"],
        ["turn_off"],
        ["turn_on_display"],
        ["turn_off_display"],
        ["turn_on_automatic_stop"],
        ["turn_off_automatic_stop"],
        ["set_humidity", {"humidity": 50}],
        ["set_auto_mode"],
        ["set_manual_mode"],
        ["set_mist_level", {"level": 2}],
    ]
    device_methods = {
        "LUH-A602S-WUS": [["set_warm_level", {"warm_level": 3}]],
        "LUH-A603S-WUS": [["set_warm_level", {"warm_level": 3}]],
        "LEH-S601S": [["turn_off_drying_mode"]],
        "LEH-B381S": [
            ["turn_on_nightlight"],
            ["turn_off_nightlight"],
            ["set_nightlight_brightness", {"brightness": 50}],
        ],
        "LUH-O451S-WEU": [
            ["set_rgb_nightlight", {"power": True, "brightness": 100, "red": 252, "green": 50, "blue": 0}],
        ],
        "LUH-D301S-WUSR": [
            ["set_rgb_nightlight", {"power": True, "brightness": 100, "red": 252, "green": 50, "blue": 0}],
        ],
    }

    @pytest.mark.parametrize("entry", ["LEH-S601S", "LEH-B381S"])
    def test_omitted_drying_mode(self, entry):
        humidifier = self.get_device("humidifiers", entry)
        details = deepcopy(call_json_humidifiers.HUMIDIFIER_DETAILS[entry])
        details["dryingMode"]["dryingState"] = int(const.DryingModes.RUNNING)
        self.mock_api.return_value = build_bypass_v2_response(inner_result=details), 200
        self.run_in_loop(humidifier.update)
        key = "drying_mode_time_remain"
        assert humidifier.state.readings[key]["value"] == details["dryingMode"]["dryingRemain"]
        del details["dryingMode"]
        self.mock_api.return_value = build_bypass_v2_response(inner_result=details), 200
        self.run_in_loop(humidifier.update)
        assert key not in humidifier.state.readings
        assert "drying_mode_auto_switch" not in humidifier.state.readings
        if entry == "LEH-B381S":
            assert humidifier.state.readings["water_lacks_drying_switch"]["value"] == (
                const.DeviceStatus.from_int(details["waterShortageDryingSwitch"])
            )

    @pytest.mark.parametrize(
        "entry, display_key",
        [("Classic300S", "display"), ("Classic200S", "indicator_light_switch")],
    )
    def test_classic_configuration_fields(self, entry, display_key):
        humidifier = self.get_device("humidifiers", entry)
        details = dict(call_json_humidifiers.HUMIDIFIER_DETAILS[entry])
        keys = {"display_set_status", "auto_target_humidity", "automatic_stop_config"}
        for config, expected in (
            ({display_key: False}, {"display_set_status": const.DeviceStatus.OFF}),
            ({"auto_target_humidity": 0}, {"auto_target_humidity": 0}),
            ({"automatic_stop": False}, {"automatic_stop_config": False}),
            ({}, {}),
        ):
            details["configuration"] = config
            self.mock_api.return_value = build_bypass_v2_response(inner_result=details), 200
            self.run_in_loop(humidifier.update)
            readings = humidifier.state.readings
            assert {key: readings[key]["value"] for key in keys & readings.keys()} == expected

    @pytest.mark.parametrize("entry", ["LUH-M101S-WEUR", "LEH-B381S"])
    def test_status_countdown(self, entry):
        device = self.get_device("humidifiers", entry)
        details = dict(call_json_humidifiers.HUMIDIFIER_DETAILS[entry])
        # Synthetic extra field for Sprout, whose model has no timerRemain.
        for seconds in (120, 0):
            details["timerRemain"] = seconds
            self.mock_api.return_value = build_bypass_v2_response(inner_result=details), 200
            self.run_in_loop(device.update)
            assert device.state.timer is None
            if seconds:
                reading = device.state.readings["timer_remaining"]
                assert 0 < reading["value"] <= seconds
                assert reading["unit"] == "s"
            else:
                assert "timer_remaining" not in device.state.readings

    @pytest.mark.parametrize(
        "entry, level, switch",
        [("LUH-O451S-WUS", "warm_level", "warm_enabled"),
         ("LUH-A603S-WUS", "warmLevel", "warmPower")],
    )
    def test_optional_warm_mist(self, entry, level, switch):
        device = self.get_device("humidifiers", entry)
        details = dict(call_json_humidifiers.HUMIDIFIER_DETAILS[entry])
        del details[level], details[switch]
        for fields in ({level: 0, switch: False}, {level: 0}, {switch: False}, {}):
            response = build_bypass_v2_response(inner_result=details | fields)
            self.mock_api.return_value = response, 200
            self.run_in_loop(device.update)
            readings = device.state.readings
            assert ("warm_mist_level" in readings) == (level in fields)
            enabled = switch in fields and (level in fields or entry == "LUH-A603S-WUS")
            assert ("warm_mist_enabled" in readings) == enabled
            if enabled:
                assert readings["warm_mist_enabled"]["value"] is False

    def test_classic_optional_status(self):
        humidifier = self.get_device("humidifiers", "Classic300S")
        details = dict(call_json_humidifiers.HUMIDIFIER_DETAILS["Classic300S"])
        for present in (True, False):
            for key in ("humidity_high", "water_tank_lifted", "automatic_stop_reach_target"):
                if present:
                    details[key] = False
                else:
                    del details[key]
            self.mock_api.return_value = build_bypass_v2_response(inner_result=details), 200
            self.run_in_loop(humidifier.update)
            readings = humidifier.state.readings
            for key in ("humidity_high", "water_tank_lifted", "auto_stop_target_reached"):
                assert (key in readings) is present
                if present:
                    assert readings[key]["value"] is False

    def test_details(self, setup_entry, method):
        """Test the device details API request and response.

        This method is automatically parametrized by `pytest_generate_tests`
        based on class variables `device` (name of product class - fans),
        device name (fans) list of setup_entry's.

        Example:
            >>> device = 'air_purifiers'
            >>> air_purifiers = call_json_fans.AIR_MODELS

        See Also
        --------
        `utils.TestBase` class docstring
        `call_json_fans` module docstring

        Notes
        ------
        The device is instantiated using the `call_json.DeviceList.device_list_item()`
        method. The device details contain the default values set in `utils.Defaults`
        """
        # Set return value for call_api based on call_json_fan.DETAILS_RESPONSES
        return_dict = call_json_humidifiers.DETAILS_RESPONSES[setup_entry]
        return_val = (return_dict, 200)
        self.mock_api.return_value = return_val

        # Instantiate device from device list return item
        fan_obj = self.get_device("humidifiers", setup_entry)
        assert isinstance(fan_obj, VeSyncHumidifier)

        method_call = getattr(fan_obj, method)
        self.run_in_loop(method_call)

        state = fan_obj.state
        readings = state.readings
        assert readings["humidity"]["value"] == state.humidity
        assert readings["humidity"]["unit"] == "%"
        assert readings["humidity"]["kind"] == "measurement"
        assert readings["humidity"]["aggregation"] == "measurement"
        assert readings["auto_target_humidity"]["kind"] == "setting"
        assert readings["mist_level"]["kind"] == "status"
        for key in ("display_status", "display_set_status"):
            assert readings[key]["options"] == ["on", "off"]
        if fan_obj.supports_rgb_nightlight:
            assert readings["rgb_nightlight_color_mode"]["options"] == ["color", "marquee"]
        assert readings["display_status"]["value"] == state.display_status
        assert readings["mode"]["options"] == list(fan_obj.mist_modes)
        assert readings["mist_virtual_level"]["kind"] == "setting"
        assert readings["mist_virtual_level"]["options"] == fan_obj.mist_levels
        for key in ("auto_target_humidity", "display_set_status", "automatic_stop_config"):
            assert readings[key]["value"] == getattr(state, key)
        if setup_entry in ("LEH-B381S", "LEH-S601S"):
            assert readings["temperature"]["value"] == state.temperature
        if setup_entry == "LEH-S601S":
            assert readings["temperature"]["unit"] == "°F"
        if setup_entry == "LEH-B381S":
            assert "unit" not in readings["temperature"]
            assert readings["hepa_filter_life"]["value"] == state.hepa_filter_life
            assert readings["hepa_filter_life"]["unit"] == "%"
        if fan_obj.supports_drying_mode:
            assert "drying_mode_time_remain" not in readings
            state.drying_mode_status = const.DryingModes.RUNNING
            remaining = state.readings["drying_mode_time_remain"]
            assert remaining["value"] == state.drying_mode_time_remain
            assert remaining["unit"] == "s"
            state.drying_mode_status = const.DryingModes.DONE

        # Test common purifier attributes
        assert fan_obj.state.device_status == const.DeviceStatus.ON
        assert fan_obj.state.connection_status == const.ConnectionStatus.ONLINE
        assert fan_obj.state.mode == call_json_humidifiers.HumidifierDefaults.humidifier_mode
        assert fan_obj.state.humidity == call_json_humidifiers.HumidifierDefaults.humidity
        assert (
            fan_obj.state.target_humidity
            == call_json_humidifiers.HumidifierDefaults.target_humidity
        )
        assert fan_obj.state.mist_level == call_json_humidifiers.HumidifierDefaults.mist_level
        assert fan_obj.state.display_status == const.DeviceStatus.from_bool(call_json_humidifiers.HumidifierDefaults.display)

        if fan_obj.supports_nightlight:
            assert fan_obj.state.nightlight_status == call_json_humidifiers.HumidifierDefaults.nightlight_status
        if fan_obj.supports_nightlight_brightness:
            assert (
                fan_obj.state.nightlight_brightness
                == call_json_humidifiers.HumidifierDefaults.nightlight_brightness
            )
        if fan_obj.supports_drying_mode:
            assert fan_obj.state.drying_mode_auto_switch == call_json_humidifiers.HumidifierDefaults.drying_mode_switch
            assert fan_obj.state.drying_mode_state == call_json_humidifiers.HumidifierDefaults.drying_state

        # Parse mock_api args tuple from arg, kwargs to kwargs
        all_kwargs = parse_args(self.mock_api)

        # Assert request matches recorded request or write new records
        assert assert_test(
            method_call, all_kwargs, setup_entry, self.write_api, self.overwrite
        )

    def test_methods(self, setup_entry, method):
        """Test device methods API request and response.

        This method is automatically parametrized by `pytest_generate_tests`
        based on class variables `device` (name of product class - humidifiers),
        device name (humidifiers) list of setup_entry's, `base_methods` - list of
        methods for all devices, and `device_methods` - list of methods for
        each device type.

        Example:
            >>> base_methods = [['turn_on'], ['turn_off'], ['update']]
            >>> device_methods = {
                'setup_entry': [['method1'], ['method2', {'kwargs': 'value'}]]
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
        `call_json_fans` module

        """
        # Get method name and kwargs from method fixture
        method_name = method[0]
        if len(method) == 2 and isinstance(method[1], dict):
            method_kwargs = method[1]
        else:
            method_kwargs = {}

        # Set return value for call_api based on call_json_fans.METHOD_RESPONSES
        method_response = call_json_humidifiers.METHOD_RESPONSES[setup_entry][method_name]

        fan_obj = self.get_device("humidifiers", setup_entry)
        assert isinstance(fan_obj, VeSyncHumidifier)

        if method_name in ["turn_on_automatic_stop", "turn_off_automatic_stop"] \
                and const.HumidifierFeatures.AUTO_STOP not in fan_obj.features:
            pytest.skip("Automatic stop not supported for this device.")

        if callable(method_response):
            if method_kwargs:
                self.mock_api.return_value = method_response(method_kwargs), 200
            else:
                self.mock_api.return_value = method_response(), 200
        else:
            self.mock_api.return_value = method_response, 200

        # Get method from device object
        method_call = getattr(fan_obj, method[0])

        # Ensure method runs based on device configuration
        if method[0] == "turn_on":
            fan_obj.state.device_status = const.DeviceStatus.OFF
        elif method[0] == "turn_off":
            fan_obj.state.device_status = const.DeviceStatus.ON
        elif method[0] == "set_auto_mode":
            fan_obj.state.mode = const.HumidifierModes.MANUAL
        elif method[0] == "set_manual_mode":
            fan_obj.state.mode = const.HumidifierModes.AUTO

        # Call method with kwargs if defined
        if method_kwargs:
            self.run_in_loop(method_call, **method_kwargs)
        else:
            self.run_in_loop(method_call)

        if method[0] == "set_auto_mode":
            assert fan_obj.state.mode == const.HumidifierModes.AUTO
        elif method[0] == "set_manual_mode":
            assert fan_obj.state.mode == const.HumidifierModes.MANUAL
        elif method[0] == "set_humidity":
            assert fan_obj.state.target_humidity == method_kwargs["humidity"]
        elif method[0] == "set_mist_level":
            assert fan_obj.state.mist_level == method_kwargs["level"]
        elif method[0] == "set_warm_level":
            assert fan_obj.state.warm_mist_level == method_kwargs["warm_level"]
        elif method[0] == "turn_off_drying_mode":
            assert fan_obj.state.drying_mode_auto_switch == const.DeviceStatus.OFF
        elif method[0] == "turn_on_automatic_stop":
            assert fan_obj.state.automatic_stop_config is True
        elif method[0] == "turn_off_automatic_stop":
            assert fan_obj.state.automatic_stop_config is False
        # Parse arguments from mock_api call into a dictionary
        all_kwargs = parse_args(self.mock_api)

        # Assert request matches recorded request or write new records
        assert assert_test(
            method_call, all_kwargs, setup_entry, self.write_api, self.overwrite
        )

    RGB_DEVICE = "LUH-O451S-WEU"

    def _rgb_success(self):
        """Return a successful BypassV2 envelope for set calls."""
        return (build_bypass_v2_response(inner_result={}), 200)

    def test_set_rgb_preserves_zero_channel(self):
        """A stored 0 channel must not be replaced by 255 on a partial update."""
        self.mock_api.return_value = self._rgb_success()
        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        obj.state.rgb_nightlight_red = 0
        obj.state.rgb_nightlight_green = 255
        obj.state.rgb_nightlight_blue = 0
        result = self.run_in_loop(obj.set_rgb_nightlight, brightness=50)
        assert result is True
        assert obj.state.rgb_nightlight_red == 0
        assert obj.state.rgb_nightlight_blue == 0

    def test_set_rgb_rejects_out_of_range_rgb(self):
        """Out-of-range RGB is rejected, not silently clamped."""
        self.mock_api.return_value = self._rgb_success()
        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        result = self.run_in_loop(obj.set_rgb_nightlight, red=999, green=0, blue=0)
        assert result is False

    def test_set_rgb_off_preserves_color_state(self):
        """Turning off must not clobber a stored 0-channel color or brightness."""
        self.mock_api.return_value = self._rgb_success()
        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        obj.state.rgb_nightlight_red = 0  # buggy code would coalesce 0 -> 255
        obj.state.rgb_nightlight_green = 255
        obj.state.rgb_nightlight_blue = 0
        obj.state.rgb_nightlight_brightness = 80
        result = self.run_in_loop(obj.set_rgb_nightlight, power=False)
        assert result is True
        assert obj.state.rgb_nightlight_status == "off"
        assert obj.state.rgb_nightlight_red == 0  # preserved, not 255
        assert obj.state.rgb_nightlight_blue == 0
        assert obj.state.rgb_nightlight_brightness == 80

    def test_set_rgb_on_sets_status(self):
        """power=True records the nightlight status as 'on'."""
        self.mock_api.return_value = self._rgb_success()
        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        obj.state.rgb_nightlight_status = "off"
        result = self.run_in_loop(
            obj.set_rgb_nightlight, power=True, brightness=60, red=10, green=20, blue=30
        )
        assert result is True
        assert obj.state.rgb_nightlight_status == "on"

    def test_set_rgb_sets_connection_online(self):
        """A successful set marks the device online (via process_dev_response)."""
        self.mock_api.return_value = self._rgb_success()
        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        obj.state.connection_status = const.ConnectionStatus.OFFLINE
        result = self.run_in_loop(obj.set_rgb_nightlight, brightness=60, red=10, green=20, blue=30)
        assert result is True
        assert obj.state.connection_status == const.ConnectionStatus.ONLINE

    def _sent_rgb_data(self):
        """Return the night light payload of the last request."""
        return parse_args(self.mock_api)["json_object"]["payload"]["data"]

    @pytest.mark.parametrize(
        ("stored_mode", "kwargs", "expected"),
        [
            # A color selects the solid color mode, as in the VeSync app.
            ("marquee", {"red": 255, "green": 0, "blue": 0}, "color"),
            ("marquee", {"blue": 0}, "color"),
            # Without a color or a mode, the current mode is kept.
            ("marquee", {"brightness": 60}, "marquee"),
            ("marquee", {"power": True}, "marquee"),
            ("color", {"brightness": 60}, "color"),
            (None, {"power": True}, "color"),
            # An explicit mode is used, with or without a color.
            ("color", {"color_mode": "marquee"}, "marquee"),
            ("marquee", {"color_mode": "color"}, "color"),
            (None, {"color_mode": const.RGBNightlightMode.MARQUEE}, "marquee"),
            ("color", {"red": 255, "color_mode": "marquee"}, "marquee"),
        ],
    )
    def test_set_rgb_color_mode(self, stored_mode, kwargs, expected):
        """The requested color mode is sent and stored."""
        self.mock_api.return_value = self._rgb_success()
        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        obj.state.rgb_nightlight_color_mode = stored_mode
        assert self.run_in_loop(obj.set_rgb_nightlight, **kwargs) is True
        assert self._sent_rgb_data()["colorMode"] == expected
        assert obj.state.rgb_nightlight_color_mode == expected

    def test_set_rgb_color_mode_resends_stored_color(self):
        """Changing only the mode resends the color last stored in the state."""
        self.mock_api.return_value = self._rgb_success()
        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        obj.state.rgb_nightlight_brightness = 100
        obj.state.rgb_nightlight_red = 252
        obj.state.rgb_nightlight_green = 50
        obj.state.rgb_nightlight_blue = 0
        assert self.run_in_loop(obj.set_rgb_nightlight, color_mode="marquee") is True
        sent = self._sent_rgb_data()
        assert (sent["red"], sent["green"], sent["blue"]) == (252, 50, 0)
        assert obj.state.rgb_nightlight_red == 252

    def test_set_rgb_rejects_unknown_color_mode(self):
        """An unknown color mode is rejected without a request."""
        self.mock_api.return_value = self._rgb_success()
        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        obj.state.rgb_nightlight_color_mode = "color"
        result = self.run_in_loop(obj.set_rgb_nightlight, color_mode="rainbow")
        assert result is False
        self.mock_api.assert_not_called()
        assert obj.state.rgb_nightlight_color_mode == "color"

    def test_set_rgb_off_preserves_color_mode(self):
        """Turning off keeps the stored mode for the next power-on."""
        self.mock_api.return_value = self._rgb_success()
        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        obj.state.rgb_nightlight_color_mode = "marquee"
        assert self.run_in_loop(obj.set_rgb_nightlight, power=False) is True
        assert self._sent_rgb_data()["colorMode"] == "marquee"
        assert obj.state.rgb_nightlight_color_mode == "marquee"

    def test_rgb_state_normalizes_dimmed_read(self):
        """A dimmed API color is stored as a full-brightness base (max channel 255)."""
        from pyvesync.models.humidifier_models import RGBNightLight

        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        dimmed = RGBNightLight(
            action="on", colorMode="color", brightness=40, red=102, green=20, blue=0
        )
        obj._set_rgb_nightlight_state(dimmed)
        assert obj.state.rgb_nightlight_status == "on"
        assert max(
            obj.state.rgb_nightlight_red,
            obj.state.rgb_nightlight_green,
            obj.state.rgb_nightlight_blue,
        ) == 255

    def test_rgb_state_black_stays_black_on_read(self):
        """A dimmed all-zero color must not be stored as white."""
        from pyvesync.models.humidifier_models import RGBNightLight

        obj = self.get_device("humidifiers", self.RGB_DEVICE)
        black = RGBNightLight(
            action="on", colorMode="color", brightness=40, red=0, green=0, blue=0
        )
        obj._set_rgb_nightlight_state(black)
        assert obj.state.rgb_nightlight_red == 0
        assert obj.state.rgb_nightlight_green == 0
        assert obj.state.rgb_nightlight_blue == 0

    @pytest.mark.parametrize(
        ("device_type", "has_rgb"),
        [
            ("LUH-D301S-WUSR", True),
            ("Dual200S", False),
            ("LUH-D301S-WEU", False),
            ("LUH-D301S-WJP", True),
            ("LUH-D301S-KEUR", True),
        ],
    )
    def test_dual_200s_rgb_nightlight_by_type(self, device_type, has_rgb):
        """Only the Dual 200S types whose app screen has the RGB night light claim it."""
        config = get_humidifier(device_type)
        assert config is not None
        assert config.model_name == "Dual 200S"
        assert (HumidifierFeatures.RGB_NIGHTLIGHT in config.features) is has_rgb

    def test_dual_200s_wusr_reads_rgb_nightlight(self):
        """The night light in a real LUH-D301S-WUSR status response is parsed."""
        obj = self.get_device("humidifiers", "LUH-D301S-WUSR")
        self.mock_api.return_value = (
            call_json_humidifiers.DETAILS_RESPONSES["LUH-D301S-WUSR"],
            200,
        )
        self.run_in_loop(obj.update)
        assert obj.supports_rgb_nightlight is True
        assert obj.state.rgb_nightlight_status == "on"
        assert obj.state.rgb_nightlight_color_mode == "color"
        assert obj.state.rgb_nightlight_brightness == 78
        # Stored at full brightness, so the largest channel is 255.
        assert (
            obj.state.rgb_nightlight_red,
            obj.state.rgb_nightlight_green,
            obj.state.rgb_nightlight_blue,
        ) == (22, 255, 200)

    def _details_reporting_mode(self, setup_entry, raw_mode):
        """Return the device's details response with its mode field set to `raw_mode`."""
        response = deepcopy(call_json_humidifiers.DETAILS_RESPONSES[setup_entry])
        inner = response["result"]["result"]
        inner["workMode" if "workMode" in inner else "mode"] = raw_mode
        return response, 200

    def test_set_humidity_out_of_range_sends_nothing(self, setup_entry):
        """Targets outside the device's `target_minmax` are refused before any request."""
        obj = self.get_device("humidifiers", setup_entry)
        low, high = obj.target_minmax
        assert self.run_in_loop(obj.set_humidity, low - 1) is False
        assert self.run_in_loop(obj.set_humidity, high + 1) is False
        self.mock_api.assert_not_called()

    def test_unsupported_modes_send_nothing(self, setup_entry):
        """Modes missing from the device's `mist_modes` are refused before any request."""
        obj = self.get_device("humidifiers", setup_entry)
        for mode in set(HumidifierModes) - set(obj.mist_modes):
            assert self.run_in_loop(obj.set_mode, mode) is False
        self.mock_api.assert_not_called()

    def test_reported_modes(self, setup_entry):
        """Each reported mode string maps back to its mode; unknown ones log a warning."""
        obj = self.get_device("humidifiers", setup_entry)
        for mode, raw_mode in obj.mist_modes.items():
            self.mock_api.return_value = self._details_reporting_mode(setup_entry, raw_mode)
            self.run_in_loop(obj.update)
            assert obj.state.mode == mode
        self.mock_api.return_value = self._details_reporting_mode(setup_entry, "bogus")
        with self.caplog.at_level(logging.WARNING):
            self.run_in_loop(obj.update)
        assert obj.state.mode is None
        assert "Unknown mist mode received: bogus" in self.caplog.text
