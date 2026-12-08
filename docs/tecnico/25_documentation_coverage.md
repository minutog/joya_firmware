# 25. Matriz de Cobertura Documental y Revisión Final

> **Alcance y línea base**: Este documento audita la cobertura completa del Manual Técnico (`docs/tecnico/`) frente al estado actual del repositorio en la rama `develop`, versión `v2.4.0` (commit `5eedca4`, [`VERSION`](../../firmware/VERSION) = `2.4.0+0`).

---

## 1. Matriz de Cobertura por Archivo del Repositorio (`v2.4.0` / `5eedca4`)

Todos los archivos rastreados dentro de `firmware/` en la versión `v2.4.0` (`5eedca4`) se listan a continuación con su ubicación documental y justificación en caso de exclusión.

### 1.1 Código fuente (`src/*.c`) y encabezados (`include/*.h`)

| Archivo | Estado | Documentos principales donde se analiza |
|---|---|---|
| `src/main.c` | Documentado | [01_system_architecture.md](01_system_architecture.md), [04_boot_initialization.md](04_boot_initialization.md), [code_reference/20a_core_fsm_comm.md](code_reference/20a_core_fsm_comm.md) |
| `include/main.h` | Documentado (archivo vacío, 0 B) | [01_system_architecture.md](01_system_architecture.md), [20_code_reference.md](20_code_reference.md), [code_reference/20a_core_fsm_comm.md](code_reference/20a_core_fsm_comm.md) |
| `src/app_state.c` / `include/app_state.h` | Documentado | [05_state_machine.md](05_state_machine.md), [06_concurrency.md](06_concurrency.md), [12_emergency_routines.md](12_emergency_routines.md), [code_reference/20a_core_fsm_comm.md](code_reference/20a_core_fsm_comm.md) |
| `src/app_comm.c` / `include/app_comm.h` | Documentado | [09_gatt_protocol.md](09_gatt_protocol.md), [10_authentication.md](10_authentication.md), [code_reference/20a_core_fsm_comm.md](code_reference/20a_core_fsm_comm.md) |
| `src/emergency_phase.c` / `include/emergency_phase.h` | Documentado | [12_emergency_routines.md](12_emergency_routines.md), [code_reference/20a_core_fsm_comm.md](code_reference/20a_core_fsm_comm.md) |
| `include/routine_delivery.h` | Documentado | [12_emergency_routines.md](12_emergency_routines.md), [code_reference/20a_core_fsm_comm.md](code_reference/20a_core_fsm_comm.md) |
| `src/ble_driver.c` / `include/ble_driver.h` | Documentado | [07_ble_architecture.md](07_ble_architecture.md), [08_ibeacon.md](08_ibeacon.md), [09_gatt_protocol.md](09_gatt_protocol.md), [code_reference/20b_ble_ota.md](code_reference/20b_ble_ota.md) |
| `include/ibeacon_policy.h` | Documentado | [08_ibeacon.md](08_ibeacon.md), [code_reference/20b_ble_ota.md](code_reference/20b_ble_ota.md) |
| `src/ota_access.c` / `include/ota_access.h` | Documentado | [16_ota_mcuboot.md](16_ota_mcuboot.md), [code_reference/20b_ble_ota.md](code_reference/20b_ble_ota.md) |
| `src/test_image_guard.c` / `include/test_image_guard.h` | Documentado | [04_boot_initialization.md](04_boot_initialization.md), [16_ota_mcuboot.md](16_ota_mcuboot.md), [code_reference/20b_ble_ota.md](code_reference/20b_ble_ota.md) |
| `src/diagnostics.c` / `include/diagnostics.h` | Documentado | [09_gatt_protocol.md](09_gatt_protocol.md), [18_error_handling.md](18_error_handling.md), [code_reference/20b_ble_ota.md](code_reference/20b_ble_ota.md) |
| `src/button.c` / `include/button.h` | Documentado | [11_button.md](11_button.md), [19_timers_parameters.md](19_timers_parameters.md), [code_reference/20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md) |
| `src/haptics.c` / `include/haptics.h` | Documentado | [13_haptic_system.md](13_haptic_system.md), [code_reference/20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md) |
| `src/haptics_test_indicator.c` / `include/haptics_test_indicator.h` | Documentado | [13_haptic_system.md](13_haptic_system.md), [code_reference/20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md) |
| `src/battery.c` / `include/battery.h` | Documentado | [14_battery_power.md](14_battery_power.md), [19_timers_parameters.md](19_timers_parameters.md), [code_reference/20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md) |
| `src/flash_memory.c` / `include/flash_memory.h` | Documentado | [15_flash_persistence.md](15_flash_persistence.md), [code_reference/20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md) |
| `src/wdt_guard.c` / `include/wdt_guard.h` | Documentado | [04_boot_initialization.md](04_boot_initialization.md), [06_concurrency.md](06_concurrency.md), [18_error_handling.md](18_error_handling.md), [code_reference/20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md) |
| `src/fatal_recovery.c` | Documentado | [04_boot_initialization.md](04_boot_initialization.md), [18_error_handling.md](18_error_handling.md), [code_reference/20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md) |

