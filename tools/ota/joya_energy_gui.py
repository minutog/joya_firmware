#!/usr/bin/env python3
"""Shared Linux/macOS energy trial GUI. Communication lives in a worker thread."""
from __future__ import annotations
import csv
import hashlib
from datetime import datetime
from pathlib import Path
import queue
import re
import threading
import time

import serial
from serial.tools import list_ports
from PySide6 import QtCore, QtWidgets
import pyqtgraph as pg

from joya_console import OtaClient, SmpAssembler, StateWatch, reader, printable
from energy_transport import transport_kind, normalize_device, open_transport
from diag_history_client import HistoryClient, TimeReferences
from diagnostic_session import DiagnosticSession, HistoryCollector
from raw_commands import send_raw
from energy_analysis import PpkMeasurements, Synchronization, enrich_energy, columns


def port_choices(ports, show_all=False):
    """Prioritize USB bridges while keeping other external ports discoverable."""
    items = list(ports)
    preferred = lambda p: p.device.startswith(('/dev/ttyUSB', '/dev/ttyACM'))
    visible = [p for p in items if show_all or not p.device.startswith('/dev/ttyS')]
    return sorted(visible, key=lambda p: (not preferred(p), p.device))


class Signals(QtCore.QObject):
    message = QtCore.Signal(str)
    state = QtCore.Signal(dict)
    records = QtCore.Signal(list)
    download = QtCore.Signal(str, int)
    plot_ready = QtCore.Signal(int, object)
    metrics_ready = QtCore.Signal(object)
    peaks_ready = QtCore.Signal(object)
    device_found = QtCore.Signal(str)
    ota_progress = QtCore.Signal(int, int, int)
    ota_images = QtCore.Signal(list)
    ota_busy = QtCore.Signal(bool)


