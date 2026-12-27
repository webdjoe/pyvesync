"""VeSync Authentication Module."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING

import orjson
from mashumaro.exceptions import InvalidFieldValue, MissingField, UnserializableDataError

from pyvesync.const import (
    ACCOUNT_AUTH_PATH,
    ACCOUNT_DATA_MANAGE_PATH,
    AUTH_METHOD_CREDENTIALS,
    DEFAULT_REGION,
    NON_EU_COUNTRY_CODES,
    REGION_API_MAP,
    TERMINAL_ID,
    DeviceTrustStatus,
    TwoFactorAuthMethod,
)
from pyvesync.models.base_models import ResponseCodeModel
from pyvesync.models.vesync_models import (
    RequestAuthBy2faModel,
    RequestGetTokenModel,
    RequestLoginTokenModel,
    RequestSendVerifyEmailCodeModel,
    RequestTrustDeviceModel,
    RespGetTokenResultModel,
    RespLoginTokenResultModel,
    ResponseLoginModel,
    ResponseSendVerifyEmailCodeModel,
)
from pyvesync.utils.errors import (
    ErrorCodes,
    ErrorTypes,
    TwoFactorChallenge,
    VeSyncAPIResponseError,
    VeSyncAPIStatusCodeError,
    VeSyncInvalidCredentialsError,
    VeSyncLoginError,
    VeSyncRateLimitError,
    VeSyncServerError,
    VeSyncTwoFactorError,
    VeSyncTwoFactorRequiredError,
)
from pyvesync.utils.helpers import Helpers
from pyvesync.utils.logs import LibraryLogger

if TYPE_CHECKING:
    from pyvesync.vesync import VeSync

logger = logging.getLogger(__name__)


def _require_login_field(value: str | None, name: str) -> str:
    """Require a nonempty field at the login step that needs it."""
    if not value or not value.strip():
        msg = f'Missing {name} in login response'
        raise VeSyncAPIResponseError(msg)
    return value


def _parse_login_result(data: dict) -> RespLoginTokenResultModel:
    """Parse the token exchange result for a successful login or a redirect."""
    try:
        response = ResponseLoginModel.from_dict(data)
    except (MissingField, UnserializableDataError, InvalidFieldValue) as exc:
        logger.debug('Error parsing login response: %s', type(exc).__name__)
        raise VeSyncAPIResponseError('Error parsing login response') from exc

    if not isinstance(response.result, RespLoginTokenResultModel):
        raise VeSyncAPIResponseError('Invalid login response format')
    return response.result


class VeSyncAuth:
    """VeSync Authentication Manager.

    Handles login, token management, and persistent storage of authentication
    credentials for VeSync API access.

    Args:
        manager: VeSync manager instance for API calls
        username: VeSync account username (email)
        password: VeSync account password
        country_code: Country code in ISO 3166 Alpha-2 format

    Note:
        `login()` uses the username and password. A token can instead be set with
        `set_credentials()` or loaded with `load_credentials_from_file()`. After
        credentials are loaded from a file, an automatic re-login saves the new
        token back to that file. When loading credentials, the current working
        directory and home directory are checked for the token file if no path is
        provided. When saving credentials, if no path is provided, they are saved
        to the file they were loaded from, or `.vesync_auth` in the current
        working directory.
    """

    __slots__ = (
        '_account_id',
        '_auth_generation',
        '_country_code',
        '_current_region',
        '_new_backup_code',
        '_password',
        '_pending_2fa',
        '_token',
        '_token_file_path',
        '_username',
        'manager',
    )

    def __init__(
        self,
        manager: VeSync,
        username: str,
        password: str,
        country_code: str = DEFAULT_REGION,
    ) -> None:
        """Initialize VeSync Authentication Manager."""
        self.manager = manager
        self._username = username
        self._password = password
        self._token: str | None = None
        self._account_id: str | None = None
        self._auth_generation = 0
        self._pending_2fa: TwoFactorChallenge | None = None
        self._new_backup_code: str | None = None
        self._country_code = country_code.upper()
        self._current_region = self._country_code_to_region()
        self._token_file_path: Path | None = None

    def _country_code_to_region(self) -> str:
        """Convert country code to region string for API use."""
        if self._country_code in NON_EU_COUNTRY_CODES:
            return 'US'
        return 'EU'

    @property
    def pending_2fa(self) -> TwoFactorChallenge | None:
        """Return the current challenge, if login needs a second factor."""
        return self._pending_2fa

    @property
    def new_backup_code(self) -> str | None:
        """Return the replacement backup code issued during this login, if any."""
        return self._new_backup_code

    @property
    def credentials_saved(self) -> bool:
        """Return whether credentials have been saved to file."""
        return self._token_file_path is not None and self._token_file_path.exists()

    @property
    def token(self) -> str:
        """Return VeSync API token."""
        if self._token is None:
            raise AttributeError(
                'Token not set, run VeSync.login or VeSync.set_token method'
            )
        return self._token

    @property
    def account_id(self) -> str:
        """Return VeSync account ID."""
        if self._account_id is None:
            raise AttributeError(
                'Account ID not set, run VeSync.login or VeSync.set_token method'
            )
        return self._account_id

    @property
    def country_code(self) -> str:
        """Return country code."""
        return self._country_code

    @country_code.setter
    def country_code(self, value: str) -> None:
        """Set country code."""
        self._country_code = value.upper()

    @property
    def current_region(self) -> str:
        """Return current region."""
        return self._current_region

    @property
    def is_authenticated(self) -> bool:
        """Check if user is authenticated."""
        return self._token is not None and self._account_id is not None

    def _reset_login_state(self, *, clear_backup_code: bool = True) -> None:
        """Invalidate earlier login attempts and discard their challenge."""
        self._auth_generation += 1
        self._pending_2fa = None
        if clear_backup_code:
            self._new_backup_code = None

    def _ensure_auth_generation(self, generation: int) -> None:
        """Abort an in-flight login if credentials were replaced or cleared."""
        if self._auth_generation != generation:
            msg = 'Authentication credentials changed while login was in progress'
            raise VeSyncLoginError(msg)

    def _sync_manager(self, *, authenticated: bool) -> None:
        """Synchronize the manager's login state after credential changes."""
        # pylint: disable=protected-access
        if authenticated:
            self.manager._sync_authenticated()  # noqa: SLF001
        else:
            self.manager._clear_authenticated()  # noqa: SLF001

    def set_credentials(
        self,
        token: str,
        account_id: str,
        country_code: str,
        region: str,
    ) -> None:
        """Set authentication credentials and mark the manager as logged in.

        Args:
            token: Authentication token
            account_id: Account ID
            country_code: Country code in ISO 3166 Alpha-2 format
            region: Current region code, `US` or `EU` (case-sensitive). It
                selects the API URL, so any other value raises KeyError when a
                request is sent.
        """
        self._token = token
        self._account_id = account_id
        self._country_code = country_code.upper()
        self._current_region = region
        self._reset_login_state()
        self._sync_manager(authenticated=True)

    async def reauthenticate(self) -> bool:
        """Re-authenticate using stored username and password.

        The current credentials stay in place while the login runs, and also if
        it fails, so requests can still be built and the login tried again. They
        are replaced when the login succeeds.

        Returns:
            True if re-authentication successful. A failed login raises instead.

        Raises:
            VeSyncInvalidCredentialsError: If the username or password is rejected
            VeSyncTwoFactorRequiredError: If login needs a verification code
            VeSyncLoginError: If login fails for another reason
            VeSyncAPIResponseError: If API response is invalid
            VeSyncServerError: If server returns an error
        """
        # pylint: disable=protected-access
        async with self.manager._reauth_lock:  # noqa: SLF001
            return await self.manager._run_login_unlocked(  # noqa: SLF001
                reauthenticate=True
            )

    async def _reauthenticate_unlocked(self) -> bool:
        """Run re-authentication while the caller holds `manager._reauth_lock`."""
        had_saved_credentials = self.credentials_saved
        success = await self._login_unlocked(clear_backup_code=False)
        # Before saving, so a login cancelled during the save stays usable.
        self._sync_manager(authenticated=True)
        if had_saved_credentials:
            await self._save_renewed_credentials()
        logger.debug(
            'Re-authentication successful for user: %s',
            LibraryLogger.redact_value(self._username),
        )
        return success

    async def load_credentials_from_file(
        self, file_path: str | Path | None = None
    ) -> bool:
        """Load credentials from token file if path is set.

        If no path is provided, it will try to load from the current working directory and
        then the user's home directory.
        """
        locations = [Path.cwd() / '.vesync_auth', Path.home() / '.vesync_auth']
        file_path_object: Path | None = None
        if file_path is None:
            for location in locations:
                if location.exists():
                    file_path_object = location
                    break
        else:
            file_path_object = Path(file_path)
        if not file_path_object or not file_path_object.exists():
            logger.debug('Credentials file not found: %s', file_path_object)
            return False
        self._token_file_path = file_path_object
        try:
            data = await asyncio.to_thread(file_path_object.read_text, encoding='utf-8')
            data = orjson.loads(data)
            self._token = data['token']
            self._account_id = data['account_id']
            self._country_code = data['country_code'].upper()
            self._current_region = data['current_region'].upper()
            logger.debug('Credentials loaded from file: %s', file_path_object)
        except (orjson.JSONDecodeError, KeyError) as exc:
            logger.warning('Failed to load credentials from file: %s', exc)
            return False
        if self._token is None or self._account_id is None:
            logger.debug('Incomplete credentials in token file')
            self.manager.enabled = False
            return False
        self._reset_login_state()
        self._sync_manager(authenticated=True)
        return True

    def output_credentials_dict(self) -> dict[str, str] | None:
        """Output current credentials as a dictionary."""
        if self._token is None or self._account_id is None:
            logger.debug('No credentials to output, not authenticated')
            return None
        return {
            'token': self._token,
            'account_id': self._account_id,
            'country_code': self._country_code,
            'current_region': self._current_region,
        }

    def output_credentials_json(self) -> str | None:
        """Output current authentication credentials as a JSON string."""
        if not self.is_authenticated:
            logger.debug('No credentials to output, not authenticated')
            return None
        credentials = self.output_credentials_dict()
        if credentials is None:
            return None
        try:
            return orjson.dumps(credentials).decode('utf-8')
        except orjson.JSONEncodeError as exc:
            logger.warning('Failed to serialize credentials: %s', exc)
            return None

    async def save_credentials_to_file(self, file_path: str | Path | None = None) -> None:
        """Save authentication credentials to file.

        Args:
            file_path (str | Path | None): The file to save to. If None, the
                credentials are saved to the file they were loaded from, or to
                `.vesync_auth` in the current working directory.
        """
        if file_path is not None:
            file_path_object = Path(file_path)
        elif self._token_file_path is not None:
            file_path_object = self._token_file_path
        else:
            logger.debug('No token file path set, saving to default location')
            file_path_object = Path.cwd() / '.vesync_auth'
        if not self.is_authenticated:
            logger.debug('No credentials to save, not authenticated')
            return
        credentials = {
            'token': self._token,
            'account_id': self._account_id,
            'country_code': self._country_code,
            'current_region': self.current_region,
        }
        try:
            data = orjson.dumps(credentials).decode('utf-8')
            await asyncio.to_thread(file_path_object.write_text, data, encoding='utf-8')
            logger.debug('Credentials saved to file: %s', file_path_object)
        except (orjson.JSONEncodeError, OSError) as exc:
            logger.warning('Failed to save credentials to file: %s', exc)

    async def _save_renewed_credentials(self) -> None:
        """Save a new login to the token file, unless it is cleared meanwhile.

        Raises:
            VeSyncLoginError: If credentials were replaced or cleared during the
                save. If they were cleared, the file is deleted again.
        """
        generation = self._auth_generation
        await self.save_credentials_to_file(self._token_file_path)
        if not self.is_authenticated:
            self._delete_token_file()
        self._ensure_auth_generation(generation)

    def _delete_token_file(self) -> None:
        """Delete the token file if it exists."""
        if self._token_file_path and self._token_file_path.exists():
            try:
                self._token_file_path.unlink()
                logger.debug('Token file deleted: %s', self._token_file_path)
            except OSError as exc:
                logger.warning('Failed to delete token file: %s', exc)

    def clear_credentials(self) -> None:
        """Clear all stored credentials."""
        self._token = None
        self._account_id = None
        self._reset_login_state()
        self._sync_manager(authenticated=False)
        self._delete_token_file()

    async def login(self) -> bool:
        """Log into VeSync server using the username and password.

        Returns:
            True if login successful. A failed login raises instead.

        Raises:
            VeSyncInvalidCredentialsError: If the username or password is rejected
            VeSyncTwoFactorRequiredError: If login needs a verification code
            VeSyncLoginError: If login fails for another reason, or no username
                or password is set
            VeSyncAPIResponseError: If API response is invalid
            VeSyncServerError: If server returns an error
        """
        return await self.manager.login()

    async def _login_unlocked(self, *, clear_backup_code: bool = True) -> bool:
        """Run password login while the caller holds `manager._reauth_lock`."""
        self._reset_login_state(clear_backup_code=clear_backup_code)
        if self._username and self._password:
            generation = self._auth_generation
            try:
                return await self._login_with_credentials()
            except VeSyncInvalidCredentialsError:
                self._ensure_auth_generation(generation)
                raise

        raise VeSyncLoginError(
            'No valid authentication method available. '
            'Provide either username/password or valid token/account_id.'
        )

    async def _login_with_credentials(self) -> bool:
        """Login using username and password.

        Returns:
            True if login successful

        Raises:
            VeSyncLoginError: If login fails
            VeSyncAPIResponseError: If API response is invalid
            VeSyncServerError: If the API returns a server error, an HTTP status
                other than 200 or a rate limit error, or can't be reached
        """
        if not isinstance(self._username, str) or len(self._username) == 0:
            raise VeSyncLoginError('Username must be a non-empty string')

        if not isinstance(self._password, str) or len(self._password) == 0:
            raise VeSyncLoginError('Password must be a non-empty string')

        try:
            request = RequestGetTokenModel(
                email=self._username,
                method=AUTH_METHOD_CREDENTIALS,
                password=self._password,
                userCountryCode=self._country_code,
            )
            auth_code = await self._get_authorization_code(request)
            await self._exchange_authorization_code(auth_code)
            logger.debug(
                'Login successful for user: %s',
                LibraryLogger.redact_value(self._username),
            )
        except (VeSyncLoginError, VeSyncAPIResponseError, VeSyncServerError):
            raise
        except (VeSyncAPIStatusCodeError, VeSyncRateLimitError) as exc:
            # The API refused the request, not the credentials.
            raise VeSyncServerError(str(exc)) from exc
        except Exception as exc:
            msg = f'Unexpected error during login: {exc}'
            raise VeSyncLoginError(msg) from exc
        return True

    def _require_challenge(self) -> TwoFactorChallenge:
        """Return the challenge for this login or reject an out-of-order call."""
        if self._pending_2fa is None:
            raise VeSyncLoginError('No pending two-factor challenge. Call login() first.')
        return self._pending_2fa

    async def send_2fa_email_code(self) -> str | None:
        """Ask VeSync to send a code to the account email.

        Returns:
            The verified email address if VeSync includes it in the response.

        Raises:
            VeSyncLoginError: If no challenge is pending or email is unavailable.
            VeSyncTwoFactorError: If VeSync reports a known 2FA or challenge token error.
            VeSyncAPIResponseError: If the response is malformed.
            VeSyncAPIStatusCodeError: If the HTTP status is not 200.
            VeSyncRateLimitError: If the API rate limit is reached.
            VeSyncTokenError: If the API reports an access token error.
            VeSyncServerError: If the server returns an error.
        """
        return await self.manager.send_2fa_email_code()

    async def _send_2fa_email_code_unlocked(self) -> str | None:
        """Send an email code while the caller holds `manager._reauth_lock`."""
        challenge = self._require_challenge()
        if TwoFactorAuthMethod.EMAIL not in challenge.methods:
            raise VeSyncLoginError('Email verification is unavailable for this login')
        request = RequestSendVerifyEmailCodeModel(
            email=challenge.email,
            bizToken=challenge.biz_token,
            userCountryCode=self._country_code,
        )
        data = await self._call_account_auth(request)
        response = Helpers.model_maker(
            logger, ResponseSendVerifyEmailCodeModel, request.method, data
        )
        if response is None:
            raise VeSyncAPIResponseError('Invalid email verification response')
        return response.result.verifiedEmail if response.result else None

    async def complete_2fa_login(
        self, code: str, method: TwoFactorAuthMethod | str | None = None
    ) -> bool:
        """Verify a second factor and exchange the authorization code for a token.

        Args:
            code: Verification code, including any leading zeros. Spaces
                are removed.
            method: An offered method. Defaults to the first one VeSync returned.

        Returns:
            True if login succeeds.

        Raises:
            VeSyncLoginError: If no challenge is pending, the input is invalid or
                VeSync rejects the token exchange.
            VeSyncTwoFactorError: If VeSync reports a known 2FA or challenge token error.
            VeSyncAPIResponseError: If the response is malformed.
            VeSyncAPIStatusCodeError: If the HTTP status is not 200.
            VeSyncRateLimitError: If the API rate limit is reached.
            VeSyncTokenError: If the API reports an access token error.
            VeSyncServerError: If the server returns an error.
        """
        return await self.manager.complete_2fa_login(code, method)

    async def _complete_2fa_login_unlocked(
        self, code: str, method: TwoFactorAuthMethod | str | None = None
    ) -> bool:
        """Complete 2FA login while the caller holds `manager._reauth_lock`."""
        had_saved_credentials = self.credentials_saved
        challenge = self._require_challenge()
        if not isinstance(code, str) or not (code := code.strip()):
            raise VeSyncLoginError('Verification code must be a non-empty string')
        if method is None:
            method = challenge.methods[0]
        if method not in challenge.methods:
            raise VeSyncLoginError('Verification method unavailable for this login')
        generation = self._auth_generation
        self._new_backup_code = None
        selected = TwoFactorAuthMethod(method)
        # The app only takes digits, but codes can be shown in groups (`123 456`).
        code = ''.join(code.split())
        request = RequestAuthBy2faModel(
            bizToken=challenge.biz_token,
            mfaMethod=selected,
            userCountryCode=self._country_code,
            emailCode=code if selected == TwoFactorAuthMethod.EMAIL else None,
            otpCode=code if selected == TwoFactorAuthMethod.OTP else None,
            backupCode=code if selected == TwoFactorAuthMethod.BACKUP_CODE else None,
        )
        auth_code = await self._get_authorization_code(request)
        try:
            await self._exchange_authorization_code(auth_code)
        except (ValueError, KeyError) as exc:
            self._ensure_auth_generation(generation)
            raise VeSyncAPIResponseError('Invalid login response format') from exc
        # Before saving, so a login cancelled during the save stays usable.
        self._sync_manager(authenticated=True)
        if had_saved_credentials:
            await self._save_renewed_credentials()
        logger.debug(
            'Two-factor login successful for user: %s',
            LibraryLogger.redact_value(self._username),
        )
        return True

    async def set_device_trust(
        self, trusted: bool = True, *, device_id: str | None = None
    ) -> bool:
        """Trust a login device or revoke its trust for this account.

        Args:
            trusted: True to trust the device, False to revoke trust.
            device_id: Login device ID. Defaults to this client's `TERMINAL_ID`.

        Returns:
            True if VeSync accepts the request.

        Raises:
            VeSyncLoginError: If the arguments are invalid or login is required.
            VeSyncInvalidCredentialsError: If re-login rejects the username or password.
            VeSyncTwoFactorRequiredError: If automatic re-login needs a second factor.
            VeSyncTokenError: If re-login fails or VeSync rejects the new token.
            VeSyncAPIResponseError: If VeSync rejects the request or the response
                is malformed.
            VeSyncServerError: If the server returns an error.
        """
        if not isinstance(trusted, bool):
            raise VeSyncLoginError('Trusted flag must be a boolean')
        if device_id is None:
            device_id = TERMINAL_ID
        if not isinstance(device_id, str) or not (device_id := device_id.strip()):
            raise VeSyncLoginError('Device ID must be a non-empty string')
        if not self.is_authenticated or not self._token or not self._account_id:
            raise VeSyncLoginError('Not logged in to VeSync')

        status = DeviceTrustStatus.TRUSTED if trusted else DeviceTrustStatus.UNTRUSTED
        request = RequestTrustDeviceModel(
            token=self._token,
            accountID=self._account_id,
            userCountryCode=self._country_code,
            deviceId=device_id,
            trustStatus=status,
        )
        data, _ = await self.manager.async_call_api(
            ACCOUNT_DATA_MANAGE_PATH + request.method, 'post', json_object=request
        )
        if data is None:
            raise VeSyncAPIResponseError(
                'Error receiving response to trust device request'
            )
        code = data.get('code')
        if isinstance(code, bool) or not isinstance(code, int) or code != 0:
            error_info = ErrorCodes.get_error_info(code, data.get('msg') or None)
            msg = f'Trust device request failed: {error_info.message}'
            raise VeSyncAPIResponseError(msg)
        if Helpers.model_maker(logger, ResponseCodeModel, request.method, data) is None:
            raise VeSyncAPIResponseError('Invalid trust device response')
        return True

    async def _call_account_auth(
        self,
        request: RequestGetTokenModel
        | RequestAuthBy2faModel
        | RequestSendVerifyEmailCodeModel,
    ) -> dict:
        """Send an account request and handle errors that need the current challenge."""
        generation = self._auth_generation
        data, _ = await self.manager.async_call_api(
            ACCOUNT_AUTH_PATH + request.method, 'post', json_object=request
        )
        self._ensure_auth_generation(generation)
        if data is None:
            raise VeSyncAPIResponseError('Error receiving response to auth request')
        if data.get('code') == 0:
            return data
        api_msg = data.get('msg') or None
        password_login = isinstance(request, RequestGetTokenModel)
        error = ErrorCodes.get_error_info(
            data.get('code'), None if password_login else api_msg
        )
        if password_login:
            if error.error_type == ErrorTypes.TWO_FACTOR_REQUIRED:
                return data
        elif error.error_type in (
            ErrorTypes.BIZ_TOKEN_ERROR,
            ErrorTypes.TWO_FACTOR_ERROR,
        ):
            if error.error_type == ErrorTypes.BIZ_TOKEN_ERROR:
                self._pending_2fa = None
            raise VeSyncTwoFactorError(error)
        msg = f'Authentication failed - {error.message}'
        if password_login and api_msg:
            msg += f' ({api_msg})'
        raise VeSyncLoginError(msg, code=error.code)

    async def _get_authorization_code(
        self,
        request: RequestGetTokenModel | RequestAuthBy2faModel,
    ) -> str:
        """Obtain an authorization code or pause login for a second factor."""
        data = await self._call_account_auth(request)
        response = Helpers.model_maker(logger, ResponseLoginModel, request.method, data)
        if response is None or not isinstance(response.result, RespGetTokenResultModel):
            raise VeSyncAPIResponseError('Invalid authentication response format')

        result = response.result
        if response.code != 0:
            supported = {method.value: method for method in TwoFactorAuthMethod}
            methods = tuple(
                dict.fromkeys(
                    supported[name]
                    for name in result.mfaMethodList or ()
                    if name in supported
                )
            )
            if not methods:
                raise VeSyncAPIResponseError('No supported two-factor methods')
            challenge = TwoFactorChallenge(
                biz_token=_require_login_field(result.bizToken, 'challenge token'),
                methods=methods,
                email=self._username,
                account_id=result.accountID,
            )
            self._pending_2fa = challenge
            raise VeSyncTwoFactorRequiredError(challenge)
        if isinstance(request, RequestAuthBy2faModel):
            self._pending_2fa = None
            if result.newBackupCode and result.newBackupCode.strip():
                self._new_backup_code = result.newBackupCode
        _require_login_field(result.accountID, 'account ID')
        return _require_login_field(result.authorizeCode, 'authorization code')

    async def _exchange_authorization_code(
        self,
        auth_code: str,
        region_change_token: str | None = None,
    ) -> None:
        """Exchange authorization code for access token.

        Args:
            auth_code: Authorization code from first auth step
            region_change_token: Token for region change (retry scenario)

        Raises:
            VeSyncLoginError: If login fails
            VeSyncAPIResponseError: If API response is invalid
        """
        request_login = RequestLoginTokenModel(
            method='loginByAuthorizeCode4Vesync',
            authorizeCode=auth_code,
            bizToken=region_change_token,
            userCountryCode=self._country_code,
            regionChange='lastRegion' if region_change_token else None,
        )

        generation = self._auth_generation
        resp_dict, _ = await self.manager.async_call_api(
            '/user/api/accountManage/v1/loginByAuthorizeCode4Vesync',
            'post',
            json_object=request_login,
        )
        self._ensure_auth_generation(generation)

        if resp_dict is None or resp_dict.get('code') is None:
            raise VeSyncAPIResponseError('Error receiving response to login request')

        # Rejected exchanges can omit the result entirely.
        code = resp_dict['code']
        error = ErrorCodes.get_error_info(code)
        if code != 0 and error.error_type != ErrorTypes.CROSS_REGION:
            msg = f'Login failed - {error.message}'
            if resp_dict.get('msg') is not None:
                msg += f' ({resp_dict["msg"]})'
            if error.error_type == ErrorTypes.SERVER_ERROR:
                raise VeSyncServerError(msg)
            raise VeSyncLoginError(msg, code=error.code)

        result = _parse_login_result(resp_dict)
        if error.error_type == ErrorTypes.CROSS_REGION:
            change_token = _require_login_field(result.bizToken, 'region change token')
            redirect_region = _require_login_field(result.currentRegion, 'region')
            if redirect_region not in REGION_API_MAP:
                raise VeSyncAPIResponseError('Unknown region in login response')
            logger.debug(
                'Cross-region error, retrying with country: %s', result.countryCode
            )
            country, region = self._country_code, self._current_region
            self._country_code, self._current_region = result.countryCode, redirect_region
            try:
                await self._exchange_authorization_code(
                    auth_code, region_change_token=change_token
                )
            except BaseException:
                if self._auth_generation == generation:
                    self._country_code, self._current_region = country, region
                raise
            return

        token = _require_login_field(result.token, 'token')
        account_id = _require_login_field(result.accountID, 'account ID')
        self._token = token
        self._account_id = account_id
        self._country_code = result.countryCode

    def __repr__(self) -> str:
        """Return string representation of VeSyncAuth."""
        return (
            f'VeSyncAuth(username={self._username!r}, '
            f'country_code={self._country_code!r}, '
            f'authenticated={self.is_authenticated})'
        )
