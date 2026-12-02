"""Etekcity Outlets."""

from __future__ import annotations

import calendar
import logging
from datetime import UTC, datetime, timedelta, tzinfo
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from typing_extensions import deprecated

from pyvesync.base_devices.outlet_base import VeSyncOutlet
from pyvesync.const import (
    ENERGY_HISTORY_DAYS_THING_MODEL,
    ENERGY_HISTORY_DECIMALS,
    ENERGY_HISTORY_OFFSET_WHOGPLUG,
    SECONDS_PER_DAY,
    STATUS_OK,
    ConnectionStatus,
    DeviceStatus,
    EnergyIntervals,
)
from pyvesync.models.base_models import RequestHeaders
from pyvesync.models.bypass_models import (
    BypassV2InnerResult,
    RequestBypassV1,
    TimerModels,
)
from pyvesync.models.outlet_models import (
    ELECConsumeMonth,
    EnergyInfo,
    Request15ADetails,
    Request15ANightlight,
    Request15AStatus,
    RequestELECConsumeByPeriod,
    RequestESW03Status,
    RequestOutdoorStatus,
    RequestWHOGYearlyEnergy,
    Response7AOutlet,
    Response15ADetails,
    ResponseBSDGO1OutletResult,
    ResponseELECConsumeByPeriod,
    ResponseEnergyResult,
    ResponseESW03Details,
    ResponseOutdoorDetails,
    ResponseWHOGResult,
    ResultELECConsumePerMonthLastYear,
    ResultESW10Details,
    Timer7AItem,
)
from pyvesync.utils.device_mixins import (
    BypassV1Mixin,
    BypassV2Mixin,
    process_bypassv1_result,
    process_bypassv2_result,
)
from pyvesync.utils.helpers import Helpers, Timer
from pyvesync.utils.logs import LibraryLogger

if TYPE_CHECKING:
    from pyvesync import VeSync
    from pyvesync.device_map import OutletMap
    from pyvesync.models.outlet_models import ELECConsumeRecord
    from pyvesync.models.vesync_models import ResponseDeviceDetailsModel

logger = logging.getLogger(__name__)


def energy_history_bounds(now: datetime, offset: int) -> tuple[int, int]:
    """Return the `fromDay` and `toDay` values for a `getEnergyHistory` request.

    This matches the VeSync app. `toDay` is midnight UTC on the local calendar
    date, found by adding the time zone's standard UTC offset (without daylight
    saving time) to the current time. `fromDay` is `offset` seconds earlier.

    Because the app ignores daylight saving time, between 00:00 and 01:00 local
    time during DST the date is still the previous day. That is kept on purpose.

    Args:
        now (datetime): The current time, timezone-aware.
        offset (int): Seconds between `fromDay` and `toDay`.

    Returns:
        tuple[int, int]: `(fromDay, toDay)` as epoch seconds.
    """
    standard_offset = (now.utcoffset() or timedelta(0)) - (now.dst() or timedelta(0))
    local_ts = int(now.timestamp()) + int(standard_offset.total_seconds())
    to_day = local_ts - local_ts % SECONDS_PER_DAY
    return to_day - offset, to_day


def thing_model_energy_bounds(now: datetime, days: int) -> tuple[int, int]:
    """Return the `startTs` and `endTs` values for a `getELECConsumeByPeriod` request.

    This matches the VeSync app (APK `ss1.i1.x2`). `startTs` is local midnight
    today minus `days - 1` steps of 86400 seconds, and `endTs` is now. The steps are
    fixed seconds, so across a daylight saving change `startTs` is not a local
    midnight. The app does the same.

    Args:
        now (datetime): The current time, timezone-aware.
        days (int): Days in the history: 7 for the week, 30 for the month.

    Returns:
        tuple[int, int]: `(startTs, endTs)` as epoch seconds.
    """
    today_start = int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
    return today_start - (days - 1) * SECONDS_PER_DAY, int(now.timestamp())


def thing_model_daily_energy(
    records: list[ELECConsumeRecord], today_start: int, days: int
) -> ResponseEnergyResult:
    """Sum hourly `getELECConsumeByPeriod` records into days, as the VeSync app does.

    This follows the app's `ss1.i1.z1`:

    - Day `n` starts at `today_start - n * 86400`, for `n` in `range(days)`, newest
      first.
    - A record counts for the day that starts before its `recordTimeStamp` and ends
      at or after it. The app treats the timestamp as the end of the hour, so a
      record stamped exactly at local midnight counts for the day before.
    - Records at or before the start of the oldest day are dropped. The request
      window starts there, so the server's first record is always dropped.
    - Each day is rounded to 4 decimals, and the total is the sum of the days.

    Args:
        records (list[ELECConsumeRecord]): The hourly records.
        today_start (int): Local midnight today, as epoch seconds.
        days (int): Days in the history: 7 for the week, 30 for the month.

    Returns:
        ResponseEnergyResult: The daily `energyInfos` (kWh) and `totalEnergy`. The
            response has no cost data, so `money` and the other fields stay None.
    """
    totals = [0.0] * days
    for record in records:
        if record.recordTimeStamp > today_start:
            day = 0
        else:
            day = (today_start - record.recordTimeStamp) // SECONDS_PER_DAY + 1
        if day < days:
            totals[day] += record.electricalEnergy
    daily = [round(total, ENERGY_HISTORY_DECIMALS) for total in totals]
    energy_infos = [
        EnergyInfo(timestamp=today_start - n * SECONDS_PER_DAY, energyKWH=energy)
        for n, energy in enumerate(daily)
    ]
    return ResponseEnergyResult(
        energyInfos=energy_infos, totalEnergy=energy_history_total(energy_infos)
    )


def energy_history_total(energy_infos: list[EnergyInfo]) -> float:
    """Return the total energy (kWh) of an energy history, rounded to 4 decimals.

    The total is the plain sum of the days or months in the history. The WHOG
    `getEnergyHistory` and `getELECConsumePerMonthLastYear` responses carry no energy
    total (`total` in `getEnergyHistory` is the number of days), so pyvesync adds up
    the values the API returned.

    Args:
        energy_infos (list[EnergyInfo]): The days or months of the history.

    Returns:
        float: The total energy in kWh, 0 for an empty history.
    """
    return round(sum(info.energyKWH for info in energy_infos), ENERGY_HISTORY_DECIMALS)


