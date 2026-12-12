"""Cliente y decodificador del historial RAM de Joya (protocolo v1)."""
from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
import errno
import json
import os
from pathlib import Path
import queue
import struct
import threading
import time

INFO = struct.Struct('<BBBBIIIII')
REPORT_META = struct.Struct('<BBBBQIII')
RECORD = struct.Struct('<IIHHBBHI')
EVENTS = {
    1: 'BOOT', 2: 'RESET_CAUSE', 3: 'INIT_FAIL', 4: 'WDT_STALL',
    5: 'REBOOT', 16: 'BLE_CONNECTED', 17: 'BLE_DISCONNECTED',
    18: 'BLE_DISCONNECT_REQUEST', 19: 'BLE_PARAMS', 20: 'AUTH',
    21: 'ADV', 22: 'IBEACON', 23: 'GATT_ERROR', 32: 'FSM_TRANSITION',
    33: 'BUTTON', 34: 'COMMAND_RX', 35: 'COMMAND_TX', 36: 'ROUTINE',
    37: 'EMERGENCY', 38: 'QUEUE_DROP', 39: 'RETRY_FIRST',
    40: 'RETRY_CHANGE', 41: 'RETRY_SUMMARY', 42: 'RETRY_END',
    43: 'SUSPEND', 48: 'HAPTIC', 49: 'I2C', 50: 'ADC',
    51: 'BATTERY_LEVEL', 52: 'BATTERY_SAMPLE', 64: 'STORAGE',
    65: 'SMP', 66: 'OTA', 67: 'TIME_SYNC',
}
STATES = ['UNPAIRED', 'SETUP_MODE', 'SETUP_WAITING_IDENTIFIER',
          'SETUP_WAITING_NEW_IDENTIFIER', 'WAITING_NOTIFICATION_ENABLE',
          'BONDED_DISCONNECTED', 'AUTHENTICATED', 'EMERGENCY']
FSM_EVENTS = ['BTN_1_PULSE', 'BTN_2_PULSE', 'BTN_FACTORY_THRESHOLD',
              'BTN_SUSPEND_REQUEST', 'BTN_EMERGENCY', 'BTN_FACTORY_RESET',
              'BOOT_TEST_SETUP_REQUEST', 'APP_IDENTIFIER_RECEIVED',
              'EMERGENCY_RETRY', 'BATTERY_LEVEL_1', 'BATTERY_LEVEL_2',
              'BATTERY_NORMAL', 'BATTERY_RECHECK_DONE', 'CRITICAL_WINDOW_TIMEOUT',
              'BLE_CONNECTED', 'BLE_DISCONNECTED', 'BLE_TIMEOUT',
              'BLE_RESTART_ADVERTISING', 'BLE_NOTIFY_ENABLED',
              'BLE_BATTERY_NOTIFY_ENABLED', 'AUTH_DELIVERY_RETRY',
              'APP_STOP_EMERGENCY', 'APP_FOLLOW_ME', 'APP_FRIEND_ROUTINE',
              'APP_ROUTINE_ACK', 'APP_BATTERY_DIAGNOSTIC', 'APP_ACK_EMERGENCY',
              'APP_FRIEND_EMERGENCY', 'APP_OTA_ENABLE', 'APP_OTA_DISABLE',
              'APP_HAPTIC_DIAGNOSTIC', 'APP_DIAG_HISTORY_ENABLE',
              'APP_DIAG_HISTORY_DISABLE', 'OTA_UPDATE_STOPPED',
              'HAPTICS_SUSPEND_DONE', 'HAPTICS_FACTORY_DONE']
COMMANDS = {1: 'INIT_JOYA', 2: 'ROUTINE', 4: 'EMERGENCY', 5: 'ACK',
            6: 'NACK', 0x40: 'APP_ID', 0x41: 'ACK_EMERGENCY',
            0x42: 'STOP_EMERGENCY', 0x43: 'FOLLOW_ME',
            0x44: 'FRIEND_EMERGENCY', 0x45: 'FRIEND_ROUTINE',
            0x46: 'ROUTINE_ACK', 0x70: 'OTA_ENABLE', 0x71: 'OTA_DISABLE',
            0x72: 'HAPTIC_DIAGNOSTIC', 0x73: 'BATTERY_DIAGNOSTIC',
            0x74: 'HISTORY_ENABLE', 0x75: 'HISTORY_DISABLE'}
