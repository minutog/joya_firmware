# Ensayos energéticos de Joya en Linux y macOS

## Instalación

Con cualquier entorno virtual activado y desde la raíz del repositorio:

```sh
python -m pip install -r tools/ota/requirements-energy.txt
python tools/ota/joya_energy_gui.py
```

Para probar sin hardware, no abras el puerto serie. Importá los archivos de
`tools/ota/examples/synthetic_trial` siguiendo su README. La GUI muestra los
puertos disponibles y permite elegir el directorio de ensayo; no presupone
ubicaciones locales.

La consola de terminal Linux sigue disponible. Definí `JOYA_BRIDGE_PORT`,
`JOYA_DEVICE_MAC` y `JOYA_TRIAL_DIR` para tu ensayo:

```sh
python tools/ota/joya_console.py --port "$JOYA_BRIDGE_PORT" --mac "$JOYA_DEVICE_MAC" --session-dir "$JOYA_TRIAL_DIR" --history-auto --history-interval 60
```

Comandos nuevos: `HISTORY_AUTO ON|OFF`, `HISTORY_INTERVAL <segundos>`, `HISTORY_NOW`, `SESSION_MARK <descripción>`. La sesión se cierra al salir. El `boot_id` y la secuencia se deduplican junto con la MAC. Usar el mismo directorio para reanudar un ensayo.

## Ensayo

1. Conectar la PPK2 y Joya según el montaje eléctrico del laboratorio. Configurar y comenzar la captura de Power Profiler.
2. En Linux, abrir el puerto del bridge ESP32. En macOS, iniciar Bluetooth. Escanear, elegir la MAC (Linux) o el UUID CoreBluetooth (macOS), conectar y autenticar.
3. Elegir el directorio e iniciar una sesión. Habilitar la descarga periódica e indicar el intervalo. La descarga manual requiere la misma conexión autenticada.
4. Agregar marcadores para acciones del operador. La descarga crea `download_start` y `download_end` en `tool_events.csv`. `a2_references.csv` conserva cada referencia A2 recibida. `diagnostics.csv` conserva los registros y los tiempos originales y estimados.
5. Al terminar, finalizar la sesión y exportar el CSV desde Power Profiler. Importar los tres CSV en la pestaña de análisis.
6. Durante la importación PPK, seleccionar explícitamente las columnas, el separador y las unidades. Los valores temporales numéricos pueden ser relativos o Unix; la herramienta no presupone su significado.
7. Seleccionar un pico de corriente con un clic y el evento Joya correspondiente; pulsar Referencia 1. Repetir con Referencia 2 para ajustar deriva. Cada `boot_id` tiene sus propias referencias. Guardar `synchronization.json` junto al ensayo.
8. Seleccionar el intervalo de cálculo con la región sombreada. Marcar intervalos a excluir. `Excluir descargas` utiliza horas UTC solo cuando el eje PPK es Unix UTC; si la exportación usa tiempo relativo, alinear primero ese eje o marcar las descargas manualmente.
9. Indicar tensión y porcentaje de capacidad útil, luego calcular. Los resultados brutos y corregidos muestran corriente media, pico, carga, energía y autonomía para 40 y 60 mAh. La autonomía extrapola la corriente media del intervalo elegido; elegir un tramo representativo, no un transitorio aislado.

## Alcance temporal y límites

`HAPTIC` (evento 48) se registra al terminar el autodiagnóstico háptico (`haptics_diagnostic_finish`), por lo que no señala el instante de encendido del motor. Para Follow me y Friend Routine, `COMMAND_RX` con `arg16=0x43` o `0x45` marca la recepción BLE; la FSM llama después a `haptics_play(HAPTICS_PATTERN_FRIEND_MSG)`, que programa el trabajo del motor sin registrar otro evento. `COMMAND_RX` tiene por tanto una latencia variable respecto al pulso físico. La referencia física debe confirmarse visualmente. Los picos detectados por umbral son solo candidatos.

A2 usa la hora de recepción en el host y tiene latencia BLE; se conserva además del uptime original. Las referencias de un arranque no se aplican a otro. Para un solo par se usa desplazamiento; con dos, escala y desplazamiento. La sincronización queda en JSON y no modifica los CSV.

El historial RAM tiene 256 registros. La herramienta advierte si detecta un salto desde la última secuencia almacenada o si el buffer está lleno. No puede reconstruir registros sobrescritos antes de la primera descarga. La confirmación del dispositivo ocurre después de sincronizar el CSV en disco. Si falla el guardado, no confirma. La OTA y las descargas comparten el hilo de comunicación.

La importación guarda muestras PPK originales en una base SQLite temporal; la gráfica muestra máximos y mínimos por bloque. Para ensayos que deban conservar la base importada, copiarla desde la ruta temporal antes de cerrar la aplicación. La gráfica completa puede tardar con capturas muy largas; cálculos e importación operan sobre muestras originales.
