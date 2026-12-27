"""Tests for redaction in LibraryLogger."""

import logging

import orjson
import pytest
from yarl import URL

from pyvesync.utils.logs import LibraryLogger

from aiohttp_mocker import AiohttpClientMockResponse
from base_test_cases import TestBase
from defaults import TestDefaults
import call_json

REDACTED = '##_REDACTED_##'

SENSITIVE_BODY = {
    'email': 'user@example.com',
    'token': 'sample_tk',
    'authorizeCode': 'sample_auth_code',
    'bizToken': 'sample_challenge',
    'verifiedEmail': 'verified@example.com',
    'otpCode': '012345',
    'emailCode': '654321',
    'backupCode': '09817263',
    'newBackupCode': '50736284',
    'accountID': 'sample_id',
    'cid': 'sample_cid',
    'macID': 'sample_mac_id',
    'deviceCid': 'sample_device_cid',
    'uuid': 'sample_uuid',
    'deviceId': 'sample_device_id',
    'terminalId': 'sample_terminal_id',
    'nickName': 'sample_nickname',
}


@pytest.fixture
def redact_on():
    """Enable redaction for one test and restore the previous setting."""
    previous = LibraryLogger.shouldredact
    LibraryLogger.shouldredact = True
    yield
    LibraryLogger.shouldredact = previous


@pytest.fixture
def redact_off():
    """Disable redaction for one test and restore the previous setting."""
    previous = LibraryLogger.shouldredact
    LibraryLogger.shouldredact = False
    yield
    LibraryLogger.shouldredact = previous


@pytest.mark.parametrize('key', list(SENSITIVE_BODY))
def test_api_printer_redacts_key(redact_on, key):
    """Each sensitive key's value is replaced in the printed request body."""
    output = LibraryLogger.api_printer(SENSITIVE_BODY)
    assert SENSITIVE_BODY[key] not in output
    assert orjson.loads(output)[key] == REDACTED


@pytest.mark.parametrize('value', ['ABCD 1234', 'AB"CD 1234', 'AB\\'])
def test_api_printer_redacts_whole_value(redact_on, value):
    """Spaces, quotes and backslashes don't end the redaction early."""
    output = LibraryLogger.api_printer({'backupCode': value, 'method': 'authBy2fa'})
    assert orjson.loads(output) == {'backupCode': REDACTED, 'method': 'authBy2fa'}


def test_api_printer_keeps_values_when_redact_off(redact_off):
    """Values are printed unchanged when redaction is disabled."""
    output = LibraryLogger.api_printer(SENSITIVE_BODY)
    assert orjson.loads(output) == SENSITIVE_BODY


@pytest.mark.usefixtures('redact_on')
def test_redact_numeric_and_escaped_values() -> None:
    """Redaction preserves valid JSON and unrelated numbers."""
    body = r'{"accountId": 12345, "token": "abc\"def", "accountLockTimeInSec": 300}'
    assert orjson.loads(LibraryLogger.redactor(body)) == {
        'accountId': REDACTED,
        'token': REDACTED,
        'accountLockTimeInSec': 300,
    }


@pytest.mark.usefixtures('redact_on')
@pytest.mark.parametrize(
    'number',
    [
        pytest.param('-12', id='negative'),
        pytest.param('1.5', id='fraction'),
        pytest.param('1.5E+10', id='exponent'),
    ],
)
def test_redact_numeric_value_by_key_suffix(number: str) -> None:
    """Redact the entire JSON number for a key ending in cid."""
    body = f'{{"deviceCid": {number}}}'
    assert orjson.loads(LibraryLogger.redactor(body)) == {'deviceCid': REDACTED}


@pytest.mark.usefixtures('redact_on')
@pytest.mark.parametrize(
    'body',
    [
        pytest.param(b'{"token":"sample_tk","password":"unfinished', id='bytes'),
        pytest.param('{"token":"sample_tk","password":"unfinished', id='str'),
        pytest.param('{"token":"sample_tk","password":"first\\', id='trailing-escape'),
        pytest.param(b'{"token":"sample_tk","password":"first\xe3', id='partial-utf8'),
        pytest.param(
            '{"token":"sample_tk","password":"first\\\nsecond',
            id='backslash-newline',
        ),
    ],
)
def test_api_printer_redacts_truncated_json(body: bytes | str) -> None:
    """Redact both complete and unfinished strings in a partial response."""
    assert LibraryLogger.api_printer(body) == (
        f'{{"token":"{REDACTED}","password":"{REDACTED}'
    )


