"""Hexadecimal payloads for exact Commands RX writes."""
import re


def parse_raw_hex(value: str) -> bytes:
    """Accept contiguous pairs or whitespace-separated pairs, with optional 0x."""
    text = value.strip()
    if not text:
        raise ValueError('Ingresá al menos un byte hexadecimal')
    if re.search(r'\s', text):
        tokens = text.split()
        if not all(re.fullmatch(r'(?:0[xX])?[0-9a-fA-F]{2}', token) for token in tokens):
            raise ValueError('Formato hexadecimal inválido; usá pares de dígitos')
        return bytes(int(token, 16) for token in tokens)
    text = re.sub(r'^0[xX]', '', text)
    if not re.fullmatch(r'(?:[0-9a-fA-F]{2})+', text):
        raise ValueError('Formato hexadecimal inválido; usá pares de dígitos')
    return bytes.fromhex(text)


def send_raw(ota, value: str, session=None) -> bytes:
    payload = parse_raw_hex(value)
    # One GATT write: no protocol headers, length inference or terminators.
    ota.bridge_command(f'GATT_WRITE CMD {payload.hex().upper()}', ('OK GATT_WRITE CMD',))
    if session:
        session.event('raw_tx', payload.hex().upper())
    return payload
