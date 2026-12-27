"""Tests for login, re-login and stored credentials.

Covers `VeSyncAuth` (region mapping, credentials, the token file, the two-step
login, cross-region login, `reauthenticate()`) and how
`VeSync.async_call_api()` logs in again after the API rejects a token (#558).

Every test uses `TestApiFunc`, which patches `aiohttp.ClientSession`. Tests
that call the API script the HTTP responses with `respond()` and assert on the
requests that were sent, so the real `async_call_api()` runs in between.
"""

import asyncio
import copy
import logging
import threading
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import orjson
import pytest
from aiohttp import ClientConnectionError
from yarl import URL

from pyvesync import VeSync
from pyvesync.const import (
    API_BASE_URL_EU,
    API_BASE_URL_US,
    APP_ID,
    APP_VERSION,
    CLIENT_TYPE,
    DEFAULT_TZ,
    MAX_API_REAUTH_RETRIES,
    PHONE_BRAND,
    PHONE_OS,
    REAUTH_WINDOW_SECONDS,
    TERMINAL_ID,
    TwoFactorAuthMethod,
)
from pyvesync.models.vesync_models import (
    RequestGetTokenModel,
    RequestLoginTokenModel,
    ResponseDeviceDetailsModel,
)
from pyvesync.utils.errors import (
    ErrorTypes,
    TwoFactorErrorReason,
    VeSyncAPIResponseError,
    VeSyncAPIStatusCodeError,
    VeSyncInvalidCredentialsError,
    VeSyncLoginError,
    VeSyncRateLimitError,
    VeSyncServerError,
    VeSyncTokenError,
    VeSyncTwoFactorError,
    VeSyncTwoFactorRequiredError,
)

import call_json
from aiohttp_mocker import AiohttpMockSession
from base_test_cases import TestApiFunc
from defaults import TestDefaults

AUTH_PATH = '/globalPlatform/api/accountAuth/v1/authByPWDOrOTM'
EMAIL_PATH = '/globalPlatform/api/accountAuth/v1/sendVerifyEmailCodeNoAuth'
VERIFY_PATH = '/globalPlatform/api/accountAuth/v1/authBy2fa'
LOGIN_PATH = '/user/api/accountManage/v1/loginByAuthorizeCode4Vesync'
TRUST_PATH = '/globalPlatform/api/accountDataManage/v1/trustOrRevokeDevice'
DEVICES_PATH = '/cloud/v1/deviceManaged/devices'
DEVICE_PATH = '/cloud/v2/deviceManaged/bypassV2'
LEGACY_PATH = '/v1/device/sample-cid/detail'

US_HOST = URL(API_BASE_URL_US).host
EU_HOST = URL(API_BASE_URL_EU).host

OLD_TOKEN = TestDefaults.token
NEW_TOKEN = 'new_tk'

LOGIN_RESPONSES = call_json.LoginResponses
SUCCESS = call_json.response_body(0, 'Success')
TOKEN_ERROR = call_json.response_body(-11001000, 'Token expired')
RATE_LIMIT = call_json.response_body(-11003000, 'Rate limit exceeded')
# Not raised by raise_api_errors(), so it reaches the checks in auth.py.
UNKNOWN_ERROR_CODE = -1

# Request fields that differ on every run.
VARIABLE_FIELDS = {
    'traceId': TestDefaults.trace_id,
    'terminalId': TestDefaults.terminal_id,
    'deviceId': TestDefaults.terminal_id,
    'appID': TestDefaults.app_id,
}


def response(body: dict | None, status: int = 200) -> AiohttpMockSession:
    """HTTP `status` response with `body` as JSON, or an empty body for None."""
    return AiohttpMockSession(
        url=API_BASE_URL_US,
        method='post',
        status=status,
        response=b'' if body is None else orjson.dumps(body),
    )


def login_success(token: str = NEW_TOKEN) -> dict:
    """Token exchange response that issues `token`."""
    resp: dict = copy.deepcopy(LOGIN_RESPONSES.LOGIN_RESPONSE_SUCCESS)
    resp['result'] = {**resp['result'], 'token': token}
    return resp


def cross_region(region: object = 'EU') -> dict:
    """Token exchange response redirecting a US login to another region."""
    resp: dict = copy.deepcopy(LOGIN_RESPONSES.LOGIN_RESPONSE_CROSS_REGION)
    resp['result'] = {**resp['result'], 'countryCode': 'DE', 'currentRegion': region}
    return resp


def exchange_error(code: int) -> dict:
    """Token exchange response with an error code."""
    return {
        'traceId': TestDefaults.trace_id,
        'code': code,
        'msg': 'Login failed',
        'result': {
            'accountID': TestDefaults.account_id,
            'acceptLanguage': 'en',
            'countryCode': 'US',
            'token': '',
        },
    }


def device_body(token: str = OLD_TOKEN) -> dict:
    """Body of a device request built while `token` was current."""
    return {
        'method': 'bypassV2',
        'token': token,
        'accountID': TestDefaults.account_id,
        'cid': 'sample-cid',
    }


def normalized(body: dict) -> dict:
    """Request body with the per-run fields replaced by test defaults."""
    return {key: VARIABLE_FIELDS.get(key, value) for key, value in body.items()}


class DelayedResponse(AiohttpMockSession):
    """Response that yields to the event loop first, so concurrent calls overlap."""

    async def __aenter__(self):
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        return await super().__aenter__()


class AuthTestCase(TestApiFunc):
    """`TestApiFunc` with helpers to script responses and read sent requests."""

    @property
    def session(self):
        """The mocked `ClientSession` instance."""
        return self.mock_api.return_value

    def respond(self, *bodies: dict | None) -> None:
        """Answer the next requests with `bodies`, in order."""
        self.session.request.side_effect = [response(body) for body in bodies]

    @property
    def requests(self) -> list[dict]:
        """Requests sent so far."""
        sent = []
        for call in self.session.request.call_args_list:
            url = URL(call.kwargs['url'])
            sent.append({
                'method': call.args[0],
                'host': url.host,
                'path': url.path,
                'json': call.kwargs['json'],
                'headers': call.kwargs['headers'],
            })
        return sent

    def paths(self) -> list[str]:
        """Paths of the requests sent so far."""
        return [request['path'] for request in self.requests]

    def problems(self) -> list[str]:
        """Messages logged at WARNING or above so far."""
        return [
            record.getMessage()
            for record in self.caplog.records
            if record.levelno >= logging.WARNING
        ]

    def relogin_failures(self) -> list[str]:
        """INFO messages about failed re-logins logged so far."""
        return [
            record.getMessage()
            for record in self.caplog.records
            if record.levelno == logging.INFO
            and record.getMessage().startswith('Re-login failed')
        ]


def held_token_file(
    case: AuthTestCase, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, threading.Event, threading.Event]:
    """Load credentials from a file, then hold later writes until released.

    Returns the file, an event set when a write starts and the event that
    releases it.
    """
    token_file = tmp_path / '.vesync_auth'
    case.run_in_loop(case.manager.save_credentials, token_file)
    assert case.run_in_loop(case.manager.load_credentials_from_file, token_file)
    started, release = threading.Event(), threading.Event()
    write_text = Path.write_text

    def held_write(path: Path, *args, **kwargs) -> int:
        started.set()
        assert release.wait(5)
        return write_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'write_text', held_write)
    return token_file, started, release


# ---------------------------------------------------------------------------
# Credentials and the token file
# ---------------------------------------------------------------------------


class TestCredentials(AuthTestCase):
    """Region mapping and in-memory credentials."""

    @pytest.mark.parametrize(
        ('country_code', 'stored_code', 'region'),
        [(None, 'US', 'US'), ('DE', 'DE', 'EU'), ('JP', 'JP', 'US'), ('ca', 'CA', 'US')],
    )
    def test_region_from_country_code(self, country_code, stored_code, region):
        """The country code is uppercased and mapped to the US or EU region."""
        kwargs = {} if country_code is None else {'country_code': country_code}
        manager = VeSync('user', 'pass', **kwargs)
        assert manager.auth.country_code == stored_code
        assert manager.auth.current_region == region

    def test_country_code_setter_uppercases(self):
        """Setting the country code uppercases it."""
        self.manager.auth.country_code = 'mx'
        assert self.manager.auth.country_code == 'MX'

    def test_new_manager_has_no_credentials(self):
        """Before login there is no token or account ID to read or output."""
        auth = VeSync('user', 'pass').auth
        assert auth.is_authenticated is False
        with pytest.raises(AttributeError, match='Token not set'):
            _ = auth.token
        with pytest.raises(AttributeError, match='Account ID not set'):
            _ = auth.account_id
        assert auth.output_credentials_dict() is None
        assert auth.output_credentials_json() is None

    def test_repr(self):
        """repr shows the username and whether the manager is authenticated."""
        text = repr(VeSync('user@test.com', 'pass').auth)
        assert 'user@test.com' in text
        assert 'authenticated=False' in text

    def test_set_and_clear_credentials(self):
        """set_credentials stores every field, clear_credentials removes them."""
        auth = self.manager.auth
        auth.set_credentials(
            token='tk_123', account_id='acct_456', country_code='de', region='EU'
        )
        assert auth.is_authenticated is True
        assert auth.token == 'tk_123'
        assert auth.account_id == 'acct_456'
        assert auth.country_code == 'DE'
        assert auth.current_region == 'EU'

        auth.clear_credentials()
        assert auth.is_authenticated is False

    def test_set_credentials_marks_manager_logged_in(self):
        """set_credentials enables the manager, so update() runs without login()."""
        manager = VeSync('user', 'pass')
        assert manager.enabled is False
        manager.set_credentials('tk_123', 'acct_456', 'US', 'US')
        assert manager.enabled is True

    def test_output_credentials(self):
        """Credentials are output as a dict and as JSON."""
        auth = self.manager.auth
        auth.set_credentials('tk_abc', 'acct_xyz', 'US', 'US')
        expected = {
            'token': 'tk_abc',
            'account_id': 'acct_xyz',
            'country_code': 'US',
            'current_region': 'US',
        }
        assert auth.output_credentials_dict() == expected
        json_str = auth.output_credentials_json()
        assert json_str is not None
        assert orjson.loads(json_str) == expected


