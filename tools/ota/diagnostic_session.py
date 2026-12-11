"""Durable trial logs and serialized, authenticated history collection."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import os
from pathlib import Path
import threading
import time

FIELDS = ('device_id', 'boot_id', 'seq', 'uptime_ms', 'event_id', 'battery_mv',
          'fsm_state', 'context', 'arg16', 'arg32', 'raw_hex',
          'uptime_extended_ms', 'datetime_utc', 'time_source', 'fsm_name',
          'context_description', 'battery_display', 'event_name', 'arguments')
EVENT_FIELDS = ('utc', 'host_monotonic_s', 'event', 'description', 'device_id')
REFERENCE_FIELDS = ('utc', 'host_monotonic_s', 'device_id', 'boot_id', 'uptime_ms')


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def append_csv(path: Path, fields: tuple[str, ...], rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        if stream.tell() == 0:
            writer.writeheader()
        writer.writerows(rows)
        stream.flush()
        os.fsync(stream.fileno())


class DiagnosticSession:
    def __init__(self, directory: Path, device_id: str):
        self.directory = Path(directory)
        self.device_id = device_id.upper()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.history_path = self.directory / 'diagnostics.csv'
        self.events_path = self.directory / 'tool_events.csv'
        self.references_path = self.directory / 'a2_references.csv'
        self._lock = threading.RLock()
        self.keys: set[tuple[str, int, int]] = set()
        self.high_water: dict[tuple[str, int], int] = {}
        if self.history_path.exists():
            with self.history_path.open(newline='', encoding='utf-8') as stream:
                for row in csv.DictReader(stream):
                    key = (row['device_id'], int(row['boot_id']), int(row['seq']))
                    self.keys.add(key)
                    stem = key[:2]
                    self.high_water[stem] = max(key[2], self.high_water.get(stem, -1))
        self.event('session_start')

    def event(self, name: str, description: str = '') -> None:
        with self._lock:
            append_csv(self.events_path, EVENT_FIELDS, [dict(
                utc=now(), host_monotonic_s=time.monotonic(), event=name,
                description=description, device_id=self.device_id)])

    def reference(self, boot_id: int, uptime_ms: int, received_at: datetime,
                  host_monotonic_s: float) -> None:
        with self._lock:
            append_csv(self.references_path, REFERENCE_FIELDS, [dict(
                utc=received_at.astimezone(timezone.utc).isoformat(),
                host_monotonic_s=host_monotonic_s, device_id=self.device_id,
                boot_id=boot_id, uptime_ms=uptime_ms)])

    def append_records(self, records: list[dict]) -> int:
        with self._lock:
            fresh = []
            pending = set()
            for record in records:
                key = self.device_id, int(record['boot_id']), int(record['seq'])
                if key not in self.keys and key not in pending:
                    fresh.append(dict(record, device_id=self.device_id))
                    pending.add(key)
            append_csv(self.history_path, FIELDS, fresh)
            for record in fresh:
                key = self.device_id, int(record['boot_id']), int(record['seq'])
                self.keys.add(key)
                stem = key[:2]
                self.high_water[stem] = max(key[2], self.high_water.get(stem, -1))
            return len(fresh)

    def close(self) -> None:
        self.event('session_end')


class HistoryCollector:
    """Call tick from one worker. All bridge operations share operation_lock."""
    def __init__(self, ota, history, session: DiagnosticSession,
                 operation_lock: threading.RLock):
        self.ota, self.history, self.session = ota, history, session
        self.operation_lock = operation_lock
        self.enabled = False
        self.interval = 60.0
        self.next_due = time.monotonic()
        self.last_download_utc: str | None = None
        self.last_count = 0
        self._connected: bool | None = None
        self._authenticated: bool | None = None

    def configure(self, enabled: bool, interval: float) -> None:
        if interval <= 0:
            raise ValueError('El intervalo debe ser positivo')
        self.enabled, self.interval = enabled, interval
        self.next_due = time.monotonic() if enabled else float('inf')

    def tick(self, manual: bool = False) -> int:
        if not manual and (not self.enabled or time.monotonic() < self.next_due):
            return 0
        if not self.operation_lock.acquire(blocking=False):
            return 0
        try:
            self.next_due = time.monotonic() + self.interval
            try:
                fields = self.ota.status_fields()
            except Exception as exc:
                if self._connected:
                    self.session.event('disconnection', str(exc))
                self._connected, self._authenticated = False, False
                self.session.event('communication_error', str(exc))
                raise
            connected = bool(fields['CONNECTED'])
            authenticated = connected and bool(fields['AUTH'])
            if self._connected is not None and connected != self._connected:
                self.session.event('connection' if connected else 'disconnection')
            if authenticated and not self._authenticated:
                self.session.event('authentication')
            self._connected, self._authenticated = connected, authenticated
            if not (fields['CONNECTED'] and fields['AUTH']):
                self.next_due = time.monotonic() + min(self.interval, 2)
                return 0
            self.session.event('download_start')
            try:
                info = self.history.info()
                stem = (self.session.device_id, info['boot_id'])
                previous = self.session.high_water.get(stem)
                if previous is not None and info['first'] > previous + 1:
                    self.session.event('buffer_loss_warning',
                        f"boot={info['boot_id']} missing={previous + 1}..{info['first'] - 1}")
                if info['next'] - info['first'] >= 256:
                    self.session.event('buffer_full_warning', str(info))
                count = 0
                if info['report_available']:
                    meta, records = self.history.report_show()
                    count += self.session.append_records(records)
                    self.history.saved_report_id = meta['report_id']
                    self.history.report_confirm()
                records, boot, first, end, requested = self.history._receive()
                count += self.session.append_records(records)
                if requested == first and end > first:
                    self.history.saved = (boot, first, end - 1)
                    self.history.confirm(end - 1)
                self.last_count = count
                self.last_download_utc = now()
                self.session.event('download_end', f'new_records={count}')
                return count
            except Exception as exc:
                self.session.event('communication_error', str(exc))
                self.session.event('download_end', f'error={exc}')
                raise
        finally:
            self.operation_lock.release()
