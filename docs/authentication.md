# VeSync Authentication Module

The VeSync Authentication Module provides a clean separation of authentication logic from the main VeSync class, offering improved maintainability, better error handling, and additional features like token persistence.

## Usage

Username and password must still be provided when instantiating the `VeSync` class, but a token can be loaded instead of logging in. Loading a token does not validate it. If an API call is rejected because the token is invalid or expired, the library automatically re-authenticates with the username and password and repeats the call once with the new token. Calls that are rejected at the same time share a single re-authentication. If the credentials were loaded from a file, the new token is written back to that file. If the repeated call is rejected as well, or the library has already re-authenticated `MAX_API_REAUTH_RETRIES` (3) times within `REAUTH_WINDOW_SECONDS` (5 minutes), a [`VeSyncTokenError`][pyvesync.utils.errors.VeSyncTokenError] is raised; re-authentication is allowed again once that window has passed. If a re-authentication fails for another reason, such as a timeout or a server error, the call raises a `VeSyncTokenError` whose cause is the login error. The current token is kept and the next rejected call tries again.

A rejected username or password raises a [`VeSyncInvalidCredentialsError`][pyvesync.utils.errors.VeSyncInvalidCredentialsError], a subclass of [`VeSyncLoginError`][pyvesync.utils.errors.VeSyncLoginError]. If that happens during an automatic re-authentication, the library stops re-authenticating and sets `enabled` to `False`. Later rejected calls raise `VeSyncInvalidCredentialsError` without contacting the login API until `login()` succeeds with valid credentials. `update()` raises it too, and `update_all_devices()` raises it after updating the other devices. Ask for new credentials only on `VeSyncInvalidCredentialsError`. A [two-factor challenge](#two-factor-authentication) requires a verification code.

Each re-authentication problem is logged once, not once per request. Each failed re-authentication attempt is logged at `INFO`. The final failures are logged at `ERROR`: reaching the re-authentication limit (once per window), rejected credentials stopping re-authentication, and the API rejecting the new token. `update_all_devices()` logs these errors only at debug level.

### Basic Username/Password Authentication

`login()` returns `True` or raises an exception. A rejected username or password raises `VeSyncInvalidCredentialsError`, a subclass of `VeSyncLoginError`. A server error, a non-200 status code, a rate limit, or a request that cannot reach the API raises `VeSyncServerError`.

```python
import asyncio
from pyvesync import VeSync
from pyvesync.utils.errors import VeSyncLoginError, VeSyncServerError

async def main():
    async with VeSync(username="example@mail.com", password="password") as manager:
        # Login
        try:
            await manager.login()
        except VeSyncLoginError as exc:  # Includes VeSyncInvalidCredentialsError
            print(f"Login failed: {exc}")
            return
        except VeSyncServerError as exc:  # Server error, or the API was unreachable
            print(f"VeSync API error: {exc}")
            return

        print("Login successful!")

asyncio.run(main())
```

### Two-factor authentication

Catch `VeSyncTwoFactorRequiredError` before `VeSyncLoginError`. Keep the same manager open while the user enters the code. You can return control to your application and read `manager.auth.pending_2fa` when the user responds.

```python
import asyncio
from getpass import getpass

from pyvesync import VeSync
from pyvesync.const import TwoFactorAuthMethod
from pyvesync.utils.errors import VeSyncTwoFactorRequiredError

async def login(manager: VeSync) -> None:
    try:
        await manager.login()
    except VeSyncTwoFactorRequiredError as exc:
        method = exc.methods[0]
        if method == TwoFactorAuthMethod.EMAIL:
            await manager.send_2fa_email_code()
        code = await asyncio.to_thread(getpass, f'Enter the {method} code: ')
        await manager.complete_2fa_login(code, method)
```

Choose a method from `exc.methods`. For `method`, pass a `TwoFactorAuthMethod` member or its string value.

- `TwoFactorAuthMethod.OTP` or `'otp'`
- `TwoFactorAuthMethod.EMAIL` or `'email'`
- `TwoFactorAuthMethod.BACKUP_CODE` or `'backupCode'`

Spaces in a code, such as `123 456`, are removed.

If you omit `method`, pyvesync uses the first method in `exc.methods`. Request an email code only for `'email'`. A successful request can return `None`.

When VeSync reports a known two-factor or challenge token error, `send_2fa_email_code()` and `complete_2fa_login()` raise [`VeSyncTwoFactorError`][pyvesync.utils.errors.VeSyncTwoFactorError]. The `.reason` attribute holds a [`TwoFactorErrorReason`][pyvesync.utils.errors.TwoFactorErrorReason] from `pyvesync.utils.errors`, and `.code` preserves the original API error code.

- For `TwoFactorErrorReason.INVALID_CODE` or `TwoFactorErrorReason.CODE_EXPIRED`, call `complete_2fa_login()` again with a fresh code.
- For `TwoFactorErrorReason.SEND_LIMIT`, you can still use another method such as `TwoFactorAuthMethod.OTP` if the challenge offers it.
- For `TwoFactorErrorReason.TOO_MANY_ATTEMPTS`, `manager.auth.pending_2fa` stays set. Wait before trying again.
- For `TwoFactorErrorReason.ACCOUNT_LOCKED`, `manager.auth.pending_2fa` also stays set. Check the account in the VeSync app before you retry.
- For `TwoFactorErrorReason.CHALLENGE_EXPIRED`, the manager clears the challenge. Start over with `login()`.

After you use a backup code, save the replacement from `manager.auth.new_backup_code` securely, even if token exchange or device trust fails. VeSync has already consumed the old code. Automatic re-authentication preserves the replacement, but the credentials file excludes it. Save it before you start another login, complete another challenge, or clear or replace credentials.

Automatic re-authentication can also raise `VeSyncTwoFactorRequiredError`. The manager sets `enabled` to `False` and pauses automatic login. Complete the challenge on that manager, then retry the interrupted operation. If you call `login()` instead and it fails, `update()` keeps raising a `VeSyncLoginError` until a login succeeds.

Completing a challenge leaves device trust unchanged. After `complete_2fa_login()` succeeds, you can trust this terminal for future password logins or revoke its trust.

```python
await manager.set_device_trust(True)
```

Trust belongs to `TERMINAL_ID`, which is built from the machine's MAC address and hostname. It survives a restart, but if either one changes, for example in a recreated container, VeSync can ask for a second factor again. According to the VeSync app, a trusted device is also removed after 30 days of inactivity.

To revoke trust, call `await manager.set_device_trust(False)`. The VeSync app warns that removing a trusted device logs it out, so revoking trust for this terminal can end the current session. The next login then needs a second factor. By default, `set_device_trust()` uses this terminal's `pyvesync.const.TERMINAL_ID`. To change trust for another login device, pass its ID as the `device_id` keyword argument.

If `set_device_trust()` fails after login, check `manager.enabled` before you retry.

- If VeSync rejects the trust request, you stay logged in and `manager.enabled` remains `True`. Retry the trust request without submitting the verification code again.
- If automatic re-authentication raises `VeSyncTwoFactorRequiredError`, the manager sets `enabled` to `False`. Complete the new challenge on the same manager.
- If automatic re-authentication raises `VeSyncInvalidCredentialsError`, the manager sets `enabled` to `False`. Log in with valid credentials before you retry.

### Loading authentication data

The authentication data can be provided to arguments of the `set_credentials()` or `load_credentials_from_file()` methods of the instantiated `VeSync` object.

The credentials needed are: `token`, `account_id`, `country_code`, and `region`. `country_code` is the account's country in ISO 3166 Alpha-2 format. `region` is the API region, `"US"` or `"EU"`; `set_credentials()` uses it as given, so it must be uppercase. When loading from a file, the keys are `token`, `account_id`, `country_code`, and `current_region`. If no file path is passed to `load_credentials_from_file()`, `.vesync_auth` is read from the current working directory, then from the user's home directory. `load_credentials_from_file()` returns `False` if the file is not found, cannot be parsed, or the credentials in it are incomplete.

Either method sets `manager.enabled`, so `update()` and the device methods use the token without calling `login()`.

```python
import asyncio
from pyvesync import VeSync

async def main():
    async with VeSync(username="example@mail.com", password="password") as manager:
        # Load credentials from a dictionary
        credentials = {
            "token": "your_token_here",
            "account_id": "your_account_id_here",
            "country_code": "US",
            "region": "US"
        }
        manager.set_credentials(**credentials)

        # Or load from a file
        await manager.load_credentials_from_file("path/to/credentials.json")

asyncio.run(main())
```

### Credential Storage

Credentials can be saved to a file or output as a json string. `manager.save_credentials()` takes a file path. With `None`, it saves to the file the credentials were loaded from, or to `.vesync_auth` in the current working directory if none was loaded. `manager.auth.save_credentials_to_file()` does the same, and its path argument is optional. Nothing is saved until the manager has a token and account ID.

The credentials file is a json file that has the keys `token`, `account_id`, `country_code`, and `current_region`.

```python
import asyncio
from pathlib import Path
from pyvesync import VeSync

async def main():
    token_file = Path.home() / ".vesync_auth"

    async with VeSync(username="example@mail.com", password="password") as manager:
        # Login and save credentials to file
        # login() raises an exception if the login fails
        await manager.login()

        # Save credentials to file
        await manager.save_credentials(token_file)

        # Output credentials as json string
        print(manager.output_credentials_json())

        # Output credentials as dictionary
        print(manager.output_credentials_dict())

        print("Login successful and credentials saved!")

asyncio.run(main())
```

For a full list of methods and attributes, refer to the [auth](development/auth_api.md) and [vesync](development/vesync_api.md) documentation.