class TestCredentialFile(AuthTestCase):
    """Saving credentials to and loading them from the token file."""

    @pytest.mark.parametrize('path_type', [str, Path])
    def test_save_and_load_round_trip(self, tmp_path, path_type):
        """Saved credentials load into a new manager and enable it."""
        self.manager.auth.set_credentials('tk_save', 'acct_save', 'CA', 'US')
        file_path = path_type(tmp_path / '.vesync_auth')
        self.run_in_loop(self.manager.auth.save_credentials_to_file, file_path)

        manager = VeSync('user', 'pass')
        assert self.run_in_loop(manager.auth.load_credentials_from_file, file_path)
        assert manager.auth.token == 'tk_save'
        assert manager.auth.account_id == 'acct_save'
        assert manager.auth.country_code == 'CA'
        assert manager.enabled is True

    @pytest.mark.parametrize(
        'contents',
        [None, 'not json', '{"token": "tk"}'],
        ids=['missing file', 'invalid json', 'missing keys'],
    )
    def test_load_bad_file_returns_false(self, tmp_path, contents):
        """A missing, unreadable or incomplete token file is not loaded."""
        file_path = tmp_path / '.vesync_auth'
        if contents is not None:
            file_path.write_text(contents, encoding='utf-8')
        auth = VeSync('user', 'pass').auth
        assert self.run_in_loop(auth.load_credentials_from_file, file_path) is False
        assert auth.is_authenticated is False

    def test_save_without_credentials_writes_nothing(self, tmp_path):
        """Nothing is written before login."""
        file_path = tmp_path / '.vesync_auth'
        self.run_in_loop(VeSync('user', 'pass').auth.save_credentials_to_file, file_path)
        assert not file_path.exists()

    def test_clear_credentials_deletes_the_file(self, tmp_path):
        """credentials_saved follows the file, and clearing deletes it."""
        auth = self.manager.auth
        assert auth.credentials_saved is False
        file_path = tmp_path / '.vesync_auth'
        self.run_in_loop(auth.save_credentials_to_file, file_path)
        auth._token_file_path = file_path
        assert auth.credentials_saved is True

        auth.clear_credentials()
        assert not file_path.exists()
        assert auth.credentials_saved is False


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


class TestLogin(AuthTestCase):
    """The two-step login: authByPWDOrOTM, then loginByAuthorizeCode4Vesync."""

    def test_login_sends_both_requests_and_stores_credentials(self):
        """Login sends the expected requests and stores the issued token."""
        self.manager.auth.clear_credentials()
        self.manager.enabled = False
        self.respond(
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            LOGIN_RESPONSES.LOGIN_RESPONSE_SUCCESS,
        )

        assert self.run_in_loop(self.manager.login) is True

        auth_request, exchange_request = self.requests
        assert [(r['method'], r['host']) for r in self.requests] == [('post', US_HOST)] * 2
        assert self.paths() == [AUTH_PATH, LOGIN_PATH]
        assert normalized(auth_request['json']) == RequestGetTokenModel(
            email=TestDefaults.email,
            password=TestDefaults.password,
            method='authByPWDOrOTM',
            userCountryCode=TestDefaults.country_code,
            traceId=TestDefaults.trace_id,
            terminalId=TestDefaults.terminal_id,
            appID=TestDefaults.app_id,
        ).to_dict()
        assert normalized(exchange_request['json']) == RequestLoginTokenModel(
            authorizeCode=TestDefaults.authorization_code,
            method='loginByAuthorizeCode4Vesync',
            userCountryCode=TestDefaults.country_code,
            traceId=TestDefaults.trace_id,
            terminalId=TestDefaults.terminal_id,
        ).to_dict()
        assert self.manager.token == TestDefaults.token
        assert self.manager.account_id == TestDefaults.account_id
        assert self.manager.enabled is True

    def test_login_without_username_and_password_raises(self):
        """Login needs a username and password."""
        manager = VeSync('', '')
        with pytest.raises(VeSyncLoginError, match='No valid authentication'):
            self.run_in_loop(manager.auth.login)

    def login_countries(self) -> list[tuple[str, str]]:
        """Host and country of each login request sent so far."""
        return [(r['host'], r['json']['userCountryCode']) for r in self.requests]

    @pytest.mark.parametrize(
        'source', ['constructor', 'setter', 'set_credentials', 'file']
    )
    def test_login_sends_the_current_country(
        self, tmp_path: Path, source: str
    ) -> None:
        """Both login requests send the account's country, however it was set."""
        auth = self.manager.auth
        if source == 'constructor':
            self.manager = VeSync(
                TestDefaults.email, TestDefaults.password, country_code='de'
            )
        elif source == 'setter':
            auth.country_code = 'de'
        elif source == 'set_credentials':
            auth.set_credentials(OLD_TOKEN, TestDefaults.account_id, 'de', 'EU')
        else:
            path = tmp_path / 'token.json'
            path.write_bytes(
                orjson.dumps(
                    {
                        'token': OLD_TOKEN,
                        'account_id': TestDefaults.account_id,
                        'country_code': 'DE',
                        'current_region': 'EU',
                    }
                )
            )
            assert self.run_in_loop(auth.load_credentials_from_file, path)
        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, login_success())
        assert self.run_in_loop(self.manager.login)
        assert [country for _, country in self.login_countries()] == ['DE', 'DE']

    def test_next_login_sends_the_country_from_the_response(self) -> None:
        """A country returned by a login response is sent from the next request on."""
        german = login_success()
        german['result']['countryCode'] = 'DE'
        austrian = login_success()
        austrian['result']['countryCode'] = 'AT'
        auth_code = LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS
        self.respond(auth_code, cross_region(), german, auth_code, austrian)
        assert self.run_in_loop(self.manager.login)
        assert self.run_in_loop(self.manager.login)
        assert self.login_countries() == [
            (US_HOST, 'US'),
            (US_HOST, 'US'),
            (EU_HOST, 'DE'),
            (EU_HOST, 'DE'),
            (EU_HOST, 'DE'),
        ]
        self.respond(auth_code, austrian)
        assert self.run_in_loop(self.manager.auth.reauthenticate)
        assert self.login_countries()[-2:] == [(EU_HOST, 'AT')] * 2

    @pytest.mark.parametrize(
        ('responses', 'error', 'match'),
        [
            (
                [{'code': -11201000, 'msg': 'success'}],
                VeSyncInvalidCredentialsError,
                None,
            ),
            (
                [call_json.response_body(UNKNOWN_ERROR_CODE, 'Bad request')],
                VeSyncLoginError,
                'Authentication failed',
            ),
            ([None], VeSyncAPIResponseError, 'Error receiving response'),
            ([TOKEN_ERROR], VeSyncLoginError, None),
            (
                [
                    LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
                    exchange_error(UNKNOWN_ERROR_CODE),
                ],
                VeSyncLoginError,
                'Login failed',
            ),
            (
                [LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, TOKEN_ERROR],
                VeSyncLoginError,
                None,
            ),
            (
                [LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, exchange_error(-11102000)],
                VeSyncServerError,
                None,
            ),
            (
                [LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, None],
                VeSyncAPIResponseError,
                'Error receiving response',
            ),
        ],
        ids=[
            'wrong password',
            'auth error code',
            'auth empty response',
            'auth token error',
            'exchange error code',
            'exchange token error',
            'exchange server error',
            'exchange empty response',
        ],
    )
    def test_login_error_raises_without_retrying(self, responses, error, match):
        """Each failed login step raises, and no request is retried.

        A token error on a login request must not start another login: the
        login requests carry no token. login() holds the re-login lock, so a
        re-login started from inside it would never finish.
        """
        self.respond(*responses)
        with pytest.raises(error, match=match):
            self.run_in_loop(self.manager.login)
        assert len(self.requests) == len(responses)

    @pytest.mark.parametrize(
        ('code', 'error'),
        [
            pytest.param(-11201000, VeSyncInvalidCredentialsError, id='wrong password'),
            pytest.param(-11201022, VeSyncInvalidCredentialsError, id='password suffix'),
            pytest.param(-11202000, VeSyncInvalidCredentialsError, id='unknown account'),
            pytest.param(-11247000, VeSyncLoginError, id='locked'),
            pytest.param(-11248000, VeSyncLoginError, id='frozen'),
            pytest.param(-11213000, VeSyncLoginError, id='too many attempts'),
            pytest.param(UNKNOWN_ERROR_CODE, VeSyncLoginError, id='unknown'),
        ],
    )
    def test_password_login_rejection_keeps_code(
        self, code: int, error: type[VeSyncLoginError]
    ) -> None:
        """Password login preserves the API code and classifies credential errors."""
        self.respond(call_json.response_body(code, 'Login denied'))
        with pytest.raises(error) as exc:
            self.run_in_loop(self.manager.login)
        assert exc.type is error
        assert exc.value.code == code
        assert self.paths() == [AUTH_PATH]

    def test_login_connection_error_raises_server_error(self):
        """A login that can't reach the API raises `VeSyncServerError`.

        It is not a `VeSyncLoginError`, which callers treat as bad credentials.
        """
        self.session.request.side_effect = ClientConnectionError('Cannot connect')
        with pytest.raises(VeSyncServerError, match='Cannot connect'):
            self.run_in_loop(self.manager.login)

    @pytest.mark.parametrize(
        ('responses', 'cause', 'match'),
        [
            (
                [response(None, status=503)],
                VeSyncAPIStatusCodeError,
                'status code 503',
            ),
            ([response(RATE_LIMIT)], VeSyncRateLimitError, 'rate limit'),
            (
                [
                    response(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS),
                    response(None, status=503),
                ],
                VeSyncAPIStatusCodeError,
                'status code 503',
            ),
            (
                [
                    response(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS),
                    response(RATE_LIMIT),
                ],
                VeSyncRateLimitError,
                'rate limit',
            ),
        ],
        ids=[
            'auth status 503',
            'auth rate limit',
            'exchange status 503',
            'exchange rate limit',
        ],
    )
    def test_login_refused_by_the_api_raises_server_error(
        self, responses, cause, match
    ):
        """An HTTP error status or a rate limit at login raises `VeSyncServerError`.

        The API refused the request, not the credentials, so it is not a
        `VeSyncLoginError`. The original error is the cause, and no request is
        retried.
        """
        self.session.request.side_effect = responses
        with pytest.raises(VeSyncServerError, match=match) as exc_info:
            self.run_in_loop(self.manager.login)
        assert isinstance(exc_info.value.__cause__, cause)
        assert len(self.requests) == len(responses)

    @pytest.mark.parametrize('value', [None, '', '   ', True])
    def test_cross_region_requires_change_token(self, value: object) -> None:
        """An invalid region change token must not switch hosts or retry."""
        previous = self.manager.output_credentials_dict()
        redirect = cross_region()
        redirect['result']['bizToken'] = value
        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, redirect)
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.login)
        assert self.paths() == [AUTH_PATH, LOGIN_PATH]
        assert self.manager.output_credentials_dict() == previous

    def test_login_accepts_null_region(self) -> None:
        """A successful exchange needs no redirect region."""
        success = login_success()
        success['result']['currentRegion'] = None
        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, success)
        assert self.run_in_loop(self.manager.login) is True
        assert self.manager.token == NEW_TOKEN
        assert self.manager.current_region == 'US'

    @pytest.mark.parametrize(
        'region',
        ['unknown', '', '   ', None, 1],
        ids=['unmapped', 'empty', 'blank', 'null', 'numeric'],
    )
    def test_invalid_redirect_region_allows_new_login(self, region: object) -> None:
        """An invalid redirect must leave the original host usable."""
        previous = self.manager.output_credentials_dict()
        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, cross_region(region))
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.login)
        assert self.manager.output_credentials_dict() == previous
        assert self.paths() == [AUTH_PATH, LOGIN_PATH]

        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, login_success())
        assert self.run_in_loop(self.manager.login) is True
        assert [r['host'] for r in self.requests[-2:]] == [US_HOST, US_HOST]

    @pytest.mark.parametrize(
        ('failure', 'error'),
        [
            pytest.param(response(None, status=503), VeSyncServerError, id='http 503'),
            pytest.param(response(RATE_LIMIT), VeSyncServerError, id='rate limit'),
            pytest.param(
                response(exchange_error(-11102000)), VeSyncServerError, id='server'
            ),
            pytest.param(response(TOKEN_ERROR), VeSyncLoginError, id='token'),
            pytest.param(asyncio.CancelledError(), asyncio.CancelledError, id='cancelled'),
        ],
    )
    def test_failed_redirect_allows_new_login(
        self, failure: AiohttpMockSession | BaseException, error: type[BaseException]
    ) -> None:
        """After a failed EU exchange the next login uses the original US host."""
        previous = self.manager.output_credentials_dict()
        self.session.request.side_effect = [
            response(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS),
            response(cross_region()),
            failure,
        ]
        with pytest.raises(error):
            self.run_in_loop(self.manager.login)
        assert self.manager.output_credentials_dict() == previous

        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, login_success())
        assert self.run_in_loop(self.manager.login) is True
        assert [r['host'] for r in self.requests] == [
            US_HOST, US_HOST, EU_HOST, US_HOST, US_HOST
        ]

    def test_failed_redirect_keeps_replacement_credentials(self) -> None:
        """A failed retry must not restore the previous login's region."""

        def responses() -> Iterator[AiohttpMockSession]:
            yield response(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS)
            yield response(cross_region())
            self.manager.set_credentials(NEW_TOKEN, 'replacement', 'FR', 'EU')
            yield response(None, status=503)

        self.session.request.side_effect = responses()
        with pytest.raises(VeSyncServerError):
            self.run_in_loop(self.manager.login)
        assert self.requests[-1]['host'] == EU_HOST
        assert self.manager.output_credentials_dict() == {
            'token': NEW_TOKEN,
            'account_id': 'replacement',
            'country_code': 'FR',
            'current_region': 'EU',
        }

    def test_malformed_exchange_response(self) -> None:
        """A malformed login result raises without logging a warning or error."""
        malformed = login_success()
        malformed['result'] = None
        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, malformed)
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.login)
        assert self.problems() == []

    def test_login_in_wrong_region_moves_to_the_account_region(self):
        """An EU account logging in as US repeats the exchange on the EU host."""
        self.respond(
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            cross_region(),
            login_success(),
        )

        assert self.run_in_loop(self.manager.login) is True

        assert self.paths() == [AUTH_PATH, LOGIN_PATH, LOGIN_PATH]
        assert [r['host'] for r in self.requests] == [US_HOST, US_HOST, EU_HOST]
        retry = self.requests[2]['json']
        assert retry['bizToken'] == TestDefaults.biz_token
        assert retry['regionChange'] == 'lastRegion'
        assert self.manager.auth.current_region == 'EU'
        assert self.manager.token == NEW_TOKEN


