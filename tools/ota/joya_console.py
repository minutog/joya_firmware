#!/usr/bin/env python3
"""Consola serie para el bridge OTA Joya (el BLE lo maneja el ESP32).

Dependencia: python3 -m pip install pyserial
Uso: python3 joya_console.py [--port PUERTO] [--baud 115200] [--mac XX:XX:XX:XX:XX:XX] [--legacy]
"""

from __future__ import annotations

import argparse
from diag_history_client import HistoryClient, TimeReferences
from diagnostic_session import DiagnosticSession, HistoryCollector
from raw_commands import send_raw
import contextlib
from datetime import datetime, timezone
import hashlib
import io
from pathlib import Path
import queue
import re
import secrets
import struct
import sys
import threading
import time
from typing import Any

try:
    import readline
except ImportError:
    readline = None

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("Falta pyserial. Instalalo con: python3 -m pip install pyserial")


COMMANDS = ("MAC", "STATUS", "CONNECT", "DISCONNECT", "AUTH", "ENABLE", "DISABLE", "DISCOVER", "LEGACY ON/OFF", "STATE", "UPLOAD", "TEST", "RESET", "CONFIRM", "tx_auth", "tx_cmd", "RAW <hex>", "tx_name", "read_name", "read_diag", "subscribe_cmd/diag/battery/battery_measurement", "unsubscribe_cmd/diag/battery/battery_measurement", "HISTORY_ENABLE", "HISTORY_DISABLE", "HISTORY_INFO", "HISTORY_SYNC [unix]", "HISTORY_SHOW [seq]", "HISTORY_DOWNLOAD [seq] csv|json <ruta> [--confirm]", "HISTORY_CANCEL", "HISTORY_CONFIRM <seq>", "HISTORY_RESET", "HISTORY_REPORT_INFO", "HISTORY_REPORT_SHOW", "HISTORY_REPORT_DOWNLOAD csv|json <ruta>", "HISTORY_REPORT_CONFIRM")
SMP_OPS = {0: "read request", 1: "read response", 2: "write request", 3: "write response"}
SMP_GROUPS = {0: "OS", 1: "IMAGE", 2: "STAT", 3: "CONFIG", 4: "LOG", 5: "CRASH", 6: "SPLIT", 7: "RUN", 8: "FS", 9: "SHELL"}
HEX_TOKEN = re.compile(r"(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{2}[ :\-]*){2,}(?![0-9A-Fa-f])")
SMP_LABEL = re.compile(r"\b(?:SMP(?:[_ -]?(?:RX|RESP|RESPONSE|FRAG(?:MENT)?|DATA))?|(?:RX|RESP|RESPONSE)[_ -]?SMP|RX)\b", re.I)
MAX_SMP_PAYLOAD = 65535
MAX_BRIDGE_PACKET = 512
RESPONSE_TIMEOUT = 8
RETRIES = 3
MAC_FORMAT = re.compile(r"[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}\Z")
JOYA_NOTIFICATIONS = {
    "JOYA_RX": "JOYA", "DIAG_RX": "DIAG", "BATTERY_RX": "BATTERY",
    "BATTERY_MEASUREMENT_RX": "BATTERY MEASUREMENT",
    "HISTORY_RX": "HISTORY",
}
GATT_SUBSCRIPTIONS = {
    "cmd": "CMD_TX", "diag": "DIAG", "battery": "BATTERY",
    "battery_measurement": "BATTERY_MEASUREMENT",
}


def show_history_records(records: list[dict]) -> None:
    for record in records:
        absolute_time = record['datetime_utc'] or '-'
        source = f" ({record['time_source']})" if record['time_source'] else ''
        print(f"{record['boot_id']:08X}:{record['seq']} +{record['uptime_ms']} ms "
              f"{absolute_time}{source} "
              f"{record['battery_display'] if record['battery_display'] is not None else '?'} mV "
              f"{record['fsm_name']} [{record['context_description']}] "
              f"{record['event_name']}: {record['arguments']}")


def normalize_mac(value: str) -> str:
    mac = value.strip()
    if not MAC_FORMAT.fullmatch(mac):
        raise ValueError("MAC inválida; usá XX:XX:XX:XX:XX:XX")
    return mac.upper()


class CborError(ValueError):
    pass


def encode_cbor(value: Any) -> bytes:
    def head(major: int, size: int) -> bytes:
        if size < 24:
            return bytes([(major << 5) | size])
        if size < 256:
            return bytes([(major << 5) | 24, size])
        if size < 65536:
            return bytes([(major << 5) | 25]) + size.to_bytes(2, "big")
        return bytes([(major << 5) | 26]) + size.to_bytes(4, "big")

    if isinstance(value, bool):
        return b"\xf5" if value else b"\xf4"
    if isinstance(value, int) and value >= 0:
        return head(0, value)
    if isinstance(value, bytes):
        return head(2, len(value)) + value
    if isinstance(value, str):
        raw = value.encode()
        return head(3, len(raw)) + raw
    if isinstance(value, dict):
        return head(5, len(value)) + b"".join(encode_cbor(k) + encode_cbor(v) for k, v in value.items())
    raise ValueError(f"Tipo CBOR no admitido: {type(value).__name__}")


def verify_image(path: Path) -> tuple[bytes, bytes]:
    if path.suffix.lower() != ".bin":
        raise ValueError("La ruta debe terminar en .bin")
    data = path.read_bytes()
    if len(data) < 36:
        raise ValueError("Imagen MCUboot demasiado corta")
    magic, _, header_size, protected_size, image_size, _, *_ = struct.unpack_from("<IIHHIIBBHI", data)
    if magic != 0x96F3B83D or header_size < 32 or header_size > len(data):
        raise ValueError("Cabecera MCUboot inválida")
    tlv_start = header_size + image_size
    if tlv_start + protected_size + 4 > len(data):
        raise ValueError("Tamaño de imagen/TLV fuera del archivo")

    def tlvs(start: int, expected_magic: int) -> tuple[list[tuple[int, bytes]], int]:
        tlv_magic, total = struct.unpack_from("<HH", data, start)
        if tlv_magic != expected_magic or total < 4 or start + total > len(data):
            raise ValueError("Encabezado TLV MCUboot inválido")
        pos, end = start + 4, start + total
        entries = []
        while pos < end:
            if pos + 4 > end:
                raise ValueError("TLV truncado")
            kind, _, length = struct.unpack_from("<BBH", data, pos)
            pos += 4
            if pos + length > end:
                raise ValueError("Valor TLV truncado")
            entries.append((kind, data[pos:pos + length]))
            pos += length
        return entries, end

    if protected_size:
        _, unprotected_start = tlvs(tlv_start, 0x6908)
        if unprotected_start != tlv_start + protected_size:
            raise ValueError("Longitud TLV protegida inconsistente")
    else:
        unprotected_start = tlv_start
    entries, end = tlvs(unprotected_start, 0x6907)
    if any(byte != 0xFF for byte in data[end:]):
        raise ValueError("Bytes inesperados al final de la imagen")
    digest = hashlib.sha256(data[:unprotected_start]).digest()
    hashes = [value for kind, value in entries if kind == 0x10]
    signatures = [value for kind, value in entries if kind in (0x20, 0x21, 0x22, 0x23, 0x24)]
    if hashes != [digest] or not any(signatures):
        raise ValueError("Falta firma o no coincide el SHA-256 MCUboot")
    return data, digest