HCI = {
    0x00: 'éxito', 0x01: 'comando desconocido', 0x02: 'conexión desconocida',
    0x03: 'fallo de hardware', 0x04: 'timeout de paginación',
    0x05: 'fallo de autenticación', 0x06: 'PIN o clave ausente',
    0x07: 'capacidad de memoria excedida', 0x08: 'timeout de conexión',
    0x09: 'límite de conexiones excedido', 0x0b: 'conexión ya existente',
    0x0c: 'comando no permitido', 0x0d: 'recursos insuficientes',
    0x0e: 'seguridad insuficiente', 0x10: 'timeout de aceptación',
    0x11: 'función no soportada', 0x12: 'parámetro inválido',
    0x13: 'terminación por usuario remoto', 0x14: 'recursos remotos bajos',
    0x15: 'dispositivo remoto apagado', 0x16: 'terminación local',
    0x17: 'intentos repetidos', 0x18: 'emparejamiento no permitido',
    0x1a: 'función remota no soportada', 0x1e: 'parámetro de enlace inválido',
    0x1f: 'error no especificado', 0x20: 'parámetro de enlace no soportado',
    0x22: 'timeout de respuesta del enlace', 0x23: 'colisión de procedimientos',
    0x2a: 'colisión de transacciones', 0x2f: 'seguridad insuficiente',
    0x3a: 'controlador ocupado', 0x3b: 'parámetros de conexión inaceptables',
    0x3c: 'timeout de advertising', 0x3d: 'fallo de MIC',
    0x3e: 'conexión no establecida', 0x3f: 'fallo de conexión MAC',
    0x44: 'operación cancelada por host', 0x45: 'paquete demasiado largo',
}
TRANSFER = ['inactiva', 'activa', 'finalizada', 'cancelada', 'interrumpida por sobrescritura']
RETRY_STREAM = ['emergencia', 'rutina', 'ACK autenticación', 'I2C', 'ADC']
RETRY_END = {1: 'ACK', 2: 'cancelación', 3: 'desconexión', 4: 'cambio de estado/operación'}
STORAGE_OP = {1: 'init', 2: 'lectura', 3: 'escritura', 4: 'eliminación'}
STORAGE_KEY = {0: 'general', 1: 'APP_ID', 2: 'rutina pendiente', 3: 'emergencia', 4: 'nombre'}
DELETE_KEY = {0: 'rutina obsoleta', 1: 'rutina pendiente', 2: 'APP_ID',
              3: 'emergencia', 4: 'nombre'}
INIT_BIT = {1: 'BLE', 2: 'botón', 4: 'Settings', 8: 'háptica', 16: 'batería'}
PHASE = {0: 'sin emergencia', 1: 'pendiente de ACK', 2: 'confirmada'}
UPTIME_MODULUS = 1 << 32


class TimeReferences:
    """Host reception times for A2, kept separately for each boot history."""

    def __init__(self) -> None:
        self._changed = threading.Condition()
        self._by_boot: dict[int, list[tuple[int, datetime]]] = {}

    def receive_a2(self, payload: bytes, received_at: datetime) -> tuple[int, int]:
        if len(payload) != 9 or payload[0] != 0xA2:
            raise ValueError('Referencia A2 de longitud o tipo inválido')
        uptime, boot_id = struct.unpack_from('<II', payload, 1)
        if received_at.tzinfo is None:
            raise ValueError('La hora de recepción debe incluir zona horaria')
        with self._changed:
            self._by_boot.setdefault(boot_id, []).append((uptime, received_at))
            self._changed.notify_all()
        return boot_id, uptime

    def for_boot(self, boot_id: int) -> list[tuple[int, datetime]]:
        with self._changed:
            return list(self._by_boot.get(boot_id, ()))

    def wait_for_boot(self, boot_id: int, timeout: float) -> None:
        with self._changed:
            self._changed.wait_for(lambda: boot_id in self._by_boot, timeout)


def signed(value: int) -> int:
    return value - 0x100000000 if value & 0x80000000 else value


def result(value: int) -> str:
    code = signed(value)
    return 'éxito' if code == 0 else f'{code} ({errno.errorcode.get(-code, "código desconocido")})'


