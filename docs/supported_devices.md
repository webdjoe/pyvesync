# Supported Devices

The VeSync API supports a variety of devices. The following is a list of devices that are supported by the VeSync API and the `pyvesync` library. The product type is the terminology used to identify the base device type. The `pyvesync` library uses the product type to instantiate the correct device class and organize devices.

1. Bulbs
      - [ESL100][pyvesync.devices.vesyncbulb.VeSyncBulbESL100] - Etekcity Dimmable Bulb
      - [ESL100CW][pyvesync.devices.vesyncbulb.VeSyncBulbESL100CW] - Etekcity Dimmable Tunable Bulb (Cool to Warm)
      - [ESL100MC][pyvesync.devices.vesyncbulb.VeSyncBulbESL100MC] - Etekcity Multicolor Dimmable Bulb
      - [Valceno Multicolor Smart Bulb][pyvesync.devices.vesyncbulb.VeSyncBulbValcenoA19MC]
2. Outlets
      - [Etekcity 7A Round Outlet][pyvesync.devices.vesyncoutlet.VeSyncOutlet7A]
      - [Etekcity 10A Round Outlet (ESW01 / ESW03, USA / EU)][pyvesync.devices.vesyncoutlet.VeSyncOutlet10A]
      - [Etekcity 10A Round Outlet (ESW10, USA / EU)][pyvesync.devices.vesyncoutlet.VeSyncESW10USA]
      - [Etekcity 15A Rectangle Outlet][pyvesync.devices.vesyncoutlet.VeSyncOutlet15A]
      - [Etekcity 15A Outdoor Dual Outlet][pyvesync.devices.vesyncoutlet.VeSyncOutdoorPlug]
      - [BSDOG / Greensun Smart Outlet Series][pyvesync.devices.vesyncoutlet.VeSyncBSDOGPlug] - BSDOG01 / BSDOG02 (BSDOG02 on config module BS_WFBO_OTL_BSDOG02_UN uses the WHOG class)
      - [WHOGPLUG / Greensun Smart Plug][pyvesync.devices.vesyncoutlet.VeSyncOutletWHOGPlug] - WHOGPLUG / WYZYOGMINIPLUG / WYZYOG-HWPLUG16A
      - [Greensun Smart Plug (thing-model module)][pyvesync.devices.vesyncoutlet.VeSyncBSDOGPlug] - WHOGPLUG on config module WH_WFBO_OTL_S_WHOGPLUG_UN
      - [WYLDR Smart Plug][pyvesync.devices.vesyncoutlet.VeSyncBSDOGPlug] - WYLDR16A1080 / WYLDR16A1081
      - [Sagewe 15A Smart Plug][pyvesync.devices.vesyncoutlet.VeSyncOutletWHOGPlug] - F3s202-USVC
3. Switches
      - [ESWL01][pyvesync.devices.vesyncswitch.VeSyncWallSwitch] - Etekcity Wall Switch
      - [ESWL03][pyvesync.devices.vesyncswitch.VeSyncWallSwitch] - Etekcity 3-Way Switch
      - [ESWD16][pyvesync.devices.vesyncswitch.VeSyncDimmerSwitch] - Etekcity Dimmer Switch
4. Purifiers
      - [Everest Air][pyvesync.devices.vesyncpurifier.VeSyncAirBaseV2]
      - [Vital 200S/100S][pyvesync.devices.vesyncpurifier.VeSyncAirBaseV2]
      - [Core600s][pyvesync.devices.vesyncpurifier.VeSyncAirBypass]
      - [Core400s][pyvesync.devices.vesyncpurifier.VeSyncAirBypass]
      - [Core300s][pyvesync.devices.vesyncpurifier.VeSyncAirBypass]
      - [Core200S][pyvesync.devices.vesyncpurifier.VeSyncAirBypass]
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
      - [OasisMist 1000S Humidifier][pyvesync.devices.vesynchumidifier.VeSyncHumid1000S]
      - [Superior 6000S][pyvesync.devices.vesynchumidifier.VeSyncSuperior6000S] - 6L Smart Humidifier
      - [Sprout Humidifier][pyvesync.devices.vesynchumidifier.VeSyncSproutHumid]
