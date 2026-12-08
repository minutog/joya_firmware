# Manual Técnico Integral del Firmware de Joya

> **Referencia de ingeniería del producto** — Documentación exhaustiva de arquitectura, hardware, configuración, máquina de estados, concurrencia, BLE/iBeacon, protocolo GATT, persistencia NVS, OTA con MCUboot, seguridad, manejo de errores y código fuente del firmware de **Joya**.

> **Nota de estructura:** este manual conserva análisis históricos de overlays, scripts y artefactos que ya no están en el repositorio. Sus enlaces a archivos presentes apuntan a `firmware/`, `tests/` y `tools/ota/`; las menciones a archivos retirados se conservan como referencia histórica, sin enlaces activos.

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
| **Versión y commit documentados** | `v2.4.0` — commit `5eedca4` |
| **Placa objetivo principal** | `joya_nrf52/nrf52832` (`boards/joya/joya_nrf52/`) |
| **RTOS y Bootloader** | `Zephyr RTOS 4.2.0` + `MCUboot` (`sysbuild`, `RSA-2048` + `SHA-256`, `SWAP_USING_MOVE`) |
| **Versión declarada en archivos** | [VERSION](../../firmware/VERSION) declara `2.4.0+0` (`CMakeLists.txt` declara `2.0`) |