def decode_cbor(data: bytes) -> Any:
    """Decode the CBOR types used by MCUboot's SMP image-state responses."""
    pos = 0

    def item(depth: int = 0) -> Any:
        nonlocal pos
        if depth > 32 or pos >= len(data):
            raise CborError("CBOR incompleto o demasiado anidado")
        head = data[pos]
        pos += 1
        major, add = head >> 5, head & 31

        def argument() -> int | None:
            nonlocal pos
            if add < 24:
                return add
            if add == 31:
                return None
            width = {24: 1, 25: 2, 26: 4, 27: 8}.get(add)
            if width is None or pos + width > len(data):
                raise CborError("longitud CBOR inválida")
            n = int.from_bytes(data[pos:pos + width], "big")
            pos += width
            return n

        n = argument()
        if major in (0, 1):
            if n is None:
                raise CborError("entero CBOR inválido")
            return n if major == 0 else -1 - n
        if major in (2, 3):
            if n is None:
                pieces = []
                while pos < len(data) and data[pos] != 0xFF:
                    part = item(depth + 1)
                    if not isinstance(part, bytes if major == 2 else str):
                        raise CborError("fragmento CBOR de tipo incorrecto")
                    pieces.append(part)
                if pos >= len(data):
                    raise CborError("CBOR sin cierre")
                pos += 1
                return b"".join(pieces) if major == 2 else "".join(pieces)
            if pos + n > len(data):
                raise CborError("texto/bytes CBOR incompletos")
            raw = data[pos:pos + n]
            pos += n
            return raw if major == 2 else raw.decode("utf-8")
        if major in (4, 5):
            values = []
            count = 0
            while (count < n if n is not None else pos < len(data) and data[pos] != 0xFF):
                values.append(item(depth + 1))
                if major == 5:
                    values.append(item(depth + 1))
                count += 1
            if n is None:
                if pos >= len(data):
                    raise CborError("CBOR sin cierre")
                pos += 1
            if major == 4:
                return values
            try:
                return dict(zip(values[::2], values[1::2]))
            except TypeError as exc:
                raise CborError("clave CBOR no admitida") from exc
        if major == 6:
            return item(depth + 1)  # Ignorar etiqueta semántica.
        if major == 7:
            if add == 20:
                return False
            if add == 21:
                return True
            if add in (22, 23):
                return None
            if add == 25:
                return struct.unpack(">e", n.to_bytes(2, "big"))[0]
            if add == 26:
                return struct.unpack(">f", n.to_bytes(4, "big"))[0]
            if add == 27:
                return struct.unpack(">d", n.to_bytes(8, "big"))[0]
            return n
        raise CborError("tipo CBOR desconocido")

    result = item()
    if pos != len(data):
        raise CborError(f"{len(data) - pos} bytes sobrantes tras CBOR")
    return result


def printable(value: Any) -> str:
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, dict):
        return "{" + ", ".join(f"{printable(k)}: {printable(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(map(printable, value)) + "]"
    return str(value)


def yesno(value: Any) -> str:
    if value is None:
        return "—"
    return "sí" if value else "no"


def image_table(body: dict[Any, Any]) -> None:
    images = body.get("images")
    if not isinstance(images, list):
        return
    print("\n  MCUboot / estado de imágenes")
    print("  Imagen Slot Versión          Activa Confirma Pendiente Permanente Arrancable")
    print("  ------ ---- ---------------- ------ -------- -------- ---------- ----------")
    for index, image in enumerate(images):
        if not isinstance(image, dict):
            print(f"  [{index}] {printable(image)}")
            continue
        image_no = image.get("image", 0)
        slot = image.get("slot", "?")
        version = str(image.get("version", "?"))[:16]
        flags = [yesno(image.get(k)) for k in ("active", "confirmed", "pending", "permanent", "bootable")]
        print(f"  {str(image_no):<6} {str(slot):<4} {version:<16} {flags[0]:<6} {flags[1]:<8} {flags[2]:<8} {flags[3]:<10} {flags[4]:<10}")
        if "hash" in image:
            print(f"    SHA-256: {printable(image['hash'])}")
    split = body.get("splitStatus")
    if split is not None:
        print(f"  splitStatus: {printable(split)}")
    print("  Referencia: activa=ejecutándose; confirmada=no revertirá; pendiente=cambio al reiniciar;")
    print("              permanente=cambio confirmado; arrancable=imagen válida para arrancar.\n")


class SmpAssembler:
    """Append serial fragments and extract complete 8-byte-header SMP messages."""

    def __init__(self, received=None) -> None:
        self.buffer = bytearray()
        self.lock = threading.Lock()
        self.last_update = 0.0
        self.received = received

    def feed(self, fragment: bytes) -> bool:
        with self.lock:
            return self._feed(fragment)

    def clear(self) -> None:
        with self.lock:
            self.buffer.clear()

    def _feed(self, fragment: bytes) -> bool:
        now = time.monotonic()
        if self.buffer and now - self.last_update > 10:
            print("[SMP] Fragmento incompleto vencido; se reinicia el reensamblado.")
            self.buffer.clear()
        self.last_update = now
        self.buffer.extend(fragment)
        completed = False
        while len(self.buffer) >= 8:
            op, flags, length, group, seq, command_id = struct.unpack(">BBHHBB", self.buffer[:8])
            if op not in SMP_OPS or length > MAX_SMP_PAYLOAD:
                print("[SMP] Encabezado inválido; se descarta el fragmento acumulado.")
                self.buffer.clear()
                return completed
            total = 8 + length
            if len(self.buffer) < total:
                print(f"[SMP] Fragmento: {len(self.buffer)}/{total} bytes")
                return completed
            payload = bytes(self.buffer[8:total])
            del self.buffer[:total]
            completed = True
            print(f"[SMP] {SMP_OPS[op]} grupo={group}({SMP_GROUPS.get(group, '?')}) id={command_id} seq={seq} flags={flags} payload={length}")
            try:
                body = decode_cbor(payload) if payload else {}
            except (CborError, UnicodeError) as exc:
                print(f"[SMP] CBOR no decodificable: {exc}; hex={payload.hex()}")
                continue
            if self.received is not None:
                self.received(op, group, seq, command_id, body)
            print(f"[CBOR] {printable(body)}")
            if isinstance(body, dict):
                error = body.get("err")
                if error is not None or body.get("rc", 0) != 0:
                    print(f"[SMP] Error: {printable(error if error is not None else body['rc'])}")
                if group == 1 and command_id == 0:
                    image_table(body)
        return completed


def extract_smp_hex(line: str) -> bytes | None:
    """Accept labelled SMP receive lines; leave other serial output untouched."""
    match = SMP_LABEL.search(line)
    if not match:
        return None
    tail = line[match.end():]
    # The last run avoids numeric fragment counters such as 1/3 before the bytes.
    candidates = HEX_TOKEN.findall(tail)
    if not candidates:
        return None
    hexchars = re.sub(r"[^0-9A-Fa-f]", "", candidates[-1])
    try:
        return bytes.fromhex(hexchars)
    except ValueError:
        return None


