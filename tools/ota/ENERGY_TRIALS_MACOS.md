# Ensayos energéticos de Joya en macOS

La GUI `joya_energy_gui.py` es la misma en Linux y macOS. En macOS usa BLE directo mediante CoreBluetooth y Bleak; no necesita el bridge ESP32. La consola `joya_console_mac.py` usa el mismo cliente OTA y los mismos módulos de historial y sesión.

## Instalación

Usá una instalación nativa de Python 3 para tu arquitectura: arm64 en Apple Silicon o x86_64 en Intel. Creá y activá un entorno virtual desde la raíz del repositorio:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/ota/requirements-energy-macos.txt
```

Concedé permiso Bluetooth a Terminal, iTerm u otra aplicación que ejecute Python cuando macOS lo solicite. Para comprobar la arquitectura del intérprete: `python -c 'import platform; print(platform.machine())'`. Las dependencias se instalan para esa arquitectura; evitá mezclar un Python x86_64 bajo Rosetta con paquetes arm64.

## Ejecución

```sh
python tools/ota/joya_energy_gui.py
python tools/ota/joya_console_mac.py --device "$JOYA_COREBLUETOOTH_UUID" --session-dir "$JOYA_TRIAL_DIR" --history-auto --history-interval 60
```

La segunda línea es la alternativa de terminal. `--device` acepta el UUID CoreBluetooth mostrado por `SCAN`, no la dirección MAC BLE. Si no conocés el UUID, iniciá la consola sin `--device`, ejecutá `SCAN`, y luego `MAC <UUID>`. Para un APP_ID distinto del predeterminado, ejecutá `APPID <32 dígitos hex>` antes de `AUTH`. En la GUI, el campo de comandos acepta `APPID` y todos los comandos existentes, incluidos los de OTA.

En la GUI, pulsá **Iniciar Bluetooth**, **Escanear**, **Elegir** (o escribí el UUID), **Conectar** y **Autenticar**. Elegí el directorio del ensayo e iniciá la sesión. Las descargas periódicas y manuales se realizan solo mientras la conexión esté autenticada. Los comandos `HISTORY_NOW`, `HISTORY_AUTO ON|OFF`, `HISTORY_INTERVAL` y `SESSION_MARK` están disponibles en la consola. Los pasos de captura, sincronización, importación PPK, marcadores y cálculo se describen en [ENERGY_TRIALS_LINUX.md](ENERGY_TRIALS_LINUX.md).

Para analizar una sesión guardada, abrí la GUI sin iniciar Bluetooth e importá `diagnostics.csv`, `tool_events.csv` y el CSV de PPK. También podés usar `tools/ota/examples/synthetic_trial`. El formato de CSV y `synchronization.json` es compartido entre Linux y macOS. El identificador de un dispositivo es una MAC en Linux y un UUID CoreBluetooth en macOS: al reanudar la captura del mismo dispositivo desde otro sistema, se considera un identificador distinto a efectos de deduplicación.

## Validación pendiente en una Mac real

- Permisos Bluetooth, descubrimiento CoreBluetooth y conexión con una Joya real.
- Autenticación con el APP_ID usado por el dispositivo, notificaciones A2 y descarga/confirmación del historial con hardware.
- Descubrimiento dinámico de servicios SMP e historial en CoreBluetooth, y secuencia OTA `UPLOAD`, `TEST`, `RESET`, `CONFIRM`.
- Captura PPK2 con el equipo de medición y correlación de sus picos con los eventos físicos.

Las simulaciones sin hardware se ejecutan con `python -m unittest -v test_energy_macos` desde `tools/ota`.