class VeSyncOutlet7A(VeSyncOutlet):
    """Etekcity 7A Round Outlet Class.

    Args:
        details (ResponseDeviceDetailsModel): The device details.
        manager (VeSync): The VeSync manager.
        feature_map (OutletMap): The feature map for the device.

    Attributes:
        state (OutletState): The state of the outlet.
        last_response (ResponseInfo): Last response from API call.
        device_status (str): Device status.
        connection_status (str): Connection status.
        manager (VeSync): Manager object for API calls.
        device_name (str): Name of device.
        device_image (str): URL for device image.
        cid (str): Device ID.
        connection_type (str): Connection type of device.
        device_type (str): Type of device.
        type (str): Type of device.
        uuid (str): UUID of device, not always present.
        config_module (str): Configuration module of device.
        mac_id (str): MAC ID of device.
        current_firm_version (str): Current firmware version of device.
        device_region (str): Region of device. (US, EU, etc.)
        pid (str): Product ID of device, pulled by some devices on update.
        sub_device_no (int): Sub-device number of device.
        product_type (str): Product type of device.
        features (dict): Features of device.
    """

    __slots__ = ()

    def __init__(
        self, details: ResponseDeviceDetailsModel, manager: VeSync, feature_map: OutletMap
    ) -> None:
        """Initialize Etekcity 7A round outlet class."""
        self.request_keys: list[str] = []
        super().__init__(details, manager, feature_map)

    def _build_headers(self) -> dict:
        """Build 7A Outlet Request Headers."""
        headers = RequestHeaders.copy()
        headers.update(
            {
                'tz': self.manager.time_zone,
                'tk': self.manager.token,
                'accountid': self.manager.account_id,
            }
        )
        return headers

    async def get_details(self) -> None:
        r_dict, _ = await self.manager.async_call_api(
            '/v1/device/' + self.cid + '/detail',
            'get',
            headers=self._build_headers(),
        )

        if not isinstance(r_dict, dict):
            LibraryLogger.error_device_response_content(
                logger,
                self,
                'get_details',
                'Response is not valid JSON',
            )
            return

        if 'error' in r_dict:
            _ = Helpers.process_dev_response(logger, 'get_details', self, r_dict)
            return
        self.state.update_ts()
        resp_model = Response7AOutlet.from_dict(r_dict)
        self.state.connection_status = ConnectionStatus.ONLINE
        self.state.device_status = resp_model.deviceStatus
        self.state.active_time = resp_model.activeTime
        self.state.energy = resp_model.energy
        self.state.power = self.parse_energy_detail(resp_model.power)
        self.state.voltage = self.parse_energy_detail(resp_model.voltage)

    @staticmethod
    def parse_energy_detail(energy: str | float) -> float:
        """Parse energy details to be compatible with new and old firmware."""
        try:
            if isinstance(energy, str) and ':' in energy:
                power = round(float(Helpers.calculate_hex(energy)), 2)
            else:
                power = float(energy)
        except ValueError:
            logger.warning('Error parsing power response - %s', energy)
            power = 0
        return power

    async def toggle_switch(self, toggle: bool | None = None) -> bool:
        if toggle is None:
            toggle = self.state.device_status != DeviceStatus.ON
        toggle_str = DeviceStatus.ON if toggle else DeviceStatus.OFF
        r_dict, status_code = await self.manager.async_call_api(
            f'/v1/wifi-switch-1.3/{self.cid}/status/{toggle_str}',
            'put',
            headers=Helpers.req_legacy_headers(self.manager),
        )

        if status_code != STATUS_OK:
            LibraryLogger.error_device_response_content(
                logger,
                self,
                'toggle_switch',
                'Response code is not 200',
            )
            return False

        if isinstance(r_dict, dict) and 'error' in r_dict:
            _ = Helpers.process_dev_response(logger, 'toggle_switch', self, r_dict)
            return False

        self.state.update_ts()
        self.state.device_status = toggle_str
        self.state.connection_status = ConnectionStatus.ONLINE
        return True

    async def get_timer(self) -> None:
        r_dict, status_code = await self.manager.async_call_api(
            f'/v2/device/{self.cid}/timer',
            'get',
            headers=Helpers.req_legacy_headers(self.manager),
        )
        if not r_dict or status_code != STATUS_OK:
            logger.debug('No timer set.')
            self.state.timer = None
            return
        if isinstance(r_dict, list) and len(r_dict) > 0:
            timer_model = Helpers.model_maker(logger, Timer7AItem, 'get_timer', r_dict[0])
            if timer_model is None:
                self.state.timer = None
                return
            self.state.timer = Timer(
                timer_duration=int(timer_model.counterTimer),
                id=int(timer_model.timerID),
                action=timer_model.action,
            )
            if timer_model.timerStatus == 'off':
                self.state.timer.pause()
            return
        self.state.timer = None

    async def set_timer(self, duration: int, action: str | None = None) -> bool:
        if action is None:
            action = (
                DeviceStatus.ON
                if self.state.device_status == DeviceStatus.OFF
                else DeviceStatus.OFF
            )
        if not isinstance(action, str) or action not in [
            DeviceStatus.ON,
            DeviceStatus.OFF,
        ]:
            logger.error('Invalid action for timer - %s', action)
            return False
        update_dict = {
            'action': action,
            'counterTimer': duration,
            'timerStatus': 'start',
            'conflictAwayIds': [],
            'conflictScheduleIds': [],
            'conflictTimerIds': [],
        }
        r_dict, status_code = await self.manager.async_call_api(
            f'/v2/device/{self.cid}/timer',
            'post',
            headers=Helpers.req_legacy_headers(self.manager),
            json_object=update_dict,
        )
        if status_code != STATUS_OK or not isinstance(r_dict, dict):
            logger.warning('Failed to set timer for %s.', self.device_name)
            return False

        if 'error' in r_dict:
            logger.warning('Error in response: %s', r_dict['error'])
            return False

        result_model = Helpers.model_maker(
            logger, TimerModels.ResultV1SetTimer, 'set_timer', r_dict, self
        )
        if result_model is None:
            logger.warning('Failed to set timer.')
            return False
        if result_model.timerID == '':
            logger.warning('Unable to set timer.')
            if result_model.conflictTimerIds:
                logger.warning(
                    'Conflicting timer IDs - %s', result_model.conflictTimerIds
                )
            return False
        self.state.timer = Timer(duration, action, int(result_model.timerID))
        return True

    async def clear_timer(self) -> bool:
        if self.state.timer is None:
            logger.debug('No timer set, nothing to clear, run get_timer().')
            return False
        _, status_code = await self.manager.async_call_api(
            f'/v2/device/{self.cid}/timer/{self.state.timer.id}',
            'delete',
            headers=Helpers.req_legacy_headers(self.manager),
        )
        if status_code != STATUS_OK:
            return False
        self.state.timer = None
        return True


