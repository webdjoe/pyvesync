"""
Air Purifier and Humidifier Device API Responses

FANS variable is a list of setup_entry's from the device_map

DETAILS_RESPONSES variable is a dictionary of responses from the API
for get_details() methods.  The keys are the device types and the
values are the responses.  The responses are tuples of (response, status)

METHOD_RESPONSES variable is a Default Dictionary of responses from the API. This is
the FunctionResponse variable from the utils module in the tests dir.
The default response is a tuple with the value ({"code": 0, "msg": "success"}, 200).

The values of METHOD_RESPONSES can be a function that takes a single argument or
a static value. The value is checked if callable at runtime and if so, it is called
with the provided argument. If not callable, the value is returned as is.

METHOD_RESPONSES = {
    'DEV_TYPE': defaultdict(
        lambda: {"code": 0, "msg": "success"}
    )
}

# For a function to handle the response
def status_response(request_body=None):
    # do work with request_body
    return request_body, 200

METHOD_RESPONSES['DEV_TYPE']['set_status'] = status_response

# To change the default value for a device type

METHOD_RESPONSES['DEVTYPE'].default_factory = lambda: {"code": 0, "msg": "success"}
"""
from typing import Any
from copy import deepcopy

from pyvesync.device_map import humidifier_modules
from pyvesync.const import HumidifierModes, DeviceStatus, ConnectionStatus, DryingModes
from defaults import TestDefaults, FunctionResponses, build_bypass_v2_response, FunctionResponsesV2

HUMIDIFIERS = [m.setup_entry for m in humidifier_modules]
HUMIDIFIERS_NUM = len(HUMIDIFIERS)


class HumidifierDefaults:
    device_status = DeviceStatus.ON
    connection_status = ConnectionStatus.ONLINE
    humidifier_mode = HumidifierModes.MANUAL
    child_lock_switch = DeviceStatus.OFF
    temperature = 70 * 10
    humidity = 50
    wick_life_percent = 85
    auto_mode_preference = 1
    target_humidity = 60
    mist_level = 3
    virtual_mist_level = 3
    water_lacks = False
    water_tank_lifted = False
    auto_stop = False
    auto_stop_reached = False
    display = True
    display_config = True
    humidity_high = False
    hepa_filter_pct = 78
    # Warm Mist Defaults
    warm_mist_level = 1
    warm_mist_enabled = True
    # Nightlight Default
    nightlight_status = DeviceStatus.OFF
    nightlight_brightness = 0
    nightlight_color_temperature = 4000
    # RGB Nightlight Defaults
    rgb_nightlight_status = "on"
    rgb_nightlight_color_mode = "color"
    rgb_nightlight_brightness = 100
    rgb_nightlight_red = 252
    rgb_nightlight_green = 50
    rgb_nightlight_blue = 0
    # Drying Defaults
    drying_level = 1
    drying_state = DryingModes.DONE
    water_shortage_drying_switch = DeviceStatus.ON
    drying_mode_switch = DeviceStatus.ON
    # Breating Lamp Defaults
    breathing_lamp_switch = DeviceStatus.OFF
    breathing_lamp_color_temperature = 4000
    breathing_lamp_time_interval = 10
    breathing_lamp_brightness_start = 0
    breathing_lamp_brightness_end = 50