> [!NOTE]
> Toda la documentación de `docs/tecnico/` describe de forma consistente el estado actual del código fuente, encabezados, Devicetree y configuraciones presentes en **`v2.4.0` (`5eedca4`)**. Los artefactos de compilación previos en `build_joya/` se señalan explícitamente cuando se utilizan como referencia de parámetros resueltos de Kconfig/DTS o huella base de memoria.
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
| **05** | [05_state_machine.md](05_state_machine.md) | Reconstrucción integral de la FSM (`app_state.c`): los 8 estados de `app_state_t` (6 alcanzables, 2 inalcanzables), 33 eventos, variables ortogonales (`suspended_idle`, `critical_idle`, `critical_window_open`, `emergency_phase`, `routine_delivery_t`, `auth_ack_pending`) y tabla maestra de transiciones. |
| **06** | [06_concurrency.md](06_concurrency.md) | Contextos de ejecución (ISRs, controlador BLE, `sysworkq`, `main`, `mcumgr_wq`, `fsm_thread_id`, `BT_RX`), `event_queue`, los 4 mutexes y `pending_lock`, grafo de orden de bloqueo, ciclo de `bt_conn`, restricciones de contexto y carreras potenciales. |
| **07** | [07_ble_architecture.md](07_ble_architecture.md) | Arquitectura BLE (`BT_LL_SW_SPLIT`): roles GAP/GATT, advertising conectable (`100..150 ms`) y set extendido legacy, privacidad/MAC estática, parámetros de conexión (`45..90 ms`, latencia `4`, timeout `12 s`), `ATT_MTU=247`, DLE `251 B`, PHY `1M/2M`, `+4 dBm` y buffers. |
| **08** | [08_ibeacon.md](08_ibeacon.md) | Implementación en `v2.4.0` del iBeacon único de conexión (`a407e00a-00c1-464d-9173-2cb8be586001`, Major `1`, Minor `1`, TX Power `0xC8`): paquete byte a byte, intervalos (`1000..1200 ms`), políticas de emisión e interacción esperada con iOS/Android. |
| **09** | [09_gatt_protocol.md](09_gatt_protocol.md) | Especificación completa de los 4 servicios GATT (`5000..5300`), opcodes TX (`0x02`, `0x04`, `0x05`, `0x06`) y RX (`0x41..0x46`, `0x70..0x73`), rutina *stateless* con `ACK (0x46)` y diagnósticos (`0xA0`, `0xA1`, `0xE1..0xE5`). Véase también [ROUTINE_PROTOCOL.md](../en_curso/ROUTINE_PROTOCOL.md). |
| **10** | [10_authentication.md](10_authentication.md) | Provisión y validación del `APP_ID` (`16 B`), estado Setup, soporte de `APP_ID` previo a CCC (`auth_ack_pending`), `ACK`/`NACK`, reconexión silenciosa, manejo de desconexiones, cambio de nombre, Factory Reset, matriz de permisos GATT y limitaciones frente a pairing/bonding BLE. |
| **11** | [11_button.md](11_button.md) | Configuración eléctrica (`P0.13`), `GPIOTE` en ambos flancos, debounce de `50 ms`, ventana de `900 ms`, clasificación de 1/2/3+ clics (`< 5 s`) y retenciones (`5 s`, `15 s`), cronogramas, caso límite de fusión de clics rápidos y tabla gesto × estado. |
| **12** | [12_emergency_routines.md](12_emergency_routines.md) | Máquina de fases `emergency_phase_t` (`NONE`, `PENDING_ACK`, `ACKED`), despertar desde `suspended_idle`/`critical_idle`, backoff de reintentos (`1s..30s`), entrega confiable de rutina (`0x02` cada `5 s` hasta `0x46`, `routine_delivery_t` y `joya/routine_event`) y matriz de escenarios. |
| **13** | [13_haptic_system.md](13_haptic_system.md) | Driver `DRV2605` (`0x5A`/`0x5B`, `P0.07`, modo RTP a `127` sobre `OD_CLAMP = 0x72` a `2,5 V`), autodiagnóstico bajo demanda `DRV2605_MODE_DIAGNOSTIC` (`0x72` → `0xA1 RR SS`), `nbm_bypass_init` huérfana en `0x2E`, los 8 patrones hápticos, compuerta por batería e indicador LED de DK. |
| **14** | [14_battery_power.md](14_battery_power.md) | Circuito `SAADC AIN7` y divisor `120 kΩ / 82 kΩ`, ecuaciones paso a paso de conversión a mV, monitoreo (`60 s`), lectura bajo demanda (`0x73`) y votación `5/6` (`10 s`), umbrales efectivos (`3500`/`3400 mV` + `50 mV` histéresis), `critical_idle`, ventana de `5 min` y perfil energético teórico. |
| **15** | [15_flash_persistence.md](15_flash_persistence.md) | Análisis profundo de Flash NOR (`512 KiB`) y `Settings/NVS` en `storage_partition` (`24 KiB` = 6 sectores efectivos): formato `nvs_ate`, deduplicación, borrado lógico vs. `nvs_gc`, inventario de las 4 claves activas (`app_id`, `emergency`, `routine_event`, `name` + legacy `routine`), cortes de energía y desgaste. |
| **16** | [16_ota_mcuboot.md](16_ota_mcuboot.md) | `MCUboot` (`SWAP_USING_MOVE`, `RSA-2048`, `SHA-256`), formato de imagen y TLV/trailer, transporte `MCUmgr/SMP` + CBOR sin reensamblado de peticiones, `ota_access.c` (`0x70`/`0x71`/timeout `2 min`), `test_image_guard.c` (`5 min`), `joya_console.py` (`0x41..0x46`, `0x70..0x73`) y 7 diagramas de flujo OTA. |
| **17** | [17_security_privacy.md](17_security_privacy.md) | Modelo de seguridad y privacidad: autorización por conexión vs. global, ausencia de `BT_SMP`/`BT_CTLR_PRIVACY`, exposición RF (nombre personalizado, MAC estática, eliminación del iBeacon de emergencia), firma OTA, remanencia en Flash y matriz de amenazas. |
| **18** | [18_error_handling.md](18_error_handling.md) | Filosofía *RAM-first* y *fail-fast* en Test, característica `DIAGNOSTICS` (`0xA0 MM`, `0xA1 RR SS` y `0xE1..0xE5`), catálogo completo de códigos internos/ATT/SMP, retornos ignorados, modos degradados, `wdt_guard` y `fatal_recovery`. |
| **19** | [19_timers_parameters.md](19_timers_parameters.md) | Referencia centralizada de todos los temporizadores, intervalos, umbrales, constantes, buffers, prioridades y stacks del sistema, literales mágicos hardcodeados e inconsistencias entre parámetros. |
| **20** | [20_code_reference.md](20_code_reference.md) | Índice maestro de código fuente, grafo de `#include` (ciclo cuádruple) e inventarios globales de constantes, enums, structs, callbacks y variables. Se desglosa en tres submódulos:<br/>• [20a_core_fsm_comm.md](code_reference/20a_core_fsm_comm.md) (`main`, `app_state`, `app_comm`, `emergency_phase`, `routine_delivery`)<br/>• [20b_ble_ota.md](code_reference/20b_ble_ota.md) (`ble_driver`, `ibeacon_policy`, `ota_access`, `test_image_guard`, `diagnostics`)<br/>• [20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md) (`button`, `haptics`, `haptics_test_indicator`, `battery`, `flash_memory`, `wdt_guard`, `fatal_recovery`, `tests/`) |
| **21** | [21_use_cases.md](21_use_cases.md) | Reconstrucción de extremo a extremo de **33+ casos de uso** operativos, de error y de recuperación (encendido, setup, autenticación, emergencias, rutinas, batería, suspensión, factory reset, OTA, rollback, diagnósticos `0x72`/`0x73`, fallos I²C/NVS/BLE) con diagramas de secuencia. |
| **22** | [22_resources_performance.md](22_resources_performance.md) | Huella real de Flash y SRAM en `MCUboot` y aplicación, política sin heap (`HEAP_MEM_POOL_SIZE=0`), inventario de stacks y márgenes sin MPU, buffers BLE/MCUmgr/NVS, presupuesto de latencia extremo a extremo, throughput OTA y cuellos de botella. |
| **23** | [23_known_limitations.md](23_known_limitations.md) | Análisis objetivo de supuestos, deuda técnica, código residual y riesgos vigentes en `v2.4.0` (`5eedca4`), con trazabilidad evolutiva de hallazgos resueltos respecto de `v2.2.4`–`c1128e5`, clasificados por severidad, evidencia, certeza y alternativas de mejora. |
| **24** | [24_glossary.md](24_glossary.md) | Glosario técnico contextualizado a Joya (Zephyr, Devicetree, Kconfig, BLE/GATT/iBeacon, NVS, SAADC, DRV2605/NBM5100A, MCUboot/MCUmgr/SMP/CBOR, concurrencia y máquina de estados). |
| **25** | [25_documentation_coverage.md](25_documentation_coverage.md) | Matriz de trazabilidad y cobertura documental frente al 100 % de archivos, módulos, comandos, claves persistentes, estados, errores y dependencias externas en `v2.4.0` (`5eedca4`), incluyendo exclusiones y puntos pendientes de validación experimental. |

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
| **Arranque** | [src/main.c](../../firmware/src/main.c), [include/main.h](../../firmware/include/main.h) | Orquesta la secuencia de inicialización, distingue imagen confirmada de OTA `Test`, registra diagnósticos de arranque y entra en `k_sleep(K_FOREVER)`. |
| **FSM y Eventos** | [src/app_state.c](../../firmware/src/app_state.c), [include/app_state.h](../../firmware/include/app_state.h) | Aloja `event_queue` (`20` slots) y `fsm_thread_id`; gobierna estados, ventanas de setup/crítica, reintentos de emergencia, rutinas, suspensión y factory reset. |
| **Protocolo de Comandos** | [src/app_comm.c](../../firmware/src/app_comm.c), [include/app_comm.h](../../firmware/include/app_comm.h) | Traduce escrituras GATT `RX`/`RX_AUTH` y eventos de conexión a eventos de la FSM; define el catálogo de opcodes Joya/App. |
| **Driver BLE e iBeacon** | [src/ble_driver.c](../../firmware/src/ble_driver.c), [include/ble_driver.h](../../firmware/include/ble_driver.h), [include/ibeacon_policy.h](../../firmware/include/ibeacon_policy.h) | Define los 4 servicios GATT, gestiona publicidad conectable + iBeacon `...6001`, ciclo de vida de `current_conn`, autenticación de enlace y notificaciones. |
| **Control de Acceso OTA** | [src/ota_access.c](../../firmware/src/ota_access.c), [include/ota_access.h](../../firmware/include/ota_access.h) | Registra/desregistra dinámicamente el servicio GATT `SMP` (`0x70`/`0x71`/timeout `2 min`/desconexión) y supervisa hooks de carga `MCUmgr`. |
| **Guardián de Imagen Test** | [src/test_image_guard.c](../../firmware/src/test_image_guard.c), [include/test_image_guard.h](../../firmware/include/test_image_guard.h) | Arma el plazo fatal de `5 min` en imágenes no confirmadas y lo cancela al recibir `MGMT_EVT_OP_IMG_MGMT_DFU_CONFIRMED`. |
| **Diagnósticos GATT** | [src/diagnostics.c](../../firmware/src/diagnostics.c), [include/diagnostics.h](../../firmware/include/diagnostics.h) | Acumula la máscara de inicialización `0xA0 MM` y despacha resultados de diagnóstico háptico (`0xA1 RR SS`) y errores (`0xE1..0xE5`) por `DIAGNOSTICS`. |
| **Botón** | [src/button.c](../../firmware/src/button.c), [include/button.h](../../firmware/include/button.h) | Configura `P0.13` (`GPIOTE` ambos flancos), ejecuta debounce (`50 ms`), ventana multiclic (`900 ms`, `< 5 s`) y detección de retenciones (`5 s` / `15 s`). |
| **Sistema Háptico** | [src/haptics.c](../../firmware/src/haptics.c), [include/haptics.h](../../firmware/include/haptics.h), [src/haptics_test_indicator.c](../../firmware/src/haptics_test_indicator.c) | Inicializa y controla el `DRV2605` por I²C + `P0.07`, reproduce los 8 patrones RTP (`127`) con gestión PM de `i2c0` y ejecuta autodiagnóstico (`0x72`). |
| **Monitor de Batería** | [src/battery.c](../../firmware/src/battery.c), [include/battery.h](../../firmware/include/battery.h) | Mide `VBAT` por `SAADC AIN7`, clasifica con umbrales `3500`/`3400 mV` (+`50 mV` histéresis), confirma por votación `5/6` y responde consultas `0x73`. |
| **Persistencia y Dominio** | [src/flash_memory.c](../../firmware/src/flash_memory.c), `include/flash_memory.h`, [src/emergency_phase.c](../../firmware/src/emergency_phase.c), [include/routine_delivery.h](../../firmware/include/routine_delivery.h) | Gestiona las 4 claves activas `joya/*` en `Settings/NVS` con política *RAM-first*, transiciones de emergencia y entrega con `ACK` de rutina (`joya/routine_event`). |
| **Watchdog y Recuperación** | [src/wdt_guard.c](../../firmware/src/wdt_guard.c), [include/wdt_guard.h](../../firmware/include/wdt_guard.h), [src/fatal_recovery.c](../../firmware/src/fatal_recovery.c) | Configura `WDT0` (`30 s`), supervisa progreso de `main()`, `fsm_thread_id` y `sysworkq`, y fuerza `NVIC_SystemReset()` ante errores fatales o asserts BLE. |