class VeSyncOutlet10A(BypassV1Mixin, VeSyncOutlet):
    """Etekcity 10A ESW01 and ESW03 Round Outlets.

    Args:
        details (ResponseDeviceDetailsModel): The device details.
        manager (VeSync): The VeSync manager.
        feature_map (OutletMap): The feature map for the device.

    Attributes:
        state (OutletState): The state of the outlet.
        last_response (ResponseInfo): Last response from API call.
        device_status (str): Device status.
        connection_status (str): Connection status.
        manager (VeSync): Manager object for API calls.
        device_name (str): Name of device.
        device_image (str): URL for device image.
        cid (str): Device ID.
        connection_type (str): Connection type of device.
        device_type (str): Type of device.
        type (str): Type of device.
        uuid (str): UUID of device, not always present.
        config_module (str): Configuration module of device.
        mac_id (str): MAC ID of device.
        current_firm_version (str): Current firmware version of device.
        device_region (str): Region of device. (US, EU, etc.)
        pid (str): Product ID of device, pulled by some devices on update.
        sub_device_no (int): Sub-device number of device.
        product_type (str): Product type of device.
        features (dict): Features of device.
    """

    __slots__ = ()

    def __init__(
        self, details: ResponseDeviceDetailsModel, manager: VeSync, feature_map: OutletMap
    ) -> None:
        """Initialize 10A outlet class."""
        super().__init__(details, manager, feature_map)

    async def get_details(self) -> None:
        r_dict = await self.call_bypassv1_api(
            RequestBypassV1, method='deviceDetail', endpoint='deviceDetail'
        )
        r = process_bypassv1_result(
            self, logger, 'get_details', r_dict, ResponseESW03Details
        )
        if r is None:
            return

        self.state.device_status = DeviceStatus(r.deviceStatus)
        self.state.connection_status = ConnectionStatus(r.connectionStatus)
        self.state.energy = r.energy or 0
        self.state.power = r.power or 0
        self.state.voltage = r.voltage or 0

    async def toggle_switch(self, toggle: bool | None = None) -> bool:
        if toggle is None:
            toggle = self.state.device_status != DeviceStatus.ON
        toggle_str = DeviceStatus.ON if toggle else DeviceStatus.OFF
        update_dict = {'status': toggle_str.value}
        response = await self.call_bypassv1_api(
            RequestESW03Status,
            update_dict=update_dict,
            method='deviceStatus',
            endpoint='deviceStatus',
        )
        r_dict = Helpers.process_dev_response(logger, 'toggle_switch', self, response)
        if r_dict is None:
            return False

        self.state.device_status = toggle_str
        self.state.connection_status = ConnectionStatus.ONLINE
        return True


