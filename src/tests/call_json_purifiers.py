"""
Air Purifier Device API Responses

FANS variable is a list of device types

DETAILS_RESPONSES variable is a dictionary of responses from the API
for get_details() methods.  The keys are the device types and the
values are the responses.  The responses are tuples of (response, status)

METHOD_RESPONSES variable is a defaultdict of responses from the API. This is
the FunctionResponse variable from the utils module in the tests dir.
The default response is a tuple with the value ({"code": 0, "msg": "success"}, 200).

The values of METHOD_RESPONSES can be a function that takes a single argument or
a static value. The value is checked if callable at runtime and if so, it is called
with the provided argument. If not callable, the value is returned as is.

METHOD_RESPONSES = {
    'DEV_TYPE': defaultdict(
        lambda: ({"code": 0, "msg": "success"}, 200))
    )
}

# For a function to handle the response
def status_response(request_body=None):
    # do work with request_body
    return request_body, 200

METHOD_RESPONSES['DEV_TYPE']['set_status'] = status_response

# To change the default value for a device type

METHOD_RESPONSES['DEVTYPE'].default_factory = lambda: ({"code": 0, "msg": "success"}, 200)
"""

from copy import deepcopy
from typing import Any
from pyvesync.device_map import purifier_modules
from pyvesync.const import ConnectionStatus, PurifierModes, DeviceStatus, AirQualityLevel
from defaults import (
    TestDefaults,
    FunctionResponses,
    build_bypass_v2_response,
    build_bypass_v1_response,
    FunctionResponsesV1,
    FunctionResponsesV2,
)


PURIFIER_MODELS = [m.setup_entry for m in purifier_modules]
# FANS = ['Core200S', 'Core300S', 'Core400S', 'Core600S', 'LV-PUR131S', 'LV600S',
#         'Classic300S', 'Classic200S', 'Dual200S', 'LV600S']
PURIFIERS_NUM = len(PURIFIER_MODELS)


class PurifierDefaults:
    purifier_mode = PurifierModes.MANUAL.value
    air_quality_enum = AirQualityLevel.GOOD
    fan_level = 1
    fan_set_level = 2
    filter_life = 80
    humidity = 50
    night_light = DeviceStatus.ON
    display = DeviceStatus.ON
    display_config = DeviceStatus.ON
    display_forever = True
    light_detection = False
    light_detected = True
    child_lock = DeviceStatus.ON
    air_quality_level = 1
    filter_open = 0
    aq_percent = 75
    air_quality_value_pm25 = 3
    pm1 = 10
    pm10 = 5
    rotate_angle = 45
    voc = 120
    co2 = 669
    temperature = 791