HUMIDIFIER_DETAILS: dict[str, Any] = {
    "Classic300S": {
        "enabled": bool(HumidifierDefaults.device_status),
        "humidity": HumidifierDefaults.humidity,
        "mist_virtual_level": HumidifierDefaults.virtual_mist_level,
        "mist_level": HumidifierDefaults.mist_level,
        "mode": HumidifierDefaults.humidifier_mode.value,
        "water_lacks": HumidifierDefaults.water_lacks,
        "humidity_high": HumidifierDefaults.humidity_high,
        "water_tank_lifted": HumidifierDefaults.water_tank_lifted,
        "display": HumidifierDefaults.display,
        "automatic_stop_reach_target": HumidifierDefaults.auto_stop_reached,
        "night_light_brightness": HumidifierDefaults.nightlight_brightness,
        "configuration": {
            "auto_target_humidity": HumidifierDefaults.target_humidity,
            "display": HumidifierDefaults.display_config,
            "automatic_stop": HumidifierDefaults.auto_stop,
        },
    },
    "Classic200S": {
        "enabled": bool(HumidifierDefaults.device_status),
        "mist_virtual_level": HumidifierDefaults.virtual_mist_level,
        "mist_level": HumidifierDefaults.mist_level,
        "mode": HumidifierDefaults.humidifier_mode.value,
        "water_lacks": HumidifierDefaults.water_lacks,
        "water_tank_lifted": HumidifierDefaults.water_tank_lifted,
        "humidity": HumidifierDefaults.humidity,
        "humidity_high": HumidifierDefaults.humidity_high,
        "indicator_light_switch": HumidifierDefaults.display,
        "automatic_stop_reach_target": HumidifierDefaults.auto_stop_reached,
        "configuration": {
            "auto_target_humidity": HumidifierDefaults.target_humidity,
            "indicator_light_switch": HumidifierDefaults.display_config,
            "automatic_stop": HumidifierDefaults.auto_stop,
        },
    },
    "Dual200S": {
        "enabled": bool(HumidifierDefaults.device_status),
        "humidity": HumidifierDefaults.humidity,
        "mist_virtual_level": HumidifierDefaults.virtual_mist_level,
        "mist_level": HumidifierDefaults.mist_level,
        "mode": HumidifierDefaults.humidifier_mode.value,
        "water_lacks": HumidifierDefaults.water_lacks,
        "humidity_high": HumidifierDefaults.humidity_high,
        "water_tank_lifted": HumidifierDefaults.water_tank_lifted,
        "display": HumidifierDefaults.display,
        "automatic_stop_reach_target": HumidifierDefaults.auto_stop_reached,
        "night_light_brightness": HumidifierDefaults.nightlight_brightness,
        "configuration": {
            "auto_target_humidity": HumidifierDefaults.target_humidity,
            "display": HumidifierDefaults.display_config,
            "automatic_stop": HumidifierDefaults.auto_stop,
        },
    },
    "LUH-A602S-WUS": {  # LV600S
        "enabled": bool(HumidifierDefaults.device_status),
        "humidity": HumidifierDefaults.humidity,
        "mist_virtual_level": HumidifierDefaults.virtual_mist_level,
        "mist_level": HumidifierDefaults.mist_level,
        "mode": HumidifierDefaults.humidifier_mode.value,
        "water_lacks": HumidifierDefaults.water_lacks,
        "humidity_high": HumidifierDefaults.humidity_high,
        "water_tank_lifted": HumidifierDefaults.water_tank_lifted,
        "display": HumidifierDefaults.display,
        "automatic_stop_reach_target": HumidifierDefaults.auto_stop_reached,
        "night_light_brightness": HumidifierDefaults.nightlight_brightness,
        "warm_mist_level": HumidifierDefaults.warm_mist_level,
        "warm_mist_enabled": HumidifierDefaults.warm_mist_enabled,
        "configuration": {
            "auto_target_humidity": HumidifierDefaults.target_humidity,
            "display": HumidifierDefaults.display_config,
            "automatic_stop": HumidifierDefaults.auto_stop,
        },
    },
    "LUH-O451S-WUS": {
        "enabled": bool(HumidifierDefaults.device_status),
        "mist_virtual_level": HumidifierDefaults.virtual_mist_level,
        "mist_level": HumidifierDefaults.mist_level,
        "mode": HumidifierDefaults.humidifier_mode.value,
        "water_lacks": HumidifierDefaults.water_lacks,
        "water_tank_lifted": HumidifierDefaults.water_tank_lifted,
        "humidity": HumidifierDefaults.humidity,
        "humidity_high": HumidifierDefaults.humidity_high,
        "display": HumidifierDefaults.display,
        "warm_enabled": HumidifierDefaults.warm_mist_enabled,
        "warm_level": HumidifierDefaults.warm_mist_level,
        "automatic_stop_reach_target": HumidifierDefaults.auto_stop_reached,
        "configuration": {
            "auto_target_humidity": HumidifierDefaults.target_humidity,
            "display": HumidifierDefaults.display_config,
            "automatic_stop": HumidifierDefaults.auto_stop,
        },
        "extension": {"schedule_count": 0, "timer_remain": 0},
    },
    "LUH-O451S-WEU": {
        "enabled": bool(HumidifierDefaults.device_status),
        "mist_virtual_level": HumidifierDefaults.virtual_mist_level,
        "mist_level": HumidifierDefaults.mist_level,
        "mode": HumidifierDefaults.humidifier_mode.value,
        "water_lacks": HumidifierDefaults.water_lacks,
        "water_tank_lifted": HumidifierDefaults.water_tank_lifted,
        "humidity": HumidifierDefaults.humidity,
        "humidity_high": HumidifierDefaults.humidity_high,
        "display": HumidifierDefaults.display,
        "warm_enabled": HumidifierDefaults.warm_mist_enabled,
        "warm_level": HumidifierDefaults.warm_mist_level,
        "automatic_stop_reach_target": HumidifierDefaults.auto_stop_reached,
        "rgbNightLight": {
            "action": HumidifierDefaults.rgb_nightlight_status,
            "colorMode": HumidifierDefaults.rgb_nightlight_color_mode,
            "brightness": HumidifierDefaults.rgb_nightlight_brightness,
            "red": HumidifierDefaults.rgb_nightlight_red,
            "green": HumidifierDefaults.rgb_nightlight_green,
            "blue": HumidifierDefaults.rgb_nightlight_blue,
            "speed": 0,
            "colorSliderLocation": 0,
        },
        "configuration": {
            "auto_target_humidity": HumidifierDefaults.target_humidity,
            "display": HumidifierDefaults.display_config,
            "automatic_stop": HumidifierDefaults.auto_stop,
        },
        "extension": {"schedule_count": 0, "timer_remain": 0},
    },
    "LUH-M101-WUS": {
        "powerSwitch": int(HumidifierDefaults.device_status),
        "humidity": int(HumidifierDefaults.humidity),
        "targetHumidity": int(HumidifierDefaults.target_humidity),
        "virtualLevel": int(HumidifierDefaults.virtual_mist_level),
        "mistLevel": int(HumidifierDefaults.mist_level),
        "workMode": HumidifierDefaults.humidifier_mode.value,
        "waterLacksState": int(HumidifierDefaults.water_lacks),
        "waterTankLifted": int(HumidifierDefaults.water_tank_lifted),
        "autoStopSwitch": int(HumidifierDefaults.auto_stop),
        "autoStopState": int(HumidifierDefaults.auto_stop_reached),
        "screenSwitch": int(HumidifierDefaults.display_config),
        "screenState": int(HumidifierDefaults.display),
        "scheduleCount": 0,
        "timerRemain": 0,
        "errorCode": 0,
    },
    "LUH-M101S-WEUR": {
        "powerSwitch": int(DeviceStatus.ON),
        "humidity": HumidifierDefaults.humidity,
        "targetHumidity": HumidifierDefaults.target_humidity,
        "virtualLevel": HumidifierDefaults.virtual_mist_level,
        "mistLevel": HumidifierDefaults.mist_level,
        "workMode": HumidifierDefaults.humidifier_mode.value,
        "waterLacksState": int(HumidifierDefaults.water_lacks),
        "waterTankLifted": int(HumidifierDefaults.water_tank_lifted),
        "autoStopSwitch": int(HumidifierDefaults.auto_stop),
        "autoStopState": int(HumidifierDefaults.auto_stop_reached),
        "screenSwitch": int(HumidifierDefaults.display_config),
        "screenState": int(HumidifierDefaults.display),
        "nightLight": {
            "nightLightSwitch": int(HumidifierDefaults.nightlight_status),
            "brightness": HumidifierDefaults.nightlight_brightness,
        },
        "scheduleCount": 0,
        "timerRemain": 0,
        "errorCode": 0,
    },
    "LEH-S601S": {
        "powerSwitch": int(DeviceStatus.ON),
        "humidity": HumidifierDefaults.humidity,
        "targetHumidity": HumidifierDefaults.target_humidity,
        "virtualLevel": HumidifierDefaults.virtual_mist_level,
        "mistLevel": HumidifierDefaults.mist_level,
        "workMode": HumidifierDefaults.humidifier_mode.value,
        "waterLacksState": int(HumidifierDefaults.water_lacks),
        "waterTankLifted": int(HumidifierDefaults.water_tank_lifted),
        "autoStopSwitch": int(HumidifierDefaults.auto_stop),
        "autoStopState": int(HumidifierDefaults.auto_stop_reached),
        "screenSwitch": int(HumidifierDefaults.display_config),
        "screenState": int(HumidifierDefaults.display),
        "scheduleCount": 0,
        "timerRemain": 0,
        "errorCode": 0,
        "dryingMode": {
            "dryingLevel": HumidifierDefaults.drying_level,
            "autoDryingSwitch": int(HumidifierDefaults.drying_mode_switch),
            "dryingState": int(HumidifierDefaults.drying_state),
            "dryingRemain": 7200,
        },
        "autoPreference": HumidifierDefaults.auto_mode_preference,
        "childLockSwitch": int(HumidifierDefaults.child_lock_switch),
        "filterLifePercent": HumidifierDefaults.wick_life_percent,
        "temperature": HumidifierDefaults.temperature,
    },
    "LEH-S451S": {  # Superior Studio Smart 450S - mirrors a real getHumidifierStatus
        "powerSwitch": int(DeviceStatus.ON),
        "humidity": HumidifierDefaults.humidity,
        "targetHumidity": HumidifierDefaults.target_humidity,
        "virtualLevel": 18,
        "mistLevel": HumidifierDefaults.mist_level,
        "workMode": "fan",  # manual mode; this model reports it as "fan"
        "waterLacksState": int(HumidifierDefaults.water_lacks),
        "waterTankLifted": int(HumidifierDefaults.water_tank_lifted),
        "autoStopSwitch": int(HumidifierDefaults.auto_stop),
        "autoStopState": int(HumidifierDefaults.auto_stop_reached),
        "screenSwitch": int(HumidifierDefaults.display_config),
        "screenState": int(HumidifierDefaults.display),
        "scheduleCount": 2,
        "timerRemain": 0,
        "totalWorkTime": 19800,
        "supportCalibrationSensors": ["humidity"],
        "errorCodes": [],  # note: list, no `errorCode` key on this model
        "autoPreference": 5,
        "childLockSwitch": int(HumidifierDefaults.child_lock_switch),
        "filterLifePercent": HumidifierDefaults.wick_life_percent,
        "workDuration": 20220,
        "filterRemainDay": 729,
        "resetFilterDate": 0,
        "temperature": HumidifierDefaults.temperature,
        "waterShortageDryingSwitch": 0,
        "dryingMode": {
            "dryingLevel": HumidifierDefaults.drying_level,
            "autoDryingSwitch": int(HumidifierDefaults.drying_mode_switch),
            "dryingState": int(HumidifierDefaults.drying_state),
            "dryingRemain": 0,
            "dryingLevelInfo": [
                {"dryingLevel": 1, "totalTimeSec": 12000},
                {"dryingLevel": 2, "totalTimeSec": 5400},
                {"dryingLevel": 3, "totalTimeSec": 3600},
            ],
        },
        "cleaningTotalTime": 1200,
        "totalSteps": {},
        "dirtyWater": 0,
        "exceptionType": 0,
        "sleepFanLevel": 1,
        "maxFanLevel": 34,
        "fanLevelNoise": [
            {"noiseId": 0, "minLevel": 1, "maxLevel": 10},
            {"noiseId": 1, "minLevel": 11, "maxLevel": 20},
            {"noiseId": 2, "minLevel": 21, "maxLevel": 30},
            {"noiseId": 3, "minLevel": 31, "maxLevel": 34},
        ],
        "totalSaveWater": 96,
        "maintainRecords": {
            "preCleanTime": 0,
            "nextCleanTime": 0,
            "preDryTime": 1791265783,
            "nextDryTime": 1791870583,
        },
        "afterDryLastHumidityTime": 1791306620,
        "fanLevels": [
            {"fanLevelId": 1, "minLevel": 1, "maxLevel": 18},
            {"fanLevelId": 2, "minLevel": 19, "maxLevel": 30},
            {"fanLevelId": 3, "minLevel": 31, "maxLevel": 34},
        ],
        "runningError": 0,
        "errorOccurs": 0,
        "finishMaintainProcess": 0,
        "humidUnreachableState": 0,
    },
    "LEH-B381S": {  # Sprout Humidifier
        "powerSwitch": int(HumidifierDefaults.device_status),
        "humidity": HumidifierDefaults.humidity,
        "targetHumidity": HumidifierDefaults.target_humidity,
        "virtualLevel": HumidifierDefaults.virtual_mist_level,
        "mistLevel": HumidifierDefaults.mist_level,
        "workMode": HumidifierDefaults.humidifier_mode.value,
        "waterLacksState": int(HumidifierDefaults.water_lacks),
        "waterTankLifted": int(HumidifierDefaults.water_tank_lifted),
        "autoStopSwitch": int(HumidifierDefaults.auto_stop),
        "autoStopState": int(HumidifierDefaults.auto_stop_reached),
        "screenSwitch": int(HumidifierDefaults.display_config),
        "screenState": int(HumidifierDefaults.display),
        "autoModePreference": HumidifierDefaults.auto_mode_preference,
        "autoPreference": 4,  # Unknown value - autoModePreference shows the set mode
        "dryingMode": {
            "dryingLevel": HumidifierDefaults.drying_level,
            "autoDryingSwitch": HumidifierDefaults.drying_mode_switch,
            "dryingState": int(HumidifierDefaults.drying_state),
            "dryingRemain": 0,
        },
        "waterShortageDryingSwitch": int(HumidifierDefaults.water_shortage_drying_switch),
        "childLockSwitch": int(HumidifierDefaults.child_lock_switch),
        "filterLifePercent": HumidifierDefaults.wick_life_percent,
        "hepaFilterLifePercent": HumidifierDefaults.hepa_filter_pct,
        "sensorContent": {
            "selfSensorMac": "a4:c1:38:83:16:9b",
            "selfSenorBattery": 100,
            "selfSensorStatus": "on",
        },
        "temperature": HumidifierDefaults.temperature,
        "nightLight": {
            "nightLightSwitch": int(HumidifierDefaults.nightlight_status),
            "brightness": HumidifierDefaults.nightlight_brightness,
            "colorTemperature": HumidifierDefaults.nightlight_color_temperature,
        },
        "breathingLamp": {
            "breathingLampSwitch": int(HumidifierDefaults.breathing_lamp_switch),
            "colorTemperature": HumidifierDefaults.breathing_lamp_color_temperature,
            "timeInterval": HumidifierDefaults.breathing_lamp_time_interval,
            "brightnessStart": HumidifierDefaults.breathing_lamp_brightness_start,
            "brightnessEnd": HumidifierDefaults.breathing_lamp_brightness_end,
        },
        "lampSwitch": int(HumidifierDefaults.breathing_lamp_switch),
        "lampType": 1,
        "dumpedState": 0,
        "guardingInfo": {"guarding": 1, "remainTS": 0},
        "roomSize": 242,
        "supportLampAct": 1,
        "lastDryingCompletedTime": 1764685402,
        "afterDryLastHumidityTime": 1764651910,
    },
    "LUH-A603S-WUS": {  # LV600S with warm mist
        "powerSwitch": int(DeviceStatus.ON),
        "humidity": HumidifierDefaults.humidity,
        "targetHumidity": HumidifierDefaults.target_humidity,
        "virtualLevel": HumidifierDefaults.virtual_mist_level,
        "mistLevel": HumidifierDefaults.mist_level,
        "workMode": HumidifierDefaults.humidifier_mode.value,
        "waterLacksState": int(HumidifierDefaults.water_lacks),
        "waterTankLifted": int(HumidifierDefaults.water_tank_lifted),
        "autoStopSwitch": int(HumidifierDefaults.auto_stop),
        "autoStopState": int(HumidifierDefaults.auto_stop_reached),
        "screenSwitch": int(HumidifierDefaults.display_config),
        "screenState": int(HumidifierDefaults.display),
        "scheduleCount": 0,
        "timerRemain": 0,
        "errorCode": 0,
        "totalWorkTime": 0,
        "warmPower": HumidifierDefaults.warm_mist_enabled,
        "warmLevel": HumidifierDefaults.warm_mist_level,
    },
}
"""This dictionary contains the details response for each humidifier.

It stores the innermost result that is passed to the DETAILS_RESPONSE variable where
the full API response is built."""
HUMIDIFIER_DETAILS["LUH-O451S-WUSR"] = deepcopy(HUMIDIFIER_DETAILS["LUH-O451S-WUS"])
HUMIDIFIER_DETAILS["LUH-D301S-WUSR"] = deepcopy(HUMIDIFIER_DETAILS["Dual200S"])
# Reported by a real LUH-D301S-WUSR (home-assistant/core#160387), which has no
# `night_light_brightness`.
del HUMIDIFIER_DETAILS["LUH-D301S-WUSR"]["night_light_brightness"]
HUMIDIFIER_DETAILS["LUH-D301S-WUSR"]["rgbNightLight"] = {
    "action": "on",
    "colorMode": "color",
    "speed": 0,
    "brightness": 78,
    "red": 17,
    "green": 198,
    "blue": 155,
    "colorSliderLocation": 51,
}


