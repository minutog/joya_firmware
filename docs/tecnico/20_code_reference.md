# 20. Referencia Maestra del Código Fuente e Inventarios Globales

> **Alcance y corte documental**: Esta sección constituye el mapa maestro navegable y el catálogo exhaustivo del **100 % de los archivos, dependencias de preprocesador, macros, enumeraciones, estructuras, callbacks, funciones públicas/internas y variables de estado** del firmware de Joya en la versión actual **`v2.4.0`** (commit `5eedca4`) sobre **Zephyr RTOS 4.2.0** (`nRF52832-QFAA`). La referencia línea por línea y función por función bajo la plantilla de 22 puntos de ingeniería se organiza en tres volúmenes modulares dentro de `docs/tecnico/code_reference/`:
> - [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md): Núcleo de arranque, máquina de estados finitos (FSM), protocolo de aplicación y políticas puras de dominio.
> - [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md): Controlador/fachada BLE GATT e iBeacon, control dinámico de acceso OTA SMP, guarda de rollback de imagen de prueba y telemetría de diagnóstico.
> - [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md): Periféricos físicos (pulsador GPIO, háptica I2C `DRV2605`, monitor SAADC de batería), persistencia `Settings`/`NVS`, supervisor de watchdog `WDT0` y manejadores de fallos fatales.

---

## 20.1. Organización Modular de la Referencia y Mapeo Completo de Archivos

### 20.1.1. Estructura de los tres subdocumentos de referencia detallada

| Subdocumento | Dominio arquitectónico | Cabeceras cubiertas (`include/*.h`) | Fuentes cubiertos (`src/*.c`) | Capítulos transversales relacionados |
|---|---|---|---|---|
| [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) | Arranque, orquestación central FSM, despacho de comandos GATT y modelos puros de dominio (fases de emergencia y entrega confirmada de rutina) | [`include/main.h`](../../firmware/include/main.h), [`include/app_state.h`](../../firmware/include/app_state.h), [`include/app_comm.h`](../../firmware/include/app_comm.h), [`include/emergency_phase.h`](../../firmware/include/emergency_phase.h), [`include/routine_delivery.h`](../../firmware/include/routine_delivery.h) | [`src/main.c`](../../firmware/src/main.c), [`src/app_state.c`](../../firmware/src/app_state.c), [`src/app_comm.c`](../../firmware/src/app_comm.c), [`src/emergency_phase.c`](../../firmware/src/emergency_phase.c) | [`01_system_architecture.md`](01_system_architecture.md), [`04_boot_initialization.md`](04_boot_initialization.md), [`05_state_machine.md`](05_state_machine.md), [`06_concurrency.md`](06_concurrency.md), [`10_authentication.md`](10_authentication.md), [`12_emergency_routines.md`](12_emergency_routines.md) |
| [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) | Pila BLE GAP/GATT, doble advertising (`ADV_IND` + `iBeacon`), apertura/cierre dinámico de SMP MCUmgr, guarda de confirmación MCUboot y canal de diagnóstico `0xA0`/`0xA1`/`0xEx` | [`include/ble_driver.h`](../../firmware/include/ble_driver.h), [`include/ibeacon_policy.h`](../../firmware/include/ibeacon_policy.h), [`include/ota_access.h`](../../firmware/include/ota_access.h), [`include/test_image_guard.h`](../../firmware/include/test_image_guard.h), [`include/diagnostics.h`](../../firmware/include/diagnostics.h) | [`src/ble_driver.c`](../../firmware/src/ble_driver.c), [`src/ota_access.c`](../../firmware/src/ota_access.c), [`src/test_image_guard.c`](../../firmware/src/test_image_guard.c), [`src/diagnostics.c`](../../firmware/src/diagnostics.c) | [`07_ble_architecture.md`](07_ble_architecture.md), [`08_ibeacon.md`](08_ibeacon.md), [`09_gatt_protocol.md`](09_gatt_protocol.md), [`16_ota_mcuboot.md`](16_ota_mcuboot.md), [`17_security_privacy.md`](17_security_privacy.md), [`18_error_handling.md`](18_error_handling.md) |
| [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) | Interfaz física humana (botón y motor ERM vía `DRV2605`), telemetría energética SAADC, almacenamiento en Flash `NVS`, supervisión `NRF_WDT` y reinicio ante pánico | [`include/button.h`](../../firmware/include/button.h), [`include/haptics.h`](../../firmware/include/haptics.h), [`include/haptics_test_indicator.h`](../../firmware/include/haptics_test_indicator.h), [`include/battery.h`](../../firmware/include/battery.h), [`include/flash_memory.h`](../../firmware/include/flash_memory.h), [`include/wdt_guard.h`](../../firmware/include/wdt_guard.h) | [`src/button.c`](../../firmware/src/button.c), [`src/haptics.c`](../../firmware/src/haptics.c), [`src/haptics_test_indicator.c`](../../firmware/src/haptics_test_indicator.c), [`src/battery.c`](../../firmware/src/battery.c), [`src/flash_memory.c`](../../firmware/src/flash_memory.c), [`src/wdt_guard.c`](../../firmware/src/wdt_guard.c), [`src/fatal_recovery.c`](../../firmware/src/fatal_recovery.c) | [`02_hardware_devicetree.md`](02_hardware_devicetree.md), [`11_button.md`](11_button.md), [`13_haptic_system.md`](13_haptic_system.md), [`14_battery_power.md`](14_battery_power.md), [`15_flash_persistence.md`](15_flash_persistence.md), [`18_error_handling.md`](18_error_handling.md), [`19_timers_parameters.md`](19_timers_parameters.md) |

### 20.1.2. Mapeo completo de los 16 encabezados (`include/*.h`)

| # | Archivo encabezado | Líneas / Bytes | Guarda de inclusión | Responsabilidad principal | Estado epistemológico | Referencia detallada |
|---:|---|---:|---|---|---|---|
| 1 | [`include/app_comm.h`](../../firmware/include/app_comm.h) | 102 L / 3.176 B | `APP_COMM_H` | Intervalos de retransmisión (`EMERGENCY_RETRY_*_MS`, `ROUTINE_REPEAT_INTERVAL_MS`), callbacks BLE→FSM, validación/persistencia de `APP_ID` y enumeración de comandos (`0x01..0x73`) | **(a)** Implementado activo (con marcadores centinela y `0x07..0x09` comentados **(d)**) | [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) |
| 2 | [`include/app_state.h`](../../firmware/include/app_state.h) | 110 L / 2.638 B | `APP_STATE_H` | Definición de `SIZE_APP_ID`, `BLE_SETUP_TIMEOUT_MS`, `app_state_t`, `event_type_t` (33 eventos), `app_event_t` y API de cola/hilo FSM | **(a)** Implementado activo (incluye 2 estados residuales **(d)**: `STATE_SETUP_WAITING_NEW_IDENTIFIER`, `STATE_EMERGENCY`) | [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) |
| 3 | [`include/battery.h`](../../firmware/include/battery.h) | 40 L / 1.375 B | `JOYA_BATTERY_H_` | Umbrales SAADC (`3500`/`3400` mV, histéresis `50` mV), cadencias de muestreo/votación 5 de 6 y API del monitor de batería | **(a)** Implementado activo (4 funciones auxiliares exportadas sin llamador en `HEAD` **(d)**) | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 4 | [`include/ble_driver.h`](../../firmware/include/ble_driver.h) | 93 L / 4.178 B | `BLE_DRIVER_H` | UUIDs de 128 bits de los 4 servicios GATT de Joya, bytes de iBeacon y API de publicidad, sesión autenticada y notificaciones (`ble_send_payload_authenticated`) | **(a)** Implementado activo (contiene 1 prototipo huérfano sin definición **(d)**: `ble_start_setup_advertising_backup`) | [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) |
| 5 | [`include/button.h`](../../firmware/include/button.h) | 31 L / 847 B | `BUTTON_H` | Constantes temporales de antirrebote (`50 ms`), ventana multiclic (`900 ms`) y pulsaciones largas (`5`/`15 s`), API GPIO | **(a)** Implementado activo (`extern struct k_msgq event_queue` no consumida directamente por `button.c` **(d)**) | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 6 | [`include/diagnostics.h`](../../firmware/include/diagnostics.h) | 27 L / 753 B | `DIAGNOSTICS_H` | Bits de autodiagnóstico de arranque (`DIAG_INIT_*`), prefijo `DIAG_HAPTIC_RESULT` (`0xA1`) y códigos de error asíncronos (`0xE1..0xE5`) | **(a)** Implementado activo | [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) |
| 7 | [`include/emergency_phase.h`](../../firmware/include/emergency_phase.h) | 25 L / 662 B | `EMERGENCY_PHASE_H` | Máquina pura de 3 fases de emergencia (`EMERGENCY_NONE`, `EMERGENCY_PENDING_ACK`, `EMERGENCY_ACKED`) y decodificación segura desde Flash | **(a)** Implementado activo y cubierto por test unitario en host | [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) |
| 8 | [`include/flash_memory.h`](../../firmware/include/flash_memory.h) | 66 L / 1.812 B | `FLASH_MEMORY_H` | Constantes de nombre BLE (`"Joya"`, `"Joya de "`, máx. `31` B) y API de caché RAM + persistencia `Settings`/`NVS` (`joya/routine_event`) | **(a)** Implementado activo | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 9 | [`include/haptics.h`](../../firmware/include/haptics.h) | 109 L / 3.054 B | `HAPTICS_H` | Registros y modos del `DRV2605` (incl. `DRV2605_MODE_DIAGNOSTIC = 0x06`, `HAPTIC_RTP_INTENSITY = 127`), patrones RTP, autodiagnóstico (`HAPTICS_DIAG_*`) y bloqueo energético | **(a)** Implementado activo (`enum haptics_effect`, `haptics_play_effect` y `haptics_is_ready` sin llamadores externos en `HEAD` **(d)**) | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 10 | [`include/haptics_test_indicator.h`](../../firmware/include/haptics_test_indicator.h) | 11 L / 336 B | `JOYA_HAPTICS_TEST_INDICATOR_H_` | Fachada condicional (`CONFIG_JOYA_HAPTICS_TEST_INDICATOR`) hacia LED0 de placa de desarrollo `nrf52dk` | **(a)** Macro vacía `do { } while (0)` en producción; **(d)** diagnóstico opcional de banco | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 11 | [`include/ibeacon_policy.h`](../../firmware/include/ibeacon_policy.h) | 16 L / 311 B | `IBEACON_POLICY_H` | `ble_ibeacon_mode_t` y función pura `static inline ibeacon_mode_for_state(bool has_app_id)` sin dependencias de Zephyr | **(a)** Implementado activo y cubierto por test unitario en host | [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) |
| 12 | [`include/main.h`](../../firmware/include/main.h) | 0 L / 0 B | *(ninguna)* | Archivo completamente vacío, no incluido por ninguna unidad de traducción | **(d)** Artefacto residual histórico | [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) |
| 13 | [`include/ota_access.h`](../../firmware/include/ota_access.h) | 13 L / 315 B | `OTA_ACCESS_H` | Interfaz de control dinámico del servicio GATT `SMP` (`MCUmgr`) y consulta de transferencia DFU activa | **(a)** Implementado activo | [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) |
| 14 | [`include/routine_delivery.h`](../../firmware/include/routine_delivery.h) | 48 L / 1.162 B | `ROUTINE_DELIVERY_H` | `routine_delivery_t` y 5 funciones `static inline` (`routine_delivery_press`, `disconnect`, `sent`, `ack`, `clear`) para un evento de rutina sin estado pendiente de `0x46` | **(a)** Implementado activo y cubierto por test unitario en host | [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) |
| 15 | [`include/test_image_guard.h`](../../firmware/include/test_image_guard.h) | 10 L / 297 B | `TEST_IMAGE_GUARD_H` | Interfaz del temporizador autónomo de 5 minutos para reversión automática (`rollback`) de imágenes MCUboot en modo `Test` | **(a)** Implementado activo | [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) |
| 16 | [`include/wdt_guard.h`](../../firmware/include/wdt_guard.h) | 14 L / 357 B | `WDT_GUARD_H` | API de inicialización de `WDT0`, señalización de fin de arranque (`main_ready`) e instrumentación de progreso de la FSM | **(a)** Implementado activo | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |

### 20.1.3. Mapeo completo de los 15 archivos fuente (`src/*.c`)

Todos los archivos fuente se enlazan en el binario de aplicación mediante [`CMakeLists.txt`](../../firmware/CMakeLists.txt) (líneas 16–35): 14 de forma incondicional en `target_sources(app PRIVATE ...)` y 1 de forma condicional mediante `target_sources_ifdef(CONFIG_JOYA_HAPTICS_TEST_INDICATOR ...)`.

| # | Archivo fuente | Líneas / Bytes | Inclusión CMake | Contextos de ejecución que tocan su código | Referencia detallada |
|---:|---|---:|---|---|---|
| 1 | [`src/main.c`](../../firmware/src/main.c) | 89 L / 2.662 B | Siempre (`CMakeLists.txt:17`) | Hilo `main` (prioridad `0`, stack `4096 B`), queda dormido en `k_sleep(K_FOREVER)` tras arranque | [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) |
| 2 | [`src/app_comm.c`](../../firmware/src/app_comm.c) | 91 L / 2.902 B | Siempre (`CMakeLists.txt:18`) | Hilo receptor BLE Host (`BT_RX`, prioridad coop `-9` / `CONFIG_BT_RX_PRIO=8`) y `fsm_thread_id` (prio `5`) | [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) |
| 3 | [`src/app_state.c`](../../firmware/src/app_state.c) | 1.179 L / 40.753 B | Siempre (`CMakeLists.txt:19`) | `fsm_thread_id` (prio `5`, stack `4098 B`), `sysworkq` (prio coop `-1`), `main`, `BT_RX`, ISR `GPIOTE` (`add_event*`) | [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) |
| 4 | [`src/ble_driver.c`](../../firmware/src/ble_driver.c) | 784 L / 23.059 B | Siempre (`CMakeLists.txt:20`) | `main`, `fsm_thread_id`, `BT_RX` (callbacks GAP/GATT/CCC), `sysworkq` (`ibeacon_stop_work`, `diagnostics_work`, `haptics_diagnostic_work`, `battery_monitor_work`) | [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) |
| 5 | [`src/ota_access.c`](../../firmware/src/ota_access.c) | 148 L / 4.061 B | Siempre (`CMakeLists.txt:21`) | `main`, `fsm_thread_id`, `BT_RX` (`on_disconnected`), `mcumgr_wq` (prio `3`, hooks DFU), `sysworkq` (`idle_close_work`) | [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) |
| 6 | [`src/test_image_guard.c`](../../firmware/src/test_image_guard.c) | 61 L / 1.643 B | Siempre (`CMakeLists.txt:22`) | `main` (solo en boot `Test`), `mcumgr_wq` (hook `DFU_CONFIRMED`), `sysworkq` (`confirmation_deadline_work`) | [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) |
| 7 | [`src/button.c`](../../firmware/src/button.c) | 190 L / 4.324 B | Siempre (`CMakeLists.txt:23`) | `main` (`button_init`), ISR `GPIOTE` (`button_isr_handler`), `sysworkq` (`debounce_work`, `click_window_work`, `factory_hold_work`) | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 8 | [`src/haptics.c`](../../firmware/src/haptics.c) | 833 L / 20.321 B | Siempre (`CMakeLists.txt:24`) | `main`, `fsm_thread_id`, `sysworkq` (`haptics_pattern_work`, `haptics_effect_work`, `haptics_diagnostic_work`) | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 9 | [`src/flash_memory.c`](../../firmware/src/flash_memory.c) | 366 L / 9.541 B | Siempre (`CMakeLists.txt:25`) | `main` (`storage_init` + callback `app_settings_set`), `fsm_thread_id`, `BT_RX` (`on_name_write`, `on_name_read`) | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 10 | [`src/emergency_phase.c`](../../firmware/src/emergency_phase.c) | 31 L / 806 B | Siempre (`CMakeLists.txt:26`) | Funciones puras sin estado invocadas desde `main` (`settings_load`) y `fsm_thread_id` | [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md) |
| 11 | [`src/diagnostics.c`](../../firmware/src/diagnostics.c) | 83 L / 2.325 B | Siempre (`CMakeLists.txt:27`) | `main`, `fsm_thread_id`, `BT_RX`, `sysworkq` (`diagnostics_work`), potencialmente ISR (`k_spin_lock`) | [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) |
| 12 | [`src/battery.c`](../../firmware/src/battery.c) | 385 L / 11.150 B | Siempre (`CMakeLists.txt:28`) | `main` (`battery_init`, `battery_monitor_start`), `fsm_thread_id` (`0x73` bajo demanda), `sysworkq` (`battery_monitor_work`) | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 13 | [`src/wdt_guard.c`](../../firmware/src/wdt_guard.c) | 128 L / 3.636 B | Siempre (`CMakeLists.txt:29`) | `main`, `fsm_thread_id` (marcas atómicas de inicio/fin de evento), `sysworkq` (`guard_work`) | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 14 | [`src/fatal_recovery.c`](../../firmware/src/fatal_recovery.c) | 19 L / 402 B | Siempre (`CMakeLists.txt:30`) | Excepciones ARM Cortex-M4 (`HardFault`, `BusFault`, `UsageFault`, kernel oops) e ISR del controlador BLE (`LLL`/`ULL`) | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |
| 15 | [`src/haptics_test_indicator.c`](../../firmware/src/haptics_test_indicator.c) | 42 L / 996 B | Condicional `CONFIG_JOYA_HAPTICS_TEST_INDICATOR=y` (`CMakeLists.txt:33-35`; **excluido** en `joya_nrf52`) | `fsm_thread_id` y `sysworkq` (`test_led_off_work`) solo sobre `nrf52dk_nrf52832` | [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md) |

### 20.1.4. Mapeo de las 4 pruebas unitarias de host (`tests/*.c` y `tests/*.sh`)

El repositorio incluye cuatro pruebas unitarias autónomas escritas en C11 estándar que se compilan y ejecutan nativamente en el host POSIX mediante `cc -std=c11 -Wall -Wextra -Werror` sin requerir hardware nRF52 ni el árbol de Zephyr:

| # | Archivo de prueba | Líneas | Script ejecutor | Unidades bajo prueba | Cobertura funcional verificada |
|---:|---|---:|---|---|---|
| 1 | [`tests/test_emergency_phase.c`](../../tests/test_emergency_phase.c) | 72 L | [`tests/run_emergency_phase.sh`](../../tests/run_emergency_phase.sh) | [`src/emergency_phase.c`](../../firmware/src/emergency_phase.c), [`include/emergency_phase.h`](../../firmware/include/emergency_phase.h), [`include/ibeacon_policy.h`](../../firmware/include/ibeacon_policy.h) | Transiciones `NONE → PENDING_ACK → ACKED → NONE`, idempotencia de `EMERGENCY_TRIGGER`, ignorado de `EMERGENCY_ACK` en `NONE`, compatibilidad hacia atrás con el `bool` (`0`/`1`) de firmwares previos, rechazo de bytes corruptos (`>= 3` o puntero `NULL`), e invariancia absoluta de `ibeacon_mode_for_state()` frente a alertas de emergencia (`BLE_IBEACON_CONNECTION` depende solo de `has_app_id`). |
| 2 | [`tests/test_routine_delivery.c`](../../tests/test_routine_delivery.c) | 23 L | [`tests/run_routine_delivery.sh`](../../tests/run_routine_delivery.sh) | [`include/routine_delivery.h`](../../firmware/include/routine_delivery.h) | Máquina de entrega de 1 evento sin cola: rechazo de `routine_delivery_ack` antes de enviar en la conexión actual o tras desconectar (`sent_on_connection == false`), deduplicación de un segundo clic mientras el primero aguarda `0x46`, limpieza al confirmar `routine_delivery_ack` y preempción inmediata mediante `routine_delivery_clear` ante emergencia. |
| 3 | [`tests/test_routine_commands.c`](../../tests/test_routine_commands.c) | 64 L | [`tests/run_routine_commands.sh`](../../tests/run_routine_commands.sh) | [`src/app_comm.c`](../../firmware/src/app_comm.c) | Validación en caja blanca de `on_rx_write_handler`: rechazo de longitudes `0` o `2` (`-BT_ATT_ERR_INVALID_ATTRIBUTE_LEN`) y `offset != 0` (`-BT_ATT_ERR_INVALID_OFFSET`), despacho de `COMMAND_ROUTINE_ACK` (`0x46` → `EV_APP_ROUTINE_ACK`) y `COMMAND_BATTERY_DIAGNOSTIC` (`0x73` → `EV_APP_BATTERY_DIAGNOSTIC`), e ignorado silencioso de códigos retirados como `0x47`. |
| 4 | [`tests/test_pending_storage.c`](../../tests/test_pending_storage.c) | 157 L | [`tests/run_pending_storage.sh`](../../tests/run_pending_storage.sh) | [`src/flash_memory.c`](../../firmware/src/flash_memory.c), [`src/emergency_phase.c`](../../firmware/src/emergency_phase.c) | Prueba de caja blanca con dobles (`fakes`) en RAM de `Settings`: ignorado silencioso sin reescritura de registros legados `"joya/routine"` (`1 B` o `17 B`) en cada arranque, persistencia y restauración de `joya/app_id`, fases `joya/emergency` y `joya/routine_event` (`[0xA2, app_id]` / `0x00`), y eliminación completa de las 5 claves (incluida `"joya/routine"`) en `storage_factory_reset()`. |

### 20.1.5. Convención de los 22 puntos obligatorios y rigor epistemológico

En [`code_reference/20a_core_fsm_comm.md`](code_reference/20a_core_fsm_comm.md), [`code_reference/20b_ble_ota.md`](code_reference/20b_ble_ota.md) y [`code_reference/20c_peripherals_storage_wdt.md`](code_reference/20c_peripherals_storage_wdt.md), cada módulo y cada función (pública e interna `static`) se analiza cubriendo sistemáticamente las **22 dimensiones de ingeniería**: (1) Responsabilidad, (2) Dependencias, (3) API pública, (4) Funciones internas, (5) Parámetros, (6) Valores de retorno, (7) Códigos de error, (8) Precondiciones, (9) Postcondiciones, (10) Efectos secundarios, (11) Estado interno, (12) Variables globales y estáticas, (13) Contexto de ejecución, (14) Interacciones con otros módulos, (15) Recursos utilizados, (16) Concurrencia, (17) Consideraciones temporales, (18) Acceso a hardware, (19) Acceso a Flash, (20) Envío/recepción de eventos, (21) Comunicaciones BLE y (22) Clasificación epistemológica (`(a)` implementado en `v2.4.0` / `5eedca4`, `(b)` intención de diseño documentada en comentarios/tests, `(c)` comportamiento inferido de Zephyr/nRF52, `(d)` código residual/huérfano/no invocado, `(e)` dependiente de esquemático o calibración experimental).