PURIFIER_DETAILS: dict[str, dict[str, Any]] = {
    "Core200S": {
        "enabled": True,
        "filter_life": PurifierDefaults.filter_life,
        "mode": PurifierDefaults.purifier_mode,
        "level": PurifierDefaults.fan_level,
        "display": bool(PurifierDefaults.display),
        "child_lock": bool(PurifierDefaults.child_lock),
        "night_light": PurifierDefaults.night_light.value,
        "configuration": {
            "display": bool(PurifierDefaults.display),
            "display_forever": PurifierDefaults.display_forever,
        },
        "device_error_code": 0,
    },
    "Core300S": {
        "enabled": True,
        "filter_life": PurifierDefaults.filter_life,
        "mode": PurifierDefaults.purifier_mode,
        "level": PurifierDefaults.fan_level,
        "air_quality": PurifierDefaults.air_quality_enum.value,
        "air_quality_value": PurifierDefaults.air_quality_value_pm25,
        "display": bool(PurifierDefaults.display),
        "child_lock": bool(PurifierDefaults.child_lock),
        "configuration": {
            "display": bool(PurifierDefaults.display_config),
            "display_forever": PurifierDefaults.display_forever,
            "auto_preference": {"type": "default", "room_size": 0},
        },
        "extension": {"schedule_count": 0, "timer_remain": 0},
        "device_error_code": 0,
    },
    "Core400S": {
        "enabled": True,
        "filter_life": PurifierDefaults.filter_life,
        "mode": PurifierDefaults.purifier_mode,
        "level": PurifierDefaults.fan_level,
        "air_quality": PurifierDefaults.air_quality_enum.value,
        "air_quality_value": PurifierDefaults.air_quality_value_pm25,
        "display": bool(PurifierDefaults.display),
        "child_lock": bool(PurifierDefaults.child_lock),
        "configuration": {
            "display": bool(PurifierDefaults.display_config),
            "display_forever": PurifierDefaults.display_forever,
            "auto_preference": {"type": "default", "room_size": 0},
        },
        "extension": {"schedule_count": 0, "timer_remain": 0},
        "device_error_code": 0,
    },
    "Core600S": {
        "enabled": True,
        "filter_life": PurifierDefaults.filter_life,
        "mode": PurifierDefaults.purifier_mode,
        "level": PurifierDefaults.fan_level,
        "air_quality": PurifierDefaults.air_quality_enum.value,
        "air_quality_value": PurifierDefaults.air_quality_value_pm25,
        "display": bool(PurifierDefaults.display),
        "child_lock": bool(PurifierDefaults.child_lock),
        "configuration": {
            "display": bool(PurifierDefaults.display_config),
            "display_forever": PurifierDefaults.display_forever,
            "auto_preference": {"type": "default", "room_size": 0},
        },
        "extension": {"schedule_count": 0, "timer_remain": 0},
        "device_error_code": 0,
    },
    "LV-PUR131S": {
        "screenStatus": PurifierDefaults.display.value,
        "filterLife": {
            "change": False,
            "useHour": 3520,
            "percent": PurifierDefaults.filter_life,
        },
        "activeTime": TestDefaults.active_time,
        "timer": None,
        "scheduleCount": 0,
        "schedule": None,
        "levelNew": PurifierDefaults.fan_set_level,
        "airQuality": str(PurifierDefaults.air_quality_enum),
        "level": PurifierDefaults.fan_level,
        "mode": PurifierDefaults.purifier_mode,
        "deviceName": "Levoit 131S Air Purifier",
        "currentFirmVersion": "2.0.58",
        "childLock": PurifierDefaults.child_lock.value,
        "deviceStatus": DeviceStatus.ON.value,
        "deviceImg": "https://image.vesync.com/defaultImages/deviceDefaultImages/airpurifier131_240.png",
        "connectionStatus": ConnectionStatus.ONLINE.value,
    },
    "LV-RH131S": {
        "enabled": bool(DeviceStatus.ON),
        "filter_life": PurifierDefaults.filter_life,
        "mode": PurifierDefaults.purifier_mode,
        "level": PurifierDefaults.fan_level,
        "air_quality": PurifierDefaults.air_quality_level,
        "display": PurifierDefaults.display,
        "child_lock": PurifierDefaults.child_lock,
        "buzzer": True,
        "configuration": {},
        "extension": {"schedule_count": 0, "timer_remain": 0},
    },
    "LAP-V102S": {  # Vital 100S
        "powerSwitch": int(DeviceStatus.ON),
        "filterLifePercent": PurifierDefaults.filter_life,
        "workMode": PurifierDefaults.purifier_mode,
        "manualSpeedLevel": PurifierDefaults.fan_set_level,
        "fanSpeedLevel": PurifierDefaults.fan_level,
        "AQLevel": int(PurifierDefaults.air_quality_enum),
        "PM25": PurifierDefaults.air_quality_value_pm25,
        "screenState": int(PurifierDefaults.display),
        "childLockSwitch": int(PurifierDefaults.child_lock),
        "screenSwitch": int(PurifierDefaults.display_config),
        "lightDetectionSwitch": int(PurifierDefaults.light_detection),
        "environmentLightState": int(PurifierDefaults.light_detected),
        "autoPreference": {"autoPreferenceType": "default", "roomSize": 600},
        "scheduleCount": 0,
        "timerRemain": 0,
        "efficientModeTimeRemain": 0,
        "errorCode": 0,
    },
    "LAP-V201S": {  # Vital 200S
        "powerSwitch": int(DeviceStatus.ON),
        "filterLifePercent": PurifierDefaults.filter_life,
        "workMode": PurifierDefaults.purifier_mode,
        "manualSpeedLevel": PurifierDefaults.fan_set_level,
        "fanSpeedLevel": PurifierDefaults.fan_level,
        "AQLevel": PurifierDefaults.air_quality_enum.value,
        "PM25": PurifierDefaults.air_quality_value_pm25,
        "screenState": PurifierDefaults.display,
        "childLockSwitch": PurifierDefaults.child_lock,
        "screenSwitch": PurifierDefaults.display_config,
        "lightDetectionSwitch": PurifierDefaults.light_detection,
        "environmentLightState": PurifierDefaults.light_detected,
        "autoPreference": {"autoPreferenceType": "default", "roomSize": 0},
        "scheduleCount": 0,
        "timerRemain": 0,
        "efficientModeTimeRemain": 0,
        "sleepPreference": {
            "sleepPreferenceType": "default",
            "cleaningBeforeBedSwitch": 1,
            "cleaningBeforeBedSpeedLevel": 3,
            "cleaningBeforeBedMinutes": 5,
            "whiteNoiseSleepAidSwitch": 1,
            "whiteNoiseSleepAidSpeedLevel": 1,
            "whiteNoiseSleepAidMinutes": 45,
            "duringSleepSpeedLevel": 5,
            "duringSleepMinutes": 480,
            "afterWakeUpPowerSwitch": 1,
            "afterWakeUpWorkMode": "auto",
            "afterWakeUpFanSpeedLevel": 1,
        },
        "errorCode": 0,
    },
    "EL551S": {  # Everest Air
        "fanRotateAngle": PurifierDefaults.rotate_angle,
        "filterOpenState": PurifierDefaults.filter_open,
        "powerSwitch": int(DeviceStatus.ON),
        "filterLifePercent": PurifierDefaults.filter_life,
        "workMode": PurifierDefaults.purifier_mode,
        "manualSpeedLevel": PurifierDefaults.fan_set_level,
        "fanSpeedLevel": PurifierDefaults.fan_level,
        "AQLevel": PurifierDefaults.air_quality_enum.value,
        "AQPercent": PurifierDefaults.aq_percent,
        "PM25": PurifierDefaults.air_quality_value_pm25,
        "PM1": PurifierDefaults.pm1,
        "PM10": PurifierDefaults.pm10,
        "screenState": int(PurifierDefaults.display),
        "childLockSwitch": int(PurifierDefaults.child_lock),
        "screenSwitch": int(PurifierDefaults.display_config),
        "lightDetectionSwitch": int(PurifierDefaults.light_detection),
        "environmentLightState": int(PurifierDefaults.light_detected),
        "autoPreference": {"autoPreferenceType": "default", "roomSize": 0},
        "routine": {"routineType": "normal", "runSeconds": 0},
        "scheduleCount": 0,
        "timerRemain": 0,
        "efficientModeTimeRemain": 0,
        "ecoModeRunTime": 0,
        "errorCode": 0,
    },
    "LAP-B851S-WUS": {
        "powerSwitch": TestDefaults.bin_toggle,
        "workMode": PurifierDefaults.purifier_mode,
        "manualSpeedLevel": PurifierDefaults.fan_set_level,
        "fanSpeedLevel": PurifierDefaults.fan_level,
        "PM25": PurifierDefaults.air_quality_value_pm25,
        "PM1": PurifierDefaults.pm1,
        "PM10": PurifierDefaults.pm10,
        "screenState": int(PurifierDefaults.display),
        "childLockSwitch": int(PurifierDefaults.child_lock),
        "screenSwitch": int(PurifierDefaults.display_config),
        "lampType": 0,
        "roomSize": 242,
        "lampSwitch": int(PurifierDefaults.display),
        "autoPreference": {"autoPreferenceType": "default", "roomSize": 630},
        "scheduleCount": 0,
        "timerRemain": 0,
        "efficientModeTimeRemain": 1182,
        "humidity": PurifierDefaults.humidity,
        "AQI": PurifierDefaults.aq_percent,
        "AQLevel": PurifierDefaults.air_quality_level,
        "VOC": PurifierDefaults.voc,
        "CO2": PurifierDefaults.co2,
        "temperature": PurifierDefaults.temperature,
        "nightLight": {
            "nightLightSwitch": int(PurifierDefaults.night_light),
            "brightness": TestDefaults.brightness,
            "colorTemperature": TestDefaults.color_temp_k,
        },
        "breathingLamp": {
            "breathingLampSwitch": TestDefaults.bin_toggle,
            "colorTemperature": TestDefaults.color_temp_k,
            "timeInterval": 5,
            "brightnessStart": 10,
            "brightnessEnd": 90,
        },
        "errorCode": 0,
        "dumpedState": 0,
        "whiteNoiseInfo": {
            "playStatus": 0,
            "soundId": 100006,
            "countDown": 1800,
            "countingDown": 1800,
            "downloadStatus": 2,
        },
        "guardingInfo": {"guarding": 0, "remainTS": 100},
    },
    "LAP-P501S": {  # Vital Pet Pro, shape from captured getPurifierStatus
        "powerSwitch": int(DeviceStatus.ON),
        "workMode": PurifierDefaults.purifier_mode,
        "manualSpeedLevel": PurifierDefaults.fan_set_level,
        "fanSpeedLevel": PurifierDefaults.fan_level,
        "AQLevel": PurifierDefaults.air_quality_level,
        "PM25": PurifierDefaults.air_quality_value_pm25,
        "VOC": 1,
        "odorLevel": 1,
        "filterLifePercent": PurifierDefaults.filter_life,
        "filterRemainDay": 159,
        "filterOpenState": PurifierDefaults.filter_open,
        "resetFilterDate": 0,
        "screenState": int(PurifierDefaults.display),
        "screenSwitch": int(PurifierDefaults.display_config),
        "screenPreference": {
            "screenOnType": 1,
            "screenStartTime": 28800,
            "screenEndTime": 79200,
        },
        "childLockSwitch": int(PurifierDefaults.child_lock),
        "childLockPreference": {
            "childLockAutoSwitch": 0,
            "childLockAutoSwitchTime": 60,
        },
        "buzzerSwitch": 1,
        "autoCleanPreference": {
            "autoCleanState": 0,
            "autoCleanRemainTime": 0,
            "autoCleanTotalTime": 0,
            "previousCleanTime": 20,
        },
        "scheduleCount": 0,
        "timerRemain": 0,
        "errorCode": 0,
        "errorCodes": [],
        "cumulativeCleanAir": 66337,
        "totalCleanAir": 66337,
    },
    # Vital Pet (LAP-P201S-WUS). SYNTHETIC, not captured: no P201S capture exists.
    # The field set is the getPurifierStatus list reported in PR #535 (13 required
    # fields plus the optional ones below), with types from APK 6.0.10
    # PurifierModeStatus. The values are made up. This is an exception, under the
    # maintainer's 2026-11-25 evidence instruction, to the rule that response
    # bodies come from captures. No light, efficient-mode or self-cleaning fields.
    "LAP-P201S": {
        "powerSwitch": 1,
        "workMode": PurifierDefaults.purifier_mode,
        "manualSpeedLevel": 3,
        "fanSpeedLevel": PurifierDefaults.fan_level,
        "AQLevel": 2,
        "PM25": 12,
        "VOC": 2,
        "odorLevel": 1,
        "filterLifePercent": 90,
        "filterRemainDay": 120,
        "resetFilterDate": 0,
        "screenState": 1,
        "screenSwitch": 1,
        "screenPreference": {
            "screenOnType": 1,
            "screenStartTime": 25200,
            "screenEndTime": 75600,
        },
        "childLockSwitch": 0,
        "childLockPreference": {
            "childLockAutoSwitch": 1,
            "childLockAutoSwitchTime": 120,
        },
        "buzzerSwitch": 0,
        "scheduleCount": 0,
        "timerRemain": 0,
        "errorCode": 0,
        "errorCodes": [],
        "cumulativeCleanAir": 1000,
        "totalCleanAir": 1000,
    },
    # Core 300S MaxAQ / Eleva 300X (LAP-C341S-WUSZ). Captured: the inner
    # getPurifierStatus result of HAR entry #264 (app 5.9.90, 2026-11-01),
    # verbatim except the redacted sensorId.
    "LAP-C341S": {
        "powerSwitch": 1,
        "filterLifePercent": 96,
        "filterRemainDay": 686,
        "carbonFilterLifePercent": 86,
        "carbonFilterResetDate": 0,
        "preFilterLifePercent": 0,
        "preFilterLastCleanDate": 1784246150,
        "curFilterCert": 1,
        "authenticatedTsInSec": 1784246136,
        "workMode": "manual",
        "manualSpeedLevel": 1,
        "fanSpeedLevel": 1,
        "AQLevel": 1,
        "PM25": 2,
        "PM1": 1,
        "PM10": 3,
        "AQI": 20,
        "screenState": 1,
        "childLockSwitch": 0,
        "screenSwitch": 1,
        "lightDetectionSwitch": 1,
        "environmentLightState": 1,
        "resetFilterDate": 1783624293,
        "totalCleanAir": 166616,
        "timerRemain": 0,
        "autoPreference": {"autoPreferenceType": "default"},
        "scheduleCount": 0,
        "errorCode": 0,
        "errorCodes": [],
        "group": 1,
        "standbyGuardSwitch": 1,
        "manualGuardSwitch": 1,
        "sleepGuardSwitch": 1,
        "quietPeriod": {
            "quietPeriodSwitch": 0,
            "modeIdx": 0,
            "startTime": 79200,
            "endTime": 21600,
        },
        "dataScheduleRules": 1,
        "sensorInfos": [
            {
                "sensorId": "<redacted>",
                "sensorType": 2,
                "inUse": True,
                "PM1": 1,
                "PM25": 2,
                "PM10": 3,
                "AQI": 20,
                "AQLevel": 1,
            }
        ],
        "supportTrendType": ["AQI", "PM25", "PM1", "PM10"],
        "aqiLightMode": 1,
    },
}

