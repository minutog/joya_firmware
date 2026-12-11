# Ensayo sintético sin Joya ni PPK2

Desde la raíz del repositorio, con un entorno virtual activado:

```sh
python tools/ota/joya_energy_gui.py
```

No pulses **Abrir puerto**. Entrá directamente en **Análisis energético**.

1. **Importar PPK CSV** → `examples/synthetic_trial/synthetic_current.csv`. Elegí separador `,`, columna temporal `time_unix_s`, columna de corriente `current_mA`, unidades `s` y `mA`.
2. **Importar diagnóstico** → `diagnostics.csv` del mismo directorio.
3. **Importar eventos herramienta** → `tool_events.csv`.
4. Arrastrá la región sombreada para elegir un intervalo. Con el intervalo completo, poné `3 V` y `80 % útil`, pulsá **Excluir descargas** y **Calcular**. El resultado corregido esperado para 40 mAh es aproximadamente **33,61 h**; duración excluida: **5 s**. Sin exclusiones, la corriente media es aproximadamente **1,048 mA** y la autonomía con 40 mAh al 80 % es **30,54 h**. Son cifras de la señal sintética, no predicciones de una Joya real.
5. Para sincronizar, seleccioná en la lista el `COMMAND_RX` Follow me `0x43` del boot `2712847316`, secuencia 6 (`uptime_ms=20000`). Hacé clic en el inicio del pico de corriente alrededor de `2026-12-11 12:00:20.08 UTC` y pulsá **Referencia 1**. Repetí con la secuencia 12 y el pico alrededor de `12:01:10.085 UTC` para **Referencia 2**. El segundo boot (`2999178469`) tiene un tercer Follow me en secuencia 5, con pico cerca de `12:01:45.08 UTC`; requiere su propia referencia.
6. Probá guardar y cargar `synchronization.json`. `fixture_manifest.json` contiene los puntos exactos generados para comparar.
7. **Detectar picos** con umbral `10 mA` marca candidatos; la correspondencia se confirma manualmente.

La señal incluye advertising, conexión, autenticación, Follow me, Friend Routine, rutina local, un autodiagnóstico háptico, dos descargas y un reinicio. `HAPTIC` (evento 48) corresponde exclusivamente al final del autodiagnóstico; el pico Follow me se asocia al `COMMAND_RX` `0x43`, que precede al arranque físico del motor. Los CSV son ejemplos creados para el importador y **no** afirman reproducir un formato exportado por Nordic.

Para regenerar los archivos:

```sh
python tools/ota/make_synthetic_trial.py tools/ota/examples/synthetic_trial
```

`SYNTHETIC_JOYA` y los boot IDs de este ejemplo son inventados; no identifican un dispositivo real.
