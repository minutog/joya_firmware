# Manual Técnico Integral del Firmware de Joya

> **Referencia de ingeniería del producto** — Documentación exhaustiva de arquitectura, hardware, configuración, máquina de estados, concurrencia, BLE/iBeacon, protocolo GATT, persistencia NVS, OTA con MCUboot, seguridad, manejo de errores y código fuente del firmware de **Joya**.

---

## 1. Descripción General del Producto

**Joya** es un dispositivo wearable de seguridad personal silenciosa y acompañamiento de rutinas diseñado alrededor del microcontrolador **Nordic Semiconductor nRF52832-QFAA** (`ARM Cortex-M4`), ejecutando **Zephyr RTOS 4.2.0** con el controlador BLE *Split Link Layer* (`BT_LL_SW_SPLIT`) y gestor de arranque **MCUboot** (`sysbuild`).

El dispositivo opera como un nodo periférico BLE sin pantalla ni consola física, controlado mediante un único botón pulsador (`P0.13`), retroalimentación háptica por motor ERM gobernado por un controlador **TI DRV2605** sobre bus I²C (`TWIM0`), medición continua de tensión de batería (`VBAT`) vía **SAADC** (`AIN7` / `P0.31`) con divisor resistivo `120 kΩ / 82 kΩ`, almacenamiento persistente en Flash interna mediante **Zephyr Settings sobre NVS** (`24 KiB`) y actualización de firmware por aire (**BLE OTA**) mediante **MCUmgr / SMP**.

La lógica de negocio se articula mediante una aplicación móvil compañera (iOS / Android) que provee la conectividad celular/GPS y gestiona la identidad del dispositivo (`APP_ID` de `16 bytes`), las alertas de emergencia, el seguimiento de rutinas, la telemetría de batería, los diagnósticos y las actualizaciones OTA.

---

## 2. Línea Base Documentada (Commit y Consistencia)

