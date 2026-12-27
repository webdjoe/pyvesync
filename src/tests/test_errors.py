"""Unit tests for ErrorCodes.get_error_info() and Helpers.parse_error_code()."""

import copy
import pickle

import pytest

from pyvesync.utils.errors import (
    ErrorCodes,
    ErrorTypes,
    TwoFactorErrorReason,
    VeSyncInvalidCredentialsError,
    VeSyncLoginError,
    VeSyncTwoFactorError,
    raise_api_errors,
)
from pyvesync.utils.helpers import Helpers

# CAF-DC111S-AEU endCook on an idle chamber (DC111 HAR, PR #536). The code has
# no ErrorCodes entry, and none in the APK's CloudErrorCode either.
END_COOK_IDLE = {
    'traceId': 'TRACE_ID',
    'code': 0,
    'msg': 'request success',
    'result': {
        'traceId': 'TRACE_ID',
        'code': 11923000,
        'msg': 'af_iot_bypass_end_cook',
        'result': {},
    },
}


# A device-level error with no msg and a null result. No capture has shown this
# shape (captured offline responses carry "device offline"); the parser must
# still not raise on it.
INNER_ERROR_NULL_RESULT = {
    'traceId': 'TRACE_ID',
    'code': 0,
    'msg': 'request success',
    'result': {
        'traceId': 'TRACE_ID',
        'code': -11300030,
        'result': None,
    },
}


def test_inner_code_with_null_result_and_no_msg():
    info = Helpers.parse_error_code(INNER_ERROR_NULL_RESULT)
    assert info.error_type == ErrorTypes.DEVICE_OFFLINE
    assert info.code == -11300030


def test_null_outer_code_is_unknown():
    info = Helpers.parse_error_code({'traceId': 'TRACE_ID', 'code': None, 'msg': None})
    assert info.error_type == ErrorTypes.UNKNOWN_ERROR


def test_non_numeric_outer_code_is_unknown():
    info = Helpers.parse_error_code({'traceId': 'TRACE_ID', 'code': 'abc', 'msg': 'oops'})
    assert info.error_type == ErrorTypes.UNKNOWN_ERROR
    assert 'oops' in info.message


def test_unknown_code_keeps_code_and_msg():
    info = ErrorCodes.get_error_info(11923000, 'af_iot_bypass_end_cook')
    assert info.name == 'UNKNOWN'
    assert info.error_type == ErrorTypes.UNKNOWN_ERROR
    assert info.code == 11923000
    assert 'af_iot_bypass_end_cook' in info.message


def test_unknown_inner_code_from_bypassv2_response():
    info = Helpers.parse_error_code(END_COOK_IDLE)
    assert info.name == 'UNKNOWN'
    assert info.code == 11923000
    assert 'af_iot_bypass_end_cook' in info.message


def test_unknown_code_without_msg():
    info = ErrorCodes.get_error_info(11923000)
    assert info.code == 11923000
    assert info.message == 'Unknown error'


def test_non_numeric_code_keeps_msg():
    info = ErrorCodes.get_error_info('abc', 'oops')
    assert info.name == 'UNKNOWN'
    assert info.code is None
    assert 'oops' in info.message


def test_known_code_matches_on_thousand():
    # Regression guard: the APK and pyvesync both look up (code / 1000) * 1000.
    info = ErrorCodes.get_error_info(11910123, 'busy')
    assert info.name == 'BYPASS_LEFT_ZONE_COOKING'
    assert info.code == 11910123
    assert info.message.endswith(' - busy')


def test_login_error_optional_code() -> None:
    """The API code stays separate from the message when copied or serialized."""
    assert VeSyncLoginError('Login failed').code is None
    error = VeSyncLoginError('Login failed', code=-11265129)
    for exc in (error, copy.copy(error), pickle.loads(pickle.dumps(error))):
        assert exc.code == -11265129
        assert exc.args == ('Login failed',)
        assert str(exc) == 'Login failed'


@pytest.mark.parametrize('code', [-11201000, -11201022, -11202000])
def test_invalid_credentials_preserve_code(code: int) -> None:
    """Credential errors retain the exact code, including any suffix."""
    with pytest.raises(VeSyncInvalidCredentialsError) as exc:
        raise_api_errors(ErrorCodes.get_error_info(code))
    assert exc.value.code == code


