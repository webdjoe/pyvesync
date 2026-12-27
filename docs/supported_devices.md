# Supported Devices

The VeSync API supports a variety of devices. The following is a list of devices that are supported by the VeSync API and the `pyvesync` library. The product type is the terminology used to identify the base device type. The `pyvesync` library uses the product type to instantiate the correct device class and organize devices.

1. Bulbs
      - [ESL100][pyvesync.devices.vesyncbulb.VeSyncBulbESL100] - Etekcity Dimmable Bulb
      - [ESL100CW][pyvesync.devices.vesyncbulb.VeSyncBulbESL100CW] - Etekcity Dimmable Tunable Bulb (Cool to Warm)
      - [ESL100MC][pyvesync.devices.vesyncbulb.VeSyncBulbESL100MC] - Etekcity Multicolor Dimmable Bulb
      - [Valceno Multicolor Smart Bulb][pyvesync.devices.vesyncbulb.VeSyncBulbValcenoA19MC] - XYD0001
2. Outlets
      - [Etekcity 7A Round Outlet][pyvesync.devices.vesyncoutlet.VeSyncOutlet7A]
      - [Etekcity 10A Round Outlet (ESW01 / ESW03, USA / EU)][pyvesync.devices.vesyncoutlet.VeSyncOutlet10A]
      - [Etekcity 10A Round Outlet (ESW10, USA / EU)][pyvesync.devices.vesyncoutlet.VeSyncESW10USA]
      - [Etekcity 15A Rectangle Outlet][pyvesync.devices.vesyncoutlet.VeSyncOutlet15A]
      - [Etekcity 15A Outdoor Dual Outlet][pyvesync.devices.vesyncoutlet.VeSyncOutdoorPlug]
      - [BSDOG / Greensun Smart Outlet Series][pyvesync.devices.vesyncoutlet.VeSyncBSDOGPlug] - BSDOG01 / BSDOG02 / WYSMTOD16A / WM-PLUG / JXUK13APLUG / HWPLUG16A / FY-PLUG / HWPLUG16 (BSDOG02 on config module `BS_WFBO_OTL_BSDOG02_UN` uses the WHOG class)
      - [WHOGPLUG / Greensun Smart Plug][pyvesync.devices.vesyncoutlet.VeSyncOutletWHOGPlug] - WHOGPLUG / WYZYOGMINIPLUG / WYZYOG-HWPLUG16A
      - [Greensun Smart Plug (thing-model module)][pyvesync.devices.vesyncoutlet.VeSyncBSDOGPlug] - WHOGPLUG on config module `WH_WFBO_OTL_S_WHOGPLUG_UN`
      - [WYLDR Smart Plug][pyvesync.devices.vesyncoutlet.VeSyncBSDOGPlug] - WYLDR16A1080 / WYLDR16A1081
      - [Sagewe 15A Smart Plug][pyvesync.devices.vesyncoutlet.VeSyncOutletWHOGPlug] - F3s202-USVC
3. Switches
      - [ESWL01][pyvesync.devices.vesyncswitch.VeSyncWallSwitch] - Etekcity Wall Switch
      - [ESWL03][pyvesync.devices.vesyncswitch.VeSyncWallSwitch] - Etekcity 3-Way Switch
      - [ESWD16][pyvesync.devices.vesyncswitch.VeSyncDimmerSwitch] - Etekcity Dimmer Switch
4. Purifiers
      - [Everest Air][pyvesync.devices.vesyncpurifier.VeSyncAirBaseV2]
      - [Vital 200S/100S][pyvesync.devices.vesyncpurifier.VeSyncAirBaseV2]
      - [Core 600S][pyvesync.devices.vesyncpurifier.VeSyncAirBypass]
      - [Core 400S][pyvesync.devices.vesyncpurifier.VeSyncAirBypass]
      - [Core 300S][pyvesync.devices.vesyncpurifier.VeSyncAirBypass]
      - [Core 200S][pyvesync.devices.vesyncpurifier.VeSyncAirBypass]
      - [LV-PUR131S][pyvesync.devices.vesyncpurifier.VeSyncAir131]
      - [LV-RH131S][pyvesync.devices.vesyncpurifier.VeSyncAirRH131]
      - [Sprout Air Purifier][pyvesync.devices.vesyncpurifier.VeSyncAirSprout]
      - [Vital Pet Pro][pyvesync.devices.vesyncpurifier.VeSyncAirVitalPetPro] - LAP-P501S
      - [Vital Pet][pyvesync.devices.vesyncpurifier.VeSyncAirVitalPet] - LAP-P201S-WUS
      - [Core 300S MaxAQ / Eleva 300X][pyvesync.devices.vesyncpurifier.VeSyncAirEleva] - LAP-C341S
      - [Eleva 500X][pyvesync.devices.vesyncpurifier.VeSyncAirEleva500] - LAP-C511S