# Eleva 500X (LAP-C511S-WUS). DERIVED, not captured: no 500X status capture
# exists. The 300X capture above (HAR #264) with the 500X readings eyalgal
# reported on PR #563 (2026-11-22): AQI 150, PM25 1, VOC 400. NO2 6 is
# SYNTHETIC (no value reported). sensorInfos and supportTrendType keep the 300X
# values.
PURIFIER_DETAILS["LAP-C511S"] = deepcopy(PURIFIER_DETAILS["LAP-C341S"]) | {
    "AQI": 150,
    "PM25": 1,
    "VOC": 400,
    "NO2": 6,
}

ELEVA_EU_STATUS = {
    "powerSwitch": 1,
    "filterLifePercent": 100,
    "filterRemainDay": 719,
    "carbonFilterLifePercent": 100,
    "carbonFilterResetDate": 0,
    "preFilterLifePercent": 96,
    "preFilterLastCleanDate": 1793283660,
    "curFilterCert": 1,
    "workMode": "auto",
    "manualSpeedLevel": 2,
    "fanSpeedLevel": 0,
    "AQLevel": 1,
    "PM25": 3,
    "PM1": 3,
    "PM10": 3,
    "AQI": 37,
    "screenState": 0,
    "childLockSwitch": 0,
    "screenSwitch": 1,
    "lightDetectionSwitch": 1,
    "environmentLightState": 1,
    "timerRemain": 0,
    "buzzerSwitch": 0,
    "autoPreference": {"autoPreferenceType": "default"},
    "scheduleCount": 0,
    "errorCode": 0,
    "errorCodes": [],
    "standbyGuardSwitch": 1,
    "manualGuardSwitch": 1,
    "sleepGuardSwitch": 0,
    "quietPeriod": {
        "quietPeriodSwitch": 1,
        "modeIdx": 0,
        "startTime": 79200,
        "endTime": 21600,
    },
    "sensorInfos": [
        {"sensorType": 2, "inUse": True, "PM1": 3, "PM25": 3, "PM10": 3, "AQI": 37, "AQLevel": 1}
    ],
    "supportTrendType": ["AQI", "PM25", "PM1", "PM10"],
    "aqiLightMode": 1,
}
"""User report, EU LAP-C341S-WEU, not a capture.

The getPurifierStatus result acidjepz posted in issue #545, verbatim. It has
no `group`, `resetFilterDate`, `totalCleanAir`, `dataScheduleRules` or
`authenticatedTsInSec`, adds `buzzerSwitch`, and its `sensorInfos` have no
`sensorId`.
"""

