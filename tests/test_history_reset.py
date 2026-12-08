import struct
import sys
import unittest
import queue
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'ota'))
from diag_history_client import HistoryClient, TimeReferences, RECORD


class Bridge:
    def __init__(self, references):
        self.references = references
        self.boot = 10
        self.first = 2
        self.next = 4
        self.reject = False

    def bridge_command(self, command, expected):
        if command == 'GATT_READ HISTORY_INFO':
            data = struct.pack('<BBBBIIIII', 1, 20, 0, 0,
                               self.boot, self.first, self.next, 12345, 0)
            return 'GATT_VALUE HISTORY_INFO ' + data.hex().upper()
        if command == 'GATT_WRITE HISTORY_CTRL 05':
            if self.reject:
                raise RuntimeError('ERR GATT_WRITE HISTORY_CTRL')
            self.boot += 1
            self.first = self.next = 1
            self.references.receive_a2(struct.pack('<BII', 0xA2, 12345, self.boot),
                                       datetime.now(timezone.utc))
            return 'OK GATT_WRITE HISTORY_CTRL'
        raise AssertionError(command)


class HistoryResetTest(unittest.TestCase):
    def setUp(self):
        self.references = TimeReferences()
        self.bridge = Bridge(self.references)
        self.history = HistoryClient(self.bridge, self.references)
        self.history.enabled = True
        self.history.saved = (10, 2, 3)

    def test_reset_changes_boot_counters_and_reference(self):
        info = self.history.reset()
        self.assertEqual((info['boot_id'], info['first'], info['next'], info['state']),
                         (11, 1, 1, 0))
        self.assertIsNone(self.history.saved)
        self.assertEqual(self.references.for_boot(11)[0][0], 12345)
        with self.assertRaisesRegex(RuntimeError, 'Primero descargá'):
            self.history.confirm(3)

    def test_rejected_reset_preserves_confirmation(self):
        self.bridge.reject = True
        with self.assertRaises(RuntimeError):
            self.history.reset()
        self.assertEqual(self.history.saved, (10, 2, 3))


class ReportBridge:
    def __init__(self):
        self.events = queue.Queue()
        self.history_backlog = []
        self.report_id = 123
        self.available = True
        self.state = 0
        self.delivered = 0
        self.fail_delete = False
        self.ram_state = 0
        self.ram_end_next = 0
        self.commands = []
        self.pending_report_reads = 0
        self.pending_ram_reads = 0

    def clear_events(self):
        while not self.events.empty():
            self.events.get_nowait()

    def bridge_command(self, command, expected):
        self.commands.append(command)
        if command == 'GATT_READ HISTORY_INFO':
            if self.pending_ram_reads:
                self.pending_ram_reads -= 1
                if not self.pending_ram_reads:
                    self.ram_state = 2
            data = struct.pack('<BBBBIIIII', 1, 20, self.ram_state,
                               2 if self.available else 0, 999, 1, 1, 5000,
                               self.ram_end_next)
            return 'GATT_VALUE HISTORY_INFO ' + data.hex().upper()
        if command == 'GATT_READ HISTORY_CTRL':
            if self.pending_report_reads:
                self.pending_report_reads -= 1
                if not self.pending_report_reads:
                    self.state = 2
            data = struct.pack('<BBBBQIII', 1, 3, 2, self.state,
                               self.report_id, 77, 4000, self.delivered)
            return 'GATT_VALUE HISTORY_CTRL ' + data.hex().upper()
        if command == 'GATT_WRITE HISTORY_CTRL 04':
            self.state = 3
            self.ram_state = 3
            return 'OK GATT_WRITE HISTORY_CTRL'
        if command.startswith('GATT_WRITE HISTORY_CTRL 02'):
            self.ram_state = 1 if self.pending_ram_reads else 2
            self.ram_end_next = 1
            return 'OK GATT_WRITE HISTORY_CTRL'
        if command == 'GATT_WRITE HISTORY_CTRL 05':
            self.available = False
            self.ram_state = 0
            self.ram_end_next = 0
            return 'OK GATT_WRITE HISTORY_CTRL'
        if command == 'GATT_WRITE HISTORY_CTRL 06':
            records = b''.join(RECORD.pack(seq, 3900 + seq, 33, 3700, 4, 4, 0, 0)
                               for seq in (8, 9))
            self.history_backlog.append(records)
            self.state = 1 if self.pending_report_reads else 2
            self.delivered = 2
            return 'OK GATT_WRITE HISTORY_CTRL'
        if command.startswith('GATT_WRITE HISTORY_CTRL 07'):
            requested = int.from_bytes(bytes.fromhex(command.split()[-1])[1:], 'little')
            if requested != self.report_id or self.fail_delete:
                raise RuntimeError('ERR GATT_WRITE_FAILED')
            self.available = False
            return 'OK GATT_WRITE HISTORY_CTRL'
        raise AssertionError(command)


class ReportClientTest(unittest.TestCase):
    def setUp(self):
        self.bridge = ReportBridge()
        self.references = TimeReferences()
        self.references.receive_a2(struct.pack('<BII', 0xA2, 5000, 999),
                                   datetime.now(timezone.utc))
        self.history = HistoryClient(self.bridge, self.references)
        self.history.enabled = True

    def test_show_export_and_confirm(self):
        meta, records = self.history.report_show()
        self.assertEqual((meta['report_id'], [r['seq'] for r in records]), (123, [8, 9]))
        self.assertTrue(self.bridge.available)
        self.assertTrue(all(r['boot_id'] == 77 and r['time_source'] is None for r in records))
        with self.assertRaisesRegex(RuntimeError, 'Primero exportá'):
            self.history.report_confirm()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'report.json'
            self.history.report_download(path, 'json')
            self.assertIn('"report_id": 123', path.read_text())
            self.history.report_confirm()
        self.assertFalse(self.bridge.available)

    def test_replacement_and_delete_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            self.history.report_download(Path(directory) / 'report.csv', 'csv')
        self.bridge.report_id = 124
        with self.assertRaisesRegex(RuntimeError, 'cambió'):
            self.history.report_confirm()
        self.bridge.report_id = 123
        self.bridge.fail_delete = True
        with self.assertRaises(RuntimeError):
            self.history.report_confirm()
        self.assertTrue(self.bridge.available)

    def test_report_then_ram_download_without_cancel(self):
        with tempfile.TemporaryDirectory() as directory:
            self.history.report_download(Path(directory) / 'report.json', 'json')
        self.assertEqual(self.history.info()['state'], 0)
        self.assertEqual(self.history.show(), [])
        self.history.report_confirm()
        self.assertFalse(self.bridge.available)
        self.assertNotIn('GATT_WRITE HISTORY_CTRL 04', self.bridge.commands)

    def test_report_then_reset_without_cancel(self):
        self.history.report_show()
        self.history.ctrl(b'\x05')
        self.assertFalse(self.bridge.available)
        self.assertNotIn('GATT_WRITE HISTORY_CTRL 04', self.bridge.commands)

    def test_repeated_report_show_without_cancel(self):
        self.history.report_show()
        self.history.report_show()
        self.assertNotIn('GATT_WRITE HISTORY_CTRL 04', self.bridge.commands)

    def test_waits_for_last_notification_callback(self):
        self.bridge.pending_report_reads = 3
        self.history.report_show()
        self.bridge.pending_ram_reads = 3
        self.assertEqual(self.history.show(), [])


if __name__ == '__main__':
    unittest.main()
