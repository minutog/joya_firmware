#!/usr/bin/env python3
"""Consola Joya por BLE directo desde macOS, sin bridge ESP32.

Instalación: python3 -m pip install -r tools/ota/requirements.txt
Uso: python3 tools/ota/joya_console_mac.py [--device UUID_DE_COREBLUETOOTH]
Si la Joya usa otro APP_ID, ejecutar APPID <32 dígitos hex> antes de AUTH/STATE.
macOS debe conceder permiso Bluetooth a la aplicación de terminal que ejecuta Python.
"""

from __future__ import annotations

import asyncio
import queue
import re
import sys
import threading

try:
    from bleak import BleakClient, BleakScanner
except ImportError:
    sys.exit("Falta bleak. Instalalo con: python3 -m pip install -r tools/ota/requirements.txt")

import joya_console


BASE = "a407e00a-00c1-464d-9173-2cb8be58"
SMP_SERVICE = "8d53dc1d-1db7-4cd3-868b-8a527460aa84"
SMP_CHAR = "da2e7828-fbce-4e01-ae9e-261174997c48"
UUID_PATTERN = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\Z")
CHARS = {
    "CMD_TX": (0x5000, 0x5001), "CMD": (0x5000, 0x5002),
    "AUTH": (0x5100, 0x5101), "NAME": (0x5200, 0x5201),
    "DIAG": (0x5200, 0x5202), "BATTERY": (0x5300, 0x5301),
    "BATTERY_MEASUREMENT": (0x5300, 0x5302),
    "HISTORY_INFO": (0x5400, 0x5401), "HISTORY_CTRL": (0x5400, 0x5402),
    "HISTORY_DATA": (0x5400, 0x5403),
}
NOTIFICATIONS = {
    "CMD_TX": "JOYA_RX", "DIAG": "DIAG_RX", "BATTERY": "BATTERY_RX",
    "BATTERY_MEASUREMENT": "BATTERY_MEASUREMENT_RX",
    "HISTORY_DATA": "HISTORY_RX", "SMP": "SMP_RX",
}


def uuid(service: int, characteristic: int) -> str:
    return f"{BASE}{characteristic:04x}"


