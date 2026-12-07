"""check_firmware() request and version parsing."""

from base_test_cases import TestBase
from call_json import ALL_DEVICE_MAP_DICT, DeviceList
from defaults import TestDefaults
from utils import parse_args

from pyvesync.const import ConnectionStatus
from pyvesync.models.vesync_models import ResponseDeviceDetailsModel


def _fw_item(cid: str, name: str, versions: list[tuple[str, str, bool]]) -> dict:
    return {
        'deviceCid': cid,
        'deviceName': name,
        'code': 0,
        'msg': None,
        'firmUpdateInfos': [
            {
                'currentVersion': current,
                'latestVersion': current,
                'releaseNotes': '',
                'pluginName': plugin,
                'isMainFw': main,
            }
            for plugin, current, main in versions
        ],
    }


class TestCheckFirmware(TestBase):
    """check_firmware() includes air fryers."""

    def _add(self, setup_entry: str):
        self.manager.devices.add_device_from_model(
            ResponseDeviceDetailsModel.from_dict(
                DeviceList.device_list_item(ALL_DEVICE_MAP_DICT[setup_entry])
            ),
            self.manager,
        )

    def test_air_fryer_in_request_and_version_set(self):
        # Versions from a Core300S (2.0.00) and a CAF-DC111S-AEU
        # getFirmwareUpdateInfoList response 2026-11-07: mcuFw 1.0.10,
        # then mainFw 2.0.02 (isMainFw).
        self.manager.devices.clear()
        self._add('Core300S')
        self._add('CAF-DC111S-AEU')
        purifier = self.manager.devices.air_purifiers[0]
        fryer = self.manager.devices.air_fryers[0]
        self.mock_api.return_value = (
            {
                'traceId': TestDefaults.trace_id,
                'code': 0,
                'msg': 'request success',
                'result': {
                    'cidFwInfoList': [
                        _fw_item(purifier.cid, purifier.device_name, [('mainFw', '2.0.00', True)]),
                        _fw_item(
                            fryer.cid,
                            fryer.device_name,
                            [('mcuFw', '1.0.10', False), ('mainFw', '2.0.02', True)],
                        ),
                    ]
                },
            },
            200,
        )
        assert self.run_in_loop(self.manager.check_firmware)
        sent = parse_args(self.mock_api)['json_object']
        cids = sent.cidList if hasattr(sent, 'cidList') else sent['cidList']
        assert set(cids) == {purifier.cid, fryer.cid}
        assert fryer.current_firm_version == '2.0.02'
        assert purifier.current_firm_version == '2.0.00'

    def test_offline_devices_left_out(self):
        self.manager.devices.clear()
        self._add('Core300S')
        self._add('CAF-DC111S-AEU')
        fryer = self.manager.devices.air_fryers[0]
        fryer.state.connection_status = ConnectionStatus.OFFLINE
        self.mock_api.return_value = (
            {'traceId': TestDefaults.trace_id, 'code': 0, 'msg': '', 'result': {'cidFwInfoList': []}},
            200,
        )
        purifier = self.manager.devices.air_purifiers[0]
        self.run_in_loop(self.manager.check_firmware)
        sent = parse_args(self.mock_api)['json_object']
        cids = sent.cidList if hasattr(sent, 'cidList') else sent['cidList']
        assert fryer.cid not in cids
        assert purifier.cid in cids

    def test_all_devices_offline_sends_nothing(self):
        self.manager.devices.clear()
        self._add('Core300S')
        self._add('CAF-DC111S-AEU')
        for device in self.manager.devices:
            device.state.connection_status = ConnectionStatus.OFFLINE
        assert self.run_in_loop(self.manager.check_firmware) is False
        self.mock_api.assert_not_called()
        assert 'No online devices to check firmware for' in self.caplog.text

    def test_request_error_without_result_returns_false(self):
        # Response from issue #504: the whole request fails with
        # "device offline" and has no result.
        self.manager.devices.clear()
        self._add('Core300S')
        purifier = self.manager.devices.air_purifiers[0]
        self.mock_api.return_value = (
            {'traceId': TestDefaults.trace_id, 'code': -11300030, 'msg': 'device offline'},
            200,
        )
        assert self.run_in_loop(self.manager.check_firmware) is False
        assert 'Error in firmware update response' in self.caplog.text
        assert 'device offline' in self.caplog.text
        assert purifier.current_firm_version is None

    def test_device_error_in_response_leaves_versions_unset(self):
        # One device answers with an error code and no firmUpdateInfos,
        # the other with its versions.
        self.manager.devices.clear()
        self._add('Core300S')
        self._add('CAF-DC111S-AEU')
        purifier = self.manager.devices.air_purifiers[0]
        fryer = self.manager.devices.air_fryers[0]
        fryer_error = _fw_item(fryer.cid, fryer.device_name, [])
        fryer_error['code'] = -11300030
        fryer_error['msg'] = 'device offline'
        self.mock_api.return_value = (
            {
                'traceId': TestDefaults.trace_id,
                'code': 0,
                'msg': 'request success',
                'result': {
                    'cidFwInfoList': [
                        _fw_item(purifier.cid, purifier.device_name, [('mainFw', '2.0.00', True)]),
                        fryer_error,
                    ]
                },
            },
            200,
        )
        assert self.run_in_loop(self.manager.check_firmware)
        assert purifier.current_firm_version == '2.0.00'
        assert fryer.current_firm_version is None
        assert fryer.latest_firm_version is None