### 1.2 Hardware, Devicetree, Kconfig, Sysbuild y Construcción

| Archivo | Estado | Documentos y observaciones |
|---|---|---|
| `boards/joya/joya_nrf52/joya_nrf52_nrf52832.dts` | Documentado | [02_hardware_devicetree.md](02_hardware_devicetree.md), [14_battery_power.md](14_battery_power.md), [15_flash_persistence.md](15_flash_persistence.md) |
| `boards/joya/joya_nrf52/joya_nrf52-pinctrl.dtsi` | Documentado | [02_hardware_devicetree.md](02_hardware_devicetree.md), [13_haptic_system.md](13_haptic_system.md) |
| `boards/joya/joya_nrf52/joya_nrf52_nrf52832_defconfig` | Documentado | [02_hardware_devicetree.md](02_hardware_devicetree.md), [03_firmware_configuration.md](03_firmware_configuration.md) |
| `boards/joya/joya_nrf52/Kconfig.joya_nrf52`, `board.yml`, `board.cmake` | Documentado | [01_system_architecture.md](01_system_architecture.md), [02_hardware_devicetree.md](02_hardware_devicetree.md), [03_firmware_configuration.md](03_firmware_configuration.md) |
| `nrf52dk_nrf52832.overlay`, `nrf52dk_battery_adc.overlay` | Documentado | [02_hardware_devicetree.md](02_hardware_devicetree.md), [19_timers_parameters.md](19_timers_parameters.md), [23_known_limitations.md](23_known_limitations.md) |
| `prj.conf`, `Kconfig`, `VERSION`, `CMakeLists.txt` | Documentado | [01_system_architecture.md](01_system_architecture.md), [03_firmware_configuration.md](03_firmware_configuration.md), [19_timers_parameters.md](19_timers_parameters.md) |
| `sysbuild.conf`, `sysbuild/CMakeLists.txt`, `sysbuild/mcuboot.conf` | Documentado | [03_firmware_configuration.md](03_firmware_configuration.md), [16_ota_mcuboot.md](16_ota_mcuboot.md) |
| `compile.sh`, `compile_test.sh`, `mergear.sh`, `mergear_test.sh` | Mencionado en alcance / excluido como receta | Citados únicamente para identificar flags efectivos de `sysbuild` y overlays en [01_system_architecture.md](01_system_architecture.md), [02_hardware_devicetree.md](02_hardware_devicetree.md) y [16_ota_mcuboot.md](16_ota_mcuboot.md); su procedimiento operativo queda fuera de alcance según las reglas del manual. |
| `.dockerignore`, `.vscode/c_cpp_properties.json`, `.vscode/settings.json` | Excluido explícitamente | Configuración local de IDE/contenedor Docker sin efecto sobre el binario ni el comportamiento del firmware. |

### 1.3 Documentación previa, pruebas unitarias y herramientas auxiliares

