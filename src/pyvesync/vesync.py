"""VeSync API Device Library."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import MISSING, fields
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING, Self

from aiohttp import ClientSession
from aiohttp.client_exceptions import ClientError, ClientResponseError
from mashumaro.mixins.orjson import DataClassORJSONMixin

from pyvesync.auth import VeSyncAuth
from pyvesync.const import (
    API_TOKEN_KEYS,
    DEFAULT_REGION,
    DEFAULT_TZ,
    MAX_API_REAUTH_RETRIES,
    REAUTH_WINDOW_SECONDS,
    REGION_API_MAP,
    STATUS_OK,
    ConnectionStatus,
)
from pyvesync.device_container import DeviceContainer
from pyvesync.models.vesync_models import (
    FirmwareDeviceItemModel,
    RequestDeviceListModel,
    RequestFirmwareModel,
    ResponseDeviceListModel,
    ResponseFirmwareModel,
)
from pyvesync.utils.errors import (
    ErrorCodes,
    ErrorTypes,
    VeSyncAPIResponseError,
    VeSyncAPIStatusCodeError,
    VeSyncError,
    VeSyncInvalidCredentialsError,
    VeSyncLoginError,
    VeSyncServerError,
    VeSyncTokenError,
    VeSyncTwoFactorRequiredError,
    raise_api_errors,
)
from pyvesync.utils.helpers import Helpers
from pyvesync.utils.logs import LibraryLogger

if TYPE_CHECKING:
    from pyvesync.base_devices import VeSyncBaseDevice
    from pyvesync.const import TwoFactorAuthMethod

logger = logging.getLogger(__name__)


class VeSync:  # pylint: disable=function-redefined
    """VeSync Manager Class."""

    __slots__ = (
        '__weakref__',
        '_api_attempts',
        '_auth',
        '_close_session',
        '_debug',
        '_device_container',
        '_reauth_limit_logged',
        '_reauth_lock',
        '_reauth_runs',
        '_reauth_stop_reason',
        '_reauth_succeeded',
        '_reauth_window_start',
        '_redact',
        '_retry_rejection_logged',
        'enabled',
        'in_process',
        'language',
        'measure_unit',
        'session',
        'time_zone',
    )

    def __init__(
        self,
        username: str,
        password: str,
        country_code: str = DEFAULT_REGION,
        session: ClientSession | None = None,
        time_zone: str = DEFAULT_TZ,
        redact: bool = True,
    ) -> None:
        """Initialize VeSync Manager.

        This class is used as the manager for all VeSync objects, all methods and
        API calls are performed from this class. Time zone and redact are
        optional. Time zone must be a string of an IANA time zone format. Once
        class is instantiated, call `await manager.login()` to log in to VeSync servers,
        which returns `True` if successful and raises otherwise. Once logged in, call
        `await manager.get_devices()` to retrieve devices. Then `await manager.update()`
        to update all devices or `await manager.devices[0].update()` to
        update a single device.

        Args:
            username (str): VeSync account username (usually email address)
            password (str): VeSync account password
            country_code (str): VeSync account country in ISO 3166 Alpha-2 format.
                By default, the account region is detected automatically at the login step
                If your account country is different from the default `US`,
                a second login attempt may be necessary - in this case
                you should specify the country directly to speed up the login process.
            session (ClientSession): aiohttp client session for
                API calls, by default None
            time_zone (str): Time zone for device from IANA database, by default
                DEFAULT_TZ. It is not read from the account; login does not
                change it.
            redact (bool): Enable redaction of sensitive information, by default True.

        Attributes:
            session (ClientSession):  Client session for API calls
            devices (DeviceContainer): Container for all VeSync devices,
                has functionality of a mutable set. See
                [`DeviceContainer`][pyvesync.device_container.DeviceContainer] for
                more information
            auth (VeSyncAuth): Authentication manager
            time_zone (str): Time zone sent with requests, from the `time_zone`
                argument
            enabled (bool): True if logged in to VeSync, False if not

        Note:
            This class is a context manager, use `async with VeSync() as manager:`
            to manage the session context. The session will be closed when exiting
            if no session is passed in.

            The `manager.devices` attribute is a DeviceContainer object that contains
            all VeSync devices. The `manager.devices` object has the functionality of
            a set, and can be iterated over to access devices. See :obj:`DeviceContainer`
            for more information.

            If using a context manager is not convenient, `manager.__aenter__()` and
            `manager.__aexit__()` can be called directly.

            `login()` uses the username and password. To use a saved token
            instead, call `set_credentials()` or `load_credentials_from_file()`.

        See Also:
            :obj:`DeviceContainer`
                Container object to store VeSync devices
            :obj:`DeviceState`
                Object to store device state information
        """
        self.session = session
        self._api_attempts = 0
        self._reauth_window_start = 0.0
        self._reauth_limit_logged = False
        self._retry_rejection_logged: tuple[int, str] | None = None
        self._reauth_runs = 0
        self._reauth_stop_reason: ErrorTypes | None = None
        self._reauth_succeeded = False
        self._reauth_lock = asyncio.Lock()
        self._close_session = False
        self.redact = redact
        self.time_zone: str = time_zone
        self.language: str = 'en'
        self.enabled = False
        self.in_process = False
        self.measure_unit: str | None = None
        self._device_container: DeviceContainer = DeviceContainer()

        # Initialize authentication manager
        self._auth = VeSyncAuth(
            manager=self,
            username=username,
            password=password,
            country_code=country_code,
        )

    @property
    def devices(self) -> DeviceContainer:
        """Return VeSync device container.

        See Also:
            The pyvesync.device_container.DeviceContainer object
            for methods and properties.
        """
        return self._device_container

    @property
    def auth(self) -> VeSyncAuth:
        """Return VeSync authentication manager."""
        return self._auth

    @property
    def country_code(self) -> str:
        """Return country code."""
        return self._auth.country_code

    @property
    def current_region(self) -> str:
        """Return current region."""
        return self._auth.current_region

    @property
    def token(self) -> str:
        """Return authentication token.

        Returns:
            str: Authentication token.

        Raises:
            AttributeError: If token is not set.
        """
        return self._auth.token

    @property
    def account_id(self) -> str:
        """Return account ID.

        Returns:
            str: Account ID.

        Raises:
            AttributeError: If account ID is not set.
        """
        return self._auth.account_id

    @property
    def debug(self) -> bool:
        """Return whether debug logging was enabled at the last API call.

        This is the value cached by `check_debug()`, which runs at the start of
        each API call, so it can lag a change to the log level.
        """
        return LibraryLogger.debug_enabled

    def check_debug(self) -> bool:
        """Check if debug logging is enabled - should be called minimally."""
        return LibraryLogger.check_debug()

    @property
    def redact(self) -> bool:
        """Return whether sensitive information is redacted.

        Redaction applies to the library's logs. Device `to_json()` output is
        redacted only when called with `redact=True`.
        """
        return self._redact

    @redact.setter
    def redact(self, new_flag: bool) -> None:
        """Turn redaction of sensitive information on or off."""
        if new_flag:
            LibraryLogger.shouldredact = True
        elif new_flag is False:
            LibraryLogger.shouldredact = False
        self._redact = new_flag

    def output_credentials_json(self) -> str | None:
        """Output current authentication credentials as a JSON string."""
        return self.auth.output_credentials_json()

    def output_credentials_dict(self) -> dict[str, str] | None:
        """Output current authentication credentials as a dictionary."""
        return self.auth.output_credentials_dict()

    async def save_credentials(self, filename: str | Path | None) -> None:
        """Save authentication credentials to a file.

        Args:
            filename (str | Path | None): The name of the file to save credentials to.
                If None, the credentials are saved to the file they were loaded
                from, or to `.vesync_auth` in the current working directory.
        """
        await self.auth.save_credentials_to_file(filename)

    async def load_credentials_from_file(
        self, filename: str | Path | None = None
    ) -> bool:
        """Load authentication credentials from a file.

        Args:
            filename (str | Path | None): The name of the file to load credentials from.
                If None, `.vesync_auth` is searched for in the current working
                directory and then the user's home directory.

        Returns:
            bool: True if credentials were loaded successfully, False if the file was
                not found, could not be parsed or the credentials were incomplete.
        """
        return await self.auth.load_credentials_from_file(filename)

    def set_credentials(
        self, token: str, account_id: str, country_code: str, region: str
    ) -> None:
        """Set authentication credentials and mark the manager as logged in.

        After this, `update()` and device calls use the token without calling
        `login()`.

        Args:
            token (str): Authentication token.
            account_id (str): Account ID.
            country_code (str): Country code in ISO 3166 Alpha-2 format.
            region (str): Current region code, `US` or `EU` (case-sensitive). It
                selects the API URL, so any other value raises KeyError when a
                request is sent.
        """
        self._auth.set_credentials(token, account_id, country_code, region)

    def log_to_file(self, filename: str | Path, stdout: bool = True) -> None:
        """Log to file and enable debug logging.

        Args:
            filename (str | Path): The name of the file to log to.
            stdout (bool): Whether to also log to stdout, by default True.
        """
        LibraryLogger.configure_file_logging(filename, level=logging.DEBUG, stdout=stdout)
        logger.debug('Logging to file: %s', filename)

    def process_devices(self, dev_list_resp: ResponseDeviceListModel) -> bool:
        """Instantiate Device Objects.

        Internal method run by `get_devices()` to instantiate device objects.

        """
        current_device_count = len(self._device_container)
        if current_device_count > 0:
            self._device_container.remove_stale_devices(dev_list_resp)
        new_device_count = len(self._device_container)

        if new_device_count != current_device_count:
            logger.debug(
                'Removed %s devices', str(current_device_count - new_device_count)
            )

        current_device_count = new_device_count
        self._device_container.add_new_devices(dev_list_resp, self)
        new_device_count = len(self._device_container)
        if new_device_count != current_device_count:
            logger.debug('Added %s devices', str(new_device_count - current_device_count))
        return True

    async def get_devices(self) -> bool:
        """Fetch the device list and update `manager.devices`.

        Devices that are no longer in the list are removed and new devices are
        added. This is also called by `VeSync.update()`.

        Returns:
            bool: True when the device list was processed, False if not logged in.

        Raises:
            VeSyncAPIResponseError: If API response is invalid.
            VeSyncServerError: If server returns an error.
        """
        self.in_process = True
        try:
            if not self.auth.is_authenticated or (
                not self.auth.token or not self.auth.account_id
            ):
                logger.info("Not logged in to VeSync, can't get devices")
                return False

            request_model = RequestDeviceListModel(
                token=self.auth.token,
                accountID=self.auth.account_id,
                timeZone=self.time_zone,
            )
            logger.debug('Requesting device list from VeSync')
            response_dict, _ = await self.async_call_api(
                '/cloud/v1/deviceManaged/devices',
                'post',
                headers=Helpers.req_header_bypass(),
                json_object=request_model.to_dict(),
            )

            if response_dict is None:
                raise VeSyncAPIResponseError(
                    'Error receiving response to device list request'
                )

            # An error response can have no result, so check it before parsing.
            code = response_dict.get('code')
            if code != 0:
                error_info = ErrorCodes.get_error_info(code, response_dict.get('msg'))
                if error_info.error_type == ErrorTypes.SERVER_ERROR:
                    raise VeSyncServerError(error_info.message)
                msg = (
                    'Error receiving response to device list request: '
                    f'{error_info.message}'
                )
                raise VeSyncAPIResponseError(msg)

            response = Helpers.model_maker(
                logger, ResponseDeviceListModel, 'get_devices', response_dict
            )
            if response is None:
                raise VeSyncAPIResponseError('Invalid device list response')

            return self.process_devices(response)
        finally:
            self.in_process = False

    async def login(self) -> bool:  # pylint: disable=W9006 # pylint mult docstring raises
        """Log into VeSync server.

        Username and password are provided when class is instantiated. If an
        automatic re-login is running, this waits for it to finish first.

        Returns:
            True if login successful. A failed login raises instead.

        Raises:
            VeSyncTwoFactorRequiredError: If VeSync needs a verification code.
                Continue with `complete_2fa_login()` on this manager.
            VeSyncLoginError: If login fails. Its subclass
                `VeSyncInvalidCredentialsError` is raised when the username or
                password is rejected.
            VeSyncAPIResponseError: If API response is invalid.
            VeSyncServerError: If server returns an error.
        """
        async with self._reauth_lock:
            self.enabled = False
            success = await self._run_login_unlocked(reauthenticate=False)
            if success:
                self._sync_authenticated()
            return success

    async def _run_login_unlocked(self, *, reauthenticate: bool) -> bool:
        """Keep polling in sync with password login while holding the re-login lock.

        An earlier stop reason stays until a login succeeds, so `update()` keeps
        raising after a failed login instead of returning without an update.
        """
        try:
            # pylint: disable=protected-access
            if reauthenticate:
                return await self._auth._reauthenticate_unlocked()  # noqa: SLF001
            return await self._auth._login_unlocked()  # noqa: SLF001
        except VeSyncTwoFactorRequiredError:
            self.enabled = False
            self._reauth_stop_reason = ErrorTypes.TWO_FACTOR_REQUIRED
            raise
        except VeSyncInvalidCredentialsError:
            self.enabled = False
            if reauthenticate or self._reauth_stopped:
                self._reauth_stop_reason = ErrorTypes.AUTHENTICATION
            raise

    async def send_2fa_email_code(self) -> str | None:
        """Request an email code and return the verified address if provided.

        Returns:
            str | None: Verified email address if VeSync includes it in the response.

        Raises:
            VeSyncLoginError: If no challenge is pending or email is unavailable.
            VeSyncTwoFactorError: If VeSync reports a known 2FA or challenge token error.
            VeSyncAPIResponseError: If the API response is invalid.
            VeSyncAPIStatusCodeError: If the HTTP status is not 200.
            VeSyncRateLimitError: If the API rate limit is reached.
            VeSyncTokenError: If the API reports an access token error.
            VeSyncServerError: If the server returns an error.
        """
        async with self._reauth_lock:
            # pylint: disable=protected-access
            return await self._auth._send_2fa_email_code_unlocked()  # noqa: SLF001

    async def complete_2fa_login(
        self, code: str, method: TwoFactorAuthMethod | str | None = None
    ) -> bool:
        """Finish a pending login and resume automatic re-login.

        Args:
            code: Verification code as a string, including any leading zeros.
                Spaces are removed.
            method: One of the challenge methods. Defaults to the first one.

        Returns:
            True if login succeeds.

        Raises:
            VeSyncTwoFactorError: If VeSync reports a known 2FA or challenge token error.
            VeSyncLoginError: If no challenge is pending, the input is invalid or
                VeSync rejects the token exchange.
            VeSyncAPIResponseError: If the API response is invalid.
            VeSyncAPIStatusCodeError: If the HTTP status is not 200.
            VeSyncRateLimitError: If the API rate limit is reached.
            VeSyncTokenError: If the API reports an access token error.
            VeSyncServerError: If the server returns an error.
        """
        async with self._reauth_lock:
            # pylint: disable=protected-access
            return await self._auth._complete_2fa_login_unlocked(  # noqa: SLF001
                code, method
            )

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
        return await self._auth.set_device_trust(trusted, device_id=device_id)

    def _sync_authenticated(self) -> None:
        """Mark the manager logged in and resume automatic re-login."""
        self.enabled = True
        if self._reauth_stop_reason == ErrorTypes.TWO_FACTOR_REQUIRED:
            self._api_attempts = 0
            self._reauth_limit_logged = False
        self._reauth_stop_reason = None

    def _clear_authenticated(self) -> None:
        """Clear login state when stored credentials are removed."""
        self.enabled = False
        self._reauth_stop_reason = None

    async def update(self) -> None:
        """Fetch updated information about devices and new device list.

        Pulls devices list from VeSync and instantiates any new devices, then
        updates the state of every device. Devices are stored in
        `manager.devices`, a `DeviceContainer`.

        Raises:
            VeSyncTwoFactorRequiredError: If login needs a verification code.
            VeSyncInvalidCredentialsError: If automatic re-login stopped because
                the username or password was rejected. Call `login()` with valid
                credentials to continue.
            VeSyncLoginError: If a two-factor challenge ended or was cleared.
            VeSyncAPIResponseError: If the device list response is invalid.
            VeSyncServerError: If the device list request returns a server error
                or can't reach the API.
        """
        self._raise_if_reauth_stopped()
        if not self.enabled:
            logger.error('Not logged in to VeSync')
            return
        await self.get_devices()

        await self.update_all_devices()

    async def update_all_devices(self) -> None:
        """Run `get_details()` for each device and update state.

        An error updating one device is logged and doesn't stop the others.
        Errors from logging in again are logged once where the login runs, so
        they are only logged at debug level here.

        Raises:
            VeSyncTwoFactorRequiredError: If a re-login needs a verification code.
            VeSyncInvalidCredentialsError: If a re-login was rejected because
                of the username or password, after all devices have been
                updated. Automatic re-login has stopped, so the caller should
                ask for new credentials.
            VeSyncLoginError: If a two-factor challenge ended or was cleared.
        """
        logger.debug('Start updating the device details one by one')
        if len(self._device_container) == 0:
            logger.error('No devices to update')
            return
        update_tasks: list[asyncio.Task] = [
            asyncio.create_task(device.update()) for device in self._device_container
        ]
        done, _ = await asyncio.wait(update_tasks, return_when=asyncio.ALL_COMPLETED)
        login_error: VeSyncLoginError | None = None
        for task in done:
            exc = task.exception()
            if exc is None:
                continue
            # Raised only if a re-login was rejected, not for a device response.
            if isinstance(exc, VeSyncLoginError) and self._reauth_stopped:
                if login_error is None:
                    login_error = exc
                logger.debug('Error updating device: %s', exc)
            elif isinstance(exc, VeSyncTokenError):
                logger.debug('Error updating device: %s', exc)
            elif isinstance(exc, VeSyncError):
                logger.error('Error updating device: %s', exc)
            else:
                logger.error('Unexpected error updating device: %s', exc, exc_info=exc)
        if login_error is not None:
            raise login_error

    async def __aenter__(self) -> Self:
        """Asynchronous context manager enter."""
        return self

    async def __aexit__(self, *exec_info: object) -> None:
        """Asynchronous context manager exit."""
        if self.session and self._close_session:
            logger.debug('Closing session, exiting context manager')
            await self.session.close()
            return
        logger.debug('Session not closed, exiting context manager')

    async def _reauthenticate(self, rejected_token: str) -> None:
        """Log in again after the API rejected `rejected_token`.

        One re-login runs at a time, and requests that wait for it share its
        result: if it succeeds they return and retry with the current token, if
        it fails they raise without logging in again. At most
        `MAX_API_REAUTH_RETRIES` re-logins run within `REAUTH_WINDOW_SECONDS`;
        the count starts over once the window passes. If the API rejects the
        credentials or requests a second factor, the caller must finish login.

        Each outcome is logged once: reaching the limit (once per window), the
        stop, and each failed login. Requests that share an outcome raise
        without logging it again.

        Args:
            rejected_token (str): The token the rejected request was sent with.

        Raises:
            VeSyncTokenError: If the re-login limit for the window is reached, or
                the login failed for a reason other than the credentials. When
                this request ran the login, the login error is the cause.
            VeSyncInvalidCredentialsError: If the username or password was
                rejected, now or by an earlier re-login.
            VeSyncTwoFactorRequiredError: If the caller must verify a second factor.
        """
        runs_before_wait = self._reauth_runs
        async with self._reauth_lock:
            # A failed login keeps the old token, so a new token means success.
            if self.auth.is_authenticated and self.auth.token != rejected_token:
                logger.debug('Token already renewed by another request')
                return
            self._raise_if_reauth_stopped()
            if self._reauth_runs != runs_before_wait:
                # The login may return the same token, so check the result.
                if self._reauth_succeeded:
                    logger.debug('Re-authenticated by another request')
                    return
                msg = 'Re-authentication by another request failed'
                raise VeSyncTokenError(msg)
            now = monotonic()
            if now - self._reauth_window_start > REAUTH_WINDOW_SECONDS:
                self._reauth_window_start = now
                self._api_attempts = 0
                self._reauth_limit_logged = False
            if self._api_attempts >= MAX_API_REAUTH_RETRIES:
                if not self._reauth_limit_logged:
                    self._reauth_limit_logged = True
                    logger.error(
                        'Re-login limit reached (%s in %s seconds); requests with '
                        'a rejected token fail until the limit resets',
                        MAX_API_REAUTH_RETRIES,
                        REAUTH_WINDOW_SECONDS,
                    )
                msg = 'Re-login limit reached'
                raise VeSyncTokenError(msg)
            self._api_attempts += 1
            self._reauth_succeeded = False
            try:
                await self._run_login_unlocked(reauthenticate=True)
            except (VeSyncInvalidCredentialsError, VeSyncTwoFactorRequiredError) as exc:
                if isinstance(exc, VeSyncTwoFactorRequiredError):
                    reason = 'Two-factor authentication required'
                else:
                    reason = 'Username or password rejected'
                logger.error('%s. Automatic re-login stopped', reason)  # noqa: TRY400
                raise
            except VeSyncError as exc:
                logger.info('Re-login failed: %s', exc)
                msg = 'Re-authentication failed'
                raise VeSyncTokenError(msg) from exc
            finally:
                self._reauth_runs += 1
            self._reauth_succeeded = True
            self.enabled = True

    @property
    def _reauth_stopped(self) -> bool:
        """Return whether automatic login requires intervention."""
        return self._reauth_stop_reason is not None

    def _raise_if_reauth_stopped(self) -> None:
        """Tell the caller how to resume automatic re-login.

        Raises:
            VeSyncTwoFactorRequiredError: If a challenge is still pending.
            VeSyncLoginError: If the challenge expired or was cleared.
            VeSyncInvalidCredentialsError: If the password or username was rejected.
        """
        if self.auth.pending_2fa is not None:
            raise VeSyncTwoFactorRequiredError(self.auth.pending_2fa)
        if self._reauth_stop_reason == ErrorTypes.TWO_FACTOR_REQUIRED:
            raise VeSyncLoginError('Two-factor challenge ended. Call login() again.')
        if self._reauth_stop_reason == ErrorTypes.AUTHENTICATION:
            msg = (
                'Automatic re-login stopped because the username or password '
                'was rejected; call login() with valid credentials'
            )
            raise VeSyncInvalidCredentialsError(msg)

    def _with_current_token(self, request_part: dict | None) -> dict | None:
        """Return a copy of a request body or headers with the current token."""
        if request_part is None:
            return None
        return {
            key: self.auth.token if key in API_TOKEN_KEYS else value
            for key, value in request_part.items()
        }

    @staticmethod
    def _request_token(body: dict | None, headers: dict | None) -> str | None:
        """Return the token a request was sent with, if it had one."""
        for part in (body, headers):
            for key in API_TOKEN_KEYS:
                token = (part or {}).get(key)
                if isinstance(token, str) and token:
                    return token
        return None

    async def async_call_api(
        self,
        api: str,
        method: str,
        json_object: dict | None | DataClassORJSONMixin = None,
        headers: dict | None = None,
        device: VeSyncBaseDevice | None = None,
    ) -> tuple[dict | None, int]:
        """Make API calls by passing endpoint, header and body.

        The `api` path is appended to the API URL for the account's region
        (`REGION_API_MAP`). Raises VeSyncRateLimitError if API returns a rate
        limit error.

        Args:
            api (str): Endpoint path, appended to the region's API URL.
            method (str): HTTP method to use.
            json_object (dict | DataClassORJSONMixin | None): JSON object to send
                in body, a dict or a request model.
            headers (dict | None): Headers to send with request.
            device (VeSyncBaseDevice | None): Not used. Accepted for
                compatibility with existing callers.

        Returns:
            tuple[dict | None, int]: Response and status code. Attempts to parse
                response as JSON, if not possible returns None.

        Raises:
            VeSyncAPIStatusCodeError: If API returns an HTTP status other than 200.
            VeSyncRateLimitError: If API returns a rate limit error.
            VeSyncServerError: If API returns a server error, or the request
                fails to connect or times out.
            VeSyncTokenError: If API rejects the token and logging in again
                doesn't fix it (see the note below).
            VeSyncInvalidCredentialsError: If API rejects the username or
                password, including during an automatic re-login.
            VeSyncTwoFactorRequiredError: If automatic re-login needs a second factor.
            ClientResponseError: If aiohttp raises a client response error.

        Note:
            If the API rejects the token a request was sent with, the manager
            logs in again and resends the request once with the new token.
            Requests without a token, such as the login requests, are not
            retried.

            Future releases will require the `json_object` argument to be a dataclass,
            instead of dictionary.
        """
        del device  # Accepted for compatibility with existing callers, not used.
        self.check_debug()
        if isinstance(json_object, DataClassORJSONMixin):
            req_dict = json_object.to_dict()
        elif isinstance(json_object, dict):
            req_dict = json_object
        else:
            req_dict = None
        try:
            return await self._send_api_request(api, method, req_dict, headers)
        except VeSyncTokenError:
            rejected_token = self._request_token(req_dict, headers)
            if rejected_token is None:
                raise
            await self._reauthenticate(rejected_token)
        # The retries that followed the same login share the run and token.
        relogin = (self._reauth_runs, self.auth.token)
        try:
            return await self._send_api_request(
                api,
                method,
                self._with_current_token(req_dict),
                self._with_current_token(headers),
            )
        except VeSyncTokenError:
            # Log once for all the retries that followed the same login. The
            # error is re-raised to the caller, so no traceback in the log.
            if self._retry_rejection_logged != relogin:
                self._retry_rejection_logged = relogin
                logger.error(  # noqa: TRY400
                    'The API rejected the new token after logging in again'
                )
            raise

    async def _send_api_request(
        self,
        api: str,
        method: str,
        req_dict: dict | None,
        headers: dict | None,
    ) -> tuple[dict | None, int]:
        """Send one request and process the response, without retrying."""
        if self.session is None:
            self.session = ClientSession()
            self._close_session = True
        try:
            async with self.session.request(
                method,
                url=self._api_base_url_for_current_region() + api,
                json=req_dict,
                headers=headers,
                raise_for_status=False,
            ) as response:
                resp_bytes = await response.read()
                resp_status = response.status

                if resp_status != STATUS_OK:
                    LibraryLogger.log_api_status_error(logger, response=response)
                    raise VeSyncAPIStatusCodeError(str(resp_status))

                LibraryLogger.log_api_call(
                    logger,
                    response=response,
                    response_body=resp_bytes,
                    request_headers=headers,
                    request_body=req_dict,
                )
                return self._api_response_wrapper(resp_bytes, resp_status)

        except ClientResponseError as e:
            LibraryLogger.log_api_exception(logger, exception=e, request_body=req_dict)
            raise
        except (ClientError, TimeoutError) as e:
            msg = f'Error connecting to the VeSync API: {str(e) or type(e).__name__}'
            raise VeSyncServerError(msg) from e

    @staticmethod
    def _api_response_wrapper(
        response_bytes: bytes | None,
        status_code: int,
    ) -> tuple[dict | None, int]:
        """Parse a response and raise for API error codes.

        Raises:
            VeSyncTokenError: If the API rejected the request's token.
        """
        resp_dict = LibraryLogger.try_json_loads(response_bytes)
        if not isinstance(resp_dict, dict):
            return None, status_code

        error_info = Helpers.parse_error_code(resp_dict)
        if error_info.error_type == ErrorTypes.TOKEN_ERROR:
            raise VeSyncTokenError(error_info.message)
        raise_api_errors(error_info)

        return resp_dict, status_code

    def _api_base_url_for_current_region(self) -> str:
        """Retrieve the API base url for the current region.

        The URL comes from `REGION_API_MAP`, which has two regions, `US` and
        `EU`. The region starts as `US` for the countries in
        `NON_EU_COUNTRY_CODES` (`US`, `CA`, `MX`, `JP`) and `EU` for every
        other country; a cross-region login switches it to the region the API
        returns. A region not in the map raises KeyError.
        """
        return REGION_API_MAP[self.current_region]

    def _update_fw_version(self, info_list: list[FirmwareDeviceItemModel]) -> bool:
        """Update device firmware versions from API response."""
        if not info_list:
            logger.info('No devices found in firmware response')
            return False
        update_dict = {}
        for device in info_list:
            if not device.firmUpdateInfos:
                if device.code != 0:
                    logger.info(
                        'Device %s has error code %s with message: %s',
                        device.deviceName,
                        device.code,
                        device.msg,
                    )
                else:
                    logger.debug(
                        'Device %s has no firmware updates available', device.deviceName
                    )
                continue
            for update_info in device.firmUpdateInfos:
                update_dict[device.deviceCid] = (
                    update_info.currentVersion,
                    update_info.latestVersion,
                )
                if update_info.isMainFw is True:
                    break
        for device_obj in self._device_container:
            if device_obj.cid in update_dict:
                device_obj.latest_firm_version = update_dict[device_obj.cid][1]
                device_obj.current_firm_version = update_dict[device_obj.cid][0]
        return True

    async def check_firmware(self) -> bool:
        """Check for firmware updates for all devices.

        This method sends one request with the CIDs of all online devices in
        the device container, air fryers included. It sets each device's
        `current_firm_version` and `latest_firm_version` from the response.

        Returns:
            bool: True if the firmware versions were updated, False if there was
                no device to check, the API returned an error code or the
                response listed no devices.

        Raises:
            VeSyncAPIResponseError: If no response could be read.
        """
        if len(self.devices) == 0:
            logger.warning('No devices to check for firmware updates')
            return False
        body_fields = tuple(
            field.name
            for field in fields(RequestFirmwareModel)
            if field.default_factory is MISSING and field.default is MISSING
        )
        body = Helpers.get_manager_attributes(self, body_fields)

        # Add cid list of devices that are online
        body['cidList'] = [
            device.cid
            for device in self.devices
            if device.state.connection_status == ConnectionStatus.ONLINE
        ]

        if len(body['cidList']) == 0:
            logger.warning('No online devices to check firmware for')
            return False

        resp_dict, _ = await self.async_call_api(
            '/cloud/v2/deviceManaged/getFirmwareUpdateInfoList',
            'post',
            json_object=RequestFirmwareModel(**body),
        )
        if resp_dict is None:
            raise VeSyncAPIResponseError(
                'Error receiving response to firmware update request'
            )
        # An error response can have no result, so check it before parsing.
        code = resp_dict.get('code')
        if code != 0:
            error_info = ErrorCodes.get_error_info(code, resp_dict.get('msg'))
            logger.warning('Error in firmware update response: %s', error_info.message)
            return False
        resp_model = ResponseFirmwareModel.from_dict(resp_dict)
        info_list = resp_model.result.cidFwInfoList
        return self._update_fw_version(info_list)