class Worker(threading.Thread):
    def __init__(self, port_name, baud, signals, kind=None):
        super().__init__(daemon=True)
        self.port_name, self.baud, self.signals = port_name, baud, signals
        self.requests = queue.Queue()
        self.stop = threading.Event()
        self.session = None
        self.collector = None
        self.device = 'UNKNOWN'
        self.kind = kind or transport_kind()
        self.cancel_upload = threading.Event()
        self.ota_active = False

    def submit(self, name, *args):
        self.requests.put((name, args))

    def run(self):
        try:
            port = open_transport(self.kind, self.port_name, self.baud)
            events = queue.Queue()
            watch = StateWatch()
            assembler = SmpAssembler(lambda op, group, seq, cmd, body:
                                     events.put(('smp', (op, group, seq, cmd, body))))
            class Output:
                def show(_, line):
                    self.signals.message.emit(line)
                    if self.session and line.startswith('RX JOYA: '):
                        self.session.event('raw_rx', line.split(': ', 1)[1].replace(' ', ''))
                    if line.startswith('< SCAN '):
                        self.signals.device_found.emit(line.split()[2])
            class References(TimeReferences):
                def receive_a2(refs, payload, received_at):
                    boot, uptime = super().receive_a2(payload, received_at)
                    if self.session:
                        self.session.reference(boot, uptime, received_at, time.monotonic())
                    return boot, uptime
            references = References()
            ota = OtaClient(port, events, watch, assembler)
            history = HistoryClient(ota, references)
            reader_thread = threading.Thread(target=reader,
                args=(port, self.stop, assembler, Output(), watch, events, references), daemon=True)
            reader_thread.start()
            lock = threading.RLock()
            reported_download = None
            while not self.stop.is_set():
                try:
                    name, args = self.requests.get(timeout=.3)
                except queue.Empty:
                    name = None
                try:
                    if name == 'quit':
                        break
                    if name == 'session_start':
                        if not args[0].strip():
                            raise ValueError('Elegí un directorio de ensayo')
                        if self.device == 'UNKNOWN':
                            raise ValueError('Elegí un dispositivo antes de iniciar la sesión')
                        if self.session:
                            self.session.close()
                        self.session = DiagnosticSession(Path(args[0]), self.device)
                        self.collector = HistoryCollector(ota, history, self.session, lock)
                    elif name == 'session_end':
                        if self.session:
                            self.session.close()
                        self.session = self.collector = None
                    elif name == 'configure':
                        if not self.collector:
                            raise ValueError('Iniciá una sesión primero')
                        self.collector.configure(*args)
                    elif name == 'marker':
                        if self.session:
                            self.session.event('manual_marker', args[0])
                    elif name == 'download':
                        if not self.collector:
                            raise ValueError('Iniciá una sesión primero')
                        count = self.collector.tick(manual=True)
                        self.signals.download.emit(self.collector.last_download_utc or '', count)
                        with self.session.history_path.open(newline='') as file:
                            self.signals.records.emit(list(csv.DictReader(file))[-500:])
                    elif name == 'history_reset':
                        self.signals.message.emit(str(history.reset()))
                    elif name == 'scan':
                        ota.send_line('SCAN')
                    elif name == 'mac':
                        if self.session:
                            raise ValueError('Finalizá la sesión antes de cambiar de dispositivo')
                        self.device = normalize_device(args[0], self.kind)
                        ota.set_mac(self.device)
                    elif name == 'connect':
                        ota.connect()
                        if self.session: self.session.event('connection')
                        if self.collector: self.collector._connected = True
                    elif name == 'disconnect':
                        ota.disconnect()
                        if self.session: self.session.event('disconnection')
                        if self.collector: self.collector._connected, self.collector._authenticated = False, False
                    elif name == 'auth':
                        ota.bridge_command('AUTH', ('OK AUTH',))
                        ota.ensure_diagnostics_subscription()
                        if self.session: self.session.event('authentication')
                        if self.collector: self.collector._connected, self.collector._authenticated = True, True
                    elif name == 'status':
                        self.signals.state.emit(ota.status_fields())
                    elif name in ('ota_upload', 'ota_list', 'ota_test', 'ota_confirm', 'ota_reset'):
                        self.ota_active = True
                        self.signals.ota_busy.emit(True)
                        try:
                            if name == 'ota_upload':
                                self.signals.message.emit(f'UPLOAD: {args[0]}')
                                ota.upload(Path(args[0]),
                                    progress=lambda offset, total, accepted: self.signals.ota_progress.emit(offset, total, accepted),
                                    cancel=self.cancel_upload.is_set)
                            elif name == 'ota_list':
                                state = ota.state(ota.ready())
                                self.signals.ota_images.emit(state.get('images', []))
                                self.signals.message.emit('IMAGE LIST: ' + printable(state))
                            elif name == 'ota_test': ota.test()
                            elif name == 'ota_confirm': ota.confirm()
                            elif name == 'ota_reset': ota.reset()
                            self.signals.message.emit(f'{name.upper()} completado')
                            if name not in ('ota_list', 'ota_reset'):
                                state = ota.state(ota.ready())
                                self.signals.ota_images.emit(state.get('images', []))
                        finally:
                            self.ota_active = False
                            self.signals.ota_busy.emit(False)
                    elif name == 'raw':
                        payload = send_raw(ota, args[0], self.session)
                        self.signals.message.emit(f'RAW TX {payload.hex().upper()}')
                    elif name == 'command':
                        command = args[0].strip()
                        verb, _, arg = command.partition(' ')
                        verb = verb.upper()
                        if verb == 'UPLOAD': ota.upload(Path(arg.strip('"')))
                        elif verb == 'TEST': ota.test()
                        elif verb == 'RESET': ota.reset()
                        elif verb == 'CONFIRM': ota.confirm()
                        elif verb == 'STATE': ota.state(ota.ready())
                        elif verb == 'HISTORY_INFO': self.signals.message.emit(str(history.info()))
                        elif verb == 'HISTORY_SHOW': self.signals.records.emit(history.show(int(arg,0) if arg else None))
                        elif verb == 'HISTORY_REPORT_INFO': self.signals.message.emit(str(history.report_info()))
                        elif verb == 'HISTORY_REPORT_SHOW':
                            meta, records = history.report_show()
                            self.signals.message.emit(str(meta)); self.signals.records.emit(records)
                        elif verb == 'HISTORY_REPORT_DOWNLOAD':
                            format_name, path = arg.split(maxsplit=1)
                            meta, records = history.report_download(Path(path),format_name.lower())
                            self.signals.message.emit(f"Informe {meta['report_id']}: {len(records)} registros")
                        elif verb == 'HISTORY_REPORT_CONFIRM': history.report_confirm()
                        elif verb == 'HISTORY_DOWNLOAD':
                            parts=arg.split()
                            confirm='--confirm' in parts
                            parts=[p for p in parts if p!='--confirm']
                            start=int(parts.pop(0),0) if len(parts)==3 else None
                            if len(parts)!=2: raise ValueError('HISTORY_DOWNLOAD [seq] csv|json <ruta> [--confirm]')
                            records=history.download(Path(parts[1]),parts[0].lower(),start,confirm)
                            self.signals.records.emit(records)
                        elif verb == 'HISTORY_CONFIRM': history.confirm(int(arg,0))
                        elif verb == 'HISTORY_CANCEL': history.cancel()
                        elif verb == 'HISTORY_RESET':
                            raise ValueError('Confirmá HISTORY_RESET en el diálogo de la interfaz')
                        elif verb == 'HISTORY_ENABLE': history.enable()
                        elif verb == 'HISTORY_DISABLE': history.disable()
                        elif verb == 'HISTORY_SYNC': self.signals.message.emit(str(history.sync(int(arg,0) if arg else None)))
                        elif verb == 'MAC':
                            if self.session: raise ValueError('Finalizá la sesión antes de cambiar de dispositivo')
                            self.device=normalize_device(arg, self.kind); ota.set_mac(self.device)
                        elif verb == 'CONNECT':
                            ota.connect()
                            if self.session: self.session.event('connection')
                            if self.collector: self.collector._connected = True
                        elif verb == 'DISCONNECT':
                            ota.disconnect()
                            if self.session: self.session.event('disconnection')
                            if self.collector: self.collector._connected, self.collector._authenticated = False, False
                        elif verb == 'AUTH':
                            ota.bridge_command('AUTH',('OK AUTH',)); ota.ensure_diagnostics_subscription()
                            if self.session: self.session.event('authentication')
                            if self.collector: self.collector._connected, self.collector._authenticated = True, True
                        elif verb == 'STATUS': self.signals.state.emit(ota.status_fields())
                        elif verb == 'ENABLE': ota.bridge_command('ENABLE',('OK ENABLE_SENT','OK SMP_ALREADY_READY'))
                        elif verb == 'DISABLE': ota.disable()
                        elif verb == 'DISCOVER': ota.bridge_command('DISCOVER',('OK SMP_READY',))
                        elif verb == 'LEGACY': ota.set_legacy(arg.upper()=='ON')
                        elif verb in ('RAW', 'TX_CMD'):
                            payload = send_raw(ota, arg, self.session)
                            self.signals.message.emit(f'RAW TX {payload.hex().upper()}')
                        elif verb in ('TX_AUTH','TX_NAME'):
                            target={'TX_AUTH':'AUTH','TX_CMD':'CMD','TX_NAME':'NAME'}[verb]
                            payload=arg.encode() if target=='NAME' else bytes.fromhex(re.sub(r'[\s:\-]','',arg))
                            ota.bridge_command(f'GATT_WRITE {target} {payload.hex().upper()}',
                                               (f'OK GATT_WRITE {target}',))
                            if target == 'AUTH':
                                ota.ensure_diagnostics_subscription()
                                if self.session: self.session.event('authentication')
                                if self.collector: self.collector._connected, self.collector._authenticated = True, True
                        elif verb in ('READ_NAME','READ_DIAG'):
                            target=verb[5:]
                            ota.bridge_command(f'GATT_READ {target}',(f'GATT_VALUE {target} ',))
                        elif verb.startswith(('SUBSCRIBE_','UNSUBSCRIBE_')):
                            target={'cmd':'CMD_TX','diag':'DIAG','battery':'BATTERY',
                                    'battery_measurement':'BATTERY_MEASUREMENT'}[verb.split('_',1)[1].lower()]
                            bridge_verb='GATT_SUB' if verb.startswith('SUBSCRIBE_') else 'GATT_UNSUB'
                            ota.bridge_command(f'{bridge_verb} {target}',(f'OK {bridge_verb} {target}',))
                        else: ota.send_line(command)
                    if self.collector and name is None and not self.ota_active:
                        count = self.collector.tick()
                        if self.collector.last_download_utc and self.collector.last_download_utc != reported_download:
                            reported_download = self.collector.last_download_utc
                            self.signals.download.emit(self.collector.last_download_utc, count)
                            if count:
                                with self.session.history_path.open(newline='') as file:
                                    self.signals.records.emit(list(csv.DictReader(file))[-500:])
                except Exception as exc:
                    self.signals.message.emit(f'Error: {exc}')
                    if self.session:
                        self.session.event('communication_error', str(exc))
            if self.session: self.session.close()
            self.stop.set()
            reader_thread.join(2)
            port.close()
        except Exception as exc:
            self.signals.message.emit(f'Error de puerto: {exc}')