| Archivo | Estado | Documentos y observaciones |
|---|---|---|
| `docs/ROUTINE_PROTOCOL.md`, `docs/diagnostico/DIAGNOSTICS.md`, `docs/en_curso/IBEACON.md`, `docs/en_curso/RECOVERY_VALIDATION.md` | Documentado y contrastado | [04_boot_initialization.md](04_boot_initialization.md), [08_ibeacon.md](08_ibeacon.md), [09_gatt_protocol.md](09_gatt_protocol.md), [12_emergency_routines.md](12_emergency_routines.md), [18_error_handling.md](18_error_handling.md) |
| `docs/auditorias/Avances.md`, `docs/auditorias/pruebas.md` | Documentado y contrastado | [04_boot_initialization.md](04_boot_initialization.md), [18_error_handling.md](18_error_handling.md), [23_known_limitations.md](23_known_limitations.md) |
| `docs/auditorias/AUDITORIA_FIRMWARE_JOYA.pdf` | Consultado como referencia histórica (`v2.2.4`) | Contrastado contra los cambios posteriores de `v2.3.1`, `v2.3.2`, `c1128e5` y `v2.4.0` (`5eedca4`) en [23_known_limitations.md](23_known_limitations.md) para no reportar como vigentes defectos ya corregidos ni omitir los persistentes. |
| `tests/test_emergency_phase.c`, `tests/test_routine_delivery.c`, `tests/test_routine_commands.c`, `tests/test_pending_storage.c` (+ `tests/run_*.sh`) | Documentado en lógica de dominio | Referenciados como especificación verificable de invariantes de `emergency_phase`, `routine_delivery`, opcodes de rutina y `flash_memory` en [12_emergency_routines.md](12_emergency_routines.md), [15_flash_persistence.md](15_flash_persistence.md) y [code_reference/20c_peripherals_storage_wdt.md](code_reference/20c_peripherals_storage_wdt.md). |
| `ota/bridge_ota/bridge_ota.ino`, `tools/ota/joya_console.py`, `ota/battery_simulation/battery_simulation.ino` | Documentado como referencia de protocolo | Analizados en [09_gatt_protocol.md](09_gatt_protocol.md), [13_haptic_system.md](13_haptic_system.md), [14_battery_power.md](14_battery_power.md) y [16_ota_mcuboot.md](16_ota_mcuboot.md) para validar el intercambio SMP/CBOR, los comandos `0x41..0x46`/`0x70..0x73` en `joya_console.py` y el simulador de divisor de batería. |
| `otros/test/ota_ble.py`, `otros/test/python/*`, `otros/docs/*` *(untracked)* | Contrastado / señalado | Referenciados para documentar inconsistencias históricas (`MANUAL_FIRMWARE.md` desactualizado, `ota_ble.py` truncado en origen). |

---

## 2. Matriz de Cobertura por Dominio Funcional

| Dominio técnico | Cobertura alcanzada | Capítulos de respaldo |
|---|---|---|
| **Arquitectura y módulos (15 `.c` + 16 `.h`)** | 100 % | [01_system_architecture.md](01_system_architecture.md), [20_code_reference.md](20_code_reference.md), [20a](code_reference/20a_core_fsm_comm.md), [20b](code_reference/20b_ble_ota.md), [20c](code_reference/20c_peripherals_storage_wdt.md) |
| **Hardware, Devicetree, pines, buses y particiones** | 100 % (con lagunas de esquemático explícitas) | [02_hardware_devicetree.md](02_hardware_devicetree.md), [13_haptic_system.md](13_haptic_system.md), [14_battery_power.md](14_battery_power.md) |
| **Configuración Kconfig, `prj.conf` y `sysbuild`/`MCUboot`** | 100 % (contrastado con `.config` de `build_joya`) | [03_firmware_configuration.md](03_firmware_configuration.md), [16_ota_mcuboot.md](16_ota_mcuboot.md) |
| **Arranque, inicialización, `WDT0` y recuperación fatal** | 100 % | [04_boot_initialization.md](04_boot_initialization.md), [18_error_handling.md](18_error_handling.md) |
| **Máquina de estados (`app_state_t`, subestados y 33 eventos)** | 100 % | [05_state_machine.md](05_state_machine.md), [12_emergency_routines.md](12_emergency_routines.md) |
| **Concurrencia (hilos, `sysworkq`, `event_queue`, 4 mutexes, spinlock)** | 100 % | [06_concurrency.md](06_concurrency.md), [22_resources_performance.md](22_resources_performance.md) |
| **BLE, iBeacon (`...6001`), protocolo GATT (`5000..5300`) y Auth** | 100 % | [07_ble_architecture.md](07_ble_architecture.md), [08_ibeacon.md](08_ibeacon.md), [09_gatt_protocol.md](09_gatt_protocol.md), [10_authentication.md](10_authentication.md) |
| **Botón, emergencias, rutinas, háptica (`DRV2605`) y batería (`SAADC`)** | 100 % | [11_button.md](11_button.md), [12_emergency_routines.md](12_emergency_routines.md), [13_haptic_system.md](13_haptic_system.md), [14_battery_power.md](14_battery_power.md) |
| **Persistencia Flash/NVS (4 claves activas `joya/*` + legacy, GC y desgaste)** | 100 % | [15_flash_persistence.md](15_flash_persistence.md) |
| **OTA (`MCUboot`, `MCUmgr/SMP`, `CBOR`, `test_image_guard`)** | 100 % | [16_ota_mcuboot.md](16_ota_mcuboot.md) |
| **Seguridad, privacidad, errores (`0xA0`/`0xA1`/`0xE1..0xE5`), timers y casos de uso** | 100 % | [17_security_privacy.md](17_security_privacy.md), [18_error_handling.md](18_error_handling.md), [19_timers_parameters.md](19_timers_parameters.md), [21_use_cases.md](21_use_cases.md) |
| **Recursos, riesgos/deuda técnica y glosario** | 100 % | [22_resources_performance.md](22_resources_performance.md), [23_known_limitations.md](23_known_limitations.md), [24_glossary.md](24_glossary.md) |