CORE200S_STATUS_NO_ERROR_CODE = {
    "enabled": True,
    "filter_life": 100,
    "mode": "manual",
    "level": 1,
    "display": True,
    "child_lock": False,
    "night_light": "off",
    "configuration": {
        "display": True,
        "display_forever": False,
    },
}
"""User report, Core200S, not a capture.

The getPurifierStatus result matthewsalomon717 posted in issue #632, verbatim,
from two units on config module `WiFiBTOnboarding_AirPurifier_Core200S_US`.
It has no `device_error_code`.
"""

VITAL_PET_PRO_TIMER = {"id": 1, "remain": 1777, "total": 1800}
"""Timer values from the captured Vital Pet Pro getTimerV2 response."""

VITAL_PET_TIMER = {"id": 3, "remain": 1500, "total": 1800}
"""SYNTHETIC Vital Pet (LAP-P201S) timer values, not captured.

Shaped like the Pro's getTimerV2/addTimerV2 responses; APK 6.0.10 `z50.s.m`
sends the same version 2 timer for P201S.
"""

ELEVA_TIMER = {"id": 2, "remain": 1500, "total": 1800}
"""SYNTHETIC Eleva (LAP-C341S, LAP-C511S) timer values, not captured.

Shaped like the Vital Pet Pro getTimerV2 capture; APK 6.0.10 `z50/r.k` sends
the version 2 timer for this model. These follow the maintainer's 2026-11-26
decision to use the extrapolated timer structure.
"""