class VeSyncOutlet15A(BypassV1Mixin, VeSyncOutlet):
    """Class for Etekcity 15A Rectangular Outlets.

    Args:
        details (ResponseDeviceDetailsModel): The device details.
        manager (VeSync): The VeSync manager.
        feature_map (OutletMap): The feature map for the device.

    Attributes:
        state (OutletState): The state of the outlet.
        last_response (ResponseInfo): Last response from API call.
        device_status (str): Device status.
        connection_status (str): Connection status.
        manager (VeSync): Manager object for API calls.
        device_name (str): Name of device.
        device_image (str): URL for device image.
        cid (str): Device ID.
        connection_type (str): Connection type of device.
        device_type (str): Type of device.
        type (str): Type of device.
        uuid (str): UUID of device, not always present.
        config_module (str): Configuration module of device.
        mac_id (str): MAC ID of device.
        current_firm_version (str): Current firmware version of device.
        device_region (str): Region of device. (US, EU, etc.)
        pid (str): Product ID of device, pulled by some devices on update.
        sub_device_no (int): Sub-device number of device.
        product_type (str): Product type of device.
        features (dict): Features of device.
    """

    __slots__ = ()

    def __init__(
        self, details: ResponseDeviceDetailsModel, manager: VeSync, feature_map: OutletMap
    ) -> None:
        """Initialize 15A rectangular outlets."""
        super().__init__(details, manager, feature_map)

    async def get_details(self) -> None:
        r_dict = await self.call_bypassv1_api(
            Request15ADetails, method='deviceDetail', endpoint='deviceDetail'
        )

        r = Helpers.process_dev_response(logger, 'get_details', self, r_dict)
        if r is None:
            return

        resp_model = Response15ADetails.from_dict(r)
        result = resp_model.result
        self.state.device_status = result.deviceStatus
        self.state.connection_status = result.connectionStatus
        self.state.nightlight_status = result.nightLightStatus
        self.state.nightlight_brightness = result.nightLightBrightness
        self.state.nightlight_automode = result.nightLightAutoMode
        self.state.active_time = result.activeTime
        self.state.power = result.power or 0
        self.state.voltage = result.voltage or 0
        self.state.energy = result.energy or 0

    async def toggle_switch(self, toggle: bool | None = None) -> bool:
        if toggle is None:
            toggle = self.state.device_status != DeviceStatus.ON
        toggle_str = DeviceStatus.ON if toggle else DeviceStatus.OFF
        r_dict = await self.call_bypassv1_api(
            Request15AStatus,
            update_dict={'status': toggle_str},
            method='deviceStatus',
            endpoint='deviceStatus',
        )
        response = Helpers.process_dev_response(logger, 'toggle_switch', self, r_dict)
        if response is None:
            return False

        self.state.device_status = toggle_str
        self.state.connection_status = ConnectionStatus.ONLINE
        return True

    async def set_nightlight_state(self, mode: str) -> bool:
        """Set nightlight state for 15A Outlets."""
        if mode.lower() not in self.nightlight_modes:
            logger.error('Invalid nightlight mode - %s', mode)
            return False
        mode = mode.lower()
        r_dict = await self.call_bypassv1_api(
            Request15ANightlight,
            update_dict={'mode': mode},
            method='outletNightLightCtl',
            endpoint='outletNightLightCtl',
        )

        response = Helpers.process_dev_response(
            logger, 'set_nightlight_state', self, r_dict
        )
        if response is None:
            return False

        self.state.nightlight_status = mode
        self.state.connection_status = ConnectionStatus.ONLINE
        return True

    async def get_timer(self) -> None:
        method = 'getTimers'
        endpoint = f'/timer/{method}'
        r_dict = await self.call_bypassv1_api(
            Request15ADetails, method=method, endpoint=endpoint
        )
        result_model = process_bypassv1_result(
            self, logger, 'get_timer', r_dict, TimerModels.ResultV1GetTimer
        )
        if result_model is None:
            return
        timers = result_model.timers
        if not isinstance(timers, list) or len(timers) == 0:
            self.state.timer = None
            return
        timer = timers[0]
        if not isinstance(timer, TimerModels.TimerItemV1):
            logger.warning('Invalid timer model - %s', timer)
            return
        self.state.timer = Timer(
            timer_duration=int(timer.counterTimer),
            id=int(timer.timerID),
            action=timer.action,
        )

    async def set_timer(self, duration: int, action: str | None = None) -> bool:
        if action is None:
            action = (
                DeviceStatus.ON
                if self.state.device_status == DeviceStatus.OFF
                else DeviceStatus.OFF
            )
        if not action not in [DeviceStatus.ON, DeviceStatus.OFF]:
            logger.error('Invalid action for timer - %s', action)
            return False
        update_dict = {
            'action': action,
            'counterTime': str(duration),
        }
        r_dict = await self.call_bypassv1_api(
            TimerModels.RequestV1SetTime,
            update_dict=update_dict,
            method='addTimer',
            endpoint='timer/addTimer',
        )
        result_model = process_bypassv1_result(
            self, logger, 'set_timer', r_dict, TimerModels.ResultV1SetTimer
        )
        if result_model is None:
            return False
        self.state.timer = Timer(duration, action, int(result_model.timerID))
        return True

    async def clear_timer(self) -> bool:
        if self.state.timer is None:
            logger.debug('No timer set, nothing to clear, run get_timer().')
            return False
        if self.state.timer.time_remaining == 0:
            logger.debug('Timer already ended.')
            self.state.timer = None
            return True
        r_dict = await self.call_bypassv1_api(
            TimerModels.RequestV1ClearTimer,
            {'timerId': str(self.state.timer.id)},
            method='deleteTimer',
            endpoint='timer/deleteTimer',
        )
        r_dict = Helpers.process_dev_response(logger, 'clear_timer', self, r_dict)
        if r_dict is None:
            if (
                self.last_response is not None
                and self.last_response.name == 'TIMER_NOT_EXISTS'
            ):
                self.state.timer = None
            return False
        self.state.timer = None
        return True


