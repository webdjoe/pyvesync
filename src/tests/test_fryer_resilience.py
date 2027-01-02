"""Air fryer failure resistance and local state consistency tests.

Bad units and failed polls must not raise or wipe the state, a command the
library sends must leave the state in the phase it sent, and invalid times
must be rejected before a request is sent.
"""

import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from base_test_cases import TestBase
from call_json import ALL_DEVICE_MAP_DICT, DeviceList
from defaults import build_bypass_v1_response, build_bypass_v2_response
from test_fryer_captures import _158_status, _cs358_status, _dc601s_status
from test_fryer_chambers import _tf101s_chamber, _tf101s_status
from utils import parse_args

from pyvesync.const import (
    AirFryerChamber,
    AirFryerCookModes,
    AirFryerCookStatus,
    AirFryerPresets,
    ConnectionStatus,
    TemperatureUnits,
)
from pyvesync.device_map import air_fryer_modules
from pyvesync.devices.vesynckitchen import VeSyncAirFryer358
from pyvesync.models.vesync_models import ResponseDeviceDetailsModel
from pyvesync.utils.errors import VeSyncError

V1_OK = (build_bypass_v1_response(result_dict={}), 200)
V2_OK = (build_bypass_v2_response(), 200)

# APK i61.C114379l (DC111SEUConfig): (minimum, maximum, step) in seconds.
DC111S_TIME_LIMITS = {
    'AirFry': (60, 3600, 60),
    'Bake': (60, 3600, 60),
    'Roast': (60, 3600, 60),
    'Grill': (60, 3600, 60),
    'Reheat': (60, 3600, 60),
    'Dry': (1800, 86400, 1800),
    'Proof': (900, 43200, 900),
}

# APK picker logic over the TF101S and TF102S N() tables. Nothing from a fryer tests
# these; captured TF101S times (480, 1200) are in range.
TF102S_TIME_LIMITS = {
    'AirFry': (60, 3600, 60),
    'Roast': (60, 14400, 60),
    'Bake': (60, 14400, 60),
    'Grill': (60, 1800, 60),
    'Reheat': (60, 3600, 60),
}
TF101S_TIME_LIMITS = {**TF102S_TIME_LIMITS, 'Dry': (1800, 172800, 1800)}
TF_TIME_CASES = [
    *(('CAF-TF101S', mode, limits) for mode, limits in TF101S_TIME_LIMITS.items()),
    *(('CAF-TF102S', mode, limits) for mode, limits in TF102S_TIME_LIMITS.items()),
]

# APK i61.j (CS358Config): every mode's picker is 1-60 min in 1 min steps. Captured
# CS358 times (60, 360, 900 and 1380 s) are in range.
CS358_TIME_LIMITS = (60, 3600, 60)


def _age(state, seconds: int) -> None:
    """Move a running state's countdown start back by ``seconds``."""
    state.last_timestamp = datetime.now(UTC) - timedelta(seconds=seconds)