DETAILS_RESPONSES = {
    "Classic300S": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["Classic300S"]),
    "Classic200S": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["Classic200S"]),
    "Dual200S": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["Dual200S"]),
    "LUH-D301S-WUSR": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LUH-D301S-WUSR"]),
    "LUH-A602S-WUS": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LUH-A602S-WUS"]),
    "LUH-A603S-WUS": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LUH-A603S-WUS"]),
    "LUH-O451S-WUS": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LUH-O451S-WUS"]),
    "LUH-O451S-WUSR": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LUH-O451S-WUSR"]),
    "LUH-O451S-WEU": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LUH-O451S-WEU"]),
    "LUH-M101S-WEUR": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LUH-M101S-WEUR"]),
    "LUH-M101S-WUS": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LUH-M101-WUS"]),
    "LEH-S601S": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LEH-S601S"]),
    "LEH-S451S": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LEH-S451S"]),
    "LEH-B381S": build_bypass_v2_response(inner_result=HUMIDIFIER_DETAILS["LEH-B381S"]),
}


FunctionResponses.default_factory = lambda: (
    {
        "traceId": TestDefaults.trace_id,
        "code": 0,
        "msg": "request success",
        "result": {"traceId": TestDefaults.trace_id, "code": 0},
    },
    200,
)