---

## 20.2. Grafo Completo de Dependencias `#include` y Análisis de la Inclusión Circular Cuádruple

### 20.2.1. Grafo de dependencias entre encabezados del proyecto (`include/*.h`)

```mermaid
flowchart TD
    subgraph CICLO["Ciclo Cuádruple de Cabeceras Centrales"]
        AST["include/app_state.h (define SIZE_APP_ID = 16 en L4)"]
        BLD["include/ble_driver.h"]
        ACM["include/app_comm.h"]
        FLM["include/flash_memory.h"]
    end

    BTN["include/button.h"]
    BAT["include/battery.h"]
    DIAG["include/diagnostics.h"]
    EMPH["include/emergency_phase.h"]
    HAP["include/haptics.h"]
    HTI["include/haptics_test_indicator.h"]
    IBP["include/ibeacon_policy.h"]
    MAINH["include/main.h (vacío, 0 B)"]
    OTA["include/ota_access.h"]
    RDLV["include/routine_delivery.h"]
    TIG["include/test_image_guard.h"]
    WDT["include/wdt_guard.h"]

    AST -->|"L6"| BLD
    AST -->|"L7"| ACM
    AST -->|"L8"| FLM
    AST -->|"L9"| HAP

    BLD -->|"L9"| IBP
    BLD -->|"L10"| AST
    BLD -->|"L11"| ACM

    ACM -->|"L9"| AST

    FLM -->|"L8"| ACM
    FLM -->|"L9"| EMPH

    BTN -->|"L8"| AST
```

### 20.2.2. Grafo de inclusión desde las 15 unidades de traducción (`src/*.c`)

```mermaid
flowchart LR
    subgraph SRC["Unidades de Traducción (src/*.c)"]
        S_MAIN["src/main.c"]
        S_STATE["src/app_state.c"]
        S_COMM["src/app_comm.c"]
        S_EMER["src/emergency_phase.c"]
        S_BLE["src/ble_driver.c"]
        S_OTA["src/ota_access.c"]
        S_TIG["src/test_image_guard.c"]
        S_DIAG["src/diagnostics.c"]
        S_BTN["src/button.c"]
        S_HAP["src/haptics.c"]
        S_HTI["src/haptics_test_indicator.c"]
        S_BAT["src/battery.c"]
        S_FLM["src/flash_memory.c"]
        S_WDT["src/wdt_guard.c"]
        S_FAT["src/fatal_recovery.c (solo Zephyr + CMSIS)"]
    end

    H_BTN["button.h"]
    H_AST["app_state.h (núcleo del ciclo)"]
    H_ACM["app_comm.h"]
    H_BLD["ble_driver.h"]
    H_FLM["flash_memory.h"]
    H_EMPH["emergency_phase.h"]
    H_RDLV["routine_delivery.h"]
    H_OTA["ota_access.h"]
    H_TIG["test_image_guard.h"]
    H_DIAG["diagnostics.h"]
    H_HAP["haptics.h"]
    H_HTI["haptics_test_indicator.h"]
    H_BAT["battery.h"]
    H_WDT["wdt_guard.h"]

    S_MAIN --> H_BTN
    S_MAIN --> H_AST
    S_MAIN --> H_BAT
    S_MAIN --> H_TIG
    S_MAIN --> H_DIAG
    S_MAIN --> H_WDT

    S_STATE --> H_AST
    S_STATE --> H_BAT
    S_STATE --> H_OTA
    S_STATE --> H_DIAG
    S_STATE --> H_WDT
    S_STATE --> H_RDLV

    S_COMM --> H_ACM
    S_EMER --> H_EMPH

    S_BLE --> H_BLD
    S_BLE --> H_FLM
    S_BLE --> H_OTA
    S_BLE --> H_DIAG

    S_OTA --> H_OTA
    S_OTA --> H_AST

    S_TIG --> H_TIG

    S_DIAG --> H_DIAG
    S_DIAG --> H_BLD

    S_BTN --> H_BTN

    S_HAP --> H_HAP
    S_HAP --> H_HTI
    S_HAP --> H_DIAG

    S_HTI --> H_HTI

    S_BAT --> H_BAT
    S_BAT --> H_AST
    S_BAT --> H_BLD
    S_BAT --> H_HAP

    S_FLM --> H_FLM
    S_FLM --> H_DIAG

    S_WDT --> H_WDT
    S_WDT --> H_AST
```

### 20.2.3. Explicación técnica de la inclusión circular cuádruple (`app_state.h` ↔ `ble_driver.h` ↔ `app_comm.h` ↔ `flash_memory.h`)

En el código actual existe un ciclo fuertemente conexo formado por cuatro encabezados:
1. [`include/app_state.h`](../../firmware/include/app_state.h) (líneas 6–8) incluye `"ble_driver.h"`, `"app_comm.h"` y `"flash_memory.h"`.
2. [`include/ble_driver.h`](../../firmware/include/ble_driver.h) (líneas 10–11) incluye `"app_state.h"` y `"app_comm.h"`.
3. [`include/app_comm.h`](../../firmware/include/app_comm.h) (línea 9) incluye `"app_state.h"`.
4. [`include/flash_memory.h`](../../firmware/include/flash_memory.h) (línea 8) incluye `"app_comm.h"` (que a su vez reingresa en `"app_state.h"`).

En C estándar, las guardas `#ifndef ... #define ... #endif` evitan la recursión infinita del preprocesador, pero **cortocircuitan** la segunda aparición de un encabezado antes de que sus tipos (`typedef`, `enum`, `struct`) hayan sido declarados. La razón exacta por la cual las 15 unidades de traducción compilan sin errores independientemente de cuál de los cuatro encabezados se incluya primero obedece a **tres propiedades estructurales simultáneas**:

1. **Posición deliberada de `#define SIZE_APP_ID 16` antes del bloque `#include` en [`include/app_state.h`](../../firmware/include/app_state.h) (línea 4)**:
   ```c
   #ifndef APP_STATE_H
   #define APP_STATE_H

   #define SIZE_APP_ID 16

   #include "ble_driver.h"
   #include "app_comm.h"
   #include "flash_memory.h"
   #include "haptics.h"
   ```
   Al colocar `#define SIZE_APP_ID 16` en la línea 4 —inmediatamente después de `#define APP_STATE_H` y **antes** de las líneas 6–8—, el símbolo `SIZE_APP_ID` queda definido en la tabla de macros del preprocesador **antes** de que el preprocesador descienda hacia `ble_driver.h`, `app_comm.h` o `flash_memory.h`, incluso cuando `app_state.h` es el archivo raíz y sus `typedef` (líneas 23–78) todavía no fueron leídos.

2. **Ausencia total de tipos por valor de `app_state.h` en las firmas de `ble_driver.h`, `app_comm.h` y `flash_memory.h`**:
   - Cuando una unidad incluye primero [`include/app_state.h`](../../firmware/include/app_state.h) (p. ej. [`src/app_state.c`](../../firmware/src/app_state.c), [`src/button.c`](../../firmware/src/button.c) o [`src/wdt_guard.c`](../../firmware/src/wdt_guard.c)), `APP_STATE_H` ya vale `1` al entrar a [`include/ble_driver.h`](../../firmware/include/ble_driver.h) (línea 10) y [`include/app_comm.h`](../../firmware/include/app_comm.h) (línea 9). Por consiguiente, durante el procesamiento completo de `ble_driver.h`, `app_comm.h` y `flash_memory.h`, los tipos `app_state_t`, `event_type_t` y `app_event_t` **aún no existen**.
   - Esto no falla porque ninguna declaración en `ble_driver.h` (líneas 45–90), `app_comm.h` (líneas 15–85) ni `flash_memory.h` (líneas 18–63) utiliza `app_state_t`, `event_type_t` ni `app_event_t`: solo emplean tipos enteros estándar, `bool`, punteros `struct bt_conn *`, `const struct bt_gatt_attr *`, `ble_ibeacon_mode_t` (definido previamente en [`include/ibeacon_policy.h`](../../firmware/include/ibeacon_policy.h), línea 9 de `ble_driver.h`) y `emergency_phase_t` (definido en [`include/emergency_phase.h`](../../firmware/include/emergency_phase.h), línea 9 de `flash_memory.h`).
   - Recíprocamente, cuando una unidad incluye primero [`include/flash_memory.h`](../../firmware/include/flash_memory.h) (como [`src/flash_memory.c`](../../firmware/src/flash_memory.c)) o [`include/app_comm.h`](../../firmware/include/app_comm.h) (como [`src/app_comm.c`](../../firmware/src/app_comm.c)), el preprocesador entra en `app_state.h`, define `SIZE_APP_ID`, procesa `ble_driver.h`, emite `app_state_t`/`event_type_t`/`app_event_t` (donde `struct bt_conn *` es válido en `app_event_t` tanto por la inclusión previa de `<zephyr/bluetooth/bluetooth.h>`/`<zephyr/bluetooth/conn.h>` como por la regla de C para punteros a `struct` incompleto), y finalmente retorna a terminar `app_comm.h` y `flash_memory.h`.

3. **Fragilidad latente e impacto práctico sobre compilación y pruebas**:
   - **Fragilidad de mantenimiento**: Si en una refactorización futura se agregase una firma que reciba o devuelva `app_state_t` o `event_type_t` dentro de `ble_driver.h`, `app_comm.h` o `flash_memory.h`, o si se moviera `#define SIZE_APP_ID 16` debajo de la línea 9 de `app_state.h` usándolo en algún encabezado del ciclo, la compilación se rompería con `unknown type name` dependiendo del orden de `#include` de cada `.c`.
   - **Contaminación transitiva de dependencias**: Incluir [`include/app_state.h`](../../firmware/include/app_state.h) —incluso desde módulos puramente de kernel/periférico como [`src/wdt_guard.c`](../../firmware/src/wdt_guard.c) (solo necesita `app_state_pending_events()`) o [`src/button.c`](../../firmware/src/button.c) (solo necesita `add_event()`)— arrastra transitivamente `<zephyr/bluetooth/bluetooth.h>`, `<zephyr/bluetooth/gatt.h>`, `<zephyr/settings/settings.h>`, `<zephyr/drivers/i2c.h>` y `<zephyr/drivers/gpio.h>` en 11 de los 15 archivos `.c`.
   - **Impacto directo verificado en tests de host**: Para poder probar [`src/flash_memory.c`](../../firmware/src/flash_memory.c) y [`src/app_comm.c`](../../firmware/src/app_comm.c) en host Linux sin el árbol de cabeceras Bluetooth de Zephyr, [`tests/test_pending_storage.c`](../../tests/test_pending_storage.c) (líneas 2, 11–14) y [`tests/test_routine_commands.c`](../../tests/test_routine_commands.c) (líneas 1, 8–28) predefinen `#define FLASH_MEMORY_H` o `#define APP_COMM_H` antes de incluir el `.c` y redeclaran manualmente las macros y tipos mínimos necesarios con el fin de bloquear la cadena hacia `<zephyr/bluetooth/conn.h>`. En contraste, [`include/emergency_phase.h`](../../firmware/include/emergency_phase.h), [`include/ibeacon_policy.h`](../../firmware/include/ibeacon_policy.h) y [`include/routine_delivery.h`](../../firmware/include/routine_delivery.h) fueron diseñados como cabeceras hoja sin dependencias de Zephyr precisamente para permitir pruebas unitarias limpias.

---

## 20.3. Tablas de Inventario Global del 100 % de Símbolos del Proyecto

### 20.3.1. Inventario completo de constantes y macros (`#define`)

Se listan las **79 macros** definidas en los 16 encabezados (`include/*.h`) y 15 fuentes (`src/*.c`), agrupadas incluyendo guardas de inclusión y macros funcionales:

#### A. Macros funcionales de configuración, protocolo, registros y tiempos (64 macros)