DETAILS_RESPONSES = {
    "LV-PUR131S": build_bypass_v1_response(result_dict=PURIFIER_DETAILS["LV-PUR131S"]),
    "LV-RH131S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["LV-RH131S"]),
    "Core200S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["Core200S"]),
    "Core300S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["Core300S"]),
    "Core400S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["Core400S"]),
    "Core600S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["Core600S"]),
    "LAP-V102S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["LAP-V102S"]),
    "LAP-V201S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["LAP-V201S"]),
    "EL551S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["EL551S"]),
    "LAP-B851S-WUS": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["LAP-B851S-WUS"]),
    "LAP-P501S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["LAP-P501S"]),
    "LAP-P201S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["LAP-P201S"]),
    "LAP-C341S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["LAP-C341S"]),
    "LAP-C511S": build_bypass_v2_response(inner_result=PURIFIER_DETAILS["LAP-C511S"]),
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
    "LV-PUR131S": deepcopy(FunctionResponsesV1),
    "LV-RH131S": deepcopy(FunctionResponsesV2),
    "Core200S": deepcopy(FunctionResponsesV2),
    "Core300S": deepcopy(FunctionResponsesV2),
    "Core400S": deepcopy(FunctionResponsesV2),
    "Core600S": deepcopy(FunctionResponsesV2),
    "LAP-V102S": deepcopy(FunctionResponsesV2),
    "LAP-V201S": deepcopy(FunctionResponsesV2),
    "EL551S": deepcopy(FunctionResponsesV2),
    "LAP-B851S-WUS": deepcopy(FunctionResponsesV2),
    "LAP-P501S": deepcopy(FunctionResponsesV2),
    "LAP-P201S": deepcopy(FunctionResponsesV2),
    "LAP-C341S": deepcopy(FunctionResponsesV2),
}