class VeSyncOutdoorPlug(BypassV1Mixin, VeSyncOutlet):
    """Class to hold Etekcity outdoor outlets.

    Args:
        details (ResponseDeviceDetailsModel): The device details.
        manager (VeSync): The VeSync manager.
        feature_map (OutletMap): The feature map for the device.

    Attributes:
        state (OutletState): The state of the outlet.
        last_response (ResponseInfo): Last response from API call.
        device_status (str): Device status.
        connection_status (str): Connection status.
        manager (VeSync): Manager object for API calls.
        device_name (str): Name of device.
        device_image (str): URL for device image.
        cid (str): Device ID.
        connection_type (str): Connection type of device.
        device_type (str): Type of device.
        type (str): Type of device.
        uuid (str): UUID of device, not always present.
        config_module (str): Configuration module of device.
        mac_id (str): MAC ID of device.
        current_firm_version (str): Current firmware version of device.
        device_region (str): Region of device. (US, EU, etc.)
        pid (str): Product ID of device, pulled by some devices on update.
        sub_device_no (int): Sub-device number of device.
        product_type (str): Product type of device.
        features (dict): Features of device.
    """

    __slots__ = ()

    def __init__(
        self, details: ResponseDeviceDetailsModel, manager: VeSync, feature_map: OutletMap
    ) -> None:
        """Initialize Etekcity Outdoor Plug class."""
        super().__init__(details, manager, feature_map)

    async def get_details(self) -> None:
        r_dict = await self.call_bypassv1_api(
            Request15ADetails, method='deviceDetail', endpoint='deviceDetail'
        )
        r = Helpers.process_dev_response(logger, 'get_details', self, r_dict)
        if r is None:
            return

        resp_model = ResponseOutdoorDetails.from_dict(r)
        self.state.connection_status = resp_model.result.connectionStatus
        self.state.energy = resp_model.result.energy
        self.state.power = resp_model.result.power
        self.state.voltage = resp_model.result.voltage
        self.state.active_time = resp_model.result.activeTime
        for outlet in resp_model.result.subDevices:
            if not isinstance(self.sub_device_no, float):
                continue
            if int(self.sub_device_no) == int(outlet.subDeviceNo):
                self.state.device_status = outlet.subDeviceStatus

    @deprecated('Use toggle_switch(toggle: bool | None) instead')
    async def toggle(self, status: str) -> bool:
        """Deprecated - use toggle_switch()."""
        toggle = status != DeviceStatus.ON
        return await self.toggle_switch(toggle)

    async def toggle_switch(self, toggle: bool | None = None) -> bool:
        if toggle is None:
            toggle = self.state.device_status != DeviceStatus.ON
        status = DeviceStatus.ON if toggle else DeviceStatus.OFF

        r_dict = await self.call_bypassv1_api(
            RequestOutdoorStatus,
            update_dict={'switchNo': self.sub_device_no, 'status': status},
            method='deviceStatus',
            endpoint='deviceStatus',
        )

        response = Helpers.process_dev_response(logger, 'toggle', self, r_dict)
        if response is None:
            return False

        self.state.device_status = status
        self.state.connection_status = ConnectionStatus.ONLINE
        return True

    async def get_timer(self) -> None:
        method = 'getTimers'
        endpoint = f'/timer/{method}'
        r_dict = await self.call_bypassv1_api(
            TimerModels.RequestV1GetTimer,
            {'switchNo': self.sub_device_no},
            method=method,
            endpoint=endpoint,
        )
        result_model = process_bypassv1_result(
            self, logger, 'get_timer', r_dict, TimerModels.ResultV1GetTimer
        )
        if result_model is None:
            return
        timers = result_model.timers
        if not isinstance(timers, list) or len(timers) == 0:
            self.state.timer = None
            return
        if len(timers) > 1:
            logger.debug(
                (
                    (
                        'Multiple timers found - %s, this method '
                        'will only return the most recent timer created.'
                    ),
                ),
                timers,
            )
        timer = timers[0]
        if not isinstance(timer, TimerModels.TimerItemV1):
            logger.warning('Invalid timer model - %s', timer)
            return
        self.state.timer = Timer(
            timer_duration=int(timer.counterTimer),
            id=int(timer.timerID),
            action=timer.action,
        )

    async def set_timer(self, duration: int, action: str | None = None) -> bool:
        if action is None:
            action = (
                DeviceStatus.ON
                if self.state.device_status == DeviceStatus.OFF
                else DeviceStatus.OFF
            )
        if not isinstance(action, str) or action not in [
            DeviceStatus.ON,
            DeviceStatus.OFF,
        ]:
            logger.error('Invalid action for timer - %s', action)
            return False
        update_dict = {
            'action': action,
            'counterTime': str(duration),
            'switchNo': self.sub_device_no,
        }
        r_dict = await self.call_bypassv1_api(
            TimerModels.RequestV1SetTime,
            update_dict=update_dict,
            method='addTimer',
            endpoint='timer/addTimer',
        )
        result_model = process_bypassv1_result(
            self, logger, 'set_timer', r_dict, TimerModels.ResultV1SetTimer
        )
        if result_model is None:
            return False
        self.state.timer = Timer(duration, action, int(result_model.timerID))
        return True

    async def clear_timer(self) -> bool:
        if self.state.timer is None:
            logger.debug('No timer set, nothing to clear, run get_timer().')
            return False
        if self.state.timer.time_remaining == 0:
            logger.debug('Timer already ended.')
            self.state.timer = None
            return True
        r_dict = await self.call_bypassv1_api(
            TimerModels.RequestV1ClearTimer,
            {'timerId': str(self.state.timer.id)},
            method='deleteTimer',
            endpoint='timer/deleteTimer',
        )
        r_dict = Helpers.process_dev_response(logger, 'clear_timer', self, r_dict)
        if r_dict is None:
            return False
        self.state.timer = None
        return True