@pytest.mark.parametrize(
    ('code', 'error_type', 'name'),
    [
        (-11265000, ErrorTypes.REQUEST_ERROR, 'LOGIN_AUTH_CODE_EXPIRED'),
        (-11265129, ErrorTypes.REQUEST_ERROR, 'LOGIN_AUTH_CODE_EXPIRED'),
        (-11257129, ErrorTypes.TWO_FACTOR_REQUIRED, 'REQUIRES_2FA_AUTHENTICATION'),
        (-11231000, ErrorTypes.TWO_FACTOR_ERROR, 'TFA_VERIFICATION_CODE_NOT_MATCH'),
        (-11256000, ErrorTypes.TWO_FACTOR_ERROR, 'TFA_AUTHENTICATION_TOO_FREQUENT'),
        (-11212000, ErrorTypes.TWO_FACTOR_ERROR, 'ACCOUNT_INCORRECT_VERIFICATION_CODE'),
        (-11213000, ErrorTypes.TWO_FACTOR_ERROR, 'ACCOUNT_TOO_MANY_ATTEMPTS'),
        (-11214000, ErrorTypes.TWO_FACTOR_ERROR, 'ACCOUNT_SEND_TEN_VERIFICATION_CODE'),
        (-11217000, ErrorTypes.TWO_FACTOR_ERROR, 'ACCOUNT_VERIFICATION_CODE_EXPIRED'),
        (-11247000, ErrorTypes.TWO_FACTOR_ERROR, 'ACCOUNT_LOCK'),
        (-11248000, ErrorTypes.TWO_FACTOR_ERROR, 'ACCOUNT_FROZEN'),
        (-11264000, ErrorTypes.TWO_FACTOR_ERROR, 'VERIFICATION_CODE_SEND_RESTRICTED'),
        (-11252000, ErrorTypes.BIZ_TOKEN_ERROR, 'BIZ_TOKEN_EXPIRED'),
        (-11253000, ErrorTypes.BIZ_TOKEN_ERROR, 'BIZ_TOKEN_INVALID'),
        (-11008129, ErrorTypes.BIZ_TOKEN_ERROR, 'INVALID_BIZ_TOKEN'),
    ],
)
def test_two_factor_codes_reach_auth(
    code: int, error_type: ErrorTypes, name: str
) -> None:
    """The login flow handles these codes without retrying or rejecting a password."""
    info = ErrorCodes.get_error_info(code)
    assert (info.code, info.error_type, info.name) == (code, error_type, name)
    raise_api_errors(info)


@pytest.mark.parametrize(
    ('code', 'reason'),
    [
        (-11231000, TwoFactorErrorReason.INVALID_CODE),
        (-11212000, TwoFactorErrorReason.INVALID_CODE),
        (-11217000, TwoFactorErrorReason.CODE_EXPIRED),
        (-11214000, TwoFactorErrorReason.SEND_LIMIT),
        (-11264000, TwoFactorErrorReason.SEND_LIMIT),
        (-11256000, TwoFactorErrorReason.TOO_MANY_ATTEMPTS),
        (-11213000, TwoFactorErrorReason.TOO_MANY_ATTEMPTS),
        (-11247000, TwoFactorErrorReason.ACCOUNT_LOCKED),
        (-11248000, TwoFactorErrorReason.ACCOUNT_LOCKED),
        (-11252000, TwoFactorErrorReason.CHALLENGE_EXPIRED),
        (-11253000, TwoFactorErrorReason.CHALLENGE_EXPIRED),
        (-11008000, TwoFactorErrorReason.CHALLENGE_EXPIRED),
        (-11008129, TwoFactorErrorReason.CHALLENGE_EXPIRED),
        (-1, TwoFactorErrorReason.UNKNOWN),
    ],
)
def test_two_factor_error_reason(code: int, reason: TwoFactorErrorReason) -> None:
    """Classify verification failures while preserving the exact response code."""
    info = ErrorCodes.get_error_info(code)
    error = VeSyncTwoFactorError(info)
    assert error.reason is reason
    assert error.code == code
    assert str(error) == info.message


@pytest.mark.parametrize(
    'code',
    [
        code
        for code, info in ErrorCodes.errors.items()
        if info.error_type in (ErrorTypes.TWO_FACTOR_ERROR, ErrorTypes.BIZ_TOKEN_ERROR)
    ],
)
def test_all_two_factor_errors_have_a_reason(code: str) -> None:
    """Every known verification or challenge token error has a specific reason."""
    error = VeSyncTwoFactorError(ErrorCodes.get_error_info(code))
    assert error.reason is not TwoFactorErrorReason.UNKNOWN


def test_device_is_off_message():
    info = ErrorCodes.get_error_info(11005000)
    assert info.name == 'BYPASS_DEVICE_IS_OFF'
    assert info.message == 'Device is off'


def test_unknown_lookup_does_not_change_the_shared_entry():
    ErrorCodes.get_error_info(11923000, 'first')
    info = ErrorCodes.get_error_info(11923000, 'second')
    assert 'first' not in info.message