class Window(QtWidgets.QMainWindow):
    def __init__(self, kind=None):
        super().__init__()
        self.kind = kind or transport_kind()
        self.devices = []
        self.setWindowTitle('Joya · ensayo energético')
        self.resize(1250, 850)
        self.signals = Signals()
        self.signals.message.connect(self.log)
        self.signals.state.connect(lambda s: self.status.setText(str(s)))
        self.signals.records.connect(self.show_records)
        self.signals.download.connect(self.downloaded)
        self.signals.plot_ready.connect(self.render_plot)
        self.signals.metrics_ready.connect(self.render_metrics)
        self.signals.peaks_ready.connect(self.render_peaks)
        self.signals.device_found.connect(self.device_found)
        self.signals.ota_progress.connect(self.update_ota_progress)
        self.signals.ota_images.connect(self.show_ota_images)
        self.signals.ota_busy.connect(self.set_ota_busy)
        self.worker = None
        self.measurements = None
        self.sync = Synchronization()
        self.records = []
        self.selected_ppk = None
        self.plot_events = []
        self.exclusions = []
        self.plot_generation = 0
        self.import_dir = Path(__file__).resolve().parent / 'examples' / 'synthetic_trial'
        tabs = QtWidgets.QTabWidget()
        self.setCentralWidget(tabs)
        connection = QtWidgets.QWidget(); tabs.addTab(connection, 'Conexión y comandos')
        diagnostic = QtWidgets.QWidget(); tabs.addTab(diagnostic, 'Diagnóstico')
        analysis = QtWidgets.QWidget(); tabs.addTab(analysis, 'Análisis energético')
        ota_tab = QtWidgets.QWidget(); tabs.addTab(ota_tab, 'OTA')
        self.connection_widget, self.diagnostic_widget = connection, diagnostic
        c = QtWidgets.QVBoxLayout(connection)
        row = QtWidgets.QHBoxLayout(); c.addLayout(row)
        self.port = QtWidgets.QLineEdit(); self.port.setPlaceholderText('Seleccioná un puerto serie'); row.addWidget(self.port)
        self.ports_button = QtWidgets.QPushButton('Puertos'); row.addWidget(self.ports_button)
        self.ports_button.clicked.connect(self.choose_port)
        self.open_button = QtWidgets.QPushButton('Abrir puerto'); row.addWidget(self.open_button)
        self.open_button.clicked.connect(self.open_port)
        if self.kind == 'corebluetooth':
            self.port.hide(); self.ports_button.hide()
            self.open_button.setText('Iniciar Bluetooth')
        self.mac = QtWidgets.QLineEdit()
        self.mac.setPlaceholderText('UUID CoreBluetooth de Joya' if self.kind == 'corebluetooth' else 'MAC de Joya')
        row.addWidget(self.mac)
        for label, name in [('Escanear','scan'), ('Elegir','mac'), ('Conectar','connect'),
                            ('Desconectar','disconnect'), ('Autenticar','auth'), ('Estado','status')]:
            button = QtWidgets.QPushButton(label); row.addWidget(button)
            button.clicked.connect(lambda _, n=name: self.select_device() if n=='mac' else self.send(n))
        self.status = QtWidgets.QLabel('Sin conexión'); c.addWidget(self.status)
        row = QtWidgets.QHBoxLayout(); c.addLayout(row)
        self.command = QtWidgets.QLineEdit(); self.command.setPlaceholderText('Comando de joya_console, incluido UPLOAD /ruta')
        row.addWidget(self.command)
        button = QtWidgets.QPushButton('Enviar'); row.addWidget(button)
        button.clicked.connect(self.send_command)
        row = QtWidgets.QHBoxLayout(); c.addLayout(row)
        self.raw = QtWidgets.QLineEdit(); self.raw.setPlaceholderText('RAW hex: 46, 0x46, 46 01, 0x46 0x01, 4601')
        row.addWidget(self.raw)
        raw_button = QtWidgets.QPushButton('Enviar RAW'); row.addWidget(raw_button)
        raw_button.clicked.connect(self.send_raw)
        self.raw.returnPressed.connect(self.send_raw)
        self.output = QtWidgets.QPlainTextEdit(); self.output.setReadOnly(True); c.addWidget(self.output)
        o = QtWidgets.QVBoxLayout(ota_tab)
        row = QtWidgets.QHBoxLayout(); o.addLayout(row)
        self.firmware = QtWidgets.QLineEdit(); self.firmware.setReadOnly(True); row.addWidget(self.firmware)
        self.choose_firmware_button = QtWidgets.QPushButton('Archivo .bin'); row.addWidget(self.choose_firmware_button)
        self.choose_firmware_button.clicked.connect(self.choose_firmware)
        self.firmware_info = QtWidgets.QLabel('Sin archivo seleccionado'); self.firmware_info.setWordWrap(True); o.addWidget(self.firmware_info)
        row = QtWidgets.QHBoxLayout(); o.addLayout(row)
        self.ota_buttons = {}
        for label, name in [('Upload','ota_upload'), ('Image List','ota_list'), ('Test','ota_test'),
                            ('Confirm','ota_confirm'), ('Reset','ota_reset')]:
            button = QtWidgets.QPushButton(label); row.addWidget(button)
            button.clicked.connect(lambda _, n=name: self.ota_action(n))
            self.ota_buttons[name] = button
        self.cancel_button = QtWidgets.QPushButton('Cancelar transferencia'); row.addWidget(self.cancel_button)
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_ota)
        self.ota_bar = QtWidgets.QProgressBar(); self.ota_bar.setRange(0, 100); o.addWidget(self.ota_bar)
        self.ota_stats = QtWidgets.QLabel('0 bytes · 0% · 0 B/s · 0 s · restante —'); o.addWidget(self.ota_stats)
        self.images = QtWidgets.QTableWidget(0, 7); self.images.setHorizontalHeaderLabels(
            ['Slot', 'Versión', 'Hash', 'Activo', 'Pendiente', 'Confirmado', 'Arrancable']); o.addWidget(self.images)
        self.ota_log = QtWidgets.QPlainTextEdit(); self.ota_log.setReadOnly(True); o.addWidget(self.ota_log)
        self.ota_started = None
        self.ota_transferring = False
        d = QtWidgets.QVBoxLayout(diagnostic)
        row = QtWidgets.QHBoxLayout(); d.addLayout(row)
        self.directory = QtWidgets.QLineEdit(); self.directory.setPlaceholderText('Elegí un directorio de ensayo'); row.addWidget(self.directory)
        choose = QtWidgets.QPushButton('Directorio'); row.addWidget(choose)
        choose.clicked.connect(self.choose_dir)
        for label, name in [('Iniciar sesión','session_start'), ('Finalizar sesión','session_end')]:
            button = QtWidgets.QPushButton(label); row.addWidget(button)
            button.clicked.connect(lambda _, n=name: self.send(n, self.directory.text()) if n=='session_start' else self.send(n))
        row = QtWidgets.QHBoxLayout(); d.addLayout(row)
        self.auto = QtWidgets.QCheckBox('Descarga periódica'); row.addWidget(self.auto)
        self.interval = QtWidgets.QDoubleSpinBox(); self.interval.setRange(1, 86400); self.interval.setValue(60); self.interval.setSuffix(' s'); row.addWidget(self.interval)
        button = QtWidgets.QPushButton('Aplicar'); row.addWidget(button)
        button.clicked.connect(lambda: self.send('configure', self.auto.isChecked(), self.interval.value()))
        button = QtWidgets.QPushButton('Descargar ahora'); row.addWidget(button)
        button.clicked.connect(lambda: self.send('download'))
        self.last = QtWidgets.QLabel('Sin descargas'); row.addWidget(self.last)
        row = QtWidgets.QHBoxLayout(); d.addLayout(row)
        self.marker = QtWidgets.QLineEdit(); self.marker.setPlaceholderText('Descripción del marcador'); row.addWidget(self.marker)
        button = QtWidgets.QPushButton('Agregar marcador'); row.addWidget(button)
        button.clicked.connect(lambda: self.send('marker', self.marker.text()))
        button = QtWidgets.QPushButton('Exportar CSV'); row.addWidget(button)
        button.clicked.connect(self.export_diagnostics)
        self.filters = []
        row = QtWidgets.QHBoxLayout(); d.addLayout(row)
        for label in ('Evento','FSM','Boot ID'):
            box = QtWidgets.QComboBox(); box.addItem('Todos'); row.addWidget(QtWidgets.QLabel(label)); row.addWidget(box)
            box.currentTextChanged.connect(self.filter_records)
            self.filters.append(box)
        self.table = QtWidgets.QTableWidget(); d.addWidget(self.table)
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_raw_record)
        a = QtWidgets.QVBoxLayout(analysis)
        row = QtWidgets.QHBoxLayout(); a.addLayout(row)
        for label, slot in [('Importar PPK CSV',self.import_ppk), ('Importar diagnóstico',self.import_diag),
                            ('Importar eventos herramienta',self.import_events), ('Guardar sincronización',self.save_sync),
                            ('Cargar sincronización',self.load_sync)]:
            button = QtWidgets.QPushButton(label); row.addWidget(button); button.clicked.connect(slot)
        self.plot = pg.PlotWidget(); self.plot.setLabel('left','Corriente','mA'); self.plot.setLabel('bottom','Tiempo','s'); a.addWidget(self.plot)
        self.plot.scene().sigMouseClicked.connect(self.plot_clicked)
        row = QtWidgets.QHBoxLayout(); a.addLayout(row)
        self.event_filter = QtWidgets.QComboBox(); self.event_filter.addItem('Todos'); row.addWidget(self.event_filter)
        self.event_filter.currentTextChanged.connect(self.draw)
        self.threshold = QtWidgets.QDoubleSpinBox(); self.threshold.setRange(0, 100000); self.threshold.setValue(10); self.threshold.setSuffix(' mA umbral'); row.addWidget(self.threshold)
        button=QtWidgets.QPushButton('Detectar picos'); row.addWidget(button); button.clicked.connect(self.detect_peaks)
        button=QtWidgets.QPushButton('Excluir descargas'); row.addWidget(button); button.clicked.connect(self.exclude_downloads)
        self.event_list = QtWidgets.QListWidget(); self.event_list.setMaximumHeight(110); a.addWidget(self.event_list)
        row = QtWidgets.QHBoxLayout(); a.addLayout(row)
        for label, slot in [('Referencia 1',lambda: self.set_reference(0)),('Referencia 2',lambda: self.set_reference(1)),
                            ('Quitar referencia 1',lambda: self.remove_reference(0)),('Quitar referencia 2',lambda: self.remove_reference(1))]:
            button=QtWidgets.QPushButton(label); row.addWidget(button); button.clicked.connect(slot)
        self.region = pg.LinearRegionItem([0, 1]); self.plot.addItem(self.region)
        row = QtWidgets.QHBoxLayout(); a.addLayout(row)
        self.voltage = QtWidgets.QDoubleSpinBox(); self.voltage.setRange(0,20); self.voltage.setValue(3); self.voltage.setSuffix(' V'); row.addWidget(self.voltage)
        self.usable = QtWidgets.QDoubleSpinBox(); self.usable.setRange(1,100); self.usable.setValue(100); self.usable.setSuffix(' % útil'); row.addWidget(self.usable)
        button=QtWidgets.QPushButton('Excluir intervalo'); row.addWidget(button); button.clicked.connect(self.exclude)
        button=QtWidgets.QPushButton('Calcular'); row.addWidget(button); button.clicked.connect(self.calculate)
        self.results=QtWidgets.QPlainTextEdit(); self.results.setReadOnly(True); self.results.setMaximumHeight(125); a.addWidget(self.results)

    def log(self, message):
        self.output.appendPlainText(message)
        self.ota_log.appendPlainText(message)
    def send(self, *args):
        if self.worker: self.worker.submit(*args)
        else: self.log('Abrí el puerto primero')
    def send_command(self):
        command=self.command.text().strip()
        if self.ota_transferring:
            self.log('Esperá a que termine la transferencia OTA')
            return
        if command.upper()=='HISTORY_RESET':
            answer,ok=QtWidgets.QInputDialog.getText(self,'Borrar historial','Escribí HISTORY_RESET para confirmar')
            if ok and answer=='HISTORY_RESET': self.send('history_reset')
        else:
            self.send('command',command)
    def send_raw(self):
        if self.ota_transferring:
            self.log('Esperá a que termine la transferencia OTA')
            return
        self.send('raw', self.raw.text())
    def open_port(self):
        if self.worker: return
        if self.kind == 'bridge' and not self.port.text().strip():
            self.log('Seleccioná un puerto serie primero')
            return
        self.worker=Worker(self.port.text(),115200,self.signals,self.kind); self.worker.start()
    def device_found(self, device):
        if device not in self.devices:
            self.devices.append(device)
    def select_device(self):
        value = self.mac.text().strip()
        if not value and self.devices:
            value, ok = QtWidgets.QInputDialog.getItem(
                self, 'Dispositivo Joya', 'UUID CoreBluetooth' if self.kind == 'corebluetooth' else 'MAC',
                self.devices, 0, False)
            if not ok: return
            self.mac.setText(value)
        if value: self.send('mac', value)
        else: self.log('Escaneá o ingresá el identificador del dispositivo')
    def choose_port(self):
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle('Puerto serie')
        layout = QtWidgets.QVBoxLayout(dialog)
        combo = QtWidgets.QComboBox(); combo.setEditable(True); layout.addWidget(combo)
        show_all = QtWidgets.QCheckBox('Mostrar todos los puertos'); layout.addWidget(show_all)
        refresh = QtWidgets.QPushButton('Actualizar lista'); layout.addWidget(refresh)
        def update():
            current = combo.currentData() or combo.currentText().strip() or self.port.text().strip()
            combo.clear()
            for item in port_choices(list_ports.comports(), show_all.isChecked()):
                description = item.description if item.description and item.description != 'n/a' else ''
                combo.addItem(f'{item.device} — {description}' if description else item.device, item.device)
            if current:
                index = combo.findData(current)
                if index >= 0: combo.setCurrentIndex(index)
                else: combo.setEditText(current)
        refresh.clicked.connect(update); show_all.toggled.connect(update)
        update()
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); layout.addWidget(buttons)
        if dialog.exec():
            value = combo.currentData() if combo.currentText() == combo.itemText(combo.currentIndex()) else combo.currentText().strip()
            if value: self.port.setText(value)

    def choose_firmware(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, 'Firmware MCUboot', '', 'Firmware (*.bin)')
        if not path: return
        file = Path(path)
        try:
            size = file.stat().st_size
            with file.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        except OSError as exc:
            self.log(f'Error de archivo: {exc}')
            return
        self.firmware.setText(path)
        self.firmware_info.setText(f'{file.name} · {size} bytes · SHA-256 {digest}')

    def ota_action(self, name):
        if self.ota_transferring: return
        if not self.worker:
            self.log('Abrí el puerto primero')
            return
        if name == 'ota_upload':
            path = self.firmware.text()
            if not path:
                self.log('Elegí un archivo .bin primero')
                return
            self.ota_started = None
            if self.worker: self.worker.cancel_upload.clear()
            self.ota_bar.setValue(0)
            self.ota_stats.setText('Preparando transferencia…')
            self.ota_operation = name
            self.set_ota_busy(True)
            self.send(name, path)
        else:
            self.ota_operation = name
            self.set_ota_busy(True)
            self.send(name)

    def cancel_ota(self):
        if self.worker and self.ota_transferring:
            self.worker.cancel_upload.set()
            self.log('Cancelación solicitada; se detendrá tras la respuesta del bloque actual')

    def set_ota_busy(self, busy):
        self.ota_transferring = busy
        for button in self.ota_buttons.values(): button.setEnabled(not busy)
        self.choose_firmware_button.setEnabled(not busy)
        self.cancel_button.setEnabled(busy and self.ota_operation == 'ota_upload' and self.worker is not None)
        self.command.setEnabled(not busy)
        self.connection_widget.setEnabled(not busy)
        self.diagnostic_widget.setEnabled(not busy)

    def update_ota_progress(self, offset, total, accepted):
        if self.ota_started is None:
            self.ota_started = time.monotonic()
        percentage = round(100 * offset / total) if total else 0
        elapsed = max(0, time.monotonic() - self.ota_started) if self.ota_started else 0
        speed = accepted / elapsed if elapsed else 0
        remaining = (total - offset) / speed if speed else None
        self.ota_bar.setValue(percentage)
        remaining_text = f'{remaining:.1f} s' if remaining is not None else '—'
        self.ota_stats.setText(f'{offset}/{total} bytes · {percentage}% · {speed:.1f} B/s · '
                               f'{elapsed:.1f} s · restante {remaining_text}')

    def show_ota_images(self, images):
        self.images.setRowCount(len(images))
        for row, item in enumerate(images):
            values = [item.get('slot', ''), item.get('version', ''), printable(item.get('hash', '')),
                      item.get('active', ''), item.get('pending', ''), item.get('confirmed', ''), item.get('bootable', '')]
            for column, value in enumerate(values):
                self.images.setItem(row, column, QtWidgets.QTableWidgetItem(str(value)))
    def choose_dir(self):
        path=QtWidgets.QFileDialog.getExistingDirectory(self,'Directorio de ensayo',
                                                        self.directory.text() or str(Path.home()))
        if path: self.directory.setText(path)
    def downloaded(self, utc, count): self.last.setText(f'{utc} · {count} nuevos')
    def show_records(self, records):
        self.records=records
        for box, key in zip(self.filters,('event_name','fsm_name','boot_id')):
            current=box.currentText(); box.blockSignals(True); box.clear(); box.addItem('Todos')
            box.addItems(sorted({str(r.get(key,'')) for r in records})); box.setCurrentText(current); box.blockSignals(False)
        self.filter_records(); self.refresh_events()
    def filter_records(self):
        keys=('event_name','fsm_name','boot_id')
        rows=[r for r in self.records if all(box.currentText()=='Todos' or str(r.get(key,''))==box.currentText()
                 for box,key in zip(self.filters,keys))]
        fields=('datetime_utc','event_name','arguments','fsm_name','context_description','battery_display','boot_id','seq','uptime_ms')
        self.table.setColumnCount(len(fields)); self.table.setHorizontalHeaderLabels(fields); self.table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,key in enumerate(fields):
                item = QtWidgets.QTableWidgetItem(str(r.get(key,'')))
                item.setToolTip('\n'.join(f'{k}: {v}' for k, v in r.items()))
                self.table.setItem(i,j,item)
    def show_raw_record(self, position):
        item = self.table.itemAt(position)
        if item is not None:
            QtWidgets.QMessageBox.information(self, 'Registro completo', item.toolTip())
    def export_diagnostics(self):
        if not self.directory.text().strip(): return
        source=Path(self.directory.text())/'diagnostics.csv'
        if not source.exists(): return
        target,_=QtWidgets.QFileDialog.getSaveFileName(self,'Exportar CSV',str(source),'CSV (*.csv)')
        if target: Path(target).write_bytes(source.read_bytes())
    def import_diag(self):
        path,_=QtWidgets.QFileDialog.getOpenFileName(self,'Diagnóstico CSV',str(self.import_dir),'CSV (*.csv)')
        if path:
            self.import_dir=Path(path).parent
            with open(path,newline='') as f: self.show_records(list(csv.DictReader(f)))
    def import_events(self):
        path,_=QtWidgets.QFileDialog.getOpenFileName(self,'Eventos de herramienta',str(self.import_dir),'CSV (*.csv)')
        if path:
            self.import_dir=Path(path).parent
            with open(path,newline='') as f: self.plot_events=list(csv.DictReader(f))
            self.draw()
    def import_ppk(self):
        path,_=QtWidgets.QFileDialog.getOpenFileName(self,'Power Profiler CSV',str(self.import_dir),'CSV (*.csv)')
        if not path: return
        self.import_dir=Path(path).parent
        delimiter,ok=QtWidgets.QInputDialog.getItem(self,'Separador CSV','Separador',[',',';','\\t'],0,False)
        if not ok: return
        if delimiter == '\\t': delimiter = '\t'
        names=columns(Path(path),delimiter)
        t,ok=QtWidgets.QInputDialog.getItem(self,'Columna temporal','Columna',names,0,False)
        if not ok: return
        i,ok=QtWidgets.QInputDialog.getItem(self,'Columna corriente','Columna',names,0,False)
        if not ok: return
        unit,ok=QtWidgets.QInputDialog.getItem(self,'Unidad temporal','Unidad',['s','ms','us','ns','iso8601'],0,False)
        if not ok: return
        current,ok=QtWidgets.QInputDialog.getItem(self,'Unidad corriente','Unidad',['mA','uA','A','nA'],0,False)
        if not ok: return
        def task():
            try:
                obj=PpkMeasurements(); count=obj.import_csv(Path(path),t,i,unit,current,delimiter)
                self.measurements=obj
                QtCore.QMetaObject.invokeMethod(self, 'finish_import', QtCore.Qt.QueuedConnection)
            except Exception as exc: self.signals.message.emit(str(exc))
        threading.Thread(target=task,daemon=True).start()
    @QtCore.Slot()
    def finish_import(self):
        bounds=self.measurements.bounds()
        if bounds:
            self.region.setRegion(bounds); self.draw(); self.log(f'PPK importado: {bounds}')
    def refresh_events(self):
        self.event_list.clear()
        for r in self.records:
            item=QtWidgets.QListWidgetItem(f"{r.get('boot_id')}:{r.get('seq')} {r.get('event_name')} {r.get('arguments')}")
            item.setData(QtCore.Qt.UserRole,r); self.event_list.addItem(item)
        current=self.event_filter.currentText(); self.event_filter.blockSignals(True)
        self.event_filter.clear(); self.event_filter.addItem('Todos')
        self.event_filter.addItems(sorted({str(r.get('event_name','')) for r in self.records}))
        self.event_filter.setCurrentText(current); self.event_filter.blockSignals(False)
        self.draw()
    def draw(self):
        if not self.measurements: return
        bounds=self.measurements.bounds()
        if not bounds: return
        self.plot_generation += 1
        generation = self.plot_generation
        def task():
            try:
                points=self.measurements.display(*bounds)
                self.signals.plot_ready.emit(generation,points)
            except Exception as exc: self.signals.message.emit(str(exc))
        threading.Thread(target=task,daemon=True).start()
    def render_plot(self,generation,points):
        if generation != self.plot_generation: return
        self.plot.clear(); self.plot.addItem(self.region)
        if points: self.plot.plot([p[0] for p in points],[p[1] for p in points],pen='c')
        for r in self.records:
            if self.event_filter.currentText() not in ('Todos',r.get('event_name')): continue
            try: t=self.sync.map(int(r['boot_id']),float(r['uptime_ms']))
            except (ValueError,KeyError): continue
            line=pg.InfiniteLine(t,angle=90,pen=pg.mkPen('y',width=1)); self.plot.addItem(line)
        starts={}
        for event in self.plot_events:
            try: t=datetime.fromisoformat(event['utc']).timestamp()
            except (KeyError,ValueError): continue
            if event.get('event')=='download_start': starts[event.get('device_id')]=t
            if event.get('event')=='download_end' and event.get('device_id') in starts:
                a=starts.pop(event['device_id']); region=pg.LinearRegionItem((a,t),movable=False,brush=(255,0,0,40))
                self.plot.addItem(region)
    def plot_clicked(self,event):
        point=self.plot.plotItem.vb.mapSceneToView(event.scenePos()); self.selected_ppk=point.x()
        self.log(f'Punto PPK seleccionado: {self.selected_ppk:.6f} s')
    def set_reference(self,index):
        item=self.event_list.currentItem()
        if not item or self.selected_ppk is None: return
        r=item.data(QtCore.Qt.UserRole)
        try:
            self.sync.set_pair(int(r['boot_id']),index,float(r['uptime_ms']),self.selected_ppk); self.draw()
        except ValueError as exc: self.log(str(exc))
    def remove_reference(self,index):
        item=self.event_list.currentItem()
        if item:
            try: self.sync.remove_pair(int(item.data(QtCore.Qt.UserRole)['boot_id']),index); self.draw()
            except (ValueError,KeyError,IndexError): pass
    def save_sync(self):
        path,_=QtWidgets.QFileDialog.getSaveFileName(self,'Sincronización',str(Path(self.directory.text())/'synchronization.json'),'JSON (*.json)')
        if path: self.sync.save(Path(path))
    def load_sync(self):
        path,_=QtWidgets.QFileDialog.getOpenFileName(self,'Sincronización','','JSON (*.json)')
        if path: self.sync=Synchronization.load(Path(path)); self.draw()
    def exclude(self): self.exclusions.append(tuple(self.region.getRegion())); self.log('Intervalo excluido')
    def exclude_downloads(self):
        starts={}
        count=0
        bounds=self.measurements.bounds() if self.measurements else None
        if not bounds: return
        for event in self.plot_events:
            try: t=datetime.fromisoformat(event['utc']).timestamp()
            except (KeyError,ValueError): continue
            device=event.get('device_id')
            if event.get('event')=='download_start': starts[device]=t
            elif event.get('event')=='download_end' and device in starts:
                a=starts.pop(device)
                if bounds[0] <= a < t <= bounds[1]:
                    self.exclusions.append((a,t)); count+=1
        self.log(f'{count} descargas excluidas; requiere eje PPK en tiempo Unix UTC')
    def detect_peaks(self):
        if not self.measurements: return
        region=tuple(self.region.getRegion()); threshold=self.threshold.value()
        def task():
            try: self.signals.peaks_ready.emit(self.measurements.peaks(*region,threshold))
            except Exception as exc: self.signals.message.emit(str(exc))
        threading.Thread(target=task,daemon=True).start()
    def render_peaks(self,times):
        self.log(f'{len(times)} picos candidatos; confirmá cada coincidencia manualmente')
        for t in times[:100]:
            self.plot.addItem(pg.InfiniteLine(t,angle=90,pen=pg.mkPen('m',width=1)))
    def calculate(self):
        if not self.measurements: return
        region=tuple(self.region.getRegion()); exclusions=list(self.exclusions)
        voltage=self.voltage.value(); usable=self.usable.value()
        self.results.setPlainText('Calculando…')
        def task():
            try:
                data=self.measurements.integrate(*region,exclusions)
                self.signals.metrics_ready.emit(enrich_energy(data,voltage,usable))
            except Exception as exc: self.signals.message.emit(str(exc))
        threading.Thread(target=task,daemon=True).start()
    def render_metrics(self,data):
        self.results.setPlainText('\n'.join(f'{key}: {value}' for key,value in data.items()))
    def closeEvent(self,event):
        if self.worker:
            self.worker.cancel_upload.set()
            self.worker.submit('quit'); self.worker.stop.set()
        super().closeEvent(event)


def main():
    app=QtWidgets.QApplication([])
    window=Window(); window.show()
    return app.exec()

if __name__=='__main__': raise SystemExit(main())
