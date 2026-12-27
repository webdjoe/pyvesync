# Errors and Exceptions

The `pyvesync` library parses the code provided in the API response to determine if the request was successful and a possible reason for failure.

## Contents

<!-- markdownlint-disable MD052 -->

- [ResponseInfo][pyvesync.utils.errors.ResponseInfo]
- [TwoFactorChallenge][pyvesync.utils.errors.TwoFactorChallenge]
- [TwoFactorErrorReason][pyvesync.utils.errors.TwoFactorErrorReason]
- [ErrorTypes][pyvesync.utils.errors.ErrorTypes]
- [ErrorCodes][pyvesync.utils.errors.ErrorCodes]
- [raise_api_errors][pyvesync.utils.errors.raise_api_errors]
- [VeSync Exceptions](#vesync-exceptions)
    - [VeSyncError][pyvesync.utils.errors.VeSyncError]
    - [VeSyncLoginError][pyvesync.utils.errors.VeSyncLoginError]
    - [VeSyncInvalidCredentialsError][pyvesync.utils.errors.VeSyncInvalidCredentialsError]
    - [VeSyncTwoFactorRequiredError][pyvesync.utils.errors.VeSyncTwoFactorRequiredError]
    - [VeSyncTwoFactorError][pyvesync.utils.errors.VeSyncTwoFactorError]
    - [VeSyncTokenError][pyvesync.utils.errors.VeSyncTokenError]
    - [VeSyncServerError][pyvesync.utils.errors.VeSyncServerError]
    - [VeSyncRateLimitError][pyvesync.utils.errors.VeSyncRateLimitError]
    - [VeSyncAPIResponseError][pyvesync.utils.errors.VeSyncAPIResponseError]
    - [VeSyncAPIStatusCodeError][pyvesync.utils.errors.VeSyncAPIStatusCodeError]

::: pyvesync.utils.errors
    handler: python
    options:
      toc_label: "errors Module"
      show_root_heading: false
      show_root_toc_entry: false
      show_source: false
      members: false
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.ResponseInfo
    handler: python
    options:
      parameter_headings: true
      toc_label: "ResponseInfo Class"
      show_root_heading: true
      heading_level: 2
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.TwoFactorChallenge
    handler: python
    options:
      parameter_headings: true
      toc_label: "TwoFactorChallenge Class"
      show_root_heading: true
      heading_level: 2
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.TwoFactorErrorReason
    handler: python
    options:
      parameter_headings: true
      toc_label: "TwoFactorErrorReason StrEnum"
      show_root_heading: true
      heading_level: 2
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.ErrorTypes
    handler: python
    options:
      parameter_headings: true
      toc_label: "ErrorTypes StrEnum"
      show_root_heading: true
      heading_level: 2
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.ErrorCodes
    handler: python
    options:
      parameter_headings: true
      toc_label: "ErrorCodes"
      show_root_heading: true
      heading_level: 2
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.raise_api_errors
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 2
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

## VeSync Exceptions

::: pyvesync.utils.errors.VeSyncError
    handler: python
    options:
      parameter_headings: true
      toc_label: "VeSyncError"
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.VeSyncLoginError
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.VeSyncInvalidCredentialsError
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.VeSyncTwoFactorRequiredError
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.VeSyncTwoFactorError
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.VeSyncTokenError
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.VeSyncServerError
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.VeSyncRateLimitError
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.VeSyncAPIResponseError
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"

::: pyvesync.utils.errors.VeSyncAPIStatusCodeError
    handler: python
    options:
      parameter_headings: true
      show_root_heading: true
      heading_level: 3
      show_source: true
      filters:
        - "!.*pid"
        - "!^__*"