class Console:
    """Print serial output above the editable prompt without corrupting it."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.interactive = sys.stdin.isatty() and sys.stdout.isatty() and readline is not None

    def show(self, message: str) -> None:
        with self.lock:
            if self.interactive:
                sys.stdout.write("\r\033[2K")
            sys.stdout.write(message.rstrip("\n") + "\n")
            if self.interactive:
                readline.redisplay()
            sys.stdout.flush()


class StateWatch:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.sent_at: float | None = None
        self.ack = False
        self.fragments = False

    def sent(self) -> None:
        with self.lock:
            self.sent_at = time.monotonic()
            self.ack = False
            self.fragments = False

    def clear(self) -> None:
        with self.lock:
            self.sent_at = None
            self.ack = False
            self.fragments = False

    def received_line(self, line: str, fragment: bool, complete: bool = False) -> None:
        with self.lock:
            if self.sent_at is not None:
                self.ack |= "OK SMP_SENT" in line
                self.fragments |= fragment
                if complete:
                    self.sent_at = None

    def check_timeout(self) -> str | None:
        with self.lock:
            if self.sent_at is None or time.monotonic() - self.sent_at < 8:
                return None
            self.sent_at = None
            if self.fragments:
                return "[SMP] Llegaron fragmentos, pero no se completó un paquete SMP en 8 s. Revisá si faltan bytes en la salida del bridge."
            if self.ack:
                return "[SMP] El ESP32 confirmó el envío, pero no llegaron bytes de respuesta SMP por USB en 8 s. Revisá la notificación BLE del bridge; no hay CBOR que decodificar."
            return "[SMP] STATE no recibió confirmación ni respuesta en 8 s."


def reader(port: serial.Serial, stop: threading.Event, assembler: SmpAssembler,
           console: Console, watch: StateWatch, events: queue.Queue,
           references: TimeReferences) -> None:
    while not stop.is_set():
        try:
            raw = port.readline()
            received_at = datetime.now(timezone.utc)
        except (serial.SerialException, OSError, TypeError, ValueError) as exc:
            if not stop.is_set():
                console.show(f"Error leyendo el puerto: {exc}")
                stop.set()
            return
        if not raw:
            warning = watch.check_timeout()
            if warning:
                assembler.clear()
                console.show(warning)
            continue
        # Some bridges send a binary SMP frame; others print hex over UART.
        if raw[0] in (1, 3) and (len(raw) >= 8 or assembler.buffer):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                complete = assembler.feed(raw)
            watch.received_line("", True, complete)
            console.show(output.getvalue() or f"[SMP] {len(raw)} bytes binarios recibidos")
            continue
        line = raw.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        label, _, hexdata = line.partition(" ")
        if label in JOYA_NOTIFICATIONS:
            try:
                payload = bytes.fromhex(hexdata)
                if label == "HISTORY_RX":
                    events.put(("history", payload))
                elif label == "DIAG_RX" and payload[:1] == b"\xA2":
                    try:
                        boot_id, uptime = references.receive_a2(payload, received_at)
                        console.show(f"RX DIAG A2: boot_id=0x{boot_id:08X}, "
                                     f"uptime={uptime} ms, hora PC={received_at.isoformat()}")
                    except ValueError as exc:
                        console.show(f"RX DIAG inválido: {payload.hex(' ').upper()} ({exc})")
                else:
                    console.show(f"RX {JOYA_NOTIFICATIONS[label]}: {payload.hex(' ').upper()}")
            except ValueError:
                console.show(f"< {line}")
            continue
        fragment = extract_smp_hex(line)
        output = io.StringIO()
        complete = False
        if fragment is not None:
            with contextlib.redirect_stdout(output):
                complete = assembler.feed(fragment)
        else:
            events.put(("line", line))
        watch.received_line(line, fragment is not None, complete)
        console.show(f"< {line}" + ("\n" + output.getvalue().rstrip() if output.getvalue() else ""))


class UploadCancelled(Exception):
    """The client stopped sending chunks at a confirmed device offset."""


class OtaClient:
    def __init__(self, port: serial.Serial, events: queue.Queue, watch: StateWatch,
                 assembler: SmpAssembler) -> None:
        self.port, self.events, self.watch, self.assembler = port, events, watch, assembler
        self.sequence = secrets.randbelow(256)
        self.candidate: bytes | None = None
        self.needs_reconnect = False
        self.legacy = False
        self.history_backlog: list[bytes] = []
        self.diag_subscribed = False
        self.diag_subscription_failed = False

    def ensure_diagnostics_subscription(self) -> None:
        if self.diag_subscribed or self.diag_subscription_failed:
            return
        try:
            self.bridge_command("GATT_SUB DIAG", ("OK GATT_SUB DIAG",))
        except (RuntimeError, TimeoutError) as exc:
            if self.needs_reconnect:
                raise
            self.diag_subscription_failed = True
            print(f"[DIAG] No se pudo activar A2: {exc}", file=sys.stderr)

    def clear_events(self) -> None:
        while True:
            try:
                kind, value = self.events.get_nowait()
                if kind == "history":
                    self.history_backlog.append(value)
            except queue.Empty:
                return

    def send_line(self, line: str) -> None:
        self.port.write((line + "\n").encode("ascii"))
        self.port.flush()

    def wait_event(self, predicate, timeout: float = RESPONSE_TIMEOUT,
                   disconnect_is_error: bool = True):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                kind, value = self.events.get(timeout=min(0.2, deadline - time.monotonic()))
            except queue.Empty:
                continue
            if kind == "line" and value.startswith("ERR "):
                raise RuntimeError(f"Bridge: {value}")
            if kind == "line" and value.startswith("BLE_DISCONNECTED") and disconnect_is_error:
                self.needs_reconnect = True
                self.diag_subscribed = False
                self.diag_subscription_failed = False
                self.assembler.clear()
                raise RuntimeError("La conexión BLE se interrumpió; volvé a consultar STATE para reconectar")
            if predicate(kind, value):
                return value
            if kind == "history":
                self.history_backlog.append(value)
        raise TimeoutError("No llegó la respuesta esperada del bridge/Joya")

    def bridge_command(self, command: str, expected: tuple[str, ...], timeout: float = RESPONSE_TIMEOUT) -> str:
        self.clear_events()
        self.send_line(command)
        response = self.wait_event(lambda kind, value: kind == "line" and value.startswith(expected), timeout,
                                   disconnect_is_error=command != "DISCONNECT")
        if command == "GATT_SUB DIAG":
            self.diag_subscribed = True
            self.diag_subscription_failed = False
        elif command in ("GATT_UNSUB DIAG", "CONNECT", "DISCONNECT", "DISCOVER"):
            self.diag_subscribed = False
            self.diag_subscription_failed = False
        return response

    def status_fields(self) -> dict[str, int]:
        self.clear_events()
        self.send_line("STATUS")
        line = self.wait_event(lambda kind, value: kind == "line" and value.startswith("STATUS "))
        fields = {key: int(value) for key, value in re.findall(r"(CONNECTED|AUTH|SMP|MTU)=(\d+)", line)}
        if len(fields) != 4:
            raise RuntimeError(f"STATUS incompleto: {line}")
        if not fields["CONNECTED"]:
            self.diag_subscribed = False
            self.diag_subscription_failed = False
        return fields

    def set_legacy(self, enabled: bool) -> None:
        if self.status_fields()["CONNECTED"]:
            self.disconnect()
        command = "LEGACY ON" if enabled else "LEGACY OFF"
        expected = "OK LEGACY_ON" if enabled else "OK LEGACY_OFF"
        self.bridge_command(command, (expected,))
        self.legacy = enabled

    def set_mac(self, value: str) -> None:
        mac = self.port.normalize_device(value) if hasattr(self.port, "normalize_device") else normalize_mac(value)
        if self.status_fields()["CONNECTED"]:
            self.disconnect()
        self.bridge_command(f"MAC {mac}", (f"OK MAC {mac}",))
        self.candidate = None
        self.needs_reconnect = True

    def disconnect(self) -> None:
        self.needs_reconnect = True
        self.watch.clear()
        self.assembler.clear()
        self.bridge_command("DISCONNECT", ("OK DISCONNECTED",))
        self.clear_events()

    def connect(self) -> None:
        # Also recovers an ESP32 whose BLE flags survived an unexpected Joya reboot.
        if self.status_fields()["CONNECTED"]:
            self.disconnect()
        self.open_ble()
        self.needs_reconnect = False

    def open_ble(self) -> None:
        for attempt in range(3):
            try:
                self.bridge_command("CONNECT", ("CONNECTED ",), timeout=18)
                return
            except RuntimeError as exc:
                if "ALREADY_CONNECTED" in str(exc):
                    self.disconnect()
                elif not any(code in str(exc) for code in ("TARGET_NOT_FOUND", "CONNECT_FAILED")) or attempt == 2:
                    raise
        raise RuntimeError("No se pudo reconectar con Joya")

    def ready(self) -> int:
        fields = self.status_fields()
        if self.needs_reconnect:
            self.disconnect()
            fields = self.status_fields()
        if not fields["CONNECTED"]:
            self.open_ble()
            fields = self.status_fields()
        if not self.legacy and not fields["AUTH"]:
            self.bridge_command("AUTH", ("OK AUTH",), timeout=8)
            fields = self.status_fields()
        if not fields["SMP"]:
            if not self.legacy:
                self.bridge_command("ENABLE", ("OK ENABLE_SENT", "OK SMP_ALREADY_READY"))
            self.bridge_command("DISCOVER", ("OK SMP_READY",), timeout=12)
            fields = self.status_fields()
        required = ("CONNECTED", "SMP") if self.legacy else ("CONNECTED", "AUTH", "SMP")
        if not all(fields[key] == 1 for key in required):
            raise RuntimeError(f"Sesión BLE incompleta: {fields}")
        if not self.legacy:
            self.ensure_diagnostics_subscription()
        mtu = fields["MTU"]
        if mtu < 23:
            raise RuntimeError(f"MTU BLE inválido: {mtu}")
        self.needs_reconnect = False
        return mtu

    def status(self) -> int:
        return self.ready()

    def disable(self) -> None:
        self.bridge_command("DISABLE", ("OK DISABLE_SENT",))
        self.watch.clear()
        self.assembler.clear()
        print("Cierre SMP solicitado; Joya puede diferirlo mientras hay una carga OTA activa.")

    @staticmethod
    def check_body(body: Any) -> dict:
        if not isinstance(body, dict):
            raise RuntimeError("Respuesta SMP sin mapa CBOR")
        if body.get("rc", 0) != 0 or body.get("err") is not None:
            raise RuntimeError(f"SMP rechazó la solicitud: {printable(body)}")
        return body

    def request(self, op: int, group: int, command_id: int, body: dict,
                mtu: int, reset: bool = False) -> dict:
        payload = encode_cbor(body)
        seq = self.sequence
        self.sequence = (seq + 1) & 0xFF
        packet = struct.pack(">BBHHBB", op, 0, len(payload), group, seq, command_id) + payload
        if len(packet) > min(MAX_BRIDGE_PACKET, mtu - 3):
            raise ValueError(f"Paquete SMP de {len(packet)} bytes supera MTU-3={mtu - 3} o límite bridge=512")
        for attempt in range(1, 2 if reset else RETRIES + 1):
            self.clear_events()
            self.assembler.clear()
            self.send_line("SMP " + packet.hex().upper())
            deadline = time.monotonic() + RESPONSE_TIMEOUT
            while time.monotonic() < deadline:
                try:
                    kind, value = self.events.get(timeout=min(0.2, deadline - time.monotonic()))
                except queue.Empty:
                    continue
                if kind == "line":
                    if value.startswith("BLE_DISCONNECTED"):
                        self.needs_reconnect = True
                        self.assembler.clear()
                        raise RuntimeError("La conexión BLE se interrumpió durante SMP")
                    if value.startswith("ERR "):
                        if value in ("ERR SMP_NOT_READY", "ERR NOT_CONNECTED"):
                            self.needs_reconnect = True
                        raise RuntimeError(f"Bridge: {value}")
                    if value == "OK SMP_SENT":
                        if reset:
                            print("RESET enviado por BLE; esperando respuesta SMP del dispositivo.")
                elif kind == "smp":
                    response_op, response_group, response_seq, response_id, response_body = value
                    if (response_op, response_group, response_seq, response_id) == (op + 1, group, seq, command_id):
                        return self.check_body(response_body)
            if reset:
                raise TimeoutError("RESET sin ACK ni respuesta SMP; resultado incierto. Consultá STATE tras reconectar.")
            print(f"[SMP] Sin respuesta para seq={seq}; reintento {attempt}/{RETRIES}")
        self.needs_reconnect = True
        self.assembler.clear()
        raise TimeoutError(f"SMP sin respuesta para grupo={group} id={command_id} seq={seq}")

    def state(self, mtu: int) -> dict:
        self.watch.sent()
        try:
            # The bridge's STATE command uses its own sequence counter. Send
            # this read through request() so stale responses cannot match it.
            return self.request(0, 1, 0, {}, mtu)
        except (TimeoutError, RuntimeError):
            self.needs_reconnect = True
            self.assembler.clear()
            raise
        finally:
            self.watch.clear()

    @staticmethod
    def entry(state: dict, digest: bytes) -> dict | None:
        images = state.get("images", [])
        return next((item for item in images if isinstance(item, dict) and item.get("hash") == digest), None)

    def upload(self, path: Path, progress=None, cancel=None) -> None:
        image, digest = verify_image(path)
        upload_sha = hashlib.sha256(image).digest()
        mtu = self.status()
        before = self.state(mtu)
        if any(isinstance(item, dict) and item.get("active") and item.get("hash") == digest
               for item in before.get("images", [])):
            raise RuntimeError("La imagen candidata ya está activa")
        self.candidate = None
        print(f"Imagen MCUboot válida: {len(image)} bytes; hash MCUboot={digest.hex()}")
        print(f"SHA-256 del archivo OTA para reanudación: {upload_sha.hex()}")
        print("La presencia de firma se verificó; su autenticidad la validará MCUboot.")
        offset = 0
        accepted = 0
        if progress:
            progress(offset, len(image), accepted)
        zero_responses = 0
        backward_responses = 0
        while offset < len(image):
            if cancel and cancel():
                raise UploadCancelled("Carga OTA cancelada; podés reanudarla con el mismo archivo")
            fields = {"off": offset, "data": b""}
            if offset == 0:
                fields.update({"len": len(image), "sha": upload_sha})
            ceiling = min(len(image) - offset, 512)
            while ceiling > 0:
                fields["data"] = image[offset:offset + ceiling]
                if 8 + len(encode_cbor(fields)) <= min(MAX_BRIDGE_PACKET, mtu - 3):
                    break
                ceiling -= 1
            if ceiling == 0:
                raise RuntimeError("MTU insuficiente para el bloque de carga")
            response = self.request(2, 1, 1, fields, mtu)
            next_offset = response.get("off")
            if type(next_offset) is not int or not 0 <= next_offset <= len(image):
                raise RuntimeError(f"Offset SMP fuera de rango: {printable(next_offset)}; imagen de {len(image)} bytes")
            if next_offset == 0:
                zero_responses += 1
                if zero_responses >= RETRIES:
                    raise RuntimeError("SMP devolvió off=0 repetidamente; la carga no progresa")
                print("\n[SMP] El dispositivo pidió reiniciar la carga desde off=0.")
            elif next_offset == offset:
                zero_responses += 1
                if zero_responses >= RETRIES:
                    raise RuntimeError(f"SMP no avanza desde off={offset}")
            else:
                zero_responses = 0
            if 0 < next_offset < offset:
                backward_responses += 1
                if backward_responses >= RETRIES:
                    raise RuntimeError("SMP retrocedió repetidamente; posible respuesta antigua o sesión inestable")
            if next_offset > offset + ceiling:
                print(f"\n[SMP] Reanudando en off={next_offset} informado por el dispositivo.")
            accepted += min(max(next_offset - offset, 0), ceiling)
            offset = next_offset
            if progress:
                progress(offset, len(image), accepted)
            print(f"\rUPLOAD {offset}/{len(image)} ({offset * 100 // len(image)}%)", end="", flush=True)
        print()
        after = self.state(mtu)
        entry = self.entry(after, digest)
        if not entry or entry.get("active") or entry.get("bootable") is False:
            raise RuntimeError("La carga terminó, pero STATE no muestra la candidata válida en el slot secundario")
        self.candidate = digest
        print("UPLOAD verificado por STATE. TEST, RESET y CONFIRM son acciones separadas.")


    def test(self) -> None:
        mtu = self.status()
        state = self.state(mtu)
        digest = self.candidate
        if digest is None:
            candidates = [item for item in state.get("images", []) if isinstance(item, dict)
                          and not item.get("active") and item.get("bootable") and isinstance(item.get("hash"), bytes)]
            if len(candidates) != 1:
                raise RuntimeError("No hay una única candidata inactiva; ejecutá UPLOAD primero")
            digest = candidates[0]["hash"]
        entry = self.entry(state, digest)
        if not entry or entry.get("active") or not entry.get("bootable"):
            raise RuntimeError("La candidata no figura como inactiva y arrancable en STATE")
        response = self.request(2, 1, 0, {"hash": digest, "confirm": False}, mtu)
        entry = self.entry(response, digest)
        if not entry or not entry.get("pending") or entry.get("confirmed"):
            raise RuntimeError("TEST no quedó pendiente y sin confirmar")
        self.candidate = digest
        print("TEST pendiente. Ejecutá RESET explícitamente para probarla; sin CONFIRM se conserva el rollback.")

    def reset(self) -> None:
        mtu = self.status()
        try:
            self.request(2, 0, 5, {}, mtu, reset=True)
            self.wait_event(lambda kind, value: kind == "line" and value.startswith("BLE_DISCONNECTED"),
                            RESPONSE_TIMEOUT, disconnect_is_error=False)
            print("RESET: se recibió respuesta SMP y se observó la desconexión BLE del dispositivo.")
        finally:
            # Force the bridge to drop stale AUTH/SMP flags even if Joya did not reboot.
            self.disconnect()
            if self.legacy:
                self.set_legacy(False)
        print("Sesión BLE cerrada. STATE reconectará y mostrará qué imagen arrancó realmente.")

    def confirm(self) -> None:
        mtu = self.status()
        state = self.state(mtu)
        active = [item for item in state.get("images", []) if isinstance(item, dict) and item.get("active")]
        if len(active) != 1 or not isinstance(active[0].get("hash"), bytes):
            raise RuntimeError("STATE no identifica una única imagen activa")
        entry = active[0]
        if entry.get("confirmed"):
            raise RuntimeError("La imagen activa ya está confirmada")
        if self.candidate is not None and entry["hash"] != self.candidate:
            raise RuntimeError("La imagen activa no coincide con la candidata cargada en esta sesión")
        response = self.request(2, 1, 0, {"hash": entry["hash"], "confirm": True}, mtu)
        confirmed = self.entry(response, entry["hash"])
        if not confirmed or not confirmed.get("active") or not confirmed.get("confirmed"):
            raise RuntimeError("CONFIRM no quedó verificado por SMP")
        print("Imagen activa confirmada.")


def simulated_validation() -> None:
    """Exercise recovery without serial hardware or a second console script."""
    class FakePort:
        def __init__(self, events: queue.Queue, reset_ack: bool = True) -> None:
            self.events, self.reset_ack = events, reset_ack
            self.connected = self.auth = self.smp = True
            self.state_response = True
            self.state_disconnect = False
            self.commands: list[str] = []

        def write(self, data: bytes) -> None:
            command = data.decode("ascii").strip()
            self.commands.append(command if command.startswith(("LEGACY ", "MAC ")) else command.split()[0])
            if command == "STATUS":
                self.events.put(("line", f"STATUS CONNECTED={int(self.connected)} AUTH={int(self.auth)} SMP={int(self.smp)} MTU={247 if self.connected else 0}"))
            elif command == "DISCONNECT":
                self.connected = self.auth = self.smp = False
                self.events.put(("line", "OK DISCONNECTED"))
            elif command == "CONNECT":
                if self.connected:
                    self.events.put(("line", "ERR ALREADY_CONNECTED"))
                else:
                    self.connected = True
                    self.events.put(("line", "CONNECTED Joya MTU=247"))
            elif command.startswith("MAC "):
                if self.connected:
                    self.events.put(("line", "ERR DISCONNECT_FIRST"))
                else:
                    self.events.put(("line", "OK " + command))
            elif command == "AUTH":
                self.auth = True
                self.events.put(("line", "OK AUTH"))
            elif command == "GATT_SUB DIAG":
                self.events.put(("line", "OK GATT_SUB DIAG"))
            elif command == "ENABLE":
                self.events.put(("line", "OK ENABLE_SENT"))
            elif command == "DISABLE":
                self.smp = False
                self.events.put(("line", "OK DISABLE_SENT"))
            elif command == "DISCOVER":
                self.smp = True
                self.events.put(("line", "OK SMP_READY MTU=247"))
            elif command == "LEGACY ON":
                self.events.put(("line", "OK LEGACY_ON"))
            elif command == "LEGACY OFF":
                self.events.put(("line", "OK LEGACY_OFF"))
            elif command.startswith("SMP "):
                packet = bytes.fromhex(command[4:])
                op, _, _, group, seq, command_id = struct.unpack_from(">BBHHBB", packet)
                if group == 0 and command_id == 5:
                    if self.reset_ack:
                        self.events.put(("line", "OK SMP_SENT"))
                        self.events.put(("smp", (op + 1, group, seq, command_id, {})))
                        self.connected = self.auth = self.smp = False
                        self.events.put(("line", "BLE_DISCONNECTED reason=19"))
                elif group == 1 and command_id == 0:
                    self.events.put(("line", "OK SMP_SENT"))
                    if self.state_disconnect:
                        self.connected = self.auth = self.smp = False
                        self.events.put(("line", "BLE_DISCONNECTED reason=19"))
                    elif self.state_response:
                        self.events.put(("smp", (op + 1, group, seq, command_id, {"images": []})))

        def flush(self) -> None:
            pass

    global RESPONSE_TIMEOUT, verify_image
    previous_timeout = RESPONSE_TIMEOUT
    original_verify_image = verify_image
    RESPONSE_TIMEOUT = 0.03
    try:
        for ack in (True, False):
            events: queue.Queue = queue.Queue()
            fake = FakePort(events, ack)
            watch = StateWatch()
            assembler = SmpAssembler()
            client = OtaClient(fake, events, watch, assembler)
            client.candidate = b"old target"
            try:
                client.set_mac("AA:BB:CC:DD:EE:GG")
                raise AssertionError("Invalid MAC accepted")
            except ValueError:
                assert fake.commands == []
            client.set_mac("aa:bb:cc:dd:ee:ff")
            assert fake.commands[-2:] == ["DISCONNECT", "MAC AA:BB:CC:DD:EE:FF"]
            assert client.candidate is None and client.needs_reconnect
            fake.connected = fake.auth = fake.smp = False
            client.set_legacy(True)
            assert client.ready() == 247
            assert "AUTH" not in fake.commands and "ENABLE" not in fake.commands
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    client.reset()
            except TimeoutError:
                assert not ack
            assert fake.commands.count("SMP") == 1, "RESET must never be retried"
            assert fake.commands[-3:] == ["DISCONNECT", "STATUS", "LEGACY OFF"]
            assert not client.legacy
            assert client.needs_reconnect and not fake.connected
            assert client.state(client.ready()) == {"images": []}
            assert all(command in fake.commands for command in ("CONNECT", "AUTH", "ENABLE", "DISCOVER"))
            assert fake.connected and fake.auth and fake.smp
            with contextlib.redirect_stdout(io.StringIO()):
                client.disable()
            assert client.status_fields()["SMP"] == 0
            assert client.ready() == 247 and fake.smp
            fake.state_response = False
            assembler.buffer.extend(b"partial")
            try:
                client.state(247)
                raise AssertionError("STATE timeout not detected")
            except TimeoutError:
                assert client.needs_reconnect and watch.sent_at is None and not assembler.buffer
            fake.state_disconnect = True
            try:
                client.state(247)
                raise AssertionError("BLE disconnect not detected")
            except RuntimeError:
                assert client.needs_reconnect and watch.sent_at is None
            client.connect()
            assert fake.commands[-1] == "CONNECT" and fake.connected

        image = bytes(range(256)) * 400
        image_hash = b"\x19" * 32
        verify_image = lambda path: (image, image_hash)

        class UploadProbe(OtaClient):
            def __init__(self, offsets: list[int]) -> None:
                super().__init__(None, queue.Queue(), StateWatch(), SmpAssembler())
                self.offsets = offsets.copy()
                self.sent: list[dict] = []
                self.state_calls = 0

            def status(self) -> int:
                return 247

            def state(self, mtu: int) -> dict:
                self.state_calls += 1
                return {"images": []} if self.state_calls == 1 else {
                    "images": [{"hash": image_hash, "active": False, "bootable": True}]}

            def request(self, op: int, group: int, command_id: int, body: dict,
                        mtu: int, reset: bool = False) -> dict:
                self.sent.append(body.copy())
                return {"off": self.offsets.pop(0) if self.offsets else
                        body["off"] + len(body["data"])}

        resumed = UploadProbe([85084])
        progress = []
        with contextlib.redirect_stdout(io.StringIO()):
            resumed.upload(Path("test.signed.bin"), progress=lambda offset, total, accepted: progress.append((offset, total, accepted)))
        assert resumed.sent[0]["off"] == 0 and resumed.sent[1]["off"] == 85084
        assert progress[0] == (0, len(image), 0) and progress[1][:2] == (85084, len(image))
        assert progress[1][2] < 85084 and progress[-1][:2] == (len(image), len(image))
        assert resumed.sent[0]["sha"] == hashlib.sha256(image).digest()
        assert resumed.sent[0]["sha"] != image_hash
        assert resumed.candidate == image_hash

        restarted = UploadProbe([0])
        with contextlib.redirect_stdout(io.StringIO()):
            restarted.upload(Path("test.signed.bin"))
        assert restarted.sent[0]["off"] == restarted.sent[1]["off"] == 0
        assert restarted.sent[0]["sha"] == restarted.sent[1]["sha"]

        cancelled = UploadProbe([85084])
        confirmed = []
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                cancelled.upload(Path("test.signed.bin"),
                    progress=lambda offset, total, accepted: confirmed.append(offset),
                    cancel=lambda: len(confirmed) > 1)
            raise AssertionError("Cancelled upload continued")
        except UploadCancelled:
            assert confirmed == [0, 85084] and len(cancelled.sent) == 1
            assert cancelled.state_calls == 1 and cancelled.candidate is None

        for offsets in ([len(image) + 1], [0, 0, 0], [400, 300, 200, 100]):
            probe = UploadProbe(offsets)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    probe.upload(Path("test.signed.bin"))
                raise AssertionError("Invalid upload offsets accepted")
            except RuntimeError:
                pass

        class StalePort:
            def __init__(self, events: queue.Queue, respond: bool = True) -> None:
                self.events, self.respond = events, respond
                self.writes = 0

            def write(self, data: bytes) -> None:
                self.writes += 1
                packet = bytes.fromhex(data.decode().split()[1])
                op, _, _, group, seq, command_id = struct.unpack_from(">BBHHBB", packet)
                self.events.put(("line", "OK SMP_SENT"))
                if self.respond:
                    self.events.put(("smp", (op + 1, group, (seq - 1) & 0xFF,
                                              command_id, {"off": 999})))
                    self.events.put(("smp", (op + 1, group, seq, command_id,
                                              {"off": 123})))

            def flush(self) -> None:
                pass

        events = queue.Queue()
        stale_port = StalePort(events)
        stale_client = OtaClient(stale_port, events, StateWatch(), SmpAssembler())
        assert stale_client.request(2, 1, 1, {"off": 0}, 247) == {"off": 123}
        assert stale_port.writes == 1

        events = queue.Queue()
        ack_only_port = StalePort(events, respond=False)
        ack_only_client = OtaClient(ack_only_port, events, StateWatch(), SmpAssembler())
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                ack_only_client.request(2, 0, 5, {}, 247, reset=True)
            raise AssertionError("RESET accepted bridge ACK without SMP response")
        except TimeoutError:
            assert ack_only_port.writes == 1
        print("Simulación OK: reanudación OTA, SHA, offsets, respuestas antiguas y RESET.")
    finally:
        RESPONSE_TIMEOUT = previous_timeout
        verify_image = original_verify_image


def main(port_factory=None) -> int:
    pc_mode = port_factory is not None
    parser = argparse.ArgumentParser(description="Consola BLE directa para Joya" if pc_mode else "Consola serial para el bridge OTA Joya")
    parser.add_argument("--self-test", action="store_true", help="Simula RESET y recuperación sin hardware")
    parser.add_argument("--legacy", action="store_true", help="Usa SMP directo de Joya 1.4 hasta RESET; luego vuelve al flujo moderno")
    device_flags = ("--mac", "--device") if pc_mode else ("--mac",)
    parser.add_argument(*device_flags, dest="mac", help="UUID de CoreBluetooth de Joya" if pc_mode else "MAC BLE de Joya (XX:XX:XX:XX:XX:XX); reemplaza el destino del bridge al iniciar")
    if not pc_mode:
        parser.add_argument("--port", help="Puerto serie; se detecta si hay uno solo disponible")
        parser.add_argument("--baud", type=int, default=115200, help="Velocidad (predeterminada: 115200)")
        parser.add_argument("--no-dtr", action="store_true", help="Desactiva DTR para evitar reset en algunos adaptadores")
    parser.add_argument("--session-dir", type=Path, help="Directorio de ensayo (CSV acumulativos)")
    parser.add_argument("--history-interval", type=float, default=60, help="Intervalo de descarga automática en segundos")
    parser.add_argument("--history-auto", action="store_true", help="Inicia descargas periódicas")
    args = parser.parse_args()
    if args.history_interval <= 0:
        parser.error("--history-interval debe ser positivo")
    if args.session_dir and not args.mac:
        parser.error("--session-dir requiere --mac para identificar el dispositivo")
    if args.mac is not None:
        try:
            args.mac = port_factory.normalize_device(args.mac) if pc_mode else normalize_mac(args.mac)
        except ValueError as exc:
            parser.error(str(exc))
    if args.self_test:
        simulated_validation()
        return 0
    if not pc_mode and args.port is None:
        available = [port.device for port in list_ports.comports()]
        if len(available) != 1:
            parser.error("Indicá --port; puertos disponibles: " +
                         (", ".join(available) if available else "ninguno"))
        args.port = available[0]
    try:
        if pc_mode:
            port = port_factory()
        else:
            port = serial.Serial(port=None, baudrate=args.baud, timeout=0.2, write_timeout=2, dsrdtr=False)
            if args.no_dtr:
                port.dtr = False
            port.port = args.port
            port.open()
    except (serial.SerialException, OSError, RuntimeError) as exc:
        print(f"No se pudo abrir {'Bluetooth' if pc_mode else args.port}: {exc}", file=sys.stderr)
        return 1

    stop = threading.Event()
    console = Console()
    watch = StateWatch()
    events: queue.Queue = queue.Queue()
    assembler = SmpAssembler(lambda op, group, seq, command_id, body:
                             events.put(("smp", (op, group, seq, command_id, body))))
    ota = OtaClient(port, events, watch, assembler)
    session = DiagnosticSession(args.session_dir, args.mac or "UNKNOWN") if args.session_dir else None
    original_show = console.show
    def show_and_log(line):
        original_show(line)
        if session and line.startswith('RX JOYA: '):
            session.event('raw_rx', line.split(': ', 1)[1].replace(' ', ''))
    console.show = show_and_log
    class LoggingReferences(TimeReferences):
        def receive_a2(self, payload, received_at):
            boot, uptime = super().receive_a2(payload, received_at)
            if session:
                session.reference(boot, uptime, received_at, time.monotonic())
            return boot, uptime
    references = LoggingReferences()
    history = HistoryClient(ota, references)
    operation_lock = threading.RLock()
    collector = HistoryCollector(ota, history, session, operation_lock) if session else None
    if collector:
        collector.configure(args.history_auto, args.history_interval)
    ready_for_auto = threading.Event()
    def auto_loop():
        while not stop.wait(0.5):
            if not ready_for_auto.is_set():
                continue
            if collector:
                try:
                    collector.tick()
                except (ValueError, RuntimeError, TimeoutError, OSError) as exc:
                    print(f"Descarga automática: {exc}", file=sys.stderr)
    auto_worker = threading.Thread(target=auto_loop, daemon=True)
    auto_worker.start()
    worker = threading.Thread(target=reader, args=(port, stop, assembler, console, watch, events, references), daemon=True)
    worker.start()
    print("Joya: BLE directo desde la computadora." if pc_mode else
          f"Joya bridge: {args.port} a {args.baud} baudios. BLE se ejecuta en el ESP32.")
    print("Comandos: " + ", ".join(COMMANDS) + ". También podés enviar cualquier comando del firmware.")
    print("Escribí HELP para ayuda local; SALIR, EXIT, Ctrl+C o Ctrl+D para cerrar.")
    try:
        ota.set_legacy(args.legacy)
        if args.mac is not None:
            ota.set_mac(args.mac)
        ready_for_auto.set()
        while not stop.is_set():
            try:
                command = input("joya> ").strip()
            except EOFError:
                break
            if not command:
                continue
            if command.upper() in ("EXIT", "QUIT", "SALIR"):
                break
            if command.upper() in ("HELP", "AYUDA", "?"):
                print("STATUS: conexión/autenticación/SMP/MTU; CONNECT: reconectar; DISCONNECT: cerrar BLE; AUTH: autenticar;")
                print("ENABLE: habilitar SMP; DISABLE: solicitar su cierre; DISCOVER: descubrir; STATE: consultar estado MCUboot.")
                print("LEGACY ON/OFF: seleccionar el acceso SMP directo de Joya 1.4 o el flujo moderno.")
                if pc_mode:
                    print("SCAN: buscar dispositivos BLE cercanos y mostrar sus UUID CoreBluetooth.")
                print("MAC <UUID CoreBluetooth>: seleccionar otra Joya; desconecta la sesión BLE actual." if pc_mode else
                      "MAC XX:XX:XX:XX:XX:XX: seleccionar otra Joya; desconecta la sesión BLE actual.")
                print("UPLOAD <ruta .signed.bin>: cargar y verificar; TEST: marcar prueba; RESET: reiniciar;")
                print("CONFIRM: confirmar la imagen activa sólo cuando lo decidas.")
                print("RAW <hex>: escribir bytes exactos a Commands RX; acepta 46, 0x46, 46 01, 0x46 0x01 y 4601.")
                print("tx_auth <hex>, tx_cmd <hex>: escribir APP_ID o Commands RX; tx_name <texto>: escribir nombre UTF-8.")
                print("read_name, read_diag: leer nombre o estado de inicialización.")
                print("subscribe_cmd/diag/battery/battery_measurement: habilitar notificaciones independientes.")
                print("unsubscribe_cmd/diag/battery/battery_measurement: deshabilitarlas.")
                print("HISTORY_ENABLE/DISABLE/INFO: servicio y estado; HISTORY_SYNC [unix]: referencia temporal manual.")
                print("HISTORY_SHOW [seq]: descarga y muestra en terminal, sin borrar ni exportar.")
                print("HISTORY_DOWNLOAD [seq] csv|json <ruta> [--confirm]: exporta; no borra por defecto.")
                print("HISTORY_CANCEL: cancelar; HISTORY_CONFIRM <seq>: confirmar un prefijo exportado.")
                print("HISTORY_RESET: borra todo el historial diagnóstico tras confirmación explícita.")
                print("HISTORY_REPORT_INFO/SHOW: consulta o muestra el informe persistente sin borrarlo.")
                print("HISTORY_REPORT_DOWNLOAD csv|json <ruta>: exporta el informe.")
                print("HISTORY_REPORT_CONFIRM: elimina el informe exportado en esta sesión.")
                print("SESSION_MARK <texto>, HISTORY_AUTO ON|OFF, HISTORY_INTERVAL <segundos>, HISTORY_NOW.")
                print("Los comandos adicionales se pasan al transporte; usá RAW para bytes GATT.")
                continue
            try:
                with operation_lock:
                    action, _, argument = command.partition(" ")
                    action = action.upper()
                    if action == "SESSION_MARK":
                        if not session:
                            raise ValueError("Iniciá la consola con --session-dir")
                        session.event("manual_marker", argument.strip())
                    elif action == "HISTORY_AUTO":
                        if not collector or argument.strip().upper() not in ("ON", "OFF"):
                            raise ValueError("Uso: HISTORY_AUTO ON|OFF (requiere --session-dir)")
                        collector.configure(argument.strip().upper() == "ON", collector.interval)
                    elif action == "HISTORY_INTERVAL":
                        if not collector:
                            raise ValueError("Iniciá la consola con --session-dir")
                        collector.configure(collector.enabled, float(argument.strip()))
                    elif action == "HISTORY_NOW":
                        if not collector:
                            raise ValueError("Iniciá la consola con --session-dir")
                        print(f"Registros nuevos: {collector.tick(manual=True)}")
                    elif action == "HISTORY_ENABLE" and not argument.strip():
                        history.enable()
                        print("Historial habilitado y suscripto")
                    elif action == "HISTORY_DISABLE" and not argument.strip():
                        history.disable()
                        print("Historial deshabilitado")
                    elif action == "HISTORY_INFO" and not argument.strip():
                        print(history.info())
                    elif action == "HISTORY_REPORT_INFO" and not argument.strip():
                        print(history.report_info())
                    elif action == "HISTORY_REPORT_SHOW" and not argument.strip():
                        meta, records = history.report_show()
                        print("Informe:", meta)
                        show_history_records(records)
                    elif action == "HISTORY_REPORT_DOWNLOAD":
                        parts = argument.strip().split()
                        if len(parts) != 2 or parts[0].lower() not in ("csv", "json"):
                            raise ValueError("Uso: HISTORY_REPORT_DOWNLOAD csv|json <ruta>")
                        meta, records = history.report_download(Path(parts[1]), parts[0].lower())
                        print(f"Informe {meta['report_id']} exportado: {len(records)} registros en {parts[1]}")
                    elif action == "HISTORY_REPORT_CONFIRM" and not argument.strip():
                        history.report_confirm()
                        print("Informe persistente confirmado y eliminado")
                    elif action == "HISTORY_SYNC":
                        unix = int(argument.strip(), 0) if argument.strip() else None
                        print("Sincronización registrada:", history.sync(unix))
                    elif action == "HISTORY_CANCEL" and not argument.strip():
                        history.cancel()
                        print("Descarga cancelada")
                    elif action == "HISTORY_RESET":
                        if argument.strip():
                            raise ValueError("Uso: HISTORY_RESET")
                        answer = input("Escribí HISTORY_RESET para borrar todo el historial diagnóstico: ")
                        if answer == "HISTORY_RESET":
                            print("Historial reiniciado:", history.reset())
                        else:
                            print("Reset cancelado")
                    elif action == "HISTORY_CONFIRM":
                        if not argument.strip():
                            raise ValueError("Uso: HISTORY_CONFIRM <seq>")
                        history.confirm(int(argument.strip(), 0))
                        print("Prefijo confirmado")
                    elif action == "HISTORY_SHOW":
                        parts = argument.strip().split()
                        if len(parts) > 1:
                            raise ValueError("Uso: HISTORY_SHOW [seq]")
                        records = history.show(int(parts[0], 0) if parts else None)
                        show_history_records(records)
                        print(f"Mostrados {len(records)} registros; historial conservado")
                    elif action == "HISTORY_DOWNLOAD":
                        parts = argument.strip().split()
                        confirm = "--confirm" in parts
                        parts = [part for part in parts if part != "--confirm"]
                        start = int(parts.pop(0), 0) if len(parts) == 3 else None
                        if len(parts) != 2 or parts[0].lower() not in ("csv", "json"):
                            raise ValueError("Uso: HISTORY_DOWNLOAD [seq] csv|json <ruta> [--confirm]")
                        records = history.download(Path(parts[1]), parts[0].lower(), start, confirm)
                        show_history_records(records)
                        print(f"Exportados {len(records)} registros en {parts[1]}")
                    elif action == "UPLOAD":
                        if not argument.strip():
                            raise ValueError("Uso: UPLOAD <ruta .signed.bin>")
                        ota.upload(Path(argument.strip().strip('"')))
                    elif action == "TEST" and not argument.strip():
                        ota.test()
                    elif action == "RESET" and not argument.strip():
                        ota.reset()
                    elif action == "CONFIRM" and not argument.strip():
                        ota.confirm()
                    elif action == "CONNECT" and not argument.strip():
                        ota.connect()
                        if session: session.event('connection')
                        if collector: collector._connected = True
                    elif action == "DISCONNECT" and not argument.strip():
                        ota.disconnect()
                        if session: session.event('disconnection')
                        if collector: collector._connected, collector._authenticated = False, False
                    elif action == "STATUS" and not argument.strip():
                        print("Bridge:", ota.status_fields())
                    elif action == "STATE" and not argument.strip():
                        ota.state(ota.ready())
                    elif action == "AUTH" and not argument.strip():
                        ota.bridge_command("AUTH", ("OK AUTH",))
                        ota.ensure_diagnostics_subscription()
                        if session: session.event('authentication')
                        if collector: collector._connected, collector._authenticated = True, True
                    elif action == "ENABLE" and not argument.strip():
                        ota.bridge_command("ENABLE", ("OK ENABLE_SENT", "OK SMP_ALREADY_READY"))
                    elif action == "DISABLE" and not argument.strip():
                        ota.disable()
                    elif action == "DISCOVER" and not argument.strip():
                        ota.bridge_command("DISCOVER", ("OK SMP_READY",))
                        if not ota.legacy and ota.status_fields()["AUTH"]:
                            ota.ensure_diagnostics_subscription()
                    elif action == "LEGACY":
                        mode = argument.strip().upper()
                        if mode not in ("ON", "OFF"):
                            raise ValueError("Uso: LEGACY ON o LEGACY OFF")
                        ota.set_legacy(mode == "ON")
                    elif action == "MAC":
                        ota.set_mac(argument)
                    elif action in ("RAW", "TX_CMD"):
                        payload = send_raw(ota, argument, session)
                        print(f"RAW TX {payload.hex().upper()}")
                    elif action in ("TX_AUTH", "TX_NAME"):
                        name = {"TX_AUTH": "AUTH", "TX_CMD": "CMD", "TX_NAME": "NAME"}[action]
                        if action == "TX_NAME":
                            payload = argument.encode("utf-8")
                        else:
                            hextext = re.sub(r"[\s:\-]", "", argument)
                            if not hextext or len(hextext) % 2:
                                raise ValueError(f"Uso: {action.lower()} <hex>")
                            try:
                                payload = bytes.fromhex(hextext)
                            except ValueError as exc:
                                raise ValueError("Payload hexadecimal inválido") from exc
                        if not payload:
                            raise ValueError(f"Uso: {action.lower()} <{'texto' if action == 'TX_NAME' else 'hex'}>")
                        ota.bridge_command(f"GATT_WRITE {name} {payload.hex().upper()}", (f"OK GATT_WRITE {name}",))
                        if name == "AUTH":
                            ota.ensure_diagnostics_subscription()
                            if session: session.event('authentication')
                            if collector: collector._connected, collector._authenticated = True, True
                    elif action in ("READ_NAME", "READ_DIAG"):
                        if argument.strip():
                            raise ValueError(f"Uso: {action.lower()}")
                        name = "NAME" if action == "READ_NAME" else "DIAG"
                        ota.bridge_command(f"GATT_READ {name}", (f"GATT_VALUE {name} ", f"GATT_VALUE {name} EMPTY"))
                    elif action.startswith(("SUBSCRIBE_", "UNSUBSCRIBE_")):
                        verb, _, target = action.partition("_")
                        name = GATT_SUBSCRIPTIONS.get(target.lower())
                        if name is None or argument.strip():
                            raise ValueError(f"Suscripción desconocida: {action.lower()}")
                        bridge_verb = "GATT_SUB" if verb == "SUBSCRIBE" else "GATT_UNSUB"
                        ota.bridge_command(f"{bridge_verb} {name}", (f"OK {bridge_verb} {name}",))
                    else:
                        ota.send_line(command)
            except (ValueError, RuntimeError, TimeoutError, OSError) as exc:
                print(f"Error: {exc}", file=sys.stderr)
            except (serial.SerialException,) as exc:
                print(f"Error enviando comando: {exc}", file=sys.stderr)
                return 1
    except (ValueError, RuntimeError, TimeoutError, OSError, serial.SerialException) as exc:
        print(f"Error al iniciar el bridge: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nSaliendo.")
    finally:
        stop.set()
        auto_worker.join(timeout=2)
        if session:
            session.close()
        worker.join(timeout=2)  # readline() tiene timeout=0.2; dejarlo terminar antes de cerrar.
        port.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
