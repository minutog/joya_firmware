"""Hardware-free checks for the CoreBluetooth adapter and shared GUI."""
import asyncio
import csv
import os
from pathlib import Path
import queue
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6 import QtWidgets
from energy_transport import normalize_device, open_transport, transport_kind
from joya_console_mac import BlePort
from joya_energy_gui import Window
from energy_analysis import PpkMeasurements

FIXTURE = Path(__file__).resolve().parent / 'examples' / 'synthetic_trial'


class MacAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.port = BlePort.__new__(BlePort)
        self.port.lines = queue.Queue()
        self.port.client = Mock(is_connected=True, mtu_size=100)
        self.port.target = None
        self.port.legacy = False
        self.port.authenticated = False
        self.port.smp_ready = False
        self.port.history_ready = False
        self.port.app_id = bytes(range(16))
        self.port.chars = {}
        self.port.subscribed = set()
        self.port.auth_reply = None
        self.port._intentional_disconnect = False
        self.port._closed = False
        self.port._state_seq = 0
        self.port.loop = asyncio.get_running_loop()
        self.port._write = AsyncMock()
        self.port._subscribe = AsyncMock()
        self.port._disconnect = AsyncMock()

    def line(self):
        return self.port.lines.get_nowait().decode().strip()

    async def test_uuid_selection_and_scan(self):
        uuid = 'AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE'
        self.assertEqual(transport_kind('darwin'), 'corebluetooth')
        self.assertEqual(normalize_device(uuid.lower(), 'corebluetooth'), uuid)
        with self.assertRaises(ValueError):
            normalize_device('AA:BB:CC:DD:EE:FF', 'corebluetooth')
        device = SimpleNamespace(address=uuid, name='Joya')
        with patch('joya_console_mac.BleakScanner.discover', AsyncMock(return_value=[device])):
            await self.port._command('SCAN')
        self.assertEqual(self.line(), f'SCAN {uuid} Joya')
        self.assertEqual(self.line(), 'OK SCAN')
        await self.port._command('MAC ' + uuid.lower())
        self.assertEqual(self.port.target, uuid)
        self.port._disconnect.assert_awaited_once()

    async def test_auth_gate_notifications_and_history(self):
        await self.port._command('ENABLE_HISTORY')
        self.assertEqual(self.line(), 'ERR NOT_AUTHENTICATED')
        self.port.authenticated = True
        await self.port._command('ENABLE_HISTORY')
        self.port._write.assert_awaited_with('CMD', b'\x74')
        self.assertEqual(self.line(), 'OK HISTORY_ENABLE_SENT')
        self.port._notify('HISTORY_DATA')(None, bytearray(b'\x01\x02'))
        self.assertEqual(self.line(), 'HISTORY_RX 0102')
        self.port._notify('DIAG')(None, bytearray(b'\xa2\x01'))
        self.assertEqual(self.line(), 'DIAG_RX A201')

    async def test_authentication_and_gatt_read(self):
        async def acknowledge(_name, _value):
            self.port.auth_reply.set_result(5)
        self.port._write.side_effect = acknowledge
        await self.port._command('AUTH')
        self.assertTrue(self.port.authenticated)
        self.assertEqual(self.line(), 'OK AUTH')
        self.port.subscribed.add('DIAG')
        self.port._unsubscribe = AsyncMock()
        self.port._required = Mock(return_value=object())
        self.port.client.read_gatt_char = AsyncMock(return_value=b'\xa2')
        await self.port._command('GATT_READ DIAG')
        self.port._unsubscribe.assert_awaited_once_with('DIAG')
        self.assertEqual(self.line(), 'GATT_VALUE DIAG A2')


class SharedGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_mac_offline_import_and_linux_same_session(self):
        with (FIXTURE / 'diagnostics.csv').open(newline='') as stream:
            records = list(csv.DictReader(stream))
        for kind in ('corebluetooth', 'bridge'):
            window = Window(kind=kind)
            self.assertEqual(window.port.isHidden(), kind == 'corebluetooth')
            window.show_records(records)
            self.assertEqual(len(window.records), len(records))
            samples = PpkMeasurements()
            self.assertEqual(samples.import_csv(FIXTURE / 'synthetic_current.csv',
                'time_unix_s', 'current_mA', 's', 'mA'), 12001)
            window.measurements = samples
            window.region.setRegion(samples.bounds())
            window.usable.setValue(80)
            window.calculate()
            for _ in range(200):
                self.app.processEvents()
                if 'corrected_autonomy_40mah_h' in window.results.toPlainText():
                    break
                import time
                time.sleep(.01)
            self.assertIn('corrected_autonomy_40mah_h', window.results.toPlainText())
            window.close()

    def test_transport_factory_uses_ble_port_only_on_mac(self):
        with patch('joya_console_mac.BlePort') as port:
            self.assertIs(open_transport('corebluetooth'), port.return_value)
            port.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