5. Humidifiers
      - [Classic 200S][pyvesync.devices.vesynchumidifier.VeSyncHumid200S] - 2L Smart Humidifier
      - [Classic 300S][pyvesync.devices.vesynchumidifier.VeSyncHumid200300S] - 3L Smart Humidifier
      - [Dual 200S][pyvesync.devices.vesynchumidifier.VeSyncHumid200300S]
      - [LV600S (LUH-A602S)][pyvesync.devices.vesynchumidifier.VeSyncHumid200300S] - 6L Smart Humidifier
      - [LV600S (LUH-A603S)][pyvesync.devices.vesynchumidifier.VeSyncLV600S] - 6L Smart Humidifier
      - [OasisMist 4.5L Humidifier][pyvesync.devices.vesynchumidifier.VeSyncHumid200300S]
      - [OasisMist 600S Humidifier][pyvesync.devices.vesynchumidifier.VeSyncHumid200300S] - LUH-O601S
      - [OasisMist 1000S Humidifier][pyvesync.devices.vesynchumidifier.VeSyncHumid1000S]
      - [Superior 6000S][pyvesync.devices.vesynchumidifier.VeSyncSuperior6000S] - 6L Smart Humidifier
      - [Sprout Humidifier][pyvesync.devices.vesynchumidifier.VeSyncSproutHumid]
