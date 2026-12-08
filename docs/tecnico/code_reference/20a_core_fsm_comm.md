# 20a. Referencia Exhaustiva de Código: Núcleo, FSM y Lógica de Dominio

> **Alcance y corte documental**: Este volumen desarrolla la referencia de ingeniería línea por línea y función por función de los nueve artefactos que conforman el núcleo de arranque, la máquina de estados finitos (`FSM`), la pasarela de protocolo GATT↔FSM y las políticas puras de dominio del firmware de Joya en la versión actual **`v2.4.0`** (commit `5eedca4`):
> 1. [`include/main.h`](../../../firmware/include/main.h) y [`src/main.c`](../../../firmware/src/main.c)
> 2. [`include/app_state.h`](../../../firmware/include/app_state.h) y [`src/app_state.c`](../../../firmware/src/app_state.c)
> 3. [`include/app_comm.h`](../../../firmware/include/app_comm.h) y [`src/app_comm.c`](../../../firmware/src/app_comm.c)
> 4. [`include/emergency_phase.h`](../../../firmware/include/emergency_phase.h) y [`src/emergency_phase.c`](../../../firmware/src/emergency_phase.c)
> 5. [`include/routine_delivery.h`](../../../firmware/include/routine_delivery.h)
>
> Véase el índice maestro e inventarios globales en [`../20_code_reference.md`](../20_code_reference.md), y los volúmenes hermanos [`20b_ble_ota.md`](20b_ble_ota.md) y [`20c_peripherals_storage_wdt.md`](20c_peripherals_storage_wdt.md).

---

## 20a.1. Módulo de Arranque: `include/main.h` y `src/main.c`

### 20a.1.1. Análisis de `include/main.h` (0 líneas, 0 bytes)

| Dimensión (22 puntos) | Especificación verificada |
|---|---|
| **1. Responsabilidad** | Ninguna. Archivo completamente vacío (`0 bytes`) conservado en [`include/main.h`](../../../firmware/include/main.h). |
| **2. Dependencias** | Ninguna directiva `#include` entrante ni saliente en todo el repositorio (ni siquiera [`src/main.c`](../../../firmware/src/main.c) lo incluye). |
| **3–21. Símbolos, ejecución y recursos** | `0` macros, `0` tipos, `0` funciones, `0` variables, `0 B` Flash/RAM, sin efecto alguno en compilación ni ejecución. |
| **22. Clasificación epistemológica** | **(d) Artefacto residual histórico** de la plantilla inicial del proyecto. No afecta la compilación por no estar referenciado. |

---

### 20a.1.2. Ficha integral de módulo: `src/main.c` (líneas 1–89)