def state_name(value: int) -> str:
    return STATES[value] if value < len(STATES) else ('desconocido' if value == 255 else str(value))


def fsm_event(value: int) -> str:
    return FSM_EVENTS[value] if value < len(FSM_EVENTS) else str(value)


def args_description(event: int, a16: int, a32: int) -> str:
    if event == 1:
        return f'versión {(a32 >> 24) & 255}.{(a32 >> 16) & 255}.{(a32 >> 8) & 255}+{a32 & 255}'
    if event == 2:
        return f'RESETREAS=0x{a32:08X}'
    if event == 3:
        return f'{INIT_BIT.get(a16, f"bit 0x{a16:02X}")}; {result(a32)}'
    if event == 4:
        return f'watchdog: { {1:"FSM ocupada",2:"cola sin avance",3:"wdt_feed"}.get(a16,a16)}; uptime {a32} ms'
    if event == 5:
        return f'reinicio: { {1:"fallo inicio",2:"timeout confirmación",3:"factory reset"}.get(a16,a16)}; {result(a32)}'
    if event in (16, 17):
        return f'HCI 0x{a16:02X}: {HCI.get(a16,"desconocido")}'
    if event == 18:
        return f'{ {1:"ble_disconnect",2:"segunda conexión",3:"factory reset",4:"suspensión",5:"batería crítica"}.get(a16,a16)}; {result(a32)}'
    if event == 19:
        return f'intervalo={a16 * 1.25:g} ms, latencia={a32 >> 16}, timeout={(a32 & 65535) * 10} ms'
    if event == 20:
        return {1: 'autenticada', 2: 'APP_ID rechazado'}.get(a16, str(a16))
    if event in (21, 22):
        names = {21: {1:'inicio advertising',2:'fin advertising',3:'nombre advertising'},
                 22: {0:'stop iBeacon',1:'off',2:'normal',3:'conexión'}}
        return f'{names[event].get(a16,a16)}; {result(a32)}'
    if event == 23:
        return f'GATT { {0:"comando",1:"nivel batería",2:"medición batería",3:"diagnóstico"}.get(a16,a16)}; {result(a32)}'
    if event == 32:
        return f'{state_name(a16 >> 8)} → {state_name(a16 & 255)} por {fsm_event(a32)}'
    if event == 33:
        return fsm_event(a16)
    if event == 34:
        command = fsm_event(a16) if a32 == 5 else COMMANDS.get(a16, f'0x{a16:02X}')
        return f'{command}; { {0:"aceptado",1:"offset inválido",2:"longitud cero",3:"longitud inválida",4:"desconocido",5:"sin autenticación"}.get(a32,a32)}'
    if event == 35:
        return f'{COMMANDS.get(a16,hex(a16))}; {result(a32)}'
    if event == 36:
        return {1:'activación',2:'ACK/finalización'}.get(a16,str(a16))
    if event == 37:
        if a16 == 4:
            return f'fase {PHASE.get((a32 >> 16) & 65535,(a32 >> 16) & 65535)} → {PHASE.get(a32 & 65535,a32 & 65535)}'
        return f'{ {1:"activación",2:"ACK",3:"stop"}.get(a16,a16)}; fase previa={PHASE.get(a32,a32)}'
    if event == 38:
        return f'{fsm_event(a16)} descartado; {result(a32)}'
    if event in (39, 40, 41, 42):
        stream = a16 >> 8
        cmd = a16 & 255
        if stream == 3:
            command = f'I2C {"read" if cmd & 0x80 else "write"} reg 0x{cmd & 0x7f:02X}'
        elif stream == 4:
            command = f'ADC {cmd}'
        else:
            command = COMMANDS.get(cmd, hex(cmd))
        prefix = f'{RETRY_STREAM[stream] if stream < len(RETRY_STREAM) else stream}, {command}'
        return prefix + (f'; {result(a32)}' if event in (39, 40) else
                         f'; {a32} reintentos' if event == 41 else
                         f'; fin: {RETRY_END.get(a32,a32)}')
    if event == 43:
        reason = {1:{0:'gesto',1:'batería crítica',2:'reset fallido'},
                  2:{0:'setup',1:'ventana crítica',2:'batería recuperada',3:'emergencia'}}
        return f'{"entrada" if a16 == 1 else "salida"}; {reason.get(a16,{}).get(a32,a32)}'
    if event == 48:
        return f'resultado { {0:"OK",1:"actuador",2:"I2C",3:"timeout",4:"ocupado",5:"temperatura"}.get(a16,a16)}, STATUS=0x{a32:02X}'
    if event in (49, 50):
        return 'reservado'
    if event == 51:
        return f'nivel {a16}; anterior {"desconocido" if a32 == 0xffffffff else a32}'
    if event == 52:
        return f'muestra {a32} mV'
    if event == 64:
        op = a16 >> 8
        key = a16 & 255
        name = (DELETE_KEY if op == 4 else
                {0:'general',1:'APP_ID',2:'emergencia',4:'nombre'} if op == 2 else
                STORAGE_KEY).get(key, key)
        return f'{STORAGE_OP.get(op,op)} {name}; {result(a32)}'
    if event == 65:
        return f'SMP {"habilitar" if a16 == 1 else "deshabilitar"}; {result(a32)}'
    if event == 66:
        return f'OTA { {1:"imagen de prueba",2:"confirmada",3:"timeout",4:"transferencia iniciada",5:"pendiente",6:"detenida"}.get(a16,a16)}' + (f'; pendiente={bool(a32)}' if a16 == 6 else '')
    if event == 67:
        return f'Unix {a32} ({datetime.fromtimestamp(a32, timezone.utc).isoformat()})'
    return f'arg16={a16}, arg32={a32}'