| # | Macro | Valor exacto / Expresión | Valor efectivo | Archivo y línea | Propósito técnico |
|---:|---|---|---|---|---|
| 1 | `SIZE_APP_ID` | `16` | `16` bytes (`128 bits`) | [`include/app_state.h:4`](../../firmware/include/app_state.h#L4) | Longitud fija del identificador criptográfico/secreto `APP_ID` en RAM, GATT y NVS |
| 2 | `EMERGENCY_RETRY_INITIAL_MS` | `1000` | `1.000 ms` (`1 s`) | [`include/app_comm.h:11`](../../firmware/include/app_comm.h#L11) | Primer intervalo de retransmisión de `COMMAND_EMERGENCY` (`0x04`) |
| 3 | `EMERGENCY_RETRY_FAST_MS` | `2000` | `2.000 ms` (`2 s`) | [`include/app_comm.h:12`](../../firmware/include/app_comm.h#L12) | Segundo intervalo de retransmisión de emergencia |
| 4 | `EMERGENCY_RETRY_MEDIUM_MS` | `5000` | `5.000 ms` (`5 s`) | [`include/app_comm.h:13`](../../firmware/include/app_comm.h#L13) | Tercer intervalo de retransmisión de emergencia |
| 5 | `EMERGENCY_RETRY_SLOW_MS` | `10000` | `10.000 ms` (`10 s`) | [`include/app_comm.h:14`](../../firmware/include/app_comm.h#L14) | Cuarto intervalo de retransmisión de emergencia |
| 6 | `EMERGENCY_RETRY_VERY_SLOW_MS` | `30000` | `30.000 ms` (`30 s`) | [`include/app_comm.h:15`](../../firmware/include/app_comm.h#L15) | Quinto intervalo (asintótico/estacionario) de retransmisión de emergencia |
| 7 | `ROUTINE_REPEAT_INTERVAL_MS` | `5000` | `5.000 ms` (`5 s`) | [`include/app_comm.h:16`](../../firmware/include/app_comm.h#L16) | Intervalo de repetición de `COMMAND_ROUTINE` (`0x02`) hasta recibir `COMMAND_ROUTINE_ACK` (`0x46`) |
| 8 | `BLE_SETUP_TIMEOUT_MS` | `90000` | `90.000 ms` (`90 s`) | [`include/app_state.h:15`](../../firmware/include/app_state.h#L15) | Timeout de ventana de emparejamiento/setup tras 2 clics (`connection_timeout_work`) |
| 9 | `CRITICAL_WINDOW_MS` | `(5 * 60 * 1000)` | `300.000 ms` (`5 min`) | [`src/app_state.c:21`](../../firmware/src/app_state.c#L21) | Ventana temporal garantizada de publicidad BLE en batería crítica nivel 2 o imagen `Test` |
| 10 | `BATTERY_MONITOR_INTERVAL_MS` | `60000` | `60.000 ms` (`60 s`) | [`include/battery.h:6`](../../firmware/include/battery.h#L6) | Período nominal de muestreo SAADC de `VBAT` en régimen estacionario |
| 11 | `BATTERY_VERIFY_INTERVAL_MS` | `10000` | `10.000 ms` (`10 s`) | [`include/battery.h:7`](../../firmware/include/battery.h#L7) | Separación entre las 6 muestras de verificación tras detectar cruce de umbral (o en boot) |
| 12 | `BATTERY_VERIFY_SAMPLES` | `6` | `6` muestras | [`include/battery.h:8`](../../firmware/include/battery.h#L8) | Tamaño total de ráfaga de verificación SAADC |
| 13 | `BATTERY_VERIFY_MIN_VOTES` | `5` | `5` votos | [`include/battery.h:9`](../../firmware/include/battery.h#L9) | Mayoría calificada (`5/6`) exigida para confirmar cambio de nivel de batería |
| 14 | `BATTERY_RECHECK_INTERVAL_MS` | `1000` | `1.000 ms` (`1 s`) | [`include/battery.h:10`](../../firmware/include/battery.h#L10) | Intervalo rápido entre muestras cuando `recheck_requested == true` |
| 15 | `BATTERY_LEVEL_1_MV` | `3500` (`//3000`) | `3.500 mV` | [`include/battery.h:13`](../../firmware/include/battery.h#L13) | Umbral descendente de batería baja (Nivel 1: deshabilita motor háptico) |
| 16 | `BATTERY_LEVEL_2_MV` | `3400` (`//2900`) | `3.400 mV` | [`include/battery.h:14`](../../firmware/include/battery.h#L14) | Umbral descendente de batería crítica (Nivel 2: fuerza `critical_idle`) |
| 17 | `BATTERY_HYSTERESIS_MV` | `50` | `50 mV` | [`include/battery.h:20`](../../firmware/include/battery.h#L20) | Margen de histéresis ascendente para recuperar niveles (`> 3450 mV` y `> 3550 mV`) |
| 17 | `BATTERY_ADC_NODE` | `DT_PATH(zephyr_user)` | Nodo `/zephyr,user` | [`src/battery.c:14`](../../firmware/src/battery.c#L14) | Nodo Devicetree contenedor de `io-channels` (`battery` en `AIN7` / `P0.31`) |
| 18 | `BATTERY_R_TOP_KOHM` | `120` | `120 kΩ` | [`src/battery.c:15`](../../firmware/src/battery.c#L15) | Resistencia superior del divisor resistivo de `VBAT` |
| 19 | `BATTERY_R_BOTTOM_KOHM` | `82` | `82 kΩ` | [`src/battery.c:16`](../../firmware/src/battery.c#L16) | Resistencia inferior del divisor resistivo de `VBAT` (factor `202/82 ≈ 2,4634`) |
| 20 | `BT_UUID_JOYA_COMMANDS_SERVICE_VAL` | `BT_UUID_128_ENCODE(0xa407e00a, 0x00c1, 0x464d, 0x9173, 0x2cb8be585000)` | `...5000` (LE) | [`include/ble_driver.h:17`](../../firmware/include/ble_driver.h#L17) | UUID 128-bit del Servicio Primario de Comandos Joya |
| 21 | `BT_UUID_JOYA_TX_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585001)` | `...5001` (LE) | [`include/ble_driver.h:18`](../../firmware/include/ble_driver.h#L18) | UUID 128-bit de característica `TX` (Joya → App, `NOTIFY`, 1 B) |
| 22 | `BT_UUID_JOYA_RX_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585002)` | `...5002` (LE) | [`include/ble_driver.h:19`](../../firmware/include/ble_driver.h#L19) | UUID 128-bit de característica `RX` (App → Joya, `WRITE \| WRITE_WITHOUT_RESP`, 1 B) |
| 23 | `BT_UUID_JOYA_AUTH_SERVICE_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585100)` | `...5100` (LE) | [`include/ble_driver.h:22`](../../firmware/include/ble_driver.h#L22) | UUID 128-bit del Servicio Primario de Autenticación Joya |
| 24 | `BT_UUID_JOYA_RX_AUTH_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585101)` | `...5101` (LE) | [`include/ble_driver.h:23`](../../firmware/include/ble_driver.h#L23) | UUID 128-bit de característica `RX_AUTH` (escritura de `APP_ID`, 16 B) |
| 25 | `BT_UUID_JOYA_CONFIG_SERVICE_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585200)` | `...5200` (LE) | [`include/ble_driver.h:26`](../../firmware/include/ble_driver.h#L26) | UUID 128-bit del Servicio Primario de Configuración Joya |
| 26 | `BT_UUID_JOYA_NAME_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585201)` | `...5201` (LE) | [`include/ble_driver.h:27`](../../firmware/include/ble_driver.h#L27) | UUID 128-bit de característica de sufijo de nombre personalizado (`READ \| WRITE`) |
| 27 | `BT_UUID_JOYA_DIAGNOSTICS_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585202)` | `...5202` (LE) | [`include/ble_driver.h:28`](../../firmware/include/ble_driver.h#L28) | UUID 128-bit de característica de diagnóstico de boot/errores (`READ \| NOTIFY`) |
| 28 | `BT_UUID_JOYA_BATTERY_SERVICE_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585300)` | `...5300` (LE) | [`include/ble_driver.h:31`](../../firmware/include/ble_driver.h#L31) | UUID 128-bit del Servicio Primario de Batería Joya |
| 29 | `BT_UUID_JOYA_BATTERY_CHANGE_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585301)` | `...5301` (LE) | [`include/ble_driver.h:32`](../../firmware/include/ble_driver.h#L32) | UUID 128-bit de característica de cambio de nivel confirmado `0/1/2` (`NOTIFY`, 1 B) |
| 30 | `BT_UUID_JOYA_BATTERY_MEASUREMENT_VAL` | `BT_UUID_128_ENCODE(..., 0x2cb8be585302)` | `...5302` (LE) | [`include/ble_driver.h:33`](../../firmware/include/ble_driver.h#L33) | UUID 128-bit de característica de tensión `VBAT` en mV (`NOTIFY`, `uint16_t` LE, 2 B) |
| 31 | `JOYA_IBEACON_CONNECTION_UUID_BYTES` | `0xa4, 0x07, ..., 0x60, 0x01` | 16 bytes Big-Endian | [`include/ble_driver.h:37-39`](../../firmware/include/ble_driver.h#L37-L39) | Proximity UUID en orden de red para `connection_ibeacon_ad` (`...6001`) |
| 32 | `JOYA_ADV_NAME_SETUP` | `"Joya Setup"` | Cadena `10` B + `\0` | [`src/ble_driver.c:7`](../../firmware/src/ble_driver.c#L7) | Nombre GAP anunciado en `SCAN_RSP` durante emparejamiento inicial (`is_new_connection == true`) |
| 33 | `JOYA_SUFFIX_MAX_LEN` | `(JOYA_NAME_MAX_LEN - (sizeof(JOYA_NAME_PREFIX) - 1))` | `23` bytes | [`src/ble_driver.c:9`](../../firmware/src/ble_driver.c#L9) | Longitud máxima en bytes del sufijo aceptado en escritura GATT sobre `NAME` (`31 - 8`) |
| 35 | `DEBOUNTE_TIME_MS` | `50` | `50 ms` | [`include/button.h:12`](../../firmware/include/button.h#L12) | Ventana de antirrebote por software tras cada flanco GPIOTE (nota: grafía histórica `DEBOUNTE`) |
| 36 | `CLICK_WINDOW_MS` | `900` | `900 ms` | [`include/button.h:13`](../../firmware/include/button.h#L13) | Tiempo máximo de espera tras soltar un clic corto (`< 5000 ms`) para acumular multiclics (`1`, `2`, `3+`) |
| 37 | `BUTTON_SUSPEND_HOLD_MS` | `5000` | `5.000 ms` (`5 s`) | [`include/button.h:14`](../../firmware/include/button.h#L14) | Duración mínima de pulsación al soltar (`5..15 s`) para solicitar suspensión (`EV_BTN_SUSPEND_REQUEST`) |
| 38 | `BUTTON_FACTORY_RESET_HOLD_MS` | `15000` | `15.000 ms` (`15 s`) | [`include/button.h:15`](../../firmware/include/button.h#L15) | Umbral de pulsación mantenida para restauración de fábrica (`EV_BTN_FACTORY_THRESHOLD` / `RESET`) |
| 39 | `DIAG_INIT_BLE` | `(1u << 0)` | `0x01` | [`include/diagnostics.h:6`](../../firmware/include/diagnostics.h#L6) | Bit 0 del byte de estado de arranque `0xA0 MM`: éxito de `ble_driver_init()` |
| 40 | `DIAG_INIT_BUTTON` | `(1u << 1)` | `0x02` | [`include/diagnostics.h:7`](../../firmware/include/diagnostics.h#L7) | Bit 1 del byte `MM`: éxito de `button_init()` |
| 41 | `DIAG_INIT_SETTINGS` | `(1u << 2)` | `0x04` | [`include/diagnostics.h:8`](../../firmware/include/diagnostics.h#L8) | Bit 2 del byte `MM`: éxito de `storage_init()` |
| 42 | `DIAG_INIT_HAPTIC` | `(1u << 3)` | `0x08` | [`include/diagnostics.h:9`](../../firmware/include/diagnostics.h#L9) | Bit 3 del byte `MM`: éxito de `haptics_init()` |
| 43 | `DIAG_INIT_BATTERY` | `(1u << 4)` | `0x10` | [`include/diagnostics.h:10`](../../firmware/include/diagnostics.h#L10) | Bit 4 del byte `MM`: éxito conjunto de `battery_init()` + `battery_monitor_start()` |
| 44 | `DIAG_HAPTIC_RESULT` | `0xA1` | `0xA1` (`161`) | [`include/diagnostics.h:11`](../../firmware/include/diagnostics.h#L11) | Prefijo de trama de `3 B` (`0xA1 RR SS`) del diagnóstico háptico bajo demanda (`0x72`) |
| 45 | `JOYA_ADV_NAME_DEFAULT` | `"Joya"` | Cadena `4` B + `\0` | [`include/flash_memory.h:13`](../../firmware/include/flash_memory.h) | Nombre GAP por defecto en RAM cuando no hay personalización guardada |
| 46 | `JOYA_NAME_PREFIX` | `"Joya de "` | Cadena `8` B + `\0` | [`include/flash_memory.h:14`](../../firmware/include/flash_memory.h) | Prefijo obligatorio antepuesto al sufijo escrito por la app móvil |
| 47 | `JOYA_NAME_MAX_LEN` | `31` | `31` bytes útiles | [`include/flash_memory.h:15`](../../firmware/include/flash_memory.h) | Longitud máxima del nombre completo sin contar `\0` (compatible con `CONFIG_BT_DEVICE_NAME_MAX=32`) |
| 48 | `DRV2605_I2C_ADDR_LOW` | `0x5A` | `0x5A` (`90`) | [`include/haptics.h:10`](../../firmware/include/haptics.h#L10) | Dirección I2C primaria de 7 bits sondeada para el controlador Texas Instruments `DRV2605` |
| 49 | `DRV2605_I2C_ADDR_HIGH` | `0x5B` | `0x5B` (`91`) | [`include/haptics.h:11`](../../firmware/include/haptics.h#L11) | Dirección I2C alternativa sondeada si `0x5A` no responde con `ACK` |
| 50 | `DRV2605_REG_STATUS` | `0x00` | `0x00` | [`include/haptics.h:13`](../../firmware/include/haptics.h#L13) | Registro `STATUS` del `DRV2605` |
| 51 | `DRV2605_REG_MODE` | `0x01` | `0x01` | [`include/haptics.h:14`](../../firmware/include/haptics.h#L14) | Registro `MODE` del `DRV2605` |
| 52 | `DRV2605_REG_RTP_INPUT` | `0x02` | `0x02` | [`include/haptics.h:15`](../../firmware/include/haptics.h#L15) | Registro `RTP_INPUT` de amplitud en tiempo real |
| 53 | `DRV2605_REG_LIBRARY` | `0x03` | `0x03` | [`include/haptics.h:16`](../../firmware/include/haptics.h#L16) | Registro de selección de librería ROM de ondas hápticas |
| 54 | `DRV2605_REG_WAVESEQ1` | `0x04` | `0x04` | [`include/haptics.h:17`](../../firmware/include/haptics.h#L17) | Primer slot del secuenciador interno de ondas del `DRV2605` |
| 55 | `DRV2605_REG_WAVESEQ2` | `0x05` | `0x05` | [`include/haptics.h:18`](../../firmware/include/haptics.h#L18) | Segundo slot del secuenciador interno (puesto a `0x00` como terminador) |
| 56 | `DRV2605_REG_GO` | `0x0C` | `0x0C` | [`include/haptics.h:19`](../../firmware/include/haptics.h#L19) | Registro `GO` para disparar/sondear efectos o autodiagnóstico del `DRV2605` |
| 57 | `DRV2605_MODE_INTERNAL_TRIGGER` | `0x00` | `0x00` | [`include/haptics.h:21`](../../firmware/include/haptics.h#L21) | Modo de disparo interno por escritura en `GO` (saca al chip de `STANDBY`) |
| 58 | `DRV2605_MODE_RTP` | `0x05` | `0x05` | [`include/haptics.h:22`](../../firmware/include/haptics.h#L22) | Modo *Real-Time Playback* empleado por todos los patrones hápticos activos |
| 59 | `DRV2605_MODE_STANDBY` | `0x40` | `0x40` (bit 6) | [`include/haptics.h:23`](../../firmware/include/haptics.h#L23) | Modo `STANDBY` por software del `DRV2605` previo a cortar `haptic_en` |
| 60 | `DRV2605_MODE_DIAGNOSTIC` | `0x06` | `0x06` | [`include/haptics.h:24`](../../firmware/include/haptics.h#L24) | Modo de autodiagnóstico del actuador del `DRV2605` (`0x72` `COMMAND_HAPTIC_DIAGNOSTIC`) |
| 61 | `HAPTIC_RTP_OFF` | `0` | `0` | [`include/haptics.h:26`](../../firmware/include/haptics.h#L26) | Amplitud nula RTP (frenado/silencio entre pulsos) |
| 62 | `HAPTIC_RTP_MAX` | `127` | `127` (`0x7F`) | [`include/haptics.h:27`](../../firmware/include/haptics.h#L27) | Amplitud máxima positiva en formato RTP con signo (**no referenciada** en `.c`, **(d)** documental) |
| 63 | `DRV2605_REG_OD_CLAMP` | `0x17` | `0x17` | [`include/haptics.h:30`](../../firmware/include/haptics.h#L30) | Registro *Overdrive Clamp Voltage* del `DRV2605` |
| 64 | `DRV2605_OD_CLAMP_2V5` | `0x72` | `114` (`~2,50 V`) | [`include/haptics.h:31`](../../firmware/include/haptics.h#L31) | Límite de tensión en lazo abierto para motor ERM de `2,5 V` ($114 \times 0{,}02196\text{ V} \approx 2{,}503\text{ V}$) |
| 65 | `HAPTIC_RTP_INTENSITY` | `127` | `127` (`100 %` FS de `2,50 V`) | [`include/haptics.h:34`](../../firmware/include/haptics.h#L34) | Amplitud RTP uniforme usada en los 8 patrones hápticos activos |
| 66 | `DRV2605_REG_FEEDBACK_CONTROL` | `0x1A` | `0x1A` | [`include/haptics.h:35`](../../firmware/include/haptics.h#L35) | Registro de selección de actuador ERM vs. LRA |
| 67 | `DRV2605_REG_CONTROL3` | `0x1D` | `0x1D` | [`include/haptics.h:36`](../../firmware/include/haptics.h#L36) | Registro de configuración `ERM_OPEN_LOOP` y formato de datos RTP |
| 68 | `DRV2605_N_ERM_LRA` | `BIT(7)` | `0x80` | [`include/haptics.h:38`](../../firmware/include/haptics.h#L38) | Máscara bit 7 de `FEEDBACK_CONTROL` (`0` = ERM, `1` = LRA) |
| 69 | `DRV2605_ERM_OPEN_LOOP` | `BIT(5)` | `0x20` | [`include/haptics.h:39`](../../firmware/include/haptics.h#L39) | Máscara bit 5 de `CONTROL3` (`1` = operación ERM en lazo abierto) |
| 70 | `DRV2605_DATA_FORMAT_RTP` | `BIT(3)` | `0x08` | [`include/haptics.h:40`](../../firmware/include/haptics.h#L40) | Máscara bit 3 de `CONTROL3` (`0` = RTP con signo `[-128..127]`) |
| 71 | `HAPTIC_NODE` | `DT_PATH(zephyr_user)` | Nodo `/zephyr,user` | [`src/haptics.c:7`](../../firmware/src/haptics.c#L7) | Nodo Devicetree que declara `haptic_en_gpios` (`P0.07`) |
| 72 | `HAPTICS_DIAGNOSTIC_TIMEOUT_MS` | `2500` | `2.500 ms` (`2,5 s`) | [`src/haptics.c:58`](../../firmware/src/haptics.c#L58) | Plazo máximo de espera al bit `GO` durante el autodiagnóstico del actuador (`HAPTICS_DIAG_TIMEOUT`) |
| 70 | `haptics_test_indicator_request(battery_allows)` | `do { } while (0)` | No-op en producción | [`include/haptics_test_indicator.h:8`](../../firmware/include/haptics_test_indicator.h#L8) | Macro vacía cuando `CONFIG_JOYA_HAPTICS_TEST_INDICATOR` está desactivado |
| 71 | `TEST_LED_NODE` | `DT_ALIAS(led0)` | Alias `led0` | [`src/haptics_test_indicator.c:6`](../../firmware/src/haptics_test_indicator.c#L6) | Nodo LED de diagnóstico en `nrf52dk_nrf52832` |
| 72 | `OTA_IDLE_TIMEOUT` | `K_MINUTES(2)` | `120.000 ms` (`2 min`) | [`src/ota_access.c:8`](../../firmware/src/ota_access.c#L8) | Inactividad máxima del servicio GATT `SMP` antes de auto-desregistro |
| 73 | `WDT_TIMEOUT_MS` | `30000U` | `30.000 ms` (`30 s`) | [`src/wdt_guard.c:10`](../../firmware/src/wdt_guard.c#L10) | Ventana máxima de hardware `WDT0` antes de resetear el SoC |
| 74 | `GUARD_INTERVAL_MS` | `10000U` | `10.000 ms` (`10 s`) | [`src/wdt_guard.c:11`](../../firmware/src/wdt_guard.c#L11) | Período de inspección y alimentación de `guard_work` (3 chequeos por ventana WDT) |
| 75 | `FSM_STALL_MS` | `15000U` | `15.000 ms` (`15 s`) | [`src/wdt_guard.c:12`](../../firmware/src/wdt_guard.c#L12) | Umbral de bloqueo de evento en curso o estancamiento de `event_queue` |
| 76 | `WDT_CRV_TICKS` | `((uint32_t)(((uint64_t)WDT_TIMEOUT_MS * 32768ULL) / 1000ULL))` | `983040U` ticks | [`src/wdt_guard.c:13`](../../firmware/src/wdt_guard.c#L13) | Valor esperado en registro `NRF_WDT->CRV` ($983041 / 32768 \approx 30{,}00003\text{ s}$) |

#### B. Guardas de inclusión de preprocesador (15 macros)

`APP_COMM_H` ([`include/app_comm.h:2`](../../firmware/include/app_comm.h#L2) y redefinida como mock en [`tests/test_routine_commands.c:1`](../../tests/test_routine_commands.c#L1)), `APP_STATE_H` ([`include/app_state.h:2`](../../firmware/include/app_state.h#L2)), `JOYA_BATTERY_H_` ([`include/battery.h:2`](../../firmware/include/battery.h#L2)), `BLE_DRIVER_H` ([`include/ble_driver.h:2`](../../firmware/include/ble_driver.h#L2)), `BUTTON_H` ([`include/button.h:2`](../../firmware/include/button.h#L2)), `DIAGNOSTICS_H` ([`include/diagnostics.h:2`](../../firmware/include/diagnostics.h#L2)), `EMERGENCY_PHASE_H` ([`include/emergency_phase.h:2`](../../firmware/include/emergency_phase.h#L2)), `FLASH_MEMORY_H` ([`include/flash_memory.h:2`](../../firmware/include/flash_memory.h) y redefinida como mock en [`tests/test_pending_storage.c:2`](../../tests/test_pending_storage.c#L2)), `HAPTICS_H` ([`include/haptics.h:2`](../../firmware/include/haptics.h#L2)), `JOYA_HAPTICS_TEST_INDICATOR_H_` ([`include/haptics_test_indicator.h:2`](../../firmware/include/haptics_test_indicator.h#L2)), `IBEACON_POLICY_H` ([`include/ibeacon_policy.h:2`](../../firmware/include/ibeacon_policy.h#L2)), `OTA_ACCESS_H` ([`include/ota_access.h:2`](../../firmware/include/ota_access.h#L2)), `ROUTINE_DELIVERY_H` ([`include/routine_delivery.h:2`](../../firmware/include/routine_delivery.h#L2)), `TEST_IMAGE_GUARD_H` ([`include/test_image_guard.h:2`](../../firmware/include/test_image_guard.h#L2)) y `WDT_GUARD_H` ([`include/wdt_guard.h:2`](../../firmware/include/wdt_guard.h#L2)). ([`include/main.h`](../../firmware/include/main.h) está vacío y carece de guarda).

---

### 20.3.2. Inventario completo de enumeraciones (`enum`) y sus valores exactos

El proyecto define **12 enumeraciones** que totalizan **97 constantes enumeradas**:

| # | Tipo / Enumeración | Archivo y líneas | Constante enumerada | Valor numérico exacto | Uso efectivo en `HEAD` (`v2.4.0` / `5eedca4`) |
|---:|---|---|---|---:|---|
| 1 | `app_state_t` (`typedef enum`) | [`include/app_state.h:17-26`](../../firmware/include/app_state.h#L17-L26) | `STATE_UNPAIRED` | `0` | **(a)** Estado inicial de arranque y reposo sin vínculo o suspendido |
| | | | `STATE_SETUP_MODE` | `1` | **(a)** Publicitando tras 2 clics, ventana crítica o boot `Test` |
| | | | `STATE_SETUP_WAITING_IDENTIFIER` | `2` | **(a)** Conectado esperando/procesando escritura en `RX_AUTH` |
| | | | `STATE_SETUP_WAITING_NEW_IDENTIFIER` | `3` | **(d)** Residual: nunca asignado; solo listado defensivamente en `EV_BTN_2_PULSE` (`app_state.c:625`) |
| | | | `STATE_WAITING_NOTIFICATION_ENABLE` | `4` | **(a)** Enlace BLE establecido, esperando CCC `0x0001` en `TX` (admite `__fallthrough` si llega `APP_ID` antes) |
| | | | `STATE_BONDED_DISCONNECTED` | `5` | **(a)** Con `APP_ID` guardado y desconectado (publicitando `"Joya..."` + iBeacon) |
| | | | `STATE_AUTHENTICATED` | `6` | **(a)** Sesión BLE autenticada por coincidencia o registro de `APP_ID` |
| | | | `STATE_EMERGENCY` | `7` | **(d)** Residual: nunca asignado a `current_state` (la emergencia es ortogonal vía `joya_emergency_phase`); solo evaluado defensivamente en `app_state.c:627` |
| 2 | `event_type_t` (`typedef enum`) | [`include/app_state.h:28-70`](../../firmware/include/app_state.h#L28-L70) | `EV_BTN_1_PULSE` | `0` | **(a)** 1 clic corto (`< 5 s`) → evento de rutina sin estado (`0x02`) |
| | | | `EV_BTN_2_PULSE` | `1` | **(a)** 2 clics cortos → setup / reconexión / despertar |
| | | | `EV_BTN_FACTORY_THRESHOLD` | `2` | **(a)** Pulsación alcanza `15 s` → inicia patrón háptico de factory reset |
| | | | `EV_BTN_SUSPEND_REQUEST` | `3` | **(a)** Soltado tras `5..15 s` → inicia patrón háptico de suspensión |
| | | | `EV_BTN_EMERGENCY` | `4` | **(a)** `3+` clics cortos → despierta de reposo y activa alerta de emergencia (`0x04`) |
| | | | `EV_BTN_FACTORY_RESET` | `5` | **(a)** Soltado tras superar umbral de `15 s` → autoriza borrado y reboot |
| | | | `EV_BOOT_TEST_SETUP_REQUEST` | `6` | **(a)** Solicitud síncrona desde `main()` para abrir publicidad de imagen MCUboot `Test` |
| | | | `EV_APP_IDENTIFIER_RECEIVED` | `7` | **(a)** Escritura de 16 B recibida en `RX_AUTH` (`...5101`) |
| | | | `EV_EMERGENCY_RETRY` | `8` | **(a)** Vencimiento de `emergency_retry_work` para retransmitir `0x04` |
| | | | `EV_BATTERY_LEVEL_1` | `9` | **(a)** Mayoría 5/6 confirma batería baja (`<= 3500 mV`) |
| | | | `EV_BATTERY_LEVEL_2` | `10` | **(a)** Mayoría 5/6 confirma batería crítica (`<= 3400 mV`) |
| | | | `EV_BATTERY_NORMAL` | `11` | **(a)** Mayoría 5/6 confirma batería normal (`> 3500 mV` o histéresis `> 3550 mV`) |
| | | | `EV_BATTERY_RECHECK_DONE` | `12` | **(d)** Encolado por `battery_request_recheck()`, ignorado con `return` inmediato en `app_state.c:536-538` |
| | | | `EV_CRITICAL_WINDOW_TIMEOUT` | `13` | **(a)** Fin de ventana de 5 minutos (`critical_window_work`) |
| | | | `EV_BLE_CONNECTED` | `14` | **(a)** Enlace BLE establecido |
| | | | `EV_BLE_DISCONNECTED` | `15` | **(a)** Enlace BLE terminado |
| | | | `EV_BLE_TIMEOUT` | `16` | **(a)** Expiración de `90 s` en `STATE_SETUP_MODE` sin conectar |
| | | | `EV_BLE_RESTART_ADVERTISING` | `17` | **(a)** Reintento diferido (`10 ms` / `5 s`, máx. 3) de publicidad tras desconexión o boot |
| | | | `EV_BLE_NOTIFY_ENABLED` | `18` | **(a)** Suscripción CCC `0x0001` en característica `TX` (`...5001`) |
| | | | `EV_BLE_BATTERY_NOTIFY_ENABLED` | `19` | **(a)** Suscripción CCC `0x0001` en `BATTERY_CHANGE` (`...5301`) |
| | | | `EV_AUTH_DELIVERY_RETRY` | `20` | **(a)** Reintento (`200 ms`) de `COMMAND_ACK` diferido o repetición (`5 s`) de `COMMAND_ROUTINE` (`0x02`) |
| | | | `EV_APP_STOP_EMERGENCY` | `21` | **(a)** Comando `0x42` recibido en `RX` |
| | | | `EV_APP_FOLLOW_ME` | `22` | **(a)** Comando `0x43` recibido en `RX` (procesado solo si `is_in_emergency()`) |
| | | | `EV_APP_FRIEND_ROUTINE` | `23` | **(a)** Comando `0x45` recibido en `RX` (`HAPTICS_PATTERN_FRIEND_MSG`) |
| | | | `EV_APP_ROUTINE_ACK` | `24` | **(a)** Comando `0x46` recibido en `RX` (confirma entrega de `0x02` y limpia `joya/routine_event`) |
| | | | `EV_APP_BATTERY_DIAGNOSTIC` | `25` | **(a)** Comando `0x73` recibido en `RX` (mide `VBAT` bajo demanda y notifica en `...5302`) |
| | | | `EV_APP_ACK_EMERGENCY` | `26` | **(a)** Comando `0x41` recibido en `RX` |
| | | | `EV_APP_FRIEND_EMERGENCY` | `27` | **(a)** Comando `0x44` recibido en `RX` (procesado solo fuera de emergencia propia) |
| | | | `EV_APP_OTA_ENABLE` | `28` | **(a)** Comando `0x70` recibido en `RX` |
| | | | `EV_APP_OTA_DISABLE` | `29` | **(a)** Comando `0x71` recibido en `RX` |
| | | | `EV_APP_HAPTIC_DIAGNOSTIC` | `30` | **(a)** Comando `0x72` recibido en `RX` (ejecuta autodiagnóstico DRV2605 y emite `0xA1 RR SS`) |
| | | | `EV_OTA_UPDATE_STOPPED` | `31` | **(a)** Transferencia DFU abortada/detenida sin quedar `pending` |
| | | | `EV_HAPTICS_SUSPEND_DONE` | `32` | **(a)** Fin del patrón háptico `HAPTICS_PATTERN_SUSPEND` |
| | | | `EV_HAPTICS_FACTORY_DONE` | `33` *(índice `32` base 0; 33 constantes `0..32`)* | **(a)** Fin del patrón háptico `HAPTICS_PATTERN_FACTORY_RESET` |
| 3 | `enum` anónimo de comandos | [`include/app_comm.h:71-100`](../../firmware/include/app_comm.h#L71-L100) | `INIT_JOYA_COMMAND` | `0x01` (`1`) | **(d)** Centinela inferior de rango Joya→App (no transmitido) |
| | | | `COMMAND_ROUTINE` | `0x02` (`2`) | **(a)** Evento de rutina sin estado (1 clic; repetido cada `5 s` hasta `0x46`, persistible en `joya/routine_event`) |
| | | | `COMMAND_EMERGENCY` | `0x04` (`4`) | **(a)** Alerta de emergencia (`3+` clics; reintentada hasta `0x41` o `0x42`) |
| | | | `COMMAND_ACK` | `0x05` (`5`) | **(a)** Confirmación de autenticación `APP_ID` y de comandos `0x41..0x44` |
| | | | `COMMAND_NACK` | `0x06` (`6`) | **(a)** Rechazo de `APP_ID` inválido |
| | | | `END_JOYA_COMMAND` | `0x0A` (`10`) | **(d)** Centinela superior de rango Joya→App (`0x07..0x09` comentados en L79–81) |
| | | | `INIT_APP_COMMAND` | `0x40` (`64`) | **(d)** Centinela inferior App→Joya (ignorado silenciosamente en `on_rx_write_handler`) |
| | | | `COMMAND_ACK_EMERGENCY` | `0x41` (`65`) | **(a)** Acuse de recibo de emergencia desde App |
| | | | `COMMAND_STOP_EMERGENCY` | `0x42` (`66`) | **(a)** Cierre definitivo de emergencia desde App |
| | | | `COMMAND_FOLLOW_ME` | `0x43` (`67`) | **(a)** Confirmación háptica de seguimiento durante emergencia activa (`0x05` + `FRIEND_MSG`) |
| | | | `COMMAND_FRIEND_EMERGENCY` | `0x44` (`68`) | **(a)** Alerta háptica de emergencia de contacto/amiga (`0x05` + `FRIEND_EMERGENCY`) |
| | | | `COMMAND_FRIEND_ROUTINE` | `0x45` (`69`) | **(a)** Aviso háptico de rutina de contacto/amiga (`FRIEND_MSG`, sin `0x05`) |
| | | | `COMMAND_ROUTINE_ACK` | `0x46` (`70`) | **(a)** Confirmación App→Joya del evento `0x02` (`EV_APP_ROUTINE_ACK`) |
| | | | `END_APP_COMMAND` | `0x49` (`73`) | **(d)** Centinela superior App→Joya (`0x47..0x48` reservados/ignorados) |
| | | | `COMMAND_OTA_ENABLE` | `0x70` (`112`) | **(a)** Habilita dinámicamente el servicio GATT `SMP` (`MCUmgr`) |
| | | | `COMMAND_OTA_DISABLE` | `0x71` (`113`) | **(a)** Solicita cierre del servicio GATT `SMP` |
| | | | `COMMAND_HAPTIC_DIAGNOSTIC` | `0x72` (`114`) | **(a)** Dispara autodiagnóstico del actuador en `DRV2605` (responde `0xA1 RR SS` en `...5202`) |
| | | | `COMMAND_BATTERY_DIAGNOSTIC` | `0x73` (`115`) | **(a)** Dispara medición SAADC bajo demanda (responde `2 B` LE en `...5302`) |
| 4 | `enum` anónimo de `hold_action` | [`src/app_state.c:70-74`](../../firmware/src/app_state.c#L70-L74) | `HOLD_NONE` | `0` | **(a)** Sin gesto largo pendiente de barrera liberación+háptica |
| | | | `HOLD_SUSPEND` | `1` | **(a)** Esperando fin de `HAPTICS_PATTERN_SUSPEND` para entrar a `suspended_idle` |
| | | | `HOLD_FACTORY_RESET` | `2` | **(a)** Coordinando soltado de botón y fin de patrón antes de `factory_reset_and_reboot()` |
| 5 | `emergency_phase_t` (`typedef enum`) | [`include/emergency_phase.h:8-12`](../../firmware/include/emergency_phase.h#L8-L12) | `EMERGENCY_NONE` | `0` | **(a)** Sin emergencia activa (byte `0` en `joya/emergency`) |
| | | | `EMERGENCY_PENDING_ACK` | `1` | **(a)** Emergencia activa pendiente de `0x41` (retransmite `0x04`; byte `1` en Flash) |
| | | | `EMERGENCY_ACKED` | `2` | **(a)** Emergencia activa ya acusada por App (no retransmite `0x04`, acepta `0x43`/`0x45`/`0x42`; byte `2` en Flash) |
| 6 | `emergency_action_t` (`typedef enum`) | [`include/emergency_phase.h:14-18`](../../firmware/include/emergency_phase.h#L14-L18) | `EMERGENCY_TRIGGER` | `0` | **(a)** Disparo local por `EV_BTN_EMERGENCY` |
| | | | `EMERGENCY_ACK` | `1` | **(a)** Recepción de `COMMAND_ACK_EMERGENCY` (`0x41`) |
| | | | `EMERGENCY_STOP` | `2` | **(a)** Recepción de `COMMAND_STOP_EMERGENCY` (`0x42`) |
| 7 | `ble_ibeacon_mode_t` (`typedef enum`) | [`include/ibeacon_policy.h:6-9`](../../firmware/include/ibeacon_policy.h#L6-L9) | `BLE_IBEACON_OFF` | `0` | **(a)** Set publicitario iBeacon apagado |
| | | | `BLE_IBEACON_CONNECTION` | `1` | **(a)** Set publicitario iBeacon activo cuando hay `APP_ID` y publicidad conectable en curso |
| 8 | `diagnostics_error_t` (`typedef enum`) | [`include/diagnostics.h:13-19`](../../firmware/include/diagnostics.h#L13-L19) | `DIAG_ERROR_FLASH_WRITE` | `0xE1` (`225`) | **(a)** Fallo en `settings_save_one()` o `storage_factory_reset()` |
| | | | `DIAG_ERROR_SETTINGS_LOAD` | `0xE2` (`226`) | **(a)** Fallo en `settings_load()` durante arranque |
| | | | `DIAG_ERROR_EVENT_QUEUE_FULL` | `0xE3` (`227`) | **(a)** `k_msgq_put(&event_queue, ...)` falló por cola llena (`20` elementos) |
| | | | `DIAG_ERROR_BLE` | `0xE4` (`228`) | **(a)** Fallo en inicio/parada de publicidad, `bt_set_name()` o `bt_gatt_notify()` de comandos |
| | | | `DIAG_ERROR_I2C` | `0xE5` (`229`) | **(a)** Fallo en lectura/escritura I2C hacia `DRV2605` (después de probe inicial) |
| 9 | `enum battery_level` | [`src/battery.c:25-30`](../../firmware/src/battery.c#L25-L30) | `BATTERY_STATE_UNKNOWN` | `-1` | **(a)** Estado inicial previo a completar la primera votación 5/6 |
| | | | `BATTERY_STATE_NORMAL` | `0` | **(a)** Batería normal (`> 3500 mV`) |
| | | | `BATTERY_STATE_LEVEL_1` | `1` | **(a)** Batería baja (`3401..3500 mV` al bajar) |
| | | | `BATTERY_STATE_LEVEL_2` | `2` | **(a)** Batería crítica (`<= 3400 mV` al bajar) |
| 10 | `enum haptics_pattern` | [`include/haptics.h:42-52`](../../firmware/include/haptics.h#L42-L52) | `HAPTICS_PATTERN_NONE` | `0` | **(a)** Reposo / cancelación de patrón |
| | | | `HAPTICS_PATTERN_SETUP_MODE` | `1` | **(a)** `700 ms` ON + `100 ms` OFF (`800 ms` total) |
| | | | `HAPTICS_PATTERN_ROUTINE` | `2` | **(a)** `200 ms` ON + `100 ms` OFF (`300 ms` total) |
| | | | `HAPTICS_PATTERN_EMERGENCY` | `3` | **(a)** `2000 ms` ON + `100 ms` OFF (`2.100 ms` total) |
| | | | `HAPTICS_PATTERN_FRIEND_MSG` | `4` | **(a)** 2 pulsos de `200 ms` (`100 ms` pausa, `600 ms` total; usado en `0x43` y `0x45`) |
| | | | `HAPTICS_PATTERN_FRIEND_EMERGENCY` | `5` | **(a)** 3 pares de `200 ms` separados por `350 ms` (`2.300 ms` total) |
| | | | `HAPTICS_PATTERN_SUSPEND` | `6` | **(a)** `200 ms` + `700 ms` + `200 ms` con pausas de `100 ms` (`1.400 ms` total) |
| | | | `HAPTICS_PATTERN_FACTORY_RESET` | `7` | **(a)** 3 pulsos de `200 ms` (`100 ms` pausa, `900 ms` total) |
| | | | `HAPTICS_PATTERN_ACK_CONNECTION` | `8` | **(a)** 3 pulsos de `200 ms` (`100 ms` pausa, `900 ms` total; solo en provisión de nuevo `APP_ID`) |
| 11 | `enum haptics_effect` | [`include/haptics.h:54-57`](../../firmware/include/haptics.h#L54-L57) | `HAPTICS_EFFECT_AUTH` | `0x01` (`1`) | **(d)** Efecto ROM #1 (*Strong Click 100 %*), sin llamadores en `HEAD` |
| | | | `HAPTICS_EFFECT_RESET` | `0x2F` (`47`) | **(d)** Efecto ROM #47 (*Buzz 1 100 %*), sin llamadores en `HEAD` |
| 12 | `enum` anónimo de diagnóstico háptico | [`include/haptics.h:81-88`](../../firmware/include/haptics.h#L81-L88) | `HAPTICS_DIAG_OK` | `0` | **(a)** Autodiagnóstico DRV2605 exitoso (`DIAG_RESULT == 0`) |
| | | | `HAPTICS_DIAG_ACTUATOR` | `1` | **(a)** Fallo de actuador ERM (`DIAG_RESULT` bit 3 o `OC_DETECT` bit 0 en `STATUS`) |
| | | | `HAPTICS_DIAG_I2C` | `2` | **(a)** Fallo de transferencia I2C con `DRV2605` |
| | | | `HAPTICS_DIAG_TIMEOUT` | `3` | **(a)** Expiración de `HAPTICS_DIAGNOSTIC_TIMEOUT_MS` (`2500 ms`) esperando `GO == 0` |
| | | | `HAPTICS_DIAG_BUSY` | `4` | **(a)** Rechazado por háptica bloqueada, patrón activo, emergencia u OTA en curso |
| | | | `HAPTICS_DIAG_OVER_TEMP` | `5` | **(a)** Exceso térmico reportado por `OVER_TEMP` (bit 1 de `STATUS`) |

---

### 20.3.3. Inventario completo de estructuras, `typedef` y descriptores compuestos

#### A. Estructuras y `typedef` propios del proyecto (y de su suite de tests)

| # | Nombre del tipo / `struct` | Archivo y líneas | Campos exactos | Tamaño en ARM32 (`nRF52832`) | Propósito |
|---:|---|---|---|---:|---|
| 1 | `app_event_t` (`typedef struct`) | [`include/app_state.h:72-76`](../../firmware/include/app_state.h#L72-L76) | `event_type_t type;` (`4 B`), `struct bt_conn *conn;` (`4 B`), `uint8_t app_id[SIZE_APP_ID];` (`16 B`) | `24 bytes` (alineación `4 B`, `0` padding) | Mensaje unitario transportado por copia por valor en `event_queue` (`20 × 24 = 480 B`) |
| 2 | `routine_delivery_t` (`typedef struct`) | [`include/routine_delivery.h:7-10`](../../firmware/include/routine_delivery.h#L7-L10) | `bool pending;` (`1 B`), `bool sent_on_connection;` (`1 B`) | `2 bytes` | Estado en RAM del único evento de rutina sin confirmar (`0x02` ↔ `0x46`) |
| 3 | `struct haptic_step` | [`src/haptics.c:28-31`](../../firmware/src/haptics.c#L28-L31) | `uint16_t duration_ms;` (`2 B`), `uint8_t amplitude;` (`1 B` + `1 B` padding) | `4 bytes` | Paso elemental `[duración, amplitud RTP]` de las tablas `pattern_*[]` en `.rodata` |
| 4 | `haptics_diagnostic_callback_t` (`typedef`) | [`include/haptics.h:79-80`](../../firmware/include/haptics.h#L79-L80) | `void (*)(uint32_t session, uint8_t result, uint8_t status)` | `4 bytes` | Puntero a función invocado desde `sysworkq` al concluir el autodiagnóstico del `DRV2605` |
| 5 | `app_state_t`, `event_type_t`, `emergency_phase_t`, `emergency_action_t`, `ble_ibeacon_mode_t`, `diagnostics_error_t` | Ver Tabla 20.3.2 | `typedef enum` | `1` o `4 bytes` según ABI (`short-enums` no forzado; `app_event_t.type` ocupa `4 B` antes de puntero) | Tipado fuerte de estados, eventos, fases, modos de beacon y errores |
| 6 | `settings_read_cb` *(solo host test)* | [`tests/test_pending_storage.c:16`](../../tests/test_pending_storage.c#L16) | `typedef int (*settings_read_cb)(void *, void *, size_t);` | Host (`8 B` en x86_64) | Doble de prueba del tipo homónimo de `<zephyr/settings/settings.h>` |
| 7 | `fake_setting_t` *(solo host test)* | [`tests/test_pending_storage.c:27-32`](../../tests/test_pending_storage.c#L27-L32) | `const char *key; uint8_t data[32]; size_t len; bool valid;` | Host | Simulador en RAM de registros clave-valor de `Settings`/`NVS` |

#### B. Instancias estáticas en secciones iterables del enlazador Zephyr

| Símbolo generado | Macro definidora | Archivo y líneas | Sección ELF en `zephyr.map` | Contenido / Cantidad de atributos |
|---|---|---|---|---|
| `joya_commands_svc` + `attr_joya_commands_svc` | `BT_GATT_SERVICE_DEFINE` | [`src/ble_driver.c:398-415`](../../firmware/src/ble_driver.c#L398-L415) | `._bt_gatt_service_static.static.joya_commands_svc_` + `.rodata` | `6` atributos (`120 B`): Primary Service, `TX` decl, `TX` val (`attrs[2]`), `TX` CCC, `RX` decl, `RX` val |
| `joya_auth_svc` + `attr_joya_auth_svc` | `BT_GATT_SERVICE_DEFINE` | [`src/ble_driver.c:419-427`](../../firmware/src/ble_driver.c#L419-L427) | `._bt_gatt_service_static.static.joya_auth_svc_` + `.rodata` | `3` atributos (`60 B`): Primary Service, `RX_AUTH` decl, `RX_AUTH` val |
| `joya_config_svc` + `attr_joya_config_svc` | `BT_GATT_SERVICE_DEFINE` | [`src/ble_driver.c:430-444`](../../firmware/src/ble_driver.c#L430-L444) | `._bt_gatt_service_static.static.joya_config_svc_` + `.rodata` | `6` atributos (`120 B`): Primary Service, `NAME` decl, `NAME` val, `DIAGNOSTICS` decl, `DIAGNOSTICS` val, `DIAGNOSTICS` CCC |
| `joya_battery_svc` + `attr_joya_battery_svc` | `BT_GATT_SERVICE_DEFINE` | [`src/ble_driver.c:447-459`](../../firmware/src/ble_driver.c#L447-L459) | `._bt_gatt_service_static.static.joya_battery_svc_` + `.rodata` | `7` atributos (`140 B`): Primary Service, `BATTERY_CHANGE` decl/val/CCC, `BATTERY_MEASUREMENT` decl/val/CCC |
| `conn_callbacks` | `BT_CONN_CB_DEFINE` | [`src/ble_driver.c:360-363`](../../firmware/src/ble_driver.c#L360-L363) | `._bt_conn_cb.static.conn_callbacks` | Callbacks `.connected = on_connected`, `.disconnected = on_disconnected` |
| `settings_handler_joya` | `SETTINGS_STATIC_HANDLER_DEFINE` | [`src/flash_memory.c:191`](../../firmware/src/flash_memory.c#L191) | `._settings_handler_static.static.settings_handler_joya` | Subárbol `"joya"`, `.h_set = app_settings_set` |
| `fsm_thread_id` | `K_THREAD_DEFINE` | [`src/app_state.c:36`](../../firmware/src/app_state.c#L36) | `._k_thread_data.static.fsm_thread_id` + `.noinit` stack | Hilo dedicado de la FSM (`stack = 4098 B`, `prio = 5`, `delay = 0`, autoarranque antes/junto a `main`) |

---

### 20.3.4. Inventario completo de callbacks registrados en subsistemas

| # | Subsistema / Origen | Función Callback | Lugar de registro | Contexto de ejecución y prioridad | Restricciones de bloqueo y sincronización |
|---:|---|---|---|---|---|
| 1 | GPIO / `GPIOTE` | `button_isr_handler` ([`src/button.c:54`](../../firmware/src/button.c#L54)) | `gpio_init_callback` + `gpio_add_callback` ([`src/button.c:184-188`](../../firmware/src/button.c#L184-L188)) | **ISR hardware** `GPIOTE_IRQn` | Prohibido dormir o tomar mutex; solo ejecuta `k_work_reschedule(&debounce_work, 50 ms)` |
| 2 | BLE GAP Conn | `on_connected` ([`src/ble_driver.c:217`](../../firmware/src/ble_driver.c#L217)) | `BT_CONN_CB_DEFINE(conn_callbacks)` ([`src/ble_driver.c:360`](../../firmware/src/ble_driver.c#L360)) | Hilo `BT_RX` (prio coop `-9`, stack `1200 B`) | Toma `conn_mutex`, encola `ibeacon_stop_work` y `EV_BLE_CONNECTED` (`K_NO_WAIT`) |
| 3 | BLE GAP Conn | `on_disconnected` ([`src/ble_driver.c:247`](../../firmware/src/ble_driver.c#L247)) | `BT_CONN_CB_DEFINE(conn_callbacks)` ([`src/ble_driver.c:360`](../../firmware/src/ble_driver.c#L360)) | Hilo `BT_RX` (prio coop `-9`) | Toma `conn_mutex`, llama `ota_access_on_disconnect()` (`ota_mutex`) y encola `EV_BLE_DISCONNECTED` |
| 4 | BLE GATT CCC | `on_ccc_changed` ([`src/ble_driver.c:156`](../../firmware/src/ble_driver.c#L156)) | `BT_GATT_CCC` en `joya_commands_svc` ([`src/ble_driver.c:407`](../../firmware/src/ble_driver.c#L407)) | Hilo `BT_RX` | Toma `conn_mutex`; si `enabled`, retiene ref temporal y encola `EV_BLE_NOTIFY_ENABLED` |
| 5 | BLE GATT CCC | `on_battery_change_ccc_changed` ([`src/ble_driver.c:174`](../../firmware/src/ble_driver.c#L174)) | `BT_GATT_CCC` en `joya_battery_svc` ([`src/ble_driver.c:452`](../../firmware/src/ble_driver.c#L452)) | Hilo `BT_RX` | Toma `conn_mutex`; si `enabled`, encola `EV_BLE_BATTERY_NOTIFY_ENABLED` |
| 6 | BLE GATT CCC | `on_battery_measurement_ccc_changed` ([`src/ble_driver.c:186`](../../firmware/src/ble_driver.c#L186)) | `BT_GATT_CCC` en `joya_battery_svc` ([`src/ble_driver.c:457`](../../firmware/src/ble_driver.c#L457)) | Hilo `BT_RX` | Toma `conn_mutex` y actualiza `battery_measurement_notify_enabled` |
| 7 | BLE GATT CCC | `on_diagnostics_ccc_changed` ([`src/ble_driver.c:194`](../../firmware/src/ble_driver.c#L194)) | `BT_GATT_CCC` en `joya_config_svc` ([`src/ble_driver.c:442`](../../firmware/src/ble_driver.c#L442)) | Hilo `BT_RX` | Toma `conn_mutex`; si `enabled`, llama `diagnostics_request_init_notification()` |
| 8 | BLE GATT Write | `on_rx_write` → `on_rx_write_handler` ([`src/ble_driver.c:205`](../../firmware/src/ble_driver.c#L205), [`src/app_comm.c:6`](../../firmware/src/app_comm.c#L6)) | `BT_GATT_CHARACTERISTIC` `RX` ([`src/ble_driver.c:414`](../../firmware/src/ble_driver.c#L414)) | Hilo `BT_RX` | No bloquea; valida `offset == 0`, `len == 1` y encola en `event_queue` con `K_NO_WAIT` |
| 9 | BLE GATT Write | `on_rx_auth_write` → `on_rx_auth_write_handler` ([`src/ble_driver.c:211`](../../firmware/src/ble_driver.c#L211), [`src/app_comm.c:43`](../../firmware/src/app_comm.c#L43)) | `BT_GATT_CHARACTERISTIC` `RX_AUTH` ([`src/ble_driver.c:426`](../../firmware/src/ble_driver.c#L426)) | Hilo `BT_RX` | No bloquea; valida `offset == 0`, `len == 16` y copia 16 B a `app_event_t` |
| 10 | BLE GATT Write | `on_name_write` ([`src/ble_driver.c:273`](../../firmware/src/ble_driver.c#L273)) | `BT_GATT_CHARACTERISTIC` `NAME` ([`src/ble_driver.c:437`](../../firmware/src/ble_driver.c#L437)) | Hilo `BT_RX` | **Síncrono sobre Flash**: ejecuta `bt_set_name()` + `storage_save_name()` (`settings_save_one`) directamente en `BT_RX` |
| 11 | BLE GATT Read | `on_name_read` ([`src/ble_driver.c:322`](../../firmware/src/ble_driver.c#L322)) | `BT_GATT_CHARACTERISTIC` `NAME` ([`src/ble_driver.c:437`](../../firmware/src/ble_driver.c#L437)) | Hilo `BT_RX` | Lee buffer `joya_name` en RAM (nota: sin mutex respecto de escritura concurrente y sin chequear autenticación) |
| 12 | BLE GATT Read | `on_diagnostics_read` ([`src/ble_driver.c:347`](../../firmware/src/ble_driver.c#L347)) | `BT_GATT_CHARACTERISTIC` `DIAGNOSTICS` ([`src/ble_driver.c:441`](../../firmware/src/ble_driver.c#L441)) | Hilo `BT_RX` | Verifica `ble_is_authenticated_conn(conn)` (`conn_mutex`) y lee `init_bits` atómico |
| 13 | MCUmgr Hooks | `image_status_handler` ([`src/ota_access.c:35`](../../firmware/src/ota_access.c#L35)) | `mgmt_callback_register(&image_status_callback)` ([`src/ota_access.c:92`](../../firmware/src/ota_access.c#L92)) | Hilo `mcumgr_wq` (prio `3`, stack `2048 B`) | Toma `ota_mutex`, reprograma/cancela `idle_close_work` y encola `EV_OTA_UPDATE_STOPPED` fuera del mutex |
| 14 | MCUmgr Hooks | `image_confirmed_handler` ([`src/test_image_guard.c:22`](../../firmware/src/test_image_guard.c#L22)) | `mgmt_callback_register(&image_confirmed_callback)` ([`src/test_image_guard.c:43`](../../firmware/src/test_image_guard.c#L43)) | Hilo `mcumgr_wq` (prio `3`) | Atómicos + `k_work_cancel_delayable(&confirmation_deadline_work)` |
| 15 | Zephyr Settings | `app_settings_set` ([`src/flash_memory.c:36`](../../firmware/src/flash_memory.c#L36)) | `SETTINGS_STATIC_HANDLER_DEFINE(joya, ...)` ([`src/flash_memory.c:147`](../../firmware/src/flash_memory.c#L147)) | Hilo `main` durante `settings_load()` en arranque | Invocado secuencialmente antes de iniciar BLE/botón |
| 16 | `sysworkq` | `emergency_retry_work_handler` ([`src/app_state.c:316`](../../firmware/src/app_state.c#L316)) | `k_work_init_delayable` ([`src/app_state.c:400`](../../firmware/src/app_state.c#L400)) | `sysworkq` (prio coop `-1`, stack `4096 B`) | Encola `EV_EMERGENCY_RETRY` (`K_NO_WAIT`) |
| 17 | `sysworkq` | `auth_delivery_retry_work_handler` ([`src/app_state.c:308`](../../firmware/src/app_state.c#L308)) | `k_work_init_delayable` ([`src/app_state.c:401`](../../firmware/src/app_state.c#L401)) | `sysworkq` | Encola `EV_AUTH_DELIVERY_RETRY` (`200 ms` si `event_queue` está llena) |
| 18 | `sysworkq` | `connection_timeout_work_handler` ([`src/app_state.c:327`](../../firmware/src/app_state.c#L327)) | `k_work_init_delayable` ([`src/app_state.c:403`](../../firmware/src/app_state.c#L403)) | `sysworkq` | Encola `EV_BLE_TIMEOUT` |
| 19 | `sysworkq` | `advertising_restart_work_handler` ([`src/app_state.c:331`](../../firmware/src/app_state.c#L331)) | `k_work_init_delayable` ([`src/app_state.c:404`](../../firmware/src/app_state.c#L404)) | `sysworkq` | Encola `EV_BLE_RESTART_ADVERTISING` |
| 20 | `sysworkq` | `critical_window_work_handler` ([`src/app_state.c:340`](../../firmware/src/app_state.c#L340)) | `k_work_init_delayable` ([`src/app_state.c:405`](../../firmware/src/app_state.c#L405)) | `sysworkq` | Encola `EV_CRITICAL_WINDOW_TIMEOUT`; si `event_queue` está llena, reintenta en `1 s` |
| 21 | `sysworkq` | `ibeacon_stop_on_connection` ([`src/ble_driver.c:122`](../../firmware/src/ble_driver.c#L122)) | `K_WORK_DEFINE(ibeacon_stop_work, ...)` ([`src/ble_driver.c:139`](../../firmware/src/ble_driver.c#L139)) | `sysworkq` | Toma `ibeacon_mutex` y ejecuta `bt_le_ext_adv_stop(ibeacon_adv)` |
| 22 | `sysworkq` | `idle_close_handler` ([`src/ota_access.c:25`](../../firmware/src/ota_access.c#L25)) | `k_work_init_delayable` ([`src/ota_access.c:87`](../../firmware/src/ota_access.c#L87)) | `sysworkq` | Toma `ota_mutex` y ejecuta `smp_bt_unregister()` si inactivo |
| 23 | `sysworkq` | `confirmation_deadline_handler` ([`src/test_image_guard.c:11`](../../firmware/src/test_image_guard.c#L11)) | `K_WORK_DELAYABLE_DEFINE` ([`src/test_image_guard.c:20`](../../firmware/src/test_image_guard.c#L20)) | `sysworkq` | Si `test_image_active && !boot_is_img_confirmed()`, ejecuta `sys_reboot(SYS_REBOOT_COLD)` |
| 24 | `sysworkq` | `diagnostics_work_handler` ([`src/diagnostics.c:14`](../../firmware/src/diagnostics.c#L14)) | `K_WORK_DEFINE(diagnostics_work, ...)` ([`src/diagnostics.c:37`](../../firmware/src/diagnostics.c#L37)) | `sysworkq` | Toma `pending_lock` (spinlock), luego `conn_mutex` (`K_NO_WAIT`) y notifica por GATT |
| 25 | `sysworkq` | `debounce_work_handler` ([`src/button.c:65`](../../firmware/src/button.c#L65)) | `k_work_init_delayable` ([`src/button.c:170`](../../firmware/src/button.c#L170)) | `sysworkq` | Lee GPIO, clasifica pulsación y encola eventos de botón |
| 26 | `sysworkq` | `click_window_work_handler` ([`src/button.c:128`](../../firmware/src/button.c#L128)) | `k_work_init_delayable` ([`src/button.c:171`](../../firmware/src/button.c#L171)) | `sysworkq` | Consume `pulse_count` atómicamente y emite `1_PULSE`, `2_PULSE` o `EMERGENCY` |
| 27 | `sysworkq` | `factory_hold_work_handler` ([`src/button.c:33`](../../firmware/src/button.c#L33)) | `k_work_init_delayable` ([`src/button.c:172`](../../firmware/src/button.c#L172)) | `sysworkq` | Verifica `15 s` sostenidos y emite `EV_BTN_FACTORY_THRESHOLD` sin esperar a soltar |
| 28 | `sysworkq` | `haptics_pattern_work_handler` ([`src/haptics.c:503`](../../firmware/src/haptics.c#L503)) | `K_WORK_DELAYABLE_DEFINE` ([`src/haptics.c:43`](../../firmware/src/haptics.c#L43)) | `sysworkq` | Transacciones I2C `drv2605_set_rtp()` / `drv2605_idle()` e invoca `pattern_completion` |
| 29 | `sysworkq` | `haptics_effect_work_handler` ([`src/haptics.c:535`](../../firmware/src/haptics.c#L535)) | `K_WORK_DELAYABLE_DEFINE` ([`src/haptics.c:45`](../../firmware/src/haptics.c#L45)) | `sysworkq` | **(d)** Sondeo I2C cada `10 ms` del bit `GO` (no alcanzado en `HEAD`) |
| 30 | `sysworkq` | `haptics_diagnostic_work_handler` ([`src/haptics.c:291`](../../firmware/src/haptics.c#L291)) | `K_WORK_DELAYABLE_DEFINE` ([`src/haptics.c:50`](../../firmware/src/haptics.c#L50)) | `sysworkq` | Ejecuta modo `0x06` del `DRV2605`, sondea `GO` cada `10 ms` (máx. `2500 ms`) e invoca `diagnostic_callback` |
| 31 | `sysworkq` | `test_led_off` ([`src/haptics_test_indicator.c:15`](../../firmware/src/haptics_test_indicator.c#L15)) | `K_WORK_DELAYABLE_DEFINE` ([`src/haptics_test_indicator.c:21`](../../firmware/src/haptics_test_indicator.c#L21)) | `sysworkq` | **(d)** Apaga `led0` tras `200 ms` en `nrf52dk` |
| 32 | `sysworkq` | `battery_monitor_work_handler` ([`src/battery.c:210`](../../firmware/src/battery.c#L210)) | `K_WORK_DELAYABLE_DEFINE` ([`src/battery.c:43`](../../firmware/src/battery.c#L43)) | `sysworkq` | Toma `battery_monitor_lock`, lee SAADC fuera del lock, vota 5/6 y notifica `VBAT` |
| 33 | `sysworkq` | `guard_work_handler` ([`src/wdt_guard.c:52`](../../firmware/src/wdt_guard.c#L52)) | `K_WORK_DELAYABLE_DEFINE` ([`src/wdt_guard.c:50`](../../firmware/src/wdt_guard.c#L50)) | `sysworkq` | Evalúa salud de `fsm_thread_id` y ejecuta `wdt_feed(wdt, 0)` cada `10 s` |
| 34 | Haptics completion / diag | `suspend_pattern_finished` / `factory_pattern_finished` / `haptic_diagnostic_complete` ([`src/app_state.c:53-58, 76-84`](../../firmware/src/app_state.c#L53-L84)) | Pasados por puntero a `haptics_play_with_completion()` y `haptics_diagnostic_start()` | `sysworkq` (o `fsm_thread_id`) | Encolan `EV_HAPTICS_*_DONE` o notifican `0xA1 RR SS` por `ble_diagnostics_notify_for_session` |
| 35 | Kernel / BLE Fault | `k_sys_fatal_error_handler` / `bt_ctlr_assert_handle` ([`src/fatal_recovery.c:5-19`](../../firmware/src/fatal_recovery.c#L5-L19)) | Reemplazo de símbolos débiles (`weak`) de Zephyr | Excepción CPU / ISR Radio | Ejecutan `NVIC_SystemReset()` inmediato |

---

### 20.3.5. Inventario completo de funciones públicas y con enlace externo (93 símbolos)

Incluye las **83 funciones públicas** definidas en `src/*.c`, las **6 funciones `static inline`** de cabeceras (`5` en `routine_delivery.h` + `1` en `ibeacon_policy.h`), las **3 funciones con enlace externo no declaradas en cabecera** (`increment_emergency_retry_index`, `reset_emergency_retry_index`, `storage_is_persistent_available`) y el **prototipo huérfano** `ble_start_setup_advertising_backup`:

| # | Función | Archivo y líneas | Firma completa | Contexto de ejecución | Estado |
|---:|---|---|---|---|---|
| 1 | `main` | [`src/main.c:11-89`](../../firmware/src/main.c#L11-L89) | `int main(void)` | Hilo `main` (prio `0`) | **(a)** Activa |
| 2 | `app_state_pending_events` | [`src/app_state.c:31-34`](../../firmware/src/app_state.c#L31-L34) | `unsigned int app_state_pending_events(void)` | `sysworkq` (`guard_work_handler`) | **(a)** Activa |
| 3 | `increment_emergency_retry_index` | [`src/app_state.c:91-95`](../../firmware/src/app_state.c#L91-L95) | `void increment_emergency_retry_index(void)` *(sin `static` ni prototipo en `.h`)* | `fsm_thread_id` | **(a)** Activa (enlace externo accidental) |
| 4 | `reset_emergency_retry_index` | [`src/app_state.c:101-103`](../../firmware/src/app_state.c#L101-L103) | `void reset_emergency_retry_index(void)` *(sin `static` ni prototipo en `.h`)* | `fsm_thread_id` | **(a)** Activa (enlace externo accidental) |
| 5 | `get_current_state` | [`src/app_state.c:363-365`](../../firmware/src/app_state.c#L363-L365) | `app_state_t get_current_state(void)` | `BT_RX` (`on_name_write`), `sysworkq` (`ble_send_battery_value`), `fsm_thread_id` | **(a)** Activa |
| 6 | `app_start_test_setup` | [`src/app_state.c:367-375`](../../firmware/src/app_state.c#L367-L375) | `int app_start_test_setup(void)` | `main` (solo cuando `!boot_is_img_confirmed()`) | **(a)** Activa |
| 7 | `add_event` | [`src/app_state.c:378-381`](../../firmware/src/app_state.c#L378-L381) | `int add_event(event_type_t event)` | `main`, `BT_RX`, `mcumgr_wq`, `sysworkq`, `fsm_thread_id` | **(a)** Activa |
| 8 | `add_event_for_conn` | [`src/app_state.c:383-397`](../../firmware/src/app_state.c#L383-L397) | `int add_event_for_conn(event_type_t event, struct bt_conn *conn, const uint8_t *app_id)` | `BT_RX`, `main`, `mcumgr_wq`, `sysworkq`, `fsm_thread_id` | **(a)** Activa |
| 9 | `fsm_thread_loop` | [`src/app_state.c:399-417`](../../firmware/src/app_state.c#L399-L417) | `void fsm_thread_loop(void)` | `fsm_thread_id` (prio `5`) | **(a)** Activa |
| 10 | `process_event` | [`src/app_state.c:423-1179`](../../firmware/src/app_state.c#L423-L1179) | `void process_event(const app_event_t *entry)` | `fsm_thread_id` | **(a)** Activa |
| 11 | `on_rx_write_handler` | [`src/app_comm.c:6-52`](../../firmware/src/app_comm.c#L6-L52) | `ssize_t on_rx_write_handler(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf, uint16_t len, uint16_t offset, uint8_t flags)` | `BT_RX` (+ host test) | **(a)** Activa |
| 12 | `on_rx_auth_write_handler` | [`src/app_comm.c:54-69`](../../firmware/src/app_comm.c#L54-L69) | `ssize_t on_rx_auth_write_handler(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf, uint16_t len, uint16_t offset, uint8_t flags)` | `BT_RX` | **(a)** Activa |
| 13 | `on_connected_handler` | [`src/app_comm.c:71-74`](../../firmware/src/app_comm.c#L71-L74) | `void on_connected_handler(struct bt_conn *conn, uint8_t err)` | `BT_RX` | **(a)** Activa |
| 14 | `on_disconnected_handler` | [`src/app_comm.c:76-79`](../../firmware/src/app_comm.c#L76-L79) | `void on_disconnected_handler(struct bt_conn *conn, uint8_t reason)` | `BT_RX` | **(a)** Activa |
| 15 | `check_app_id` | [`src/app_comm.c:81-83`](../../firmware/src/app_comm.c#L81-L83) | `int check_app_id(const uint8_t *received_app_id, const uint8_t *app_id)` | `fsm_thread_id` | **(a)** Activa |
| 16 | `save_received_app_id` | [`src/app_comm.c:85-91`](../../firmware/src/app_comm.c#L85-L91) | `int save_received_app_id(const uint8_t *received_app_id)` | `fsm_thread_id` | **(a)** Activa |
| 17 | `emergency_phase_transition` | [`src/emergency_phase.c:4-17`](../../firmware/src/emergency_phase.c#L4-L17) | `emergency_phase_t emergency_phase_transition(emergency_phase_t phase, emergency_action_t action)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 18 | `emergency_phase_needs_notification` | [`src/emergency_phase.c:19-22`](../../firmware/src/emergency_phase.c#L19-L22) | `bool emergency_phase_needs_notification(emergency_phase_t phase)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 19 | `emergency_phase_decode` | [`src/emergency_phase.c:24-31`](../../firmware/src/emergency_phase.c#L24-L31) | `bool emergency_phase_decode(uint8_t stored, emergency_phase_t *phase)` | `main` (`app_settings_set` + host test) | **(a)** Activa |
| 20 | `routine_delivery_press` | [`include/routine_delivery.h:12-20`](../../firmware/include/routine_delivery.h#L12-L20) | `static inline bool routine_delivery_press(routine_delivery_t *routine)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 21 | `routine_delivery_disconnect` | [`include/routine_delivery.h:22-25`](../../firmware/include/routine_delivery.h#L22-L25) | `static inline void routine_delivery_disconnect(routine_delivery_t *routine)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 22 | `routine_delivery_sent` | [`include/routine_delivery.h:27-30`](../../firmware/include/routine_delivery.h#L27-L30) | `static inline void routine_delivery_sent(routine_delivery_t *routine)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 23 | `routine_delivery_ack` | [`include/routine_delivery.h:32-40`](../../firmware/include/routine_delivery.h#L32-L40) | `static inline bool routine_delivery_ack(routine_delivery_t *routine)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 24 | `routine_delivery_clear` | [`include/routine_delivery.h:42-46`](../../firmware/include/routine_delivery.h#L42-L46) | `static inline void routine_delivery_clear(routine_delivery_t *routine)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 25 | `ibeacon_mode_for_state` | [`include/ibeacon_policy.h:11-14`](../../firmware/include/ibeacon_policy.h#L11-L14) | `static inline ble_ibeacon_mode_t ibeacon_mode_for_state(bool has_app_id)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 26 | `ble_set_ibeacon_mode` | [`src/ble_driver.c:85-120`](../../firmware/src/ble_driver.c#L85-L120) | `int ble_set_ibeacon_mode(ble_ibeacon_mode_t mode)` | `fsm_thread_id` | **(a)** Activa |
| 27 | `ble_driver_init` | [`src/ble_driver.c:495-518`](../../firmware/src/ble_driver.c#L495-L518) | `int ble_driver_init(void)` | `main` | **(a)** Activa |
| 28 | `ble_is_current_conn` | [`src/ble_driver.c:520-527`](../../firmware/src/ble_driver.c#L520-L527) | `bool ble_is_current_conn(struct bt_conn *conn)` | `fsm_thread_id` | **(a)** Activa |
| 29 | `ble_has_connection` | [`src/ble_driver.c:529-536`](../../firmware/src/ble_driver.c#L529-L536) | `bool ble_has_connection(void)` | `fsm_thread_id`, `sysworkq` | **(a)** Activa |
| 30 | `ble_is_authenticated_conn` | [`src/ble_driver.c:538-545`](../../firmware/src/ble_driver.c#L538-L545) | `bool ble_is_authenticated_conn(struct bt_conn *conn)` | `fsm_thread_id`, `BT_RX` (`on_diagnostics_read`) | **(a)** Activa |
| 31 | `ble_mark_authenticated_conn` | [`src/ble_driver.c:547-560`](../../firmware/src/ble_driver.c#L547-L560) | `bool ble_mark_authenticated_conn(struct bt_conn *conn)` | `fsm_thread_id` | **(a)** Activa |
| 32 | `ble_commands_subscribed_for_conn` | [`src/ble_driver.c:562-570`](../../firmware/src/ble_driver.c#L562-L570) | `bool ble_commands_subscribed_for_conn(struct bt_conn *conn)` | `fsm_thread_id` | **(a)** Activa |
| 33 | `ble_diagnostics_session` | [`src/ble_driver.c:572-583`](../../firmware/src/ble_driver.c#L572-L583) | `uint32_t ble_diagnostics_session(void)` | `main`, `fsm_thread_id`, `BT_RX`, `sysworkq` | **(a)** Activa |
| 34 | `ble_diagnostics_notify_for_session` | [`src/ble_driver.c:585-607`](../../firmware/src/ble_driver.c#L585-L607) | `void ble_diagnostics_notify_for_session(uint32_t session, const uint8_t *data, uint16_t len)` | `sysworkq` (`diagnostics_work_handler`, `haptic_diagnostic_complete`), `fsm_thread_id` | **(a)** Activa |
| 35 | `ble_start_setup_advertising` | [`src/ble_driver.c:609-648`](../../firmware/src/ble_driver.c#L609-L648) | `int ble_start_setup_advertising(bool is_new_connection)` | `fsm_thread_id` | **(a)** Activa |
| 36 | `ble_stop_advertising` | [`src/ble_driver.c:651-660`](../../firmware/src/ble_driver.c#L651-L660) | `int ble_stop_advertising(void)` | `fsm_thread_id` | **(a)** Activa |
| 37 | `ble_send_event_for_conn` | [`src/ble_driver.c:663-680`](../../firmware/src/ble_driver.c#L663-L680) | `int ble_send_event_for_conn(struct bt_conn *conn, uint8_t event_byte)` | `fsm_thread_id` (`COMMAND_ACK` / `COMMAND_NACK` en autenticación) | **(a)** Activa |
| 38 | `ble_send_event_authenticated` | [`src/ble_driver.c:682-685`](../../firmware/src/ble_driver.c#L682-L685) | `int ble_send_event_authenticated(uint8_t event_byte)` | `fsm_thread_id` | **(a)** Activa |
| 39 | `ble_send_payload_authenticated` | [`src/ble_driver.c:687-699`](../../firmware/src/ble_driver.c#L687-L699) | `int ble_send_payload_authenticated(const uint8_t *data, uint16_t len)` | `fsm_thread_id` (base de `ble_send_event_authenticated`) | **(a)** Activa |
| 40 | `ble_send_battery_change` | [`src/ble_driver.c:736-739`](../../firmware/src/ble_driver.c#L736-L739) | `int ble_send_battery_change(uint8_t level)` | `fsm_thread_id` | **(a)** Activa |
| 41 | `ble_send_battery_measurement` | [`src/ble_driver.c:741-744`](../../firmware/src/ble_driver.c#L741-L744) | `int ble_send_battery_measurement(int32_t voltage_mv)` | `sysworkq` (`battery_monitor_work_handler`), `fsm_thread_id` (`0x73`) | **(a)** Activa |
| 42 | `ble_disconnect` | [`src/ble_driver.c:747-784`](../../firmware/src/ble_driver.c#L747-L784) | `int ble_disconnect(void)` | `fsm_thread_id` | **(a)** Activa |
| 43 | `ble_start_setup_advertising_backup` | [`include/ble_driver.h:91`](../../firmware/include/ble_driver.h#L91) | `int ble_start_setup_advertising_backup(void);` | *(ninguno — sin definición)* | **(d)** Prototipo huérfano |
| 44 | `ota_access_init` | [`src/ota_access.c:83-94`](../../firmware/src/ota_access.c#L83-L94) | `int ota_access_init(void)` | `main` (vía `ble_driver_init`) | **(a)** Activa |
| 45 | `ota_access_enable` | [`src/ota_access.c:96-115`](../../firmware/src/ota_access.c#L96-L115) | `int ota_access_enable(void)` | `fsm_thread_id` | **(a)** Activa |
| 46 | `ota_access_disable` | [`src/ota_access.c:117-127`](../../firmware/src/ota_access.c#L117-L127) | `void ota_access_disable(void)` | `fsm_thread_id` | **(a)** Activa |
| 47 | `ota_access_on_disconnect` | [`src/ota_access.c:129-138`](../../firmware/src/ota_access.c#L129-L138) | `void ota_access_on_disconnect(void)` | `BT_RX` (`on_disconnected`) | **(a)** Activa |
| 48 | `ota_access_is_update_active` | [`src/ota_access.c:140-148`](../../firmware/src/ota_access.c#L140-L148) | `bool ota_access_is_update_active(void)` | `fsm_thread_id` | **(a)** Activa |
| 49 | `test_image_guard_init` | [`src/test_image_guard.c:42-44`](../../firmware/src/test_image_guard.c#L42-L44) | `void test_image_guard_init(void)` | `main` (en boot `Test`) | **(a)** Activa |
| 50 | `test_image_guard_start` | [`src/test_image_guard.c:46-61`](../../firmware/src/test_image_guard.c#L46-L61) | `void test_image_guard_start(void)` | `main` (en boot `Test`) | **(a)** Activa |
| 51 | `diagnostics_record_init` | [`src/diagnostics.c:39-44`](../../firmware/src/diagnostics.c#L39-L44) | `void diagnostics_record_init(uint8_t bit, int result)` | `main` | **(a)** Activa |
| 52 | `diagnostics_finish_init` | [`src/diagnostics.c:46-50`](../../firmware/src/diagnostics.c#L46-L50) | `void diagnostics_finish_init(void)` | `main` | **(a)** Activa |
| 53 | `diagnostics_get_init_message` | [`src/diagnostics.c:52-56`](../../firmware/src/diagnostics.c#L52-L56) | `void diagnostics_get_init_message(uint8_t out[2])` | `BT_RX` (`on_diagnostics_read`), `sysworkq` (`diagnostics_work_handler`) | **(a)** Activa |
| 54 | `diagnostics_request_init_notification` | [`src/diagnostics.c:58-70`](../../firmware/src/diagnostics.c#L58-L70) | `void diagnostics_request_init_notification(void)` | `main`, `fsm_thread_id`, `BT_RX` | **(a)** Activa |
| 55 | `diagnostics_report_error` | [`src/diagnostics.c:72-83`](../../firmware/src/diagnostics.c#L72-L83) | `void diagnostics_report_error(diagnostics_error_t error)` | `main`, `fsm_thread_id`, `BT_RX`, `sysworkq`, ISR (si cola llena desde ISR) | **(a)** Activa |
| 56 | `button_init` | [`src/button.c:147-190`](../../firmware/src/button.c#L147-L190) | `int button_init(void)` | `main` | **(a)** Activa |
| 57 | `button_isr_handler` | [`src/button.c:54-63`](../../firmware/src/button.c#L54-L63) | `void button_isr_handler(const struct device *dev, struct gpio_callback *cb, uint32_t pins)` | ISR `GPIOTE` | **(a)** Activa |
| 58 | `haptics_init` | [`src/haptics.c:573-668`](../../firmware/src/haptics.c#L573-L668) | `int haptics_init(void)` | `main`, `sysworkq` (reintento en `haptics_diagnostic_work_handler` si no estaba listo) | **(a)** Activa |
| 59 | `haptics_play_effect` | [`src/haptics.c:674-702`](../../firmware/src/haptics.c#L674-L702) | `void haptics_play_effect(enum haptics_effect effect)` | *(sin llamadores en `HEAD`)* | **(d)** API pública no invocada |
| 60 | `haptics_play_with_completion` | [`src/haptics.c:708-750`](../../firmware/src/haptics.c#L708-L750) | `int haptics_play_with_completion(enum haptics_pattern pattern, void (*completion)(void))` | `fsm_thread_id` | **(a)** Activa |
| 61 | `haptics_play` | [`src/haptics.c:752-755`](../../firmware/src/haptics.c#L752-L755) | `void haptics_play(enum haptics_pattern pattern)` | `fsm_thread_id` | **(a)** Activa |
| 62 | `haptics_stop` | [`src/haptics.c:760-774`](../../firmware/src/haptics.c#L760-L774) | `void haptics_stop(void)` | `fsm_thread_id` | **(a)** Activa |
| 63 | `haptics_set_allowed` | [`src/haptics.c:776-786`](../../firmware/src/haptics.c#L776-L786) | `void haptics_set_allowed(bool allowed)` | `main` (`battery_init`), `fsm_thread_id` | **(a)** Activa |
| 64 | `haptics_is_ready` | [`src/haptics.c:792-795`](../../firmware/src/haptics.c#L792-L795) | `bool haptics_is_ready(void)` | *(sin llamadores en `HEAD`)* | **(d)** API pública no invocada |
| 65 | `haptics_diagnostic_start` | [`src/haptics.c:797-821`](../../firmware/src/haptics.c#L797-L821) | `int haptics_diagnostic_start(uint32_t session, haptics_diagnostic_callback_t callback)` | `fsm_thread_id` (`EV_APP_HAPTIC_DIAGNOSTIC`) | **(a)** Activa |
| 66 | `haptics_diagnostic_cancel` | [`src/haptics.c:823-833`](../../firmware/src/haptics.c#L823-L833) | `void haptics_diagnostic_cancel(void)` | `fsm_thread_id` (`haptics_stop`, desconexión, emergencias) | **(a)** Activa |
| 67 | `haptics_test_indicator_request` | [`src/haptics_test_indicator.c:23-42`](../../firmware/src/haptics_test_indicator.c#L23-L42) | `void haptics_test_indicator_request(bool battery_allows)` | `fsm_thread_id` (solo si `CONFIG_JOYA_HAPTICS_TEST_INDICATOR=y`) | **(d)** Solo banco `nrf52dk` |
| 68 | `battery_init` | [`src/battery.c:45-72`](../../firmware/src/battery.c#L45-L72) | `int battery_init(void)` | `main` | **(a)** Activa |
| 69 | `battery_get_voltage_mv` | [`src/battery.c:74-107`](../../firmware/src/battery.c#L74-L107) | `int battery_get_voltage_mv(int32_t *voltage_mv)` | `main` (`battery_init`), `sysworkq` (`battery_monitor_work_handler`), `fsm_thread_id` (`0x73`) | **(a)** Activa |
| 70 | `battery_monitor_start` | [`src/battery.c:306-325`](../../firmware/src/battery.c#L306-L325) | `int battery_monitor_start(void)` | `main` | **(a)** Activa |
| 71 | `battery_monitor_stop` | [`src/battery.c:328-341`](../../firmware/src/battery.c#L328-L341) | `int battery_monitor_stop(void)` | *(sin llamadores en `HEAD`)* | **(d)** API pública no invocada |
| 72 | `battery_get_last_voltage_mv` | [`src/battery.c:344-355`](../../firmware/src/battery.c#L344-L355) | `int battery_get_last_voltage_mv(int32_t *voltage_mv)` | *(sin llamadores en `HEAD`)* | **(d)** API pública no invocada |
| 73 | `battery_request_recheck` | [`src/battery.c:357-375`](../../firmware/src/battery.c#L357-L375) | `int battery_request_recheck(void)` | *(sin llamadores en `HEAD`)* | **(d)** API pública no invocada |
| 74 | `battery_get_recheck_level` | [`src/battery.c:377-385`](../../firmware/src/battery.c#L377-L385) | `int battery_get_recheck_level(void)` | *(sin llamadores en `HEAD`)* | **(d)** API pública no invocada |
| 75 | `storage_get_name` | [`src/flash_memory.c:15-17`](../../firmware/src/flash_memory.c#L15-L17) | `const char *storage_get_name(void)` | `fsm_thread_id`, `BT_RX` (`on_name_read`) | **(a)** Activa |
| 76 | `storage_is_persistent_available` | [`src/flash_memory.c:19-21`](../../firmware/src/flash_memory.c#L19-L21) | `bool storage_is_persistent_available(void)` *(sin prototipo en `flash_memory.h`)* | *(sin llamadores en `HEAD`)* | **(d)** Función no declarada ni invocada |
| 77 | `storage_get_app_id` | [`src/flash_memory.c:23-25`](../../firmware/src/flash_memory.c#L23-L25) | `const uint8_t *storage_get_app_id(void)` | `fsm_thread_id` | **(a)** Activa |
| 78 | `is_in_emergency` | [`src/flash_memory.c:135-137`](../../firmware/src/flash_memory.c#L135-L137) | `bool is_in_emergency(void)` | `fsm_thread_id` | **(a)** Activa |
| 79 | `storage_get_emergency_phase` | [`src/flash_memory.c:139-141`](../../firmware/src/flash_memory.c#L139-L141) | `emergency_phase_t storage_get_emergency_phase(void)` | `fsm_thread_id` | **(a)** Activa |
| 80 | `storage_init` | [`src/flash_memory.c:153-203`](../../firmware/src/flash_memory.c#L153-L203) | `int storage_init(void)` | `main` (+ host test) | **(a)** Activa |
| 81 | `is_app_id_empty` | [`src/flash_memory.c:205-208`](../../firmware/src/flash_memory.c#L205-L208) | `bool is_app_id_empty(void)` | `main`, `fsm_thread_id` (+ host test) | **(a)** Activa |
| 82 | `storage_save_app_id` | [`src/flash_memory.c:218-238`](../../firmware/src/flash_memory.c#L218-L238) | `int storage_save_app_id(const uint8_t *new_app_id)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 83 | `storage_get_pending_routine_event` | [`src/flash_memory.c:240-243`](../../firmware/src/flash_memory.c#L240-L243) | `bool storage_get_pending_routine_event(void)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 84 | `storage_save_pending_routine_event` | [`src/flash_memory.c:245-265`](../../firmware/src/flash_memory.c#L245-L265) | `int storage_save_pending_routine_event(bool pending)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 85 | `storage_save_emergency_phase` | [`src/flash_memory.c:267-290`](../../firmware/src/flash_memory.c#L267-L290) | `int storage_save_emergency_phase(emergency_phase_t phase)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 86 | `storage_save_name` | [`src/flash_memory.c:292-321`](../../firmware/src/flash_memory.c#L292-L321) | `int storage_save_name(const char *name)` | `BT_RX` (`on_name_write`) | **(a)** Activa |
| 87 | `storage_factory_reset` | [`src/flash_memory.c:327-366`](../../firmware/src/flash_memory.c#L327-L366) | `int storage_factory_reset(void)` | `fsm_thread_id` (+ host test) | **(a)** Activa |
| 88 | `wdt_guard_init` | [`src/wdt_guard.c:84-107`](../../firmware/src/wdt_guard.c#L84-L107) | `bool wdt_guard_init(void)` | `main` | **(a)** Activa |
| 89 | `wdt_guard_main_ready` | [`src/wdt_guard.c:109-116`](../../firmware/src/wdt_guard.c#L109-L116) | `void wdt_guard_main_ready(void)` | `main` | **(a)** Activa |
| 90 | `wdt_guard_fsm_event_begin` | [`src/wdt_guard.c:118-122`](../../firmware/src/wdt_guard.c#L118-L122) | `void wdt_guard_fsm_event_begin(void)` | `fsm_thread_id` | **(a)** Activa |
| 91 | `wdt_guard_fsm_event_end` | [`src/wdt_guard.c:124-128`](../../firmware/src/wdt_guard.c#L124-L128) | `void wdt_guard_fsm_event_end(void)` | `fsm_thread_id` | **(a)** Activa |
| 92 | `k_sys_fatal_error_handler` | [`src/fatal_recovery.c:5-11`](../../firmware/src/fatal_recovery.c#L5-L11) | `void k_sys_fatal_error_handler(unsigned int reason, const struct arch_esf *esf)` | Excepción / Fault CPU | **(a)** Activa |
| 93 | `bt_ctlr_assert_handle` | [`src/fatal_recovery.c:13-19`](../../firmware/src/fatal_recovery.c#L13-L19) | `void bt_ctlr_assert_handle(char *file, uint32_t line)` | Excepción / ISR BLE Controller | **(a)** Activa |

*(Total exacto de símbolos funcionales externos/inline/prototipos en `include/` + `src/`: **93 entradas** — 86 funciones definidas en `src/*.c`, 6 `static inline` en `include/*.h` y 1 prototipo sin definición en `include/ble_driver.h`).*

---

### 20.3.6. Inventario completo de funciones internas (`static`) (80 funciones)

Se inventarían las **80 funciones `static`** distribuidas en `src/*.c` (más las funciones auxiliares `static` de los arneses de test [`tests/test_pending_storage.c`](../../tests/test_pending_storage.c) y [`tests/test_routine_commands.c`](../../tests/test_routine_commands.c)):

| # | Función interna (`static`) | Archivo y líneas | Firma | Contexto de ejecución | Estado |
|---:|---|---|---|---|---|
| 1 | `haptic_diagnostic_complete` | [`src/app_state.c:53-58`](../../firmware/src/app_state.c#L53-L58) | `static void haptic_diagnostic_complete(uint32_t session, uint8_t result, uint8_t status)` | `sysworkq` o `fsm_thread_id` | **(a)** Activa |
| 2 | `notify_current_battery_level` | [`src/app_state.c:60-65`](../../firmware/src/app_state.c#L60-L65) | `static void notify_current_battery_level(void)` | `fsm_thread_id` | **(a)** Activa |
| 3 | `suspend_pattern_finished` | [`src/app_state.c:76-79`](../../firmware/src/app_state.c#L76-L79) | `static void suspend_pattern_finished(void)` | `sysworkq` o `fsm_thread_id` | **(a)** Activa |
| 4 | `factory_pattern_finished` | [`src/app_state.c:81-84`](../../firmware/src/app_state.c#L81-L84) | `static void factory_pattern_finished(void)` | `sysworkq` o `fsm_thread_id` | **(a)** Activa |
| 5 | `emergency_stop_alerts` | [`src/app_state.c:105-110`](../../firmware/src/app_state.c#L105-L110) | `static void emergency_stop_alerts(void)` | `fsm_thread_id` | **(a)** Activa |
| 6 | `factory_reset_and_reboot` | [`src/app_state.c:112-133`](../../firmware/src/app_state.c#L112-L133) | `static void factory_reset_and_reboot(void)` | `fsm_thread_id` | **(a)** Activa |
| 7 | `enter_unpaired_idle` | [`src/app_state.c:135-149`](../../firmware/src/app_state.c#L135-L149) | `static void enter_unpaired_idle(void)` | `fsm_thread_id` | **(a)** Activa |
| 8 | `enter_critical_idle` | [`src/app_state.c:151-164`](../../firmware/src/app_state.c#L151-L164) | `static void enter_critical_idle(void)` | `fsm_thread_id` | **(a)** Activa |
| 9 | `sync_ibeacon_mode` | [`src/app_state.c:166-170`](../../firmware/src/app_state.c#L166-L170) | `static void sync_ibeacon_mode(void)` | `fsm_thread_id` | **(a)** Activa |
| 10 | `start_advertising_with_ibeacon` | [`src/app_state.c:172-179`](../../firmware/src/app_state.c#L172-L179) | `static int start_advertising_with_ibeacon(bool is_new_connection)` | `fsm_thread_id` | **(a)** Activa |
| 11 | `start_setup_from_idle` | [`src/app_state.c:181-191`](../../firmware/src/app_state.c#L181-L191) | `static void start_setup_from_idle(void)` | `fsm_thread_id` | **(a)** Activa |
| 12 | `start_critical_window` | [`src/app_state.c:193-211`](../../firmware/src/app_state.c#L193-L211) | `static void start_critical_window(void)` | `fsm_thread_id` | **(a)** Activa |
| 13 | `emergency_schedule_next_retry` | [`src/app_state.c:218-226`](../../firmware/src/app_state.c#L218-L226) | `static void emergency_schedule_next_retry(void)` | `fsm_thread_id` | **(a)** Activa |
| 14 | `emergency_restart_alerts` | [`src/app_state.c:228-247`](../../firmware/src/app_state.c#L228-L247) | `static bool emergency_restart_alerts(void)` | `fsm_thread_id` | **(a)** Activa |
| 15 | `play_routine_haptic` | [`src/app_state.c:249-252`](../../firmware/src/app_state.c#L249-L252) | `static void play_routine_haptic(void)` | `fsm_thread_id` | **(a)** Activa |
| 16 | `schedule_auth_delivery_retry` | [`src/app_state.c:254-259`](../../firmware/src/app_state.c#L254-L259) | `static void schedule_auth_delivery_retry(int ret)` | `fsm_thread_id` | **(a)** Activa |
| 17 | `send_pending_routine_event` | [`src/app_state.c:261-275`](../../firmware/src/app_state.c#L261-L275) | `static void send_pending_routine_event(void)` | `fsm_thread_id` | **(a)** Activa |
| 18 | `send_pending_after_auth` | [`src/app_state.c:277-287`](../../firmware/src/app_state.c#L277-L287) | `static void send_pending_after_auth(void)` | `fsm_thread_id` | **(a)** Activa |
| 19 | `handle_routine_button` | [`src/app_state.c:289-306`](../../firmware/src/app_state.c#L289-L306) | `static void handle_routine_button(void)` | `fsm_thread_id` | **(a)** Activa |
| 20 | `auth_delivery_retry_work_handler` | [`src/app_state.c:308-314`](../../firmware/src/app_state.c#L308-L314) | `static void auth_delivery_retry_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 21 | `emergency_retry_work_handler` | [`src/app_state.c:316-321`](../../firmware/src/app_state.c#L316-L321) | `static void emergency_retry_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 22 | `connection_timeout_work_handler` | [`src/app_state.c:327-329`](../../firmware/src/app_state.c#L327-L329) | `static void connection_timeout_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 23 | `advertising_restart_work_handler` | [`src/app_state.c:331-338`](../../firmware/src/app_state.c#L331-L338) | `static void advertising_restart_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 24 | `critical_window_work_handler` | [`src/app_state.c:340-346`](../../firmware/src/app_state.c#L340-L346) | `static void critical_window_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 25 | `schedule_advertising_restart` | [`src/app_state.c:348-356`](../../firmware/src/app_state.c#L348-L356) | `static void schedule_advertising_restart(void)` | `fsm_thread_id` | **(a)** Activa |
| 26 | `ibeacon_stop` | [`src/ble_driver.c:66-83`](../../firmware/src/ble_driver.c#L66-L83) | `static int ibeacon_stop(void)` | `fsm_thread_id` | **(a)** Activa |
| 27 | `ibeacon_stop_on_connection` | [`src/ble_driver.c:122-137`](../../firmware/src/ble_driver.c#L122-L137) | `static void ibeacon_stop_on_connection(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 28 | `on_ccc_changed` | [`src/ble_driver.c:156-172`](../../firmware/src/ble_driver.c#L156-L172) | `static void on_ccc_changed(const struct bt_gatt_attr *attr, uint16_t value)` | `BT_RX` | **(a)** Activa |
| 29 | `on_battery_change_ccc_changed` | [`src/ble_driver.c:174-184`](../../firmware/src/ble_driver.c#L174-L184) | `static void on_battery_change_ccc_changed(const struct bt_gatt_attr *attr, uint16_t value)` | `BT_RX` | **(a)** Activa |
| 30 | `on_battery_measurement_ccc_changed` | [`src/ble_driver.c:186-192`](../../firmware/src/ble_driver.c#L186-L192) | `static void on_battery_measurement_ccc_changed(const struct bt_gatt_attr *attr, uint16_t value)` | `BT_RX` | **(a)** Activa |
| 31 | `on_diagnostics_ccc_changed` | [`src/ble_driver.c:194-203`](../../firmware/src/ble_driver.c#L194-L203) | `static void on_diagnostics_ccc_changed(const struct bt_gatt_attr *attr, uint16_t value)` | `BT_RX` | **(a)** Activa |
| 32 | `on_rx_write` | [`src/ble_driver.c:205-209`](../../firmware/src/ble_driver.c#L205-L209) | `static ssize_t on_rx_write(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf, uint16_t len, uint16_t offset, uint8_t flags)` | `BT_RX` | **(a)** Activa |
| 33 | `on_rx_auth_write` | [`src/ble_driver.c:211-214`](../../firmware/src/ble_driver.c#L211-L214) | `static ssize_t on_rx_auth_write(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf, uint16_t len, uint16_t offset, uint8_t flags)` | `BT_RX` | **(a)** Activa |
| 34 | `on_connected` | [`src/ble_driver.c:217-244`](../../firmware/src/ble_driver.c#L217-L244) | `static void on_connected(struct bt_conn *conn, uint8_t err)` | `BT_RX` | **(a)** Activa |
| 35 | `on_disconnected` | [`src/ble_driver.c:247-271`](../../firmware/src/ble_driver.c#L247-L271) | `static void on_disconnected(struct bt_conn *conn, uint8_t reason)` | `BT_RX` | **(a)** Activa |
| 36 | `on_name_write` | [`src/ble_driver.c:273-320`](../../firmware/src/ble_driver.c#L273-L320) | `static ssize_t on_name_write(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf, uint16_t len, uint16_t offset, uint8_t flags)` | `BT_RX` | **(a)** Activa |
| 37 | `on_name_read` | [`src/ble_driver.c:322-345`](../../firmware/src/ble_driver.c#L322-L345) | `static ssize_t on_name_read(struct bt_conn *conn, const struct bt_gatt_attr *attr, void *buf, uint16_t len, uint16_t offset)` | `BT_RX` | **(a)** Activa |
| 38 | `on_diagnostics_read` | [`src/ble_driver.c:347-358`](../../firmware/src/ble_driver.c#L347-L358) | `static ssize_t on_diagnostics_read(struct bt_conn *conn, const struct bt_gatt_attr *attr, void *buf, uint16_t len, uint16_t offset)` | `BT_RX` | **(a)** Activa |
| 39 | `get_authenticated_conn_ref` | [`src/ble_driver.c:368-377`](../../firmware/src/ble_driver.c#L368-L377) | `static struct bt_conn *get_authenticated_conn_ref(void)` | `fsm_thread_id` | **(a)** Activa |
| 40 | `get_battery_conn_ref` | [`src/ble_driver.c:379-391`](../../firmware/src/ble_driver.c#L379-L391) | `static struct bt_conn *get_battery_conn_ref(bool measurement)` | `fsm_thread_id`, `sysworkq` | **(a)** Activa |
| 41 | `ble_send_notify` | [`src/ble_driver.c:474-488`](../../firmware/src/ble_driver.c#L474-L488) | `static int ble_send_notify(struct bt_conn *conn, const uint8_t *data, uint16_t len)` | `fsm_thread_id` | **(a)** Activa |
| 42 | `ble_send_battery_value` | [`src/ble_driver.c:701-734`](../../firmware/src/ble_driver.c#L701-L734) | `static int ble_send_battery_value(int32_t value, bool measurement)` | `fsm_thread_id`, `sysworkq` | **(a)** Activa |
| 43 | `close_service_locked` | [`src/ota_access.c:17-23`](../../firmware/src/ota_access.c#L17-L23) | `static void close_service_locked(void)` | `fsm_thread_id`, `BT_RX`, `sysworkq` | **(a)** Activa |
| 44 | `idle_close_handler` | [`src/ota_access.c:25-33`](../../firmware/src/ota_access.c#L25-L33) | `static void idle_close_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 45 | `image_status_handler` | [`src/ota_access.c:35-73`](../../firmware/src/ota_access.c#L35-L73) | `static enum mgmt_cb_return image_status_handler(uint32_t event, enum mgmt_cb_return prev_status, int32_t *rc, uint16_t *group, bool *abort_more, void *data, size_t data_size)` | `mcumgr_wq` (prio `3`) | **(a)** Activa |
| 46 | `confirmation_deadline_handler` | [`src/test_image_guard.c:11-18`](../../firmware/src/test_image_guard.c#L11-L18) | `static void confirmation_deadline_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 47 | `image_confirmed_handler` | [`src/test_image_guard.c:22-35`](../../firmware/src/test_image_guard.c#L22-L35) | `static enum mgmt_cb_return image_confirmed_handler(uint32_t event, enum mgmt_cb_return prev_status, int32_t *rc, uint16_t *group, bool *abort_more, void *data, size_t data_size)` | `mcumgr_wq` | **(a)** Activa |
| 48 | `diagnostics_work_handler` | [`src/diagnostics.c:14-35`](../../firmware/src/diagnostics.c#L14-L35) | `static void diagnostics_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 49 | `send_button_event` | [`src/button.c:28-31`](../../firmware/src/button.c#L28-L31) | `static void send_button_event(event_type_t event)` | `sysworkq` | **(a)** Activa |
| 50 | `factory_hold_work_handler` | [`src/button.c:33-52`](../../firmware/src/button.c#L33-L52) | `static void factory_hold_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 51 | `debounce_work_handler` | [`src/button.c:65-126`](../../firmware/src/button.c#L65-L126) | `static void debounce_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 52 | `click_window_work_handler` | [`src/button.c:128-145`](../../firmware/src/button.c#L128-L145) | `static void click_window_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 53 | `drv2605_write_reg` | [`src/haptics.c:141-150`](../../firmware/src/haptics.c#L141-L150) | `static int drv2605_write_reg(uint8_t reg, uint8_t value)` | `main`, `fsm_thread_id`, `sysworkq` | **(a)** Activa |
| 54 | `drv2605_read_reg` | [`src/haptics.c:158-165`](../../firmware/src/haptics.c#L158-L165) | `static int drv2605_read_reg(uint8_t reg, uint8_t *value)` | `main`, `sysworkq` | **(a)** Activa |
| 55 | `drv2605_probe_addr` | [`src/haptics.c:172-177`](../../firmware/src/haptics.c#L172-L177) | `static int drv2605_probe_addr(uint16_t addr)` | `main` (`haptics_init`) | **(a)** Activa |
| 56 | `drv2605_set_rtp` | [`src/haptics.c:184-201`](../../firmware/src/haptics.c#L184-L201) | `static int drv2605_set_rtp(uint8_t amplitude)` | `sysworkq` (`haptics_pattern_work_handler`) | **(a)** Activa |
| 57 | `haptics_i2c_suspend` | [`src/haptics.c:205-218`](../../firmware/src/haptics.c#L205-L218) | `static int haptics_i2c_suspend(void)` | `main`, `fsm_thread_id`, `sysworkq` | **(a)** Activa |
| 58 | `haptics_i2c_resume` | [`src/haptics.c:220-233`](../../firmware/src/haptics.c#L220-L233) | `static int haptics_i2c_resume(void)` | `fsm_thread_id`, `sysworkq` | **(a)** Activa |
| 59 | `drv2605_idle` | [`src/haptics.c:238-259`](../../firmware/src/haptics.c#L238-L259) | `static int drv2605_idle(void)` | `main`, `fsm_thread_id`, `sysworkq` | **(a)** Activa |
| 60 | `haptics_diagnostic_restore` | [`src/haptics.c:261-277`](../../firmware/src/haptics.c#L261-L277) | `static int haptics_diagnostic_restore(void)` | `sysworkq`, `fsm_thread_id` | **(a)** Activa |
| 61 | `haptics_diagnostic_finish` | [`src/haptics.c:279-289`](../../firmware/src/haptics.c#L279-L289) | `static void haptics_diagnostic_finish(uint8_t result, uint8_t status)` | `sysworkq` | **(a)** Activa |
| 62 | `haptics_diagnostic_work_handler` | [`src/haptics.c:291-347`](../../firmware/src/haptics.c#L291-L347) | `static void haptics_diagnostic_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 63 | `drv2605_wake` | [`src/haptics.c:349-388`](../../firmware/src/haptics.c#L349-L388) | `static int drv2605_wake(void)` | `fsm_thread_id`, `sysworkq` | **(a)** Activa |
| 64 | `drv2605_play_effect` | [`src/haptics.c:395-424`](../../firmware/src/haptics.c#L395-L424) | `static int drv2605_play_effect(uint8_t effect)` | *(solo desde `haptics_play_effect`)* | **(d)** No alcanzada en `HEAD` |
| 65 | `get_pattern_steps` | [`src/haptics.c:432-473`](../../firmware/src/haptics.c#L432-L473) | `static const struct haptic_step *get_pattern_steps(enum haptics_pattern pattern, size_t *step_count)` | `sysworkq` | **(a)** Activa |
| 66 | `get_next_step` | [`src/haptics.c:481-497`](../../firmware/src/haptics.c#L481-L497) | `static bool get_next_step(uint8_t *amplitude, uint16_t *duration_ms)` | `sysworkq` | **(a)** Activa |
| 67 | `haptics_pattern_work_handler` | [`src/haptics.c:503-533`](../../firmware/src/haptics.c#L503-L533) | `static void haptics_pattern_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 68 | `haptics_effect_work_handler` | [`src/haptics.c:535-547`](../../firmware/src/haptics.c#L535-L547) | `static void haptics_effect_work_handler(struct k_work *work)` | `sysworkq` | **(d)** No alcanzada en `HEAD` |
| 69 | `nbm_bypass_init` | [`src/haptics.c:553-567`](../../firmware/src/haptics.c#L553-L567) | `static int nbm_bypass_init(void)` | *(ninguno — nunca invocada)* | **(d)** Función huérfana residual del `NBM5100A` (`0x2E`) |
| 70 | `test_led_off` | [`src/haptics_test_indicator.c:15-19`](../../firmware/src/haptics_test_indicator.c#L15-L19) | `static void test_led_off(struct k_work *work)` | `sysworkq` (solo `nrf52dk`) | **(d)** Diagnóstico opcional |
| 71 | `battery_classify` | [`src/battery.c:110-130`](../../firmware/src/battery.c#L110-L130) | `static enum battery_level battery_classify(int32_t voltage_mv)` | `sysworkq` | **(a)** Activa |
| 72 | `votes_at_or_below` | [`src/battery.c:132-141`](../../firmware/src/battery.c#L132-L141) | `static uint8_t votes_at_or_below(enum battery_level level)` | `sysworkq` | **(a)** Activa |
| 73 | `votes_at_or_above` | [`src/battery.c:143-152`](../../firmware/src/battery.c#L143-L152) | `static uint8_t votes_at_or_above(enum battery_level level)` | `sysworkq` | **(a)** Activa |
| 74 | `battery_event_for_level` | [`src/battery.c:154-164`](../../firmware/src/battery.c#L154-L164) | `static event_type_t battery_event_for_level(enum battery_level level)` | `sysworkq` | **(a)** Activa |
| 75 | `battery_finish_verification` | [`src/battery.c:166-208`](../../firmware/src/battery.c#L166-L208) | `static void battery_finish_verification(void)` | `sysworkq` | **(a)** Activa |
| 76 | `battery_monitor_work_handler` | [`src/battery.c:210-304`](../../firmware/src/battery.c#L210-L304) | `static void battery_monitor_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |
| 77 | `app_settings_set` | [`src/flash_memory.c:36-128`](../../firmware/src/flash_memory.c#L36-L128) | `static int app_settings_set(const char *name, size_t len, settings_read_cb read_cb, void *cb_arg)` | `main` (`settings_load`) | **(a)** Activa |
| 78 | `wdt_registers_match` | [`src/wdt_guard.c:25-30`](../../firmware/src/wdt_guard.c#L25-L30) | `static bool wdt_registers_match(void)` | `main` (`wdt_guard_init`) | **(a)** Activa |
| 79 | `wdt_init_failed` | [`src/wdt_guard.c:32-47`](../../firmware/src/wdt_guard.c#L32-L47) | `static bool wdt_init_failed(void)` | `main` (`wdt_guard_init`) | **(a)** Activa (rama de fallo) |
| 80 | `guard_work_handler` | [`src/wdt_guard.c:52-82`](../../firmware/src/wdt_guard.c#L52-L82) | `static void guard_work_handler(struct k_work *work)` | `sysworkq` | **(a)** Activa |

*(En [`tests/test_pending_storage.c`](../../tests/test_pending_storage.c) existen además 7 funciones `static` de arnés —`find_setting`, `settings_subsys_init`, `fake_read`, `settings_name_steq`, `settings_load`, `settings_save_one`, `settings_delete`—, en [`tests/test_routine_commands.c`](../../tests/test_routine_commands.c) 2 funciones `static` —`add_event_for_conn`, `storage_save_app_id`—, más el stub `diagnostics_report_error` y los 4 `main()` de [`tests/`](../../tests/)).*

---

### 20.3.7. Inventario completo de variables globales y estáticas de estado

Se documentan todas las variables globales, estáticas de archivo y estáticas locales en los 15 archivos `src/*.c` (más constantes estructurales en `.rodata`/`.data`):

| # | Símbolo | Archivo y línea | Tipo y calificador | Enlace / Sección ELF | Mecanismo de sincronización y propietario |
|---:|---|---|---|---|---|
| 1 | `EMERGENCY_RETRY_MS` | [`src/app_state.c:12`](../../firmware/src/app_state.c#L12) | `const uint32_t[5]` | Externo / `.rodata` | Inmutable (`{1000, 2000, 5000, 10000, 30000}`) |
| 2 | `current_retry_index` | [`src/app_state.c:14`](../../firmware/src/app_state.c#L14) | `uint8_t` | Externo / `.bss` | Confinado exclusivamente a `fsm_thread_id` |
| 3 | `connection_timeout_work` | [`src/app_state.c:16`](../../firmware/src/app_state.c#L16) | `static struct k_work_delayable` | Interno / `.bss` | API thread-safe `k_work_*` de Zephyr |
| 4 | `emergency_retry_work` | [`src/app_state.c:17`](../../firmware/src/app_state.c#L17) | `static struct k_work_delayable` | Interno / `.bss` | API thread-safe `k_work_*` de Zephyr |
| 5 | `auth_delivery_retry_work` | [`src/app_state.c:18`](../../firmware/src/app_state.c#L18) | `static struct k_work_delayable` | Interno / `.bss` | API thread-safe `k_work_*` (`200 ms` ACK / `5000 ms` rutina) |
| 6 | `advertising_restart_work` | [`src/app_state.c:19`](../../firmware/src/app_state.c#L19) | `static struct k_work_delayable` | Interno / `.bss` | API thread-safe `k_work_*` de Zephyr |
| 7 | `critical_window_work` | [`src/app_state.c:20`](../../firmware/src/app_state.c#L20) | `static struct k_work_delayable` | Interno / `.bss` | API thread-safe `k_work_*` de Zephyr |
| 8 | `advertising_attempts` | [`src/app_state.c:22`](../../firmware/src/app_state.c#L22) | `static uint8_t` | Interno / `.bss` | Confinado a `fsm_thread_id` (`0..3`) |
| 9 | `test_setup_sem` | [`src/app_state.c:23`](../../firmware/src/app_state.c#L23) | `struct k_sem` (`K_SEM_DEFINE`) | Externo / `._k_sem.static.*` | Semáforo kernel (`0`, máx. `1`) entre `main` y `fsm_thread_id` |
| 10 | `test_setup_result` | [`src/app_state.c:24`](../../firmware/src/app_state.c#L24) | `static int` | Interno / `.bss` | Ordenado *happens-before* por `k_sem_give`/`k_sem_take` sobre `test_setup_sem` |
| 11 | `current_state` | [`src/app_state.c:27`](../../firmware/src/app_state.c#L27) | `static volatile app_state_t` | Interno / `.bss` | Escritura exclusiva en `fsm_thread_id`; lectura atómica de palabra alineada en `BT_RX`/`sysworkq` vía `get_current_state()` |
| 12 | `event_queue` | [`src/app_state.c:29`](../../firmware/src/app_state.c#L29) | `struct k_msgq` (`K_MSGQ_DEFINE`, 20×24 B) | Externo / `._k_msgq.static.*` + `.bss` | Spinlock interno del kernel Zephyr (`k_msgq_put` MPSC / `k_msgq_get` consumidor único `fsm_thread_id`) |
| 13 | `fsm_thread_id` | [`src/app_state.c:37`](../../firmware/src/app_state.c#L37) | `const k_tid_t` + stack `4098 B` | Externo / `._k_thread_data.*` + `.noinit` | Gestionado por planificador de Zephyr |
| 14 | `emergency_alerts_active` | [`src/app_state.c:39`](../../firmware/src/app_state.c#L39) | `static bool` | Interno / `.bss` | Confinado a `fsm_thread_id` |
| 15 | `reboot_pending` | [`src/app_state.c:41`](../../firmware/src/app_state.c#L41) | `static bool` | Interno / `.bss` | Confinado a `fsm_thread_id` |
| 16 | `suspended_idle` | [`src/app_state.c:42`](../../firmware/src/app_state.c#L42) | `static bool` | Interno / `.bss` | Confinado a `fsm_thread_id` |
| 17 | `critical_idle` | [`src/app_state.c:43`](../../firmware/src/app_state.c#L43) | `static bool` | Interno / `.bss` | Confinado a `fsm_thread_id` |
| 18 | `critical_window_open` | [`src/app_state.c:44`](../../firmware/src/app_state.c#L44) | `static bool` | Interno / `.bss` | Confinado a `fsm_thread_id` |
| 19 | `boot_battery_seen` | [`src/app_state.c:45`](../../firmware/src/app_state.c#L45) | `static bool` | Interno / `.bss` | Confinado a `fsm_thread_id` |
| 20 | `boot_reconnect_pending` | [`src/app_state.c:46`](../../firmware/src/app_state.c#L46) | `static bool` | Interno / `.bss` | Confinado a `fsm_thread_id` |
| 21 | `auth_ack_pending`, `routine`, `routine_loaded` | [`src/app_state.c:47-49`](../../firmware/src/app_state.c#L47-L49) | `static bool`, `static routine_delivery_t`, `static bool` | Interno / `.bss` | Confinados a `fsm_thread_id` |
| 22 | `critical_window_deadline_ms` | [`src/app_state.c:50`](../../firmware/src/app_state.c#L50) | `static int64_t` | Interno / `.bss` | Confinado a `fsm_thread_id` |
| 23 | `battery_level` | [`src/app_state.c:51`](../../firmware/src/app_state.c#L51) | `static int` (`= -1`) | Interno / `.data` | Confinado a `fsm_thread_id` |
| 24 | `hold_blocked`, `hold_released`, `hold_pattern_done`, `hold_action` | [`src/app_state.c:67-74`](../../firmware/src/app_state.c#L67-L74) | `static bool` (×3), `static enum { ... }` | Interno / `.bss` | Confinados a `fsm_thread_id` |
| 26 | `joya_*_uuid` (11 objetos) | [`src/ble_driver.c:13-30`](../../firmware/src/ble_driver.c#L13-L30) | `static struct bt_uuid_128` (sin `const`) | Interno / `.data` | Solo lectura tras carga C runtime (`joya_commands_svc_uuid`, `joya_tx_uuid`, `joya_rx_uuid`, `joya_auth_svc_uuid`, `joya_rx_auth_uuid`, `joya_config_svc_uuid`, `joya_name_uuid`, `joya_diagnostics_uuid`, `joya_battery_svc_uuid`, `joya_battery_change_uuid`, `joya_battery_measurement_uuid`) |
| 27 | `joya_adv_param`, `ibeacon_adv_param`, `connection_ibeacon_ad`, `ad` | [`src/ble_driver.c:33-58, 464-466`](../../firmware/src/ble_driver.c#L33-L58) | `static const` | Interno / `.rodata` | Inmutables en Flash |
| 28 | `ibeacon_adv` | [`src/ble_driver.c:60`](../../firmware/src/ble_driver.c#L60) | `static struct bt_le_ext_adv *` | Interno / `.bss` | Escrito una vez en `ble_driver_init()` (`main`); usado bajo `ibeacon_mutex` |
| 29 | `ibeacon_running` | [`src/ble_driver.c:61`](../../firmware/src/ble_driver.c#L61) | `static bool` | Interno / `.bss` | Protegido estrictamente por `ibeacon_mutex` |
| 30 | `connectable_adv_running` | [`src/ble_driver.c:63`](../../firmware/src/ble_driver.c#L63) | `static atomic_t` | Interno / `.bss` | Operaciones atómicas `atomic_set` / `atomic_clear` / `atomic_get` |
| 31 | `ibeacon_mutex` | [`src/ble_driver.c:64`](../../firmware/src/ble_driver.c#L64) | `static struct k_mutex` | Interno / `._k_mutex.static.*` | Mutex kernel con herencia de prioridad entre `fsm_thread_id` y `sysworkq` |
| 32 | `ibeacon_stop_work` | [`src/ble_driver.c:139`](../../firmware/src/ble_driver.c#L139) | `struct k_work` (`K_WORK_DEFINE`) | Externo / `.data` | Cola `sysworkq` |
| 33 | `current_conn` | [`src/ble_driver.c:142`](../../firmware/src/ble_driver.c#L142) | `static struct bt_conn *` | Interno / `.bss` | Protegido por `conn_mutex` + conteo de referencias `bt_conn_ref`/`unref` |
| 34 | `current_conn_authenticated` | [`src/ble_driver.c:143`](../../firmware/src/ble_driver.c#L143) | `static bool` | Interno / `.bss` | Protegido por `conn_mutex` |
| 35 | `notify_enabled` | [`src/ble_driver.c:144`](../../firmware/src/ble_driver.c#L144) | `static bool` | Interno / `.bss` | Protegido por `conn_mutex` |
| 36 | `battery_change_notify_enabled` | [`src/ble_driver.c:145`](../../firmware/src/ble_driver.c#L145) | `static bool` | Interno / `.bss` | Protegido por `conn_mutex` |
| 37 | `battery_measurement_notify_enabled` | [`src/ble_driver.c:146`](../../firmware/src/ble_driver.c#L146) | `static bool` | Interno / `.bss` | Protegido por `conn_mutex` |
| 38 | `diagnostics_notify_enabled` | [`src/ble_driver.c:147`](../../firmware/src/ble_driver.c#L147) | `static bool` | Interno / `.bss` | Protegido por `conn_mutex` |
| 39 | `diagnostics_session_epoch` | [`src/ble_driver.c:148`](../../firmware/src/ble_driver.c#L148) | `static uint32_t` (`= 1`) | Interno / `.data` | Protegido por `conn_mutex` (contador monotónico de épocas de sesión) |
| 40 | `conn_mutex` | [`src/ble_driver.c:150`](../../firmware/src/ble_driver.c#L150) | `static struct k_mutex` | Interno / `._k_mutex.static.*` | Mutex kernel (`K_FOREVER` salvo `K_NO_WAIT` en ruta de diagnóstico) |
| 41 | `ota_mutex` | [`src/ota_access.c:10`](../../firmware/src/ota_access.c#L10) | `static struct k_mutex` | Interno / `._k_mutex.static.*` | Serializa `fsm_thread_id`, `BT_RX`, `mcumgr_wq` y `sysworkq` |
| 42 | `idle_close_work` | [`src/ota_access.c:11`](../../firmware/src/ota_access.c#L11) | `static struct k_work_delayable` | Interno / `.bss` | Coordinado bajo `ota_mutex` + API `k_work_*` |
| 43 | `service_enabled`, `uploading`, `upload_complete`, `close_requested` | [`src/ota_access.c:12-15`](../../firmware/src/ota_access.c#L12-L15) | `static bool` (×4) | Interno / `.bss` | Protegidas estrictamente por `ota_mutex` |
| 44 | `image_status_callback` | [`src/ota_access.c:75-81`](../../firmware/src/ota_access.c#L75-L81) | `static struct mgmt_callback` | Interno / `.data` | Nodo en lista enlazada de callbacks de `MCUmgr` |
| 45 | `test_image_active` | [`src/test_image_guard.c:9`](../../firmware/src/test_image_guard.c#L9) | `static atomic_t` | Interno / `.bss` | Operaciones atómicas entre `main`, `mcumgr_wq` y `sysworkq` |
| 46 | `confirmation_deadline_work` | [`src/test_image_guard.c:20`](../../firmware/src/test_image_guard.c#L20) | `struct k_work_delayable` (`K_WORK_DELAYABLE_DEFINE`) | Externo / `.data` | API `k_work_*` |
| 47 | `image_confirmed_callback` | [`src/test_image_guard.c:37-40`](../../firmware/src/test_image_guard.c#L37-L40) | `static struct mgmt_callback` | Interno / `.data` | Nodo en lista enlazada de `MCUmgr` |
| 48 | `init_bits`, `init_complete` | [`src/diagnostics.c:6-7`](../../firmware/src/diagnostics.c#L6-L7) | `static atomic_t` (×2) | Interno / `.bss` | Operaciones atómicas `atomic_or` / `atomic_set` / `atomic_get` |
| 49 | `pending_lock` | [`src/diagnostics.c:9`](../../firmware/src/diagnostics.c#L9) | `static struct k_spinlock` | Interno / `.bss` | Spinlock IRQ-safe (`k_spin_lock` / `k_spin_unlock`) |
| 50 | `pending_init_session`, `pending_error_session`, `pending_error_code` | [`src/diagnostics.c:10-12`](../../firmware/src/diagnostics.c#L10-L12) | `static uint32_t` (×2), `static uint8_t` | Interno / `.bss` | Protegidas estrictamente por `pending_lock` |
| 51 | `diagnostics_work` | [`src/diagnostics.c:37`](../../firmware/src/diagnostics.c#L37) | `struct k_work` (`K_WORK_DEFINE`) | Externo / `.data` | Cola `sysworkq` |
| 52 | `button` | [`src/button.c:9-10`](../../firmware/src/button.c#L9-L10) | `static const struct gpio_dt_spec` | Interno / `.rodata` | Inmutable (`P0.13` en `joya_nrf52`) |
| 53 | `button_cb_data` | [`src/button.c:12`](../../firmware/src/button.c#L12) | `static struct gpio_callback` | Interno / `.bss` | Registrado en driver GPIO en `button_init()` |
| 54 | `debounce_work`, `click_window_work`, `factory_hold_work` | [`src/button.c:14-16`](../../firmware/src/button.c#L14-L16) | `static struct k_work_delayable` (×3) | Interno / `.bss` | API `k_work_*` (serializados en `sysworkq`) |
| 55 | `press_start_ms`, `last_stable_pressed`, `press_active`, `factory_threshold_sent` | [`src/button.c:21, 24-26`](../../firmware/src/button.c#L21) | `static uint32_t`, `static bool` (×3) | Interno / `.bss` | Inicializadas en `main` antes de habilitar IRQ; luego accedidas solo en `sysworkq` |
| 56 | `pulse_count` | [`src/button.c:22`](../../firmware/src/button.c#L22) | `static atomic_t` | Interno / `.bss` | `atomic_inc` / `atomic_set` / `atomic_get` en `sysworkq` |
| 57 | `haptic_en`, `haptic_i2c`, `pattern_*` (8 tablas) | [`src/haptics.c:17-21, 70-132`](../../firmware/src/haptics.c#L17-L21) | `static const` | Interno / `.rodata` | Inmutables en Flash |
| 58 | `drv2605_addr`, `haptics_ready` | [`src/haptics.c:33-34`](../../firmware/src/haptics.c#L33-L34) | `static uint16_t`, `static bool` | Interno / `.bss` | Escritas en `haptics_init()` |
| 59 | `haptic_enabled`, `active_pattern`, `active_step_index`, `pattern_completion`, `effect_poll_count`, `i2c_suspended` | [`src/haptics.c:35, 38-40, 48, 203`](../../firmware/src/haptics.c#L35) | `static` escalares/puntero | Interno / `.bss` | Sincronizados entre `fsm_thread_id` y `sysworkq` mediante `k_work_cancel_delayable_sync()` y `diagnostic_active` |
| 60 | `haptics_allowed` | [`src/haptics.c:36`](../../firmware/src/haptics.c#L36) | `static atomic_t` (`= 0`) | Interno / `.bss` | Operaciones atómicas (`0` al arrancar hasta lectura SAADC válida `> 3500 mV`) |
| 61 | `haptics_pattern_work`, `haptics_effect_work`, `haptics_diagnostic_work`, `pattern_work_sync`, `effect_work_sync`, `diagnostic_work_sync`, `diagnostic_active`, `diagnostic_started`, `diagnostic_deadline_ms`, `diagnostic_session`, `diagnostic_callback` | [`src/haptics.c:43-57`](../../firmware/src/haptics.c#L43-L57) | `static struct k_work_delayable` (×3), `static struct k_work_sync` (×3), `atomic_t`, escalares | Interno / `.data` + `.bss` | `*_work_sync` usados solo desde `fsm_thread_id`; `diagnostic_active` (`atomic_cas`) serializa autodiagnóstico frente a patrones |
| 62 | `test_led`, `test_led_ready`, `test_led_off_work` | [`src/haptics_test_indicator.c:12-21`](../../firmware/src/haptics_test_indicator.c#L12-L21) | `static const`, `static bool`, `static struct k_work_delayable` | Interno | **(d)** Solo compilado con `CONFIG_JOYA_HAPTICS_TEST_INDICATOR=y` |
| 63 | `battery_adc` | [`src/battery.c:18-19`](../../firmware/src/battery.c#L18-L19) | `static const struct adc_dt_spec` | Interno / `.rodata` | Inmutable (`SAADC` canal 0, `AIN7`) |
| 64 | `initialized`, `last_valid`, `last_voltage_mv` | [`src/battery.c:21-23`](../../firmware/src/battery.c#L21-L23) | `static atomic_t` (×3) | Interno / `.bss` | Operaciones atómicas lock-free |
| 65 | `battery_monitor_lock` | [`src/battery.c:32`](../../firmware/src/battery.c#L32) | `struct k_mutex` (`K_MUTEX_DEFINE`) | Externo / `._k_mutex.static.*` | Protege todo el estado del clasificador y votador 5/6 |
| 66 | `monitoring`, `verifying`, `recheck_requested`, `recheck_level`, `monitor_generation`, `verification_count`, `votes[3]`, `confirmed_level` | [`src/battery.c:33-40`](../../firmware/src/battery.c#L33-L40) | `static` escalares/arreglo (`recheck_level` y `confirmed_level` init `-1`) | Interno / `.bss` + `.data` | Protegidas estrictamente por `battery_monitor_lock` |
| 67 | `battery_monitor_work` | [`src/battery.c:43`](../../firmware/src/battery.c#L43) | `struct k_work_delayable` (`K_WORK_DELAYABLE_DEFINE`) | Externo / `.data` | Cola `sysworkq` |
| 68 | `joya_app_id` | [`src/flash_memory.c:4`](../../firmware/src/flash_memory.c#L4) | `uint8_t[16]` | Externo / `.bss` | Escrito en `main` (boot) y `fsm_thread_id`; leído en `fsm_thread_id` |
| 69 | `joya_emergency_phase`, `pending_routine_event`, `pending_routine_dirty`, `pending_routine_owner`, `storage_persistent_available` | [`src/flash_memory.c:5-10`](../../firmware/src/flash_memory.c#L5-L10) | `static` | Interno / `.bss` | Escritas en `main` (boot) y luego exclusivamente en `fsm_thread_id` |
| 70 | `joya_name` | [`src/flash_memory.c:12`](../../firmware/src/flash_memory.c#L12) | `static char[32]` (`= "Joya"`) | Interno / `.data` | Escrito en `main`/`fsm_thread_id` (reset) y `BT_RX` (`on_name_write`); leído en `BT_RX` (`on_name_read`) y `fsm_thread_id` (**sin mutex dedicado**, véase `23_known_limitations.md`) |
| 71 | `zeros` *(estática local en `is_app_id_empty`)* | [`src/flash_memory.c:206`](../../firmware/src/flash_memory.c#L206) | `static const uint8_t[16]` (`= {0}`) | Interno / `.rodata` | Inmutable en Flash |
| 72 | `wdt` | [`src/wdt_guard.c:15`](../../firmware/src/wdt_guard.c#L15) | `static const struct device *const` | Interno / `.rodata` | Puntero constante a `wdt0` (`0x40010000`) |
| 73 | `wdt_channel`, `watchdog_ready` | [`src/wdt_guard.c:16-17`](../../firmware/src/wdt_guard.c#L16-L17) | `static int`, `static bool` | Interno / `.bss` | Escritas una sola vez en `wdt_guard_init()` (`main`) |
| 74 | `main_ready`, `fsm_processing`, `fsm_started_ms`, `fsm_progress` | [`src/wdt_guard.c:18-21`](../../firmware/src/wdt_guard.c#L18-L21) | `static atomic_t` (×4) | Interno / `.bss` | Atómicos escritos por `main`/`fsm_thread_id` y leídos por `sysworkq` (`guard_work_handler`) |
| 75 | `pending_since_ms`, `observed_progress` | [`src/wdt_guard.c:22-23`](../../firmware/src/wdt_guard.c#L22-L23) | `static uint32_t`, `static atomic_val_t` | Interno / `.bss` | Confinadas exclusivamente a `guard_work_handler` en `sysworkq` |
| 76 | `guard_work` | [`src/wdt_guard.c:50`](../../firmware/src/wdt_guard.c#L50) | `struct k_work_delayable` (`K_WORK_DELAYABLE_DEFINE`) | Externo / `.data` | Cola `sysworkq` |

---

## 20.4. Recorrido Extremo a Extremo de los Datos por las Estructuras del Firmware

### 20.4.1. Diagrama integral de flujo de datos y fronteras de sincronización

```mermaid
flowchart LR
    subgraph HW["Periféricos Hardware nRF52832"]
        P_BTN["GPIO P0.13 (GPIOTE)"]
        P_ADC["SAADC AIN7 (P0.31)"]
        P_RAD["RADIO 2.4 GHz (LLL/ULL)"]
        P_I2C["TWIM0 + P0.07 (DRV2605)"]
        P_FLS["NVMC Flash (NVS 0x7A000)"]
        P_WDT["WDT0 (CRV = 983040)"]
    end

    subgraph WQ["Contextos Productores Asíncronos"]
        W_BTN["debounce_work / click_window_work (pulse_count)"]
        W_BAT["battery_monitor_work (votes[3], battery_monitor_lock)"]
        T_BTRX["Hilo BT_RX (on_rx_*, on_ccc_*, on_connected/disconnected)"]
        T_MCM["mcumgr_wq (image_status_handler, ota_mutex)"]
    end

    subgraph CORE["Núcleo Serializado de Dominio"]
        MSGQ["k_msgq event_queue (20 x app_event_t = 480 B)"]
        FSM["fsm_thread_id: process_event() (current_state, flags)"]
        CACHE["Caché RAM Storage (joya_app_id, joya_emergency_phase, pending_routine_event, joya_name)"]
    end

    subgraph OUT["Transporte Saliente y Supervisión"]
        BLE_ST["Estado Sesión BLE (conn_mutex: current_conn, notify_enabled, epoch)"]
        DIAG["Diagnóstico (pending_lock -> diagnostics_work)"]
        WDG["Supervisor WDT (fsm_progress -> guard_work)"]
    end

    P_BTN -->|"IRQ flanco"| W_BTN
    W_BTN -->|"add_event()"| MSGQ
    P_ADC -->|"adc_read_dt()"| W_BAT
    W_BAT -->|"5/6 votos -> add_event()"| MSGQ
    W_BAT -->|"ble_send_battery_measurement()"| BLE_ST
    P_RAD <-->|"PDU ATT/SMP"| T_BTRX
    T_BTRX -->|"bt_conn_ref + add_event_for_conn()"| MSGQ
    T_BTRX -->|"SMP frames"| T_MCM
    T_MCM -->|"stream_flash slot1"| P_FLS
    T_MCM -->|"EV_OTA_UPDATE_STOPPED"| MSGQ

    MSGQ -->|"k_msgq_get(K_FOREVER)"| FSM
    FSM <-->|"storage_get_* / storage_save_*"| CACHE
    CACHE <-->|"settings_save_one / load"| P_FLS
    FSM -->|"haptics_play* (cancel_sync)"| P_I2C
    FSM -->|"ble_mark_authenticated / ble_send_*"| BLE_ST
    BLE_ST -->|"bt_gatt_notify()"| P_RAD

    FSM -->|"wdt_guard_fsm_event_begin/end"| WDG
    MSGQ -.->|"k_msgq_num_used_get()"| WDG
    WDG -->|"wdt_feed() cada 10 s"| P_WDT

    CACHE -.->|"DIAG_ERROR_FLASH_WRITE"| DIAG
    MSGQ -.->|"DIAG_ERROR_EVENT_QUEUE_FULL"| DIAG
    DIAG -->|"ble_diagnostics_notify_for_session()"| BLE_ST
```

### 20.4.2. Trazado paso a paso por estructuras en los cuatro caminos críticos

#### Camino 1: Gesto físico de la usuaria → Persistencia NVS → Notificación GATT `TX`
1. **Captura por interrupción**: Un flanco en `P0.13` dispara `button_isr_handler()` ([`src/button.c:54`](../../firmware/src/button.c#L54)), que programa `debounce_work` a `+50 ms` sin tocar `event_queue`.
2. **Clasificación en `sysworkq`**: `debounce_work_handler()` ([`src/button.c:65`](../../firmware/src/button.c#L65)) muestrea el pin con `gpio_pin_get_dt(&button)`. Si la usuaria hace un clic corto (`< 5000 ms`), incrementa `pulse_count` (`atomic_inc`) y reprograma `click_window_work` a `+900 ms`. Si hace triple clic, `click_window_work_handler()` ([`src/button.c:128`](../../firmware/src/button.c#L128)) extrae y limpia `pulse_count` con `atomic_set(&pulse_count, 0)` y llama `add_event(EV_BTN_EMERGENCY)`.
3. **Empaquetado en `event_queue`**: `add_event_for_conn()` ([`src/app_state.c:383`](../../firmware/src/app_state.c#L383)) construye en pila un `app_event_t` de `24 bytes` (`{.type = EV_BTN_EMERGENCY, .conn = NULL, .app_id = {0}}`) y lo copia por valor al buffer circular `_k_fifo_buf_event_queue` (`480 bytes`) mediante `k_msgq_put(&event_queue, &entry, K_NO_WAIT)`.
4. **Despacho serializado en `fsm_thread_id`**: `fsm_thread_loop()` ([`src/app_state.c:409`](../../firmware/src/app_state.c#L409)) despierta de `k_msgq_get`, registra timestamp en `fsm_started_ms` y `fsm_processing = 1` (`wdt_guard_fsm_event_begin()`), y ejecuta `process_event(&entry)`.
5. **Mutación RAM-first + NVS**: `process_event()` ([`src/app_state.c:843-867`](../../firmware/src/app_state.c#L843-L867)) cancela cualquier diagnóstico háptico en curso, limpia el evento de rutina pendiente (`routine_delivery_clear(&routine)` y `storage_save_pending_routine_event(false)` escribiendo `0x00` de `1 B` en `"joya/routine_event"` si correspondía) y, si `!is_app_id_empty()`, actualiza `joya_emergency_phase = EMERGENCY_PENDING_ACK` en RAM y persiste el byte `0x01` en `"joya/emergency"` (`storage_save_emergency_phase()`).
6. **Salida háptica y BLE**: `haptics_play(HAPTICS_PATTERN_EMERGENCY)` despierta `TWIM0` (`PM_DEVICE_ACTION_RESUME`), activa `P0.07`, espera `10 ms` y agenda `haptics_pattern_work` (`2000 ms` a amplitud RTP `127`). Si `current_state == STATE_AUTHENTICATED`, `emergency_restart_alerts()` llama a `ble_send_event_authenticated(COMMAND_EMERGENCY)`, la cual delega en `ble_send_payload_authenticated()`, toma `conn_mutex`, adquiere referencia `bt_conn_ref(current_conn)` verificando `current_conn_authenticated && notify_enabled`, busca `joya_commands_svc.attrs[2]` (`bt_gatt_find_by_uuid`) e invoca `bt_gatt_notify(conn, attr, data, 1)` antes de programar `emergency_retry_work` a `+1000 ms` (y si estaba en `suspended_idle` / `critical_idle`, despierta inmediatamente la publicidad o abre `start_critical_window()`).

#### Camino 2: Recepción GATT `RX_AUTH` (`16 B`) → Vinculación de conexión → Entrega diferida post-auth
1. **Ingreso ATT en `BT_RX`**: El cliente escribe 16 bytes de ejemplo (`00 01 ... 0F`) sobre `joya_auth_svc.attrs[2]` (`...5101`). Zephyr invoca `on_rx_auth_write()` ([`src/ble_driver.c:211`](../../firmware/src/ble_driver.c#L211)) → `on_rx_auth_write_handler()` ([`src/app_comm.c:54`](../../firmware/src/app_comm.c#L54)).
2. **Retención segura de `struct bt_conn *`**: Tras validar `offset == 0` y `len == 16`, `add_event_for_conn(EV_APP_IDENTIFIER_RECEIVED, conn, buf)` incrementa el contador de referencias del objeto de conexión (`bt_conn_ref(conn)`), copia los 16 bytes en `entry.app_id` y encola en `event_queue`. Si `k_msgq_put` fallase, libera inmediatamente `bt_conn_unref(entry.conn)` y devuelve `BT_ATT_ERR_INSUFFICIENT_RESOURCES`.
3. **Verificación anti-conexión obsoleta (TOCTOU) y entrega diferida (`auth_ack_pending`)**: En `process_event()` ([`src/app_state.c:1059-1141`](../../firmware/src/app_state.c#L1059-L1141)), tanto si llega en `STATE_SETUP_WAITING_IDENTIFIER` como si llega anticipadamente en `STATE_WAITING_NOTIFICATION_ENABLE` (`__fallthrough`), la FSM comprueba `ble_is_current_conn(entry->conn)` bajo `conn_mutex`. Si coincide con `joya_app_id` (o si estaba vacío y se guarda), llama a `ble_mark_authenticated_conn(entry->conn)`, intenta enviar `COMMAND_ACK` (`0x05`) sobre `entry->conn` (dejando `auth_ack_pending = true` y programando `auth_delivery_retry_work` a `200 ms` si el CCC `TX` aún no estaba habilitado o no había buffers TX), ejecuta `send_pending_after_auth()` cuando el `ACK` salió (retransmitiendo emergencia `0x04` o iniciando envíos `0x02` cada `5 s` hasta recibir `0x46`) y notifica `battery_level`. Finalmente, `fsm_thread_loop()` libera `bt_conn_unref(entry.conn)` en la línea 414.

#### Camino 3: Conversión SAADC → Votación 5/6 con histéresis → Reconexión diferida de arranque o `critical_idle`
1. **Muestreo desacoplado de mutex**: `battery_monitor_work_handler()` ([`src/battery.c:210`](../../firmware/src/battery.c#L210)) captura `generation = monitor_generation` y `was_verifying = verifying` bajo `battery_monitor_lock`, libera el mutex para ejecutar la conversión síncrona `adc_read_dt()` en `AIN7` (`P0.31`) sin bloquear otros hilos, escala por $(120 + 82) / 82$ con redondeo entero, y revalida `monitoring && generation == monitor_generation` al retomar `battery_monitor_lock`.
2. **Telemetría cruda + Votación**: Publica cada lectura válida de 2 bytes LE por `ble_send_battery_measurement(voltage_mv)` (que comprueba `STATE_AUTHENTICATED` y `battery_measurement_notify_enabled`) y acumula votos en `votes[3]` durante 6 muestras (`10 s` × 6 = `~60 s` tras boot). Al lograr `5/6` votos en `battery_finish_verification()`, encola `EV_BATTERY_NORMAL`, `EV_BATTERY_LEVEL_1` o `EV_BATTERY_LEVEL_2` en `event_queue` (conservando el `confirmed_level` anterior si la cola estuviese llena para reintentar en el ciclo siguiente).
3. **Efecto sobre FSM**: La primera llegada de `EV_BATTERY_*` en `process_event()` ([`src/app_state.c:425-476`](../../firmware/src/app_state.c#L425-L476)) activa `boot_battery_seen = true` y, si hay `APP_ID` e imagen confirmada con nivel `0` o `1`, saca automáticamente al equipo de `STATE_UNPAIRED` hacia `STATE_BONDED_DISCONNECTED` iniciando publicidad conectable + iBeacon a los `~60 s` del arranque.

#### Camino 4: Aislamiento de época en diagnósticos (`diagnostics_session_epoch`) y latido `WDT0`
1. **Épocas de sesión**: Cada `on_connected` y cada `on_disconnected` incrementa `diagnostics_session_epoch` bajo `conn_mutex` ([`src/ble_driver.c:231, 255`](../../firmware/src/ble_driver.c#L231)). Cuando ocurre un fallo (p. ej. `DIAG_ERROR_FLASH_WRITE`), `diagnostics_report_error()` ([`src/diagnostics.c:72`](../../firmware/src/diagnostics.c#L72)) consulta `ble_diagnostics_session()` usando `k_mutex_lock(&conn_mutex, K_NO_WAIT)` (no bloqueante, apto incluso si `conn_mutex` ya está tomado por el mismo hilo o si se invoca desde contexto restringido), guarda `(error, session)` bajo `k_spin_lock(&pending_lock)` y despacha `diagnostics_work`. Cuando `diagnostics_work_handler()` corre en `sysworkq`, `ble_diagnostics_notify_for_session()` verifica que `session == diagnostics_session_epoch` siga vigente, garantizando que jamás se filtre un error de una sesión anterior hacia una nueva conexión.
2. **Vigilancia de progreso FSM**: `fsm_thread_loop()` envuelve `process_event()` entre `wdt_guard_fsm_event_begin()` y `wdt_guard_fsm_event_end()` (incrementando `fsm_progress`). Cada `10 s`, `guard_work_handler()` ([`src/wdt_guard.c:52`](../../firmware/src/wdt_guard.c#L52)) comprueba `main_ready == 1`, que ningún `process_event()` lleve `> 15 s` ejecutándose y que `event_queue` no lleve `> 15 s` con mensajes sin que `fsm_progress` avance; solo si ambas invariantes se cumplen escribe `0x6E524635` en `NRF_WDT->RR[0]` vía `wdt_feed()`.

### 20.4.3. Cronograma textual extremo a extremo a través de las estructuras del firmware

```text
Tiempo (ms)   Contexto / Hilo     Estructura / Primitiva tocada                  Acción y transición de datos
-----------   -----------------   -------------------------------------------   --------------------------------------------------------------------
t = 0         MCUboot -> main     NRF_WDT->CRV=983040, RREN=1, CONFIG=0x01      wdt_guard_init() arma WDT0 (30 s) y agenda guard_work (+10 s)
t = 2..15     main (prio 0)       joya_app_id[16], joya_emergency_phase, ...    storage_init() -> settings_load() hidrata caché RAM desde NVS
t = 15..25    main / fsm_thread   ibeacon_adv, smp_bt, 5x k_work_delayable      ble_driver_init() retira SMP, habilita BLE; fsm_thread_loop init works
t = 25..38    main                haptic_en (P0.07), TWIM0, drv2605_addr        haptics_init() sonda 0x5A, graba OD_CLAMP=0x72, pasa a STANDBY+SUSPEND
t = 39        main                battery_adc (AIN7), haptics_allowed=1         battery_init() mide VBAT > 3500 mV; battery_monitor_start() agenda work
t = 39        main -> sysworkq    init_complete=1, main_ready=1, NRF_WDT->RR[0] diagnostics_finish_init(); wdt_guard_main_ready() alimenta WDT0
t = 40        sysworkq (prio -1)  battery_monitor_lock, verifying=true          Muestra inicial detecta confirmed_level(-1) != NORMAL(0); abre 6 votos
t = 10040..   sysworkq            votes[0] = 1..6 (cada +10000 ms)              6 conversiones SAADC; en t ~= 60040 ms logra 6/6 >= 5 votos
t = 60040     sysworkq -> FSM     event_queue <- EV_BATTERY_NORMAL              process_event(): boot_reconnect_pending=true -> STATE_BONDED_DISCONNECTED
t = 60042     fsm_thread (prio 5) joya_adv_param (Set 0) + ibeacon_adv (Set 1)  Publicita "Joya de ..." (100-150 ms) + iBeacon ...6001 (1000-1200 ms)
t = 61200     BT_RX (prio -9)     conn_mutex: current_conn, epoch++             on_connected() retiene bt_conn_ref, despacha ibeacon_stop_work y evento
t = 61260     BT_RX -> FSM        conn_mutex: notify_enabled=true               on_ccc_changed(0x0001) -> FSM pasa a STATE_SETUP_WAITING_IDENTIFIER
t = 61320     BT_RX -> FSM        app_event_t.app_id[16] (ej. 00 01 .. 0F)      on_rx_auth_write_handler() -> check_app_id()==0 -> STATE_AUTHENTICATED
t = 61322     fsm_thread          current_conn_authenticated=true, attrs[2]     Envía COMMAND_ACK (0x05), nivel batería y reanuda emergencia o rutina 0x02
```