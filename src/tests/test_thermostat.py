"""Thermostat measurements from the Aura status response."""

from __future__ import annotations

from dataclasses import dataclass, field

from mashumaro import field_options

from pyvesync.device_map import get_thermostat
from pyvesync.const import HumidifierFeatures
from pyvesync.models.base_models import categorical, measurement, nested, setting, status
from pyvesync.devices.vesyncthermostat import VeSyncAuraThermostat
from pyvesync.models.vesync_models import ResponseDeviceDetailsModel

from base_test_cases import TestBase
from call_json import DeviceList
from call_json_thermostat import THERMOSTAT_DETAILS
from defaults import build_bypass_v2_response


class TestThermostatMeasurements(TestBase):
    def test_model_only_fields(self):
        """A response field alone can expose a scalar without adding a state attribute."""

        @dataclass
        class Result:
            CO2: float | None = field(metadata=measurement(unit="ppm"))
            PM25: int = field(metadata=measurement(unit="μg/m³"))
            testMode: int = field(metadata=setting(options_from="supported_work_modes"))
            customFlag: bool = field(metadata={**field_options(alias="flag"), **status()})
            temperature: float = field(metadata=measurement())
            rawValue: int = field(metadata=measurement(source="no_such_source"))
            heatToTemp: int | None = field(default=None, metadata=setting())
            otherData: int = 5

        config = get_thermostat("LTM-A401S-WUS")
        details = ResponseDeviceDetailsModel.from_dict(DeviceList.device_list_item(config))
        thermostat = VeSyncAuraThermostat(details, self.manager, config)
        state = thermostat.state
        thermostat.supported_work_modes = [1, 2]
        response = Result(0, 12, 1, False, 50, 20)
        state.set_measurement_sources(response)
        snapshot = state.readings
        assert {
            key: r["value"] for key, r in snapshot.items() if r["kind"] == "measurement"
        } == {"co2": 0, "pm25": 12}
        assert snapshot["co2"]["unit"] == "ppm"
        assert snapshot["test_mode"]["options"] == [1, 2]
        assert snapshot["custom_flag"]["value"] is False
        assert "other_data" not in snapshot
        assert "raw_value" not in snapshot
        assert "temperature" not in snapshot  # the existing state attribute is None
        assert not hasattr(state, "co2")
        assert "co2" not in state.to_dict()
        state.temperature = 15
        thermostat.supported_work_modes = [2, 3]
        response.CO2 = 999
        assert state.readings["co2"]["value"] == 0
        assert state.readings["temperature"]["value"] == 15
        assert state.readings["test_mode"]["options"] == [2, 3]
        assert snapshot["test_mode"]["options"] == [1, 2]

        for value in (None, float("nan"), float("inf"), False, "malformed"):
            response.CO2 = value
            state.set_measurement_sources(response)
            assert "co2" not in state.readings
        state.set_measurement_sources(response, raw={"flag": False})
        assert state.readings["custom_flag"]["value"] is False
        assert "pm25" not in state.readings
        state.heat_to_temp = 70
        assert "heat_to_temp" not in state.readings
        state.set_measurement_sources(Result)
        assert {
            key: r["value"] for key, r in state.readings.items() if r["kind"] == "measurement"
        } == {"temperature": 15}
        assert "custom_flag" not in state.readings
        state.heat_to_temp = None
        state.set_measurement_sources(response, raw={})
        assert all(r["kind"] != "measurement" for r in state.readings.values())
        assert "heat_to_temp" not in state.readings
        assert "test_mode" not in state.readings
        state.heat_to_temp = 72
        assert state.readings["heat_to_temp"]["value"] == 72

        response.heatToTemp = 0
        state.heat_to_temp = 0
        state.set_measurement_sources(response, raw={})
        assert "heat_to_temp" not in state.readings
        state.heat_to_temp = 71
        state.mark_setting_updated("heat_to_temp")
        assert state.readings["heat_to_temp"]["value"] == 71

    def test_nested_readings(self):
        @dataclass
        class Child:
            label: str = field(metadata=categorical("category", ["low", "high"]))
            enabled: bool = field(metadata={
                **field_options(alias="switch"),
                **setting(writable_feature=HumidifierFeatures.AUTO_STOP),
            })
            available: bool = field(metadata=status(requires_feature=HumidifierFeatures.AUTO_STOP))

        @dataclass
        class Result:
            group: Child = field(metadata={**nested(), **field_options(alias="settings")})
            ignored: Child
            items: list[Child] = field(metadata=nested())

        config = get_thermostat("LTM-A401S-WUS")
        details = ResponseDeviceDetailsModel.from_dict(DeviceList.device_list_item(config))
        state = VeSyncAuraThermostat(details, self.manager, config).state
        child = Child("low", False, True)
        response = Result(child, Child("high", True, True), [Child("high", True, True)])
        state.set_measurement_sources(response)
        assert state.readings["category"]["value"] == "low"
        assert state.readings["category"]["kind"] == "category"
        assert not state.readings["enabled"]["writable"]
        assert "available" not in state.readings
        state.features = [HumidifierFeatures.AUTO_STOP]
        assert state.readings["enabled"]["writable"]
        assert state.readings["available"]["value"] is True
        state.set_measurement_sources(response, raw={"settings": {"switch": False}})
        assert state.readings["enabled"]["value"] is False
        assert "available" not in state.readings
        assert "category" not in state.readings
        state.bind_nested_readings(child)
        assert state.readings["category"]["value"] == "low"
        state.set_measurement_sources(response, raw={})
        assert "enabled" not in state.readings
        assert "category" not in state.readings

    def test_temperature_units(self):
        entry = "LTM-A401S-WUS"
        config = get_thermostat(entry)
        details = ResponseDeviceDetailsModel.from_dict(DeviceList.device_list_item(config))
        thermostat = VeSyncAuraThermostat(details, self.manager, config)
        state = thermostat.state
        assert all(r["kind"] != "measurement" for r in state.readings.values())
        for reported, unit in [("f", "°F"), ("foo", None), ("c", "°C"), ("unknown", None)]:
            status = THERMOSTAT_DETAILS[entry] | {"tempUnit": reported}
            self.mock_api.return_value = build_bypass_v2_response(inner_result=status), 200
            self.run_in_loop(thermostat.get_details)
            readings = state.readings
            assert {
                key: r["value"] for key, r in readings.items() if r["kind"] == "measurement"
            } == {"temperature": 75.57, "humidity": 56}
            assert readings["humidity"]["unit"] == "%"
            assert readings["temperature"].get("unit") == unit
            assert readings["heat_to_temp"].get("unit") == unit
            assert readings["cool_to_temp"].get("unit") == unit
            assert readings["work_mode"]["value"] is state.work_mode
            assert readings["work_mode"]["options"] == thermostat.supported_work_modes
            assert readings["work_mode"]["kind"] == "setting"
            assert readings["work_status"]["kind"] == "status"
