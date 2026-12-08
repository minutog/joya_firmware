# Firmware Joya

Firmware de la pulsera Joya para la placa `joya_nrf52/nrf52832` con Zephyr, BLE y MCUboot.

## Estructura

- [`firmware/`](firmware/) — aplicación, configuración, placa y scripts de compilación y generación de HEX.
- [`tests/`](tests/) — pruebas locales en C y Python.
- [`tools/ota/`](tools/ota/) — consola de diagnóstico y OTA, cliente de historial y bridge Arduino.
- [`docs/tecnico/`](docs/tecnico/README.md) — manual técnico.
- [`docs/reglas/`](docs/reglas/) — reglas funcionales.
- [`docs/en_curso/`](docs/en_curso/) — protocolos y validaciones en curso.
- [`docs/diagnostico/`](docs/diagnostico/) — documentación de diagnóstico.
- [`docs/auditorias/`](docs/auditorias/) — auditorías y pruebas registradas.

## Compilación y artefactos

Desde la raíz del repositorio, `firmware/compile.sh` lanza `west build` para `joya_nrf52/nrf52832` con sysbuild. Requiere un entorno Zephyr/NCS configurado y la variable `JOYA_SIGNING_KEY` con la ruta de la clave de firma de desarrollo. La compilación genera `firmware/build_joya/`.

`firmware/mergear.sh` combina las imágenes HEX de MCUboot y de la aplicación firmada en `firmware/build_joya/merged.hex`; acepta un nombre de salida alternativo como primer argumento. Las tareas de VS Code usan el mismo directorio de compilación.

## Pruebas y herramientas

Los scripts `tests/run_*.sh` ejecutan las pruebas unitarias en C; `tests/test_history_reset.py` prueba el cliente de historial. La consola está en `tools/ota/joya_console.py`.

Para el protocolo BLE y los casos de uso, consultar el [manual técnico](docs/tecnico/README.md), las [reglas del firmware](docs/reglas/firmware_rules.md) y el [protocolo de rutinas](docs/en_curso/ROUTINE_PROTOCOL.md).