class VeSyncOutletWHOGPlug(BypassV2Mixin, VeSyncOutlet):
    """VeSync WHOG smart plug.

    Used by the Greensun WHOGPLUG, WYZYOGMINIPLUG and WYZYOG-HWPLUG16A (PE-01E)
    and the Sagewe 15A smart plug (F3s202-USVC), which share the same Bypass V2
    API. A WHOGPLUG on config module `WH_WFBO_OTL_S_WHOGPLUG_UN` uses
    `VeSyncBSDOGPlug` instead, and a BSDOG02 on `BS_WFBO_OTL_BSDOG02_UN` uses this
    class.

    Weekly and monthly energy history use `getEnergyHistory` with day-aligned
    `fromDay`/`toDay` bounds, computed in the account time zone the same way as
    the VeSync app (see `energy_history_bounds`). Yearly energy history uses
    `getELECConsumePerMonthLastYear`.

    Args:
        details (ResponseDeviceDetailsModel): The device details.
        manager (VeSync): The VeSync manager.
        feature_map (OutletMap): The feature map for the device.

    Attributes:
        state (OutletState): The state of the outlet.
        last_response (ResponseInfo): Last response from API call.
        device_status (str): Device status.
        connection_status (str): Connection status.
        manager (VeSync): Manager object for API calls.
        device_name (str): Name of device.
        device_image (str): URL for device image.
        cid (str): Device ID.
        connection_type (str): Connection type of device.
        device_type (str): Type of device.
        type (str): Type of device.
        uuid (str): UUID of device, not always present.
        config_module (str): Configuration module of device.
        mac_id (str): MAC ID of device.
        current_firm_version (str): Current firmware version of device.
        device_region (str): Region of device. (US, EU, etc.)
        pid (str): Product ID of device, pulled by some devices on update.
        sub_device_no (int): Sub-device number of device.
        product_type (str): Product type of device.
        features (dict): Features of device.
    """

    __slots__ = ()

    def __init__(
        self, details: ResponseDeviceDetailsModel, manager: VeSync, feature_map: OutletMap
    ) -> None:
        """Initialize BSDGO1 smart plug class."""
        super().__init__(details, manager, feature_map)

    async def _bypass_v1_api_helper(
        self,
        request_model: type[RequestBypassV1],
        update_dict: dict | None = None,
        method: str = 'bypass',
    ) -> dict | None:
        """Send ByPass V1 API request.

        This uses the `_build_request` method to send API requests to the Bypass V1 API.

        Args:
            request_model (type[RequestBypassV1]): The request model to use.
            update_dict (dict): Additional keys to add on.
            method (str): The method to use in the outer body.

        Returns:
            bytes: The response from the API request.
        """
        keys = BypassV1Mixin.request_keys
        body = Helpers.get_defaultvalues_attributes(keys)
        body.update(Helpers.get_manager_attributes(self.manager, keys))
        body.update(Helpers.get_device_attributes(self, keys))
        body['method'] = method
        body.update(update_dict or {})
        model_instance = request_model.from_dict(body)
        url_path = '/cloud/v1/outlet/getELECConsumePerMonthLastYear'
        resp_dict, _ = await self.manager.async_call_api(
            url_path, 'post', model_instance, Helpers.req_header_bypass()
        )

        return resp_dict

    def _set_state(self, resp_model: BypassV2InnerResult) -> None:
        """Set the state of the WHOGPLUG outlet from the response model."""
        if not isinstance(resp_model, ResponseWHOGResult):
            logger.debug('Invalid response model for _set_state: %s', type(resp_model))
            return
        self.state.device_status = DeviceStatus.from_int(resp_model.enabled)
        self.state.connection_status = ConnectionStatus.ONLINE
        self.state.voltage = resp_model.voltage
        self.state.power = resp_model.power
        self.state.energy = resp_model.energy
        self.state.current = resp_model.current
        self.state.voltageUpperThreshold = resp_model.highestVoltage
        self.state.protectionStatus = 'on' if resp_model.voltagePtStatus else 'off'

    async def get_details(self) -> None:
        r_dict = await self.call_bypassv2_api('getOutletStatus')

        resp_model = process_bypassv2_result(
            self, logger, 'get_details', r_dict, ResponseWHOGResult
        )
        if resp_model is None:
            logger.debug('Error getting %s details', self.device_name)
            self.state.connection_status = ConnectionStatus.OFFLINE
            return

        self._set_state(resp_model)

    async def toggle_switch(self, toggle: bool | None = None) -> bool:
        if toggle is None:
            toggle = self.state.device_status != DeviceStatus.ON
        payload_data = {
            'id': 0,
            'enabled': toggle,
        }
        r_dict = await self.call_bypassv2_api(
            payload_method='setSwitch',
            data=payload_data,
        )
        r = Helpers.process_dev_response(logger, 'toggle_switch', self, r_dict)
        if r is None:
            return False

        self.state.device_status = DeviceStatus.ON if toggle else DeviceStatus.OFF
        self.state.connection_status = ConnectionStatus.ONLINE
        return True

    def _energy_time_zone(self) -> tzinfo:
        """Return the account time zone, or UTC if it cannot be loaded.

        The VeSync app uses the device's time zone. pyvesync has no per-device
        time zone, so the account time zone (`manager.time_zone`) is used.
        """
        try:
            return ZoneInfo(self.manager.time_zone)
        except (ZoneInfoNotFoundError, ValueError):
            logger.debug(
                'Time zone %s not found, using UTC for energy history',
                self.manager.time_zone,
            )
            return UTC

    async def _get_energy_history(self, history_interval: str | EnergyIntervals) -> None:
        """Get weekly, monthly or yearly energy history for the outlet.

        The days are stored as the API returns them. `totalEnergy` is their sum
        (`energy_history_total`), because the response has no energy total.
        """
        if not self.supports_energy_history:
            logger.debug('Device does not support energy history.')
            return
        if history_interval not in self._energy_intervals:
            logger.error('Invalid energy history interval - %s', history_interval)
            return
        if not isinstance(history_interval, EnergyIntervals):
            history_interval = EnergyIntervals(history_interval)

        if history_interval == EnergyIntervals.YEAR:
            await self.get_yearly_energy()
            return

        from_day, to_day = energy_history_bounds(
            datetime.now(self._energy_time_zone()),
            ENERGY_HISTORY_OFFSET_WHOGPLUG[history_interval],
        )
        payload_data = {
            'fromDay': from_day,
            'toDay': to_day,
        }
        r_dict = await self.call_bypassv2_api('getEnergyHistory', data=payload_data)
        result_model = process_bypassv2_result(
            self, logger, '_get_energy_history', r_dict, ResponseEnergyResult
        )
        if result_model is None:
            return
        result_model.totalEnergy = energy_history_total(result_model.energyInfos)
        match history_interval:
            case EnergyIntervals.WEEK:
                self.state.weekly_history = result_model
            case EnergyIntervals.MONTH:
                self.state.monthly_history = result_model
        logger.debug('Energy history for %s updated', self.device_name)

    async def get_yearly_energy(self) -> None:
        """Get yearly energy for WHOG outlet.

        The months are stored as the API returns them. `totalEnergy` is their sum
        (`energy_history_total`), because the response has no energy total.

        If the response or any month in it is malformed, the error is logged and the
        stored yearly history is kept, so a partial year is never stored.
        """
        if not self.supports_energy_history:
            logger.debug('Device does not support energy history.')
            return
        r_dict = await self._bypass_v1_api_helper(
            RequestWHOGYearlyEnergy, method='getELECConsumePerMonthLastYear'
        )
        r_dict = Helpers.process_dev_response(logger, 'get_yearly_energy', self, r_dict)
        if r_dict is None:
            return
        result = r_dict.get('result')
        if not isinstance(result, dict):
            LibraryLogger.error_device_response_content(
                logger, self, 'get_yearly_energy', f'result is not an object: {result!r}'
            )
            return
        result_model = Helpers.model_maker(
            logger, ResultELECConsumePerMonthLastYear, 'get_yearly_energy', result, self
        )
        if result_model is None:
            return
        history = self._process_yearly_model(result_model.ELECConsumeList)
        if history is None:
            return
        self.state.yearly_history = history
        logger.debug('Last year energy for %s updated', self.device_name)

    def _process_yearly_model(
        self, months: list[ELECConsumeMonth]
    ) -> ResponseEnergyResult | None:
        """Build the yearly energy history from the months of the response.

        Each month is stamped 23:59:59 UTC on its last day. Returns None, after
        logging, if a month is not a valid `YYYY-MM`.
        """
        energy_infos: list[EnergyInfo] = []
        for item in months:
            try:
                year, month = map(int, item.month.split('-'))
                last_day = calendar.monthrange(year, month)[1]
                month_end = datetime(year, month, last_day, 23, 59, 59, tzinfo=UTC)
            except ValueError:
                LibraryLogger.error_device_response_content(
                    logger, self, 'get_yearly_energy', f'invalid month {item.month!r}'
                )
                return None
            energy_infos.append(
                EnergyInfo(
                    timestamp=int(month_end.timestamp()), energyKWH=item.ELECConsume
                )
            )
        return ResponseEnergyResult(
            energyInfos=energy_infos, totalEnergy=energy_history_total(energy_infos)
        )