---

## 3. Dependencias Externas Consultadas y Versiones

| Dependencia | Versión / Identificación | Evidencia en repositorio / artefactos | Aspectos documentados |
|---|---|---|---|
| **Zephyr RTOS** | `4.2.0` (`0x40200`) | `build_joya/app/zephyr/include/generated/zephyr/version.h`, `otros/docker/Dockerfile` | Kernel preemptivo/cooperativo, `Settings`/`NVS`, `BT_LL_SW_SPLIT`, `PM_DEVICE`, `ADC`/`I2C`/`GPIO`/`WDT` drivers. |
| **MCUboot** | Módulo Zephyr 4.2 (`sysbuild`) | `build_joya/zephyr_modules.txt`, `build_joya/mcuboot/zephyr/.config` | Arranque dual-slot, `SWAP_USING_MOVE`, firma `RSA-2048` + `SHA-256` vía `mbedTLS`, alimentación de `WDT0`. |
| **MCUmgr / SMP / zcbor** | Integrado en Zephyr `4.2.0` | `prj.conf`, `build_joya/app/zephyr/.config` | Transporte BLE SMP (`8d53dc1d-...`) sin reensamblado de entrada, grupos `OS` e `IMG`, `stream_flash`, hooks `DFU_*`. |
| **TI DRV2605** | Controlador háptico I²C (`0x5A`/`0x5B`) | [include/haptics.h](../../firmware/include/haptics.h), [src/haptics.c](../../firmware/src/haptics.c) | Modos `INTERNAL_TRIGGER`, `RTP`, `DIAGNOSTIC (0x06)`, `STANDBY`, registros `0x00..0x1D`, `RTP = 127` sobre `OD_CLAMP = 0x72` (`2,5 V`). |
| **Nexperia NBM5100A** *(histórico/residual)* | Esclavo I²C `0x2E` | [src/haptics.c](../../firmware/src/haptics.c) + historial Git `0a410b9` | Función huérfana `nbm_bypass_init()` (no invocada en `v2.4.0`; driver completo `nbm5100.c` eliminado antes de `v2.x`). |

---

## 4. Verificación de Integridad y Puntos Pendientes de Confirmación Experimental

1. **Integridad documental verificada**: Se comprobó automáticamente sobre los 29 archivos Markdown de `docs/tecnico/` que todos los bloques de código y diagramas Mermaid están balanceados, que los enlaces internos y hacia archivos del repositorio resuelven sin roturas respecto de la versión `v2.4.0` (`5eedca4`), y que no se expone ninguna clave privada ni secreto.
2. **Información externa no disponible en el repositorio**:
   - Esquemático eléctrico de la PCB `joya_nrf52` (tipo de conmutación de `P0.07` hacia `DRV2605` `EN` vs. `VDD`, presencia física de `NBM5100A`, pull-ups externos en `I2C0`, capacitor de filtro en `AIN7`, presencia de inductores LC en pin `DCC` para DC/DC y cristal `LFXO` de `32,768 kHz`).
   - Mediciones reales de consumo con perfilador de corriente (PPK2 / Otii) y pruebas de campo de alcance/calibración del byte `Measured Power (0xC8)` del iBeacon con potencia TX `+4 dBm`.
   - Comportamiento en producción de la aplicación móvil iOS/Android frente a reconexión automática en segundo plano con iBeacon, negociación del timeout de supervisión de `12 s` y caché GATT tras `Service Changed` en `0x70`.
3. **Validaciones experimentales pendientes**: Las detalladas en [docs/en_curso/RECOVERY_VALIDATION.md](../en_curso/RECOVERY_VALIDATION.md), [docs/auditorias/Avances.md](../../docs/auditorias/Avances.md) y [23_known_limitations.md](23_known_limitations.md) (medición de pico de stack bajo carga OTA+NVS, downgrade voluntario hacia versiones sin `WDT0`, tiempo real de rebote mecánico del pulsador y caracterización energética).