class TestTwoFactorLogin(AuthTestCase):
    """Continue a login across separate calls on the same manager."""

    def start_challenge(self, **changes: object) -> VeSyncTwoFactorRequiredError:
        """Start a login with the supplied changes to the captured challenge."""
        body = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_REQUIRED)
        body['result'].update(changes)
        self.respond(body)
        with pytest.raises(VeSyncTwoFactorRequiredError) as exc:
            self.run_in_loop(self.manager.login)
        return exc.value

    def test_challenge_without_account_id(self) -> None:
        """The first request returns a challenge, leaving login incomplete."""
        email = 'second-factor@example.com'
        self.manager = VeSync(email, TestDefaults.password)
        error = self.start_challenge()
        assert self.paths() == [AUTH_PATH]
        assert self.manager.enabled is False
        assert self.manager.output_credentials_dict() is None
        assert error.challenge is self.manager.auth.pending_2fa
        assert error.challenge.account_id is None
        assert error.biz_token == TestDefaults.challenge_token
        assert error.email == email
        assert error.methods == (
            TwoFactorAuthMethod.EMAIL,
            TwoFactorAuthMethod.OTP,
            TwoFactorAuthMethod.BACKUP_CODE,
        )
        assert isinstance(error.methods[0], TwoFactorAuthMethod)
        for secret in (error.biz_token, error.email):
            assert secret not in str(error)
            assert secret not in repr(error.challenge)

    @pytest.mark.parametrize(
        ('method', 'wire_method', 'key', 'code'),
        [
            (None, 'email', 'emailCode', '012345'),
            (TwoFactorAuthMethod.OTP, 'otp', 'otpCode', '001234'),
            ('backupCode', 'backupCode', 'backupCode', '09817263'),
        ],
    )
    def test_verify_and_exchange(
        self,
        method: str | None,
        wire_method: str,
        key: str,
        code: str,
    ) -> None:
        """Send only the selected code, then exchange the resulting authorization."""
        self.manager = VeSync(
            TestDefaults.email, TestDefaults.password, country_code='DE'
        )
        self.start_challenge()
        assert self.requests[0]['json']['userCountryCode'] == 'DE'
        context = {
            'acceptLanguage': 'en',
            'accountID': '',
            'appID': TestDefaults.app_id,
            'clientInfo': PHONE_BRAND,
            'clientType': CLIENT_TYPE,
            'clientVersion': f'VeSync {APP_VERSION}',
            'debugMode': False,
            'osInfo': PHONE_OS,
            'sourceAppID': APP_ID,
            'terminalId': TestDefaults.terminal_id,
            'timeZone': DEFAULT_TZ,
            'token': '',
            'traceId': TestDefaults.trace_id,
            'userCountryCode': 'DE',
            'bizToken': TestDefaults.challenge_token,
        }
        if wire_method == 'email':
            self.respond(LOGIN_RESPONSES.EMAIL_CODE_SENT)
            assert self.run_in_loop(self.manager.send_2fa_email_code) is None
            assert self.paths() == [AUTH_PATH, EMAIL_PATH]
            assert normalized(self.requests[-1]['json']) == {
                **context,
                'method': 'sendVerifyEmailCodeNoAuth',
                'email': TestDefaults.email,
                'bizType': 'verify2fa',
            }

        verified = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
        if wire_method == 'backupCode':
            verified['result']['newBackupCode'] = TestDefaults.new_backup_code
        self.respond(verified, login_success())
        assert (
            self.run_in_loop(self.manager.complete_2fa_login, f' {code} ', method) is True
        )
        assert self.paths()[-2:] == [VERIFY_PATH, LOGIN_PATH]
        assert all((r['method'], r['host']) == ('post', EU_HOST) for r in self.requests)
        assert normalized(self.requests[-2]['json']) == {
            **context,
            'method': 'authBy2fa',
            'mfaMethod': wire_method,
            key: code,
        }
        assert (
            self.requests[-1]['json']['authorizeCode'] == TestDefaults.authorization_code
        )
        assert 'bizToken' not in self.requests[-1]['json']
        assert self.manager.token == NEW_TOKEN
        assert self.manager.enabled is True
        assert self.manager.auth.pending_2fa is None
        assert self.manager.auth.new_backup_code == verified['result']['newBackupCode']
        assert TestDefaults.new_backup_code not in self.manager.output_credentials_json()
        with pytest.raises(VeSyncLoginError):
            self.run_in_loop(self.manager.complete_2fa_login, code, method)
        assert self.manager.enabled is True

    def test_trust_after_exchange(self) -> None:
        """Trust the login terminal with the credentials issued by the exchange."""
        self.start_challenge()
        login = login_success()
        login['result']['countryCode'] = 'JP'
        self.respond(
            LOGIN_RESPONSES.TWO_FACTOR_SUCCESS,
            login,
            LOGIN_RESPONSES.TRUST_DEVICE_SUCCESS,
        )
        assert self.run_in_loop(self.manager.complete_2fa_login, '012345', 'otp') is True
        assert self.paths() == [AUTH_PATH, VERIFY_PATH, LOGIN_PATH]
        assert self.run_in_loop(self.manager.set_device_trust, True) is True
        assert self.paths() == [AUTH_PATH, VERIFY_PATH, LOGIN_PATH, TRUST_PATH]
        request = self.requests[-1]
        assert request['method'] == 'post'
        body = request['json']
        assert body['deviceId'] == body['terminalId'] == TERMINAL_ID
        assert normalized(body) == {
            'acceptLanguage': 'en',
            'accountID': TestDefaults.account_id,
            'appID': TestDefaults.app_id,
            'clientInfo': PHONE_BRAND,
            'clientType': CLIENT_TYPE,
            'clientVersion': f'VeSync {APP_VERSION}',
            'debugMode': False,
            'deviceId': TestDefaults.terminal_id,
            'method': 'trustOrRevokeDevice',
            'osInfo': PHONE_OS,
            'sourceAppID': APP_ID,
            'terminalId': TestDefaults.terminal_id,
            'timeZone': DEFAULT_TZ,
            'token': NEW_TOKEN,
            'traceId': TestDefaults.trace_id,
            'trustStatus': 1,
            'userCountryCode': 'JP',
        }

    def test_trust_failure_keeps_login(self) -> None:
        """Failure after verification leaves the issued token available."""
        self.start_challenge()
        self.respond(
            LOGIN_RESPONSES.TWO_FACTOR_SUCCESS,
            login_success(),
            call_json.response_body(UNKNOWN_ERROR_CODE, None),
        )
        assert self.run_in_loop(self.manager.complete_2fa_login, '012345', 'otp')
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.set_device_trust, True)
        assert self.paths()[-1] == TRUST_PATH
        assert self.manager.enabled is True
        assert self.manager.token == NEW_TOKEN
        assert self.manager.auth.pending_2fa is None

    @pytest.mark.parametrize(
        ('code', 'method'), [('012345', 'otp'), ('09817263', 'backupCode')]
    )
    def test_trust_after_exchange_reauthenticates(self, code: str, method: str) -> None:
        """Retry trust with a fresh token and keep any replacement backup code."""
        self.start_challenge()
        verified = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
        if method == 'backupCode':
            verified['result']['newBackupCode'] = TestDefaults.new_backup_code
        self.respond(
            verified,
            login_success(OLD_TOKEN),
            TOKEN_ERROR,
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success(),
            LOGIN_RESPONSES.TRUST_DEVICE_SUCCESS,
        )
        assert self.run_in_loop(self.manager.complete_2fa_login, code, method)
        trust = self.manager.set_device_trust(True)
        assert self.run_in_loop(asyncio.wait_for, trust, timeout=2) is True
        assert self.paths() == [
            AUTH_PATH,
            VERIFY_PATH,
            LOGIN_PATH,
            TRUST_PATH,
            AUTH_PATH,
            LOGIN_PATH,
            TRUST_PATH,
        ]
        first = self.requests[3]['json']
        assert first['token'] == OLD_TOKEN
        assert self.requests[-1]['json'] == {**first, 'token': NEW_TOKEN}
        assert self.manager.token == NEW_TOKEN
        assert self.manager.auth.new_backup_code == verified['result']['newBackupCode']

    def test_trust_challenge_keeps_backup_code(self) -> None:
        """The caller still needs the replacement code if trust requires new 2FA."""
        self.start_challenge()
        verified = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
        verified['result']['newBackupCode'] = TestDefaults.new_backup_code
        self.respond(
            verified, login_success(), TOKEN_ERROR, LOGIN_RESPONSES.TWO_FACTOR_REQUIRED
        )
        assert self.run_in_loop(self.manager.complete_2fa_login, '09817263', 'backupCode')
        with pytest.raises(VeSyncTwoFactorRequiredError) as exc:
            self.run_in_loop(self.manager.set_device_trust, True)
        assert self.paths() == [AUTH_PATH, VERIFY_PATH, LOGIN_PATH, TRUST_PATH, AUTH_PATH]
        assert self.manager.auth.pending_2fa is exc.value.challenge
        assert not self.manager.enabled
        assert self.manager.auth.new_backup_code == TestDefaults.new_backup_code

    def test_email_destination_and_cross_region_exchange(self) -> None:
        """The region retry uses its own token and preserves the authorization code."""
        self.start_challenge()
        sent = copy.deepcopy(LOGIN_RESPONSES.EMAIL_CODE_SENT)
        sent['result']['verifiedEmail'] = TestDefaults.email
        self.respond(
            sent, LOGIN_RESPONSES.TWO_FACTOR_SUCCESS, cross_region(), login_success()
        )
        assert self.run_in_loop(self.manager.send_2fa_email_code) == TestDefaults.email
        assert self.run_in_loop(self.manager.complete_2fa_login, '012345', 'email')
        assert self.paths() == [
            AUTH_PATH,
            EMAIL_PATH,
            VERIFY_PATH,
            LOGIN_PATH,
            LOGIN_PATH,
        ]
        assert self.requests[-1]['host'] == EU_HOST
        assert self.requests[-1]['json']['bizToken'] == TestDefaults.biz_token
        assert self.requests[-1]['json']['regionChange'] == 'lastRegion'
        assert self.manager.token == NEW_TOKEN

    def test_invalid_input_sends_nothing(self) -> None:
        """Reject absent challenges, unsupported methods and empty codes locally."""
        with pytest.raises(VeSyncLoginError):
            self.run_in_loop(self.manager.send_2fa_email_code)
        with pytest.raises(VeSyncLoginError):
            self.run_in_loop(self.manager.complete_2fa_login, '012345')
        error = self.start_challenge(mfaMethodList=['unknown', 'otp'])
        assert error.methods == (TwoFactorAuthMethod.OTP,)
        with pytest.raises(VeSyncLoginError):
            self.run_in_loop(self.manager.send_2fa_email_code)
        for code, method in [
            ('123', 'email'),
            ('123', 'other'),
            (' ', None),
            (123, 'otp'),
        ]:
            with pytest.raises(VeSyncLoginError):
                self.run_in_loop(self.manager.complete_2fa_login, code, method)
        self.manager.auth.clear_credentials()
        assert self.manager.auth.pending_2fa is None
        assert self.paths() == [AUTH_PATH]

    @pytest.mark.parametrize(
        'changes',
        [
            {'bizToken': None},
            {'bizToken': ' '},
            {'bizToken': True},
            {'mfaMethodList': []},
            {'mfaMethodList': None},
            {'mfaMethodList': ['unknown']},
            {'mfaMethodList': {'email': None}},
        ],
    )
    def test_unusable_challenge(self, changes: dict) -> None:
        """Never expose a challenge that cannot be completed."""
        with pytest.raises(VeSyncAPIResponseError):
            self.start_challenge(**changes)
        assert self.manager.auth.pending_2fa is None

    @pytest.mark.parametrize('code', [-11231000, -11212000, -11217000])
    def test_retry_verification(self, code: int) -> None:
        """A wrong or expired code leaves the same challenge available."""
        error = self.start_challenge()
        self.respond(
            call_json.response_body(code, ''),
            LOGIN_RESPONSES.TWO_FACTOR_SUCCESS,
            login_success(),
        )
        with pytest.raises(VeSyncTwoFactorError) as exc:
            self.run_in_loop(self.manager.complete_2fa_login, '012345', 'otp')
        assert exc.value.code == code
        assert not str(exc.value).endswith(' - ')
        assert self.manager.auth.pending_2fa is error.challenge
        assert self.run_in_loop(self.manager.complete_2fa_login, '123456', 'otp')
        assert self.paths() == [AUTH_PATH, VERIFY_PATH, VERIFY_PATH, LOGIN_PATH]
        assert self.requests[-2]['json']['otpCode'] == '123456'

    @pytest.mark.parametrize('code', [-11252000, -11253000, -11008129])
    @pytest.mark.parametrize('email', [True, False])
    def test_invalid_challenge_token(self, code: int, email: bool) -> None:
        """A rejected challenge token requires a fresh login and never retries."""
        self.start_challenge()
        self.respond(call_json.response_body(code, 'the token is invalid'))
        with pytest.raises(VeSyncTwoFactorError) as exc:
            if email:
                self.run_in_loop(self.manager.send_2fa_email_code)
            else:
                self.run_in_loop(self.manager.complete_2fa_login, '123456')
        assert exc.value.code == code
        assert self.manager.auth.pending_2fa is None
        assert self.paths() == [AUTH_PATH, EMAIL_PATH if email else VERIFY_PATH]

    @pytest.mark.parametrize('code', [-11214000, -11264000])
    def test_restricted_email_can_switch_to_otp(self, code: int) -> None:
        """An email restriction leaves the other offered methods available."""
        self.start_challenge()
        self.respond(
            call_json.response_body(code),
            LOGIN_RESPONSES.TWO_FACTOR_SUCCESS,
            login_success(),
        )
        with pytest.raises(VeSyncTwoFactorError) as exc:
            self.run_in_loop(self.manager.send_2fa_email_code)
        assert exc.value.reason is TwoFactorErrorReason.SEND_LIMIT
        assert self.run_in_loop(self.manager.complete_2fa_login, '123456', 'otp')
        assert self.paths() == [AUTH_PATH, EMAIL_PATH, VERIFY_PATH, LOGIN_PATH]

    def test_fresh_login_discards_old_challenge(self) -> None:
        """Even a failed fresh login invalidates the previous challenge."""
        self.start_challenge()
        self.respond(None)
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.login)
        assert self.manager.auth.pending_2fa is None
        with pytest.raises(VeSyncLoginError):
            self.run_in_loop(self.manager.complete_2fa_login, '012345')
        assert self.paths() == [AUTH_PATH, AUTH_PATH]

    def test_redacted_backup_login(self) -> None:
        """Inspect both request and response logs for the full login."""
        self.caplog.set_level(logging.DEBUG, logger='pyvesync')
        self.manager.redact = True
        try:
            self.start_challenge()
            verified = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
            verified['result']['newBackupCode'] = TestDefaults.new_backup_code
            self.respond(verified, login_success())
            self.run_in_loop(self.manager.complete_2fa_login, '09817263', 'backupCode')
        finally:
            self.manager.redact = False
        assert 'authBy2fa' in self.caplog.text
        for secret in (
            TestDefaults.challenge_token,
            '09817263',
            TestDefaults.new_backup_code,
        ):
            assert secret not in self.caplog.text

    @pytest.mark.parametrize('clear', [True, False])
    def test_clear_backup_code(self, clear: bool) -> None:
        """Only the current login can expose a replacement backup code."""
        self.start_challenge()
        verified = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
        verified['result']['newBackupCode'] = TestDefaults.new_backup_code
        self.respond(verified, login_success())
        self.run_in_loop(self.manager.complete_2fa_login, '09817263', 'backupCode')
        assert self.manager.auth.new_backup_code == TestDefaults.new_backup_code
        if clear:
            self.manager.auth.clear_credentials()
        else:
            self.start_challenge()
        assert self.manager.auth.new_backup_code is None

    @pytest.mark.parametrize(
        ('field', 'value'),
        [('accountID', None), ('authorizeCode', None), ('authorizeCode', '  ')],
    )
    def test_incomplete_authorization(self, field: str, value: str | None) -> None:
        """An incomplete verification response must not reach token exchange."""
        self.start_challenge()
        body = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
        body['result'][field] = value
        self.respond(body)
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.complete_2fa_login, '123456')
        assert LOGIN_PATH not in self.paths()

    @pytest.mark.parametrize('field', ['authorizeCode', 'accountID'])
    def test_missing_exchange_field_keeps_backup_code(self, field: str) -> None:
        """Successful verification consumes the challenge even without exchange data."""
        self.start_challenge()
        verified = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
        del verified['result'][field]
        verified['result']['newBackupCode'] = TestDefaults.new_backup_code
        self.respond(verified)
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.complete_2fa_login, '09817263', 'backupCode')
        assert LOGIN_PATH not in self.paths()
        assert self.manager.auth.pending_2fa is None
        assert self.manager.auth.new_backup_code == TestDefaults.new_backup_code

    def test_auth_complete_syncs_manager(self) -> None:
        """Direct auth.complete_2fa_login() clears manager stop state and retries."""
        self.start_challenge()
        self.manager._api_attempts = 2
        self.respond(
            LOGIN_RESPONSES.TWO_FACTOR_SUCCESS,
            login_success(),
            call_json.DeviceList.device_list_response('Core300S'),
            SUCCESS,
        )
        assert (
            self.run_in_loop(self.manager.auth.complete_2fa_login, '123456', 'otp')
            is True
        )
        assert self.manager.enabled is True
        assert self.manager._api_attempts == 0
        assert self.manager._reauth_stop_reason is None
        self.run_in_loop(self.manager.update)
        assert self.paths()[-2:] == [DEVICES_PATH, DEVICE_PATH]

    @pytest.mark.parametrize(
        ('body', 'expected_login', 'expected_update'),
        [
            (
                {'code': -11201000, 'msg': 'wrong password'},
                VeSyncInvalidCredentialsError,
                VeSyncInvalidCredentialsError,
            ),
            (None, VeSyncAPIResponseError, VeSyncLoginError),
            (call_json.response_body(-11102000), VeSyncServerError, VeSyncLoginError),
        ],
        ids=['bad password', 'invalid response', 'server error'],
    )
    def test_failed_fresh_login_keeps_update_raising(
        self,
        body: dict | None,
        expected_login: type[Exception],
        expected_update: type[Exception],
    ) -> None:
        """After a challenge, a failed login() must not make update() a silent no-op."""
        self.start_challenge()
        self.respond(body)
        with pytest.raises(expected_login):
            self.run_in_loop(self.manager.login)
        assert self.manager.auth.pending_2fa is None
        assert self.manager.enabled is False
        with pytest.raises(VeSyncLoginError) as exc:
            self.run_in_loop(self.manager.update)
        assert type(exc.value) is expected_update
        assert self.paths() == [AUTH_PATH, AUTH_PATH]

        self.respond(
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success(),
            call_json.DeviceList.device_list_response('Core300S'),
            SUCCESS,
        )
        assert self.run_in_loop(self.manager.login)
        self.run_in_loop(self.manager.update)
        assert self.paths()[-2:] == [DEVICES_PATH, DEVICE_PATH]

    def test_set_and_load_credentials_clear_challenge(self, tmp_path: Path) -> None:
        """Replacing credentials clears any pending challenge and resumes update()."""
        self.start_challenge()
        self.manager.auth._new_backup_code = TestDefaults.new_backup_code
        self.manager.set_credentials('tk_new', 'acct_new', 'US', 'US')
        assert self.manager.auth.pending_2fa is None
        assert self.manager.auth.new_backup_code is None
        assert self.manager.enabled is True
        self.respond(call_json.DeviceList.device_list_response('Core300S'), SUCCESS)
        self.run_in_loop(self.manager.update)
        assert self.paths()[-2:] == [DEVICES_PATH, DEVICE_PATH]

        token_file = tmp_path / '.vesync_auth'
        self.run_in_loop(self.manager.save_credentials, token_file)
        self.start_challenge()
        self.manager.auth._new_backup_code = TestDefaults.new_backup_code
        assert self.run_in_loop(self.manager.load_credentials_from_file, token_file)
        assert self.manager.auth.pending_2fa is None
        assert self.manager.auth.new_backup_code is None
        assert self.manager.enabled is True
        self.respond(call_json.DeviceList.device_list_response('Core300S'), SUCCESS)
        self.run_in_loop(self.manager.update)
        assert self.paths()[-2:] == [DEVICES_PATH, DEVICE_PATH]

    @pytest.mark.parametrize('automatic', [True, False])
    @pytest.mark.parametrize('rejected_path', [AUTH_PATH, LOGIN_PATH])
    def test_stale_bad_password(self, automatic: bool, rejected_path: str) -> None:
        """A password rejection for an old login cannot disable a replacement token."""

        def serve(*_args, **kwargs):
            if kwargs['url'].endswith(DEVICES_PATH):
                return response(TOKEN_ERROR)
            if not kwargs['url'].endswith(rejected_path):
                return response(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS)
            self.manager.set_credentials(NEW_TOKEN, 'replacement', 'US', 'US')
            return response(call_json.response_body(-11201000, 'wrong password'))

        self.session.request.side_effect = serve
        if automatic:
            with pytest.raises(VeSyncTokenError) as exc:
                self.run_in_loop(self.manager.get_devices)
            assert isinstance(exc.value.__cause__, VeSyncLoginError)
        else:
            with pytest.raises(VeSyncLoginError, match='credentials changed'):
                self.run_in_loop(self.manager.login)
        assert self.manager.token == NEW_TOKEN
        assert self.manager.enabled
        assert self.manager._reauth_stop_reason is None

    def test_clear_credentials_while_complete_in_flight(self) -> None:
        """Clearing credentials during exchange prevents login and device trust."""
        self.start_challenge()
        verified = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
        verified['result']['newBackupCode'] = TestDefaults.new_backup_code
        responses = iter([verified, login_success()])

        def serve(*_args: object, **kwargs: object):
            body = next(responses)
            if kwargs.get('url', '').endswith(LOGIN_PATH):
                self.manager.auth.clear_credentials()
            return response(body)

        self.session.request.side_effect = serve
        with pytest.raises(VeSyncLoginError, match='credentials changed'):
            self.run_in_loop(self.manager.complete_2fa_login, '09817263', 'backupCode')
        with pytest.raises(VeSyncLoginError, match='Not logged in'):
            self.run_in_loop(self.manager.set_device_trust, True)
        assert self.paths() == [AUTH_PATH, VERIFY_PATH, LOGIN_PATH]
        assert self.manager.enabled is False
        assert self.manager.auth.is_authenticated is False
        assert self.manager.auth.pending_2fa is None
        assert self.manager.auth.new_backup_code is None

    @pytest.mark.parametrize(
        ('args', 'new_backup_code'),
        [
            pytest.param((), None, id='password'),
            pytest.param(('123456', 'otp'), None, id='otp'),
            pytest.param(
                ('09817263', 'backupCode'), TestDefaults.new_backup_code, id='backup'
            ),
        ],
    )
    @pytest.mark.parametrize(
        'expired',
        [
            pytest.param(exchange_error(-11265129), id='with result'),
            pytest.param(
                call_json.response_body(-11265000, 'login temporary auth code expired'),
                id='without result',
            ),
        ],
    )
    def test_expired_login_authorization_code(
        self, args: tuple[str, ...], new_backup_code: str | None, expired: dict
    ) -> None:
        """An expired exchange code does not mark the password as invalid."""
        if args:
            self.start_challenge()
            verified = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
            verified['result']['newBackupCode'] = new_backup_code
            self.respond(verified, expired)
            login = self.manager.complete_2fa_login
        else:
            self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, expired)
            login = self.manager.login

        with pytest.raises(
            VeSyncLoginError, match='Login authorization code expired'
        ) as exc:
            self.run_in_loop(login, *args)
        assert exc.type is VeSyncLoginError
        assert exc.value.code == expired['code']
        assert self.paths()[-1] == LOGIN_PATH
        assert self.manager.auth.pending_2fa is None
        assert self.manager.auth.new_backup_code == new_backup_code

    @pytest.mark.parametrize(
        ('body', 'error'),
        [
            (exchange_error(-11102000), VeSyncServerError),
            (
                {**call_json.response_body(0, 'request success'), 'result': None},
                VeSyncAPIResponseError,
            ),
            (
                exchange_error(LOGIN_RESPONSES.LOGIN_RESPONSE_CROSS_REGION['code']),
                VeSyncAPIResponseError,
            ),
            (cross_region(None), VeSyncAPIResponseError),
            (cross_region('unknown'), VeSyncAPIResponseError),
        ],
        ids=['server error', 'null result', 'missing region', 'null region', 'unmapped'],
    )
    def test_exchange_failure_retires_challenge_and_keeps_backup_code(
        self, body: dict, error: type[Exception]
    ) -> None:
        """Failed exchange leaves the replacement backup code available."""
        previous = self.manager.output_credentials_dict()
        self.start_challenge()
        verified = copy.deepcopy(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS)
        verified['result']['newBackupCode'] = TestDefaults.new_backup_code
        self.respond(verified, body)
        with pytest.raises(error):
            self.run_in_loop(self.manager.complete_2fa_login, '09817263', 'backupCode')
        assert self.paths() == [AUTH_PATH, VERIFY_PATH, LOGIN_PATH]
        assert self.manager.output_credentials_dict() == previous
        assert self.manager.auth.pending_2fa is None
        assert self.manager.auth.new_backup_code == TestDefaults.new_backup_code
        assert self.manager.enabled is False
        with pytest.raises(VeSyncLoginError) as exc:
            self.run_in_loop(self.manager.update)
        assert not isinstance(exc.value, VeSyncTwoFactorRequiredError)

        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, login_success())
        assert self.run_in_loop(self.manager.login)

    @pytest.mark.parametrize('two_factor', [True, False])
    def test_expired_authorization_code(self, two_factor: bool) -> None:
        """An expired authorization code is named and doesn't reject the password."""
        expired = {
            **call_json.response_body(-11265129, 'login temporary auth code expired'),
            'result': None,
        }
        if two_factor:
            self.start_challenge()
            self.respond(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS, expired)
            call = (self.manager.complete_2fa_login, '012345', 'otp')
        else:
            self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, expired)
            call = (self.manager.login,)
        with pytest.raises(
            VeSyncLoginError, match='^Login failed - Login authorization code expired'
        ) as exc:
            self.run_in_loop(*call)
        assert not isinstance(exc.value, VeSyncInvalidCredentialsError)
        assert self.paths()[-1] == LOGIN_PATH

    @pytest.mark.parametrize('two_factor', [True, False])
    def test_exchange_error_without_result_reports_the_api_error(
        self, two_factor: bool
    ) -> None:
        """An error reply with a null result keeps the API's message."""
        body = {
            **call_json.response_body(UNKNOWN_ERROR_CODE, 'exchange refused'),
            'result': None,
        }
        if two_factor:
            self.start_challenge()
            self.respond(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS, body)
            call = (self.manager.complete_2fa_login, '012345', 'otp')
        else:
            self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, body)
            call = (self.manager.login,)
        with pytest.raises(VeSyncLoginError, match=r'^Login failed - .*exchange refused'):
            self.run_in_loop(*call)

    @pytest.mark.parametrize(
        ('method', 'key', 'code', 'sent'),
        [
            ('otp', 'otpCode', ' 012 345 ', '012345'),
            ('email', 'emailCode', '012\u00a0345', '012345'),
            ('backupCode', 'backupCode', ' 0981 7263 ', '09817263'),
        ],
    )
    def test_spaces_in_code(self, method: str, key: str, code: str, sent: str) -> None:
        """Every method's code is sent without its grouping spaces."""
        self.start_challenge()
        self.respond(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS, login_success())
        assert self.run_in_loop(self.manager.complete_2fa_login, code, method)
        assert self.requests[-2]['json'][key] == sent

    @pytest.mark.parametrize('two_factor', [True, False])
    def test_cancel_during_save_keeps_the_login(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, two_factor: bool
    ) -> None:
        """A login cancelled while the token file is written stays usable."""
        _, started, release = held_token_file(self, tmp_path, monkeypatch)
        self.start_challenge()
        if two_factor:
            self.respond(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS, login_success())
        else:
            self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, login_success())

        async def cancel_login() -> None:
            login = asyncio.create_task(
                self.manager.complete_2fa_login('012345', 'otp')
                if two_factor
                else self.manager.auth.reauthenticate()
            )
            try:
                assert await asyncio.to_thread(started.wait, 5)
                login.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await login
            finally:
                release.set()

        self.run_in_loop(cancel_login)
        assert self.manager.token == NEW_TOKEN
        assert self.manager.enabled is True
        self.respond(call_json.DeviceList.device_list_response('Core300S'), SUCCESS)
        self.run_in_loop(self.manager.update)
        assert self.paths()[-2:] == [DEVICES_PATH, DEVICE_PATH]

    @pytest.mark.parametrize('two_factor', [True, False])
    def test_logout_during_save_leaves_no_token_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, two_factor: bool
    ) -> None:
        """Credentials cleared while the token file is written stay off the disk."""
        token_file, started, release = held_token_file(self, tmp_path, monkeypatch)
        if two_factor:
            self.start_challenge()
            self.respond(LOGIN_RESPONSES.TWO_FACTOR_SUCCESS, login_success())
        else:
            self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, login_success())

        async def log_out() -> None:
            login = asyncio.create_task(
                self.manager.complete_2fa_login('012345', 'otp')
                if two_factor
                else self.manager.auth.reauthenticate()
            )
            try:
                assert await asyncio.to_thread(started.wait, 5)
                self.manager.auth.clear_credentials()
            finally:
                release.set()
            with pytest.raises(VeSyncLoginError, match='credentials changed'):
                await login

        self.run_in_loop(log_out)
        assert not token_file.exists()
        assert self.manager.enabled is False
        assert self.manager.auth.is_authenticated is False

    @pytest.mark.parametrize('result', [None, {}])
    def test_send_email_accepts_empty_or_null_result(self, result: dict | None) -> None:
        """send_2fa_email_code() treats omitted verifiedEmail or null result as None."""
        self.start_challenge()
        self.respond({'traceId': TestDefaults.trace_id, 'code': 0, 'msg': 'ok', 'result': result})
        assert self.run_in_loop(self.manager.send_2fa_email_code) is None

    def test_two_factor_error_msg_and_guards(self) -> None:
        """Verification errors carry msg, while password-login lock stays VeSyncLoginError."""
        self.respond(call_json.response_body(-11247000, 'locked'))
        with pytest.raises(VeSyncLoginError) as lock_exc:
            self.run_in_loop(self.manager.login)
        assert not isinstance(lock_exc.value, VeSyncTwoFactorError)

        error = self.start_challenge()
        self.respond(
            call_json.response_body(-11231000, 'wrong code'),
            LOGIN_RESPONSES.TWO_FACTOR_REQUIRED,
            TOKEN_ERROR,
        )
        with pytest.raises(VeSyncTwoFactorError, match='wrong code'):
            self.run_in_loop(self.manager.complete_2fa_login, '000000', 'otp')
        assert self.manager.auth.pending_2fa is error.challenge
        with pytest.raises(VeSyncLoginError) as unexpected_exc:
            self.run_in_loop(self.manager.complete_2fa_login, '000000', 'otp')
        assert not isinstance(unexpected_exc.value, VeSyncTwoFactorRequiredError)
        assert self.manager.auth.pending_2fa is error.challenge
        with pytest.raises(VeSyncTokenError):
            self.run_in_loop(self.manager.send_2fa_email_code)
        assert self.paths().count(AUTH_PATH) == 2