@pytest.mark.usefixtures('redact_on')
@pytest.mark.parametrize(
    ('body', 'secret'),
    [
        pytest.param(b'{"token":"unfinished', 'unfinished', id='truncated'),
        pytest.param(b'{"token":"first\xe3', 'first', id='partial-utf8'),
    ],
)
def test_log_api_call_redacts_truncated_json(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    body: bytes,
    secret: str,
) -> None:
    """Keep partial response values out of the API debug log."""
    monkeypatch.setattr(LibraryLogger, 'debug_enabled', True)
    logger = logging.getLogger('pyvesync')
    response = AiohttpClientMockResponse('POST', URL('https://example.com/'))
    with caplog.at_level(logging.DEBUG, logger=logger.name):
        LibraryLogger.log_api_call(logger, response, body)

    assert f'{{"token":"{REDACTED}' in caplog.text
    assert secret not in caplog.text


@pytest.mark.usefixtures('redact_on')
def test_redact_consecutive_plaintext_tokens() -> None:
    """A value can also introduce the next token."""
    assert LibraryLogger.redactor('token token abc') == f'token {REDACTED} {REDACTED}'


@pytest.mark.usefixtures('redact_on')
def test_api_printer_redacts_truncated_two_factor_json() -> None:
    """Redact a complete challenge token and an unfinished backup code."""
    body = b'{"bizToken":"sample_challenge","newBackupCode":"unfinished'
    assert LibraryLogger.api_printer(body) == (
        f'{{"bizToken":"{REDACTED}","newBackupCode":"{REDACTED}'
    )


@pytest.mark.usefixtures('redact_off')
def test_api_printer_keeps_truncated_json_when_redact_off() -> None:
    """Keep the original partial response when redaction is disabled."""
    body = '{"bizToken":"sample_challenge","newBackupCode":"unfinished'
    assert LibraryLogger.api_printer(body) == body


def test_redact_value(redact_on):
    """A single value is replaced when redaction is enabled."""
    assert LibraryLogger.redact_value('user@example.com') == REDACTED
    assert LibraryLogger.redact_value(None) is None
    assert LibraryLogger.redact_value('') == ''


def test_redact_value_off(redact_off):
    """A single value is unchanged when redaction is disabled."""
    assert LibraryLogger.redact_value('user@example.com') == 'user@example.com'


class TestLoginLogRedaction(TestBase):
    """The account email is not logged on login when redaction is enabled."""

    def _login(self):
        self.mock_api.side_effect = [
            (call_json.LoginResponses.GET_TOKEN_RESPONSE_SUCCESS, 200),
            (call_json.LoginResponses.LOGIN_RESPONSE_SUCCESS, 200),
        ]
        self.caplog.set_level(logging.DEBUG, logger='pyvesync')
        assert self.run_in_loop(self.manager.auth.login) is True

    def test_login_email_redacted(self):
        """The login debug message hides the email when redact is on."""
        self.manager.redact = True
        try:
            self._login()
        finally:
            self.manager.redact = False
        assert TestDefaults.email not in self.caplog.text
        assert f'Login successful for user: {REDACTED}' in self.caplog.text

    def test_login_email_not_redacted(self):
        """The login debug message shows the email when redact is off."""
        self._login()
        assert f'Login successful for user: {TestDefaults.email}' in self.caplog.text


class TestDeviceJsonRedaction(TestBase):
    """Device to_json() hides the cid and device name only with redact=True."""

    def test_to_json_redacted(self):
        """redact=True replaces cid and device_name; to_dict() is not redacted."""
        device = self.get_device('outlets', 'BSDOG01')
        data = orjson.loads(device.to_json(redact=True))
        data_b = orjson.loads(device.to_jsonb(state=False, indent=False, redact=True))
        raw = device.to_dict()
        assert data['cid'] == REDACTED
        assert data['device_name'] == REDACTED
        assert data_b['cid'] == REDACTED
        assert data_b['device_name'] == REDACTED
        assert data['model'] == device.device_type
        assert raw['cid'] == device.cid
        assert raw['device_name'] == device.device_name

    def test_to_json_not_redacted_by_default(self):
        """to_json() is not redacted by default, even while manager.redact is on."""
        device = self.get_device('outlets', 'BSDOG01')
        self.manager.redact = True
        try:
            data = orjson.loads(device.to_json())
            data_b = orjson.loads(device.to_jsonb(state=False, indent=False))
        finally:
            self.manager.redact = False
        assert data['cid'] == device.cid
        assert data['device_name'] == device.device_name
        assert data_b['cid'] == device.cid
        assert data_b['device_name'] == device.device_name
