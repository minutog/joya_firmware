#!/usr/bin/env python3
"""Deterministic Linux trial fixture; no Joya, bridge or PPK2 required."""
from __future__ import annotations
import csv
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import sys
import struct

BASE = datetime(2026, 12, 11, 12, 0, 0, tzinfo=timezone.utc)
BOOT1 = 0xA1B2C3D4
BOOT2 = 0xB2C3D4E5
DEVICE = 'SYNTHETIC_JOYA'


def generate(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    from diag_history_client import TimeReferences, decorate
    from diagnostic_session import FIELDS, EVENT_FIELDS, REFERENCE_FIELDS
    refs = TimeReferences()
    refs.receive_a2(bytes([0xA2]) + (15000).to_bytes(4, 'little') + BOOT1.to_bytes(4, 'little'),
                    BASE + timedelta(seconds=15.3))
    refs.receive_a2(bytes([0xA2]) + (5000).to_bytes(4, 'little') + BOOT2.to_bytes(4, 'little'),
                    BASE + timedelta(seconds=100.3))
    events = [
        (BOOT1, 1, 1000, 1, 0, 0x02050200),
        (BOOT1, 2, 5000, 21, 1, 0),
        (BOOT1, 3, 10000, 16, 0, 0),
        (BOOT1, 4, 10020, 21, 2, 0),
        (BOOT1, 5, 11000, 20, 1, 0),
        (BOOT1, 6, 20000, 34, 0x43, 0),  # Follow me received, NOT motor start.
        (BOOT1, 7, 20020, 35, 5, 0),    # ACK notification.
        (BOOT1, 8, 30000, 34, 0x74, 0),
        (BOOT1, 9, 33000, 34, 0x75, 0),
        (BOOT1, 10, 45000, 34, 0x45, 0), # Friend Routine, same friend-message pattern.
        (BOOT1, 11, 55000, 36, 1, 0),   # Routine activation.
        (BOOT1, 12, 70000, 34, 0x43, 0),# Second Follow me, clock drift reference.
        (BOOT1, 13, 70020, 35, 5, 0),
        (BOOT1, 14, 80000, 34, 0x74, 0),
        (BOOT1, 15, 82000, 34, 0x75, 0),
        (BOOT1, 16, 90500, 48, 0, 0),  # Diagnostic completed after its pulse.
        (BOOT1, 17, 94500, 5, 0, 0),
        (BOOT2, 1, 500, 1, 0, 0x02050200),
        (BOOT2, 2, 5000, 21, 1, 0),
        (BOOT2, 3, 6000, 16, 0, 0),
        (BOOT2, 4, 7000, 20, 1, 0),
        (BOOT2, 5, 10000, 34, 0x43, 0),
        (BOOT2, 6, 10020, 35, 5, 0),
    ]
    records=[]
    for boot, seq, uptime, event_id, arg16, arg32 in events:
        authenticated = uptime >= (7000 if boot == BOOT2 else 11000)
        state = 6 if authenticated else 5
        context = 0x14 if authenticated else 0x10
        records.append(dict(device_id=DEVICE, boot_id=boot, seq=seq,
            uptime_ms=uptime, event_id=event_id, battery_mv=2950,
            fsm_state=state, context=context, arg16=arg16, arg32=arg32,
            raw_hex=struct.pack('<IIHHBBHI',seq,uptime,event_id,2950,
                state,context,arg16,arg32).hex()))
    decorate(records, refs)
    with (directory/'diagnostics.csv').open('w', newline='', encoding='utf-8') as file:
        writer=csv.DictWriter(file,fieldnames=FIELDS,extrasaction='ignore')
        writer.writeheader(); writer.writerows(records)
    tool_events = [
        (0,'session_start','Ensayo sintético'),
        (10,'connection','Conexión BLE'),
        (11,'authentication','APP_ID aceptado'),
        (19.8,'manual_marker','Follow me 1'),
        (30,'download_start','Descarga 1'),
        (33,'download_end','12 registros'),
        (69.8,'manual_marker','Follow me 2'),
        (80,'download_start','Descarga 2'),
        (82,'download_end','5 registros'),
        (95,'disconnection','Reinicio simulado'),
        (101,'connection','Reconexión'),
        (102,'authentication','Nueva autenticación'),
        (119,'session_end','Fin de ensayo'),
    ]
    with (directory/'tool_events.csv').open('w',newline='',encoding='utf-8') as file:
        writer=csv.DictWriter(file,fieldnames=EVENT_FIELDS); writer.writeheader()
        for sec, name, description in tool_events:
            writer.writerow(dict(utc=(BASE+timedelta(seconds=sec)).isoformat(),
                host_monotonic_s=100000+sec,event=name,description=description,device_id=DEVICE))
    with (directory/'a2_references.csv').open('w',newline='',encoding='utf-8') as file:
        writer=csv.DictWriter(file,fieldnames=REFERENCE_FIELDS); writer.writeheader()
        for boot, uptime, sec in ((BOOT1,15000,15.3),(BOOT2,5000,100.3)):
            writer.writerow(dict(utc=(BASE+timedelta(seconds=sec)).isoformat(),
                host_monotonic_s=100000+sec,device_id=DEVICE,boot_id=boot,uptime_ms=uptime))
    # Numeric seconds are Unix UTC. The current trace is synthetic, not a Nordic export.
    # Small deterministic jitter makes sampling intervals irregular but strictly increasing.
    pulses=[(20.08,.20),(45.08,.20),(55.05,.20),(70.085,.20),
            (89.90,.35),(105.08,.20)]
    with (directory/'synthetic_current.csv').open('w',newline='',encoding='utf-8') as file:
        writer=csv.writer(file); writer.writerow(('time_unix_s','current_mA'))
        for index in range(12001):
            relative=index*.01 + ((index%7)-3)*.0001
            if relative < 0: relative=0
            current=.06 if relative < 10 or 95 <= relative < 101 else .85
            if 30 <= relative <= 33 or 80 <= relative <= 82: current+=2.4
            for start,duration in pulses:
                if start <= relative < start+duration: current+=18.0
            current += .015*math.sin(index*.027)
            writer.writerow((f'{BASE.timestamp()+relative:.6f}',f'{current:.5f}'))
    manifest=dict(base_utc=BASE.isoformat(),device_id=DEVICE,
        boot_ids=[BOOT1,BOOT2],
        first_reference=dict(boot_id=BOOT1,joya_ms=20000,ppk_unix_s=BASE.timestamp()+20.08),
        second_reference=dict(boot_id=BOOT1,joya_ms=70000,ppk_unix_s=BASE.timestamp()+70.085),
        post_reboot_reference=dict(boot_id=BOOT2,joya_ms=10000,ppk_unix_s=BASE.timestamp()+105.08),
        downloads_unix_s=[[BASE.timestamp()+30,BASE.timestamp()+33],
                          [BASE.timestamp()+80,BASE.timestamp()+82]],
        note='Valores sintéticos; COMMAND_RX precede al motor por ~80 ms.')
    (directory/'fixture_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')


if __name__ == '__main__':
    directory=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'synthetic_trial'
    generate(directory)
    print(directory)