class TestDeviceTrust(AuthTestCase):
    """Manage trusted login devices independently of two-factor login."""

    @pytest.mark.parametrize(('trusted', 'status'), [(True, 1), (False, 0)])
    def test_set_device_trust(self, trusted: bool, status: int) -> None:
        """Set the current terminal's trust status as a JSON integer."""
        self.respond(LOGIN_RESPONSES.TRUST_DEVICE_SUCCESS)
        assert self.run_in_loop(self.manager.set_device_trust, trusted) is True
        assert self.paths() == [TRUST_PATH]
        body = self.requests[0]['json']
        assert body['deviceId'] == TERMINAL_ID
        assert body['trustStatus'] == status
        assert not isinstance(body['trustStatus'], bool)

    def test_revoke_other_device(self) -> None:
        """Trim the target device ID and keep the caller's terminal ID."""
        self.respond(LOGIN_RESPONSES.TRUST_DEVICE_SUCCESS)
        assert self.run_in_loop(
            self.manager.auth.set_device_trust, False, device_id=' dev-1 '
        ) is True
        body = self.requests[0]['json']
        assert body['deviceId'] == 'dev-1'
        assert body['terminalId'] == TERMINAL_ID
        assert body['trustStatus'] == 0

    def test_unauthenticated(self) -> None:
        """Reject requests without a login before sending anything."""
        self.manager = VeSync(TestDefaults.email, TestDefaults.password)
        with pytest.raises(VeSyncLoginError):
            self.run_in_loop(self.manager.set_device_trust)
        assert self.requests == []

    @pytest.mark.parametrize(
        ('trusted', 'device_id'),
        [(1, None), ('false', None), (True, ''), (True, '   '), (False, 1)],
    )
    def test_invalid_inputs(self, trusted: object, device_id: object) -> None:
        """Reject invalid arguments locally."""
        with pytest.raises(VeSyncLoginError):
            self.run_in_loop(self.manager.set_device_trust, trusted, device_id=device_id)
        assert self.requests == []

    @pytest.mark.parametrize(
        ('body', 'error'),
        [
            (LOGIN_RESPONSES.TWO_FACTOR_REQUIRED, VeSyncTwoFactorRequiredError),
            (call_json.response_body(-11201000), VeSyncInvalidCredentialsError),
        ],
    )
    def test_trust_relogin_stops_polling(
        self, body: dict, error: type[Exception]
    ) -> None:
        """A failed re-login that needs user input stops before the trust retry."""
        self.respond(TOKEN_ERROR, body)
        with pytest.raises(error):
            self.run_in_loop(self.manager.set_device_trust)
        assert self.paths() == [TRUST_PATH, AUTH_PATH]
        assert not self.manager.enabled

    @pytest.mark.parametrize(
        ('body', 'error'),
        [
            (None, VeSyncAPIResponseError),
            ({'code': False}, VeSyncAPIResponseError),
            (
                {**LOGIN_RESPONSES.TRUST_DEVICE_SUCCESS, 'code': False},
                VeSyncAPIResponseError,
            ),
            (
                {**LOGIN_RESPONSES.TRUST_DEVICE_SUCCESS, 'code': 0.0},
                VeSyncAPIResponseError,
            ),
            ({'code': 0, 'result': None}, VeSyncAPIResponseError),
            (call_json.response_body(UNKNOWN_ERROR_CODE, None), VeSyncAPIResponseError),
            (call_json.response_body(-11102000), VeSyncServerError),
        ],
    )
    def test_error_response(self, body: dict | None, error: type[Exception]) -> None:
        """Distinguish malformed responses and API failures from server errors."""
        self.respond(body)
        with pytest.raises(error):
            self.run_in_loop(self.manager.set_device_trust)
        assert self.paths() == [TRUST_PATH]

    def test_redacted_trust_request(self) -> None:
        """Hide both device identifiers and the account credentials in debug logs."""
        self.caplog.set_level(logging.DEBUG, logger='pyvesync')
        self.respond(LOGIN_RESPONSES.TRUST_DEVICE_SUCCESS)
        self.manager.redact = True
        try:
            self.run_in_loop(self.manager.set_device_trust, device_id='other-terminal')
        finally:
            self.manager.redact = False
        assert 'trustOrRevokeDevice' in self.caplog.text
        for key in ('token', 'accountID', 'terminalId', 'deviceId'):
            assert self.requests[0]['json'][key] not in self.caplog.text
            assert f'"{key}": "##_REDACTED_##"' in self.caplog.text