class VeSyncBSDOGPlug(VeSyncOutletWHOGPlug):
    """VeSync thing-model smart plugs.

    Used by the device types in the `BSDOG01` device map entry, the WYLDR16A1080 and
    WYLDR16A1081 smart plugs, and Greensun WHOGPLUG plugs on config module
    `WH_WFBO_OTL_S_WHOGPLUG_UN`. They read state with `getProperty` and switch with
    `setProperty`.

    Weekly and monthly energy history use `getELECConsumeByPeriod`: hourly records
    are summed into days of the account time zone, as the VeSync app does (see
    `thing_model_daily_energy`). Yearly energy history uses
    `getELECConsumePerMonthLastYear`, as on the WHOG class.

    Args:
        details (ResponseDeviceDetailsModel): The device details.
        manager (VeSync): The VeSync manager.
        feature_map (OutletMap): The feature map for the device.

    Attributes:
        state (OutletState): The state of the outlet.
        last_response (ResponseInfo): Last response from API call.
        device_status (str): Device status.
        connection_status (str): Connection status.
        manager (VeSync): Manager object for API calls.
        device_name (str): Name of device.
        device_image (str): URL for device image.
        cid (str): Device ID.
        connection_type (str): Connection type of device.
        device_type (str): Type of device.
        type (str): Type of device.
        uuid (str): UUID of device, not always present.
        config_module (str): Configuration module of device.
        mac_id (str): MAC ID of device.
        current_firm_version (str): Current firmware version of device.
        device_region (str): Region of device. (US, EU, etc.)
        pid (str): Product ID of device, pulled by some devices on update.
        sub_device_no (int): Sub-device number of device.
        product_type (str): Product type of device.
        features (dict): Features of device.

    """

    __slots__ = ()

    def __init__(
        self, details: ResponseDeviceDetailsModel, manager: VeSync, feature_map: OutletMap
    ) -> None:
        """Initialize BSDOG smart plug class."""
        super().__init__(details, manager, feature_map)

    def _set_state(self, resp_model: BypassV2InnerResult) -> None:
        """Set the state of the BSDOG outlet from the response model."""
        if not isinstance(resp_model, ResponseBSDGO1OutletResult):
            logger.debug('Invalid response model for _set_state: %s', type(resp_model))
            return
        self.state.device_status = DeviceStatus.from_int(resp_model.powerSwitch_1)
        self.state.connection_status = ConnectionStatus.ONLINE
        self.state.voltage = resp_model.realTimeVoltage
        self.state.power = resp_model.realTimePower
        self.state.energy = resp_model.electricalEnergy
        self.state.voltageUpperThreshold = resp_model.voltageUpperThreshold
        self.state.protectionStatus = resp_model.protectionStatus
        self.state.currentUpperThreshold = resp_model.currentUpperThreshold

    async def get_details(self) -> None:
        payload_data = {
            'properties': [
                'powerSwitch_1',
                'realTimeVoltage',
                'realTimePower',
                'electricalEnergy',
                'protectionStatus',
                'voltageUpperThreshold',
                'currentUpperThreshold',
                'scheduleNum',
            ]
        }

        r_dict = await self.call_bypassv2_api('getProperty', data=payload_data)

        resp_model = process_bypassv2_result(
            self, logger, 'get_details', r_dict, ResponseBSDGO1OutletResult
        )
        if resp_model is None:
            logger.debug('Error getting %s details', self.device_name)
            self.state.connection_status = ConnectionStatus.OFFLINE
            return

        self._set_state(resp_model)

    async def toggle_switch(self, toggle: bool | None = None) -> bool:
        if toggle is None:
            toggle = self.state.device_status != DeviceStatus.ON
        toggle_int = int(toggle)
        r_dict = await self.call_bypassv2_api(
            'setProperty',
            data={'powerSwitch_1': toggle_int},
            payload_update={'subDeviceNo': 0},
        )
        r = Helpers.process_dev_response(logger, 'toggle_switch', self, r_dict)
        if r is None:
            return False

        self.state.device_status = DeviceStatus.ON if toggle else DeviceStatus.OFF
        self.state.connection_status = ConnectionStatus.ONLINE
        return True

    async def _get_energy_history(self, history_interval: str | EnergyIntervals) -> None:
        """Get weekly, monthly or yearly energy history for the plug.

        Week and month use `getELECConsumeByPeriod`, the request the VeSync app sends
        to thing-model plugs. The year uses the inherited `get_yearly_energy`.
        """
        if not self.supports_energy_history:
            logger.debug('Device does not support energy history.')
            return
        if history_interval not in self._energy_intervals:
            logger.error('Invalid energy history interval - %s', history_interval)
            return
        if not isinstance(history_interval, EnergyIntervals):
            history_interval = EnergyIntervals(history_interval)

        if history_interval == EnergyIntervals.YEAR:
            await self.get_yearly_energy()
            return

        days = ENERGY_HISTORY_DAYS_THING_MODEL[history_interval]
        start_ts, end_ts = thing_model_energy_bounds(
            datetime.now(self._energy_time_zone()), days
        )
        keys = (
            'acceptLanguage',
            'accountID',
            'cid',
            'configModule',
            'debugMode',
            'timeZone',
            'token',
            'userCountryCode',
            'deviceId',
            'configModel',
        )
        body = dict(Helpers.get_defaultvalues_attributes(keys))
        body.update(Helpers.get_manager_attributes(self.manager, keys))
        body.update(Helpers.get_device_attributes(self, keys))
        body.update(
            {'method': 'getELECConsumeByPeriod', 'startTs': start_ts, 'endTs': end_ts}
        )
        request = RequestELECConsumeByPeriod.from_dict(body)
        r_dict, _ = await self.manager.async_call_api(
            '/iot/api/energy/v1/getELECConsumeByPeriod',
            'post',
            request,
            Helpers.req_header_bypass(),
        )
        r_dict = Helpers.process_dev_response(logger, '_get_energy_history', self, r_dict)
        if r_dict is None:
            return
        resp_model = Helpers.model_maker(
            logger, ResponseELECConsumeByPeriod, '_get_energy_history', r_dict, self
        )
        if resp_model is None:
            return
        history = thing_model_daily_energy(
            resp_model.result.ELECConsumeList,
            start_ts + (days - 1) * SECONDS_PER_DAY,
            days,
        )
        match history_interval:
            case EnergyIntervals.WEEK:
                self.state.weekly_history = history
            case EnergyIntervals.MONTH:
                self.state.monthly_history = history
        logger.debug('Energy history for %s updated', self.device_name)