METHOD_RESPONSES = {
    "Classic300S": deepcopy(FunctionResponsesV2),
    "Classic200S": deepcopy(FunctionResponsesV2),
    "Dual200S": deepcopy(FunctionResponsesV2),
    "LUH-D301S-WUSR": deepcopy(FunctionResponsesV2),
    "LUH-A602S-WUS": deepcopy(FunctionResponsesV2),
    "LUH-A603S-WUS": deepcopy(FunctionResponsesV2),
    "LUH-O451S-WUS": deepcopy(FunctionResponsesV2),
    "LUH-O451S-WUSR": deepcopy(FunctionResponsesV2),
    "LUH-O451S-WEU": deepcopy(FunctionResponsesV2),
    "LUH-M101S-WEUR": deepcopy(FunctionResponsesV2),
    "LUH-M101S-WUS": deepcopy(FunctionResponsesV2),
    "LEH-S601S": deepcopy(FunctionResponsesV2),
    "LEH-S451S": deepcopy(FunctionResponsesV2),
    "LEH-B381S": deepcopy(FunctionResponsesV2),
}


# Add responses for methods with different responses than the default

# Timer Responses

# for k in AIR_MODELS:
#     METHOD_RESPONSES[k]["set_timer"] = (INNER_RESULT({"id": 1}), 200)
#     METHOD_RESPONSES[k]["get_timer"] = (
#         INNER_RESULT({"id": 1, "remain": 100, "total": 100, "action": "off"}),
#         200,
#     )
# FAN_TIMER = helpers.Timer(100, "off")