class BlePort:
    """Adaptador BLE con la interfaz serie que espera OtaClient.

    Los comandos se ejecutan en un loop asyncio dedicado. Cada respuesta y
    notificación usa el mismo formato de líneas que emitía el bridge ESP32.
    """

    def __init__(self) -> None:
        self.lines: queue.Queue[bytes] = queue.Queue()
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.client = None
        self.target = None
        self.legacy = False
        self.authenticated = False
        self.smp_ready = False
        self.history_ready = False
        self.app_id = bytes(range(16))
        self.chars = {}
        self.subscribed = set()
        self.auth_reply = None
        self._intentional_disconnect = False
        self._closed = False
        self._state_seq = 0
        self.thread.start()
        if not self.ready.wait(5):
            raise RuntimeError("No se pudo iniciar el loop BLE")

    @staticmethod
    def normalize_device(value: str) -> str:
        value = value.strip().upper()
        if not UUID_PATTERN.fullmatch(value):
            raise ValueError("En macOS usá el UUID CoreBluetooth que muestra SCAN, no la MAC BLE")
        return value

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self.loop)
        # Keep a short selector timeout so calls from the console thread are
        # serviced even on hosts where the cross-thread wakeup is delayed.
        def tick() -> None:
            if not self._closed:
                self.loop.call_later(0.05, tick)
        self.loop.call_soon(tick)
        self.ready.set()
        self.loop.run_forever()
        self.loop.close()

    def _line(self, value: str) -> None:
        self.lines.put((value + "\n").encode("utf-8"))

    def readline(self) -> bytes:
        try:
            return self.lines.get(timeout=0.2)
        except queue.Empty:
            return b""

    def write(self, data: bytes) -> int:
        if self._closed:
            raise OSError("Transporte BLE cerrado")
        for raw in data.decode("ascii").splitlines():
            if not raw.strip():
                continue
            future = asyncio.run_coroutine_threadsafe(self._command(raw.strip()), self.loop)
            try:
                future.result(timeout=25)
            except Exception as exc:
                future.cancel()
                self._line("ERR BLE " + str(exc).replace("\n", " "))
        return len(data)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        if self._closed:
            return
        try:
            asyncio.run_coroutine_threadsafe(self._disconnect(), self.loop).result(timeout=5)
        finally:
            self._closed = True
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join(timeout=5)

    def _connected(self) -> bool:
        return self.client is not None and self.client.is_connected

    def _mtu(self) -> int:
        if not self._connected():
            return 0
        mtu = self.client.mtu_size
        if self.smp_ready:
            smp = self._char("SMP")
            if smp is not None:
                mtu = min(mtu, smp.max_write_without_response_size + 3)
        return mtu

    def _disconnected(self, client) -> None:
        if client is not self.client:
            return
        self.authenticated = self.smp_ready = self.history_ready = False
        self.chars.clear()
        self.subscribed.clear()
        if self.auth_reply is not None and not self.auth_reply.done():
            self.auth_reply.set_result(0)
        if not self._intentional_disconnect:
            self._line("BLE_DISCONNECTED")

    async def _disconnect(self) -> None:
        self._intentional_disconnect = True
        try:
            if self.client is not None and self.client.is_connected:
                await self.client.disconnect()
        finally:
            self.client = None
            self.authenticated = self.smp_ready = self.history_ready = False
            self.chars.clear()
            self.subscribed.clear()
            self._intentional_disconnect = False

    def _char(self, name: str):
        if not self._connected():
            raise RuntimeError("NOT_CONNECTED")
        if name in self.chars:
            return self.chars[name]
        identifier = SMP_CHAR if name == "SMP" else uuid(*CHARS[name])
        char = self.client.services.get_characteristic(identifier)
        if char is not None:
            self.chars[name] = char
        return char

    def _required(self, name: str):
        char = self._char(name)
        if char is None:
            raise RuntimeError("GATT_CHARACTERISTIC " + name)
        return char

    def _notify(self, name: str):
        client = self.client
        def callback(_sender, payload: bytearray) -> None:
            if client is not self.client:
                return
            raw = bytes(payload)
            if name == "CMD_TX" and len(raw) == 1 and raw[0] in (5, 6):
                if self.auth_reply is not None and not self.auth_reply.done():
                    self.auth_reply.set_result(raw[0])
            self._line(f"{NOTIFICATIONS[name]} {raw.hex().upper()}")
        return callback

    async def _subscribe(self, name: str) -> None:
        if name not in self.subscribed:
            await self.client.start_notify(self._required(name), self._notify(name))
            self.subscribed.add(name)

    async def _unsubscribe(self, name: str) -> None:
        if name in self.subscribed:
            await self.client.stop_notify(self._required(name))
            self.subscribed.remove(name)

    async def _connect(self) -> None:
        if self._connected():
            raise RuntimeError("ALREADY_CONNECTED")
        await self._disconnect()
        if self.target:
            device = await BleakScanner.find_device_by_address(self.target, timeout=4)
        else:
            device = await BleakScanner.find_device_by_filter(
                lambda device, advertisement: (advertisement.local_name or device.name or "").startswith("Joya"),
                timeout=4)
        if device is None:
            raise RuntimeError("TARGET_NOT_FOUND; usá SCAN y luego MAC <UUID> si hay varias Joya")
        client = BleakClient(device, disconnected_callback=self._disconnected, timeout=8)
        try:
            await client.connect()
            self.client = client
            self.chars.clear()
            if not self.legacy and not all(self._char(name) for name in ("CMD_TX", "CMD", "AUTH")):
                raise RuntimeError("JOYA_GATT_NOT_FOUND")
        except Exception:
            if client.is_connected:
                if self.client is client:
                    await self._disconnect()
                else:
                    await client.disconnect()
            raise
        self._line(f"CONNECTED {device.address} MTU={self._mtu()}")

    async def _write(self, name: str, data: bytes, response: bool = True) -> None:
        char = self._required(name)
        limit = self.client.mtu_size - 3 if response else min(self.client.mtu_size - 3, char.max_write_without_response_size)
        if len(data) > limit:
            raise RuntimeError(f"GATT_MTU: {len(data)} > {limit}")
        await self.client.write_gatt_char(char, data, response=response)

    async def _authenticate(self, app_id: bytes) -> None:
        await self._subscribe("CMD_TX")
        self.auth_reply = self.loop.create_future()
        try:
            await self._write("AUTH", app_id)
            reply = await asyncio.wait_for(self.auth_reply, 5)
        finally:
            self.auth_reply = None
        if reply != 5:
            raise RuntimeError("AUTH_REJECTED" if reply == 6 else "AUTH_TIMEOUT")
        self.authenticated = True

    async def _discover(self, name: str) -> None:
        deadline = self.loop.time() + 10
        not_found = "SMP_NOT_FOUND" if name == "SMP" else "HISTORY_NOT_FOUND"
        while True:
            if not self._connected():
                raise RuntimeError("NOT_CONNECTED")
            if self._char(name) is not None:
                return
            if self.loop.time() >= deadline:
                raise RuntimeError(not_found)
            await asyncio.sleep(0.5)
            # CoreBluetooth can add these services during the same connection.
            # Bleak's public service collection is a snapshot from connect().
            backend = getattr(self.client, "_backend", None)
            if backend is None or not hasattr(backend, "_get_services"):
                raise RuntimeError("BLEAK_SERVICE_REFRESH_UNSUPPORTED")
            old_services = backend.services
            backend.services = None
            try:
                await asyncio.wait_for(backend._get_services(), timeout=max(0.1, deadline - self.loop.time()))
            except asyncio.TimeoutError as exc:
                backend.services = old_services
                raise RuntimeError(not_found) from exc
            except Exception:
                backend.services = old_services
                raise
            self.chars.clear()

    async def _command(self, command: str) -> None:
        verb, _, args = command.partition(" ")
        verb, args = verb.upper(), args.strip()
        try:
            if verb == "STATUS":
                self._line(f"STATUS CONNECTED={int(self._connected())} AUTH={int(self.authenticated)} "
                           f"SMP={int(self.smp_ready)} MTU={self._mtu()}")
            elif verb == "SCAN":
                devices = await BleakScanner.discover(timeout=4)
                for device in devices:
                    self._line(f"SCAN {device.address} {device.name or ''}")
                self._line("OK SCAN")
            elif verb == "MAC":
                target = self.normalize_device(args)
                await self._disconnect()
                self.target = target
                self._line("OK MAC " + target)
            elif verb == "APPID":
                candidate = bytes.fromhex(args)
                if len(candidate) != 16:
                    raise RuntimeError("APPID_FORMAT")
                self.app_id = candidate
                self.authenticated = self.smp_ready = False
                self._line("OK APPID")
            elif verb == "LEGACY":
                if args not in ("ON", "OFF"):
                    raise RuntimeError("LEGACY_MODE")
                await self._disconnect()
                self.legacy = args == "ON"
                self._line("OK LEGACY_" + args)
            elif verb == "CONNECT":
                await self._connect()
            elif verb == "DISCONNECT":
                await self._disconnect()
                self._line("OK DISCONNECTED")
            elif verb == "AUTH":
                if not self.authenticated:
                    await self._authenticate(self.app_id)
                self._line("OK AUTH")
            elif verb in ("ENABLE", "DISABLE", "ENABLE_HISTORY", "DISABLE_HISTORY"):
                if (verb.endswith("HISTORY") or not self.legacy) and not self.authenticated:
                    raise RuntimeError("NOT_AUTHENTICATED")
                code = {"ENABLE": 0x70, "DISABLE": 0x71,
                        "ENABLE_HISTORY": 0x74, "DISABLE_HISTORY": 0x75}[verb]
                await self._write("CMD", bytes([code]))
                if verb == "DISABLE":
                    self.smp_ready = False
                elif verb == "DISABLE_HISTORY":
                    self.history_ready = False
                self._line("OK " + {"ENABLE": "ENABLE_SENT", "DISABLE": "DISABLE_SENT",
                                    "ENABLE_HISTORY": "HISTORY_ENABLE_SENT",
                                    "DISABLE_HISTORY": "HISTORY_DISABLE_SENT"}[verb])
            elif verb == "DISCOVER":
                await self._discover("SMP")
                await self._subscribe("SMP")
                self.smp_ready = True
                self._line(f"OK SMP_READY MTU={self._mtu()}")
            elif verb == "DISCOVER_HISTORY":
                for name in ("HISTORY_INFO", "HISTORY_CTRL", "HISTORY_DATA"):
                    await self._discover(name)
                await self._subscribe("HISTORY_DATA")
                self.history_ready = True
                self._line(f"OK HISTORY_READY MTU={self._mtu()}")
            elif verb == "SMP":
                if not self.smp_ready:
                    raise RuntimeError("SMP_NOT_READY")
                packet = bytes.fromhex(args)
                if len(packet) < 8 or packet[0] not in (0, 2) or len(packet) != 8 + int.from_bytes(packet[2:4], "big"):
                    raise RuntimeError("SMP_HEADER")
                try:
                    await self._write("SMP", packet, response=False)
                except Exception:
                    self.smp_ready = False
                    raise
                self._line("OK SMP_SENT")
            elif verb == "STATE":
                if not self.smp_ready:
                    raise RuntimeError("SMP_NOT_READY")
                packet = bytes((0, 0, 0, 1, 0, 1, self._state_seq, 0, 0xA0))
                self._state_seq = (self._state_seq + 1) & 255
                await self._write("SMP", packet, response=False)
                self._line("OK SMP_SENT")
            elif verb == "GATT_WRITE":
                name, _, hexdata = args.partition(" ")
                payload = bytes.fromhex(hexdata)
                if name == "AUTH":
                    if len(payload) != 16:
                        raise RuntimeError("APPID_FORMAT")
                    await self._authenticate(payload)
                    self.app_id = payload
                else:
                    await self._write(name, payload)
                self._line("OK GATT_WRITE " + name)
            elif verb == "GATT_READ":
                # CoreBluetooth delivers reads and notifications through the
                # same callback. DIAG can emit both while it is subscribed.
                was_subscribed = args == "DIAG" and args in self.subscribed
                if was_subscribed:
                    await self._unsubscribe(args)
                try:
                    payload = bytes(await self.client.read_gatt_char(self._required(args)))
                finally:
                    if was_subscribed and self._connected():
                        await self._subscribe(args)
                self._line(f"GATT_VALUE {args} {payload.hex().upper() if payload else 'EMPTY'}")
            elif verb in ("GATT_SUB", "GATT_UNSUB"):
                if args not in NOTIFICATIONS or args == "SMP":
                    raise RuntimeError("GATT_CHARACTERISTIC")
                if verb == "GATT_SUB":
                    await self._subscribe(args)
                else:
                    await self._unsubscribe(args)
                self._line(f"OK {verb} {args}")
            else:
                raise RuntimeError("UNKNOWN_COMMAND")
        except (ValueError, KeyError) as exc:
            self._line("ERR ARGUMENT " + str(exc).replace("\n", " "))
        except Exception as exc:
            self._line("ERR " + str(exc).replace("\n", " "))


if __name__ == "__main__":
    if sys.platform != "darwin":
        sys.exit("joya_console_mac.py requiere macOS y CoreBluetooth")
    raise SystemExit(joya_console.main(port_factory=BlePort))