class TestFryerResilience(TestBase):
    """Failure resistance and state consistency of the air fryer classes."""

    def _sent(self) -> dict:
        return parse_args(self.mock_api)['json_object']

    def _send(self, method, *args, ok=V1_OK, **kwargs):
        self.mock_api.reset_mock()
        self.mock_api.return_value = ok
        return self.run_in_loop(method, *args, **kwargs)

    # Temperature units

    def test_turboblaze_positional_status(self):
        from pyvesync.models.fryer_models import FryerTurboBlazeDetailResult

        status = _dc601s_status('cooking')['result']['result']
        result = FryerTurboBlazeDetailResult.from_dict(status)
        positional = FryerTurboBlazeDetailResult(
            result.stepArray, result.cookMode, result.tempUnit, result.stepIndex,
            result.cookStatus, result.preheatSetTime, result.preheatLastTime,
            result.preheatEndTime, result.preheatTemp, result.startTime,
            result.totalTimeRemaining, result.currentTemp, result.shakeStatus,
        )
        assert positional == result
        del status['tempUnit']
        assert FryerTurboBlazeDetailResult.from_dict(status).tempUnit is None
        assert 'tempUnit' not in status

    @pytest.mark.parametrize('override', [False, True])
    @pytest.mark.parametrize('entry', ['CS158-AF', 'CAF-DC601S', 'CAF-TF101S'])
    def test_command_keeps_sent_unit(self, entry, override):
        fryer = self.get_device('air_fryers', entry)
        kwargs = {}
        if entry == 'CS158-AF':
            status = _158_status(currentTemp=108)
            status['result']['returnStatus']['tempUnit'] = None
        else:
            if entry == 'CAF-TF101S':
                status = _tf101s_status([_tf101s_chamber(1, 'cooking')], work_chamber=1)
                kwargs['chamber'] = AirFryerChamber.BOTH
            else:
                status = _dc601s_status('cooking')
            status['result']['result']['tempUnit'] = None
        self._send(fryer.update, ok=(status, 200))
        assert 'unit' not in fryer.state.readings['cook_set_temp']
        previous_sensor = fryer.state.readings.get('current_temp')

        def acknowledge(*args, **kwargs):
            if override:
                fryer.temp_unit = 'f' if fryer.is_dual_chamber else 'c'
            return V1_OK if entry == 'CS158-AF' else V2_OK

        self.mock_api.side_effect = acknowledge
        assert self.run_in_loop(
            fryer.set_mode, cook_time=600, cook_temp=350, temp_unit='f', **kwargs
        )
        body = self._sent()
        if entry == 'CS158-AF':
            assert body['jsonCmd']['cookMode']['tempUnit'] == 'fahrenheit'
        else:
            assert body['payload']['data']['tempUnit'] == ('c' if fryer.is_dual_chamber else 'f')
        assert fryer.state.readings.get('current_temp') == previous_sensor
        states = [fryer.state, fryer.state_chamber_2] if fryer.is_dual_chamber else [fryer.state]
        for state in states:
            assert state.readings['cook_set_temp']['unit'] == ('°C' if fryer.is_dual_chamber else '°F')
            assert state.readings['cook_set_temp']['value'] == (175 if fryer.is_dual_chamber else 350)
        self.mock_api.side_effect = None
        self._send(fryer.update, ok=(status, 200))
        assert 'unit' not in fryer.state.readings['cook_set_temp']

    def test_bad_temp_unit_setter_keeps_unit_and_warns(self):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        fryer.temp_unit = 'kelvin'
        assert fryer.temp_unit == TemperatureUnits.FAHRENHEIT
        assert 'kelvin' in self.caplog.text

    @pytest.mark.parametrize('unit', ['x', 'foo', None])
    def test_158_poll_with_bad_unit_still_updates_state(self, unit):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        status = _158_status(currentTemp=108)
        status['result']['returnStatus']['tempUnit'] = unit
        self._send(fryer.update, ok=(status, 200))
        assert fryer.state.cook_status == AirFryerCookStatus.COOKING
        assert fryer.temp_unit == TemperatureUnits.FAHRENHEIT
        assert fryer.state.readings["current_temp"]["value"] == 108
        assert 'unit' not in fryer.state.readings["current_temp"]
        assert 'unit' not in fryer.state.readings["cook_set_temp"]
        for override in ('fahrenheit', 'c'):
            fryer.temp_unit = override
            assert 'unit' not in fryer.state.readings['current_temp']
            assert 'unit' not in fryer.state.readings['cook_set_temp']

    def test_unit_override_keeps_stored_temperature_units(self):
        fryer = self.get_device('air_fryers', 'CAF-DC601S')
        status = _dc601s_status('cooking')
        self._send(fryer.update, ok=(status, 200))
        fryer.temp_unit = 'c'
        assert fryer.temp_unit == TemperatureUnits.CELSIUS
        assert fryer.state.readings['current_temp']['value'] == 234
        assert fryer.state.readings['current_temp']['unit'] == '°F'
        assert fryer.state.readings['cook_set_temp']['unit'] == '°F'
        status['result']['result']['tempUnit'] = 'c'
        self._send(fryer.update, ok=(status, 200))
        assert fryer.state.readings['current_temp']['value'] == 112
        assert fryer.state.readings['current_temp']['unit'] == '°C'
        assert fryer.state.readings['cook_set_temp']['unit'] == '°C'

    def test_invalid_step_keeps_temperature_units(self):
        fryer = self.get_device('air_fryers', 'CAF-DC601S')
        self._send(fryer.update, ok=(_dc601s_status('cooking'), 200))
        status = _dc601s_status('cooking', step_index=3)
        status['result']['result']['tempUnit'] = 'c'
        self._send(fryer.update, ok=(status, 200))
        assert fryer.state.readings['current_temp']['value'] == 234
        assert fryer.state.readings['cook_set_temp']['value'] == 330
        assert fryer.state.readings['current_temp']['unit'] == '°F'
        assert fryer.state.readings['cook_set_temp']['unit'] == '°F'

    def test_turboblaze_poll_with_null_unit_still_updates_state(self):
        fryer = self.get_device('air_fryers', 'CAF-DC601S')
        status = _dc601s_status('cooking')
        status['result']['result']['tempUnit'] = None
        self._send(fryer.update, ok=(status, 200))
        assert fryer.state.cook_status == AirFryerCookStatus.COOKING
        assert fryer.temp_unit == TemperatureUnits.FAHRENHEIT

    def test_cs358_poll_with_null_unit_still_updates_state(self):
        fryer = self.get_device('air_fryers', 'CS358-AF')
        status = _cs358_status('cooking')
        status['result']['result']['tempUnit'] = None
        self._send(fryer.update, ok=(status, 200))
        assert fryer.state.cook_status == AirFryerCookStatus.COOKING
        assert fryer.temp_unit == TemperatureUnits.FAHRENHEIT

    @pytest.mark.parametrize('unit', ['x', None, 'missing'])
    def test_dual_poll_with_bad_or_missing_unit_still_updates_state(self, unit):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        status = _tf101s_status([_tf101s_chamber(1, 'cooking')], work_chamber=1)
        if unit == 'missing':
            del status['result']['result']['tempUnit']
        else:
            status['result']['result']['tempUnit'] = unit
        self._send(fryer.update, ok=(status, 200))
        assert fryer.state_chamber_1.cook_status == AirFryerCookStatus.COOKING
        assert fryer.temp_unit == TemperatureUnits.CELSIUS

    def test_recipe_with_bad_unit_returns_false_without_request(self):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        recipe = replace(fryer.get_mode_recipe(), temp_unit='kelvin')
        assert self._send(fryer.set_mode_from_recipe, recipe) is False
        assert self.mock_api.call_count == 0
        assert 'kelvin' in self.caplog.text

    # CS158 stop / resume

    def test_158_stop_in_standby_sends_cook_stop(self):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        assert self._send(fryer.stop) is True
        assert self._sent()['jsonCmd'] == {'cookMode': {'cookStatus': 'stop'}}
        assert fryer.state.cook_status == AirFryerCookStatus.COOK_STOP

    def test_158_resume_in_standby_sends_cook_resume(self):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        assert self._send(fryer.resume) is True
        assert self._sent()['jsonCmd'] == {'cookMode': {'cookStatus': 'cooking'}}
        assert fryer.state.cook_status == AirFryerCookStatus.COOKING

    def test_158_resume_while_cooking_keeps_countdown(self):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        assert self._send(fryer.set_mode, cook_time=600, cook_temp=350, ready_start=False)
        _age(fryer.state, 300)
        assert self._send(fryer.resume) is True
        assert self._sent()['jsonCmd'] == {'cookMode': {'cookStatus': 'cooking'}}
        assert fryer.state.cook_time_remaining <= 300

    def test_158_resume_while_preheating_keeps_countdown(self):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        assert self._send(
            fryer.set_mode, cook_time=600, cook_temp=350, preheat_time=300, ready_start=False
        )
        _age(fryer.state, 120)
        assert self._send(fryer.resume) is True
        assert self._sent()['jsonCmd'] == {'preheat': {'preheatStatus': 'heating'}}
        assert fryer.state.preheat_time_remaining <= 180

    @pytest.mark.parametrize(
        ('preheat_time', 'key', 'status_key', 'running'),
        [
            (None, 'cookMode', 'cookStatus', 'cooking'),
            (300, 'preheat', 'preheatStatus', 'heating'),
        ],
    )
    def test_158_commands_keep_state_in_the_sent_phase(
        self, preheat_time, key, status_key, running
    ):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        assert self._send(
            fryer.set_mode,
            cook_time=600,
            cook_temp=350,
            preheat_time=preheat_time,
            ready_start=False,
        )
        for method, value in [
            (fryer.stop, 'stop'),
            (fryer.stop, 'stop'),
            (fryer.resume, running),
            (fryer.resume, running),
            (fryer.stop, 'stop'),
        ]:
            assert self._send(method) is True
            assert self._sent()['jsonCmd'] == {key: {status_key: value}}
        assert self._send(fryer.end) is True
        assert self._sent()['jsonCmd'] == {key: {status_key: 'end'}}
        assert fryer.state.cook_status == AirFryerCookStatus.STANDBY

    def test_158_stopped_preheat_keeps_remaining_on_resume(self):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        assert self._send(
            fryer.set_mode, cook_time=600, cook_temp=350, preheat_time=300, ready_start=False
        )
        _age(fryer.state, 120)
        assert self._send(fryer.stop)
        assert fryer.state.preheat_time_remaining <= 180
        assert self._send(fryer.resume)
        assert fryer.state.preheat_time_remaining <= 180

    # Dual end

    def _poll_dual(self, fryer, items, work_chamber, sync_type=0):
        self._send(fryer.update, ok=(_tf101s_status(items, work_chamber, sync_type), 200))

    def test_end_chamber_1_during_whole_cook_sends_whole(self):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        self._poll_dual(fryer, [_tf101s_chamber(3, 'cooking')], work_chamber=3)
        assert fryer.work_chamber == AirFryerChamber.WHOLE
        assert self._send(fryer.end, ok=V2_OK) is True
        assert self._sent()['payload']['data'] == {'chamber': 3}
        assert fryer.state_chamber_1.cook_status == AirFryerCookStatus.STANDBY
        assert fryer.work_chamber is None

    def test_local_whole_start_then_end_sends_whole(self):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        assert self._send(fryer.set_mode, 1200, 200, chamber=AirFryerChamber.WHOLE, ok=V2_OK)
        assert fryer.work_chamber == AirFryerChamber.WHOLE
        assert self._send(fryer.end, ok=V2_OK) is True
        assert self._sent()['payload']['data'] == {'chamber': 3}

    def test_single_chamber_start_after_whole_ends_chamber_1(self):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        self._poll_dual(fryer, [_tf101s_chamber(3, 'cooking')], work_chamber=3)
        assert self._send(fryer.set_mode, 1200, 200, ok=V2_OK)
        assert fryer.work_chamber is None
        assert self._send(fryer.end, ok=V2_OK) is True
        assert self._sent()['payload']['data'] == {'chamber': 1}

    def test_end_both_clears_work_chamber(self):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        items = [_tf101s_chamber(1, 'cooking'), _tf101s_chamber(2, 'cooking')]
        self._poll_dual(fryer, items, work_chamber=4, sync_type=2)
        assert self._send(fryer.end, AirFryerChamber.BOTH, ok=V2_OK) is True
        assert fryer.work_chamber is None

    # Times

    @pytest.mark.parametrize(
        ('setup_entry', 'kwargs'),
        [
            ('CS158-AF', {'cook_time': 0}),
            ('CS158-AF', {'cook_time': 30}),
            ('CS158-AF', {'cook_time': -600}),
            ('CS158-AF', {'cook_time': 600, 'preheat_time': 30}),
            ('CS158-AF', {'cook_time': 600, 'preheat_time': -60}),
            ('CAF-DC601S', {'cook_time': 0}),
            ('CAF-DC601S', {'cook_time': -5}),
            ('CAF-DC601S', {'cook_time': 600, 'preheat_time': -5}),
            ('CS358-AF', {'cook_time': 0}),
            ('CS358-AF', {'cook_time': -5}),
            ('CS358-AF', {'cook_time': 600, 'preheat_time': -5}),
            ('CAF-TF101S', {'cook_time': 0, 'chamber': AirFryerChamber.BOTH}),
        ],
    )
    def test_invalid_times_rejected_without_request(self, setup_entry, kwargs):
        fryer = self.get_device('air_fryers', setup_entry)
        temp = fryer.temp_limits().min_temp
        assert self._send(fryer.set_mode, cook_temp=temp, **kwargs) is False
        assert self.mock_api.call_count == 0

    def test_float_cook_time_stored_as_whole_seconds(self):
        fryer = self.get_device('air_fryers', 'CAF-DC601S')
        assert self._send(fryer.set_mode, cook_time=600.5, cook_temp=400, ok=V2_OK)
        assert self._sent()['payload']['data']['startAct']['cookSetTime'] == 600
        assert fryer.state.cook_set_time == 600
        assert isinstance(fryer.state.cook_set_time, int)

    # CAF-DC111S-AEU per-mode time limits (APK i61.C114379l, DC111SEUConfig)

    @pytest.mark.parametrize('mode', list(DC111S_TIME_LIMITS))
    @pytest.mark.parametrize('boundary', [0, 1])
    @pytest.mark.parametrize('chamber', [AirFryerChamber.CHAMBER_1, AirFryerChamber.CHAMBER_2])
    def test_dc111s_time_limit_boundaries_are_sent(self, mode, boundary, chamber):
        fryer = self.get_device('air_fryers', 'CAF-DC111S-AEU')
        seconds = DC111S_TIME_LIMITS[mode][boundary]
        recipe = replace(fryer.get_mode_recipe(mode), cook_time=seconds)
        assert self._send(fryer.set_mode_from_recipe, recipe, chamber=chamber, ok=V2_OK)
        assert self._sent()['payload']['data']['cookConfigs'][0]['cookSetTime'] == seconds

    @pytest.mark.parametrize('mode', list(DC111S_TIME_LIMITS))
    @pytest.mark.parametrize('bad_kind', ['below', 'above', 'off_step', 'bool', 'fraction', 'text'])
    def test_dc111s_invalid_mode_times_send_no_request(self, mode, bad_kind):
        fryer = self.get_device('air_fryers', 'CAF-DC111S-AEU')
        low, high, _ = DC111S_TIME_LIMITS[mode]
        seconds = {
            'below': low - 1,
            'above': high + 1,
            'off_step': low + 1,
            'bool': True,
            'fraction': low + 0.5,
            'text': 'ten minutes',
        }[bad_kind]
        recipe = replace(fryer.get_mode_recipe(mode), cook_time=seconds)
        assert self._send(fryer.set_mode_from_recipe, recipe, ok=V2_OK) is False
        assert self.mock_api.call_count == 0

    @pytest.mark.parametrize('seconds', [600, 600.0, '600'])
    def test_dc111s_whole_number_times_are_sent_as_int(self, seconds):
        fryer = self.get_device('air_fryers', 'CAF-DC111S-AEU')
        assert self._send(fryer.set_mode, seconds, 180, ok=V2_OK)
        sent = self._sent()['payload']['data']['cookConfigs'][0]['cookSetTime']
        assert sent == 600
        assert isinstance(sent, int)

    def test_dc111s_default_recipes_are_within_their_limits(self):
        fryer = self.get_device('air_fryers', 'CAF-DC111S-AEU')
        for mode in DC111S_TIME_LIMITS:
            recipe = fryer.get_mode_recipe(mode)
            assert self._send(fryer.set_mode_from_recipe, recipe, ok=V2_OK), mode

    def test_dc111s_off_step_time_is_rejected_while_temperature_rounds(self):
        fryer = self.get_device('air_fryers', 'CAF-DC111S-AEU')
        assert self._send(fryer.set_mode, 90, 180, ok=V2_OK) is False
        assert self._send(fryer.set_mode, 120, 183, ok=V2_OK)
        assert self._sent()['payload']['data']['cookConfigs'][0]['cookTemp'] == 185

    def test_time_limits_are_declared_only_on_listed_fryers(self):
        limited = ('CAF-DC111S-AEU', 'CAF-TF101S', 'CAF-TF102S', 'CS358-AF')
        for entry in air_fryer_modules:
            limits = {k: m.time_limits for k, m in entry.cook_modes.items()}
            if entry.setup_entry in limited:
                assert all(limit is not None for limit in limits.values()), entry.setup_entry
            else:
                assert all(limit is None for limit in limits.values()), entry.setup_entry

    @pytest.mark.parametrize(('setup_entry', 'mode', 'limits'), TF_TIME_CASES)
    def test_tf_mode_limits_match_the_app(self, setup_entry, mode, limits):
        fryer = self.get_device('air_fryers', setup_entry)
        declared = fryer.get_cook_mode(mode).time_limits
        assert declared is not None
        assert (declared.min_seconds, declared.max_seconds, declared.step_seconds) == limits

    @pytest.mark.parametrize(('setup_entry', 'mode', 'limits'), TF_TIME_CASES)
    def test_tf_valid_times_are_sent(self, setup_entry, mode, limits):
        fryer = self.get_device('air_fryers', setup_entry)
        low, high, step = limits
        for seconds in (low, low + step, high):
            recipe = replace(fryer.get_mode_recipe(mode), cook_time=seconds)
            assert self._send(fryer.set_mode_from_recipe, recipe, ok=V2_OK), seconds
            assert self._sent()['payload']['data']['cookConfigs'][0]['cookSetTime'] == seconds

    @pytest.mark.parametrize(('setup_entry', 'mode', 'limits'), TF_TIME_CASES)
    @pytest.mark.parametrize('bad_kind', ['below', 'above', 'off_step'])
    def test_tf_invalid_times_send_no_request(self, setup_entry, mode, limits, bad_kind):
        fryer = self.get_device('air_fryers', setup_entry)
        low, high, step = limits
        seconds = {'below': low - 1, 'above': high + step, 'off_step': low + 1}[bad_kind]
        recipe = replace(fryer.get_mode_recipe(mode), cook_time=seconds)
        assert self._send(fryer.set_mode_from_recipe, recipe, ok=V2_OK) is False
        assert self.mock_api.call_count == 0

    # CS358-AF time limits (APK i61.j)

    @pytest.mark.parametrize('mode', list(ALL_DEVICE_MAP_DICT['CS358-AF'].cook_modes))
    def test_cs358_mode_limits_match_the_app(self, mode):
        fryer = self.get_device('air_fryers', 'CS358-AF')
        declared = fryer.get_cook_mode(mode).time_limits
        assert declared is not None
        assert (
            declared.min_seconds,
            declared.max_seconds,
            declared.step_seconds,
        ) == CS358_TIME_LIMITS

    @pytest.mark.parametrize('seconds', [60, 120, 3600])
    def test_cs358_valid_times_are_sent(self, seconds):
        fryer = self.get_device('air_fryers', 'CS358-AF')
        assert self._send(fryer.set_mode, seconds, 350, ok=V2_OK)
        assert self._sent()['payload']['data']['startAct']['cookSetTime'] == seconds

    @pytest.mark.parametrize('seconds', [30, 59, 61, 90, 3660, 7200])
    def test_cs358_invalid_times_send_no_request(self, seconds):
        fryer = self.get_device('air_fryers', 'CS358-AF')
        assert self._send(fryer.set_mode, seconds, 350, ok=V2_OK) is False
        assert self.mock_api.call_count == 0

    @pytest.mark.parametrize('setup_entry', ['CAF-TF101S', 'CAF-TF102S'])
    def test_tf_default_recipes_are_within_their_limits(self, setup_entry):
        fryer = self.get_device('air_fryers', setup_entry)
        for mode in fryer.cook_modes:
            recipe = fryer.get_mode_recipe(mode)
            assert self._send(fryer.set_mode_from_recipe, recipe, ok=V2_OK), mode

    @pytest.mark.parametrize('seconds', [480, 1200])
    def test_tf101s_captured_times_are_accepted(self, seconds):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        assert self._send(fryer.set_mode, seconds, 150, ok=V2_OK)

    @pytest.mark.parametrize('setup_entry', ['CAF-TF101S', 'CAF-TF102S'])
    @pytest.mark.parametrize(
        'chamber', [AirFryerChamber.CHAMBER_1, AirFryerChamber.WHOLE, AirFryerChamber.BOTH]
    )
    def test_tf_time_off_the_step_is_refused_on_every_path(self, setup_entry, chamber):
        # 90 s was sent before these limits existed.
        fryer = self.get_device('air_fryers', setup_entry)
        temp = fryer.temp_limits().min_temp
        assert self._send(fryer.set_mode, 90, temp, chamber=chamber, ok=V2_OK) is False
        assert self.mock_api.call_count == 0

    # Failed polls

    @pytest.mark.parametrize(
        'response',
        [
            (None, 200),
            ({'code': 0, 'result': None}, 200),
            (build_bypass_v1_response(code=-11000000), 200),
        ],
    )
    def test_158_failed_poll_keeps_state(self, response):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        self._send(fryer.update, ok=(_158_status(currentTemp=108), 200))
        self._send(fryer.update, ok=response)
        assert fryer.state.cook_status == AirFryerCookStatus.COOKING
        assert fryer.state.cook_set_temp == 350
        assert fryer.state.readings['current_temp']['value'] == 108
        assert fryer.state.readings['current_temp']['unit'] == '°F'

    def test_158_unknown_status_keeps_state(self):
        fryer = self.get_device('air_fryers', 'CS158-AF')
        self._send(fryer.update, ok=(_158_status(currentTemp=108), 200))
        unknown = _158_status()
        unknown['result']['returnStatus']['cookStatus'] = 'bogus'
        self._send(fryer.update, ok=(unknown, 200))
        assert fryer.state.readings['current_temp']['value'] == 108
        assert fryer.state.readings['current_temp']['unit'] == '°F'
        assert fryer.state.cook_status == AirFryerCookStatus.COOKING
        assert 'bogus' in self.caplog.text

    @pytest.mark.parametrize(
        'response',
        [
            (None, 200),
            (build_bypass_v2_response(inner_code=11000000), 200),
            (_dc601s_status('cooking', step_index=3), 200),
            (_dc601s_status('bogus'), 200),
        ],
    )
    def test_turboblaze_failed_poll_keeps_state(self, response):
        fryer = self.get_device('air_fryers', 'CAF-DC601S')
        self._send(fryer.update, ok=(_dc601s_status('cooking'), 200))
        self._send(fryer.update, ok=response)
        assert fryer.state.cook_status == AirFryerCookStatus.COOKING

    @pytest.mark.parametrize(
        'response',
        [
            (None, 200),
            (build_bypass_v2_response(inner_code=11000000), 200),
            # Malformed input: stepIndex past the single step.
            (_cs358_status('cooking', step_index=3), 200),
            (_cs358_status('bogus'), 200),
        ],
    )
    def test_cs358_failed_poll_keeps_state(self, response):
        fryer = self.get_device('air_fryers', 'CS358-AF')
        cooking = _cs358_status('cooking', step={'cookLastTime': 898}, total=898)
        self._send(fryer.update, ok=(cooking, 200))
        self._send(fryer.update, ok=response)
        assert fryer.state.cook_status == AirFryerCookStatus.COOKING
        assert (
            fryer.state.cook_set_time,
            fryer.state.cook_last_time,
            fryer.state.cook_set_temp,
        ) == (900, 898, 350)

    @pytest.mark.parametrize(
        'response',
        [
            (None, 200),
            (build_bypass_v2_response(inner_code=11000000), 200),
        ],
    )
    def test_dual_failed_poll_keeps_state(self, response):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        items = [_tf101s_chamber(1, 'cooking'), _tf101s_chamber(2, 'cooking')]
        self._poll_dual(fryer, items, work_chamber=4, sync_type=2)
        self._send(fryer.update, ok=response)
        assert fryer.state_chamber_1.cook_status == AirFryerCookStatus.COOKING
        assert fryer.state_chamber_2.cook_status == AirFryerCookStatus.COOKING
        assert fryer.work_chamber == AirFryerChamber.BOTH
        assert fryer.sync_chambers is True

    def test_dual_unknown_chamber_status_keeps_that_chamber(self):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        items = [_tf101s_chamber(1, 'cooking'), _tf101s_chamber(2, 'cooking')]
        self._poll_dual(fryer, items, work_chamber=4)
        items = [_tf101s_chamber(1, 'bogus'), _tf101s_chamber(2, 'cooking')]
        status = _tf101s_status(items, work_chamber=4)
        status['result']['result']['tempUnit'] = 'f'
        self._send(fryer.update, ok=(status, 200))
        assert fryer.state_chamber_1.cook_status == AirFryerCookStatus.COOKING
        assert fryer.state_chamber_1.readings['cook_set_temp']['unit'] == '°C'
        assert fryer.state_chamber_2.readings['cook_set_temp']['unit'] == '°F'
        assert 'bogus' in self.caplog.text

    def test_dual_offline_poll_marks_both_chambers(self):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        self._poll_dual(fryer, [_tf101s_chamber(1, 'cooking')], work_chamber=1)
        self._send(fryer.update, ok=(build_bypass_v2_response(code=4041004), 200))
        assert fryer.state_chamber_1.connection_status == ConnectionStatus.OFFLINE
        assert fryer.state_chamber_2.connection_status == ConnectionStatus.OFFLINE
        assert fryer.state_chamber_2.last_update_ts == fryer.state_chamber_1.last_update_ts

    # set_mode_from_recipe

    @pytest.mark.parametrize(
        ('setup_entry', 'preset'),
        [('CAF-DC601S', 'custom'), ('CS158-AF', 'bake'), ('CAF-TF101S', 'broil')],
    )
    def test_recipe_with_mode_fryer_lacks_is_rejected(self, setup_entry, preset):
        fryer = self.get_device('air_fryers', setup_entry)
        # 350 F is inside every default mode's range, so only the mode can fail.
        recipe = replace(getattr(AirFryerPresets, preset), target_temp=350, temp_unit='f')
        assert self._send(fryer.set_mode_from_recipe, recipe) is False
        assert self.mock_api.call_count == 0
        assert recipe.cook_mode in self.caplog.text

    def test_recipe_mode_key_is_sent_as_api_mode(self):
        fryer = self.get_device('air_fryers', 'CAF-DC601S')
        recipe = replace(fryer.get_mode_recipe(AirFryerCookModes.ROAST), cook_mode='roast')
        assert self._send(fryer.set_mode_from_recipe, recipe, ok=V2_OK) is True
        assert self._sent()['payload']['data']['mode'] == 'Roast'
        assert fryer.state.cook_mode == 'Roast'
        assert recipe.cook_mode == 'roast'

    def test_out_of_range_log_names_mode_whose_limits_apply(self):
        fryer = self.get_device('air_fryers', 'CAF-TF101S')
        self.caplog.set_level(logging.WARNING)
        assert fryer.prepare_temperature(500, 'Grill') is None
        assert 'Grill range' in self.caplog.text
        self.caplog.clear()
        assert fryer.prepare_temperature(500, 'Nope') is None
        assert 'AirFry range' in self.caplog.text

    # Shared presets

    def test_default_preset_is_per_device(self):
        first = self.get_device('air_fryers', 'CAF-DC601S')
        second = type(first)(
            _details('CAF-DC601S'), self.manager, ALL_DEVICE_MAP_DICT['CAF-DC601S']
        )
        first.default_preset.cook_time = 42
        assert second.default_preset.cook_time != 42
        assert AirFryerPresets.air_fry.cook_time != 42

    # CS358-AF config module and Celsius limits

    @pytest.mark.parametrize(
        'module', ['WFBO_AFR_CS358-AF_EU', 'WiFiBTOnboarding_AirFryer_CS358-AF_XX']
    )
    def test_cs358_other_config_module_is_skipped(self, module):
        config = DeviceList.device_list_item(ALL_DEVICE_MAP_DICT['CS358-AF'])
        config['configModule'] = module
        details = ResponseDeviceDetailsModel.from_dict(config)
        with pytest.raises(VeSyncError):
            VeSyncAirFryer358(details, self.manager, ALL_DEVICE_MAP_DICT['CS358-AF'])
        self.manager.devices.add_device_from_model(details, self.manager)
        assert self.manager.devices.air_fryers == []
        assert module in self.caplog.text
        assert self.mock_api.call_count == 0

    def test_cs358_us_config_module_is_discovered(self):
        self.manager.devices.add_device_from_model(_details('CS358-AF'), self.manager)
        assert [type(f).__name__ for f in self.manager.devices.air_fryers] == [
            'VeSyncAirFryer358'
        ]

    @pytest.mark.parametrize(
        'status', ['standby', 'ready', 'heating', 'preheatStop', 'cooking', 'pullOut']
    )
    def test_cs358_handoff_requires_preheat_end(self, status):
        fryer = self.get_device('air_fryers', 'CS358-AF')
        steps = [] if status == 'standby' else None
        self._send(fryer.update, ok=(_cs358_status(status, steps=steps), 200))
        assert self._send(fryer.cook_from_preheat, ok=V2_OK) is False
        assert self.mock_api.call_count == 0

    def test_cs358_rejected_handoff_keeps_state(self):
        fryer = self.get_device('air_fryers', 'CS358-AF')
        preheat_end = _cs358_status('preheatEnd', preheat=(240, 0, 350))
        self._send(fryer.update, ok=(preheat_end, 200))
        rejected = (build_bypass_v2_response(inner_code=11000000), 200)
        assert self._send(fryer.cook_from_preheat, ok=rejected) is False
        assert self.mock_api.call_count == 1  # sent, then refused
        assert fryer.state.cook_status == AirFryerCookStatus.PREHEAT_END
        assert fryer.state.cook_set_time == 900

    # 72 C rounds to 70 C and 208 C to 210 C, both outside 75-205 C.
    @pytest.mark.parametrize('temp', [72, 208])
    def test_cs358_celsius_outside_range_rejected_without_request(self, temp):
        fryer = self.get_device('air_fryers', 'CS358-AF')
        fryer.temp_unit = TemperatureUnits.CELSIUS
        assert self._send(fryer.set_mode, cook_time=360, cook_temp=temp, ok=V2_OK) is False
        assert self.mock_api.call_count == 0


def _details(setup_entry: str) -> ResponseDeviceDetailsModel:
    """Return device-list details for a setup entry."""
    return ResponseDeviceDetailsModel.from_dict(
        DeviceList.device_list_item(ALL_DEVICE_MAP_DICT[setup_entry])
    )