METHOD_RESPONSES["LAP-P501S"]["set_timer"] = build_bypass_v2_response(
    inner_result={"id": VITAL_PET_PRO_TIMER["id"]}
)
METHOD_RESPONSES["LAP-P501S"]["get_timer"] = build_bypass_v2_response(
    inner_result={
        "timers": [
            {
                **VITAL_PET_PRO_TIMER,
                "startAct": [{"type": "powerSwitch", "act": 0, "num": 0}],
            }
        ]
    }
)
# Vital Pet (LAP-P201S): SYNTHETIC timer responses (see VITAL_PET_TIMER).
METHOD_RESPONSES["LAP-P201S"]["set_timer"] = build_bypass_v2_response(
    inner_result={"id": VITAL_PET_TIMER["id"]}
)
METHOD_RESPONSES["LAP-P201S"]["get_timer"] = build_bypass_v2_response(
    inner_result={
        "timers": [
            {
                **VITAL_PET_TIMER,
                "startAct": [{"type": "powerSwitch", "act": 0, "num": 0}],
            }
        ]
    }
)
# Core 300S MaxAQ (LAP-C341S): SYNTHETIC timer responses (see ELEVA_TIMER).
METHOD_RESPONSES["LAP-C341S"]["set_timer"] = build_bypass_v2_response(
    inner_result={"id": ELEVA_TIMER["id"]}
)
METHOD_RESPONSES["LAP-C341S"]["get_timer"] = build_bypass_v2_response(
    inner_result={
        "timers": [
            {
                **ELEVA_TIMER,
                "startAct": [{"type": "powerSwitch", "act": 0, "num": 0}],
            }
        ]
    }
)
# Eleva 500X (LAP-C511S): the same SYNTHETIC timer responses (see ELEVA_TIMER).
METHOD_RESPONSES["LAP-C511S"] = deepcopy(METHOD_RESPONSES["LAP-C341S"])

# Add responses for methods with different responses than the default

# # Timer Responses

# for k in AIR_MODELS:
#     METHOD_RESPONSES[k]["set_timer"] = (INNER_RESULT({"id": 1}), 200)
#     METHOD_RESPONSES[k]["get_timer"] = (
#         INNER_RESULT({"id": 1, "remain": 100, "total": 100, "action": "off"}),
#         200,
#     )
# FAN_TIMER = helpers.Timer(100, "off")