| Atributo | Valor verificado |
|---|---|
| **Rama Git** | `develop` (repositorio contenedor `joya_firmware`) |
| **Commit exacto documentado** | `c1128e5d0c0d6f98be0a580d287c0926ca27f01f` (*Simplifica iBeacon y persiste rutinas pendientes*, `2026-11-25`) |
| **Placa objetivo principal** | `joya_nrf52/nrf52832` ([boards/joya/joya_nrf52/](../../boards/joya/joya_nrf52/)) |
| **RTOS y Bootloader** | `Zephyr RTOS 4.2.0` + `MCUboot` (`sysbuild`, `RSA-2048` + `SHA-256`, `SWAP_USING_MOVE`) |
| **Versión declarada en archivos** | [VERSION](../../VERSION) declara `2.3.1+0` ([CMakeLists.txt](../../CMakeLists.txt#L10) declara `2.0`; tag previo `v2.3.2` en `b48aa45`) |

> [!NOTE]
> Toda la documentación de `docs/technical/` describe de forma consistente el estado exacto del código fuente, encabezados, Devicetree y configuraciones presentes en el commit **`c1128e5d0c0d6f98be0a580d287c0926ca27f01f`**. Los cambios locales posteriores en el árbol de trabajo o artefactos de compilación previos en `build_joya/` se señalan explícitamente cuando se utilizan como referencia de parámetros resueltos de Kconfig/DTS o huella de memoria.
>
> Quedan explícitamente fuera de alcance los procedimientos de instalación de entorno, compilación, flasheo manual, generación de releases, CI/CD y protocolos de testing; sí se documentan exhaustivamente todas las configuraciones de Kconfig, Devicetree, `prj.conf`, `sysbuild` y `MCUboot` que determinan el comportamiento efectivo del firmware.

---

## 3. Mapa Completo de Documentación

| # | Documento | Contenido principal |
|---|---|---|
| **01** | [01_system_architecture.md](01_system_architecture.md) | Visión global del producto, arquitectura hardware/firmware por capas, versiones de Zephyr/dependencias, inventario y grafo de módulos, flujo de arranque a operación normal y frontera de responsabilidades firmware vs. aplicación móvil. |
| **02** | [02_hardware_devicetree.md](02_hardware_devicetree.md) | Análisis completo de `joya_nrf52_nrf52832.dts`, `joya_nrf52-pinctrl.dtsi` y overlays de DK: pin mapping, polaridad, pull-ups, `GPIOTE`, `TWIM0` (`100 kHz`), `SAADC`, reloj `LFRC`, regulador, particiones Flash y características pendientes de esquemático. |
| **03** | [03_firmware_configuration.md](03_firmware_configuration.md) | Análisis de `prj.conf`, `Kconfig`, `defconfig`, `sysbuild.conf`, `sysbuild/mcuboot.conf` y valores efectivos de `.config` (BLE, `BT_SETTINGS=n`, `BT_SMP=n`, `NVS`, `MCUmgr`, `WDT`, `PM_DEVICE`, `ARM_MPU=n` en app vs `y` en MCUboot). |
| **04** | [04_boot_initialization.md](04_boot_initialization.md) | Secuencia paso a paso desde `MCUboot` hasta `main()`, inicialización de drivers y `Settings`, bifurcación imagen confirmada vs. imagen OTA `Test`, arranque diferido de advertising (`~60 s`), `wdt_guard`, `fatal_recovery` y reinicios. |
| **05** | [05_state_machine.md](05_state_machine.md) | Reconstrucción integral de la FSM (`app_state.c`): los 8 estados de `app_state_t` (6 alcanzables, 2 inalcanzables), variables ortogonales (`suspended_idle`, `critical_idle`, `critical_window_open`, `emergency_phase`), submáquina de retención y tabla maestra de transiciones. |
| **06** | [06_concurrency.md](06_concurrency.md) | Contextos de ejecución (ISRs, controlador BLE, `sysworkq`, `main`, `mcumgr_wq`, `fsm_thread_id`, `BT_RX`), `event_queue`, los 4 mutexes y `pending_lock`, grafo de orden de bloqueo, ciclo de `bt_conn`, restricciones de contexto y carreras potenciales. |
| **07** | [07_ble_architecture.md](07_ble_architecture.md) | Arquitectura BLE (`BT_LL_SW_SPLIT`): roles GAP/GATT, advertising conectable (`100..150 ms`) y set extendido legacy, privacidad/MAC estática, parámetros de conexión (`45..90 ms`, latencia `4`, timeout `6 s`), `ATT_MTU=247`, DLE `251 B`, PHY `1M/2M`, `0 dBm` y buffers. |
| **08** | [08_ibeacon.md](08_ibeacon.md) | Implementación exacta en `c1128e5` del iBeacon único de conexión (`a407e00a-00c1-464d-9173-2cb8be586001`, Major `1`, Minor `1`, TX Power `0xC8`): paquete byte a byte, intervalos (`1000..1200 ms`), políticas de emisión e interacción esperada con iOS/Android. |
| **09** | [09_gatt_protocol.md](09_gatt_protocol.md) | **Especificación autónoma para el equipo móvil**: servicios `COMMANDS`, `AUTH`, `CONFIG`, `BATTERY`, `SMP` dinámico y GAP/GATT estándar; inventario de todos los comandos (`0x01..0x0A`, `0x40..0x46`, `0x70..0x71`), errores ATT, garantías de entrega y trazas de bytes. |
| **10** | [10_authentication.md](10_authentication.md) | Provisión y validación del `APP_ID` (`16 B`), estado Setup, contrato de habilitación previa de CCC, `ACK`/`NACK`, manejo de desconexiones, cambio de nombre, Factory Reset, matriz de permisos GATT y limitaciones frente a pairing/bonding BLE. |
| **11** | [11_button.md](11_button.md) | Configuración eléctrica (`P0.13`), `GPIOTE` en ambos flancos, debounce de `50 ms`, ventana de `900 ms`, clasificación de 1/2/3+ clics y retenciones (`0,5 s`, `5 s`, `15 s`), cronogramas, caso límite de fusión de clics rápidos y tabla gesto × estado. |
| **12** | [12_emergency_routines.md](12_emergency_routines.md) | Máquina de fases `emergency_phase_t` (`NONE`, `PENDING_ACK`, `ACKED`), backoff de reintentos (`1s..30s`), `ACK (0x41)` vs `STOP (0x42)`, persistencia de rutinas (`joya/routine` y `pending_routine_dirty`), prioridad de emergencias y matriz de escenarios. |
| **13** | [13_haptic_system.md](13_haptic_system.md) | Driver `DRV2605` (`0x5A`/`0x5B`, `P0.07`, modo RTP con `OD_CLAMP = 0x72` a `2,5 V`), estado real del `NBM5100A` (`nbm_bypass_init` huérfana en `0x2E`), tabla de registros, los 9 patrones hápticos, compuerta por batería, timeouts I²C e indicador LED de DK. |
| **14** | [14_battery_power.md](14_battery_power.md) | Circuito `SAADC AIN7` y divisor `120 kΩ / 82 kΩ`, ecuaciones paso a paso de conversión a mV, monitoreo (`60 s`) y votación `5/6` (`10 s`), umbrales efectivos (`3000`/`2900 mV` + `50 mV` histéresis), `critical_idle`, ventana de `5 min` y perfil energético teórico. |
| **15** | [15_flash_persistence.md](15_flash_persistence.md) | Análisis profundo de Flash NOR (`512 KiB`) y `Settings/NVS` en `storage_partition` (`24 KiB` = 6 sectores efectivos): formato `nvs_ate`, deduplicación, borrado lógico vs. `nvs_gc`, inventario de las 4 claves (`app_id`, `emergency`, `routine`, `name`), cortes de energía y desgaste. |
| **16** | [16_ota_mcuboot.md](16_ota_mcuboot.md) | `MCUboot` (`SWAP_USING_MOVE`, `RSA-2048`, `SHA-256`), formato de imagen y TLV/trailer, transporte `MCUmgr/SMP` + CBOR sin reensamblado de peticiones, `ota_access.c` (`0x70`/`0x71`/timeout `2 min`), `test_image_guard.c` (`5 min`), `joya_console.py` y 7 diagramas de flujo OTA. |
| **17** | [17_security_privacy.md](17_security_privacy.md) | Modelo de seguridad y privacidad: autorización por conexión vs. global, ausencia de `BT_SMP`/`BT_CTLR_PRIVACY`, exposición RF (nombre personalizado, MAC estática, eliminación del iBeacon de emergencia), firma OTA, remanencia en Flash y matriz de amenazas. |
| **18** | [18_error_handling.md](18_error_handling.md) | Filosofía *RAM-first* y *fail-fast* en Test, característica `DIAGNOSTICS` (`0xA0 MM` y `0xE1..0xE5`), catálogo completo de códigos internos/ATT/SMP, retornos ignorados, modos degradados, `wdt_guard` y `fatal_recovery`. |
| **19** | [19_timers_parameters.md](19_timers_parameters.md) | Referencia centralizada de todos los temporizadores, intervalos, umbrales, constantes, buffers, prioridades y stacks del sistema, literales mágicos hardcodeados e inconsistencias entre parámetros. |
| **20** | [20_code_reference.md](20_code_reference.md) | Índice maestro de código fuente, grafo de `#include` (ciclo cuádruple) e inventarios globales de constantes, enums, structs, callbacks y variables. Se desglosa en tres submódulos:<br/>• [20a_core_fsm_comm.md](code_reference/20a_core_fsm_comm.md) (`main`, `app_state`, `app_comm`, `emergency_phase`, `pending_routine`)<br/>• [20b_ble_ota.md](code_reference/20b_ble_ota.md) (`ble_driver`, `ibeacon_policy`, `ota_access`, `test_image_guard`, `diagnostics`)<br/>• [20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md) (`button`, `haptics`, `haptics_test_indicator`, `battery`, `flash_memory`, `wdt_guard`, `fatal_recovery`, `tests/`) |
| **21** | [21_use_cases.md](21_use_cases.md) | Reconstrucción de extremo a extremo de **33+ casos de uso** operativos, de error y de recuperación (encendido, setup, autenticación, emergencias, rutinas, batería, suspensión, factory reset, OTA, rollback, fallos I²C/NVS/BLE) con diagramas de secuencia. |
| **22** | [22_resources_performance.md](22_resources_performance.md) | Huella real de Flash y SRAM en `MCUboot` y aplicación, política sin heap (`HEAP_MEM_POOL_SIZE=0`), inventario de stacks y márgenes sin MPU, buffers BLE/MCUmgr/NVS, presupuesto de latencia extremo a extremo, throughput OTA y cuellos de botella. |
| **23** | [23_known_limitations.md](23_known_limitations.md) | Análisis objetivo de supuestos, deuda técnica, código residual y riesgos vigentes en `c1128e5` (con trazabilidad de hallazgos resueltos respecto de `v2.2.4`), clasificados por severidad, evidencia, certeza y alternativas de mejora. |
| **24** | [24_glossary.md](24_glossary.md) | Glosario técnico contextualizado a Joya (Zephyr, Devicetree, Kconfig, BLE/GATT/iBeacon, NVS, SAADC, DRV2605/NBM5100A, MCUboot/MCUmgr/SMP/CBOR, concurrencia y máquina de estados). |
| **25** | [25_documentation_coverage.md](25_documentation_coverage.md) | Matriz de trazabilidad y cobertura documental frente al 100 % de archivos, módulos, comandos, claves persistentes, estados, errores y dependencias externas en `c1128e5`, incluyendo exclusiones y puntos pendientes de validación experimental. |

---

## 4. Orden de Lectura Recomendado por Perfil

- **Ingeniero electrónico o desarrollador embebido nuevo en el proyecto**:
  [01_system_architecture.md](01_system_architecture.md) → [02_hardware_devicetree.md](02_hardware_devicetree.md) → [03_firmware_configuration.md](03_firmware_configuration.md) → [04_boot_initialization.md](04_boot_initialization.md) → [05_state_machine.md](05_state_machine.md) → [06_concurrency.md](06_concurrency.md) → [20_code_reference.md](20_code_reference.md).
- **Equipo de desarrollo móvil (iOS / Android)**:
  [09_gatt_protocol.md](09_gatt_protocol.md) → [10_authentication.md](10_authentication.md) → [08_ibeacon.md](08_ibeacon.md) → [12_emergency_routines.md](12_emergency_routines.md) → [16_ota_mcuboot.md](16_ota_mcuboot.md) (sección de especificación para app móvil).
- **Revisión de seguridad, confiabilidad y pre-producción**:
  [15_flash_persistence.md](15_flash_persistence.md) → [16_ota_mcuboot.md](16_ota_mcuboot.md) → [17_security_privacy.md](17_security_privacy.md) → [18_error_handling.md](18_error_handling.md) → [22_resources_performance.md](22_resources_performance.md) → [23_known_limitations.md](23_known_limitations.md).
- **Integración hardware, consumo y drivers**:
  [02_hardware_devicetree.md](02_hardware_devicetree.md) → [11_button.md](11_button.md) → [13_haptic_system.md](13_haptic_system.md) → [14_battery_power.md](14_battery_power.md) → [19_timers_parameters.md](19_timers_parameters.md).

---

## 5. Resumen de Responsabilidades de los Módulos del Firmware

| Módulo | Archivos | Responsabilidad esencial |
|---|---|---|
| **Arranque** | [src/main.c](../../src/main.c), [include/main.h](../../include/main.h) | Orquesta la secuencia de inicialización, distingue imagen confirmada de OTA `Test`, registra diagnósticos de arranque y entra en `k_sleep(K_FOREVER)`. |
| **FSM y Eventos** | [src/app_state.c](../../src/app_state.c), [include/app_state.h](../../include/app_state.h) | Aloja `event_queue` (`20` slots) y `fsm_thread_id`; gobierna estados, ventanas de setup/crítica, reintentos de emergencia, rutinas, suspensión y factory reset. |
| **Protocolo de Comandos** | [src/app_comm.c](../../src/app_comm.c), [include/app_comm.h](../../include/app_comm.h) | Traduce escrituras GATT `RX`/`RX_AUTH` y eventos de conexión a eventos de la FSM; define el catálogo de opcodes Joya/App. |
| **Driver BLE e iBeacon** | [src/ble_driver.c](../../src/ble_driver.c), [include/ble_driver.h](../../include/ble_driver.h), [include/ibeacon_policy.h](../../include/ibeacon_policy.h) | Define los 4 servicios GATT, gestiona publicidad conectable + iBeacon `...6001`, ciclo de vida de `current_conn`, autenticación de enlace y notificaciones. |
| **Control de Acceso OTA** | [src/ota_access.c](../../src/ota_access.c), [include/ota_access.h](../../include/ota_access.h) | Registra/desregistra dinámicamente el servicio GATT `SMP` (`0x70`/`0x71`/timeout `2 min`/desconexión) y supervisa hooks de carga `MCUmgr`. |
| **Guardián de Imagen Test** | [src/test_image_guard.c](../../src/test_image_guard.c), [include/test_image_guard.h](../../include/test_image_guard.h) | Arma el plazo fatal de `5 min` en imágenes no confirmadas y lo cancela al recibir `MGMT_EVT_OP_IMG_MGMT_DFU_CONFIRMED`. |
| **Diagnósticos GATT** | [src/diagnostics.c](../../src/diagnostics.c), [include/diagnostics.h](../../include/diagnostics.h) | Acumula la máscara de inicialización `0xA0 MM` y despacha errores de tiempo de ejecución (`0xE1..0xE5`) por la característica `DIAGNOSTICS`. |
| **Botón** | [src/button.c](../../src/button.c), [include/button.h](../../include/button.h) | Configura `P0.13` (`GPIOTE` ambos flancos), ejecuta debounce (`50 ms`), ventana multiclic (`900 ms`) y detección de retenciones (`0,5 s` / `5 s` / `15 s`). |
| **Sistema Háptico** | [src/haptics.c](../../src/haptics.c), [include/haptics.h](../../include/haptics.h), [src/haptics_test_indicator.c](../../src/haptics_test_indicator.c) | Inicializa y controla el `DRV2605` por I²C + `P0.07`, reproduce los 9 patrones RTP con gestión PM de `i2c0` y compuerta por batería. |
| **Monitor de Batería** | [src/battery.c](../../src/battery.c), [include/battery.h](../../include/battery.h) | Mide `VBAT` por `SAADC AIN7`, aplica conversión entera del divisor, clasifica con histéresis de `+50 mV` y confirma cambios por votación `5/6`. |
| **Persistencia y Dominio** | [src/flash_memory.c](../../src/flash_memory.c), [include/flash_memory.h](../../include/flash_memory.h), [src/emergency_phase.c](../../src/emergency_phase.c), [include/pending_routine.h](../../include/pending_routine.h) | Gestiona las 4 claves `joya/*` en `Settings/NVS` con política *RAM-first*, mantiene las transiciones puras de emergencia y la regla de última rutina pendiente. |
| **Watchdog y Recuperación** | [src/wdt_guard.c](../../src/wdt_guard.c), [include/wdt_guard.h](../../include/wdt_guard.h), [src/fatal_recovery.c](../../src/fatal_recovery.c) | Configura `WDT0` (`30 s`), supervisa progreso de `main()`, `fsm_thread_id` y `sysworkq`, y fuerza `NVIC_SystemReset()` ante errores fatales o asserts BLE. |