6. Fans
      - [42" Tower Fan][pyvesync.devices.vesyncfan.VeSyncTowerFan]
      - [Pedestal Fan][pyvesync.devices.vesyncfan.VeSyncPedestalFan]
7. Air Fryers
      - [CS137][pyvesync.devices.vesynckitchen.VeSyncAirFryer158] - 3.7qt Air Fryer
      - [CS158][pyvesync.devices.vesynckitchen.VeSyncAirFryer158] - 5.8qt Air Fryer
      - [CAF-DC601S][pyvesync.devices.vesynckitchen.VeSyncTurboBlazeFryer] - TurboBlaze 6qt Air Fryer
      - [CS358-AF][pyvesync.devices.vesynckitchen.VeSyncAirFryer358] - Smart 5.8qt Air Fryer (US)
      - [CAF-P583S][pyvesync.devices.vesynckitchen.VeSyncDualBlazeFryer] - Dual Blaze 6.8qt Air Fryer
      - [CAF-TF101S][pyvesync.devices.vesynckitchen.VeSyncDualAirFryer] - Dual Air Fryer
      - [CAF-DC111S-AEU][pyvesync.devices.vesynckitchen.VeSyncDualAirFryer] - Turbo Tower Pro Smart Air Fryer
8. Thermostats
      - [Aura][pyvesync.devices.vesyncthermostat.VeSyncAuraThermostat] Thermostat

## Device Features

### Switches

Switches have minimal features, the dimmer switch is the only switch that has additional functionality.

| Device Name | Device Type | Dimmer | Plate Lighting | RGB Plate Lighting |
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
| Smart Plug Series (WHOGPLUG / BSDOG01) | ✔ | ✔ | |
| WYLDR Smart Plug (WYLDR16A1080 / WYLDR16A1081) | ✔ | ✔ | |
| Greensun Smart Plug (WHOGPLUG on WH_WFBO_OTL_S_WHOGPLUG_UN) | ✔ | ✔ | |
| Sagewe Smart Plug (F3s202-USVC) | ✔ | ✔ | |

Power stats are realtime power, voltage and energy readings from the device.
Energy history is the weekly, monthly and yearly energy usage retrieved with
`get_weekly_energy()`, `get_monthly_energy()` and `get_yearly_energy()`. Devices
without the energy history feature log a debug message and make no API call when
these methods are used.

For the WHOGPLUG and Sagewe F3s202-USVC plugs, the weekly and monthly windows
match the VeSync app: they end at the start of the current day in the account
time zone and cover the last 7 or 30 days, including today. If the account time
zone can't be loaded (for example, on Windows without the `tzdata` package), UTC
is used.

### Purifiers

| Device Name | PM2.5 | PM1.0 | PM10 | Vent Angle | Light Detection | Night Light |
| ------ | ----- | ----- | ----- | ----- | ----- | ----- |
| Everest Air | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Vital 200S | ✔ |  | | | ✔ | |
| Vital 100S | ✔ |  | | | | |
| Vital Pet Pro | ✔ |  | | | | |
| Vital Pet | ✔ |  | | | | |
| Core 300S MaxAQ / Eleva 300X | ✔ | ✔ | ✔ | | ✔ | |
| Eleva 500X | ✔ | ✔ | ✔ | | ✔ | |
| Core600s | ✔ |  | | | | |
| Core400s | ✔ |  | | | | |
| Core300s | ✔ |  | | | | |
| Core200s |  |  | | | | ✔ |
| LV-PUR131S | ✔ |  | | | | |
| LV-RH131S | ✔ |  | | | | |
| Sprout Air Purifier | ✔ |  | | | | ✔ |

### Humidifiers

| Device Name | Night Light | RGB Night Light | Warm Mist | Humidity History |
| ------ | ----- | ----- | ----- | ----- |
| Classic 200S | | | | |
| Classic 300S | ✔ | | | |
| Dual 200S | | | | |
| LV600S (LUH-A602S) | | | ✔ | ✔ |
| LV600S (LUH-A603S) | | | ✔ | |
| OasisMist 4.5L | | ✔ | ✔ | |
| OasisMist 1000S (LUH-M101S-WEUR only) | ✔ | | | |
| Superior 6000S | | | ✔ | |
| Sprout Humidifier | ✔ | | | |

The OasisMist 4.5L (`LUH-O451S-WEU`) exposes an RGB nightlight through
[`set_rgb_nightlight`][pyvesync.devices.vesynchumidifier.VeSyncHumid200300S.set_rgb_nightlight].
Other models with the same hardware may work by adding the
`HumidifierFeatures.RGB_NIGHTLIGHT` feature flag, but only the OasisMist 4.5L has
been verified.

Humidity history is the room humidity chart in the VeSync app: a reading from the
humidifier's sensor every 15 minutes, kept by VeSync for each calendar day.
[`get_humidity_history`][pyvesync.base_devices.humidifier_base.VeSyncHumidifier.get_humidity_history]
fetches 1 to 30 days into `device.state.humidity_history`. It has been verified on
the LV600S `LUH-A602S-WEUR`. Other models whose app shows the same chart may work
by adding the `HumidifierFeatures.HUMIDITY_HISTORY` feature flag.

### Fans

| Device Name | Oscillation | Multi-Axis Oscillation |
| ------ | ----- | ----- |
| 42" Tower Fan | ✔ | |
| Pedestal Fan | ✔ | ✔ |

### Air Fryers

| Device Name | Device Type | Temperature Control | Timer | Cook Modes | Preheat | Pause/Resume | Dual Chamber |
| ------ | ----- | ----- | ----- | ----- | ----- | ----- | ----- |
| Cosori 3.7qt Air Fryer | CS137 | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Cosori 5.8qt Air Fryer | CS158 | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Cosori TurboBlaze 6qt Air Fryer | CAF-DC601S | ✔ | ✔ | ✔ | ✔ | | |
| Cosori Smart 5.8qt Air Fryer (US) | CS358-AF | ✔ | ✔ | ✔ | ✔ | | |
| Cosori Dual Blaze 6.8qt Air Fryer | CAF-P583S | ✔ | ✔ | ✔ | | | |
| Cosori Dual Air Fryer | CAF-TF101S | ✔ | ✔ | ✔ | | | ✔ |
| Cosori Turbo Tower Pro Smart Air Fryer | CAF-DC111S-AEU | ✔ | ✔ | ✔ | | | ✔ |

The CAF-TF102S is mapped from the VeSync app and is pending hardware
verification. The CAF-DC111S-AEU cook and end requests are pending hardware
verification. The CS358-AF is mapped from a VeSync app packet capture; its
requests are the ones PR #557 tested on the fryer. The CAF-P583S KEU has no
packet capture and is
assumed to match the KUS. See [Air Fryers](devices/kitchen.md) for each
model's cook modes and chambers, and how to read its temperature limits.

### Thermostats

| Device Name | Device Type | Heat | Cool | Auto | Smart Auto | Emergency Heat |
| ------ | ----- | ----- | ----- | ----- | ----- | ----- |
| Aura Thermostat | LTM-A401S-WUS | ✔ | ✔ | ✔ | ✔ | ✔ |
