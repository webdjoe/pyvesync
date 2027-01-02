"""VeSync Cosori air fryers.

- ``VeSyncAirFryer158``: CS137/CS158 (Bypass V1 API, times in minutes).
- ``VeSyncTurboBlazeFryer``: CAF-DC601S (bypassV2 ``startCook``).
- ``VeSyncDualBlazeFryer``: CAF-P583S (bypassV2 ``startCook``).
- ``VeSyncDualBlazeFryerEU``: CAF-P583S-KEU (Dual Blaze, ``accountId`` key).
- ``VeSyncAirFryer358``: CS358-AF (TurboBlaze protocol, preheat handoff).
- ``VeSyncDualAirFryer``: CAF-TF101S / CAF-TF102S / CAF-DC111S (bypassV2
  ``startMultiCook``, two chambers).

A successful command sets the chamber state locally from the request; it does
not call ``update()``. Call ``update()`` to read what the device reports. A
poll answered with a device error code, or with a response that cannot be
read, logs and leaves the cook state unchanged. Errors that
``VeSync.async_call_api()`` raises (connection, HTTP status, token, credential,
rate-limit and server errors) are not caught: ``update()`` and the control
methods raise them. The CS137/CS158 ``end()``, ``stop()`` and ``resume()``
choose the cook or preheat command from the last known state, which every
successful command keeps in the phase it sent. Its ``cook_from_preheat()``
sends only the cook command, and only from ``PREHEAT_END``; the CS358
``cook_from_preheat()`` likewise sends ``preheatCook`` only from
``PREHEAT_END``.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from typing import TYPE_CHECKING

from typing_extensions import deprecated

from pyvesync.base_devices import VeSyncFryer
from pyvesync.const import (
    AIRFRYER_CS358_CONFIG_MODULE,
    AIRFRYER_PID_MAP,
    BYPASSV2_SUB_DEVICE_PAYLOAD,
    AirFryer158Command,
    AirFryerChamber,
    AirFryerCookStatus,
    AirFryerFeatures,
    AirFryerPresetRecipe,
    AirFryerSyncType,
    ConnectionStatus,
    TemperatureUnits,
)
from pyvesync.models import fryer_models as models
from pyvesync.utils.device_mixins import (
    BYPASS_V1_PATH,
    BypassV2Mixin,
    process_bypassv1_result,
    process_bypassv2_result,
)
from pyvesync.utils.errors import VeSyncError
from pyvesync.utils.helpers import Helpers

# from pyvesync.utils.logs import LibraryLogger

if TYPE_CHECKING:
    from pyvesync import VeSync
    from pyvesync.base_devices.fryer_base import FryerState
    from pyvesync.device_map import AirFryerMap
    from pyvesync.models.base_models import RequestBaseModel
    from pyvesync.models.vesync_models import ResponseDeviceDetailsModel

logger = logging.getLogger(__name__)


class VeSyncAirFryer158(VeSyncFryer):
    """Cosori CS137/CS158 air fryer (Bypass V1 API).

    The API counts time in whole minutes, so times are truncated to the minute
    when sent, and a cook time under 60 seconds is rejected. ``stop()``,
    ``resume()`` and ``end()`` choose the cook or preheat command from the
    last known state. ``stop()`` and ``resume()`` are sent in any state (the
    cook command when not preheating), and every successful command sets the
    state to the phase it sent, so the next command matches.
    ``cook_from_preheat()`` sends the cook command, only from ``PREHEAT_END``.
    A device whose config module is not in ``AIRFRYER_PID_MAP`` raises
    ``VeSyncError``, and the device container skips it with a warning.

    Args:
        details (ResponseDeviceDetailsModel): Device details.
        manager (VeSync): Manager class.
        feature_map (AirFryerMap): Device feature map.

    Attributes:
        pid (str): Product ID from ``AIRFRYER_PID_MAP``, by config module.
        request_keys (tuple[str, ...]): Keys copied into every request body.
    """

    __slots__ = (
        'last_update',
        'ready_start',
        'refresh_interval',
    )

    request_keys: tuple[str, ...] = (
        'acceptLanguage',
        'appVersion',
        'phoneBrand',
        'phoneOS',
        'accountID',
        'cid',
        'configModule',
        'debugMode',
        'traceId',
        'timeZone',
        'token',
        'userCountryCode',
        'uuid',
        'pid',
    )

    def __init__(
        self,
        details: ResponseDeviceDetailsModel,
        manager: VeSync,
        feature_map: AirFryerMap,
    ) -> None:
        """Init the VeSync Air Fryer 158 class."""
        super().__init__(details, manager, feature_map)
        self.features: list[str] = feature_map.features
        self.ready_start = False
        if self.config_module not in AIRFRYER_PID_MAP:
            msg = (
                'Report this error as an issue - '
                f'{self.config_module} not found in PID map for {self.device_type}'
            )
            raise VeSyncError(msg)
        self.pid = AIRFRYER_PID_MAP[self.config_module]

    @deprecated('There is no on/off function for Air Fryers.')
    async def toggle_switch(self, toggle: bool | None = None) -> bool:
        """Do nothing; air fryers have no on/off command.

        No request is sent.

        Returns:
            bool: ``toggle``, or ``not is_on`` when ``toggle`` is None.
        """
        return toggle if toggle is not None else not self.is_on

    def _build_158_request(
        self,
        request_model: type[models.Fryer158RequestModel],
        update_dict: dict | None = None,
        method: str = 'bypass',
    ) -> models.Fryer158RequestModel:
        """Build API request body for the Bypass V1 endpoint.

        Args:
            request_model (type[models.Fryer158RequestModel]): The request model to use.
            update_dict (dict | None): Additional keys to add on.
            method (str): The method to use in the outer body, defaults to bypass.

        Returns:
            models.Fryer158RequestModel: The request body built from
            ``request_model``.
        """
        body = Helpers.get_defaultvalues_attributes(self.request_keys).copy()
        body.update(Helpers.get_manager_attributes(self.manager, self.request_keys))
        body.update(Helpers.get_device_attributes(self, self.request_keys))
        body['method'] = method
        body.update(update_dict or {})
        return request_model.from_dict(body)

    async def call_158_api(
        self,
        request_model: type[models.Fryer158RequestModel],
        update_dict: dict | None = None,
        method: str = 'bypass',
        endpoint: str = 'bypass',
    ) -> dict | None:
        """Send a Cosori 158 API request.

        This uses the `_build_158_request` method to send API requests
        to the Cosori 158 API.

        Args:
            request_model (type[models.Fryer158RequestModel]): The request model to use.
            update_dict (dict | None): Additional keys to add on.
            method (str): The method to use in the outer body.
            endpoint (str): The last part of the url path, defaults to
                `bypass`, e.g. `/cloud/v1/deviceManaged/bypass`.

        Returns:
            dict | None: The response JSON, or None if there was no valid
            response.
        """
        request = self._build_158_request(request_model, update_dict, method)
        url_path = BYPASS_V1_PATH + endpoint
        resp_dict, _ = await self.manager.async_call_api(
            url_path, 'post', request, Helpers.req_header_bypass()
        )

        return resp_dict

    def _build_base_request(
        self,
        cook_set_time: int,
        recipe: AirFryerPresetRecipe | None = None,
        *,
        ready_start: bool,
    ) -> dict[str, int | str | bool]:
        """Build base cook or preheat request body.

        This allows a custom recipe to be passed, but defaults to manual
        cooking. The cook_set_time argument is required and will override
        the default time in the recipe.
        """
        cook_base: dict[str, int | str | bool] = {}
        cook_base['cookSetTime'] = cook_set_time
        if recipe is None:
            cook_base['recipeId'] = self.default_preset.recipe_id
            cook_base['customRecipe'] = self.default_preset.recipe_name
            cook_base['mode'] = self.default_preset.cook_mode
            cook_base['recipeType'] = self.default_preset.recipe_type
        else:
            cook_base['recipeId'] = recipe.recipe_id
            cook_base['customRecipe'] = recipe.recipe_name
            cook_base['mode'] = recipe.cook_mode
            cook_base['recipeType'] = recipe.recipe_type

        cook_base['accountId'] = self.manager.account_id
        cook_base['tempUnit'] = self.temp_unit.label
        # readyStart False starts the cook at once; True waits for the start button.
        cook_base['readyStart'] = ready_start
        return cook_base

    def _build_cook_request(
        self,
        cook_time: int,
        cook_temp: int,
        recipe: AirFryerPresetRecipe | None = None,
        *,
        ready_start: bool,
    ) -> dict[str, int | str | bool]:
        """Internal command to build cookMode API command."""
        cook_mode = self._build_base_request(cook_time, recipe, ready_start=ready_start)
        cook_mode['appointmentTs'] = 0
        cook_mode['cookSetTemp'] = cook_temp
        cook_mode['cookStatus'] = AirFryer158Command.COOKING
        return cook_mode

    def _build_preheat_request(
        self,
        cook_time: int,
        preheat_time: int,
        cook_temp: int,
        recipe: AirFryerPresetRecipe | None = None,
        *,
        ready_start: bool,
    ) -> dict[str, int | str | bool]:
        """Internal command to build preheat API command.

        Both times are in the device's API time units.
        """
        preheat_mode = self._build_base_request(
            cook_time, recipe, ready_start=ready_start
        )
        preheat_mode['targetTemp'] = cook_temp
        preheat_mode['preheatSetTime'] = preheat_time
        preheat_mode['preheatStatus'] = AirFryer158Command.HEATING
        return preheat_mode

    async def get_details(self) -> None:
        cmd = {'getStatus': 'status'}
        jsoncmd = {'jsonCmd': cmd}
        resp = await self.call_158_api(models.Fryer158RequestModel, update_dict=jsoncmd)

        if not isinstance(resp, dict) or 'result' not in resp:
            logger.debug(
                'Invalid response for get_details for %s: %s', self.device_name, resp
            )
            self.state.connection_status = ConnectionStatus.OFFLINE
            return None
        if not isinstance(resp['result'], dict):
            logger.debug(
                'No result in get_details response for %s: %s', self.device_name, resp
            )
            return None

        resp_model = process_bypassv1_result(
            self,
            logger,
            'get_details',
            resp,
            models.Fryer158Result,
        )

        if resp_model is None or resp_model.returnStatus is None:
            logger.debug(
                'No returnStatus in get_details response for %s', self.device_name
            )
            return None

        return_status = resp_model.returnStatus
        if return_status.cookStatus not in self.status_map:
            logger.warning(
                'Unknown cook status %s for %s, keeping the last state',
                return_status.cookStatus,
                self.device_name,
            )
            return None
        self._set_reported_temp_unit(return_status.tempUnit)
        # A pullOut response can contain only cookStatus. set_state keeps the
        # last temperature, but discovery should show no fresh reading.
        if return_status.current_temp is None:
            self.state.omit_current_temperature()
        if (
            return_status.preheatSetTime is not None
            and return_status.cookSetTime is None
            and return_status.cookLastTime is None
        ):
            # The preheat statuses (heating, preheatStop, preheatEnd, pullOut
            # during preheat) report no cook time, so drop the last program's.
            self.state.cook_set_time = None
            self.state.cook_last_time = None
        return self.state.set_state(
            cook_status=self.status_map[return_status.cookStatus],
            cook_time=return_status.cookSetTime,
            cook_last_time=return_status.cookLastTime,
            # Preheat and pull-out-during-preheat states report targetTemp only.
            cook_temp=return_status.cookSetTemp
            if return_status.cookSetTemp is not None
            else return_status.targetTemp,
            cook_mode=return_status.mode,
            preheat_set_time=return_status.preheatSetTime,
            preheat_last_time=return_status.preheatLastTime,
            current_temp=return_status.current_temp,
            recipe=return_status.customRecipe,
        )

    async def end(
        self, chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1
    ) -> bool:
        if self._validate_chamber(chamber) is None:
            return False
        if self.state.is_in_cook_mode is True:
            preheat = False
        elif self.state.is_in_preheat_mode is True:
            preheat = True
        else:
            logger.debug(
                'Cannot end %s as it is not cooking or preheating', self.device_name
            )
            return False
        if not await self._send_phase_command('end', AirFryer158Command.END, preheat):
            return False
        self.state.set_standby()
        return True

    async def _send_phase_command(
        self, method_name: str, command: AirFryer158Command, preheat: bool
    ) -> bool:
        """Send a ``preheatStatus`` or ``cookStatus`` change command.

        Args:
            method_name (str): Calling method, for the logs.
            command (AirFryer158Command): The status value to send.
            preheat (bool): True for the ``preheat`` command, False for
                ``cookMode``.

        Returns:
            bool: True if the device accepted the command.
        """
        if preheat:
            cmd = {'preheat': {'preheatStatus': command}}
        else:
            cmd = {'cookMode': {'cookStatus': command}}
        resp = await self.call_158_api(
            models.Fryer158RequestModel, update_dict={'jsonCmd': cmd}
        )
        return Helpers.process_dev_response(logger, method_name, self, resp) is not None

    async def stop(
        self, chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1
    ) -> bool:
        if self._validate_chamber(chamber) is None:
            return False
        preheat = self.state.is_in_preheat_mode
        if not await self._send_phase_command('stop', AirFryer158Command.STOP, preheat):
            return False
        if preheat:
            self.state.set_preheat_stop_state()
        else:
            self.state.set_cook_stop_state()
        return True

    async def resume(
        self, chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1
    ) -> bool:
        if self._validate_chamber(chamber) is None:
            return False
        preheat = self.state.is_in_preheat_mode
        command = AirFryer158Command.HEATING if preheat else AirFryer158Command.COOKING
        if not await self._send_phase_command('resume', command, preheat):
            return False
        if preheat:
            self.state.set_preheat_resume_state()
        else:
            self.state.set_cook_resume_state()
        return True

    async def set_mode_from_recipe(
        self,
        recipe: AirFryerPresetRecipe,
        *,
        chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1,
        ready_start: bool = True,
    ) -> bool:
        if self._validate_chamber(chamber) is None:
            return False
        prepared = self._prepare_recipe(recipe)
        if prepared is None:
            return False
        recipe = prepared
        cook_time = self.convert_time_for_api(recipe.cook_time)
        preheat_time = (
            self.convert_time_for_api(recipe.preheat_time)
            if recipe.preheat_time is not None
            else None
        )
        # With readyStart this fryer has no ready status: it waits for its start
        # button as cookStop, or preheatStop for a preheat, with the time not
        # counting down.
        if preheat_time is not None and preheat_time > 0:
            cook_status = (
                AirFryerCookStatus.PREHEAT_STOP
                if ready_start
                else AirFryerCookStatus.HEATING
            )
            preheat_req = self._build_preheat_request(
                cook_time=cook_time,
                preheat_time=preheat_time,
                cook_temp=recipe.target_temp,
                recipe=recipe,
                ready_start=ready_start,
            )
            cmd = {'preheat': preheat_req}
        else:
            cook_status = (
                AirFryerCookStatus.COOK_STOP
                if ready_start
                else AirFryerCookStatus.COOKING
            )
            cook_req = self._build_cook_request(
                cook_time=cook_time,
                cook_temp=recipe.target_temp,
                recipe=recipe,
                ready_start=ready_start,
            )
            cmd = {'cookMode': cook_req}
        json_cmd = {'jsonCmd': cmd}
        resp = await self.call_158_api(models.Fryer158RequestModel, update_dict=json_cmd)
        r = Helpers.process_dev_response(logger, 'set_mode_from_recipe', self, resp)
        if r is None:
            return False
        if cook_status == AirFryerCookStatus.PREHEAT_STOP:
            # The waiting preheat reports no cook time, and the stop state keeps
            # the stored one, so clear what the last program left.
            self.state.set_standby()
        self.state.set_state(
            cook_status=cook_status,
            cook_time=cook_time,
            cook_last_time=cook_time,
            cook_temp=recipe.target_temp,
            command_unit=TemperatureUnits(recipe.temp_unit),
            cook_mode=recipe.cook_mode,
            preheat_set_time=preheat_time,
            preheat_last_time=preheat_time,
        )
        return True

    async def set_mode(  # noqa: PLR0913
        self,
        cook_time: int,
        cook_temp: int,
        *,
        temp_unit: TemperatureUnits | str | None = None,
        preheat_time: int | None = None,
        cook_mode: str | None = None,
        chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1,
        ready_start: bool = True,
    ) -> bool:
        unit = self._resolve_temp_unit(temp_unit)
        if unit is None:
            return False
        recipe = self._recipe_for_set_mode(
            cook_time, cook_temp, cook_mode, preheat_time, temp_unit=unit
        )
        if recipe is None:
            return False
        return await self.set_mode_from_recipe(
            recipe, chamber=chamber, ready_start=ready_start
        )

    async def cook_from_preheat(
        self, chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1
    ) -> bool:
        if self._validate_chamber(chamber) is None:
            return False
        if self.state.cook_status != AirFryerCookStatus.PREHEAT_END:
            logger.debug('Cannot start cook from preheat for %s', self.device_name)
            return False
        cmd = {
            'cookMode': {
                'mode': self.state.cook_mode,
                'accountId': self.manager.account_id,
                'cookStatus': AirFryer158Command.COOKING,
                'tempUnit': self.temp_unit.label,
            }
        }
        json_cmd = {'jsonCmd': cmd}
        resp = await self.call_158_api(models.Fryer158RequestModel, update_dict=json_cmd)
        r = Helpers.process_dev_response(logger, 'cook_from_preheat', self, resp)
        if r is None:
            return False
        self.state.set_state(cook_status=AirFryerCookStatus.COOKING)
        return True


class VeSyncTurboBlazeFryer(BypassV2Mixin, VeSyncFryer):
    """Cosori TurboBlaze air fryer (CAF-DC601S, bypassV2 ``startCook``).

    Single chamber; times are in seconds. A preheat is sent only when the
    device map has the ``PREHEAT`` feature, otherwise ``preheat_time`` is
    dropped with a debug log. No preheat length is sent: a ``preheat_time``
    above 0 only turns preheat on (``hasPreheat``, with ``preheatTemp`` set to
    the cook temperature). ``stop()``, ``resume()`` and
    ``cook_from_preheat()`` are not implemented and return False. The reported
    ``currentTemp`` is in Celsius and is converted to ``temp_unit``. A local
    ``set_mode()`` does not set ``state.recipe``. A failed poll, an unknown
    ``cookStatus`` or an out-of-range ``stepIndex`` leaves the state unchanged.
    """

    __slots__ = ()

    def _payload_update(self) -> dict | None:
        """Return extra payload keys sent on every request, if any."""
        return None

    def _cook_request_dict(
        self, recipe: AirFryerPresetRecipe, *, ready_start: bool
    ) -> dict[str, int | str | bool | dict]:
        """Build the startCook data values from a recipe."""
        cook_req: dict[str, int | str | bool | dict] = {}
        cook_req['accountId'] = self.manager.account_id
        if recipe.preheat_time is not None and recipe.preheat_time > 0:
            cook_req['hasPreheat'] = int(True)
        cook_req['hasWarm'] = False
        cook_req['mode'] = recipe.cook_mode
        # readyStart False starts the cook at once; True waits for the start button.
        cook_req['readyStart'] = ready_start
        cook_req['recipeId'] = recipe.recipe_id
        cook_req['recipeName'] = recipe.recipe_name
        cook_req['recipeType'] = recipe.recipe_type
        cook_req['tempUnit'] = self.temp_unit.code
        cook_req['startAct'] = {
            'cookSetTime': self.convert_time_for_api(recipe.cook_time),
            'cookTemp': recipe.target_temp,
            'preheatTemp': recipe.target_temp if recipe.preheat_time else 0,
            'shakeTime': 0,
        }
        return cook_req

    def _build_cook_request(
        self, recipe: AirFryerPresetRecipe, *, ready_start: bool
    ) -> RequestBaseModel:
        return models.FryerTurboBlazeRequestData.from_dict(
            self._cook_request_dict(recipe, ready_start=ready_start)
        )

    def _current_temp_from_api(self, current_temp: int | None) -> int | None:
        """Convert the reported ``currentTemp`` to the device's ``temp_unit``.

        ``currentTemp`` in the bypassV2 ``getAirfryerStatus`` response is the
        hardware sensor reading, which the firmware always reports in Celsius
        whatever the reported ``tempUnit``. ``tempUnit`` governs only the echoed
        ``cookTemp`` / ``preheatTemp``. Converting lets consumers compare
        ``cook_temp`` and ``current_temp`` directly.
        """
        if current_temp is not None and self.temp_unit == TemperatureUnits.FAHRENHEIT:
            return round(
                TemperatureUnits.to_fahrenheit(current_temp, TemperatureUnits.CELSIUS)
            )
        return current_temp

    def _set_standby_state(self, resp_model: models.FryerTurboBlazeDetailResult) -> None:
        """Set the standby state from a standby status response.

        The DC601S and CS358-AF captures report ``currentTemp`` 0 in standby,
        so the temperature is cleared with the rest of the cook values.
        """
        del resp_model
        self.state.set_standby()

    async def get_details(self) -> None:
        resp = await self.call_bypassv2_api(
            payload_method='getAirfryerStatus',
            payload_update=self._payload_update(),
        )
        resp_model = process_bypassv2_result(
            self,
            logger,
            'get_details',
            resp,
            models.FryerTurboBlazeDetailResult,
        )

        if resp_model is None:
            return

        # Standby responses report the unit too (P583S-KUS capture).
        self._set_reported_temp_unit(resp_model.tempUnit)

        if (
            resp_model.cookStatus == AirFryerCookStatus.STANDBY.value
            or not resp_model.stepArray
        ):
            self._set_standby_state(resp_model)
            return

        if resp_model.cookStatus not in self.status_map:
            logger.warning(
                'Unknown cook status %s for %s, keeping the last state',
                resp_model.cookStatus,
                self.device_name,
            )
            return

        if not 0 <= resp_model.stepIndex < len(resp_model.stepArray):
            logger.warning(
                'stepIndex %s out of range for %s steps on %s, keeping the last state',
                resp_model.stepIndex,
                len(resp_model.stepArray),
                self.device_name,
            )
            return

        cook_step = resp_model.stepArray[resp_model.stepIndex]

        self.state_chamber_1.set_state(
            cook_status=self.status_map[resp_model.cookStatus],
            cook_time=cook_step.cookSetTime,
            cook_last_time=cook_step.cookLastTime,
            cook_temp=cook_step.cookTemp,
            cook_mode=cook_step.mode,
            # preheatSetTime is 0 when the cook has no preheat step.
            preheat_set_time=resp_model.preheatSetTime or None,
            preheat_last_time=resp_model.preheatLastTime,
            current_temp=self._current_temp_from_api(resp_model.currentTemp),
            recipe=cook_step.recipeName or None,
            total_last_time=resp_model.totalTimeRemaining,
        )
        self.state.record_sensor_reading(resp_model.currentTemp)

    async def end(
        self, chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1
    ) -> bool:
        if self._validate_chamber(chamber) is None:
            return False
        payload_method = 'endCook'
        resp = await self.call_bypassv2_api(
            payload_method=payload_method,
            payload_update=self._payload_update(),
        )
        r = Helpers.process_dev_response(logger, 'end', self, resp)
        if r is None:
            return False
        self.state.set_standby()
        return True

    async def set_mode_from_recipe(
        self,
        recipe: AirFryerPresetRecipe,
        *,
        chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1,
        ready_start: bool = True,
    ) -> bool:
        if self._validate_chamber(chamber) is None:
            return False
        prepared = self._prepare_recipe(recipe)
        if prepared is None:
            return False
        recipe = prepared
        payload_method = 'startCook'
        data = self._build_cook_request(recipe, ready_start=ready_start)
        resp = await self.call_bypassv2_api(
            payload_method=payload_method,
            data=data.to_dict(),
            payload_update=self._payload_update(),
        )
        r = Helpers.process_dev_response(logger, 'set_mode_from_recipe', self, resp)
        if r is None:
            return False
        cook_time = self.convert_time_for_api(recipe.cook_time)
        preheat_time = (
            self.convert_time_for_api(recipe.preheat_time)
            if recipe.preheat_time
            else None
        )
        if ready_start:
            # The fryer waits for its start button.
            cook_status = AirFryerCookStatus.READY
        elif preheat_time:
            # A program with preheat runs the preheat phase first.
            cook_status = AirFryerCookStatus.HEATING
        else:
            cook_status = AirFryerCookStatus.COOKING
        self.state.set_state(
            cook_status=cook_status,
            cook_time=cook_time,
            cook_last_time=cook_time,
            cook_temp=recipe.target_temp,
            command_unit=TemperatureUnits(recipe.temp_unit),
            cook_mode=recipe.cook_mode,
            preheat_set_time=preheat_time,
            preheat_last_time=preheat_time,
        )
        return True

    async def set_mode(  # noqa: PLR0913
        self,
        cook_time: int,
        cook_temp: int,
        *,
        temp_unit: TemperatureUnits | str | None = None,
        preheat_time: int | None = None,
        cook_mode: str | None = None,
        chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1,
        ready_start: bool = True,
    ) -> bool:
        unit = self._resolve_temp_unit(temp_unit)
        if unit is None:
            return False
        recipe = self._recipe_for_set_mode(
            cook_time, cook_temp, cook_mode, preheat_time, temp_unit=unit
        )
        if recipe is None:
            return False
        return await self.set_mode_from_recipe(
            recipe, chamber=chamber, ready_start=ready_start
        )


class VeSyncDualBlazeFryer(VeSyncTurboBlazeFryer):
    """Cosori Dual Blaze Air Fryer Class (CAF-P583S).

    Uses the TurboBlaze bypassV2 protocol with the request shape from the
    CAF-P583S-KUS capture (2025-05-21): ``startCook`` data uses ``accountID``
    (not ``accountId``) and sends ``hasLinkage`` False, and every payload
    carries ``subDeviceNo`` and ``subDeviceType``. The KEU variant uses
    ``VeSyncDualBlazeFryerEU``. The P583S has no preheat, so ``preheat_time``
    is dropped with a debug log. Unlike the DC601S, it keeps ``current_temp``
    in standby, because its standby response carries the sensor reading.
    """

    __slots__ = ()

    def _payload_update(self) -> dict | None:
        return dict(BYPASSV2_SUB_DEVICE_PAYLOAD)

    def _set_standby_state(self, resp_model: models.FryerTurboBlazeDetailResult) -> None:
        """Set the standby state and keep the reported temperature.

        The P583S reports the sensor reading in standby too (KUS capture
        2025-05-21: ``currentTemp`` 24 with no ``stepArray``; KEU report #619).
        """
        self.state.set_standby()
        self.state.current_temp = self._current_temp_from_api(resp_model.currentTemp)
        self.state.record_sensor_reading(resp_model.currentTemp)

    def _build_cook_request(
        self, recipe: AirFryerPresetRecipe, *, ready_start: bool
    ) -> RequestBaseModel:
        cook_req = self._cook_request_dict(recipe, ready_start=ready_start)
        cook_req['accountID'] = cook_req.pop('accountId')
        cook_req['hasLinkage'] = False
        return models.FryerDualBlazeRequestData.from_dict(cook_req)


class VeSyncDualBlazeFryerEU(VeSyncDualBlazeFryer):
    """Cosori Dual Blaze Air Fryer, EU variant (CAF-P583S-KEU).

    Same as ``VeSyncDualBlazeFryer`` except that the ``startCook`` data uses
    ``accountId``, as the TurboBlaze does. A hardware test on a CAF-P583S-KEU
    (issue #619) got ``11000000 Invalid bypass parameter`` with ``accountID``
    and a successful start with ``accountId``. ``hasLinkage`` False and the
    ``subDeviceNo`` / ``subDeviceType`` payload keys are unchanged.
    """

    __slots__ = ()

    def _build_cook_request(
        self, recipe: AirFryerPresetRecipe, *, ready_start: bool
    ) -> RequestBaseModel:
        cook_req = self._cook_request_dict(recipe, ready_start=ready_start)
        cook_req['hasLinkage'] = False
        return models.FryerTurboBlazeRequestData.from_dict(cook_req)


class VeSyncAirFryer358(VeSyncTurboBlazeFryer):
    """Cosori CS358-AF air fryer (US), on the TurboBlaze bypassV2 protocol.

    The start, end and status requests are the ``VeSyncTurboBlazeFryer`` ones.
    Only the ``AIRFRYER_CS358_CONFIG_MODULE`` (US) is supported; any other
    config module raises ``VeSyncError``, and the device container skips the
    device with a warning. A recipe is sent with its mode's own recipe ID,
    name and type, as the app sends it.
    ``current_temp`` is None. ``cook_from_preheat()`` starts the loaded cook
    from ``PREHEAT_END``; ``stop()`` and ``resume()`` are not implemented and
    return False.

    Args:
        details (ResponseDeviceDetailsModel): Device details.
        manager (VeSync): Manager class.
        feature_map (AirFryerMap): Device feature map.
    """

    __slots__ = ()

    def __init__(
        self,
        details: ResponseDeviceDetailsModel,
        manager: VeSync,
        feature_map: AirFryerMap,
    ) -> None:
        """Init the VeSync CS358 Air Fryer class."""
        super().__init__(details, manager, feature_map)
        if self.config_module != AIRFRYER_CS358_CONFIG_MODULE:
            msg = (
                'Report this error as an issue - '
                f'{self.config_module} is not a supported config module for '
                f'{self.device_type}'
            )
            raise VeSyncError(msg)

    def _prepare_recipe(
        self, recipe: AirFryerPresetRecipe
    ) -> AirFryerPresetRecipe | None:
        """Check a recipe and give it its mode's own recipe ID, name and type.

        The app sends each mode with one recipe only (Custom is ID 11,
        ``Manual``), so a recipe from another fryer, such as
        ``AirFryerPresets.custom``, is sent as this fryer's.

        Args:
            recipe (AirFryerPresetRecipe): The caller's recipe, not changed.

        Returns:
            AirFryerPresetRecipe | None: The copy to send, or None (after a
            warning) if a check fails.
        """
        prepared = super()._prepare_recipe(recipe)
        mode = self.get_cook_mode(recipe.cook_mode)
        if prepared is None or mode is None:
            return None
        return replace(
            prepared,
            recipe_id=mode.recipe_id,
            recipe_name=mode.recipe_name,
            recipe_type=mode.recipe_type,
        )

    async def get_details(self) -> None:
        await super().get_details()
        # currentTemp is 0 in every captured CS358 poll; it is not a reading.
        self.state.current_temp = None

    async def cook_from_preheat(
        self, chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1
    ) -> bool:
        if self._validate_chamber(chamber) is None:
            return False
        if self.state.cook_status != AirFryerCookStatus.PREHEAT_END:
            logger.debug('Cannot start cook from preheat for %s', self.device_name)
            return False
        resp = await self.call_bypassv2_api(
            payload_method='preheatCook',
            payload_update=self._payload_update(),
        )
        r = Helpers.process_dev_response(logger, 'cook_from_preheat', self, resp)
        if r is None:
            return False
        self.state.set_state(cook_status=AirFryerCookStatus.COOKING)
        return True


class VeSyncDualAirFryer(BypassV2Mixin, VeSyncFryer):
    """Cosori Dual Air Fryer Class (CAF-TF101S, CAF-TF102S, CAF-DC111S).

    Chambers are selected with ``AirFryerChamber``:

    - ``CHAMBER_1`` / ``CHAMBER_2``: one chamber (left/right on the
      TF101S/TF102S, upper/lower on the DC111S).
    - ``WHOLE``: the merged basket with the divider removed (TwinFry models
      only, ``WHOLE_CHAMBER`` feature).
    - ``BOTH``: both chambers with identical settings, sent as the app's Sync
      mode (``workChamber`` 4, ``syncType`` 2: both chambers finish together).

    During a Sync cook with different times, the DC111S reports the chamber
    that waits to start as ``AirFryerCookStatus.HOLD``. Its wait counts down
    only while the other chamber is cooking. ``set_chamber_modes()`` starts
    a Sync cook with different settings per chamber, on fryers with the
    ``CHAMBER_MODES`` feature; other fryers need the app or the fryer for that.

    The device has no preheat API: ``preheat_time`` and a recipe's
    ``preheat_time`` are ignored. ``stop()`` / ``resume()`` send
    ``pauseWork`` / ``resumeWork`` on fryers with the ``RESUMABLE`` feature
    (CAF-DC111S-AEU) and return False without a request on the others; a
    paused chamber reports ``cookStop``. Pulling a basket out pauses that
    chamber (``pullOut``) and pushing it back in resumes it. The status has no
    temperature reading, so ``current_temp`` stays None.

    Args:
        details (ResponseDeviceDetailsModel): Device details.
        manager (VeSync): Manager class.
        feature_map (AirFryerMap): Device feature map.

    Attributes:
        state_chamber_1 (FryerState): State for chamber 1 (left, or upper on
            the DC111S) or the whole basket.
        state_chamber_2 (FryerState): State for chamber 2 (right, or lower on
            the DC111S).
        sync_chambers (bool): Read-only. True only for the app's Sync mode
            (``syncType`` 2). Set by ``update()``; a successful
            ``set_mode()`` / ``set_mode_from_recipe()`` sets it True for
            ``BOTH`` and False for any other chamber, a successful
            ``set_chamber_modes()`` sets it True for ``SYNC`` and False
            otherwise, and ``end(BOTH)`` sets it False.
        work_chamber (AirFryerChamber | None): Read-only. Chamber the device
            reports as active (``workChamber``); None when idle. Set by
            ``update()``. A successful ``WHOLE`` start sets ``WHOLE``, any other
            start clears a ``WHOLE`` value, and ending ``WHOLE`` or ``BOTH``
            clears it. ``end(CHAMBER_1)`` while it is ``WHOLE`` ends the whole
            basket.

    A failed poll leaves both chamber states unchanged, apart from the
    connection status and update time, which both chambers take from the
    response. A chamber with an unknown ``cookStatus`` keeps its state.
    """

    __slots__ = ()

    def _get_sync_type(self, chamber: AirFryerChamber) -> AirFryerSyncType:
        """Return the API syncType value for a validated chamber."""
        if chamber == AirFryerChamber.BOTH:
            return AirFryerSyncType.SYNC
        return AirFryerSyncType.OFF

    def _set_reported_sync(self, value: bool) -> None:
        """Set ``sync_chambers`` on both chamber states."""
        self.state_chamber_1.sync_chambers = value
        self.state_chamber_2.sync_chambers = value

    def _set_reported_work_chamber(self, value: AirFryerChamber | None) -> None:
        """Set ``work_chamber`` on both chamber states."""
        self.state_chamber_1.work_chamber = value
        self.state_chamber_2.work_chamber = value

    async def get_details(self) -> None:
        """Get device details from the API.

        Polls ``getAirfryerMultiStatus`` and updates state for each chamber.
        """
        resp = await self.call_bypassv2_api(
            payload_method='getAirfryerMultiStatus',
            payload_update=dict(BYPASSV2_SUB_DEVICE_PAYLOAD),
        )
        resp_model = process_bypassv2_result(
            self,
            logger,
            'get_details',
            resp,
            models.FryerDualMultiStatusResult,
        )

        # process_bypassv2_result only updates self.state (chamber 1).
        self.state_chamber_2.last_update_ts = self.state_chamber_1.last_update_ts
        self.state_chamber_2.connection_status = self.state_chamber_1.connection_status
        if resp_model is None:
            return

        self._set_reported_temp_unit(resp_model.tempUnit)

        # Update sync state and active chamber from API response
        self._set_reported_sync(resp_model.syncType == AirFryerSyncType.SYNC)
        try:
            self._set_reported_work_chamber(AirFryerChamber(resp_model.workChamber))
        except ValueError:
            if resp_model.workChamber != 0:
                logger.debug(
                    'Unknown workChamber %s for %s',
                    resp_model.workChamber,
                    self.device_name,
                )
            self._set_reported_work_chamber(None)

        # Track which chambers were updated
        updated_chambers: set[AirFryerChamber] = set()

        for status_item in resp_model.statusList:
            ch = self._apply_chamber_status(status_item)
            if ch is not None:
                updated_chambers.add(ch)

        # Set any chambers not in the response to standby. Whole-chamber
        # status is reported as a single chamber 3 item, so chamber 2 idles.
        if (
            AirFryerChamber.CHAMBER_1 not in updated_chambers
            and AirFryerChamber.WHOLE not in updated_chambers
        ):
            self.state_chamber_1.set_standby()
        if AirFryerChamber.CHAMBER_2 not in updated_chambers:
            self.state_chamber_2.set_standby()

        self._pause_held_chamber(self.state_chamber_1, self.state_chamber_2)
        self._pause_held_chamber(self.state_chamber_2, self.state_chamber_1)

    @staticmethod
    def _pause_held_chamber(held: FryerState, other: FryerState) -> None:
        """Stop a held chamber's countdown while the other chamber is not cooking.

        During a Sync cook the held chamber's wait is the other chamber's
        remaining time minus its own cook time, so it only advances while the
        other chamber cooks (DC111S captures: the wait stays put while the
        other chamber is in ``cookStop``).
        """
        if (
            held.cook_status == AirFryerCookStatus.HOLD
            and other.cook_status != AirFryerCookStatus.COOKING
        ):
            held.last_timestamp = None

    def _apply_chamber_status(
        self, status_item: models.FryerDualChamberStatusItem
    ) -> AirFryerChamber | None:
        """Update one chamber's state from a ``statusList`` item.

        A chamber with an unknown ``cookStatus`` keeps its last state but still
        counts as reported.

        Args:
            status_item (models.FryerDualChamberStatusItem): The status item.

        Returns:
            AirFryerChamber | None: The reported chamber, or None (after a
            warning) if the chamber number is unknown.
        """
        chamber_state = self.get_chamber_state(status_item.chamber)
        if chamber_state is None:
            logger.warning(
                'Unknown chamber %s in status for %s',
                status_item.chamber,
                self.device_name,
            )
            return None
        ch = AirFryerChamber(status_item.chamber)
        if status_item.cookStatus not in self.status_map:
            logger.warning(
                'Unknown cook status %s for %s chamber %d, keeping its last state',
                status_item.cookStatus,
                self.device_name,
                status_item.chamber,
            )
        elif status_item.cookStatus == AirFryerCookStatus.STANDBY.value:
            chamber_state.set_standby()
        else:
            chamber_state.set_state(
                cook_status=self.status_map[status_item.cookStatus],
                cook_time=status_item.cookSetTime,
                cook_last_time=status_item.currentRemainingTime,
                cook_temp=status_item.cookTemp,
                cook_mode=status_item.mode,
                recipe=status_item.recipeName or None,
                total_last_time=status_item.totalTimeRemaining,
            )
        return ch

    async def end(
        self, chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1
    ) -> bool:
        """End the current cooking session.

        Args:
            chamber (AirFryerChamber | int): Chamber to end. ``BOTH`` ends
                both chambers. ``CHAMBER_1`` during a whole-basket cook
                (``work_chamber`` ``WHOLE``) ends the whole basket. During a
                Sync cook (``sync_chambers``), one chamber sends an end for
                that chamber only.

        Returns:
            bool: True on success, and the ended chamber state(s) are set to
            standby. False without a request for an unsupported chamber.
        """
        member = self._validate_chamber(chamber)
        if member is None:
            return False
        if (
            member == AirFryerChamber.CHAMBER_1
            and self.work_chamber == AirFryerChamber.WHOLE
        ):
            logger.debug(
                '%s is cooking in the whole basket; ending WHOLE', self.device_name
            )
            member = AirFryerChamber.WHOLE
        if self.sync_chambers and member in (
            AirFryerChamber.CHAMBER_1,
            AirFryerChamber.CHAMBER_2,
        ):
            logger.debug(
                '%s is in Sync mode; end(%s) ends one chamber, '
                'pass AirFryerChamber.BOTH to end both',
                self.device_name,
                member.name,
            )
        resp = await self.call_bypassv2_api(
            payload_method='endCook',
            data={'chamber': int(member)},
            payload_update=dict(BYPASSV2_SUB_DEVICE_PAYLOAD),
        )
        r = Helpers.process_dev_response(logger, 'end', self, resp)
        if r is None:
            return False

        if member == AirFryerChamber.BOTH:
            self.state_chamber_1.set_standby()
            self.state_chamber_2.set_standby()
            self._set_reported_sync(False)
        else:
            self._chamber_state(member).set_standby()
        if member in (AirFryerChamber.WHOLE, AirFryerChamber.BOTH):
            self._set_reported_work_chamber(None)
        return True

    async def _pause_or_resume(
        self, chamber: AirFryerChamber | int, method: str, name: str
    ) -> list[FryerState] | None:
        """Send pauseWork / resumeWork for a chamber.

        Returns the affected chamber states on success, None otherwise.
        """
        member = self._validate_chamber(chamber)
        if member is None:
            return None
        if AirFryerFeatures.RESUMABLE not in self.features:
            logger.info('%s not supported by this fryer.', name)
            return None
        if member == AirFryerChamber.WHOLE:
            logger.info('%s is not supported for the whole basket.', name)
            return None
        resp = await self.call_bypassv2_api(
            payload_method=method,
            data={'chamber': int(member)},
            payload_update=dict(BYPASSV2_SUB_DEVICE_PAYLOAD),
        )
        if Helpers.process_dev_response(logger, name, self, resp) is None:
            return None
        if member == AirFryerChamber.BOTH:
            return [self.state_chamber_1, self.state_chamber_2]
        return [self._chamber_state(member)]

    async def stop(
        self, chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1
    ) -> bool:
        """Pause cooking in a chamber (``pauseWork``).

        Needs the ``RESUMABLE`` feature. ``BOTH`` pauses both chambers in one
        request. The paused chamber reports ``cookStop`` and keeps its
        remaining time; locally it is set to ``COOK_STOP``. During a Sync
        cook the device also stops the other chamber's ``HOLD`` wait, but
        after pausing one chamber the held one stays ``HOLD`` locally and
        keeps counting down until the next ``update()``; ``BOTH`` sets it to
        ``COOK_STOP`` too. A ``READY`` chamber, which waits for the start
        button, stays ``READY`` locally: no capture shows a pause there.

        Args:
            chamber (AirFryerChamber | int): Chamber to pause.

        Returns:
            bool: True on success.
        """
        states = await self._pause_or_resume(chamber, 'pauseWork', 'stop')
        if states is None:
            return False
        for state in states:
            if state.is_in_cook_mode and state.cook_status != AirFryerCookStatus.READY:
                state.set_cook_stop_state()
        return True

    async def resume(
        self, chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1
    ) -> bool:
        """Resume a paused chamber (``resumeWork``).

        Needs the ``RESUMABLE`` feature. ``BOTH`` resumes both chambers in one
        request. The remaining time carries over.

        Args:
            chamber (AirFryerChamber | int): Chamber to resume.

        Returns:
            bool: True on success.
        """
        states = await self._pause_or_resume(chamber, 'resumeWork', 'resume')
        if states is None:
            return False
        for state in states:
            if state.cook_status == AirFryerCookStatus.COOK_STOP:
                state.set_cook_resume_state()
        return True

    def _build_cook_configs(
        self,
        recipe: AirFryerPresetRecipe,
        chamber: AirFryerChamber,
    ) -> list[models.FryerDualCookConfig]:
        """Build cookConfigs list for startMultiCook request.

        Args:
            recipe: The recipe to cook.
            chamber: Validated chamber. ``BOTH`` gives configs for chambers
                1 and 2.

        Returns:
            List of FryerDualCookConfig for the API request.
        """
        config_dict = {
            'cookSetTime': self.convert_time_for_api(recipe.cook_time),
            'cookTemp': recipe.target_temp,
            'mode': recipe.cook_mode,
            'recipeId': recipe.recipe_id,
            'recipeName': recipe.recipe_name,
            'recipeType': recipe.recipe_type,
        }
        if AirFryerFeatures.COOK_CONFIG_SHAKE_TIME in self.features:
            config_dict['shakeTime'] = 0

        if chamber == AirFryerChamber.BOTH:
            return [
                models.FryerDualCookConfig.from_dict({**config_dict, 'chamber': 1}),
                models.FryerDualCookConfig.from_dict({**config_dict, 'chamber': 2}),
            ]
        return [
            models.FryerDualCookConfig.from_dict(
                {**config_dict, 'chamber': int(chamber)}
            ),
        ]

    async def set_mode_from_recipe(
        self,
        recipe: AirFryerPresetRecipe,
        *,
        chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1,
        ready_start: bool = True,
    ) -> bool:
        """Start cooking with a preset recipe.

        Args:
            recipe: The preset recipe to use. Its ``preheat_time`` is ignored.
            chamber (AirFryerChamber | int): Chamber to cook in. ``BOTH``
                cooks both chambers in sync.
            ready_start (bool): True (the default) waits for the start button
                on the fryer; False starts the cook at once.

        Returns:
            True if the command was successful.
        """
        member = self._validate_chamber(chamber)
        if member is None:
            return False
        prepared = self._prepare_recipe(recipe)
        if prepared is None:
            return False
        cook_configs = self._build_cook_configs(prepared, member)
        return await self._start_cook_configs(
            cook_configs, member, self._get_sync_type(member), ready_start=ready_start
        )

    async def _start_cook_configs(
        self,
        configs: list[models.FryerDualCookConfig],
        chamber: AirFryerChamber,
        sync_type: AirFryerSyncType,
        *,
        ready_start: bool,
    ) -> bool:
        """Send validated configs to ``startMultiCook`` and update the state.

        Args:
            configs: The chamber configs to start.
            chamber: Validated chamber sent as ``workChamber``.
            sync_type: The ``syncType`` to send.
            ready_start: Send ``readyStart``: wait for the start button.

        Returns:
            True if the command was successful.
        """
        start_data = models.FryerDualStartCookData.from_dict(
            {
                'accountId': self.manager.account_id,
                'cookConfigs': [c.to_dict() for c in configs],
                # readyStart False starts the cook at once; True waits for the
                # start button.
                'readyStart': ready_start,
                'syncType': int(sync_type),
                'tempUnit': self.temp_unit.code,
                'workChamber': int(chamber),
            }
        )

        resp = await self.call_bypassv2_api(
            payload_method='startMultiCook',
            data=start_data.to_dict(),
            payload_update=dict(BYPASSV2_SUB_DEVICE_PAYLOAD),
        )
        r = Helpers.process_dev_response(logger, 'set_mode_from_recipe', self, resp)
        if r is None:
            return False

        self._set_reported_sync(sync_type == AirFryerSyncType.SYNC)
        if chamber == AirFryerChamber.WHOLE:
            self._set_reported_work_chamber(AirFryerChamber.WHOLE)
        elif self.work_chamber == AirFryerChamber.WHOLE:
            self._set_reported_work_chamber(None)
        # In a Sync cook with different times, the shorter chamber waits for the
        # difference so both finish together. With ready_start that wait starts
        # only with the cook, so a READY chamber keeps its own cook time.
        longest = max(config.cookSetTime for config in configs)
        separate_times = sync_type == AirFryerSyncType.SYNC and any(
            config.cookSetTime != longest for config in configs
        )
        for config in configs:
            wait_time = longest - config.cookSetTime if separate_times else 0
            if ready_start:
                cook_status = AirFryerCookStatus.READY
            elif wait_time:
                cook_status = AirFryerCookStatus.HOLD
            else:
                cook_status = AirFryerCookStatus.COOKING
            self._chamber_state(AirFryerChamber(config.chamber)).set_state(
                cook_status=cook_status,
                cook_time=config.cookSetTime,
                cook_last_time=wait_time
                if cook_status == AirFryerCookStatus.HOLD
                else config.cookSetTime,
                total_last_time=longest if separate_times else None,
                cook_temp=config.cookTemp,
                command_unit=TemperatureUnits(start_data.tempUnit),
                cook_mode=config.mode,
                recipe=config.recipeName,
            )
        return True

    async def set_chamber_modes(
        self,
        chamber_1: AirFryerPresetRecipe,
        chamber_2: AirFryerPresetRecipe | None = None,
        *,
        sync_type: AirFryerSyncType = AirFryerSyncType.SYNC,
        ready_start: bool = True,
    ) -> bool:
        if AirFryerFeatures.CHAMBER_MODES not in self.features:
            return await super().set_chamber_modes(
                chamber_1, chamber_2, sync_type=sync_type, ready_start=ready_start
            )
        if sync_type not in (
            AirFryerSyncType.OFF,
            AirFryerSyncType.SYNC,
            AirFryerSyncType.MATCH,
        ):
            logger.warning(
                'Invalid chamber sync type %s for %s', sync_type, self.device_name
            )
            return False
        if (chamber_2 is None) != (sync_type == AirFryerSyncType.MATCH):
            logger.warning('Invalid chamber recipe combination for %s', self.device_name)
            return False
        first = self._prepare_recipe(chamber_1)
        if first is None:
            return False
        second = first if chamber_2 is None else self._prepare_recipe(chamber_2)
        if second is None:
            return False
        configs = [
            *self._build_cook_configs(first, AirFryerChamber.CHAMBER_1),
            *self._build_cook_configs(second, AirFryerChamber.CHAMBER_2),
        ]
        return await self._start_cook_configs(
            configs, AirFryerChamber.BOTH, sync_type, ready_start=ready_start
        )

    async def quit_sync(self) -> bool:
        if AirFryerFeatures.CHAMBER_MODES not in self.features:
            return await super().quit_sync()
        resp = await self.call_bypassv2_api(
            payload_method='quitSyncFinish',
            payload_update=dict(BYPASSV2_SUB_DEVICE_PAYLOAD),
        )
        if Helpers.process_dev_response(logger, 'quit_sync', self, resp) is None:
            return False
        self._set_reported_sync(False)
        return True

    async def set_mode(  # noqa: PLR0913
        self,
        cook_time: int,
        cook_temp: int,
        *,
        temp_unit: TemperatureUnits | str | None = None,
        preheat_time: int | None = None,
        cook_mode: str | None = None,
        chamber: AirFryerChamber | int = AirFryerChamber.CHAMBER_1,
        ready_start: bool = True,
    ) -> bool:
        """Set cooking mode with manual parameters.

        Args:
            cook_time: Cooking time in seconds.
            cook_temp: Cooking temperature, in ``temp_unit``.
            temp_unit: Unit of ``cook_temp``; defaults to the device's
                current ``temp_unit``. An unrecognised unit string returns
                False without a request.
            preheat_time: Not used for this device.
            cook_mode: Cook mode, an ``AirFryerCookModes`` key or the API
                mode string (e.g. 'AirFry'). None uses the default preset.
            chamber (AirFryerChamber | int): Chamber to cook in. ``BOTH``
                cooks both chambers in sync.
            ready_start (bool): True (the default) waits for the start button
                on the fryer; False starts the cook at once.

        Returns:
            True if the command was successful.
        """
        del preheat_time  # not supported by this device
        unit = self._resolve_temp_unit(temp_unit)
        if unit is None:
            return False
        recipe = self._recipe_for_set_mode(
            cook_time, cook_temp, cook_mode, None, temp_unit=unit
        )
        if recipe is None:
            return False
        return await self.set_mode_from_recipe(
            recipe, chamber=chamber, ready_start=ready_start
        )