class TestReauthenticate(AuthTestCase):
    """VeSyncAuth.reauthenticate()."""

    def test_reauthenticate_keeps_credentials_until_login_succeeds(self):
        """Requests built while the login runs still find the old token."""
        auth = self.manager.auth
        responses = iter([
            response(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS),
            response(login_success()),
        ])
        authenticated_during_login = []

        def serve(*args, **kwargs):
            authenticated_during_login.append(auth.is_authenticated)
            return next(responses)

        self.session.request.side_effect = serve

        assert self.run_in_loop(auth.reauthenticate) is True
        assert authenticated_during_login == [True, True]
        assert auth.token == NEW_TOKEN

    def test_reauthenticate_saves_the_new_token_to_the_file(self, tmp_path):
        """If credentials were saved, the new token is written to the file."""
        auth = self.manager.auth
        file_path = tmp_path / '.vesync_auth'
        self.run_in_loop(auth.save_credentials_to_file, file_path)
        auth._token_file_path = file_path
        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, login_success())

        self.run_in_loop(auth.reauthenticate)

        data = orjson.loads(file_path.read_text(encoding='utf-8'))
        assert data['token'] == NEW_TOKEN

    @pytest.mark.parametrize('field', ['token', 'accountID', 'countryCode'])
    @pytest.mark.parametrize(
        'value',
        [None, '', '   ', {}, [], False],
        ids=['null', 'empty', 'blank', 'object', 'list', 'boolean'],
    )
    def test_exchange_rejects_invalid_fields(self, field: str, value: object) -> None:
        """Keep the previous credentials if the exchange result is malformed."""
        self.manager.set_credentials(OLD_TOKEN, 'previous_id', 'CA', 'US')
        previous = self.manager.output_credentials_dict()
        invalid = login_success()
        invalid['result'][field] = value
        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, invalid)
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.auth.reauthenticate)
        assert self.manager.output_credentials_dict() == previous

    def test_incomplete_exchange_after_region_change(self) -> None:
        """A failed retry keeps the old credentials in their original region."""
        previous = self.manager.output_credentials_dict()
        invalid = login_success()
        invalid['result']['token'] = None
        self.respond(LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS, cross_region(), invalid)
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.auth.reauthenticate)
        assert self.paths() == [AUTH_PATH, LOGIN_PATH, LOGIN_PATH]
        assert self.manager.output_credentials_dict() == previous

    def test_failed_reauthenticate_keeps_the_old_credentials(self):
        """If the login fails, the old token stays so requests can still be built."""
        self.respond(None)
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.auth.reauthenticate)
        assert self.manager.auth.token == OLD_TOKEN

    @pytest.mark.parametrize(
        ('body', 'error', 'reason'),
        [
            (
                LOGIN_RESPONSES.TWO_FACTOR_REQUIRED,
                VeSyncTwoFactorRequiredError,
                ErrorTypes.TWO_FACTOR_REQUIRED,
            ),
            (
                call_json.response_body(-11201000, 'wrong password'),
                VeSyncInvalidCredentialsError,
                ErrorTypes.AUTHENTICATION,
            ),
        ],
        ids=['challenge', 'bad password'],
    )
    def test_direct_reauthenticate_stops_update(
        self, body: dict, error: type[VeSyncLoginError], reason: ErrorTypes
    ) -> None:
        """Direct reauthentication tells polling why the user must intervene."""
        self.respond(body)
        with pytest.raises(error):
            self.run_in_loop(self.manager.auth.reauthenticate)
        assert not self.manager.enabled
        assert self.manager._reauth_stop_reason == reason
        with pytest.raises(error):
            self.run_in_loop(self.manager.update)

    def test_direct_reauthenticate_retires_previous_challenge(self) -> None:
        """A failed retry clears the previous challenge, and update() still raises."""
        self.respond(LOGIN_RESPONSES.TWO_FACTOR_REQUIRED, None)
        with pytest.raises(VeSyncTwoFactorRequiredError):
            self.run_in_loop(self.manager.login)
        with pytest.raises(VeSyncAPIResponseError):
            self.run_in_loop(self.manager.auth.reauthenticate)
        assert self.manager.auth.pending_2fa is None
        assert not self.manager.enabled
        with pytest.raises(VeSyncLoginError, match='challenge ended'):
            self.run_in_loop(self.manager.update)