class VeSyncESW10USA(BypassV2Mixin, VeSyncOutlet):
    """VeSync ESW10 USA outlet.

    Note that this device does not support energy monitoring.

    Args:
        details (ResponseDeviceDetailsModel): The device details.
        manager (VeSync): The VeSync manager.
        feature_map (OutletMap): The feature map for the device.

    Attributes:
        state (OutletState): The state of the outlet.
        last_response (ResponseInfo): Last response from API call.
        device_status (str): Device status.
        connection_status (str): Connection status.
        manager (VeSync): Manager object for API calls.
        device_name (str): Name of device.
        device_image (str): URL for device image.
        cid (str): Device ID.
        connection_type (str): Connection type of device.
        device_type (str): Type of device.
        type (str): Type of device.
        uuid (str): UUID of device, not always present.
        config_module (str): Configuration module of device.
        mac_id (str): MAC ID of device.
        current_firm_version (str): Current firmware version of device.
        device_region (str): Region of device. (US, EU, etc.)
        pid (str): Product ID of device, pulled by some devices on update.
        sub_device_no (int): Sub-device number of device.
        product_type (str): Product type of device.
        features (dict): Features of device.
    """

    __slots__ = ()

    def __init__(
        self, details: ResponseDeviceDetailsModel, manager: VeSync, feature_map: OutletMap
    ) -> None:
        """Initialize ESW10 USA outlet."""
        super().__init__(details, manager, feature_map)

    async def get_details(self) -> None:
        payload_data = {
            'id': 0,
        }
        payload_method = 'getSwitch'
        r_dict = await self.call_bypassv2_api(payload_method, payload_data)
        result = process_bypassv2_result(
            self, logger, 'get_details', r_dict, ResultESW10Details
        )
        if result is None:
            logger.warning('Error getting %s details', self.device_name)
            self.state.connection_status = ConnectionStatus.OFFLINE
            return
        self.state.device_status = DeviceStatus.from_bool(result.enabled)
        self.state.connection_status = ConnectionStatus.ONLINE

    async def toggle_switch(self, toggle: bool | None = None) -> bool:
        if toggle is None:
            toggle = self.state.device_status != DeviceStatus.ON
        payload_data = {
            'id': 0,
            'enabled': toggle,
        }
        payload_method = 'setSwitch'
        r_dict = await self.call_bypassv2_api(payload_method, payload_data)
        result = Helpers.process_dev_response(logger, 'toggle_switch', self, r_dict)
        if not isinstance(result, dict):
            logger.warning('Error toggling %s switch', self.device_name)
            return False
        self.state.device_status = DeviceStatus.from_bool(toggle)
        self.state.connection_status = ConnectionStatus.ONLINE
        return True

    async def get_timer(self) -> Timer | None:
        r_dict = await self.call_bypassv2_api('getTimer')
        result_model = process_bypassv2_result(
            self, logger, 'get_timer', r_dict, TimerModels.ResultV2GetTimer
        )
        if result_model is None:
            return None
        timers = result_model.timers
        if not timers:
            self.state.timer = None
            return None
        if len(timers) > 1:
            logger.debug(
                (
                    'Multiple timers found - %s, this method '
                    'will only return the most recent timer created.'
                ),
                timers,
            )
        timer = timers[0]
        self.state.timer = Timer(
            timer_duration=int(timer.remain),
            id=int(timer.id),
            action=timer.action,
        )
        return self.state.timer

    async def set_timer(self, duration: int, action: str | None = None) -> bool:
        if action is None:
            action = (
                DeviceStatus.ON
                if self.state.device_status == DeviceStatus.OFF
                else DeviceStatus.OFF
            )
        if action not in [DeviceStatus.ON, DeviceStatus.OFF]:
            logger.error('Invalid action for timer - %s', action)
            return False
        payload_data = {'action': action, 'total': duration}
        r_dict = await self.call_bypassv2_api(
            payload_method='addTimer',
            data=payload_data,
        )
        result_model = process_bypassv2_result(
            self, logger, 'set_timer', r_dict, TimerModels.ResultV2SetTimer
        )
        if result_model is None:
            return False
        if result_model.id is None:
            logger.warning('Unable to set timer.')
            return False
        self.state.timer = Timer(duration, action, int(result_model.id))
        return True

    async def clear_timer(self) -> bool:
        if self.state.timer is None:
            logger.debug('No timer set, nothing to clear, run get_timer().')
            return False
        if self.state.timer.time_remaining == 0:
            logger.debug('Timer already ended.')
            self.state.timer = None
            return True
        r_dict = await self.call_bypassv2_api(
            payload_method='delTimer', data={'id': self.state.timer.id}
        )
        r_dict = Helpers.process_dev_response(logger, 'clear_timer', self, r_dict)
        if r_dict is None:
            return False
        self.state.timer = None
        return True
