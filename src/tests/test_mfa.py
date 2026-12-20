"""Tests for the account service authenticator-code flow."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from pyvesync import VeSync
from pyvesync.const import API_BASE_URL_EU, API_BASE_URL_US
from pyvesync.mfa import (
    MFAError,
    MFAInvalidCodeError,
    MFASession,
    async_login_with_otp,
    _AccountHostUnavailableError,
)
from pyvesync.utils.errors import VeSyncMFARequiredError
from pyvesync.utils.logs import LibraryLogger


def test_login_signals_second_factor() -> None:
    """The normal login exposes the MFA challenge as a typed error."""

    async def run() -> None:
        async with VeSync(
            'test@example.invalid', 'example', 'US', session=object()
        ) as manager:
            with patch.object(
                VeSync,
                'async_call_api',
                new_callable=AsyncMock,
                return_value=({'code': -11257129, 'result': {}}, 200),
            ):
                with pytest.raises(VeSyncMFARequiredError):
                    await manager.login()
                assert not manager.enabled

    asyncio.run(run())


def test_account_flow_submits_otp_and_installs_session() -> None:
    """Use the captured challenge and submit the code to its account endpoint."""

    async def run() -> None:
        expected = MFASession('session-example', 'account-example', 'US', 'US')
        challenge = {
            'code': -11257129,
            'result': {'bizToken': 'challenge-example', 'accountID': 'account-example'},
        }
        verified = {'code': 0, 'result': {'authorizeCode': 'authorization-example'}}
        with (
            patch(
                'pyvesync.mfa._post_json',
                new_callable=AsyncMock,
                side_effect=[(200, challenge), (200, verified)],
            ) as post,
            patch(
                'pyvesync.mfa._exchange_authorize_code',
                new_callable=AsyncMock,
                return_value=expected,
            ) as exchange,
        ):
            result = await async_login_with_otp(
                object(),
                username='test@example.invalid',
                password='example',
                otp_code='123456',
                country_code='US',
                time_zone='UTC',
            )
        assert result == expected
        assert post.await_count == 2
        assert post.await_args.kwargs['body']['data'] == {
            'mfaMethod': 'otp',
            'bizToken': 'challenge-example',
            'otpCode': '123456',
        }
        assert exchange.await_args.kwargs['authorize_code'] == 'authorization-example'
        async with VeSync(
            'test@example.invalid', 'example', 'US', session=object()
        ) as manager:
            with patch(
                'pyvesync.auth.async_login_with_otp',
                new_callable=AsyncMock,
                return_value=expected,
            ):
                assert await manager.login_with_otp('123456')
            assert manager.enabled
            assert manager.token == 'session-example'
            assert manager.account_id == 'account-example'

    asyncio.run(run())


def test_rejected_otp_does_not_replace_credentials() -> None:
    """A failed MFA attempt keeps the current session intact."""

    async def run() -> None:
        async with VeSync(
            'test@example.invalid', 'example', 'US', session=object()
        ) as manager:
            manager.set_credentials('old-session', 'old-account', 'US', 'US')
            with patch(
                'pyvesync.auth.async_login_with_otp',
                new_callable=AsyncMock,
                side_effect=MFAInvalidCodeError('rejected'),
            ):
                with pytest.raises(MFAInvalidCodeError):
                    await manager.login_with_otp('000000')
            assert manager.token == 'old-session'
            assert manager.account_id == 'old-account'

    asyncio.run(run())


def test_challenge_values_are_redacted() -> None:
    """Debug redaction includes the MFA fields."""
    data = '{"bizToken": "challenge-example", "otpCode": "123456"}'
    with patch.object(LibraryLogger, 'shouldredact', True):
        result = LibraryLogger.redactor(data)
    assert 'challenge-example' not in result
    assert '123456' not in result


@pytest.mark.parametrize(
    ('country', 'region', 'app_host'),
    [
        ('HU', 'EU', API_BASE_URL_EU),
        ('DE', 'EU', API_BASE_URL_EU),
        ('US', 'US', API_BASE_URL_US),
        ('JP', 'US', API_BASE_URL_US),
    ],
)
def test_full_http_flow_with_captured_response_shapes(country, region, app_host) -> None:
    """Exercise all three HTTP exchanges without a live account."""

    class Response:
        status = 200

        def __init__(self, body):
            self.body = body

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def json(self, **_kwargs):
            return self.body

    class Session:
        def __init__(self):
            self.calls = []
            self.responses = iter(
                [
                    {
                        'code': -11257129,
                        'result': {
                            'bizToken': 'challenge-example',
                            'accountID': 'account-example',
                        },
                    },
                    {'code': 0, 'result': {'authorizeCode': 'authorization-example'}},
                    {
                        'code': 0,
                        'result': {
                            'token': 'session-example',
                            'accountID': 'account-example',
                            'countryCode': country,
                            'currentRegion': region,
                        },
                    },
                ]
            )

        def post(self, url, **kwargs):
            self.calls.append((url, kwargs['json']))
            return Response(next(self.responses))

    async def run():
        session = Session()
        result = await async_login_with_otp(
            session,
            username='test@example.invalid',
            password='example',
            otp_code='123456',
            country_code=country,
            time_zone='UTC',
        )
        assert result == MFASession('session-example', 'account-example', country, region)
        assert session.calls[0][0].endswith('/authByPWDOrOTM')
        assert session.calls[1][0].endswith('/authBy2fa')
        first, second, exchange = [body for _, body in session.calls]
        auth_host = (
            app_host if country in ('HU', 'JP') else 'https://accountapi.vesync.com'
        )
        assert [url for url, _ in session.calls] == [
            auth_host + '/globalPlatform/api/accountAuth/v1/authByPWDOrOTM',
            auth_host + '/globalPlatform/api/accountAuth/v1/authBy2fa',
            app_host + '/user/api/accountManage/v1/loginByAuthorizeCode4Vesync',
        ]
        otp = {'mfaMethod': 'otp', 'bizToken': 'challenge-example', 'otpCode': '123456'}
        if country in ('HU', 'JP'):
            assert first['method'] == 'authByPWDOrOTM'
            assert first['password'] != 'example'
            assert second == {
                **{
                    k: v
                    for k, v in first.items()
                    if k not in ('email', 'password', 'authProtocolType')
                },
                'method': 'authBy2fa',
                **otp,
            }
            assert first['terminalId'] == exchange['terminalId']
        else:
            assert first['context']['method'] == 'authByPWDOrOTM'
            assert second['context']['method'] == 'authBy2fa'
            assert (
                first['context']['terminalId']
                == second['context']['terminalId']
                == exchange['terminalId']
            )
            assert second['data'] == otp
        if country == 'HU':
            for body in (first, second, exchange):
                assert body['userCountryCode'] == 'HU'
                assert body['timeZone'] == 'UTC'
        assert exchange['userCountryCode'] == country
        assert session.calls[2][0].endswith('/loginByAuthorizeCode4Vesync')
        assert session.calls[2][1]['authorizeCode'] == 'authorization-example'

    asyncio.run(run())


def test_invalid_code_is_not_retried_on_another_host() -> None:
    """A rejected code must not trigger extra login attempts."""

    async def run() -> None:
        challenge = {
            'code': -11257129,
            'result': {'bizToken': 'challenge-example', 'accountID': 'account-example'},
        }
        rejected = {'code': 1, 'msg': 'invalid code'}
        with patch(
            'pyvesync.mfa._post_json',
            new_callable=AsyncMock,
            side_effect=[(200, challenge), (200, rejected)],
        ) as post:
            with pytest.raises(MFAInvalidCodeError):
                await async_login_with_otp(
                    object(),
                    username='test@example.invalid',
                    password='example',
                    otp_code='000000',
                    country_code='HU',
                    time_zone='UTC',
                )
        assert post.await_count == 2

    asyncio.run(run())


def test_expired_session_signals_mfa_once_until_code_entered() -> None:
    """Stop automatic retries and propagate the interactive challenge."""

    async def run() -> None:
        async with VeSync(
            'test@example.invalid', 'example', 'US', session=object()
        ) as manager:
            manager.set_credentials('old-session', 'old-account', 'US', 'US')
            with patch(
                'pyvesync.auth.VeSyncAuth.reauthenticate',
                new_callable=AsyncMock,
                side_effect=VeSyncMFARequiredError('Authenticator code required'),
            ) as reauth:
                with pytest.raises(VeSyncMFARequiredError):
                    await manager._reauthenticate('old-session')
                with pytest.raises(VeSyncMFARequiredError):
                    await manager._reauthenticate('old-session')
                assert reauth.await_count == 1
                assert not manager.enabled

            new_session = MFASession('new-session', 'old-account', 'US', 'US')
            with patch(
                'pyvesync.auth.async_login_with_otp',
                new_callable=AsyncMock,
                return_value=new_session,
            ):
                await manager.login_with_otp('123456')
            manager._raise_if_reauth_stopped()
            assert manager.enabled
            assert manager.token == 'new-session'

    asyncio.run(run())


def test_device_update_propagates_mfa_challenge() -> None:
    """Device task failures surface an MFA challenge to the coordinator."""

    async def run() -> None:
        async with VeSync(
            'test@example.invalid', 'example', 'US', session=object()
        ) as manager:

            async def fail() -> None:
                manager._mfa_required = True
                raise VeSyncMFARequiredError('Authenticator code required')

            device = type('Device', (), {'update': staticmethod(fail)})()
            manager._device_container = [device]
            with pytest.raises(VeSyncMFARequiredError):
                await manager.update_all_devices()

    asyncio.run(run())


def test_session_exchange_failure_does_not_resubmit_code() -> None:
    """An exchange failure cannot cause reuse of a one-time code."""

    async def run() -> None:
        challenge = {
            'code': -11257129,
            'result': {'bizToken': 'challenge-example', 'accountID': 'account-example'},
        }
        verified = {'code': 0, 'result': {'authorizeCode': 'authorization-example'}}
        with (
            patch(
                'pyvesync.mfa._post_json',
                new_callable=AsyncMock,
                side_effect=[(200, challenge), (200, verified)],
            ) as post,
            patch(
                'pyvesync.mfa._exchange_authorize_code',
                new_callable=AsyncMock,
                side_effect=MFAError('Exchange failed'),
            ),
        ):
            with pytest.raises(MFAError):
                await async_login_with_otp(
                    object(),
                    username='test@example.invalid',
                    password='example',
                    otp_code='123456',
                    country_code='HU',
                    time_zone='UTC',
                )
        assert post.await_count == 2

    asyncio.run(run())


def test_account_host_failure_before_code_uses_eu_fallback() -> None:
    """Retry an unreachable account host only before submitting a code."""

    async def run() -> None:
        expected = MFASession('session-example', 'account-example', 'DE', 'EU')
        challenge = {
            'code': -11257129,
            'result': {'bizToken': 'challenge-example', 'accountID': 'account-example'},
        }
        verified = {'code': 0, 'result': {'authorizeCode': 'authorization-example'}}
        with (
            patch(
                'pyvesync.mfa._post_json',
                new_callable=AsyncMock,
                side_effect=[
                    _AccountHostUnavailableError('network failure'),
                    (200, challenge),
                    (200, verified),
                ],
            ) as post,
            patch(
                'pyvesync.mfa._exchange_authorize_code',
                new_callable=AsyncMock,
                return_value=expected,
            ),
        ):
            result = await async_login_with_otp(
                object(),
                username='test@example.invalid',
                password='example',
                otp_code='123456',
                country_code='DE',
                time_zone='UTC',
            )
        assert result == expected
        assert post.await_count == 3
        assert post.await_args_list[1].kwargs['base_url'].endswith('.eu')

    asyncio.run(run())


@pytest.mark.parametrize('country', ['JP', 'HU', 'US'])
def test_normal_login_mfa_and_device_discovery_together(country: str) -> None:
    """Exercise the public manager API from the challenge through discovery."""
    import call_json

    class Response:
        status = 200

        def __init__(self, body):
            self.body = body

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def json(self, **_kwargs):
            return self.body

    class Session:
        def __init__(self):
            self.responses = iter(
                [
                    {
                        'code': -11257129,
                        'result': {
                            'bizToken': 'challenge-example',
                            'accountID': 'account-example',
                        },
                    },
                    {'code': 0, 'result': {'authorizeCode': 'authorization-example'}},
                    {
                        'code': 0,
                        'result': {
                            'token': 'session-example',
                            'accountID': 'account-example',
                            'countryCode': country,
                            'currentRegion': 'EU' if country == 'HU' else 'US',
                        },
                    },
                ]
            )

        def post(self, _url, **_kwargs):
            return Response(next(self.responses))

    async def run() -> None:
        challenge = {'code': -11257129, 'result': {}}
        devices = call_json.DeviceList.device_list_response('Core300S')
        async with VeSync(
            'test@example.invalid', 'example', country, session=Session()
        ) as manager:
            with patch.object(
                VeSync,
                'async_call_api',
                new_callable=AsyncMock,
                side_effect=[(challenge, 200), (devices, 200)],
            ) as api:
                with pytest.raises(VeSyncMFARequiredError):
                    await manager.login()
                assert await manager.login_with_otp('123456')
                assert manager.country_code == country
                assert manager.current_region == ('EU' if country == 'HU' else 'US')
                assert await manager.get_devices()
                assert len(manager.devices.air_purifiers) == 1
                assert api.await_args.kwargs['json_object']['token'] == 'session-example'

    asyncio.run(run())


@pytest.mark.parametrize('country', ['JP', 'HU'])
@pytest.mark.parametrize(
    ('failure', 'expected'),
    [
        (
            {'code': -11231129, 'msg': 'the verification code does not match'},
            MFAInvalidCodeError,
        ),
        ({'code': -11265129, 'msg': 'login temporary auth code expired'}, MFAError),
    ],
)
def test_verification_and_exchange_errors(country, failure, expected):
    """Report the failing stage without replaying a code."""

    async def run():
        responses = [
            (200, {'code': -11257129, 'result': {'bizToken': 'challenge-example'}})
        ]
        if expected is MFAError:
            responses.append(
                (200, {'code': 0, 'result': {'authorizeCode': 'authorization-example'}})
            )
        responses.append((200, failure))
        with patch('pyvesync.mfa._post_json', side_effect=responses) as post:
            async with VeSync(
                'test@example.invalid', 'example', country, session=object()
            ) as manager:
                with pytest.raises(MFAError) as error:
                    await manager.login_with_otp('012345')
                assert type(error.value) is expected
                assert not manager.enabled
                assert post.await_count == len(responses)
                assert (
                    sum(
                        call.kwargs['endpoint'].endswith('/authBy2fa')
                        for call in post.await_args_list
                    )
                    == 1
                )

    asyncio.run(run())