# ---------------------------------------------------------------------------
# Re-login after a rejected token (async_call_api)
# ---------------------------------------------------------------------------


class TestRejectedToken(AuthTestCase):
    """async_call_api() logs in again once and resends with the new token."""

    def test_two_factor_stops_relogin_until_verified(self, tmp_path: Path) -> None:
        """Surface one challenge and resume polling with the renewed credentials."""
        self.manager.set_credentials(OLD_TOKEN, 'previous_id', 'US', 'US')
        token_file = tmp_path / '.vesync_auth'
        self.run_in_loop(self.manager.save_credentials, token_file)
        self.run_in_loop(self.manager.load_credentials_from_file, token_file)
        self.respond(
            TOKEN_ERROR,
            LOGIN_RESPONSES.TWO_FACTOR_REQUIRED,
            TOKEN_ERROR,
            LOGIN_RESPONSES.TWO_FACTOR_SUCCESS,
            login_success(),
            call_json.DeviceList.device_list_response('Core300S'),
            SUCCESS,
        )
        for call in (
            self.manager.get_devices,
            self.manager.update,
            self.manager.get_devices,
        ):
            with pytest.raises(VeSyncTwoFactorRequiredError) as exc:
                self.run_in_loop(call)
            assert exc.value.challenge is self.manager.auth.pending_2fa
        assert self.paths() == [DEVICES_PATH, AUTH_PATH, DEVICES_PATH]
        assert len(self.problems()) == 1
        assert self.manager.enabled is False
        assert (self.manager.token, self.manager.account_id) == (OLD_TOKEN, 'previous_id')
        assert orjson.loads(token_file.read_bytes())['token'] == OLD_TOKEN

        assert self.run_in_loop(self.manager.complete_2fa_login, '123456', 'otp')
        assert self.manager.enabled is True
        assert (
            orjson.loads(token_file.read_bytes())
            == self.manager.output_credentials_dict()
        )
        self.run_in_loop(self.manager.update)
        assert self.paths()[-2:] == [DEVICES_PATH, DEVICE_PATH]
        assert self.requests[-1]['json']['token'] == NEW_TOKEN

    def test_expired_relogin_challenge_requires_fresh_login(self) -> None:
        """A rejected challenge token must not prompt for a new password."""
        self.respond(
            TOKEN_ERROR,
            LOGIN_RESPONSES.TWO_FACTOR_REQUIRED,
            call_json.response_body(-11008129),
        )
        with pytest.raises(VeSyncTwoFactorRequiredError):
            self.run_in_loop(self.manager.get_devices)
        with pytest.raises(VeSyncTwoFactorError):
            self.run_in_loop(self.manager.complete_2fa_login, '012345')
        with pytest.raises(VeSyncLoginError) as exc:
            self.run_in_loop(self.manager.update)
        assert not isinstance(
            exc.value, (VeSyncInvalidCredentialsError, VeSyncTwoFactorRequiredError)
        )
        assert self.paths() == [DEVICES_PATH, AUTH_PATH, VERIFY_PATH]

    def test_two_factor_during_device_updates(self) -> None:
        """Concurrent device updates share one challenge and notify the caller."""
        for model in ('Core300S', 'Core400S'):
            item = call_json.DeviceList.device_list_item(
                call_json.ALL_DEVICE_MAP_DICT[model]
            )
            self.manager.devices.add_device_from_model(
                ResponseDeviceDetailsModel.from_dict(item), self.manager
            )
        self.session.request.side_effect = [
            DelayedResponse(
                url=API_BASE_URL_US,
                method='post',
                status=200,
                response=orjson.dumps(body),
            )
            for body in (TOKEN_ERROR, TOKEN_ERROR, LOGIN_RESPONSES.TWO_FACTOR_REQUIRED)
        ]
        with pytest.raises(VeSyncTwoFactorRequiredError) as exc:
            self.run_in_loop(self.manager.update_all_devices)
        assert exc.value.challenge is self.manager.auth.pending_2fa
        assert self.paths() == [DEVICE_PATH, DEVICE_PATH, AUTH_PATH]
        assert len(self.problems()) == 1

    def test_retry_sends_the_new_token(self):
        """A rejected device-list request is resent with the new token."""
        self.respond(
            TOKEN_ERROR,
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success(),
            call_json.DeviceList.device_list_response(),
        )

        self.run_in_loop(self.manager.get_devices)

        assert self.paths() == [DEVICES_PATH, AUTH_PATH, LOGIN_PATH, DEVICES_PATH]
        first, retry = self.requests[0]['json'], self.requests[3]['json']
        assert first['token'] == OLD_TOKEN
        assert retry == {**first, 'token': NEW_TOKEN}

    def test_device_requests_use_the_token_from_each_relogin(self):
        """A real device builds each request with the current token.

        Over two token expiries, each expiry causes one login, and requests
        between them are sent once with the token that login issued.
        """
        device_config = call_json.DeviceList.device_list_item(
            call_json.ALL_DEVICE_MAP_DICT['Core300S']
        )
        self.manager.devices.add_device_from_model(
            ResponseDeviceDetailsModel.from_dict(device_config), self.manager
        )
        purifier = self.manager.devices.air_purifiers[0]
        self.respond(
            TOKEN_ERROR,  # first expiry
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success('tk_1'),
            SUCCESS,
            SUCCESS,  # sent once with tk_1
            TOKEN_ERROR,  # second expiry
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success('tk_2'),
            SUCCESS,
        )

        for _ in range(3):
            self.run_in_loop(purifier.call_bypassv2_api, 'getPurifierStatus')

        device_tokens = [
            r['json']['token'] for r in self.requests if r['path'] == DEVICE_PATH
        ]
        assert device_tokens == [OLD_TOKEN, 'tk_1', 'tk_1', 'tk_1', 'tk_2']
        assert self.paths().count(LOGIN_PATH) == 2
        assert self.mock_api.call_count == 1  # one ClientSession for every request

    def test_retry_keeps_method_and_headers(self):
        """A rejected GET is resent as a GET with its headers and the new `tk`."""
        headers = {
            'accept-language': 'en',
            'accountId': TestDefaults.account_id,
            'tk': OLD_TOKEN,
            'tz': 'America/New_York',
        }
        self.respond(
            TOKEN_ERROR,
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success(),
            SUCCESS,
        )

        resp, _ = self.run_in_loop(
            self.manager.async_call_api, LEGACY_PATH, 'get', headers=headers
        )

        assert resp == SUCCESS
        retry = self.requests[3]
        assert retry['method'] == 'get'
        assert retry['headers'] == {**headers, 'tk': NEW_TOKEN}
        assert headers['tk'] == OLD_TOKEN  # the caller's dict is not changed

    def test_rejected_retry_raises_without_another_login(self):
        """If the retry is rejected too, the call raises instead of looping."""
        self.respond(
            TOKEN_ERROR,
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success(),
            TOKEN_ERROR,
        )

        with pytest.raises(VeSyncTokenError):
            self.run_in_loop(
                self.manager.async_call_api, DEVICE_PATH, 'post', device_body()
            )

        assert self.paths() == [DEVICE_PATH, AUTH_PATH, LOGIN_PATH, DEVICE_PATH]
        assert len(self.problems()) == 1

    def test_rejected_retries_after_one_login_log_one_line(self):
        """Retries rejected after the same login are logged once together."""

        def serve(method, url, json=None, headers=None, raise_for_status=False):
            path = URL(url).path
            if path == AUTH_PATH:
                body = LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS
            elif path == LOGIN_PATH:
                body = login_success()
            else:
                body = TOKEN_ERROR
            return DelayedResponse(
                url=url, method=method, status=200, response=orjson.dumps(body)
            )

        self.session.request.side_effect = serve

        async def call_all():
            return await asyncio.gather(
                *(
                    self.manager.async_call_api(DEVICE_PATH, 'post', device_body())
                    for _ in range(3)
                ),
                return_exceptions=True,
            )

        results = self.run_in_loop(call_all)

        assert all(isinstance(r, VeSyncTokenError) for r in results)
        assert self.paths().count(LOGIN_PATH) == 1
        assert len(self.problems()) == 1
        assert 'new token' in self.problems()[0]

    def test_rejected_retry_after_explicit_login_is_logged(self):
        """A rejected retry with the token from login() gets its own line.

        The request was built before login(), so it retries with the new token
        without another re-login.
        """
        self.respond(
            TOKEN_ERROR,
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success(),
            TOKEN_ERROR,  # retry rejected: logged
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,  # explicit login()
            login_success('tk_login'),
            TOKEN_ERROR,  # stale request
            TOKEN_ERROR,  # retry with tk_login rejected: logged again
        )

        def call():
            return self.manager.async_call_api(DEVICE_PATH, 'post', device_body())

        with pytest.raises(VeSyncTokenError):
            self.run_in_loop(call)
        assert self.run_in_loop(self.manager.login) is True
        with pytest.raises(VeSyncTokenError):
            self.run_in_loop(call)

        assert self.requests[-1]['json']['token'] == 'tk_login'
        assert self.paths().count(LOGIN_PATH) == 2
        assert len(self.problems()) == 2

    def test_relogins_are_capped_per_window(self):
        """After the cap, calls raise without logging in, until the window passes.

        Reaching the cap is logged once, however many calls it fails.
        """
        rejected_relogin = [
            TOKEN_ERROR,
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success(),
            TOKEN_ERROR,
        ]
        self.respond(
            *rejected_relogin * MAX_API_REAUTH_RETRIES,
            TOKEN_ERROR,  # cap reached: no login
            TOKEN_ERROR,  # still capped: no login, no second log line
            TOKEN_ERROR,  # window passed: login is allowed again
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success('final_tk'),
            SUCCESS,
        )
        now = 1000.0

        def call():
            body = device_body(self.manager.auth.token)
            return self.manager.async_call_api(DEVICE_PATH, 'post', body)

        with patch('pyvesync.vesync.monotonic', side_effect=lambda: now):
            for _ in range(MAX_API_REAUTH_RETRIES + 2):
                with pytest.raises(VeSyncTokenError):
                    self.run_in_loop(call)
            assert self.paths().count(LOGIN_PATH) == MAX_API_REAUTH_RETRIES
            assert self.caplog.text.count('Re-login limit reached') == 1

            now += REAUTH_WINDOW_SECONDS + 1
            resp, _ = self.run_in_loop(call)

        assert resp == SUCCESS
        assert self.paths().count(LOGIN_PATH) == MAX_API_REAUTH_RETRIES + 1

    @pytest.mark.parametrize(
        'issued_token', [NEW_TOKEN, OLD_TOKEN], ids=['new token', 'same token']
    )
    def test_concurrent_rejections_share_one_login(self, issued_token):
        """Requests rejected at the same time cause a single login.

        The waiting requests retry even if the login returns the token they were
        rejected with.
        """
        logged_in = False

        def serve(method, url, json=None, headers=None, raise_for_status=False):
            nonlocal logged_in
            path = URL(url).path
            if path == AUTH_PATH:
                body = LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS
            elif path == LOGIN_PATH:
                logged_in = True
                body = login_success(issued_token)
            elif logged_in and json['token'] == issued_token:
                body = SUCCESS
            else:
                body = TOKEN_ERROR
            return DelayedResponse(
                url=url, method=method, status=200, response=orjson.dumps(body)
            )

        self.session.request.side_effect = serve

        async def call_all():
            return await asyncio.gather(*(
                self.manager.async_call_api(DEVICE_PATH, 'post', device_body())
                for _ in range(5)
            ))

        results = self.run_in_loop(call_all)

        assert [resp for resp, _ in results] == [SUCCESS] * 5
        assert self.paths().count(LOGIN_PATH) == 1
        assert self.manager.enabled is True

    def test_concurrent_rejections_share_one_failed_login(self):
        """If the shared login fails, the waiting requests don't try their own.

        Every request raises VeSyncTokenError; the one that ran the login has
        the login error as its cause. The failure is logged once.
        """
        self.caplog.set_level(logging.INFO, logger='pyvesync')

        def serve(method, url, json=None, headers=None, raise_for_status=False):
            # Every token is rejected, and the auth step returns no response.
            body = None if URL(url).path == AUTH_PATH else TOKEN_ERROR
            return DelayedResponse(
                url=url,
                method=method,
                status=200,
                response=b'' if body is None else orjson.dumps(body),
            )

        self.session.request.side_effect = serve

        async def call_all():
            return await asyncio.gather(
                *(
                    self.manager.async_call_api(DEVICE_PATH, 'post', device_body())
                    for _ in range(5)
                ),
                return_exceptions=True,
            )

        results = self.run_in_loop(call_all)

        assert self.paths().count(AUTH_PATH) == 1
        assert all(isinstance(r, VeSyncTokenError) for r in results)
        causes = [r.__cause__ for r in results if r.__cause__ is not None]
        assert len(causes) == 1
        assert isinstance(causes[0], VeSyncAPIResponseError)
        assert len(self.relogin_failures()) == 1
        assert self.problems() == []

    @pytest.mark.parametrize(
        'code', [-11201000, -11202000], ids=['wrong password', 'unknown account']
    )
    def test_invalid_credentials_stop_relogin_until_login(self, code):
        """A rejected username or password stops automatic re-login.

        Later rejected calls raise without logging in, until an explicit
        login() succeeds.
        """
        self.respond(
            TOKEN_ERROR,
            call_json.response_body(code, 'Invalid credentials'),
            TOKEN_ERROR,  # stopped: no login
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,  # explicit login()
            login_success(),
            TOKEN_ERROR,  # re-login works again
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success('tk_after'),
            SUCCESS,
        )

        def call():
            body = device_body(self.manager.token)
            return self.manager.async_call_api(DEVICE_PATH, 'post', body)

        for _ in range(2):
            with pytest.raises(VeSyncInvalidCredentialsError):
                self.run_in_loop(call)
        assert self.paths().count(AUTH_PATH) == 1
        assert self.manager.enabled is False

        assert self.run_in_loop(self.manager.login) is True
        resp, _ = self.run_in_loop(call)

        assert resp == SUCCESS
        assert self.paths().count(AUTH_PATH) == 3
        assert self.manager.enabled is True

    def test_login_and_relogin_do_not_overlap(self):
        """A request rejected during login() retries with its token.

        Without that, the re-login could finish after login() and stop
        re-login, or disable the manager, although login() succeeded.
        """
        auth_requests = 0

        def serve(method, url, json=None, headers=None, raise_for_status=False):
            nonlocal auth_requests
            path = URL(url).path
            if path == AUTH_PATH:
                auth_requests += 1
                body = (
                    LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS
                    if auth_requests == 1
                    else call_json.response_body(-11201000, 'Invalid credentials')
                )
            elif path == LOGIN_PATH:
                body = login_success()
            else:
                body = SUCCESS if json['token'] == NEW_TOKEN else TOKEN_ERROR
            return DelayedResponse(
                url=url, method=method, status=200, response=orjson.dumps(body)
            )

        self.session.request.side_effect = serve

        async def call_and_login():
            return await asyncio.gather(
                self.manager.async_call_api(DEVICE_PATH, 'post', device_body()),
                self.manager.login(),
            )

        (resp, _), logged_in = self.run_in_loop(call_and_login)

        assert logged_in is True
        assert resp == SUCCESS
        assert auth_requests == 1
        assert self.manager.enabled is True
        assert self.manager.token == NEW_TOKEN

    def test_failed_relogin_for_other_reasons_is_retried(self):
        """A server error during re-login doesn't stop the next call's re-login.

        The next request is built from the manager's token, as a device does,
        so the old token must still be there after the failed login.
        """
        self.respond(
            TOKEN_ERROR,
            call_json.response_body(-11102000, 'Server error'),
            TOKEN_ERROR,
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            login_success(),
            SUCCESS,
        )

        def call():
            body = device_body(self.manager.token)
            return self.manager.async_call_api(DEVICE_PATH, 'post', body)

        with pytest.raises(VeSyncTokenError) as excinfo:
            self.run_in_loop(call)
        assert isinstance(excinfo.value.__cause__, VeSyncServerError)
        assert self.manager.enabled is True
        resp, _ = self.run_in_loop(call)

        assert resp == SUCCESS
        assert self.paths().count(AUTH_PATH) == 2
        assert self.manager.enabled is True

    @pytest.mark.parametrize(
        ('code', 'raises'),
        [(-11201000, True), (-11102000, False)],
        ids=['wrong password', 'server error'],
    )
    def test_update_all_devices_raises_only_for_rejected_credentials(
        self, code, raises
    ):
        """Rejected credentials reach the caller of update_all_devices().

        Other device errors are swallowed, as before. Two devices are rejected
        at once and share one login, which is logged in a single line.
        """
        self.caplog.set_level(logging.INFO, logger='pyvesync')
        for model in ('Core300S', 'Core400S'):
            device_config = call_json.DeviceList.device_list_item(
                call_json.ALL_DEVICE_MAP_DICT[model]
            )
            self.manager.devices.add_device_from_model(
                ResponseDeviceDetailsModel.from_dict(device_config), self.manager
            )

        def serve(method, url, json=None, headers=None, raise_for_status=False):
            if URL(url).path == AUTH_PATH:
                body = call_json.response_body(code, 'Login failed')
            else:
                body = TOKEN_ERROR
            return DelayedResponse(
                url=url, method=method, status=200, response=orjson.dumps(body)
            )

        self.session.request.side_effect = serve

        if raises:
            with pytest.raises(VeSyncInvalidCredentialsError):
                self.run_in_loop(self.manager.update_all_devices)
        else:
            self.run_in_loop(self.manager.update_all_devices)
        assert self.paths().count(AUTH_PATH) == 1
        if raises:
            assert len(self.problems()) == 1
            assert self.problems()[0].startswith('Username or password rejected')
        else:
            # A failed re-login is INFO; only the final failures are errors.
            assert len(self.relogin_failures()) == 1
            assert self.problems() == []

    def test_credentials_code_in_device_response_is_not_raised(self):
        """An auth code in a device response doesn't stop re-login or raise.

        Only a rejected re-login reaches the caller of update_all_devices(), so
        an application doesn't ask for new credentials because of one device.
        """
        device_config = call_json.DeviceList.device_list_item(
            call_json.ALL_DEVICE_MAP_DICT['Core300S']
        )
        self.manager.devices.add_device_from_model(
            ResponseDeviceDetailsModel.from_dict(device_config), self.manager
        )
        self.respond(call_json.response_body(-11201000, 'Invalid credentials'))

        self.run_in_loop(self.manager.update_all_devices)

        assert self.paths() == [DEVICE_PATH]
        assert self.manager.enabled is True
        assert len(self.problems()) == 1
        assert self.problems()[0].startswith('Error updating device')

    def test_update_raises_after_relogin_stopped(self):
        """update() raises instead of returning while re-login is stopped."""
        self.respond(
            TOKEN_ERROR,
            call_json.response_body(-11201000, 'Invalid credentials'),
        )
        with pytest.raises(VeSyncInvalidCredentialsError):
            self.run_in_loop(
                self.manager.async_call_api, DEVICE_PATH, 'post', device_body()
            )
        sent = len(self.requests)

        logged = len(self.problems())
        with pytest.raises(VeSyncInvalidCredentialsError, match='login\\(\\)'):
            self.run_in_loop(self.manager.update)
        assert len(self.requests) == sent
        assert len(self.problems()) == logged == 1

    def test_relogin_across_regions_retries_on_the_new_host(self):
        """If the login moves the account to EU, the retry goes to the EU host."""
        self.respond(
            TOKEN_ERROR,
            LOGIN_RESPONSES.GET_TOKEN_RESPONSE_SUCCESS,
            cross_region(),
            login_success(),
            SUCCESS,
        )

        resp, _ = self.run_in_loop(
            self.manager.async_call_api, DEVICE_PATH, 'post', device_body()
        )

        assert resp == SUCCESS
        assert [(r['host'], r['path']) for r in self.requests] == [
            (US_HOST, DEVICE_PATH),
            (US_HOST, AUTH_PATH),
            (US_HOST, LOGIN_PATH),
            (EU_HOST, LOGIN_PATH),
            (EU_HOST, DEVICE_PATH),
        ]
        assert self.requests[4]['json']['token'] == NEW_TOKEN
        assert self.manager.auth.current_region == 'EU'
