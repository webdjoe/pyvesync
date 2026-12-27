"""Module holding VeSync API Error Codes and Response statuses.

Error codes are pulled from the VeSync app source code. If there are unknown errors
that are not found, please open an issue on GitHub.

A code is looked up as given first. If it isn't listed, the code is truncated
toward zero to a multiple of 1000 (as the app does) and that base code is looked
up. Anything else, including a missing code, is `UNKNOWN`. Code `0` is success.

This is used by the `pyvesync.utils.helpers.Helpers.process_dev_response` method to
retrieve response code information and store in the `last_response` device instance.

The `critical_error` field marks critical device errors, such as a short or
voltage error. `ErrorCodes.is_critical()` returns it.

The ResponseInfo class is used to define information regarding the error code or
indicate the request was successful. The ErrorTypes class is used to categorize the
error types. This is a WIP and subject to change. Should not be used for anything
other than the ErrorCodes error configuration.

Example:
    Looking up an error code:
    ```python
    from pyvesync.utils.errors import ErrorCodes

    ErrorCodes.get_error_info("-11201022")
    ResponseInfo(
        name="PASSWORD_ERROR",
        error_type=ErrorTypes.AUTHENTICATION,
        message="Invalid password",
        critical_error=False,
        operational_error=False,
        device_online=True,
        code=-11201022,
        response_data=None,
    )

    device.last_response
    # Returns the ResponseInfo object.
    ```
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING

from mashumaro.mixins.orjson import DataClassORJSONMixin

from pyvesync.const import UNKNOWN_ERROR_CODE

if TYPE_CHECKING:
    from pyvesync.const import TwoFactorAuthMethod


@dataclass
class ResponseInfo(DataClassORJSONMixin):
    """Class holding response information and error code definitions and lookup methods.

    Attributes:
        name (str): Name of the error
        error_type (ErrorTypes): Type of the error see `ErrorTypes`
        message (str): Message for the error
        critical_error (bool): A major error, such as a short or voltage error
        operational_error (bool): Device connected but API error
        device_online (bool): Device online status, True by default
        code (int | None): Error code from API, None if it isn't a number
        response_data (dict | None): Response data from API - populated by the
            process_dev_response method in the Helpers class and bypass mixin
            methods.
    """

    name: str
    error_type: str
    message: str
    critical_error: bool = False
    operational_error: bool = False  # Device connected but API error
    device_online: bool = True  # Defaults to connected
    code: int | None = None
    response_data: dict | None = None  # Response data from API


class ErrorTypes(StrEnum):
    """Error types for API return codes.

    Attributes:
        SUCCESS: Successful request
        AUTHENTICATION: Authentication error
        TWO_FACTOR_REQUIRED: Login needs a second factor
        TWO_FACTOR_ERROR: Verification failed or the account is restricted
        BIZ_TOKEN_ERROR: The challenge token is invalid or expired
        RATE_LIMIT: Rate limiting error
        SERVER_ERROR: Server and connection error
        REQUEST_ERROR: Error in Request parameters or method
        DEVICE_ERROR: Device operational error, device
            connected but cannot perform requested action
        CONFIG_ERROR: Configuration error in user profile
        DEVICE_OFFLINE: Device is offline, not connected
        UNKNOWN_ERROR: Unknown error
        TOKEN_ERROR: Token expired or invalid
        BAD_RESPONSE: Bad response from API
        CROSS_REGION: Account belongs to another region; login retries with
            the region the API returns
    """

    SUCCESS = 'success'
    AUTHENTICATION = 'auth_error'
    TWO_FACTOR_REQUIRED = 'two_factor_required'
    TWO_FACTOR_ERROR = 'two_factor_error'
    BIZ_TOKEN_ERROR = 'biz_token_error'
    RATE_LIMIT = 'rate_limit_error'
    SERVER_ERROR = 'server_error'
    REQUEST_ERROR = 'request_error'
    DEVICE_ERROR = 'device_error'
    CONFIG_ERROR = 'config_error'
    DEVICE_OFFLINE = 'device_offline'
    UNKNOWN_ERROR = 'unknown_error'
    TOKEN_ERROR = 'token_error'
    BAD_RESPONSE = 'bad_response'
    CROSS_REGION = 'cross_region'


class ErrorCodes:
    """Class holding error code definitions and lookup methods.

    Taken from VeSync app source code. Values are `ResponseInfo` dataclasses.

    Attributes:
        errors (MappingProxyType[str, ResponseInfo]): Error codes (as strings) and
            their meanings.

    Example:
        Error codes are taken from VeSync app source code, if there are unknown errors
        that are not found, please open an issue on GitHub. The `critical_error` field
        marks device issues that are critical, such as a short or voltage error.

        Each entry is structured as follows:
        ```
        ResponseInfo(
            name: str,
            error_type: ErrorTypes,
            message: str,
            critical_error: bool,
            operational_error: bool,
            device_online: bool,
            )
        ```

        The `cls.is_critical(error_code)` method returns whether the error is a
        critical device error.

        `cls.get_error_info(error_code)` method is used to return the `ResponseInfo`
        for a given error code.
    """

    errors: MappingProxyType[str, ResponseInfo] = MappingProxyType(
        {
            '-11260022': ResponseInfo(
                'CROSS_REGION_ERROR',
                ErrorTypes.CROSS_REGION,
                'Cross region error',
            ),
            '-11257000': ResponseInfo(
                'REQUIRES_2FA_AUTHENTICATION',
                ErrorTypes.TWO_FACTOR_REQUIRED,
                'Two-factor authentication required',
            ),
            '-11231000': ResponseInfo(
                'TFA_VERIFICATION_CODE_NOT_MATCH',
                ErrorTypes.TWO_FACTOR_ERROR,
                'Two-factor verification code does not match',
            ),
            '-11256000': ResponseInfo(
                'TFA_AUTHENTICATION_TOO_FREQUENT',
                ErrorTypes.TWO_FACTOR_ERROR,
                'Too many two-factor authentication attempts',
            ),
            '-11212000': ResponseInfo(
                'ACCOUNT_INCORRECT_VERIFICATION_CODE',
                ErrorTypes.TWO_FACTOR_ERROR,
                'Incorrect verification code',
            ),
            '-11213000': ResponseInfo(
                'ACCOUNT_TOO_MANY_ATTEMPTS',
                ErrorTypes.TWO_FACTOR_ERROR,
                'Too many attempts',
            ),
            '-11214000': ResponseInfo(
                'ACCOUNT_SEND_TEN_VERIFICATION_CODE',
                ErrorTypes.TWO_FACTOR_ERROR,
                'Verification code sending limit reached',
            ),
            '-11217000': ResponseInfo(
                'ACCOUNT_VERIFICATION_CODE_EXPIRED',
                ErrorTypes.TWO_FACTOR_ERROR,
                'Verification code expired',
            ),
            '-11247000': ResponseInfo(
                'ACCOUNT_LOCK', ErrorTypes.TWO_FACTOR_ERROR, 'Account locked'
            ),
            '-11248000': ResponseInfo(
                'ACCOUNT_FROZEN', ErrorTypes.TWO_FACTOR_ERROR, 'Account frozen'
            ),
            '-11264000': ResponseInfo(
                'VERIFICATION_CODE_SEND_RESTRICTED',
                ErrorTypes.TWO_FACTOR_ERROR,
                'Sending verification codes is restricted',
            ),
            '-11265000': ResponseInfo(
                'LOGIN_AUTH_CODE_EXPIRED',
                ErrorTypes.REQUEST_ERROR,
                'Login authorization code expired',
            ),
            '-11252000': ResponseInfo(
                'BIZ_TOKEN_EXPIRED', ErrorTypes.BIZ_TOKEN_ERROR, 'Challenge token expired'
            ),
            '-11253000': ResponseInfo(
                'BIZ_TOKEN_INVALID', ErrorTypes.BIZ_TOKEN_ERROR, 'Invalid challenge token'
            ),
            '-11008000': ResponseInfo(
                'INVALID_BIZ_TOKEN', ErrorTypes.BIZ_TOKEN_ERROR, 'Invalid challenge token'
            ),
            '11': ResponseInfo(
                'DEVICE_OFFLINE',
                ErrorTypes.DEVICE_OFFLINE,
                'Device offline',
                device_online=False,
            ),
            '4041004': ResponseInfo(
                'DEVICE_OFFLINE',
                ErrorTypes.DEVICE_OFFLINE,
                'Device offline',
                device_online=False,
            ),
            '-11203000': ResponseInfo(
                'ACCOUNT_EXIST', ErrorTypes.AUTHENTICATION, 'Account already exists'
            ),
            '-11200000': ResponseInfo(
                'ACCOUNT_FORMAT_ERROR', ErrorTypes.CONFIG_ERROR, 'Account format error'
            ),
            '-11202000': ResponseInfo(
                'ACCOUNT_NOT_EXIST', ErrorTypes.AUTHENTICATION, 'Account does not exist'
            ),
            '-11300027': ResponseInfo(
                'AIRPURGE_OFFLINE',
                ErrorTypes.DEVICE_OFFLINE,
                'Device offline',
                device_online=False,
            ),
            '-16906000': ResponseInfo(
                'REQUEST_TOO_FREQUENT',
                ErrorTypes.RATE_LIMIT,
                'Request too frequent',
                operational_error=True,
            ),
            '-11902000': ResponseInfo(
                'AUTHKEY_NOT_EXIST', ErrorTypes.CONFIG_ERROR, 'Authkey does not exist'
            ),
            '-11900000': ResponseInfo(
                'AUTHKEY_PID_NOT_MATCH', ErrorTypes.DEVICE_ERROR, 'Authkey PID mismatch'
            ),
            '-11504000': ResponseInfo(
                'AWAY_MAX', ErrorTypes.CONFIG_ERROR, 'Away maximum reached'
            ),
            '11014000': ResponseInfo(
                'BYPASS_AIRPURIFIER_E2',
                ErrorTypes.DEVICE_ERROR,
                'Air Purifier E2 error',
                critical_error=True,
                device_online=True,
            ),
            '11802000': ResponseInfo(
                'BYPASS_AIRPURIFIER_MOTOR_ABNORMAL',
                ErrorTypes.DEVICE_ERROR,
                'Air Purifier motor error',
                critical_error=True,
                device_online=True,
            ),
            '11504000': ResponseInfo(
                'BYPASS_AWAY_MAX', ErrorTypes.CONFIG_ERROR, 'Away maximum reached'
            ),
            '11509000': ResponseInfo(
                'BYPASS_AWAY_NOT_EXIST',
                ErrorTypes.CONFIG_ERROR,
                'Away does not exist',
            ),
            '11908000': ResponseInfo(
                'BYPASS_COOK_TIMEOUT', ErrorTypes.DEVICE_ERROR, 'Cook timeout error'
            ),
            '11909000': ResponseInfo(
                'BYPASS_SMART_STOP',
                ErrorTypes.DEVICE_ERROR,
                'Smart stop error',
                device_online=True,
            ),
            '11910000': ResponseInfo(
                'BYPASS_LEFT_ZONE_COOKING',
                ErrorTypes.DEVICE_ERROR,
                'Left zone cooking error',
                device_online=True,
            ),
            '11911000': ResponseInfo(
                'BYPASS_RIGHT_ZONE_COOKING',
                ErrorTypes.DEVICE_ERROR,
                'Right zone cooking error',
                device_online=True,
            ),
            '11912000': ResponseInfo(
                'BYPASS_ALL_ZONE_COOKING',
                ErrorTypes.DEVICE_ERROR,
                'All zone cooking error',
                device_online=True,
            ),
            '11914000': ResponseInfo(
                'BYPASS_SYNC_FINISH_FAIL_1',
                ErrorTypes.DEVICE_ERROR,
                'Sync is unavailable, open the other basket',
                device_online=True,
            ),
            '11915000': ResponseInfo(
                'BYPASS_SYNC_FINISH_FAIL_2',
                ErrorTypes.DEVICE_ERROR,
                'Sync is unavailable, reduce the cooking time of the current basket',
                device_online=True,
            ),
            '11926000': ResponseInfo(
                'BYPASS_AVATAR_SYNC_FAIL',
                ErrorTypes.DEVICE_ERROR,
                'Sync is unavailable while cooking, cancel and restart cooking',
                device_online=True,
            ),
            '11916000': ResponseInfo(
                'BYPASS_NTC_RIGHT_TOP_SHORT',
                ErrorTypes.DEVICE_ERROR,
                'Right top short error',
                critical_error=True,
                device_online=True,
            ),
            '11917000': ResponseInfo(
                'BYPASS_NTC_RIGHT_TOP_OPEN',
                ErrorTypes.DEVICE_ERROR,
                'Right top open error',
                critical_error=True,
                device_online=True,
            ),
            '11918000': ResponseInfo(
                'BYPASS_NTC_BOTTOM_SHORT',
                ErrorTypes.DEVICE_ERROR,
                'Bottom short error',
                critical_error=True,
                device_online=True,
            ),
            '11919000': ResponseInfo(
                'BYPASS_NTC_BOTTOM_OPEN',
                ErrorTypes.DEVICE_ERROR,
                'Bottom open error',
                critical_error=True,
                device_online=True,
            ),
            '11924000': ResponseInfo(
                'BYPASS_RIGHT_TEMP_FAULT',
                ErrorTypes.DEVICE_ERROR,
                'Right temperature fault',
                critical_error=True,
                device_online=True,
            ),
            '11925000': ResponseInfo(
                'BYPASS_ZONE_2_MOTOR_ABNORMAL',
                ErrorTypes.DEVICE_ERROR,
                'Zone 2 motor error',
                critical_error=True,
                device_online=True,
            ),
            '11021000': ResponseInfo(
                'BYPASS_DEVICE_END',
                ErrorTypes.DEVICE_ERROR,
                'Device end error',
                critical_error=True,
                device_online=True,
            ),
            '11012000': ResponseInfo(
                'BYPASS_DEVICE_RUNNING',
                ErrorTypes.DEVICE_ERROR,
                'Device running error',
                critical_error=True,
                device_online=True,
            ),
            '11020000': ResponseInfo(
                'BYPASS_DEVICE_STOP',
                ErrorTypes.DEVICE_ERROR,
                'Device stop error',
                device_online=True,
                critical_error=True,
            ),
            '11901000': ResponseInfo(
                'BYPASS_DOOR_OPEN',
                ErrorTypes.DEVICE_ERROR,
                'Door open error',
                critical_error=True,
                device_online=True,
            ),
            '11006000': ResponseInfo(
                'BYPASS_E1_OPEN',
                ErrorTypes.DEVICE_ERROR,
                'Open circuit error',
                critical_error=True,
                device_online=True,
            ),
            '11007000': ResponseInfo(
                'BYPASS_E2_SHORT',
                ErrorTypes.DEVICE_ERROR,
                'Short circuit error',
                device_online=True,
                critical_error=True,
            ),
            '11015000': ResponseInfo(
                'BYPASS_E3_WARM',
                ErrorTypes.DEVICE_ERROR,
                'Warm error',
                critical_error=True,
                device_online=True,
            ),
            '11018000': ResponseInfo(
                'BYPASS_SET_MIST_LEVEL',
                ErrorTypes.DEVICE_ERROR,
                'Cannot set mist level error',
                device_online=True,
            ),
            '11019000': ResponseInfo(
                'BYPASS_E6_VOLTAGE_LOW',
                ErrorTypes.DEVICE_ERROR,
                'Low voltage error',
                critical_error=True,
                device_online=True,
            ),
            '11013000': ResponseInfo(
                'BYPASS_E7_VOLTAGE',
                ErrorTypes.DEVICE_ERROR,
                'Voltage error',
                critical_error=True,
                device_online=True,
            ),
            '11607000': ResponseInfo(
                'BYPASS_HUMIDIFIER_ERROR_CONNECT_MSG',
                ErrorTypes.DEVICE_ERROR,
                'Humidifier connect message error',
            ),
            '11317000': ResponseInfo(
                'BYPASS_DIMMER_NCT',
                ErrorTypes.DEVICE_ERROR,
                'Dimmer NCT error',
                critical_error=True,
                device_online=True,
            ),
            '11608000': ResponseInfo(
                'BYPASS_HUMIDIFIER_ERROR_WATER_PUMP',
                ErrorTypes.DEVICE_ERROR,
                'Humidifier water pump error',
                critical_error=True,
                device_online=True,
            ),
            '11609000': ResponseInfo(
                'BYPASS_HUMIDIFIER_ERROR_FAN_MOTOR',
                ErrorTypes.DEVICE_ERROR,
                'Humidifier fan motor error',
                critical_error=True,
                device_online=True,
            ),
            '11601000': ResponseInfo(
                'BYPASS_HUMIDIFIER_ERROR_DRY_BURNING',
                ErrorTypes.DEVICE_ERROR,
                'Dry burning error',
                critical_error=True,
                device_online=True,
            ),
            '11602000': ResponseInfo(
                'BYPASS_HUMIDIFIER_ERROR_PTC',
                ErrorTypes.DEVICE_ERROR,
                'Humidifier PTC error',
                critical_error=True,
                device_online=True,
            ),
            '11603000': ResponseInfo(
                'BYPASS_HUMIDIFIER_ERROR_WARM_HIGH',
                ErrorTypes.DEVICE_ERROR,
                'Humidifier warm high error',
                critical_error=True,
                device_online=True,
            ),
            '11604000': ResponseInfo(
                'BYPASS_HUMIDIFIER_ERROR_WATER',
                ErrorTypes.DEVICE_ERROR,
                'Humidifier water error',
                critical_error=True,
                device_online=True,
            ),
            '11907000': ResponseInfo(
                'BYPASS_LOW_WATER',
                ErrorTypes.DEVICE_ERROR,
                'Low water error',
                device_online=True,
                critical_error=True,
            ),
            '11028000': ResponseInfo(
                'BYPASS_MOTOR_OPEN',
                ErrorTypes.DEVICE_ERROR,
                'Motor open error',
                device_online=True,
                critical_error=True,
            ),
            '11017000': ResponseInfo(
                'BYPASS_NOT_SUPPORTED', ErrorTypes.REQUEST_ERROR, 'Not supported error'
            ),
            '11905000': ResponseInfo(
                'BYPASS_NO_POT',
                ErrorTypes.DEVICE_ERROR,
                'No pot error',
                device_online=True,
                critical_error=True,
            ),
            '12001000': ResponseInfo(
                'BYPASS_LACK_FOOD',
                ErrorTypes.DEVICE_ERROR,
                'Lack of food error',
                device_online=True,
                critical_error=True,
            ),
            '12002000': ResponseInfo(
                'BYPASS_JAM_FOOD',
                ErrorTypes.DEVICE_ERROR,
                'Jam food error',
                device_online=True,
                critical_error=True,
            ),
            '12003000': ResponseInfo(
                'BYPASS_BLOCK_FOOD',
                ErrorTypes.DEVICE_ERROR,
                'Block food error',
                device_online=True,
                critical_error=True,
            ),
            '12004000': ResponseInfo(
                'BYPASS_PUMP_FAIL',
                ErrorTypes.DEVICE_ERROR,
                'Pump failure error',
                device_online=True,
                critical_error=True,
            ),
            '12005000': ResponseInfo(
                'BYPASS_CALI_FAIL',
                ErrorTypes.DEVICE_ERROR,
                'Calibration failure error',
                device_online=True,
                critical_error=True,
            ),
            '11611000': ResponseInfo(
                'BYPASS_FILTER_TRAY_ERROR',
                ErrorTypes.DEVICE_ERROR,
                'Filter tray error',
                critical_error=True,
                device_online=True,
            ),
            '11610000': ResponseInfo(
                'BYPASS_VALUE_ERROR',
                ErrorTypes.DEVICE_ERROR,
                'Value error',
                critical_error=True,
                device_online=True,
            ),
            '11022000': ResponseInfo(
                'BYPASS_CANNOT_SET_LEVEL',
                ErrorTypes.DEVICE_ERROR,
                'Cannot set level error',
                critical_error=False,
                device_online=True,
            ),
            '11023000': ResponseInfo(
                'BYPASS_NTC_BOTTOM_OPEN',
                ErrorTypes.DEVICE_ERROR,
                'NTC bottom open error',
                critical_error=True,
                device_online=True,
            ),
            '11024000': ResponseInfo(
                'BYPASS_NTC_BOTTOM_SHORT',
                ErrorTypes.DEVICE_ERROR,
                'NTC bottom short error',
                critical_error=True,
                device_online=True,
            ),
            '11026000': ResponseInfo(
                'BYPASS_NTC_TOP_OPEN',
                ErrorTypes.DEVICE_ERROR,
                'NTC top open error',
                critical_error=True,
                device_online=True,
            ),
            '11025000': ResponseInfo(
                'BYPASS_NTC_TOP_SHORT',
                ErrorTypes.DEVICE_ERROR,
                'NTC top short error',
                critical_error=True,
                device_online=True,
            ),
            '11027000': ResponseInfo(
                'BYPASS_OPEN_HEAT_PIPE_OR_OPEN_FUSE',
                ErrorTypes.DEVICE_ERROR,
                'Open heat pipe or fuse error',
                critical_error=True,
                device_online=True,
            ),
            '11906000': ResponseInfo(
                'BYPASS_OVER_HEATED',
                ErrorTypes.DEVICE_ERROR,
                'Overheated error',
                critical_error=True,
                device_online=True,
            ),
            '11000000': ResponseInfo(
                'BYPASS_PARAMETER_INVALID',
                ErrorTypes.REQUEST_ERROR,
                'Invalid bypass parameter',
            ),
            '11510000': ResponseInfo(
                'BYPASS_SCHEDULE_CONFLICT', ErrorTypes.CONFIG_ERROR, 'Schedule conflict'
            ),
            '11502000': ResponseInfo(
                'BYPASS_SCHEDULE_MAX',
                ErrorTypes.CONFIG_ERROR,
                'Maximum number of schedules reached',
            ),
            '11507000': ResponseInfo(
                'BYPASS_SCHEDULE_NOT_EXIST',
                ErrorTypes.CONFIG_ERROR,
                'Schedule does not exist',
            ),
            '11503000': ResponseInfo(
                'TIMER_MAX',
                ErrorTypes.CONFIG_ERROR,
                'Maximum number of timers reached',
            ),
            '11508000': ResponseInfo(
                'TIMER_NOT_EXIST',
                ErrorTypes.CONFIG_ERROR,
                'Timer does not exist',
            ),
            '11605000': ResponseInfo(
                'BYPASS_WATER_LOCK',
                ErrorTypes.DEVICE_ERROR,
                'Water lock error',
                critical_error=True,
                device_online=True,
            ),
            '11029000': ResponseInfo(
                'BYPASS_WIFI_ERROR', ErrorTypes.DEVICE_ERROR, 'WiFi error'
            ),
            '11902000': ResponseInfo(
                'BY_PASS_ERROR_COOKING_158',
                ErrorTypes.DEVICE_ERROR,
                'Error setting cook mode, air fryer is already cooking',
                device_online=True,
            ),
            '11035000': ResponseInfo(
                'BYPASS_MOTOR_ABNORMAL_ERROR',
                ErrorTypes.DEVICE_ERROR,
                'Motor abnormal error',
                critical_error=True,
                device_online=True,
            ),
            '11903000': ResponseInfo(
                'BY_PASS_ERROR_NOT_COOK_158',
                ErrorTypes.DEVICE_ERROR,
                'Error pausing, air fryer is not cooking',
                device_online=True,
            ),
            '-12001000': ResponseInfo(
                'CONFIGKEY_EXPIRED', ErrorTypes.CONFIG_ERROR, 'Configkey expired'
            ),
            '-12000000': ResponseInfo(
                'CONFIGKEY_NOT_EXIST',
                ErrorTypes.CONFIG_ERROR,
                'Configkey does not exist',
            ),
            '-11305000': ResponseInfo(
                'CONFIG_MODULE_NOT_EXIST',
                ErrorTypes.REQUEST_ERROR,
                'Config module does not exist',
            ),
            '-11100000': ResponseInfo(
                'DATABASE_FAILED', ErrorTypes.SERVER_ERROR, 'Database error'
            ),
            '-11101000': ResponseInfo(
                'DATABASE_FAILED_ERROR', ErrorTypes.SERVER_ERROR, 'Database error'
            ),
            '-11306000': ResponseInfo(
                'DEVICE_BOUND',
                ErrorTypes.CONFIG_ERROR,
                'Device already associated with another account',
            ),
            '-11301000': ResponseInfo(
                'DEVICE_NOT_EXIST',
                ErrorTypes.CONFIG_ERROR,
                'Device does not exist',
                device_online=False,
            ),
            '-11300000': ResponseInfo(
                'DEVICE_OFFLINE',
                ErrorTypes.DEVICE_OFFLINE,
                'Device offline',
                device_online=False,
            ),
            '-11302000': ResponseInfo(
                'DEVICE_TIMEOUT',
                ErrorTypes.DEVICE_ERROR,
                'Device timeout',
                device_online=False,
            ),
            '-11304000': ResponseInfo(
                'DEVICE_TIMEZONE_DIFF',
                ErrorTypes.CONFIG_ERROR,
                'Device timezone difference',
            ),
            '-11303000': ResponseInfo(
                'FIRMWARE_LATEST',
                ErrorTypes.CONFIG_ERROR,
                'No firmware update available',
            ),
            '-11102000': ResponseInfo(
                'INTERNAL_ERROR', ErrorTypes.SERVER_ERROR, 'Internal server error'
            ),
            '-11004000': ResponseInfo(
                'METHOD_NOT_FOUND', ErrorTypes.REQUEST_ERROR, 'Method not found'
            ),
            '-11107000': ResponseInfo(
                'MONGODB_ERROR', ErrorTypes.SERVER_ERROR, 'MongoDB error'
            ),
            '-11105000': ResponseInfo(
                'MYSQL_ERROR', ErrorTypes.SERVER_ERROR, 'MySQL error'
            ),
            '88888888': ResponseInfo(
                'NETWORK_DISABLE', ErrorTypes.SERVER_ERROR, 'Network disabled'
            ),
            '77777777': ResponseInfo(
                'NETWORK_TIMEOUT', ErrorTypes.SERVER_ERROR, 'Network timeout'
            ),
            '4031005': ResponseInfo(
                'NO_PERMISSION_7A', ErrorTypes.DEVICE_ERROR, 'No 7A Permissions'
            ),
            '-11201000': ResponseInfo(
                'PASSWORD_ERROR', ErrorTypes.AUTHENTICATION, 'Invalid password'
            ),
            '-11901000': ResponseInfo(
                'PID_NOT_EXIST', ErrorTypes.DEVICE_ERROR, 'PID does not exist'
            ),
            '-11106000': ResponseInfo(
                'REDIS_ERROR', ErrorTypes.SERVER_ERROR, 'Redis error'
            ),
            '-11003000': ResponseInfo(
                'REQUEST_HIGH', ErrorTypes.RATE_LIMIT, 'Rate limiting error'
            ),
            '-11005000': ResponseInfo(
                'RESOURCE_NOT_EXIST',
                ErrorTypes.REQUEST_ERROR,
                'No device with ID found',
                device_online=False,
            ),
            '-11108000': ResponseInfo('S3_ERROR', ErrorTypes.SERVER_ERROR, 'S3 error'),
            '-11502000': ResponseInfo(
                'SCHEDULE_MAX',
                ErrorTypes.CONFIG_ERROR,
                'Maximum number of schedules reached',
            ),
            '-11103000': ResponseInfo(
                'SERVER_BUSY', ErrorTypes.SERVER_ERROR, 'Server busy'
            ),
            '-11104000': ResponseInfo(
                'SERVER_TIMEOUT', ErrorTypes.SERVER_ERROR, 'Server timeout'
            ),
            '-11501000': ResponseInfo(
                'TIMER_CONFLICT', ErrorTypes.DEVICE_ERROR, 'Timer conflict'
            ),
            '-11503000': ResponseInfo(
                'TIMER_MAX', ErrorTypes.DEVICE_ERROR, 'Maximum number of timers reached'
            ),
            '-11500000': ResponseInfo(
                'TIMER_NOT_EXIST', ErrorTypes.DEVICE_ERROR, 'Timer does not exist'
            ),
            '-11001000': ResponseInfo(
                'TOKEN_EXPIRED', ErrorTypes.TOKEN_ERROR, 'Invalid token'
            ),
            UNKNOWN_ERROR_CODE: ResponseInfo(
                'UNKNOWN', ErrorTypes.UNKNOWN_ERROR, 'Unknown error'
            ),
            '-11307000': ResponseInfo(
                'UUID_NOT_EXIST',
                ErrorTypes.DEVICE_ERROR,
                'Device UUID not found',
                device_online=False,
            ),
            '12102000': ResponseInfo(
                'TEM_SENOR_ERROR',
                ErrorTypes.DEVICE_ERROR,
                'Temperature sensor error',
                critical_error=True,
                device_online=True,
            ),
            '12103000': ResponseInfo(
                'HUM_SENOR_ERROR',
                ErrorTypes.DEVICE_ERROR,
                'Humidity sensor error',
                critical_error=True,
                device_online=True,
            ),
            '12101000': ResponseInfo(
                'SENSOR_ERROR',
                ErrorTypes.DEVICE_ERROR,
                'Sensor error',
                critical_error=True,
                device_online=True,
            ),
            '11005000': ResponseInfo(
                'BYPASS_DEVICE_IS_OFF',
                ErrorTypes.DEVICE_ERROR,
                'Device is off',
                critical_error=True,
                device_online=True,
            ),
        }
    )

    @classmethod
    def get_error_info(
        cls, error_code: str | int | None, msg: str | None = None
    ) -> ResponseInfo:
        """Return the `ResponseInfo` for the given error code.

        Args:
            error_code (str | int | None): Error code to lookup. None returns the
                `UNKNOWN` entry.
            msg (str | None): Optional message from API, appended to the message.

        Returns:
            ResponseInfo: A copy of the entry for the error code, with `code` set
                to the code as an int (None if it isn't a number).

        Example:
            ```python
            ErrorCodes.get_error_info("-11201022")
            ResponseInfo(
                "PASSWORD_ERROR", ErrorTypes.AUTHENTICATION, "Invalid password", ...
            )
            ```
        """
        unknown = cls.errors[UNKNOWN_ERROR_CODE]
        if error_code is None:
            error_code = UNKNOWN_ERROR_CODE
        error_str = str(error_code)
        try:
            error_int: int | None = int(error_code)
        except (ValueError, TypeError, OverflowError):
            error_int = None

        if error_str == '0':
            error_info = ResponseInfo('SUCCESS', ErrorTypes.SUCCESS, 'Success')
        elif error_str in cls.errors:
            error_info = cls.errors[error_str]
        elif error_int is not None:
            # The app looks up (code / 1000) * 1000, truncating toward zero.
            base = abs(error_int) // 1000 * 1000
            if error_int < 0:
                base = -base
            error_info = cls.errors.get(str(base), unknown)
        else:
            error_info = unknown

        # An unknown code keeps the API code and msg for last_response and logs.
        error_info = replace(error_info)
        if msg is not None:
            error_info.message = f'{error_info.message} - {msg}'
        error_info.code = error_int
        return error_info

    @classmethod
    def is_critical(cls, error_code: str | int) -> bool:
        """Check if error code is a critical device error.

        Args:
            error_code (str | int): Error code to check.

        Returns:
            bool: True if the error is critical (`critical_error`), such as a
                short or voltage error, False otherwise.
        """
        error_info = cls.get_error_info(error_code)
        return bool(error_info.critical_error)


class VeSyncError(Exception):
    """Base exception for VeSync errors.

    These are raised based on API response codes and exceptions
    that may be raised by the different handlers.
    """


class VeSyncLoginError(VeSyncError):
    """Exception raised when login fails.

    Attributes:
        code: Original API error code, or None if no numeric code is available.
    """

    def __init__(self, msg: str, *, code: int | None = None) -> None:
        """Keep the API code separate from the exception message."""
        super().__init__(msg)
        self.code = code


@dataclass(frozen=True, slots=True)
class TwoFactorChallenge:
    """A pending two-factor login.

    Attributes:
        biz_token: Token that identifies this challenge.
        methods: Verification methods in the order VeSync offered them.
        email: Email address used to log in.
        account_id: Account ID, if VeSync provided one.
    """

    biz_token: str = field(repr=False)
    methods: tuple[TwoFactorAuthMethod, ...]
    email: str = field(repr=False)
    account_id: str | None = field(default=None, repr=False)


class VeSyncTwoFactorRequiredError(VeSyncLoginError):
    """Login needs a verification code from one of the offered methods."""

    def __init__(self, challenge: TwoFactorChallenge) -> None:
        """Keep the challenge available to the caller without logging it."""
        super().__init__('Two-factor authentication required')
        self.challenge = challenge

    @property
    def methods(self) -> tuple[TwoFactorAuthMethod, ...]:
        """Return the available verification methods."""
        return self.challenge.methods

    @property
    def biz_token(self) -> str:
        """Return the token for this challenge."""
        return self.challenge.biz_token

    @property
    def email(self) -> str:
        """Return the email address used to log in."""
        return self.challenge.email


class TwoFactorErrorReason(StrEnum):
    """Reason VeSync rejected a two-factor authentication request.

    Attributes:
        INVALID_CODE: The verification code is incorrect.
        CODE_EXPIRED: The verification code expired.
        SEND_LIMIT: VeSync restricted sending verification codes.
        TOO_MANY_ATTEMPTS: VeSync rejected further verification attempts.
        ACCOUNT_LOCKED: The account is locked or frozen.
        CHALLENGE_EXPIRED: The challenge token is invalid or expired.
        UNKNOWN: The error has no known reason.
    """

    INVALID_CODE = 'invalid_code'
    CODE_EXPIRED = 'code_expired'
    SEND_LIMIT = 'send_limit'
    TOO_MANY_ATTEMPTS = 'too_many_attempts'
    ACCOUNT_LOCKED = 'account_locked'
    CHALLENGE_EXPIRED = 'challenge_expired'
    UNKNOWN = 'unknown'


_TWO_FACTOR_ERROR_REASONS: MappingProxyType[str, TwoFactorErrorReason] = MappingProxyType(
    {
        'TFA_VERIFICATION_CODE_NOT_MATCH': TwoFactorErrorReason.INVALID_CODE,
        'ACCOUNT_INCORRECT_VERIFICATION_CODE': TwoFactorErrorReason.INVALID_CODE,
        'ACCOUNT_VERIFICATION_CODE_EXPIRED': TwoFactorErrorReason.CODE_EXPIRED,
        'ACCOUNT_SEND_TEN_VERIFICATION_CODE': TwoFactorErrorReason.SEND_LIMIT,
        'VERIFICATION_CODE_SEND_RESTRICTED': TwoFactorErrorReason.SEND_LIMIT,
        'TFA_AUTHENTICATION_TOO_FREQUENT': TwoFactorErrorReason.TOO_MANY_ATTEMPTS,
        'ACCOUNT_TOO_MANY_ATTEMPTS': TwoFactorErrorReason.TOO_MANY_ATTEMPTS,
        'ACCOUNT_LOCK': TwoFactorErrorReason.ACCOUNT_LOCKED,
        'ACCOUNT_FROZEN': TwoFactorErrorReason.ACCOUNT_LOCKED,
        'BIZ_TOKEN_EXPIRED': TwoFactorErrorReason.CHALLENGE_EXPIRED,
        'BIZ_TOKEN_INVALID': TwoFactorErrorReason.CHALLENGE_EXPIRED,
        'INVALID_BIZ_TOKEN': TwoFactorErrorReason.CHALLENGE_EXPIRED,
    }
)


class VeSyncTwoFactorError(VeSyncLoginError):
    """VeSync rejected a verification request or its challenge token.

    Attributes:
        reason: The verification failure as a `TwoFactorErrorReason`.
    """

    def __init__(self, error: ResponseInfo) -> None:
        """Classify the failure and preserve the API code and message."""
        super().__init__(error.message, code=error.code)
        self.reason: TwoFactorErrorReason = _TWO_FACTOR_ERROR_REASONS.get(
            error.name, TwoFactorErrorReason.UNKNOWN
        )


class VeSyncInvalidCredentialsError(VeSyncLoginError):
    """Exception raised when the API rejects the username or password.

    Raised for the `ErrorTypes.AUTHENTICATION` codes, such as `PASSWORD_ERROR`
    and `ACCOUNT_NOT_EXIST`. After it is raised during an automatic re-login,
    the manager stops re-logging in until `VeSync.login()` succeeds.
    """


class VeSyncTokenError(VeSyncError):
    """Exception raised when the API rejects the token.

    The manager logs in again once and resends the request with the new token.
    This error reaches the caller only when that re-login fails for a reason
    other than the credentials, the re-login limit is reached, or the API
    rejects the new token too. Requests sent without a token are not retried.
    """

    def __init__(self, msg: str | None = None) -> None:
        """Initialize the exception with a message."""
        if msg is None or msg.strip() == '':
            msg = 'Re-authentication required'
        super().__init__(f'Token expired or invalid - {msg}')


class VeSyncServerError(VeSyncError):
    """Exception raised for VeSync API server errors.

    Raised when the API returns a server error code, or when the request could
    not reach the API or timed out. In that case the aiohttp error or
    `TimeoutError` is chained as the cause. A login also raises it when the API
    answers with an HTTP status other than 200 or a rate limit error, with
    `VeSyncAPIStatusCodeError` or `VeSyncRateLimitError` as the cause.
    """

    def __init__(self, msg: str) -> None:
        """Initialize the exception with a message."""
        super().__init__(msg)


class VeSyncRateLimitError(VeSyncError):
    """Exception raised for VeSync API rate limit errors."""

    def __init__(self) -> None:
        """Initialize the exception with a message."""
        super().__init__('VeSync API rate limit exceeded')


class VeSyncAPIResponseError(VeSyncError):
    """Exception raised for malformed VeSync API responses.

    Raised by the login steps, `VeSync.get_devices()` and
    `VeSync.check_firmware()`. Device methods don't raise it for a bad device
    response; they log it and set `last_response` instead.
    """

    def __init__(self, msg: None | str = None) -> None:
        """Initialize the exception with a message."""
        if msg is None:
            msg = 'Unexpected VeSync API response.'
        super().__init__(msg)


class VeSyncAPIStatusCodeError(VeSyncError):
    """Exception raised when the API returns an HTTP status other than 200."""

    def __init__(self, status_code: str | None = None) -> None:
        """Initialize the exception with a message."""
        message = 'VeSync API returned an unknown status code'
        if status_code is not None:
            message = f'VeSync API returned status code {status_code}'
        super().__init__(message)


def raise_api_errors(error_info: ResponseInfo) -> None:
    """Raise the appropriate exception for API error code.

    Called by `VeSync.async_call_api` method. Other error types return without
    raising. A token error is raised by `async_call_api()` before this is called.

    Raises:
        VeSyncRateLimitError: Rate limit error
        VeSyncInvalidCredentialsError: Username or password rejected
        VeSyncServerError: Server error
    """
    match error_info.error_type:
        case ErrorTypes.RATE_LIMIT:
            raise VeSyncRateLimitError
        case ErrorTypes.AUTHENTICATION:
            raise VeSyncInvalidCredentialsError(error_info.message, code=error_info.code)
        case ErrorTypes.SERVER_ERROR:
            msg = (
                f'{error_info.message} - '
                'Please report error to github.com/webdjoe/pyvesync/issues'
            )
            raise VeSyncServerError(msg)