def decode_packet(data: bytes, boot_id: int) -> list[dict]:
    if not data or len(data) % RECORD.size:
        raise ValueError(f'DATA de longitud inválida: {len(data)}')
    records = []
    for offset in range(0, len(data), RECORD.size):
        seq, uptime, event, battery, state, context, a16, a32 = RECORD.unpack_from(data, offset)
        records.append(dict(boot_id=boot_id, seq=seq, uptime_ms=uptime,
                            event_id=event, battery_mv=battery, fsm_state=state,
                            context=context, arg16=a16, arg32=a32,
                            raw_hex=data[offset:offset + RECORD.size].hex()))
    return records


def decorate(records: list[dict], references: TimeReferences | None = None) -> list[dict]:
    wraps: dict[int, int] = {}
    previous: dict[int, int] = {}
    for item in records:
        boot = item['boot_id']
        uptime = item['uptime_ms']
        if boot in previous and previous[boot] - uptime > 0x80000000:
            wraps[boot] = wraps.get(boot, 0) + UPTIME_MODULUS
        item['uptime_extended_ms'] = wraps.get(boot, 0) + uptime
        previous[boot] = uptime
    anchors: dict[int, list[tuple[int, datetime, str]]] = {}
    for item in records:
        if item['event_id'] == 67:
            anchors.setdefault(item['boot_id'], []).append(
                (item['uptime_ms'], datetime.fromtimestamp(item['arg32'], timezone.utc),
                 'TIME_SYNC'))
    if references:
        for boot in {item['boot_id'] for item in records}:
            anchors.setdefault(boot, []).extend(
                (uptime, received_at, 'A2') for uptime, received_at
                in references.for_boot(boot))
    for item in records:
        uptime = item['uptime_ms']
        boot_anchors = anchors.get(item['boot_id'], ())
        if boot_anchors:
            candidates = []
            for anchor_ms, absolute, source in boot_anchors:
                delta = ((uptime - anchor_ms + (UPTIME_MODULUS // 2)) %
                         UPTIME_MODULUS) - (UPTIME_MODULUS // 2)
                candidates.append((abs(delta), absolute + timedelta(milliseconds=delta), source))
            _, absolute, source = min(candidates, key=lambda candidate: candidate[0])
            item['datetime_utc'] = absolute.isoformat()
            item['time_source'] = source
        else:
            item['datetime_utc'] = None
            item['time_source'] = None
        ctx = item['context']
        item['fsm_name'] = state_name(item['fsm_state'])
        # Masks and battery encoding from firmware/include/diag_history.h and
        # firmware/src/app_state.c. Connection is not encoded in context.
        active = [name for bit, name in ((0x01, 'rutina pendiente'),
                  (0x02, 'emergencia activa'), (0x04, 'autenticado'),
                  (0x08, 'suspendido')) if ctx & bit]
        active.append('batería=' + {0: 'desconocida', 1: 'normal',
                                   2: 'nivel 1', 3: 'nivel 2'}[(ctx >> 4) & 3])
        if ctx & 0xC0:
            active.append(f'bits reservados=0x{ctx & 0xC0:02X}')
        item['context_description'] = ', '.join(active)
        item['battery_display'] = None if item['battery_mv'] == 65535 else item['battery_mv']
        item['event_name'] = EVENTS.get(item['event_id'], f'UNKNOWN_{item["event_id"]}')
        item['arguments'] = args_description(item['event_id'], item['arg16'], item['arg32'])
    return records


def export_records(path: Path, records: list[dict], format_name: str) -> None:
    temp = path.with_name(path.name + '.tmp')
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with temp.open('w', encoding='utf-8', newline='') as file:
            if format_name == 'json':
                json.dump(records, file, ensure_ascii=False, indent=2)
                file.write('\n')
            elif format_name == 'csv':
                fields = list(records[0]) if records else ['boot_id','seq','uptime_ms','event_id',
                    'battery_mv','fsm_state','context','arg16','arg32','raw_hex',
                    'uptime_extended_ms','datetime_utc','time_source','fsm_name','context_description',
                    'battery_display','event_name','arguments']
                writer = csv.DictWriter(file, fieldnames=fields)
                writer.writeheader()
                writer.writerows(records)
            else:
                raise ValueError('Formato esperado: csv o json')
            file.flush()
            os.fsync(file.fileno())
        temp.replace(path)
    except Exception:
        temp.unlink(missing_ok=True)
        raise


def export_report(path: Path, meta: dict, records: list[dict], format_name: str) -> None:
    temp = path.with_name(path.name + '.tmp')
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with temp.open('w', encoding='utf-8', newline='') as file:
            if format_name == 'json':
                json.dump({'report': meta, 'records': records}, file, ensure_ascii=False, indent=2)
                file.write('\n')
            elif format_name == 'csv':
                prefix = {'report_id': meta['report_id'], 'report_reason': meta['reason'],
                          'report_boot_id': meta['boot_id'],
                          'report_uptime_ms': meta['uptime_ms']}
                rows = [{**prefix, **record} for record in records] or [prefix]
                fields = list(dict.fromkeys(key for row in rows for key in row))
                writer = csv.DictWriter(file, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            else:
                raise ValueError('Formato esperado: csv o json')
            file.flush()
            os.fsync(file.fileno())
        temp.replace(path)
    except Exception:
        temp.unlink(missing_ok=True)
        raise


class HistoryClient:
    def __init__(self, ota, references: TimeReferences | None = None) -> None:
        self.ota = ota
        self.references = references
        self.enabled = False
        self.saved: tuple[int, int, int] | None = None  # boot, first, last
        self.saved_report_id: int | None = None

    def authenticated(self) -> None:
        fields = self.ota.status_fields()
        if not fields['CONNECTED']:
            self.ota.open_ble()
            fields = self.ota.status_fields()
        if not fields['AUTH']:
            self.ota.bridge_command('AUTH', ('OK AUTH',))
        self.ota.ensure_diagnostics_subscription()

    def enable(self) -> None:
        self.authenticated()
        self.ota.bridge_command('ENABLE_HISTORY', ('OK HISTORY_ENABLE_SENT',))
        for attempt in range(6):
            try:
                self.ota.bridge_command('DISCOVER_HISTORY', ('OK HISTORY_READY',))
                self.enabled = True
                return
            except RuntimeError as exc:
                if 'HISTORY_NOT_FOUND' not in str(exc) or attempt == 5:
                    raise
                time.sleep(0.2)

    def disable(self) -> None:
        self.ota.bridge_command('DISABLE_HISTORY', ('OK HISTORY_DISABLE_SENT',))
        self.enabled = False

    def info(self) -> dict:
        if not self.enabled:
            self.enable()
        try:
            line = self.ota.bridge_command('GATT_READ HISTORY_INFO', ('GATT_VALUE HISTORY_INFO ',))
        except RuntimeError:
            # The dynamically registered service may have expired while idle.
            self.enabled = False
            self.enable()
            line = self.ota.bridge_command('GATT_READ HISTORY_INFO', ('GATT_VALUE HISTORY_INFO ',))
        data = bytes.fromhex(line.rsplit(' ', 1)[1])
        if len(data) != INFO.size:
            raise RuntimeError(f'INFO incompleta: {len(data)} bytes (se requieren {INFO.size})')
        version, size, state, flags, boot, first, next_seq, uptime, end_next = INFO.unpack(data)
        if version != 1 or size != 20 or state >= len(TRANSFER):
            raise RuntimeError(f'Formato de historial desconocido: {version}/{size}/{state}')
        return dict(format_version=version, record_size=size, state=state,
                    state_name=TRANSFER[state], emergency_paused=bool(flags & 1),
                    report_available=bool(flags & 2),
                    boot_id=boot, first=first, next=next_seq, uptime_ms=uptime,
                    end_next=end_next)

    def ctrl(self, payload: bytes) -> None:
        self.ota.bridge_command('GATT_WRITE HISTORY_CTRL ' + payload.hex().upper(),
                                ('OK GATT_WRITE HISTORY_CTRL',))

    def sync(self, unix: int | None = None) -> dict:
        self.info()
        value = int(time.time()) if unix is None else unix
        if not 0 <= value <= 0xffffffff:
            raise ValueError('Unix debe ser un entero de 32 bits sin signo')
        self.ctrl(struct.pack('<BI', 1, value))
        return self.info()

    def cancel(self) -> None:
        self.info()
        self.ctrl(b'\x04')

    def reset(self) -> dict:
        before = self.info()
        self.ctrl(b'\x05')
        self.saved = None
        self.saved_report_id = None
        after = self.info()
        if (after['boot_id'] == before['boot_id'] or after['first'] != 1 or
                after['next'] != 1 or after['state'] != 0):
            raise RuntimeError('El historial no refleja el reset solicitado')
        if self.references:
            self.references.wait_for_boot(after['boot_id'], 2.0)
        return after

    def report_info(self) -> dict | None:
        if not self.info()['report_available']:
            return None
        line = self.ota.bridge_command('GATT_READ HISTORY_CTRL',
                                       ('GATT_VALUE HISTORY_CTRL ',))
        data = bytes.fromhex(line.rsplit(' ', 1)[1])
        if len(data) != REPORT_META.size:
            raise RuntimeError(f'Metadatos de informe inválidos: {len(data)} bytes')
        version, reason, count, state, report_id, boot_id, uptime_ms, delivered = REPORT_META.unpack(data)
        if version != 1 or not 1 <= reason <= 4 or count > 10 or state > 4:
            raise RuntimeError('Formato de informe desconocido')
        return dict(version=version, reason=reason, count=count, state=state,
                    report_id=report_id, boot_id=boot_id, uptime_ms=uptime_ms,
                    delivered=delivered)

    def report_show(self) -> tuple[dict, list[dict]]:
        meta = self.report_info()
        if meta is None:
            raise RuntimeError('No hay informe persistente disponible')
        self.ota.clear_events()
        self.ota.history_backlog.clear()
        self.ctrl(b'\x06')
        records = []
        deadline = time.monotonic() + 10
        while len(records) < meta['count']:
            if self.ota.history_backlog:
                packet = self.ota.history_backlog.pop(0)
            else:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise RuntimeError('Timeout descargando informe persistente')
                try:
                    kind, packet = self.ota.events.get(timeout=remaining)
                except queue.Empty:
                    raise RuntimeError('Timeout descargando informe persistente') from None
                if kind != 'history':
                    continue
            records.extend(decode_packet(packet, meta['boot_id']))
            if len(records) > meta['count']:
                raise RuntimeError('El informe excede la cantidad declarada')
        deadline = time.monotonic() + 2
        while True:
            final = self.report_info()
            if final is None or final['report_id'] != meta['report_id'] or final['state'] != 1:
                break
            if time.monotonic() >= deadline:
                break
            time.sleep(0.03)
        if (final is None or final['report_id'] != meta['report_id'] or
                final['state'] != 2 or final['delivered'] != meta['count']):
            raise RuntimeError('El informe cambió o la descarga no terminó')
        if any(b['seq'] != a['seq'] + 1 for a, b in zip(records, records[1:])):
            raise RuntimeError('Informe con secuencias no consecutivas')
        decorate(records, None)  # Nunca usar el A2 del arranque actual.
        return meta, records

    def report_download(self, path: Path, format_name: str) -> tuple[dict, list[dict]]:
        meta, records = self.report_show()
        export_report(path, meta, records, format_name)
        self.saved_report_id = meta['report_id']
        return meta, records

    def report_confirm(self) -> None:
        if self.saved_report_id is None:
            raise RuntimeError('Primero exportá el informe en esta sesión')
        meta = self.report_info()
        if meta is None or meta['report_id'] != self.saved_report_id:
            raise RuntimeError('El informe disponible cambió desde la exportación')
        self.ctrl(struct.pack('<BQ', 7, self.saved_report_id))
        self.saved_report_id = None

    def _receive(self, start: int | None = None) -> tuple[list[dict], int, int, int, int]:
        before = self.info()
        boot = before['boot_id']
        first = before['first']
        seq = first if start is None else start
        if not first <= seq <= before['next']:
            raise ValueError(f'Secuencia fuera de rango [{first}, {before["next"]}]')
        requested_seq = seq
        self.ota.clear_events()
        self.ota.history_backlog.clear()
        self.ctrl(struct.pack('<BII', 2, boot, seq))
        started = self.info()
        end = started['end_next']
        if started['boot_id'] != boot or end < seq:
            raise RuntimeError('Cambió el arranque durante la descarga')
        received: list[dict] = []
        seen: set[tuple[int, int]] = set()
        last_progress = time.monotonic()
        while seq < end:
            if self.ota.history_backlog:
                packet = self.ota.history_backlog.pop(0)
            else:
                try:
                    kind, packet = self.ota.events.get(timeout=1)
                except queue.Empty:
                    kind = None
                if kind == 'line' and str(packet).startswith('BLE_DISCONNECTED'):
                    raise RuntimeError(f'Desconexión; reanudá desde seq {seq} (boot {boot})')
                if kind != 'history':
                    if time.monotonic() - last_progress > 5:
                        state = self.info()
                        if state['state'] in (3, 4):
                            raise RuntimeError(f'Descarga {state["state_name"]}; reanudá desde seq {seq}')
                        last_progress = time.monotonic()
                    continue
            for record in decode_packet(packet, boot):
                key = (boot, record['seq'])
                if key in seen or record['seq'] < seq:
                    continue
                if record['seq'] != seq:
                    raise RuntimeError(f'Hueco en historial: esperado {seq}, recibido {record["seq"]}')
                if record['seq'] >= end:
                    raise RuntimeError('El servidor excedió el límite fijado')
                seen.add(key)
                received.append(record)
                seq += 1
                last_progress = time.monotonic()
        deadline = time.monotonic() + 2
        while True:
            final = self.info()
            if final['boot_id'] != boot or final['state'] != 1:
                break
            if time.monotonic() >= deadline:
                break
            time.sleep(0.03)
        if final['state'] != 2 or final['boot_id'] != boot:
            raise RuntimeError(f'La descarga no terminó limpiamente: {final["state_name"]}')
        if self.references and not self.references.for_boot(boot):
            self.references.wait_for_boot(boot, 1.0)
        decorate(received, self.references)
        return received, boot, first, end, requested_seq

    def show(self, start: int | None = None) -> list[dict]:
        records, _, _, _, _ = self._receive(start)
        return records

    def download(self, path: Path, format_name: str, start: int | None = None,
                 confirm: bool = False) -> list[dict]:
        if confirm:
            first = self.info()['first']
            if start is not None and start != first:
                raise ValueError('Para confirmar, descargá el prefijo desde first')
        received, boot, first, end, requested_seq = self._receive(start)
        if confirm and requested_seq != first:
            raise RuntimeError('El prefijo disponible cambió antes de la descarga')
        export_records(path, received, format_name)
        self.saved = (boot, first, end - 1) if requested_seq == first and end > first else None
        if confirm and end > first:
            self.confirm(end - 1)
        return received

    def confirm(self, through: int) -> None:
        if self.saved is None:
            raise RuntimeError('Primero descargá y exportá el prefijo en esta sesión')
        boot, first, last = self.saved
        current = self.info()
        if current['boot_id'] != boot or current['first'] != first or not first <= through <= last:
            raise RuntimeError('La confirmación no corresponde al prefijo exportado')
        self.ctrl(struct.pack('<BII', 3, boot, through))
        self.saved = (boot, through + 1, last) if through < last else None
