# Data Models

Data models are used to strongly type and verify API request and response structure. Responses are parsed into models and
request bodies are built from request models. `async_call_api()` also accepts a plain dict, and most Bypass V2 request `data` payloads are still dicts that will be migrated to models. Each module in the `pyvesync.models` package is for a specific product type or API call.

The dataclasses inherit from mashumaro's `DataClassORJSONMixin` which allows for easy serialization and deserialization of the data models, as well as providing a discriminator for subclasses.

The `bypass_models` module contains the generic request and response models for both the Bypass V1 and Bypass V2 API calls.

- [Data Models](#data-models)
  - [Data Models Module](#data-models-module)
  - [Base Models](#base-models)
  - [Bypass Models](#bypass-models)
  - [VeSync General API Models](#vesync-general-api-models)
  - [Bulb Models](#bulb-models)
  - [Fan Models](#fan-models)
  - [Humidifier Models](#humidifier-models)
  - [Outlet Models](#outlet-models)
  - [Purifier Models](#purifier-models)
  - [Switch Models](#switch-models)
  - [Fryer Models](#fryer-models)
  - [Thermostat Models](#thermostat-models)

## Data Models Module

::: pyvesync.models
    options:
        members: false
        heading_level: 3
        show_root_heading: false
        show_root_toc_entry: false

## Base Models

::: pyvesync.models.base_models
    options:
        show_signature_annotations: true
        heading_level: 3
        show_submodules: false
        signature_crossrefs: true
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## Bypass Models

::: pyvesync.models.bypass_models
    options:
        show_signature_annotations: true
        show_submodules: false
        heading_level: 3
        signature_crossrefs: true
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## VeSync General API Models

::: pyvesync.models.vesync_models
    options:
        show_signature_annotations: true
        show_submodules: false
        heading_level: 3
        signature_crossrefs: true
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## Bulb Models

::: pyvesync.models.bulb_models
    options:
        show_signature_annotations: true
        show_submodules: false
        signature_crossrefs: true
        show_root_heading: false
        heading_level: 3
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## Fan Models

::: pyvesync.models.fan_models
    options:
        show_signature_annotations: true
        show_submodules: false
        signature_crossrefs: true
        heading_level: 3
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## Humidifier Models

::: pyvesync.models.humidifier_models
    options:
        show_signature_annotations: true
        show_submodules: false
        signature_crossrefs: true
        heading_level: 3
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## Outlet Models

::: pyvesync.models.outlet_models
    options:
        show_signature_annotations: true
        show_submodules: false
        heading_level: 3
        signature_crossrefs: true
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## Purifier Models

::: pyvesync.models.purifier_models
    options:
        show_signature_annotations: true
        show_submodules: false
        heading_level: 3
        signature_crossrefs: true
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## Switch Models

::: pyvesync.models.switch_models
    options:
        show_signature_annotations: true
        show_submodules: false
        heading_level: 3
        signature_crossrefs: true
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## Fryer Models

::: pyvesync.models.fryer_models
    options:
        show_signature_annotations: true
        show_submodules: false
        heading_level: 3
        signature_crossrefs: true
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"

## Thermostat Models

::: pyvesync.models.thermostat_models
    options:
        show_signature_annotations: true
        show_submodules: false
        heading_level: 3
        signature_crossrefs: true
        show_root_heading: false
        show_category_heading: true
        show_root_toc_entry: true
        inherited_members: false
        show_source: true
        filters:
        - "!^Config$"
        - "!^__.*"
        - "!^_.*"
