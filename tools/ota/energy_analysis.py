"""Streaming PPK CSV import, time alignment and current integration."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import os


def columns(path: Path, delimiter: str = ',') -> list[str]:
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return next(csv.reader(stream, delimiter=delimiter))


def parse_time(value: str, unit: str) -> float:
    if unit == 'iso8601':
        return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()
    factor = {'s': 1, 'ms': 1e-3, 'us': 1e-6, 'ns': 1e-9}[unit]
    return float(value) * factor


class PpkMeasurements:
    """SQLite backing keeps imports and interval calculations bounded in RAM."""
    def __init__(self, path: Path | None = None):
        if path is None:
            fd, name = tempfile.mkstemp(prefix='joya_ppk_', suffix='.db')
            os.close(fd)
            path = Path(name)
        self.path = Path(path)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.execute('CREATE TABLE IF NOT EXISTS sample(t REAL PRIMARY KEY, ma REAL NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT)')

    def import_csv(self, source: Path, time_column: str, current_column: str,
                   time_unit: str, current_unit: str, delimiter: str = ',') -> int:
        if time_unit not in ('s', 'ms', 'us', 'ns', 'iso8601'):
            raise ValueError('Unidad de tiempo desconocida')
        if current_unit not in ('A', 'mA', 'uA', 'nA'):
            raise ValueError('Unidad de corriente desconocida')
        factor = {'A': 1000, 'mA': 1, 'uA': .001, 'nA': .000001}[current_unit]
        count = 0
        last = None
        with Path(source).open(encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream, delimiter=delimiter)
            if time_column not in reader.fieldnames or current_column not in reader.fieldnames:
                raise ValueError(f'Columnas disponibles: {reader.fieldnames}')
            self.db.execute('DELETE FROM sample')
            batch = []
            for line, row in enumerate(reader, 2):
                try:
                    t = parse_time(row[time_column], time_unit)
                    ma = float(row[current_column]) * factor
                except (ValueError, TypeError) as exc:
                    raise ValueError(f'CSV línea {line}: {exc}') from exc
                if last is not None and t <= last:
                    raise ValueError(f'Timestamps no crecientes en línea {line}')
                last = t
                batch.append((t, ma))
                if len(batch) == 10000:
                    self.db.executemany('INSERT INTO sample VALUES (?, ?)', batch)
                    self.db.commit()
                    count += len(batch)
                    batch.clear()
            if batch:
                self.db.executemany('INSERT INTO sample VALUES (?, ?)', batch)
                self.db.commit()
                count += len(batch)
        return count

    def bounds(self) -> tuple[float, float] | None:
        row = self.db.execute('SELECT MIN(t), MAX(t) FROM sample').fetchone()
        return tuple(row) if row[0] is not None else None

    def display(self, start: float, end: float, bins: int = 2000) -> list[tuple[float, float]]:
        """Min/max envelope retains peaks with at most two points per bin."""
        if end <= start or bins < 1:
            return []
        width = (end - start) / bins
        groups = self.db.execute('SELECT CAST((t-?)/? AS INTEGER), MIN(ma), MAX(ma), '
            'MIN(t), MAX(t) FROM sample WHERE t BETWEEN ? AND ? GROUP BY 1 ORDER BY 1',
            (start, width, start, end))
        points = []
        for _, minimum, maximum, first, last in groups:
            points.extend(((first, minimum), (last, maximum)))
        return points

    def peaks(self, start: float, end: float, threshold_ma: float,
              refractory_s: float = .1) -> list[float]:
        found = []
        for t, _ in self.db.execute('SELECT t, ma FROM sample WHERE t BETWEEN ? AND ? '
                                    'AND ma >= ? ORDER BY t', (start, end, threshold_ma)):
            if not found or t - found[-1] >= refractory_s:
                found.append(t)
        return found

    def integrate(self, start: float, end: float,
                  excluded: list[tuple[float, float]] = ()) -> dict:
        if end <= start:
            raise ValueError('Intervalo inválido')
        points = self.db.execute('SELECT t, ma FROM sample WHERE t BETWEEN ? AND ? ORDER BY t',
                                 (start, end))
        merged = []
        for a, b in sorted((max(start, a), min(end, b)) for a, b in excluded if b > a):
            if a >= b:
                continue
            if merged and a <= merged[-1][1]:
                merged[-1] = merged[-1][0], max(b, merged[-1][1])
            else:
                merged.append((a, b))
        def retained_area(t0, i0, t1, i1):
            segments = [(t0, t1)]
            for x, y in merged:
                segments = [(a, min(b, x)) for a, b in segments if a < x] + [
                    (max(a, y), b) for a, b in segments if b > y]
            def current(t):
                return i0 + (i1-i0)*(t-t0)/(t1-t0)
            return (sum((current(a)+current(b))*.5*(b-a) for a,b in segments),
                    sum(b-a for a,b in segments))
        raw_charge = clean_charge = raw_duration = clean_duration = 0.0
        peak = float('-inf')
        previous = None
        for t1, i1 in points:
            peak = max(peak, i1)
            if previous is None:
                previous = (t1, i1)
                continue
            t0, i0 = previous
            previous = (t1, i1)
            dt = t1 - t0
            area = (i0 + i1) * .5 * dt  # mA seconds
            retained, duration = retained_area(t0, i0, t1, i1)
            raw_charge += area
            clean_charge += retained
            raw_duration += dt
            clean_duration += duration
        if raw_duration == 0:
            raise ValueError('Se requieren al menos dos muestras')
        return dict(raw_duration_s=raw_duration, excluded_duration_s=raw_duration-clean_duration,
                    corrected_duration_s=clean_duration, raw_mean_ma=raw_charge/raw_duration,
                    corrected_mean_ma=clean_charge/clean_duration if clean_duration else None,
                    peak_ma=peak, raw_uah=raw_charge/3.6, corrected_uah=clean_charge/3.6)


@dataclass
class ReferencePair:
    joya_ms: float
    ppk_s: float


class Synchronization:
    def __init__(self):
        self.pairs: dict[int, list[ReferencePair]] = {}

    def set_pair(self, boot_id: int, index: int, joya_ms: float, ppk_s: float) -> None:
        pairs = self.pairs.setdefault(boot_id, [])
        if index not in (0, 1) or index > len(pairs):
            raise ValueError('Índice de referencia inválido')
        pair = ReferencePair(joya_ms, ppk_s)
        if index == len(pairs):
            pairs.append(pair)
        else:
            pairs[index] = pair
        if len(pairs) == 2 and pairs[0].joya_ms == pairs[1].joya_ms:
            pairs.pop(index)
            raise ValueError('Referencias Joya coincidentes')

    def remove_pair(self, boot_id: int, index: int) -> None:
        self.pairs[boot_id].pop(index)

    def coefficients(self, boot_id: int) -> tuple[float, float]:
        pairs = self.pairs.get(boot_id, [])
        if not pairs:
            raise ValueError('El arranque no tiene referencias')
        if len(pairs) == 1:
            return 1.0, pairs[0].ppk_s - pairs[0].joya_ms / 1000
        x0, x1 = pairs[0].joya_ms / 1000, pairs[1].joya_ms / 1000
        a = (pairs[1].ppk_s - pairs[0].ppk_s) / (x1 - x0)
        return a, pairs[0].ppk_s - a*x0

    def map(self, boot_id: int, joya_ms: float) -> float:
        a, b = self.coefficients(boot_id)
        return a*joya_ms/1000 + b

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps({str(k): [vars(p) for p in v]
                                           for k, v in self.pairs.items()}, indent=2))

    @classmethod
    def load(cls, path: Path) -> 'Synchronization':
        obj = cls()
        for boot, pairs in json.loads(Path(path).read_text()).items():
            for index, pair in enumerate(pairs):
                obj.set_pair(int(boot), index, pair['joya_ms'], pair['ppk_s'])
        return obj


def enrich_energy(metrics: dict, voltage_v: float | None = None,
                  usable_percent: float = 100) -> dict:
    if not 0 < usable_percent <= 100:
        raise ValueError('Capacidad útil fuera de rango')
    result = dict(metrics)
    for prefix in ('raw', 'corrected'):
        mean = metrics.get(f'{prefix}_mean_ma')
        result[f'{prefix}_mah'] = metrics[f'{prefix}_uah'] / 1000
        result[f'{prefix}_mwh'] = (result[f'{prefix}_mah'] * voltage_v
                                   if voltage_v is not None else None)
        for capacity in (40, 60):
            result[f'{prefix}_autonomy_{capacity}mah_h'] = (
                capacity * usable_percent / 100 / mean if mean and mean > 0 else None)
    return result
