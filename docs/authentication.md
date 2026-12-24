# VeSync Authentication Module

The VeSync Authentication Module provides a clean separation of authentication logic from the main VeSync class, offering improved maintainability, better error handling, and additional features like token persistence.

## Usage

Username and password must still be provided when instantiating the `VeSync` class, but a token can be loaded instead of logging in. Loading a token does not validate it. If an API call is rejected because the token is invalid or expired, the library automatically re-authenticates with the username and password and repeats the call once with the new token. Calls that are rejected at the same time share a single re-authentication. If the credentials were loaded from a file, the new token is written back to that file. If the repeated call is rejected as well, or the library has already re-authenticated `MAX_API_REAUTH_RETRIES` (3) times within `REAUTH_WINDOW_SECONDS` (5 minutes), a [`VeSyncTokenError`][pyvesync.utils.errors.VeSyncTokenError] is raised; re-authentication is allowed again once that window has passed. If a re-authentication fails for another reason, such as a timeout or a server error, the call raises a `VeSyncTokenError` whose cause is the login error. The current token is kept and the next rejected call tries again.

A rejected username or password raises a [`VeSyncInvalidCredentialsError`][pyvesync.utils.errors.VeSyncInvalidCredentialsError], a subclass of [`VeSyncLoginError`][pyvesync.utils.errors.VeSyncLoginError]. If that happens during an automatic re-authentication, the library stops re-authenticating and sets `enabled` to `False`: later rejected calls raise `VeSyncInvalidCredentialsError` without contacting the login API, until `login()` succeeds with valid credentials. `update()` raises it too, and `update_all_devices()` raises it after updating the other devices, while still swallowing other device errors. An application that polls with these methods can catch `VeSyncLoginError` and ask the user for new credentials.

Each re-authentication problem is logged once, not once per request. Each failed re-authentication attempt is logged at `INFO`. The final failures are logged at `ERROR`: reaching the re-authentication limit (once per window), rejected credentials stopping re-authentication, and the API rejecting the new token. `update_all_devices()` logs these errors only at debug level.

### Basic Username/Password Authentication

`login()` returns `True` or raises an exception. A rejected username or password raises `VeSyncInvalidCredentialsError`, a subclass of `VeSyncLoginError`. A server error, or a request that cannot reach the API, raises `VeSyncServerError`.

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

## Authenticator-based two-factor authentication

For accounts with an authenticator app, `login()` raises
`VeSyncMFARequiredError` when the service requests a second factor. Prompt the
user for a current code, then call `await manager.login_with_otp(code)`. The
code is used for that attempt only and is not saved. MFA login needs an active
internet connection; an invalid or expired code raises `MFAInvalidCodeError`
from `pyvesync.mfa`. Applications should never log the code or challenge.

Pass the account country when creating the manager. For example, use
`VeSync(username, password, country_code="JP")` for Japan or set `country_code="HU"` for Hungary.
Hungarian accounts use the EU app API and Japanese accounts use the US app
API for all three MFA requests with one terminal ID. Other
countries keep the account website flow followed by a regional session
exchange. An expired temporary authorization code during that exchange raises
`MFAError`. Start a fresh login instead of resubmitting the same OTP.

When an MFA account's session expires, an interactive application must ask for
a fresh code again. Applications can persist and restore session credentials
using the existing credential APIs, subject to their own secure-storage rules.

The account-service protocol was verified previously through Home Assistant;
this port has automated mock coverage but has not yet been tested live.