| Dimensión (22 puntos) | Especificación verificada en [`src/main.c`](../../../firmware/src/main.c) |
|---|---|
| **1. Responsabilidad** | Secuenciador determinista de inicialización de subsistemas de aplicación tras `SYS_INIT` de Zephyr, bifurcación de políticas de arranque según el estado de confirmación MCUboot (`boot_is_img_confirmed()`), registro del vector de autodiagnóstico inicial (`0xA0 MM`) y habilitación final del supervisor de watchdog (`wdt_guard_main_ready()`). |
| **2. Dependencias** | Cabeceras Zephyr: `<zephyr/kernel.h>`, `<zephyr/dfu/mcuboot.h>`, `<zephyr/sys/reboot.h>` (líneas 1–3). Cabeceras Joya: [`include/button.h`](../../../firmware/include/button.h), [`include/app_state.h`](../../../firmware/include/app_state.h) (que arrastra transitivamente `ble_driver.h`, `app_comm.h`, `flash_memory.h`, `haptics.h`), [`include/battery.h`](../../../firmware/include/battery.h), [`include/test_image_guard.h`](../../../firmware/include/test_image_guard.h), [`include/diagnostics.h`](../../../firmware/include/diagnostics.h), [`include/wdt_guard.h`](../../../firmware/include/wdt_guard.h) (líneas 4–9). |
| **3. API pública** | `int main(void)` (líneas 11–89), punto de entrada estándar invocado por `bg_thread_main()` del kernel Zephyr. |
| **4. Funciones internas** | Ninguna función `static`. |
| **5–7. Parámetros, retorno y errores** | `void` → `int` (nunca retorna: todas las rutas terminan en `k_sleep(K_FOREVER)` o `sys_reboot(SYS_REBOOT_COLD)`). |
| **8. Precondiciones** | MCUboot ya validó RSA-2048/SHA-256 de `slot0_partition` y cedió control; los niveles `EARLY`, `PRE_KERNEL_1`, `PRE_KERNEL_2`, `POST_KERNEL` y `APPLICATION` de Zephyr completaron `SYS_INIT` (incluyendo drivers `gpio0`, `i2c0`, `adc`, `flash`, `wdt0` y el auto-registro inicial de `smp_bt` por MCUmgr); `fsm_thread_id` (prioridad `5`) ya fue creado por `K_THREAD_DEFINE`, pero permanece en cola `ready` detrás de `main` (prioridad `0`) hasta el primer bloqueo de `main`. |
| **9. Postcondiciones** | En arranque normal exitoso: `WDT0` armado (`30 s`) y supervisado cada `10 s` con `main_ready = 1`; `Settings`/`NVS` cargado en RAM; pila BLE + `ibeacon_adv` creados con SMP cerrado; `P0.13` con IRQ en ambos flancos; `DRV2605` configurado para ERM `2,5 V` y puesto en `STANDBY` con `TWIM0` suspendido; `battery_monitor_work` programado en `sysworkq`; `init_bits == 0x1F` (`A0 1F`) y `init_complete == 1`; hilo `main` suspendido indefinidamente en `k_sleep(K_FOREVER)`. En arranque `Test` (`ota_test_boot == true`): además el dispositivo queda en `STATE_BONDED_DISCONNECTED` publicitando su nombre persistido + iBeacon si recuperó una emergencia vinculada (`is_in_emergency() && !is_app_id_empty()`), o en `STATE_SETUP_MODE` publicitando `"Joya Setup"` en caso contrario, con ventana crítica de `5 min` y `confirmation_deadline_work` corriendo a `5 min`. |
| **10. Efectos secundarios** | Configura periféricos `WDT0`, `NVMC`/`NVS`, `RADIO`, `GPIOTE`, `TWIM0` y `SAADC`; puede provocar un reset frío inmediato (`NVIC_SystemReset` vía `sys_reboot(SYS_REBOOT_COLD)`) si falla un subsistema crítico para OTA en modo `Test` o si falla BLE sin watchdog activo. |
| **11–12. Estado interno y variables** | Sin variables globales ni estáticas propias; solo automáticas en pila de `main`: `bool watchdog_active` (L12), `bool ota_test_boot` (L13), `int ret` (L15). |
| **13. Contexto de ejecución** | Hilo `main` del kernel Zephyr: prioridad preemptiva `0` (`CONFIG_MAIN_THREAD_PRIORITY=0`), pila `4096 B` (`CONFIG_MAIN_STACK_SIZE=4096` en [`prj.conf:37`](../../../firmware/prj.conf#L37)). Es más prioritario que `fsm_thread_id` (`prio = 5`) y `mcumgr_wq` (`prio = 3`), pero menos prioritario que los hilos cooperativos `sysworkq` (`prio = -1`), `BT_HCI_TX` (`-8`) y `BT_RX` (`-9`). |
| **14. Interacciones con otros módulos** | Invoca secuencialmente: `wdt_guard_init()` → `boot_is_img_confirmed()` → `storage_init()` → `diagnostics_record_init()` → (`test_image_guard_init` / `button_init` / `ble_driver_init` / `app_start_test_setup` / `test_image_guard_start`) → `haptics_init()` → `battery_init()` → `battery_monitor_start()` → `diagnostics_finish_init()` → `wdt_guard_main_ready()`. |
| **15. Recursos utilizados** | Consume temporalmente ~300–600 B del stack de `4096 B` de `main` durante `settings_load()` y `bt_enable(NULL)`. Tras la línea 88 (`k_sleep(K_FOREVER)`), los `4096 B` de pila de `main` quedan ociosos en SRAM durante el resto de la vida útil del encendido (véase [`../22_resources_performance.md`](../22_resources_performance.md)). |
| **16. Concurrencia** | Cuando `main` se bloquea por primera vez (en I/O de Flash o en `bt_enable`), `fsm_thread_id` toma la CPU, ejecuta `k_work_init_delayable` sobre sus 5 works y se duerme en `k_msgq_get(K_FOREVER)`. En modo `Test`, `app_start_test_setup()` sincroniza `main` con `fsm_thread_id` mediante `test_setup_sem` (timeout `10 s`). |
| **17. Consideraciones temporales** | Toda la secuencia entre `wdt_guard_init()` (L12) y `wdt_guard_main_ready()` (L82) **debe completarse en menos de `30.000 ms`**, porque `guard_work` no alimenta `WDT0` mientras `main_ready == 0`. El arranque nominal insume `< 50 ms` (incluyendo los `10 ms` de `k_msleep(10)` en `haptics_init()`). La publicidad automática en arranque confirmado **no** se inicia en `main()`, sino ~60 s después tras completarse las 6 muestras de `battery_monitor_work` (véase Sección 20a.2). |
| **18–19. Acceso a HW y Flash** | Indirecto: `boot_is_img_confirmed()` lee el tráiler `image_ok` de `slot0_partition` en Flash; `storage_init()` lee/compacta `storage_partition`; `wdt_guard_init()` escribe registros `NRF_WDT`; `haptics_init()` conmuta `P0.07` e `i2c0`; `battery_init()` ejecuta una conversión inicial `SAADC`. |
| **20–21. Eventos y BLE** | En arranque `Test` encola `EV_BOOT_TEST_SETUP_REQUEST` e inicia publicidad `"Joya Setup"`. En arranque confirmado solo inicializa el stack BLE sin publicitar aún. |
| **22. Clasificación epistemológica** | **(a)** Implementado activo en líneas 11–66 y 76–89. **(d)** Bloque comentado en líneas 68–74 (`haptics_play(HAPTICS_PATTERN_ACK_CONNECTION)`): prueba de arranque desactivada; nótese además que en la línea 72 `haptics_allowed` aún vale `0` (recién se habilita en `battery_init()` línea 69), por lo que si se descomentara en esa posición sería rechazada con `-EACCES`. |

#### Diagrama de flujo exacto de `main()` (`src/main.c:11-89`)

```mermaid
flowchart TD
    START["main() inicio (prio 0, stack 4096 B)"] --> WDT["watchdog_active = wdt_guard_init() (L12)"]
    WDT --> IMG["ota_test_boot = !boot_is_img_confirmed() (L13)"]
    IMG --> STG["ret = storage_init(); diagnostics_record_init(DIAG_INIT_SETTINGS, ret) (L16-17)"]
    STG --> BR{"¿ota_test_boot == true? (L22)"}

    BR -->|"Sí (Imagen MCUboot Test)"| T1["test_image_guard_init() (L24)"]
    T1 --> T2["ret = button_init(); record(DIAG_INIT_BUTTON) (L25-26)"]
    T2 --> T2C{"¿ret != 0?"}
    T2C -->|"Sí"| REB["sys_reboot(SYS_REBOOT_COLD) -> Rollback MCUboot"]
    T2C -->|"No"| T3["ret = ble_driver_init(); record(DIAG_INIT_BLE) (L30-31)"]
    T3 --> T3C{"¿ret != 0?"}
    T3C -->|"Sí"| REB
    T3C -->|"No"| T4["ret = app_start_test_setup() (L35)"]
    T4 --> T4C{"¿ret != 0?"}
    T4C -->|"Sí"| REB
    T4C -->|"No"| T5["test_image_guard_start() [deadline 5 min] (L39)"]

    BR -->|"No (Imagen Confirmada)"| C1["ret = ble_driver_init(); record(DIAG_INIT_BLE) (L41-42)"]
    C1 --> C1C{"¿ret != 0? (L43)"}
    C1C -->|"Sí y !watchdog_active"| C1S["k_sleep(30 s) -> sys_reboot(SYS_REBOOT_COLD) (L47-50)"]
    C1C -->|"Sí y watchdog_active"| C1W["k_sleep(K_FOREVER) -> Reset hardware WDT0 en ~30 s (L51)"]
    C1C -->|"No"| C2["ret = button_init(); record(DIAG_INIT_BUTTON) [fallo no fatal] (L53-57)"]

    T5 --> HAP["ret = haptics_init(); record(DIAG_INIT_HAPTIC) [fallo no fatal] (L61-66)"]
    C2 --> HAP
    HAP --> BAT["ret = battery_init(); si ret==0 -> ret = battery_monitor_start() (L76-79)"]
    BAT --> END["record(DIAG_INIT_BATTERY, ret); diagnostics_finish_init(); wdt_guard_main_ready() (L80-82)"]
    END --> SLEEP["k_sleep(K_FOREVER) (L88)"]
```

> **Inconsistencia menor observada en `src/main.c` (documentada sin alterar código)**: En la línea 63 se evalúa `if (ret < 0)` tras `haptics_init()`, mientras que en el resto del archivo (`storage_init`, `button_init`, `ble_driver_init`) se evalúa `if (ret != 0)`. Funcionalmente es inocuo porque `haptics_init()` solo devuelve `0` o códigos negativos (`-ENODEV`, `-EIO`, etc.) y el cuerpo del `if` solo contiene comentarios.

---

## 20a.2. Máquina de Estados Finitos (FSM) y Cola de Eventos: `include/app_state.h` y `src/app_state.c`

### 20a.2.1. Ficha integral de módulo (`include/app_state.h` L1–110 + `src/app_state.c` L1–1179)

| Dimensión (22 puntos) | Especificación verificada |
|---|---|
| **1. Responsabilidad** | Actuar como **cerebro coordinador único (actor serializado)** de todo el producto: recibir eventos asíncronos desde periféricos, temporizadores, BLE y MCUmgr en una cola FIFO acotada (`event_queue`), gobernar el ciclo de vida de emparejamiento/reconexión/autenticación BLE (incluyendo `APP_ID` anticipado con `auth_ack_pending`), coordinar la sub-máquina ortogonal de emergencias con backoff exponencial acotado, persistir/entregar eventos de rutina confirmados con `0x46` (`routine_delivery_t`), ejecutar diagnósticos bajo demanda (`0x72` háptico y `0x73` batería), aplicar la política energética de batería (`3500`/`3400 mV`, `critical_idle` y ventana de rescate de 5 min), proteger transferencias OTA activas y ejecutar gestos críticos de doble barrera (suspensión `5 s` y factory reset `15 s`). |
| **2. Dependencias** | [`include/app_state.h`](../../../firmware/include/app_state.h) incluye `"ble_driver.h"`, `"app_comm.h"`, `"flash_memory.h"`, `"haptics.h"`, `<stdbool.h>`, `<stdint.h>`, `<zephyr/kernel.h>`. [`src/app_state.c`](../../../firmware/src/app_state.c) añade `"battery.h"`, `"ota_access.h"`, `"diagnostics.h"`, `"routine_delivery.h"`, `"wdt_guard.h"`, `<errno.h>`, `<zephyr/dfu/mcuboot.h>` y `<zephyr/sys/reboot.h>`. |
| **3. API pública** | 7 funciones declaradas en `app_state.h`: `process_event`, `fsm_thread_loop`, `add_event`, `add_event_for_conn`, `app_state_pending_events`, `get_current_state`, `app_start_test_setup`. Además `src/app_state.c` exporta accidentalmente sin `static` `increment_emergency_retry_index` y `reset_emergency_retry_index`, y expone el objeto `event_queue` (declarado `extern` en [`include/button.h:10`](../../../firmware/include/button.h#L10)). |
| **4. Funciones internas** | 25 funciones `static` divididas en notificadores/callbacks (`haptic_diagnostic_complete`, `notify_current_battery_level`, `suspend_pattern_finished`, `factory_pattern_finished`), transiciones y publicidad (`emergency_stop_alerts`, `factory_reset_and_reboot`, `enter_unpaired_idle`, `enter_critical_idle`, `sync_ibeacon_mode`, `start_advertising_with_ibeacon`, `start_setup_from_idle`, `start_critical_window`, `schedule_advertising_restart`), alertas/rutinas (`emergency_schedule_next_retry`, `emergency_restart_alerts`, `play_routine_haptic`, `schedule_auth_delivery_retry`, `send_pending_routine_event`, `send_pending_after_auth`, `handle_routine_button`) y 5 manejadores `k_work` (`auth_delivery_retry_work_handler`, `emergency_retry_work_handler`, `connection_timeout_work_handler`, `advertising_restart_work_handler`, `critical_window_work_handler`). |
| **5–7. Tipos, retornos y errores** | `app_state_t` (8 estados), `event_type_t` (33 eventos), `app_event_t` (`24 B`). Retornos estándar Zephyr: `0` éxito, `-ENOMSG` cuando `event_queue` está llena (`k_msgq_put` con `K_NO_WAIT`), `-EAGAIN` si expira `k_sem_take` en `app_start_test_setup()`, `-EBUSY` / `-EIO` en `test_setup_result`. |
| **8–9. Precondiciones y postcondiciones** | `event_queue` y `fsm_thread_id` son inicializados estáticamente por el kernel antes de `main()`. Todo cambio en `current_state` y banderas internas ocurre exclusivamente dentro de `fsm_thread_id`, garantizando transiciones atómicas respecto de otros eventos de la cola. |
| **10–12. Estado y variables** | 1 constante en `.rodata` (`EMERGENCY_RETRY_MS[5] = {1000, 2000, 5000, 10000, 30000}`), 3 objetos kernel globales (`test_setup_sem`, `event_queue`, `fsm_thread_id`), 1 global escalar (`current_retry_index`) y 24 variables `static` detalladas en la Tabla 20a.2.2. |
| **13. Contexto de ejecución** | Productores `add_event*`: cualquier hilo o ISR (`K_NO_WAIT`). Consumidor `fsm_thread_loop` / `process_event`: exclusivamente `fsm_thread_id` (prioridad preemptiva `5`, stack `4098 B` ajustado a `4104 B`). Handlers de `k_work_delayable`: `sysworkq` (prioridad cooperativa `-1`, stack `4096 B`), que delegan inmediatamente a `event_queue`. |
| **14–15. Interacciones y recursos** | Orquesta todos los módulos excepto `button.c` (que solo empuja hacia `event_queue`). Memoria estática clave: `480 B` de buffer `event_queue` (`20 × 24 B`) + estructura `k_msgq`, `4104 B` de pila de `fsm_thread_id`, 5 estructuras `k_work_delayable`, 1 `k_sem`. |
| **16. Concurrencia** | Modelo **Actor MPSC (Multiple-Producer, Single-Consumer)**: múltiples productores concurrentes insertan `app_event_t` por valor en `event_queue` (protegida por spinlock interno de Zephyr); `add_event_for_conn()` adquiere `bt_conn_ref(conn)` antes de encolar y `fsm_thread_loop()` ejecuta `bt_conn_unref(entry.conn)` al terminar `process_event(&entry)` (o `add_event_for_conn` revierte el `ref` si la cola está llena), impidiendo *use-after-free* sobre `struct bt_conn`. `current_state` es `volatile` para lecturas sin lock desde `get_current_state()`. |
| **17. Consideraciones temporales** | Cada llamada a `process_event()` debe finalizar en `<< 15.000 ms` (`FSM_STALL_MS` de `wdt_guard`). Las operaciones más lentas dentro de `process_event()` son borrados/compactaciones puntuales de NVS (~20–100 ms) y `drv2605_wake()` (`k_msleep(10)` + transacciones I2C ~1 ms). Temporizadores propios: `90 s` (`connection_timeout_work`), `1/2/5/10/30 s` (`emergency_retry_work`), `200 ms` / `5000 ms` (`auth_delivery_retry_work`), `10 ms` inicial + `5 s` × 2 reintentos (`advertising_restart_work`), `5 min` (`critical_window_work`). |
| **18–21. HW, Flash, Eventos y BLE** | Lee indirectamente el tráiler MCUboot (`boot_is_img_confirmed()`), solicita lecturas SAADC bajo demanda (`0x73`) y diagnósticos I2C `DRV2605` (`0x72`), y reinicia la CPU (`sys_reboot`); persiste `APP_ID`, fase de emergencia, evento de rutina pendiente (`joya/routine_event`) y borrado de fábrica vía `flash_memory.c`; consume los 33 `event_type_t`; gobierna publicidad, autenticación de conexión, apertura/cierre OTA y notificaciones de comandos/batería/diagnóstico. |
| **22. Clasificación epistemológica** | **(a)** Implementado activo en su totalidad salvo: **(d)** `STATE_SETUP_WAITING_NEW_IDENTIFIER` y `STATE_EMERGENCY` (estados residuales nunca asignados), `EV_BATTERY_RECHECK_DONE` (descartado con `return` vacío en L536–538), y comentario histórico sobre `reset_emergency_retry_index` en L98–100. |

### 20a.2.2. Variables globales y estáticas de `src/app_state.c`

| Símbolo (Línea) | Tipo e inicializador | Propósito exacto e invariantes de estado |
|---|---|---|
| `EMERGENCY_RETRY_MS` (L12) | `const uint32_t[5] = {1000, 2000, 5000, 10000, 30000}` | Escala de reintentos de `COMMAND_EMERGENCY` (`0x04`). Al llegar al índice `4` (`30 s`), permanece clavado en `30 s` indefinidamente hasta recibir `0x41`/`0x42`, desconectar o suspender. |
| `current_retry_index` (L14) | `uint8_t = 0` | Índice actual `[0..4]` en `EMERGENCY_RETRY_MS`. Nota: carece de `static`, pero solo se accede en `fsm_thread_id`. |
| `connection_timeout_work` (L16) | `static struct k_work_delayable` | Ventana de `90 s` (`BLE_SETUP_TIMEOUT_MS`) en `STATE_SETUP_MODE` cuando `critical_window_open == false`. |
| `emergency_retry_work` (L17) | `static struct k_work_delayable` | Temporizador de retransmisión de `0x04` mientras `emergency_alerts_active && current_state == STATE_AUTHENTICATED`. |
| `auth_delivery_retry_work` (L18) | `static struct k_work_delayable` | Temporizador dual: reintento rápido cada `200 ms` mientras `auth_ack_pending == true`, y repetición cada `5000 ms` (`ROUTINE_REPEAT_INTERVAL_MS`) mientras `routine.pending == true` aguarda `0x46`. |
| `advertising_restart_work` (L19) | `static struct k_work_delayable` | Reintento diferido de publicidad (`10 ms` tras desconexión para dejar liberar referencias del stack BLE, luego hasta 2 reintentos adicionales a `5 s` si HCI devuelve `-ENOMEM`/`-EBUSY`/`-EAGAIN`). |
| `critical_window_work` (L20) | `static struct k_work_delayable` | Ventana de gracia de `5 min` (`CRITICAL_WINDOW_MS`) que impide caer en `critical_idle` durante arranque de imagen `Test` o tras rescate manual por 2 clics o emergencia en batería nivel 2. |
| `advertising_attempts` (L22) | `static uint8_t` (`0`) | Contador `[0..3]` de ejecuciones de `EV_BLE_RESTART_ADVERTISING` por ráfaga. |
| `test_setup_sem` (L23) | `K_SEM_DEFINE(..., 0, 1)` | Barrera binaria entre `app_start_test_setup()` (hilo `main`) y `EV_BOOT_TEST_SETUP_REQUEST` (`fsm_thread_id`). |
| `test_setup_result` (L24) | `static int` (`0`) | Resultado de `start_advertising_with_ibeacon(...)` y armado de `critical_window_work` devuelto a `main()`. |
| `current_state` (L27) | `static volatile app_state_t = STATE_UNPAIRED` | Estado primario actual de conectividad/autenticación (`STATE_UNPAIRED`, `STATE_SETUP_MODE`, `STATE_WAITING_NOTIFICATION_ENABLE`, `STATE_SETUP_WAITING_IDENTIFIER`, `STATE_BONDED_DISCONNECTED`, `STATE_AUTHENTICATED`). |
| `event_queue` (L29) | `K_MSGQ_DEFINE(..., 24, 20, 4)` | Cola FIFO de 20 mensajes `app_event_t` alineados a 4 bytes (`480 B` de payload). |
| `fsm_thread_id` (L37) | `K_THREAD_DEFINE(..., 4098, ..., 5, 0, 0)` | Hilo consumidor único de la FSM (stack solicitado `4098 B`, alineado a `4104 B`, prioridad `5`). |
| `emergency_alerts_active` (L39) | `static bool = false` | `true` cuando `emergency_restart_alerts()` activó el ciclo de envíos `0x04` en la conexión actual. |
| `reboot_pending` (L41) | `static bool` (`false`) | Actúa como cerrojo terminal durante `factory_reset_and_reboot()` (se revierte a `false` solo si `storage_factory_reset()` falla en Flash). |
| `suspended_idle` (L42) | `static bool` (`false`) | `true` cuando el equipo entró en reposo profundo lógico por gesto `5 s`, por batería nivel 2 (`enter_critical_idle`) o tras fallo de Flash en factory reset; bloquea eventos ordinarios salvo `EV_BTN_2_PULSE`, **`EV_BTN_EMERGENCY`** y factory reset. |
| `critical_idle` (L43) | `static bool` (`false`) | Sub-bandera energética que indica que el reposo o bloqueo háptico provino de `battery_level == 2`. |
| `critical_window_open` (L44) | `static bool` (`false`) | `true` mientras corre la ventana de `5 min` que inhibe el apagado por `battery_level == 2` y el timeout de `90 s`. |
| `boot_battery_seen` (L45) | `static bool` (`false`) | Se pone a `true` una única vez al recibir el primer evento `EV_BATTERY_*` confirmado tras el arranque (~60 s). |
| `boot_reconnect_pending` (L46) | `static bool` (`false`) | `true` si al confirmarse la primera lectura de batería pos-arranque existe `APP_ID` y la imagen MCUboot está confirmada; dispara el paso automático a `STATE_BONDED_DISCONNECTED` + publicidad en cuanto `battery_level != 2`. |
| `auth_ack_pending` (L47) | `static bool` (`false`) | `true` cuando `APP_ID` fue validado pero `ble_send_event_for_conn(..., COMMAND_ACK)` falló (p. ej. porque llegó antes de suscribir el CCC de `TX` o por falta de buffers TX); bloquea entregas posteriores hasta despachar primero `0x05`. |
| `routine`, `routine_loaded` (L48–49) | `static routine_delivery_t`, `static bool` | Estado en RAM de entrega/confirmación del evento de rutina (`pending`, `sent_on_connection`), hidratado perezosamente una sola vez desde `storage_get_pending_routine_event()` al primer `process_event()`. |
| `critical_window_deadline_ms` (L50) | `static int64_t` (`0`) | Marca `k_uptime_get() + 300000` verificada en `EV_CRITICAL_WINDOW_TIMEOUT` contra disparos prematuros o encolados de una ventana anterior. |
| `battery_level` (L51) | `static int = -1` | Último nivel confirmado por votación 5/6 (`-1` desconocido en los primeros ~60 s, `0` normal `> 3500 mV`, `1` bajo `<= 3500 mV`, `2` crítico `<= 3400 mV`). |
| `hold_blocked` (L67) | `static bool` (`false`) | Si `EV_BTN_FACTORY_THRESHOLD` ocurrió durante una transferencia OTA activa, marca `true` para descartar también el posterior `EV_BTN_FACTORY_RESET` al soltar el botón. |
| `hold_released`, `hold_pattern_done`, `hold_action` (L68–74) | `static bool` (×2), `static enum` | Máquina de doble barrera que garantiza que ni la suspensión (`5 s`) ni el factory reset (`15 s`) corten el enlace/reinicien antes de que (1) la usuaria haya soltado el botón **y** (2) el patrón háptico completo haya concluido. |

---

### 20a.2.3. Referencia función por función de `src/app_state.c` (las 34 funciones)

#### A. Funciones públicas y con enlace externo (9 funciones)

##### 1. `app_state_pending_events` (`src/app_state.c:31-34`, `include/app_state.h:99`)
- **Firma**: `unsigned int app_state_pending_events(void)`
- **Parámetros / Retorno / Errores**: `void` → número de mensajes actualmente almacenados en `event_queue` (`0..20`) mediante `k_msgq_num_used_get(&event_queue)`. Nunca falla.
- **Pre/Postcondiciones y Efectos**: Lectura pura no destructiva sin efectos secundarios.
- **Contexto, Concurrencia y Interacciones**: Invocada cada `10 s` desde `guard_work_handler()` en `sysworkq` ([`src/wdt_guard.c:66`](../../../firmware/src/wdt_guard.c#L66)) para detectar inanición o bloqueo del hilo `fsm_thread_id`. `k_msgq_num_used_get` es atómica/segura entre hilos. Sin acceso a HW, Flash ni BLE. **Estado**: **(a)** Activa.

##### 2. `get_current_state` (`src/app_state.c:363-365`, `include/app_state.h:105`)
- **Firma**: `app_state_t get_current_state(void)`
- **Parámetros / Retorno / Errores**: `void` → copia instantánea de `current_state` (`volatile app_state_t`). Nunca falla.
- **Contexto, Concurrencia e Interacciones**: Invocada desde `BT_RX` en `on_name_write()` ([`src/ble_driver.c:279`](../../../firmware/src/ble_driver.c#L279)) para exigir `STATE_AUTHENTICATED` antes de cambiar el nombre, y desde `fsm_thread_id` / `sysworkq` en `ble_send_battery_value()` ([`src/ble_driver.c:721`](../../../firmware/src/ble_driver.c#L721)). La lectura alineada de 32 bits en Cortex-M4 (`LDR`/`LDRB`) es atómica; al no tomar mutex evita inversión de prioridad o interbloqueo con `conn_mutex`. **Estado**: **(a)** Activa.

##### 3. `app_start_test_setup` (`src/app_state.c:367-375`, `include/app_state.h:108`)
- **Firma**: `int app_start_test_setup(void)`
- **Parámetros / Retorno / Errores**: `void` → `0` si la FSM inició publicidad de prueba y armó la ventana crítica de `5 min`; negativo en fallo (`-ENOMSG` si `add_event` falla, `-EAGAIN` si `k_sem_take` vence a los `10 s`, `-EBUSY` si `current_state != STATE_UNPAIRED`, `-EIO` si falló `k_work_reschedule`, o el error HCI de `ble_start_setup_advertising(...)`).
- **Pre/Postcondiciones y Efectos**: Llamada únicamente desde `main()` (L35) cuando `!boot_is_img_confirmed()`. Encola `EV_BOOT_TEST_SETUP_REQUEST`, cede la CPU en `k_sem_take(&test_setup_sem, K_SECONDS(10))` permitiendo que `fsm_thread_id` inicialice sus 5 works y ejecute la transición (`STATE_BONDED_DISCONNECTED` si `is_in_emergency() && !is_app_id_empty()`, o `STATE_SETUP_MODE` en caso contrario), y recoge `test_setup_result`. Si falla, `main()` ejecuta `sys_reboot(SYS_REBOOT_COLD)` forzando rollback inmediato en MCUboot. **Estado**: **(a)** Activa.

##### 4. `add_event` (`src/app_state.c:378-381`, `include/app_state.h:95`)
- **Firma**: `int add_event(event_type_t event)`
- **Comportamiento completo**: Envoltorio directo `return add_event_for_conn(event, NULL, NULL);`. Seguro desde cualquier hilo o ISR (`K_NO_WAIT`). **Estado**: **(a)** Activa.

##### 5. `add_event_for_conn` (`src/app_state.c:383-397`, `include/app_state.h:96`)
- **Firma**: `int add_event_for_conn(event_type_t event, struct bt_conn *conn, const uint8_t *app_id)`
- **Parámetros**: `event` (código `event_type_t`), `conn` (puntero opcional a conexión BLE originadora o `NULL`), `app_id` (buffer opcional de `16 B` para `EV_APP_IDENTIFIER_RECEIVED` o `NULL`).
- **Retorno y Errores**: `0` si el mensaje ingresó en `event_queue`; `-ENOMSG` (o `-EAGAIN`) si las 20 ranuras están ocupadas.
- **Pre/Postcondiciones, Efectos y Concurrencia**:
  1. Construye `app_event_t entry` en la pila local (`24 B`). Si `conn != NULL`, incrementa atómicamente el contador de referencias de Zephyr mediante `bt_conn_ref(conn)` **antes** de publicar el evento.
  2. Si `app_id != NULL`, copia `16 B` (`memcpy(entry.app_id, app_id, SIZE_APP_ID)`), desacoplando el buffer ATT temporal de la pila `BT_RX`.
  3. Invoca `k_msgq_put(&event_queue, &entry, K_NO_WAIT)` (tiempo constante $O(1)$, apto para ISR y callbacks BLE).
  4. Si `err != 0` (cola llena): invoca `diagnostics_report_error(DIAG_ERROR_EVENT_QUEUE_FULL)` (`0xE3`) y, si había incrementado referencia de `entry.conn`, la libera inmediatamente con `bt_conn_unref(entry.conn)` evitando fugas del único objeto `bt_conn` (`CONFIG_BT_MAX_CONN=1`).
- **Estado**: **(a)** Activa.

##### 6. `fsm_thread_loop` (`src/app_state.c:399-417`, `include/app_state.h:88`)
- **Firma**: `void fsm_thread_loop(void)`
- **Responsabilidad y Ciclo de Vida**: Punto de entrada de `fsm_thread_id` (prioridad `5`). Inicializa las cinco estructuras `k_work_delayable` (`emergency_retry_work`, `auth_delivery_retry_work`, `connection_timeout_work`, `advertising_restart_work`, `critical_window_work`) y entra en un lazo infinito:
  1. `k_msgq_get(&event_queue, &entry, K_FOREVER)`: mientras no hay eventos, el hilo consume **0 % de CPU** y permite al hilo `idle` de Zephyr ejecutar `WFI`/`__WFE` (System ON Idle de bajo consumo, ~2–3 µA base CPU). `wdt_guard` considera saludable esta espera indefinida porque `fsm_processing == 0` y `event_queue` está vacía.
  2. `wdt_guard_fsm_event_begin()` → `process_event(&entry)` → `wdt_guard_fsm_event_end()`: acota exactamente el tiempo de cómputo del evento e incrementa el contador monotónico `fsm_progress`.
  3. `if (entry.conn) { bt_conn_unref(entry.conn); }`: empareja simétricamente el `bt_conn_ref` realizado en `add_event_for_conn()`.
- **Estado**: **(a)** Activa.

##### 7. `increment_emergency_retry_index` y 8. `reset_emergency_retry_index` (`src/app_state.c:91-103`)
- **Firmas**: `void increment_emergency_retry_index(void)` y `void reset_emergency_retry_index(void)`
- **Comportamiento**: `increment_emergency_retry_index()` avanza `current_retry_index` desde `0` hasta saturar en `4` (`ARRAY_SIZE(EMERGENCY_RETRY_MS) - 1`); `reset_emergency_retry_index()` lo devuelve a `0`.
- **Observación de ingeniería (`(a)` vs. `(b)`/`(d)`)**: Aunque están ubicadas bajo el bloque `PRIVATE FUNCTIONS` (L87), carecen del calificador `static` (tienen enlace externo sin prototipo en cabecera). Además, el comentario en L99 (*"route emergency retry work through the FSM to avoid shared state between workqueue and process_event()"*) es **histórico**: `emergency_retry_work_handler` ya solo encola `EV_EMERGENCY_RETRY` y ambas funciones se ejecutan únicamente en `fsm_thread_id`, sin condición de carrera real.

##### 9. `process_event` (`src/app_state.c:423-1179`, `include/app_state.h:82`)
- **Firma**: `void process_event(const app_event_t *entry)`
- **Parámetros / Retorno**: `entry` (puntero no nulo al evento extraído de `event_queue` en la pila de `fsm_thread_id`) → `void`.
- **Arquitectura interna de despacho secuencial**: En lugar de una matriz plana `estado × evento`, `process_event()` implementa una **tubería jerárquica de guardas ortogonales** seguida de un `switch (current_state)` final. Este diseño permite que condiciones transversales (reinicio en curso, validación criptográfica/sesión de `entry->conn`, batería crítica, diagnósticos, acuses de rutina, gestos de emergencia y gestos de `5 s`/`15 s`) dominen uniformemente sobre cualquier estado de conexión.

```mermaid
flowchart TD
    IN["process_event(entry) (L423)"] --> S0["L427: Hidrata routine.pending una vez si !routine_loaded"]
    S0 --> S1{"L432: ¿reboot_pending?"}
    S1 -->|"Sí"| RET["return"]
    S1 -->|"No"| S2{"L436-451: Guardas anti-TOCTOU de entry->conn"}
    S2 -->|"Conexión obsoleta / no suscripta / no autenticada"| RET
    S2 -->|"Válida"| S3{"L453: ¿EV_BOOT_TEST_SETUP_REQUEST?"}
    S3 -->|"Sí"| H_TEST["Inicia ADV (BONDED si emergencia, o Setup) + critical_window 5 min + k_sem_give"]
    S3 -->|"No"| S4{"L480: ¿EV_BATTERY_LEVEL_1 / 2 / NORMAL?"}
    S4 -->|"Sí"| H_BAT["Actualiza battery_level (3500/3400 mV), haptics_set_allowed, critical_idle o auto-ADV"]
    S4 -->|"No"| S5{"L536-596: ¿RECHECK_DONE / BATTERY_NOTIFY / NOTIFY_ENABLED / AUTH_RETRY / CRITICAL_TIMEOUT / OTA_STOPPED?"}
    S5 -->|"Sí"| H_AUX["Manejo puntual (ACK diferido / rutina / ventana / OTA) y return"]
    S5 -->|"No"| S6{"L598-642: Pre-filtros EV_BTN_2_PULSE"}
    S6 -->|"Con conexión / ventana crítica / despertar critical_idle"| H_2P["Ignora o abre ventana crítica / setup y return (o resincroniza estado)"]
    S6 -->|"Continúa"| S7{"L644: ¿suspended_idle y no es 2_PULSE, EMERGENCY ni FACTORY_*?"}
    S7 -->|"Sí"| RET
    S7 -->|"No"| S8["L652: Si EV_BLE_CONNECTED -> limpia auth_ack_pending/routine.sent, apaga iBeacon"]
    S8 --> S9{"L660-716: ¿EV_BLE_RESTART_ADVERTISING o EV_BLE_DISCONNECTED?"}
    S9 -->|"Sí"| H_CON["Reintento ADV (máx 3) o transición universal de desconexión y return"]
    S9 -->|"No"| S10{"L718-790: ¿Gestos largos SUSPEND / FACTORY_THRESHOLD / FACTORY_RESET / HAPTICS_*_DONE?"}
    S10 -->|"Sí"| H_HOLD["Barrera doble (botón suelto + fin vibración) salvo OTA activa y return"]
    S10 -->|"No"| S11{"L792-841: ¿OTA_ENABLE/DISABLE, HAPTIC_DIAG, BATTERY_DIAG o ROUTINE_ACK?"}
    S11 -->|"Sí"| H_CMD["Control SMP, diagnóstico 0xA1 / VBAT o confirmación 0x46 de rutina y return"]
    S11 -->|"No"| S12{"L843: ¿EV_BTN_EMERGENCY?"}
    S12 -->|"Sí"| H_EM_TRIG["Despierta suspended/critical_idle + limpia rutina + EMERGENCY_TRIGGER + vibración 2s + alerta o ADV"]
    S12 -->|"No"| S13{"L911: ¿is_in_emergency()?"}
    S13 -->|"Sí y evento de emergencia/rutina/timeout"| H_EM_SUB["Sub-máquina emergencia: RETRY, FOLLOW_ME/FRIEND_ROUTINE, ACK, STOP, TIMEOUT, bloqueo 1_PULSE/0x44"]
    S13 -->|"No (o default en emergencia)"| S14{"L1025: ¿EV_BTN_1_PULSE?"}
    S14 -->|"Sí"| H_RTN["handle_routine_button() [0x02 + retry 5 s] y return"]
    S14 -->|"No"| S15["L1030-1178: switch(current_state): UNPAIRED, SETUP_MODE, WAITING_NOTIFICATION_ENABLE (__fallthrough), SETUP_WAITING_IDENTIFIER, AUTHENTICATED, BONDED_DISCONNECTED"]
```

#### Desglose exhaustivo por bloques de líneas de `process_event()` (`src/app_state.c:423-1179`)

1. **Líneas 427–451 — Hidratación perezosa de rutina y guardas anti-TOCTOU de `entry->conn`**:
   - En la primera invocación (`!routine_loaded`), carga `routine.pending = storage_get_pending_routine_event()` desde la caché de `flash_memory.c`.
   - Si `reboot_pending == true`, descarta cualquier evento mientras concluye el reinicio de fábrica.
   - Descarta `EV_BLE_CONNECTED` si `!ble_is_current_conn(entry->conn)`, `EV_BLE_DISCONNECTED` si `ble_has_connection()` ya tiene una nueva conexión activa, y `EV_BLE_NOTIFY_ENABLED` si `!ble_commands_subscribed_for_conn(entry->conn)`.
   - Si llega cualquiera de los comandos `EV_APP_ACK_EMERGENCY`, `EV_APP_STOP_EMERGENCY`, `EV_APP_FOLLOW_ME`, `EV_APP_FRIEND_ROUTINE` o `EV_APP_FRIEND_EMERGENCY` desde una conexión no autenticada (`!ble_is_authenticated_conn(entry->conn)`), se descarta de plano.

2. **Líneas 453–478 — Arranque de imagen MCUboot `Test` (`EV_BOOT_TEST_SETUP_REQUEST`)**:
   - Exige `current_state == STATE_UNPAIRED` (si no, devuelve `-EBUSY`). Evalúa `recovering_emergency = is_in_emergency() && !is_app_id_empty()`: si había una emergencia activa en un equipo vinculado, llama `start_advertising_with_ibeacon(false)` y pasa a `STATE_BONDED_DISCONNECTED` (preservando su nombre habitual para reconectar rápido con la app); en caso contrario, llama `start_advertising_with_ibeacon(true)` (`"Joya Setup"`) y pasa a `STATE_SETUP_MODE`. Abre `critical_window_open = true` durante `5 min` (`CRITICAL_WINDOW_MS`) y despierta a `main()` con `k_sem_give(&test_setup_sem)`.

3. **Líneas 480–534 — Política energética (`3500`/`3400 mV`) y reconexión diferida (`EV_BATTERY_LEVEL_1`, `EV_BATTERY_LEVEL_2`, `EV_BATTERY_NORMAL`)**:
   - Traduce el evento a `battery_level` (`0` para `> 3500 mV`, `1` para `<= 3500 mV`, `2` para `<= 3400 mV`).
   - En la primera confirmación tras el encendido (`!boot_battery_seen`, típicamente `t ≈ 60 s`), fija `boot_battery_seen = true` y calcula `boot_reconnect_pending = !is_app_id_empty() && boot_is_img_confirmed()`.
   - Ejecuta `haptics_set_allowed(battery_level == 0 && !critical_idle)` (motor háptico permitido solo por encima de `3500 mV` fuera de `critical_idle`) y notifica `notify_current_battery_level()`.
   - **Rama `battery_level == 2` (L508–516)**: Si no hay ventana crítica abierta ni transferencia OTA activa (`ota_access_is_update_active()`), cierra OTA e invoca `enter_critical_idle()`.
   - **Rama `else if ((boot_reconnect_pending || (critical_idle && is_in_emergency())) ...)` (L517–532)**: Tanto en arranque confirmado con `APP_ID` como al recuperarse la batería desde `critical_idle` durante una emergencia activa, sale automáticamente hacia `STATE_BONDED_DISCONNECTED` e inicia publicidad + iBeacon.

4. **Líneas 536–596 — Eventos auxiliares de batería, `auth_ack_pending`, reintento de entrega, fin de ventana crítica y fin de OTA**:
   - `EV_BATTERY_RECHECK_DONE` (L536): `return` inmediato (**residual `(d)`**).
   - `EV_BLE_BATTERY_NOTIFY_ENABLED` (L540): empuja el `battery_level` actual al suscribirse la app a `BATTERY_CHANGE`.
   - `EV_BLE_NOTIFY_ENABLED && current_state == STATE_AUTHENTICATED` (L545–557): si `auth_ack_pending` estaba activo (porque `APP_ID` llegó antes del CCC `TX`), envía primero `COMMAND_ACK` (`0x05`) y luego ejecuta `send_pending_after_auth()`.
   - `EV_AUTH_DELIVERY_RETRY` (L559–574): si `auth_ack_pending` sigue activo, reintenta `COMMAND_ACK` (reprogramando a `200 ms` si falla por saturación TX); una vez entregado `0x05`, o si ya se había entregado, reenvía `COMMAND_ROUTINE` (`0x02`) cada `5000 ms` (`send_pending_routine_event()`).
   - `EV_CRITICAL_WINDOW_TIMEOUT` (L576–586) y `EV_OTA_UPDATE_STOPPED` (L588–596): ejecutan `enter_critical_idle()` diferido si `battery_level == 2` y no hay OTA activa.

5. **Líneas 598–650 — Pre-manejadores de `EV_BTN_2_PULSE` y cortafuegos de `suspended_idle`**:
   - Gestiona despertar desde `critical_idle`, refresco de publicidad durante `critical_window_open` (L636–642) y auto-curación ante pérdida de `EV_BLE_DISCONNECTED` (L622–634).
   - **Cortafuegos `suspended_idle` (L644–650)**: Bloquea eventos ordinarios mientras está suspendido, pero **permite explícitamente el paso de `EV_BTN_2_PULSE`, `EV_BTN_EMERGENCY` y los eventos de `FACTORY_RESET`**, garantizando que `3+` clics despierten directamente al dispositivo tanto desde suspensión manual como desde `critical_idle`.

6. **Líneas 652–716 — Gestión de conexión, reintento de publicidad y desconexión universal**:
   - `EV_BLE_CONNECTED` (L652–658): limpia `auth_ack_pending = false`, resetea `routine_delivery_disconnect(&routine)`, limpia `boot_reconnect_pending`, cancela `advertising_restart_work` y apaga el iBeacon.
   - `EV_BLE_DISCONNECTED` (L683–716): cancela `haptics_diagnostic_cancel()`, cancela `auth_delivery_retry_work`, limpia `auth_ack_pending` y marca `routine_delivery_disconnect(&routine)` (conservando `routine.pending` para la próxima sesión); luego aplica el árbol prioritario (`critical_window_open` → `battery_level == 2` → `is_in_emergency()` → `STATE_SETUP_MODE` → `STATE_BONDED_DISCONNECTED` / `STATE_UNPAIRED`).

7. **Líneas 718–841 — Gestos sostenidos (`5 s` / `15 s`), puerta OTA (`0x70`/`0x71`), diagnósticos (`0x72`/`0x73`) y `ROUTINE_ACK` (`0x46`)**:
   - Líneas 718–790: máquina de doble barrera para `HOLD_SUSPEND` y `HOLD_FACTORY_RESET` (bloqueada si `ota_access_is_update_active()`).
   - `EV_APP_OTA_ENABLE` / `EV_APP_OTA_DISABLE` (L792–802): exige `STATE_AUTHENTICATED && ble_is_authenticated_conn(entry->conn)`.
   - `EV_APP_HAPTIC_DIAGNOSTIC` (`0x72`, L804–818): exige sesión autenticada y CCC `DIAGNOSTICS` suscripto (`session = ble_diagnostics_session() != 0`); si hay emergencia, OTA activa o `haptics_diagnostic_start()` falla, notifica inmediatamente `[0xA1, HAPTICS_DIAG_BUSY (4), 0xFF]`; de lo contrario ejecuta el autodiagnóstico en `sysworkq` y notifica `[0xA1, result, status]`.
   - `EV_APP_BATTERY_DIAGNOSTIC` (`0x73`, L820–829): en sesión autenticada lee `battery_get_voltage_mv(&voltage_mv)` bajo demanda y notifica `2 B` LE mediante `ble_send_battery_measurement(voltage_mv)`.
   - `EV_APP_ROUTINE_ACK` (`0x46`, L831–841): si está autenticado, fuera de emergencia, sin `auth_ack_pending` y `routine_delivery_ack(&routine)` devuelve `true` (había un `0x02` pendiente enviado en esta conexión), cancela `auth_delivery_retry_work` y limpia `"joya/routine_event"` con `storage_save_pending_routine_event(false)`.

8. **Líneas 843–1028 — Disparo `EV_BTN_EMERGENCY`, sub-máquina ortogonal `is_in_emergency()` y evento de rutina (`EV_BTN_1_PULSE`)**:
   - En `EV_BTN_EMERGENCY` (L843–904): cancela diagnósticos hápticos, limpia `routine` en RAM y Flash (`storage_save_pending_routine_event(false)`), limpia `suspended_idle = false` si `battery_level != 2`, persiste `EMERGENCY_PENDING_ACK` (`1`) si hay `APP_ID`, reproduce `HAPTICS_PATTERN_EMERGENCY` (`2 s` a RTP `127`) y: (a) si está autenticado inicia `emergency_restart_alerts()`; (b) si estaba en `suspended_idle && battery_level == 2` abre `start_critical_window()` (`5 min` en `STATE_BONDED_DISCONNECTED`); (c) si estaba desconectado fuerza publicidad inmediata.
   - Mientras `is_in_emergency()` es `true` (L911–1023): maneja `EV_EMERGENCY_RETRY` (`0x04`), `EV_APP_FOLLOW_ME` (`0x43` → `0x05` + `HAPTICS_PATTERN_FRIEND_MSG`) y `EV_APP_FRIEND_ROUTINE` (`0x45` → `HAPTICS_PATTERN_FRIEND_MSG` sin `0x05`), `EV_APP_ACK_EMERGENCY` (`0x41`), `EV_APP_STOP_EMERGENCY` (`0x42`), `EV_BLE_TIMEOUT` y suprime `EV_BTN_1_PULSE` y `EV_APP_FRIEND_EMERGENCY`.
   - Fuera de emergencia, `EV_BTN_1_PULSE` (L1025–1028) invoca `handle_routine_button()`.

9. **Líneas 1030–1178 — `switch (current_state)` final**:
   - `STATE_WAITING_NOTIFICATION_ENABLE` (L1053–1065): si llega `EV_BLE_NOTIFY_ENABLED` avanza a `STATE_SETUP_WAITING_IDENTIFIER`; si llega `EV_APP_IDENTIFIER_RECEIVED` antes del CCC `TX`, avanza igualmente y cae con **`__fallthrough`** a `STATE_SETUP_WAITING_IDENTIFIER` (donde `ble_send_event_for_conn` devolverá `-ENOTCONN`, marcando `auth_ack_pending = true` hasta que se habilite `TX`).
   - `STATE_SETUP_WAITING_IDENTIFIER` (L1067–1142): al registrar un **nuevo** `APP_ID`, envía `0x05`, reproduce `HAPTICS_PATTERN_ACK_CONNECTION`, ejecuta `send_pending_after_auth()` y notifica batería. En **reconexión** con `APP_ID` coincidente (L1110–1130), autentica, envía `0x05`, ejecuta `send_pending_after_auth()` y notifica batería **sin reproducir `HAPTICS_PATTERN_ACK_CONNECTION`** (línea 1129 comentada deliberadamente para que las reconexiones en segundo plano sean silenciosas y no sobrescriban `HAPTICS_PATTERN_EMERGENCY`).
   - `STATE_AUTHENTICATED` (L1144–1159): procesa `EV_APP_FRIEND_ROUTINE` (`0x45` → `HAPTICS_PATTERN_FRIEND_MSG`) y `EV_APP_FRIEND_EMERGENCY` (`0x44` → `haptics_diagnostic_cancel()` + `HAPTICS_PATTERN_FRIEND_EMERGENCY` + `0x05`).

---

#### B. Funciones internas (`static`) de `src/app_state.c` (25 funciones)

| # | Función (`src/app_state.c`) | Líneas | Parámetros / Retorno | Análisis completo de comportamiento, efectos, recursos y concurrencia (22 puntos) |
|---:|---|---|---|---|
| 1 | `haptic_diagnostic_complete` | L53–58 | `(uint32_t session, uint8_t result, uint8_t status)` → `void` | Construye `response[3] = {DIAG_HAPTIC_RESULT (0xA1), result, status}` e invoca `ble_diagnostics_notify_for_session(session, response, 3)`. Corre en `sysworkq` al concluir `haptics_diagnostic_work` o en `fsm_thread_id` si se reporta `HAPTICS_DIAG_BUSY`. **(a)** Activa. |
| 2 | `notify_current_battery_level` | L60–65 | `void` → `void` | Si `battery_level >= 0` (ya confirmado por 5/6 muestras) y `current_state == STATE_AUTHENTICATED`, invoca `(void)ble_send_battery_change((uint8_t)battery_level)`. Ejecuta en `fsm_thread_id`; toma internamente `conn_mutex` en `ble_driver.c`. **(a)** Activa. |
| 3 | `suspend_pattern_finished` | L76–79 | `void` → `void` | Callback de finalización pasado a `haptics_play_with_completion()`. Encola `EV_HAPTICS_SUSPEND_DONE` con `add_event()`. **(a)** Activa. |
| 4 | `factory_pattern_finished` | L81–84 | `void` → `void` | Análoga a la anterior para `pattern_factory_reset`: encola `EV_HAPTICS_FACTORY_DONE`. **(a)** Activa. |
| 5 | `emergency_stop_alerts` | L105–110 | `void` → `void` | Limpia `emergency_alerts_active = false`, cancela `emergency_retry_work` y resetea `current_retry_index = 0` sin alterar `joya_emergency_phase`. **(a)** Activa. |
| 6 | `factory_reset_and_reboot` | L112–133 | `void` → `void` | Fija `reboot_pending = true`, limpia `routine = {0}`, cancela `auth_delivery_retry_work` y `advertising_restart_work`, pasa a `STATE_UNPAIRED`, corta enlace (`ble_disconnect()`), detiene alertas y llama `storage_factory_reset()`. Si algún `settings_delete` falla (`!= 0`), reporta `0xE1`, **cancela el reboot** (`reboot_pending = false`, `suspended_idle = true`) y conserva el borrado en RAM; si retorna `0`, ejecuta `sys_reboot(SYS_REBOOT_COLD)`. **(a)** Activa. |
| 7 | `enter_unpaired_idle` | L135–149 | `void` → `void` | Cancela `advertising_restart_work`, `auth_delivery_retry_work`, `connection_timeout_work` y `critical_window_work`, limpia `auth_ack_pending = false` y `routine_delivery_disconnect(&routine)`, detiene alertas, solicita `ota_access_disable()`, fija `suspended_idle = true`, `current_state = STATE_UNPAIRED` y llama `ble_disconnect()`. **(a)** Activa. |
| 8 | `enter_critical_idle` | L151–164 | `void` → `void` | Fija `critical_idle = true`, cancela `critical_window_work`, aborta `HOLD_SUSPEND` si estaba pendiente y, si aún no estaba en `suspended_idle`, invoca `enter_unpaired_idle()`. **(a)** Activa. |
| 9 | `sync_ibeacon_mode` | L166–170 | `void` → `void` | Evalúa `ibeacon_mode_for_state(!is_app_id_empty())` y lo aplica vía `ble_set_ibeacon_mode(mode)`. **(a)** Activa. |
| 10 | `start_advertising_with_ibeacon` | L172–179 | `bool is_new_connection` → `int` (`0` o err HCI) | Inicia primero la publicidad conectable legacy (`ble_start_setup_advertising`) y, si retorna `0`, sincroniza `sync_ibeacon_mode()`. **(a)** Activa. |
| 11 | `start_setup_from_idle` | L181–191 | `void` → `void` | Inicia publicidad (`is_app_id_empty()`), limpia `suspended_idle = false`, pasa a `STATE_SETUP_MODE`, reproduce `HAPTICS_PATTERN_SETUP_MODE` y arma `connection_timeout_work` a `90 s`. **(a)** Activa. |
| 12 | `start_critical_window` | L193–211 | `void` → `void` | Abre ventana de `5 min` sin vibración: inicia publicidad, limpia `suspended_idle = false`, pasa a `STATE_BONDED_DISCONNECTED` (si `is_in_emergency() && !is_app_id_empty()`) o `STATE_SETUP_MODE`, y arma `critical_window_work` a `5 min` (replegándose a `enter_critical_idle()` si falla `k_work_reschedule`). **(a)** Activa. |
| 13 | `emergency_schedule_next_retry` | L218–226 | `void` → `void` | Programa `emergency_retry_work` a `EMERGENCY_RETRY_MS[current_retry_index]` y avanza `increment_emergency_retry_index()`. **(a)** Activa. |
| 14 | `emergency_restart_alerts` | L228–247 | `void` → `bool` | Si `!emergency_phase_needs_notification(...)`, detiene alertas y retorna `false`. Si `EMERGENCY_PENDING_ACK`, fija `emergency_alerts_active = true`, resetea backoff y, si `current_state == STATE_AUTHENTICATED && !auth_ack_pending`, envía `COMMAND_EMERGENCY` (`0x04`) y programa el primer reintento a `1 s`. **(a)** Activa. |
| 15 | `play_routine_haptic` | L249–252 | `void` → `void` | Invoca `haptics_play(HAPTICS_PATTERN_ROUTINE)` (`200 ms` ON + `100 ms` OFF). **(a)** Activa. |
| 16 | `schedule_auth_delivery_retry` | L254–259 | `int ret` → `void` | Si `ret != -ENOTCONN` (p. ej. falta transitoria de buffers TX), reprograma `auth_delivery_retry_work` a `200 ms` (`K_MSEC(200)`). **(a)** Activa. |
| 17 | `send_pending_routine_event` | L261–275 | `void` → `void` | Si `routine.pending && current_state == STATE_AUTHENTICATED && !auth_ack_pending && !is_in_emergency()`, envía `COMMAND_ROUTINE` (`0x02`). Si retorna `0`, marca `routine_delivery_sent(&routine)` y programa `auth_delivery_retry_work` a `5000 ms` (`ROUTINE_REPEAT_INTERVAL_MS`) esperando `0x46`; si falla, invoca `schedule_auth_delivery_retry(ret)`. **(a)** Activa. |
| 18 | `send_pending_after_auth` | L277–287 | `void` → `void` | Prioriza emergencias sobre rutinas: si `is_in_emergency()`, reanuda `emergency_restart_alerts()` + `HAPTICS_PATTERN_EMERGENCY` cuando `EMERGENCY_PENDING_ACK` y retorna; en caso contrario llama `send_pending_routine_event()`. **(a)** Activa. |
| 19 | `handle_routine_button` | L289–306 | `void` → `void` | Aborta si `is_app_id_empty() \|\| is_in_emergency()`. Evalúa `new_event = routine_delivery_press(&routine)` y reproduce siempre `play_routine_haptic()`; si `new_event == true`, persiste `storage_save_pending_routine_event(true)` (`[0xA2, app_id]` en `"joya/routine_event"`) y, si está en `STATE_AUTHENTICATED`, dispara inmediatamente `send_pending_routine_event()`. **(a)** Activa. |
| 20 | `auth_delivery_retry_work_handler` | L308–314 | `struct k_work *work` → `void` | Corre en `sysworkq`; encola `EV_AUTH_DELIVERY_RETRY` (reprogramándose a `200 ms` si `event_queue` está llena). **(a)** Activa. |
| 21 | `emergency_retry_work_handler` | L316–321 | `struct k_work *work` → `void` | Corre en `sysworkq`; encola `EV_EMERGENCY_RETRY`. **(a)** Activa. |
| 22 | `connection_timeout_work_handler` | L327–329 | `struct k_work *work` → `void` | Corre en `sysworkq`; encola `EV_BLE_TIMEOUT`. **(a)** Activa. |
| 23 | `advertising_restart_work_handler` | L331–338 | `struct k_work *work` → `void` | Corre en `sysworkq`; encola `EV_BLE_RESTART_ADVERTISING`. **(a)** Activa. |
| 24 | `critical_window_work_handler` | L340–346 | `struct k_work *work` → `void` | Corre en `sysworkq`; intenta `add_event(EV_CRITICAL_WINDOW_TIMEOUT)` y, si la cola está llena, se auto-reprograma a `+1 s`. **(a)** Activa. |
| 25 | `schedule_advertising_restart` | L348–356 | `void` → `void` | Pone `advertising_attempts = 0` y programa `advertising_restart_work` a `K_MSEC(10)`. **(a)** Activa. |

### 20a.2.4. Cronogramas textuales precisos de temporizadores y barreras en `src/app_state.c`

#### A. Cronograma de retransmisión escalonada de emergencia (`EMERGENCY_RETRY_MS`)

```text
Instante relativo   Evento en fsm_thread_id     current_retry_index   Acción BLE / NVS y reprogramación
-----------------   -------------------------   -------------------   -----------------------------------------------------------------------
t = 0 ms            EV_BTN_EMERGENCY            0 -> 1                NVS: joya/routine_event=0, joya/emergency=1; TX: 0x04; retry en +1000 ms
t = 1.000 ms        EV_EMERGENCY_RETRY          1 -> 2                TX: 0x04 (reintento #1); reprograma retry_work en +2000 ms
t = 3.000 ms        EV_EMERGENCY_RETRY          2 -> 3                TX: 0x04 (reintento #2); reprograma retry_work en +5000 ms
t = 8.000 ms        EV_EMERGENCY_RETRY          3 -> 4                TX: 0x04 (reintento #3); reprograma retry_work en +10000 ms
t = 18.000 ms       EV_EMERGENCY_RETRY          4 -> 4 (saturado)     TX: 0x04 (reintento #4); reprograma retry_work en +30000 ms
t = 48.000 ms       EV_EMERGENCY_RETRY          4 -> 4 (saturado)     TX: 0x04 (reintento #5); continúa cada 30 s indefinidamente
t = 51.200 ms       EV_APP_ACK_EMERGENCY (0x41) -> 0                  Cancela retry_work; NVS: joya/emergency=2 (ACKED); TX: 0x05 (ACK)
t = 95.000 ms       EV_APP_FOLLOW_ME (0x43)     0                     Aceptado (is_in_emergency()==true); TX: 0x05 + vibración 2x200 ms
t = 180.000 ms      EV_APP_STOP_EMERGENCY(0x42) -> 0                  NVS: joya/routine_event=0, joya/emergency=0 (NONE); TX: 0x05 (ACK)
```

#### B. Cronograma de la doble barrera en restauración de fábrica (`15 s` + vibración + liberación)

```text
Caso 1 (suelta después de vibrar):
  t = 0 ms       Flanco bajada P0.13 -> debounce_work (+50 ms) arma factory_hold_work (+15000 ms)
  t = 15.050 ms  factory_hold_work -> EV_BTN_FACTORY_THRESHOLD: hold_action=FACTORY_RESET, hold_released=false,
                 hold_pattern_done=false; inicia HAPTICS_PATTERN_FACTORY_RESET (3x200 ms + 3x100 ms = 900 ms)
  t = 15.960 ms  haptics_pattern_work fin -> EV_HAPTICS_FACTORY_DONE: hold_pattern_done=true (espera soltar botón)
  t = 16.400 ms  Usuaria suelta P0.13 -> debounce (+50 ms) -> EV_BTN_FACTORY_RESET: hold_released=true
                 => Convergen (hold_released && hold_pattern_done) -> factory_reset_and_reboot() -> sys_reboot()

Caso 2 (suelta durante la vibración, p. ej. t = 15.300 ms):
  t = 15.350 ms  EV_BTN_FACTORY_RESET marca hold_released=true mientras hold_pattern_done==false (no corta vibración)
  t = 15.960 ms  EV_HAPTICS_FACTORY_DONE marca hold_pattern_done=true => ejecuta factory_reset_and_reboot()
```

---

## 20a.3. Pasarela de Comunicaciones y Autenticación: `include/app_comm.h` y `src/app_comm.c`

### 20a.3.1. Ficha integral de módulo (`include/app_comm.h` L1–102 + `src/app_comm.c` L1–91)

| Dimensión (22 puntos) | Especificación verificada |
|---|---|
| **1. Responsabilidad** | Definir las constantes de temporización de retransmisión (`EMERGENCY_RETRY_*_MS`, `ROUTINE_REPEAT_INTERVAL_MS`), el diccionario binario de comandos de aplicación (`0x01..0x73`), validar formato/longitud/offset de las escrituras GATT entrantes sobre `RX` (`...5002`) y `RX_AUTH` (`...5101`), traducirlas sin bloqueo a eventos tipados en `event_queue` conservando el puntero `struct bt_conn *` originador, traducir eventos GAP `connected`/`disconnected` hacia la FSM, y proveer las primitivas de comparación y guardado de `APP_ID`. |
| **2. Dependencias** | `<stdint.h>`, `<stddef.h>`, `<sys/types.h>`, `<zephyr/bluetooth/conn.h>`, `<zephyr/bluetooth/gatt.h>` y `"app_state.h"` (que aporta transitivamente `SIZE_APP_ID`, `add_event_for_conn`, `memcmp` vía `<string.h>` en `flash_memory.h` y `storage_save_app_id`). |
| **3. API pública** | 6 funciones: `on_rx_write_handler`, `on_rx_auth_write_handler`, `on_connected_handler`, `on_disconnected_handler`, `check_app_id`, `save_received_app_id`; 6 macros de temporización (`L11–16`); más la enumeración anónima de 18 constantes de comando (`INIT_JOYA_COMMAND = 0x01` .. `COMMAND_BATTERY_DIAGNOSTIC = 0x73`). |
| **4. Funciones internas** | Ninguna función `static`. |
| **5–12. Estado y variables** | Módulo **100 % sin estado propio** (`0` variables globales ni estáticas en `.bss`/`.data`). Todo estado reside en `event_queue` (`app_state.c`) y `joya_app_id` (`flash_memory.c`). |
| **13. Contexto de ejecución** | Las 4 funciones `on_*_handler` corren en el hilo receptor del Host BLE (`BT_RX`, prioridad cooperativa `-9`, stack `1200 B`). `check_app_id` y `save_received_app_id` corren exclusivamente en `fsm_thread_id` (prioridad `5`). |
| **14–21. Concurrencia, tiempos, Flash y BLE** | Ningún `on_*_handler` toma mutex ni escribe en Flash, manteniendo la latencia en `BT_RX` en pocos microsegundos. `save_received_app_id()` delega en `storage_save_app_id()` (escritura `settings_save_one("joya/app_id", ...)` en NVS desde `fsm_thread_id`). |
| **22. Clasificación epistemológica** | **(a)** Activo para `0x02`, `0x04..0x06`, `0x41..0x46`, `0x70..0x73` y cubierto por [`tests/test_routine_commands.c`](../../../tests/test_routine_commands.c). **(d)** Centinelas `INIT_*` / `END_*` y `0x07..0x09` comentados. |

### 20a.3.2. Referencia función por función de `src/app_comm.c` (las 6 funciones)

#### 1. `on_rx_write_handler` (`src/app_comm.c:6-52`, `include/app_comm.h:41`)
- **Firma**: `ssize_t on_rx_write_handler(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf, uint16_t len, uint16_t offset, uint8_t flags)`
- **Parámetros**: Argumentos estándar de callback GATT write de Zephyr (`attr` y `flags` no inspeccionados; soporta tanto ATT `Write Request` `0x12` como `Write Command` `0x52`).
- **Valores de retorno y códigos de error ATT**:
  - `BT_GATT_ERR(BT_ATT_ERR_INVALID_OFFSET)` (`-0x07`): si `offset != 0` (rechaza escrituras preparadas/fragmentadas).
  - `BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN)` (`-0x0d`): si `len == 0` o `len != 1` (exige exactamente 1 byte por PDU).
  - `BT_GATT_ERR(BT_ATT_ERR_INSUFFICIENT_RESOURCES)` (`-0x11`): si `add_event_for_conn(ev, conn, NULL) != 0` (`event_queue` llena; además emite diagnóstico `0xE3`).
  - `1` (`len`): éxito al encolar, **o** si el byte recibido no coincide con ninguno de los 10 comandos soportados (`0x41..0x46`, `0x70..0x73`).
- **Mapeo exacto byte → evento**:
  - `0x46` (`COMMAND_ROUTINE_ACK`) → `EV_APP_ROUTINE_ACK`
  - `0x42` (`COMMAND_STOP_EMERGENCY`) → `EV_APP_STOP_EMERGENCY`
  - `0x41` (`COMMAND_ACK_EMERGENCY`) → `EV_APP_ACK_EMERGENCY`
  - `0x43` (`COMMAND_FOLLOW_ME`) → `EV_APP_FOLLOW_ME`
  - `0x45` (`COMMAND_FRIEND_ROUTINE`) → `EV_APP_FRIEND_ROUTINE`
  - `0x73` (`COMMAND_BATTERY_DIAGNOSTIC`) → `EV_APP_BATTERY_DIAGNOSTIC`
  - `0x44` (`COMMAND_FRIEND_EMERGENCY`) → `EV_APP_FRIEND_EMERGENCY`
  - `0x70` (`COMMAND_OTA_ENABLE`) → `EV_APP_OTA_ENABLE`
  - `0x71` (`COMMAND_OTA_DISABLE`) → `EV_APP_OTA_DISABLE`
  - `0x72` (`COMMAND_HAPTIC_DIAGNOSTIC`) → `EV_APP_HAPTIC_DIAGNOSTIC`
  - Cualquier otro valor (p. ej. códigos retirados como `0x47`) retorna `1` sin encolar evento ni reportar error ATT.
- **Seguridad y Concurrencia**: Nótese que `on_rx_write_handler` **no** verifica autenticación en `BT_RX`; en cambio adjunta `conn` al evento para que `process_event()` valide atómicamente `ble_is_authenticated_conn(entry->conn)` en orden FIFO estricto respecto de `EV_APP_IDENTIFIER_RECEIVED`. **Estado**: **(a)** Activa.

#### 2. `on_rx_auth_write_handler` (`src/app_comm.c:54-69`, `include/app_comm.h:67`)
- **Firma**: `ssize_t on_rx_auth_write_handler(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf, uint16_t len, uint16_t offset, uint8_t flags)`
- **Parámetros / Retorno / Errores ATT**:
  - Si `offset != 0` → `BT_GATT_ERR(BT_ATT_ERR_INVALID_OFFSET)`.
  - Si `len != SIZE_APP_ID` (`16`) → `BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN)` (como incluso el `ATT_MTU` mínimo de BLE 4.0 de `23 bytes` admite `20 bytes` de payload en un solo `Write`, los `16 bytes` de `APP_ID` caben siempre sin negociar MTU).
  - Si `add_event_for_conn(EV_APP_IDENTIFIER_RECEIVED, conn, buf) != 0` → `BT_GATT_ERR(BT_ATT_ERR_INSUFFICIENT_RESOURCES)`.
  - Éxito → `16` (`len`).
- **Nota de validación**: Un vector de 16 ceros (`00..00`) enviado por un cliente **no** es rechazado aquí; si el dispositivo estaba sin vincular (`is_app_id_empty()`), `save_received_app_id()` escribiría 16 ceros, tras lo cual `process_event()` línea 1077 (`if (is_app_id_empty()) return;`) abortaría la transición a `STATE_AUTHENTICATED` dejando el dispositivo sin autenticar (véase [`../10_authentication.md`](../10_authentication.md) y [`../23_known_limitations.md`](../23_known_limitations.md)). **Estado**: **(a)** Activa.

#### 3. `on_connected_handler` (`src/app_comm.c:71-74`, `include/app_comm.h:48`)
- **Firma**: `void on_connected_handler(struct bt_conn *conn, uint8_t err)`
- **Comportamiento**: Llamada desde `on_connected()` (`ble_driver.c:243`) solo cuando `err == 0` y no existía otra `current_conn`. Invoca `add_event_for_conn(EV_BLE_CONNECTED, conn, NULL)` en `BT_RX`. El valor de retorno no se comprueba (si la cola está llena, `add_event_for_conn` reporta `0xE3`). **Estado**: **(a)** Activa.

#### 4. `on_disconnected_handler` (`src/app_comm.c:76-79`, `include/app_comm.h:55`)
- **Firma**: `void on_disconnected_handler(struct bt_conn *conn, uint8_t reason)`
- **Comportamiento**: Llamada al final de `on_disconnected()` (`ble_driver.c:270`) después de haber limpiado `current_conn`, banderas CCC y SMP. Encola `EV_BLE_DISCONNECTED` con `conn` (`reason` no se propaga a la FSM). Si `event_queue` estuviera llena y el evento se descartara, `process_event()` dispone de la recuperación en `EV_BTN_2_PULSE` (líneas 622–634). **Estado**: **(a)** Activa.

#### 5. `check_app_id` (`src/app_comm.c:81-83`, `include/app_comm.h:29`)
- **Firma**: `int check_app_id(const uint8_t *received_app_id, const uint8_t *app_id)` (nota: en `app_comm.h` el segundo parámetro se nombra `saved_app_id`).
- **Comportamiento, Retorno y Seguridad**: Ejecuta `return memcmp(received_app_id, app_id, SIZE_APP_ID);` (`0` si los 16 bytes coinciden byte a byte, `< 0` o `> 0` si difieren). Precondición: ambos punteros no nulos apuntando a bloques de `16 B` (`entry->app_id` y `joya_app_id`). Observación criptográfica: `memcmp` puede cortar en el primer byte distinto (no es tiempo constante), aunque sobre BLE la incertidumbre de planificación de eventos de conexión (`45..90 ms`) y `sysworkq`/`BT_RX` enmascara por varios órdenes de magnitud diferencias de pocos ciclos de reloj a `64 MHz` (véase [`../17_security_privacy.md`](../17_security_privacy.md)). **Estado**: **(a)** Activa.

#### 6. `save_received_app_id` (`src/app_comm.c:85-91`, `include/app_comm.h:22`)
- **Firma**: `int save_received_app_id(const uint8_t *received_app_id)`
- **Comportamiento y Retorno**: Delega en `storage_save_app_id(received_app_id)` y retorna su resultado (`0` si actualizó RAM y NVS; `1` si falló la escritura en NVS). Corre en `fsm_thread_id`. **Estado**: **(a)** Activa.

---

## 20a.4. Sub-máquina Pura de Fases de Emergencia: `include/emergency_phase.h` y `src/emergency_phase.c`

### 20a.4.1. Ficha integral de módulo (`include/emergency_phase.h` L1–25 + `src/emergency_phase.c` L1–31)

| Dimensión (22 puntos) | Especificación verificada |
|---|---|
| **1. Responsabilidad** | Encapsular como funciones matemáticas puras (libres de efectos secundarios y desacopladas de Zephyr) las reglas de transición entre las 3 fases del ciclo de vida de una emergencia, el predicado de necesidad de retransmisión de `0x04` y la validación/decodificación retrocompatible del byte almacenado en `"joya/emergency"`. |
| **2. Dependencias** | Solo C estándar: `<stdbool.h>`, `<stdint.h>` en `.h` y `<stddef.h>` (`NULL`) en `.c`. Cero cabeceras de Zephyr, habilitando compilación directa en host mediante [`tests/run_emergency_phase.sh`](../../../tests/run_emergency_phase.sh). |
| **3–4. API pública e internas** | 3 funciones públicas (`emergency_phase_transition`, `emergency_phase_needs_notification`, `emergency_phase_decode`), 2 `typedef enum` (`emergency_phase_t`, `emergency_action_t`), `0` funciones internas, `0` variables globales/estáticas. |
| **13–21. Ejecución, recursos y concurrencia** | Funciones puras reentrantes y *thread-safe* por construcción (solo operan sobre registros/argumentos y escriben en el puntero de salida `phase` provisto por el llamador en `emergency_phase_decode`). Costo temporal $O(1)$ (< 10 instrucciones Thumb-2), `0 B` de RAM estática, sin acceso directo a HW, Flash ni BLE. |
| **22. Clasificación epistemológica** | **(a)** Implementado activo y verificado al 100 % de ramas por [`tests/test_emergency_phase.c`](../../../tests/test_emergency_phase.c) (líneas 9–56). |

### 20a.4.2. Diagrama de estados de `emergency_phase_t` y tabla de funciones

```mermaid
stateDiagram-v2
    [*] --> EMERGENCY_NONE : "Boot por defecto (0)"
    EMERGENCY_NONE --> EMERGENCY_PENDING_ACK : "EMERGENCY_TRIGGER (3+ clics)"
    EMERGENCY_NONE --> EMERGENCY_NONE : "EMERGENCY_ACK / EMERGENCY_STOP"
    EMERGENCY_PENDING_ACK --> EMERGENCY_PENDING_ACK : "EMERGENCY_TRIGGER (idempotente)"
    EMERGENCY_PENDING_ACK --> EMERGENCY_ACKED : "EMERGENCY_ACK (cmd 0x41)"
    EMERGENCY_PENDING_ACK --> EMERGENCY_NONE : "EMERGENCY_STOP (cmd 0x42)"
    EMERGENCY_ACKED --> EMERGENCY_PENDING_ACK : "EMERGENCY_TRIGGER (nueva alerta)"
    EMERGENCY_ACKED --> EMERGENCY_ACKED : "EMERGENCY_ACK (idempotente)"
    EMERGENCY_ACKED --> EMERGENCY_NONE : "EMERGENCY_STOP (cmd 0x42)"
```

| Función (`src/emergency_phase.c`) | Líneas | Parámetros | Retorno y especificación exacta |
|---|---|---|---|
| `emergency_phase_transition` | L4–17 | `emergency_phase_t phase`, `emergency_action_t action` | `EMERGENCY_TRIGGER` → devuelve siempre `EMERGENCY_PENDING_ACK` (`1`), incluso desde `EMERGENCY_ACKED` (permitiendo re-alertar tras un ACK previo). `EMERGENCY_ACK` → devuelve `EMERGENCY_NONE` si `phase == EMERGENCY_NONE` (un ACK tardío nunca fabrica una emergencia inexistente) o `EMERGENCY_ACKED` (`2`) en otro caso. `EMERGENCY_STOP` → devuelve siempre `EMERGENCY_NONE` (`0`). `default` → conserva `phase`. |
| `emergency_phase_needs_notification` | L19–22 | `emergency_phase_t phase` | Devuelve `true` **únicamente** cuando `phase == EMERGENCY_PENDING_ACK` (`1`). Cuando vale `EMERGENCY_ACKED` (`2`), `is_in_emergency()` sigue siendo `true` (permitiendo `0x43` `FOLLOW_ME` y suprimiendo rutinas), pero Joya ya no inunda el enlace con reintentos `0x04` tras reconectar o reiniciar. |
| `emergency_phase_decode` | L24–31 | `uint8_t stored`, `emergency_phase_t *phase` | Si `phase == NULL` o `stored > EMERGENCY_ACKED` (`stored >= 3`), no modifica `*phase` y devuelve `false` (haciendo que `app_settings_set` retorne `-EINVAL` ante corrupción en Flash). Si `stored` es `0`, `1` o `2`, asigna `*phase = (emergency_phase_t)stored` y devuelve `true`. Preserva compatibilidad binaria directa con firmwares anteriores que guardaban un `bool` (`0` o `1`) en `"joya/emergency"`. |

---

## 20a.5. Máquina Pura de Entrega Confirmada de Rutina: `include/routine_delivery.h`

### 20a.5.1. Ficha exhaustiva de `routine_delivery_t` (`include/routine_delivery.h:1-48`)

```c
typedef struct {
    bool pending;
    bool sent_on_connection;
} routine_delivery_t;
```

| Dimensión (22 puntos) | Especificación verificada |
|---|---|
| **1. Responsabilidad** | Modelar como autómata finito puro (sin dependencias del kernel ni de BLE) la entrega confiable de **un único evento de botón de rutina sin estado (`0x02`)** con confirmación explícita de aplicación (`0x46` `COMMAND_ROUTINE_ACK`), garantizando que: (a) solo se acepte `0x46` si `0x02` fue efectivamente enviado en la conexión BLE actual (`sent_on_connection == true`), (b) un segundo clic mientras el primero aún aguarda `0x46` no encola un segundo evento indistinguible bajo un protocolo de `ACK` de 1 byte (`routine_delivery_press` retorna `false`), y (c) cualquier emergencia limpie instantáneamente el estado (`routine_delivery_clear`). |
| **2. Dependencias** | Únicamente `<stdbool.h>`. Sin dependencias de Zephyr; probada directamente en host mediante [`tests/test_routine_delivery.c`](../../../tests/test_routine_delivery.c) y [`tests/run_routine_delivery.sh`](../../../tests/run_routine_delivery.sh). |
| **3–7. Firmas, parámetros y retornos** | Cinco primitivas `static inline` sobre `routine_delivery_t *routine`: `routine_delivery_press` (`true` si pasa de `!pending` a `pending = true, sent_on_connection = false`; `false` si ya estaba `pending`), `routine_delivery_disconnect` (`sent_on_connection = false`), `routine_delivery_sent` (`sent_on_connection = true`), `routine_delivery_ack` (`true` y limpia ambos flags solo si `pending && sent_on_connection`; `false` en caso contrario) y `routine_delivery_clear` (`pending = false, sent_on_connection = false`). |
| **8–12. Pre/Postcondiciones y Estado** | Sin estado global propio (`2 B` alojados por el llamador en `static routine_delivery_t routine;` de [`src/app_state.c:48`](../../../firmware/src/app_state.c#L48)). |
| **13–21. Ejecución, recursos y concurrencia** | Se expande *inline* dentro de `fsm_thread_id` (`0` llamadas a subrutina bajo optimización, reentrante sobre instancias independientes). |
| **22. Clasificación epistemológica** | **(a)** Implementada en `v2.4.0` (`5eedca4`) y cubierta al 100 % por [`tests/test_routine_delivery.c`](../../../tests/test_routine_delivery.c) (líneas 4–23). |