6. Fans
      - [42" Tower Fan][pyvesync.devices.vesyncfan.VeSyncTowerFan]
      - [Pedestal Fan][pyvesync.devices.vesyncfan.VeSyncPedestalFan]
      - [CoreBreeze 382S Pedestal Fan][pyvesync.devices.vesyncfan.VeSyncPedestalFan]
7. Air Fryers
      - [CS137-AF][pyvesync.devices.vesynckitchen.VeSyncAirFryer158] - 3.7qt Air Fryer
      - [CS158-AF][pyvesync.devices.vesynckitchen.VeSyncAirFryer158] - 5.8qt Air Fryer
      - [CAF-DC601S][pyvesync.devices.vesynckitchen.VeSyncTurboBlazeFryer] - TurboBlaze 6qt Air Fryer
      - [CS358-AF][pyvesync.devices.vesynckitchen.VeSyncAirFryer358] - Smart 5.8qt Air Fryer (US)
      - [CAF-P583S][pyvesync.devices.vesynckitchen.VeSyncDualBlazeFryer] - Dual Blaze 6.8qt Air Fryer
      - [CAF-P583S-KEU][pyvesync.devices.vesynckitchen.VeSyncDualBlazeFryerEU] - Dual Blaze 6.8qt Air Fryer (EU)
      - [CAF-TF101S][pyvesync.devices.vesynckitchen.VeSyncDualAirFryer] - Dual Air Fryer
      - [CAF-TF102S][pyvesync.devices.vesynckitchen.VeSyncDualAirFryer] - Dual Air Fryer
      - [CAF-DC111S-AEU][pyvesync.devices.vesynckitchen.VeSyncDualAirFryer] - Turbo Tower Pro Smart Air Fryer
8. Thermostats
      - [Aura][pyvesync.devices.vesyncthermostat.VeSyncAuraThermostat] Thermostat

## Device Features

### Bulbs

| Device Name | Device Type | Dimmable | Color Temperature | Multicolor |
| :------: | :----: | :----: | :----: | :----: |
| Etekcity Dimmable Bulb | ESL100 | ✔ | | |
| Etekcity Dimmable Tunable Bulb | ESL100CW | ✔ | ✔ | |
| Etekcity Multicolor Dimmable Bulb | ESL100MC | ✔ | | ✔ |
| Valceno Multicolor Smart Bulb | XYD0001 | ✔ | ✔ | ✔ |

### Switches

Switches have minimal features, the dimmer switch is the only switch that has additional functionality.

| Device Name | Device Type | Dimmer | Indicator Light | RGB Backlight |
| :------: | :----: | :----: | :----: | :----: |
| Etekcity Wall Switch | ESWL01 | | | |
| Etekcity 3-Way Switch | ESWL03 | | | |
| Etekcity Dimmer Switch | ESWD16 | ✔ | ✔ | ✔ |

### Outlets

| Device Name | Power Stats | Energy History | Nightlight |
| :------: | :----: | :----: | :----: |
| 7A Round Outlet | ✔ | ✔ | |
| 10A Round Outlet (ESW01 / ESW03, USA / EU) | ✔ | ✔ | |
| 10A Round Outlet (ESW10, USA / EU) | | | |
| 15A Rectangle Outlet | ✔ | ✔ | ✔ |
| 15A Outdoor Dual Outlet | ✔ | ✔ | |
| BSDOG / Greensun Smart Outlet Series (BSDOG01, BSDOG02 and the other types listed above) | ✔ | ✔ | |
| Greensun Smart Plug (WHOGPLUG / WYZYOGMINIPLUG / WYZYOG-HWPLUG16A) | ✔ | ✔ | |
| WYLDR Smart Plug (WYLDR16A1080 / WYLDR16A1081) | ✔ | ✔ | |
| Greensun Smart Plug (WHOGPLUG on `WH_WFBO_OTL_S_WHOGPLUG_UN`) | ✔ | ✔ | |
| Sagewe Smart Plug (F3s202-USVC) | ✔ | ✔ | |

Power stats are realtime power, voltage and energy readings from the device.
Energy history is the weekly, monthly and yearly energy usage retrieved with
`get_weekly_energy()`, `get_monthly_energy()` and `get_yearly_energy()`. Devices
without the energy history feature log a debug message and make no API call when
these methods are used.

The Greensun, BSDOG, WYLDR and Sagewe plugs request the same weekly and monthly
windows as the VeSync app, in the account time zone. If the account time zone
can't be loaded (for example, on Windows without the `tzdata` package), UTC is
used.

- The WHOGPLUG, WYZYOGMINIPLUG, WYZYOG-HWPLUG16A and Sagewe F3s202-USVC plugs,
  and a BSDOG02 on config module `BS_WFBO_OTL_BSDOG02_UN`, use
  `getEnergyHistory`. The window ends at the start of the current day and covers
  the last 7 or 30 days, including today.
- The BSDOG01 series, the WYLDR plugs and a WHOGPLUG on config module
  `WH_WFBO_OTL_S_WHOGPLUG_UN` use `getELECConsumeByPeriod`, which returns hourly
  readings. pyvesync adds them up into the last 7 or 30 days, including today,
  as the app does.

See [Energy history](devices/outlets.md#energy-history) for the yearly history
and the totals.

### Purifiers

| Device Name | Air Quality | PM2.5 | PM1.0 | PM10 | Vent Angle | Light Detection | Night Light |
| ------ | ----- | ----- | ----- | ----- | ----- | ----- | ----- |
| Everest Air | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Vital 200S | ✔ | ✔ | | | | ✔ | |
| Vital 100S | ✔ | ✔ | | | | | |
| Vital Pet Pro | ✔ | ✔ | | | | | |
| Vital Pet | ✔ | ✔ | | | | | |
| Core 300S MaxAQ / Eleva 300X | ✔ | ✔ | ✔ | ✔ | | ✔ | |
| Eleva 500X | ✔ | ✔ | ✔ | ✔ | | ✔ | |
| Core 600S | ✔ | ✔ | | | | | |
| Core 400S | ✔ | ✔ | | | | | |
| Core 300S | ✔ | ✔ | | | | | |
| Core 200S | | | | | | | ✔ |
| LV-PUR131S | ✔ | | | | | | |
| LV-RH131S | ✔ | | | | | | |
| Sprout Air Purifier | ✔ | ✔ | ✔ | ✔ | | | ✔ |

Air Quality is the air quality level (`state.air_quality_level`). The
LV-PUR131S and LV-RH131S report only this level, not a PM2.5 value.

These settings are on the purifiers listed below only. Each has a `supports_`
property, such as `purifier.supports_buzzer`.

| Device Name | Buzzer | Self-Cleaning | AQI Light | Health Protect | Quiet Period Mode and Window |
| ------ | ----- | ----- | ----- | ----- | ----- |
| Vital Pet Pro | ✔ | ✔ | | | |
| Vital Pet | ✔ | | | | |
| Core 300S MaxAQ / Eleva 300X | | | ✔ | ✔ | |
| Eleva 500X | | | ✔ | ✔ | ✔ |

Health Protect includes turning the Quiet Period on and off. Only the Eleva
500X can also change the Quiet Period mode and window. See
[Air Purifiers](devices/air_purifiers.md) for these settings.

### Humidifiers

| Device Name | Night Light | RGB Night Light | Warm Mist | Drying Mode |
| ------ | ----- | ----- | ----- | ----- |
| Classic 200S | | | | |
| Classic 300S | ✔ | | | |
| Dual 200S (Dual200S / LUH-D301S-WEU) | | | | |
| Dual 200S (LUH-D301S-WUSR / LUH-D301S-WJP / LUH-D301S-KEUR) | | ✔ | | |
| LV600S | | | ✔ | |
| OasisMist 4.5L (LUH-O451S-WEU) | | ✔ | ✔ | |
| OasisMist 4.5L (LUH-O451S-WUS / LUH-O451S-WUSR) | | | ✔ | |
| OasisMist 600S | | | ✔ | |
| OasisMist 1000S (LUH-M101S-WEUR only) | ✔ | | | |
| Superior 6000S | | | | ✔ |
| Sprout Humidifier | ✔ | | | ✔ |

The models with an RGB night light set it with
[`set_rgb_nightlight`][pyvesync.devices.vesynchumidifier.VeSyncHumid200300S.set_rgb_nightlight].
It has been verified on the OasisMist 4.5L (`LUH-O451S-WEU`) and the Dual 200S
(`LUH-D301S-WUSR`). The VeSync app uses the same night light controls for the
`LUH-D301S-WJP` and `LUH-D301S-KEUR`, but it has not been tested on them.

### Fans

| Device Name | Oscillation | Horizontal / Vertical Oscillation | Oscillation Range | Mute |
| ------ | ----- | ----- | ----- | ----- |
| 42" Tower Fan | ✔ | | | ✔ |
| Pedestal Fan | | ✔ | ✔ | |
| CoreBreeze 382S Pedestal Fan | | ✔ (horizontal only) | ✔ | |

The Pedestal Fan oscillates on two axes, each turned on and off separately
with `toggle_horizontal_oscillation()` and `toggle_vertical_oscillation()`. Its
`toggle_oscillation()` returns `False` without a request. The CoreBreeze 382S
has only the horizontal axis: `supports_vertical_oscillation` is `False`, the
fan rejects vertical commands, and `oscillation_status` follows the horizontal
state.

### Air Fryers

| Device Name | Device Type | Temperature Control | Timer | Cook Modes | Preheat | Pause/Resume | Dual Chamber |
| ------ | ----- | ----- | ----- | ----- | ----- | ----- | ----- |
| Cosori 3.7qt Air Fryer | CS137-AF | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Cosori 5.8qt Air Fryer | CS158-AF | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Cosori TurboBlaze 6qt Air Fryer | CAF-DC601S | ✔ | ✔ | ✔ | ✔ | | |
| Cosori Smart 5.8qt Air Fryer (US) | CS358-AF | ✔ | ✔ | ✔ | ✔ | | |
| Cosori Dual Blaze 6.8qt Air Fryer | CAF-P583S | ✔ | ✔ | ✔ | | | |
| Cosori Dual Air Fryer | CAF-TF101S | ✔ | ✔ | ✔ | | | ✔ |
| Cosori Dual Air Fryer | CAF-TF102S | ✔ | ✔ | ✔ | | | ✔ |
| Cosori Turbo Tower Pro Smart Air Fryer | CAF-DC111S-AEU | ✔ | ✔ | ✔ | | ✔ | ✔ |

The CAF-TF102S is mapped from the VeSync app and is pending hardware
verification. The CS358-AF is mapped from a VeSync app packet capture; its
requests are the ones PR #557 tested on the fryer. The CAF-P583S KEU has no
packet capture. It uses the KUS requests except that `startCook` sends
`accountId`, which a hardware test on the KEU confirmed (#619). See [Air Fryers](devices/kitchen.md) for each
model's cook modes and chambers, and how to read its temperature limits.

### Thermostats

| Device Name | Device Type | Heat | Cool | Auto | Smart Auto | Emergency Heat |
| ------ | ----- | ----- | ----- | ----- | ----- | ----- |
| Aura Thermostat | LTM-A401S-WUS | ✔ | ✔ | ✔ | ✔ | ✔ |
