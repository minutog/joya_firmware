"""Platform selection for the shared energy trial interface.

Both transports expose readline/write/flush/close to the shared OtaClient.
"""
from __future__ import annotations

import sys


def transport_kind(platform: str | None = None) -> str:
    return 'corebluetooth' if (platform or sys.platform) == 'darwin' else 'bridge'


def normalize_device(value: str, kind: str) -> str:
    if kind == 'corebluetooth':
        from joya_console_mac import BlePort
        return BlePort.normalize_device(value)
    from joya_console import normalize_mac
    return normalize_mac(value)


def open_transport(kind: str, port_name: str = '', baud: int = 115200):
    if kind == 'corebluetooth':
        from joya_console_mac import BlePort
        return BlePort()
    if kind == 'bridge':
        import serial
        return serial.Serial(port_name, baud, timeout=.2, write_timeout=2)
    raise ValueError(f'Transporte desconocido: {kind}')
