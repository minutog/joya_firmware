# 20c. Referencia Exhaustiva de Código: Periféricos, Persistencia, Watchdog y Recuperación Fatal

> **Alcance del documento**: Parte **20c** de la [Sección 20 — Referencia Exhaustiva del Código Fuente](../20_code_reference.md), auditada directamente sobre la versión actual **`v2.4.0`** (commit `5eedca4`) del repositorio `firmware`. Cubre línea por línea y función por función (públicas e internas `static`) los subsistemas de botón físico, actuación háptica e indicador de prueba, monitoreo SAADC de batería, persistencia sobre `Settings`/`NVS`, supervisor de watchdog hardware, manejadores de fallos fatales y pruebas unitarias nativas en host.
>
> **Referencias cruzadas**: Para el núcleo de arranque, FSM, protocolo de comandos y diagnóstico consulte [20a_core_fsm_comm.md](20a_core_fsm_comm.md); para el driver BLE, política iBeacon y subsistema OTA consulte [20b_ble_ota.md](20b_ble_ota.md). El diseño sistémico de cada dominio se detalla en [11_button.md](../11_button.md), [13_haptic_system.md](../13_haptic_system.md), [14_battery_power.md](../14_battery_power.md), [15_flash_persistence.md](../15_flash_persistence.md) y [18_error_handling.md](../18_error_handling.md).

---

## Convención de Auditoría y Matriz de 22 Dimensiones

Cada módulo (`.h` + `.c`) se documenta verificando explícitamente las **22 dimensiones obligatorias de la Sección 20**:
1. **Responsabilidad**, 2. **Dependencias**, 3. **API pública**, 4. **Funciones internas (`static`)**, 5. **Parámetros**, 6. **Valores de retorno**, 7. **Errores**, 8. **Precondiciones**, 9. **Postcondiciones**, 10. **Efectos secundarios**, 11. **Estado interno**, 12. **Variables globales/estáticas**, 13. **Contexto de ejecución**, 14. **Interacciones**, 15. **Recursos**, 16. **Concurrencia**, 17. **Temporización**, 18. **Hardware**, 19. **Flash**, 20. **Eventos**, 21. **BLE**, y 22. **Clasificación epistemológica** — distinguiendo entre **(a) Comportamiento implementado**, **(b) Intención de diseño**, **(c) Comportamiento inferido**, **(d) Código experimental / residual / no utilizado** y **(e) Pendiente de validación experimental / dependiente de esquemático externo**.

```mermaid
flowchart TD
    subgraph HW["Hardware nRF52832 y PCB Joya"]
        GPIO_BTN["GPIOTE P0.13 (boton-emergencia)"]
        GPIO_HAP["GPIO P0.07 (haptic_en_gpios)"]
        TWIM0["TWIM0 I2C0 (SDA P0.08 / SCL P0.06) -> DRV2605 (0x5A/0x5B)"]
        GPIO_LED["GPIO led0 (solo nRF52 DK diagnostico)"]
        SAADC["SAADC AIN7 P0.31 (divisor 120k / 82k)"]
        NVMC["NVMC Flash storage_partition (0x7A000..0x80000)"]
        WDT0["NRF_WDT0 (32.768 kHz RC, CRV=983040 -> 30 s)"]
        SCB["ARM Cortex-M4 SCB AIRCR.SYSRESETREQ"]
    end

    subgraph MODS["Módulos Documentados en 20c"]
        BTN["button.h / button.c"]
        HAP["haptics.h / haptics.c"]
        IND["haptics_test_indicator.h / .c"]
        BAT["battery.h / battery.c"]
        FLS["flash_memory.h / flash_memory.c"]
        WDT["wdt_guard.h / wdt_guard.c"]
        FAT["fatal_recovery.c"]
    end

    subgraph CORE["Núcleo FSM, Diagnóstico y BLE (20a / 20b)"]
        FSM["app_state.c (event_queue / fsm_thread_id)"]
        DIAG["diagnostics.c"]
        BLE["ble_driver.c"]
    end

    GPIO_BTN -->|"IRQ flanco ambos"| BTN
    BTN -->|"add_event(EV_BTN_*)"| FSM
    FSM -->|"haptics_play* / set_allowed / stop"| HAP
    HAP -->|"gpio_pin_set_dt"| GPIO_HAP
    HAP -->|"i2c_write / reg_read / PM"| TWIM0
    HAP -->|"haptics_test_indicator_request"| IND
    HAP -->|"DIAG_ERROR_I2C"| DIAG
    IND -->|"pulso 200 ms"| GPIO_LED
    SAADC -->|"adc_read_dt"| BAT
    BAT -->|"haptics_set_allowed(true) en init"| HAP
    BAT -->|"add_event(EV_BATTERY_*)"| FSM
    BAT -->|"ble_send_battery_measurement"| BLE
    FSM -->|"storage_* / is_*"| FLS
    FLS -->|"settings_subsys_init / load / save_one / delete"| NVMC
    FLS -->|"DIAG_ERROR_FLASH_WRITE / SETTINGS_LOAD"| DIAG
    FSM -->|"wdt_guard_fsm_event_begin / end"| WDT
    WDT -->|"wdt_feed / registros NRF_WDT"| WDT0
    FAT -->|"NVIC_SystemReset()"| SCB
```

---

## 1. Subsistema de Botón Físico (`include/button.h` y `src/button.c`)

### 1.1 Ficha Integral del Módulo

- **Archivos**: [`include/button.h`](../../../firmware/include/button.h) (líneas 1–31) y [`src/button.c`](../../../firmware/src/button.c) (líneas 1–190).
- **1. Responsabilidad**: Adquisición del único botón físico de usuaria mediante interrupción `GPIOTE` en ambos flancos, filtrado antirrebote por software (`50 ms`), medición de duración de pulsación sostenida (`5 s`, `15 s`), conteo atómico de clics cortos (`< 5000 ms`) en ventana deslizante (`900 ms`) y traducción a eventos discretos `EV_BTN_*` hacia la cola de la FSM.
- **2. Dependencias**:
  - Headers en [`include/button.h`](../../../firmware/include/button.h#L4-L8): `<stdint.h>`, `<zephyr/kernel.h>`, `<zephyr/device.h>`, `<zephyr/drivers/gpio.h>`, [`"app_state.h"`](../../../firmware/include/app_state.h).
  - Headers adicionales en [`src/button.c`](../../../firmware/src/button.c#L1-L7): `<errno.h>`, `<stdbool.h>`, `<zephyr/sys/atomic.h>`.
  - Devicetree: alias `DT_ALIAS(boton_emergencia)` ([`src/button.c`](../../../firmware/src/button.c#L9-L10)), mapeado a `&emergency_button` en [`boards/joya/joya_nrf52/joya_nrf52_nrf52832.dts`](../../../firmware/boards/joya/joya_nrf52/joya_nrf52_nrf52832.dts#L27-L42) (`P0.13`, `GPIO_PULL_UP | GPIO_ACTIVE_LOW`) y a `P0.14` en `nrf52dk_nrf52832.overlay`.
- **3. API pública**: `button_init()` y `button_isr_handler()` (expuesta con linkage externo aunque solo debería ser callback interno del driver GPIO).
- **4. Funciones internas (`static`)**: `send_button_event()`, `factory_hold_work_handler()`, `debounce_work_handler()`, `click_window_work_handler()`.
- **11–12. Estado interno y variables globales/estáticas**:

| Símbolo | Ubicación | Tipo / Linkage | Sección ELF | Propósito y semántica |
|---|---|---|---|---|
| `event_queue` | [`include/button.h:10`](../../../firmware/include/button.h#L10) | `extern struct k_msgq` | `k_msgq_area` (definida en [`src/app_state.c:28`](../../../firmware/src/app_state.c#L28)) | **(d) Declaración residual**: nunca es referenciada directamente en `button.c`, que delega la inserción en `add_event()`. |
| `button` | [`src/button.c:9-10`](../../../firmware/src/button.c#L9-L10) | `static const struct gpio_dt_spec` | `.rodata` | Descriptor inmutable de puerto `&gpio0`, pin (`13` en PCB Joya) y flags (`GPIO_PULL_UP \| GPIO_ACTIVE_LOW`). |
| `button_cb_data` | [`src/button.c:12`](../../../firmware/src/button.c#L12) | `static struct gpio_callback` | `.bss` | Nodo intrusivo registrado en la lista de callbacks de `&gpio0`. |
| `debounce_work` | [`src/button.c:14`](../../../firmware/src/button.c#L14) | `static struct k_work_delayable` (`48 B`) | `.bss` | Temporizador antirrebote reprogramado a `DEBOUNTE_TIME_MS` (`50 ms`) tras cada flanco físico. |
| `click_window_work` | [`src/button.c:15`](../../../firmware/src/button.c#L15) | `static struct k_work_delayable` (`48 B`) | `.bss` | Ventana de agrupación multiclic (`900 ms`) tras soltar una pulsación corta (`< 5000 ms`). |
| `factory_hold_work` | [`src/button.c:16`](../../../firmware/src/button.c#L16) | `static struct k_work_delayable` (`48 B`) | `.bss` | Temporizador de umbral de restablecimiento de fábrica (`15000 ms`) mientras el botón sigue presionado. |
| `press_start_ms` | [`src/button.c:21`](../../../firmware/src/button.c#L21) | `static uint32_t` | `.bss` | Marca temporal `k_uptime_get_32()` del instante en que se validó el flanco de presión estable. |
| `pulse_count` | [`src/button.c:22`](../../../firmware/src/button.c#L22) | `static atomic_t` | `.bss` | Contador atómico de pulsaciones cortas (`< 5000 ms`) acumuladas en la ráfaga activa. |
| `last_stable_pressed` | [`src/button.c:24`](../../../firmware/src/button.c#L24) | `static bool` | `.bss` | Último nivel lógico estable observado (`true` = activo/presionado). Inicializado al estado real del pin en `button_init()`. |
| `press_active` | [`src/button.c:25`](../../../firmware/src/button.c#L25) | `static bool` | `.bss` | Indica si existe una pulsación válida iniciada después de `button_init()` pendiente de liberación. Ignora liberaciones de pulsaciones ya activas durante el boot. |
| `factory_threshold_sent` | [`src/button.c:26`](../../../firmware/src/button.c#L26) | `static bool` | `.bss` | Evita emitir `EV_BTN_FACTORY_THRESHOLD` dos veces (en `factory_hold_work_handler` y al soltar en `debounce_work_handler`). |

- **Macros y constantes ([`include/button.h:12-15`](../../../firmware/include/button.h#L12-L15))**:
  - `DEBOUNTE_TIME_MS = 50` *(nota de auditoría: errata tipográfica en el identificador `DEBOUNTE` en lugar de `DEBOUNCE`, conservada consistente entre `.h` y `.c`)*.
  - `CLICK_WINDOW_MS = 900`: ventana inter-clic tras cada liberación `< 5000 ms`.
  - `BUTTON_SUSPEND_HOLD_MS = 5000`: umbral mínimo para solicitud de suspensión (`EV_BTN_SUSPEND_REQUEST`, `[5000, 14999] ms` al soltar).
  - `BUTTON_FACTORY_RESET_HOLD_MS = 15000`: umbral para disparo anticipado de `EV_BTN_FACTORY_THRESHOLD` (en retención) y `EV_BTN_FACTORY_RESET` (al soltar).
- **15–17. Recursos, Concurrencia y Temporización**:
  - **SRAM estática**: `3 × 48 B` (`k_work_delayable`) + `12 B` (`gpio_callback`) + `12 B` escalares ≈ `168 B` en `.bss`; `0 B` de heap.
  - **Modelo de sincronización**: `button_isr_handler` corre en contexto ISR (`GPIOTE_IRQn`) y **únicamente** invoca `k_work_reschedule(&debounce_work, K_MSEC(50))` (API ISR-safe de Zephyr). Los tres handlers `debounce_work_handler`, `click_window_work_handler` y `factory_hold_work_handler` se ejecutan exclusivamente en el hilo cooperativo `k_sys_work_q` (prioridad `-1`), lo que serializa de forma natural el acceso a `last_stable_pressed`, `press_active`, `press_start_ms` y `factory_threshold_sent` sin requerir mutexes. `pulse_count` usa primitivas `atomic_t` como defensa adicional.
  - **Aritmética modular de tiempo**: `now_ms - press_start_ms` utiliza `uint32_t` sin signo sobre `k_uptime_get_32()`; gracias a la aritmética módulo $2^{32}$, el cálculo de duración permanece exacto incluso si el contador de milisegundos desborda a los `~49,71 días` en mitad de una pulsación.
- **18–21. Hardware, Flash, Eventos y BLE**:
  - **Hardware**: Usa `GPIO0` y un canal de evento/puerto `GPIOTE` en `GPIO_INT_EDGE_BOTH`. Como el pin tiene `GPIO_ACTIVE_LOW`, `gpio_pin_get_dt(&button)` invierte la polaridad física y devuelve `1` cuando el pin está a `0 V` (botón pulsado) y `0` cuando el pull-up interno (~13 kΩ) lo mantiene a `VDD`. Consumo estático en reposo: `~0 uA` (entrada CMOS en alto); durante pulsación sostenida: $I = V_{\text{DD}} / R_{\text{pullup}} \approx 3{,}0\,\text{V} / 13\,\text{k}\Omega \approx 230\,\mu\text{A}$.
  - **Flash / BLE**: Sin acceso directo a Flash ni a la pila BLE.
  - **Eventos emitidos**: `EV_BTN_1_PULSE`, `EV_BTN_2_PULSE`, `EV_BTN_EMERGENCY`, `EV_BTN_SUSPEND_REQUEST`, `EV_BTN_FACTORY_THRESHOLD`, `EV_BTN_FACTORY_RESET`.

### 1.2 Referencia Función por Función (`src/button.c`)

#### `button_init` — [`src/button.c:147-190`](../../../firmware/src/button.c#L147-L190) (prototipo en [`include/button.h:21`](../../../firmware/include/button.h#L21))
- **Firma**: `int button_init(void)`
- **5–7. Parámetros, Retorno y Errores**:
  - Sin parámetros (`void`).
  - Retorna `0` en éxito; `-ENODEV` si `!gpio_is_ready_dt(&button)` (línea 161); o código negativo propagado de `gpio_pin_configure_dt` (línea 165), `gpio_pin_get_dt` (línea 170), `gpio_add_callback` (línea 188) o `gpio_pin_interrupt_configure_dt` (línea 193, deshaciendo previamente el registro con `gpio_remove_callback` en línea 195).
- **8–10. Precondiciones, Postcondiciones y Efectos secundarios**:
  - **Precondiciones**: Invocada una sola vez desde `main()` ([`src/main.c:25`](../../../firmware/src/main.c#L25) en arranque de prueba OTA antes de `ble_driver_init()`, o [`src/main.c:53`](../../../firmware/src/main.c#L53) en arranque confirmado después de `ble_driver_init()`). **No es idempotente** si se llamase una segunda vez con works activos porque reejecutaría `k_work_init_delayable()` sobre estructuras potencialmente encoladas.
  - **Postcondiciones**: Pin configurado como entrada con pull-up, `last_stable_pressed` sincronizado con el nivel físico instantáneo del arranque (`initial_pressed != 0`, línea 175), `press_active = false`, `factory_threshold_sent = false`, `pulse_count = 0`, los 3 `k_work_delayable` inicializados e interrupción `GPIO_INT_EDGE_BOTH` armada.
  - **Efecto clave de seguridad en arranque**: Si el botón ya estaba presionado al energizar o reiniciar el SoC (`initial_pressed == 1`), `last_stable_pressed` arranca en `true` y `press_active` en `false`. Cuando la usuaria finalmente suelta el botón, `debounce_work_handler` actualiza `last_stable_pressed = false`, ve `!press_active` (línea 98) e **ignora silenciosamente esa liberación** (tal como documenta el comentario de diseño en [`src/app_state.c:375-377`](../../../firmware/src/app_state.c#L375-L377)). Esto evita que el cierre de un Factory Reset de 15 s que causó un `sys_reboot()` dispare un clic espurio al soltar el dedo tras el reinicio.
- **13–22. Contexto y Clasificación**: Hilo `main` (prioridad `0`). **(a) Implementado**.

#### `button_isr_handler` — [`src/button.c:54-63`](../../../firmware/src/button.c#L54-L63) (prototipo en [`include/button.h:30`](../../../firmware/include/button.h#L30))
- **Firma**: `void button_isr_handler(const struct device *dev, struct gpio_callback *cb, uint32_t pins)`
- **5–7. Parámetros, Retorno y Errores**: Recibe `dev`, `cb`, `pins` del driver GPIO de Zephyr (todos marcados `ARG_UNUSED`); retorno `void`; ignora el retorno de `k_work_reschedule`.
- **8–10. Precondiciones, Postcondiciones y Efectos secundarios**: `debounce_work` debe haber sido inicializado en `button_init()`. Cada rebote mecánico reinicia la cuenta atrás de `50 ms` de `debounce_work` (`k_work_reschedule`), garantizando que `debounce_work_handler` solo evalúe el pin cuando hayan transcurrido `50 ms` completos sin nuevas transiciones eléctricas.
- **13 & 22. Contexto y Auditoría**: ISR de `GPIOTE`. **(a) Implementado**; observación menor de encapsulamiento: está declarada en `button.h` en vez de ser `static` en `button.c`, aunque ningún otro módulo la llama.

#### `send_button_event` — [`src/button.c:28-31`](../../../firmware/src/button.c#L28-L31) (`static`)
- **Firma**: `static void send_button_event(event_type_t event)`
- **Comportamiento**: Envoltorio mínimo que invoca `(void)add_event(event)` hacia [`src/app_state.c:335`](../../../firmware/src/app_state.c#L335). Si `event_queue` (20 slots) está llena, `add_event` reporta `DIAG_ERROR_EVENT_QUEUE_FULL` (`0xE3`) y descarta el evento sin bloquear `k_sys_work_q`. Contexto: `k_sys_work_q`. **(a) Implementado**.

#### `debounce_work_handler` — [`src/button.c:65-126`](../../../firmware/src/button.c#L65-L126) (`static`)
- **Firma**: `static void debounce_work_handler(struct k_work *work)`
- **Algoritmo paso a paso**:
  1. Captura `now_ms = k_uptime_get_32()` (línea 69) y lee `pressed_raw = gpio_pin_get_dt(&button)` (línea 71; aborta si `< 0`).
  2. Convierte a booleano lógico `pressed = pressed_raw != 0` y filtra rebotes de retorno al mismo estado: si `pressed == last_stable_pressed`, retorna sin cambios (líneas 78–80).
  3. Actualiza `last_stable_pressed = pressed` (línea 82).
  4. **Rama de presión (`if (pressed)`, líneas 84–96)**:
     - Registra `press_start_ms = now_ms` *(nota temporal: `now_ms` incluye ya los `50 ms` de asentamiento del debounce, pero como la liberación también se mide tras `50 ms` de debounce, el sesgo de `+50 ms` en ambos flancos se cancela casi exactamente al calcular `press_time_ms = now_ms - press_start_ms`!)*.
     - Marca `press_active = true`, `factory_threshold_sent = false`.
     - Programa `factory_hold_work` a `15000 ms` (`BUTTON_FACTORY_RESET_HOLD_MS`).
     - Si `atomic_get(&pulse_count) > 0`, cancela `click_window_work` (`k_work_cancel_delayable`) para evitar que la ventana multiclic expire mientras la usuaria mantiene el dedo abajo en el 2.º o 3.er clic (líneas 91–93).
  5. **Rama de liberación (`!pressed`, líneas 98–126)**:
     - Si `!press_active`, retorna inmediatamente (descarta liberación de botón retenido desde antes del boot).
     - Limpia `press_active = false`, cancela `factory_hold_work` y calcula `press_time_ms = now_ms - press_start_ms`.
     - **Árbol de clasificación por duración**:
       - `press_time_ms >= 15000 || factory_threshold_sent` (línea 106): cancela `click_window_work`, pone `pulse_count = 0`, emite `EV_BTN_FACTORY_THRESHOLD` si aún no se había emitido (caso de carrera exacta en el borde de `15000 ms`), y emite `EV_BTN_FACTORY_RESET`.
       - `5000 <= press_time_ms < 15000` (línea 115): cancela `click_window_work`, anula cualquier clic corto previo (`atomic_set(&pulse_count, 0)`) y emite `EV_BTN_SUSPEND_REQUEST`.
       - `press_time_ms < 5000` (líneas 122–125): incrementa `atomic_inc(&pulse_count)` y reprograma `click_window_work` a `CLICK_WINDOW_MS` (`900 ms`).
- **Contexto**: `k_sys_work_q`. **(a) Implementado**.

#### `factory_hold_work_handler` — [`src/button.c:33-52`](../../../firmware/src/button.c#L33-L52) (`static`)
- **Firma**: `static void factory_hold_work_handler(struct k_work *work)`
- **Algoritmo y protección contra despertar temprano**:
  1. Relee físicamente `gpio_pin_get_dt(&button)` y verifica `pressed > 0 && press_active && !factory_threshold_sent` (líneas 37–40).
  2. Comprueba `elapsed_ms = k_uptime_get_32() - press_start_ms`: si por redondeo de ticks LFCLK despertó antes de `15000 ms`, se autorreprograma por la diferencia `15000 - elapsed_ms` (líneas 41–45).
  3. Al cumplir `>= 15000 ms` con el dedo aún presionado: fija `factory_threshold_sent = true`, cancela `click_window_work`, limpia `pulse_count = 0` y emite `EV_BTN_FACTORY_THRESHOLD` (líneas 48–51). Esto permite a la FSM reproducir el patrón háptico `HAPTICS_PATTERN_FACTORY_RESET` **mientras la usuaria aún sostiene el botón**, indicándole táctilmente que ya alcanzó los 15 s y puede soltar para consumar el borrado y reinicio (`EV_BTN_FACTORY_RESET`).
- **Contexto**: `k_sys_work_q`. **(a) Implementado**.

#### `click_window_work_handler` — [`src/button.c:138-155`](../../../firmware/src/button.c#L138-L155) (`static`)
- **Firma**: `static void click_window_work_handler(struct k_work *work)`
- **Comportamiento**: Extrae y resetea atómicamente `uint32_t count = atomic_set(&pulse_count, 0)` (línea 142). Si `count == 0`, retorna; si `count == 1`, emite `EV_BTN_1_PULSE`; si `count == 2`, emite `EV_BTN_2_PULSE`; si `count >= 3`, emite `EV_BTN_EMERGENCY` (saturando 3, 4 o más clics rápidos en una única alerta de emergencia).
- **Consecuencia sobre latencia**: Todo gesto de clics cortos (`1`, `2` o `3+` pulsos) añade de forma determinista `50 ms` (debounce de última liberación) + `900 ms` (`CLICK_WINDOW_MS`) = **`950 ms`** desde que la usuaria levanta el dedo en el último clic hasta que el evento ingresa en `event_queue`. Contexto: `k_sys_work_q`. **(a) Implementado**.

---

## 2. Subsistema Háptico (`include/haptics.h` y `src/haptics.c`)

### 2.1 Ficha Integral del Módulo

- **Archivos**: [`include/haptics.h`](../../../firmware/include/haptics.h) (líneas 1–109) y [`src/haptics.c`](../../../firmware/src/haptics.c) (líneas 1–833).
- **1. Responsabilidad**: Gestión integral del controlador háptico Texas Instruments `DRV2605` / `DRV2605L` sobre `I2C0` (`TWIM0`) y su llave de alimentación/habilitación GPIO (`P0.07`), proveyendo: (i) secuenciador asíncrono de patrones RTP (*Real-Time Playback*) multipaso con soporte de callback de finalización, (ii) autodiagnóstico bajo demanda del actuador (`DRV2605_MODE_DIAGNOSTIC = 0x06`, `0xA1 RR SS`), (iii) disparador de efectos pregrabados de librería ROM con sondeo acotado del bit `GO`, (iv) compuerta atómica de política energética (`haptics_allowed`), y (v) suspensión/reanudación dinámica de bajo consumo (`PM_DEVICE_ACTION_SUSPEND` / `RESUME`) del periférico `TWIM0`.
- **2. Dependencias**:
  - Headers: `<zephyr/device.h>`, `<zephyr/drivers/gpio.h>`, `<zephyr/drivers/i2c.h>`, `<zephyr/kernel.h>`, `<errno.h>`, `<zephyr/pm/device.h>`, `<zephyr/sys/atomic.h>`, [`"haptics_test_indicator.h"`](../../../firmware/include/haptics_test_indicator.h), [`"diagnostics.h"`](../../../firmware/include/diagnostics.h).
  - Guardas de preprocesador ([`src/haptics.c:9-15`](../../../firmware/src/haptics.c#L9-L15)): aborta compilación con `#error` si no existe `/zephyr,user` o carece de `haptic_en_gpios`.
  - Nodos DTS: `haptic_en` (`/zephyr,user/haptic_en_gpios` → `P0.07`, `GPIO_ACTIVE_HIGH`) y `haptic_i2c` (`&i2c0` → `SDA = P0.08`, `SCL = P0.06`, `100 kHz`).
- **3. API pública**: `haptics_init`, `haptics_stop`, `haptics_set_allowed`, `haptics_is_ready`, `haptics_diagnostic_start`, `haptics_diagnostic_cancel`, `haptics_play`, `haptics_play_with_completion`, `haptics_play_effect`.
- **4. Funciones internas (`static`)**: `drv2605_write_reg`, `drv2605_read_reg`, `drv2605_probe_addr`, `drv2605_set_rtp`, `haptics_i2c_suspend`, `haptics_i2c_resume`, `drv2605_idle`, `haptics_diagnostic_restore`, `haptics_diagnostic_finish`, `haptics_diagnostic_work_handler`, `drv2605_wake`, `drv2605_play_effect`, `get_pattern_steps`, `get_next_step`, `haptics_pattern_work_handler`, `haptics_effect_work_handler`, y la función huérfana `nbm_bypass_init`.
- **Registros, Constantes y Tipos en [`include/haptics.h:10-88`](../../../firmware/include/haptics.h#L10-L88)**:
  - Direcciones I2C sondeadas: `DRV2605_I2C_ADDR_LOW = 0x5A` (estándar TI DRV2605) y `DRV2605_I2C_ADDR_HIGH = 0x5B` (fallback).
  - Registros: `STATUS (0x00)`, `MODE (0x01)`, `RTP_INPUT (0x02)`, `LIBRARY (0x03)`, `WAVESEQ1 (0x04)`, `WAVESEQ2 (0x05)`, `GO (0x0C)`, `OD_CLAMP (0x17)`, `FEEDBACK_CONTROL (0x1A)`, `CONTROL3 (0x1D)`; modos `INTERNAL_TRIGGER (0x00)`, `RTP (0x05)`, `DIAGNOSTIC (0x06)` y `STANDBY (0x40)`.
  - Configuración física del motor ERM:
    - `DRV2605_OD_CLAMP_2V5 = 0x72` (`114` decimal): limita la tensión pico en lazo abierto según la ecuación del datasheet del DRV2605 para ERM open-loop:
      $$V_{\text{ERM\_clamp}} = \text{OD\_CLAMP} \times 0{,}02196\,\text{V} = 114 \times 0{,}02196\,\text{V} \approx 2{,}503\,\text{V}$$
    - `HAPTIC_RTP_INTENSITY = 127` (`100 %` de escala completa firmada `0..127` con `DATA_FORMAT_RTP = 0`), aplicando el techo completo de $\approx 2{,}50\,\text{V}$ durante los pasos activos y `HAPTIC_RTP_OFF = 0` durante las pausas.
    - `DRV2605_N_ERM_LRA = BIT(7)` (puesto a `0` = modo ERM), `DRV2605_ERM_OPEN_LOOP = BIT(5)` (puesto a `1` = ERM en lazo abierto), `DRV2605_DATA_FORMAT_RTP = BIT(3)` (puesto a `0` = RTP con signo `[-128..127]`).
  - `enum haptics_effect` ([`include/haptics.h:54-57`](../../../firmware/include/haptics.h#L54-L57)): `HAPTICS_EFFECT_AUTH = 0x01`, `HAPTICS_EFFECT_RESET = 0x2F`. **(d) Nota de auditoría**: `haptics_play_effect()` no tiene invocadores activos en `src/` en `v2.4.0`.

- **Catálogo de Patrones RTP en `.rodata` ([`src/haptics.c:70-132`](../../../firmware/src/haptics.c#L70-L132))**:

| Enum `haptics_pattern` | Arreglo `static const` | Secuencia `(ms, amp)` | Pasos | Duración total | Eventos / contextos de uso |
|---|---|---|---|---|---|
| `HAPTICS_PATTERN_NONE` (`0`) | — | — | `0` | `0 ms` | Detención explícita (`-EINVAL` tras `haptics_stop()`). |
| `HAPTICS_PATTERN_SETUP_MODE` (`1`) | `pattern_setup_mode` | `(700,127), (100,0)` | `2` | `800 ms` | Entrada manual por `EV_BTN_2_PULSE` a `STATE_SETUP_MODE` o reintento en `STATE_BONDED_DISCONNECTED`. |
| `HAPTICS_PATTERN_ROUTINE` (`2`) | `pattern_routine` | `(200,127), (100,0)` | `2` | `300 ms` | `EV_BTN_1_PULSE` (`COMMAND_ROUTINE`). |
| `HAPTICS_PATTERN_EMERGENCY` (`3`) | `pattern_emergency` | `(2000,127), (100,0)` | `2` | `2.100 ms` | `EV_BTN_EMERGENCY` y reconexión autenticada con `EMERGENCY_PENDING_ACK`. |
| `HAPTICS_PATTERN_FRIEND_MSG` (`4`) | `pattern_friend_msg` | `2 × [(200,127), (100,0)]` | `4` | `600 ms` | `EV_APP_FOLLOW_ME` (`0x43`) en emergencia y `EV_APP_FRIEND_ROUTINE` (`0x45`). |
| `HAPTICS_PATTERN_FRIEND_EMERGENCY` (`5`) | `pattern_friend_emergency` | `(200,127),(100,0),(200,127),(350,0)` × 2 + `(200,127),(100,0)` × 2 | `12` | `2.300 ms` | `EV_APP_FRIEND_EMERGENCY` (`0x44`) en `STATE_AUTHENTICATED` sin emergencia propia. |
| `HAPTICS_PATTERN_SUSPEND` (`6`) | `pattern_suspend` | `(200,127),(100,0),(700,127),(100,0),(200,127),(100,0)` | `6` | `1.400 ms` | `EV_BTN_SUSPEND_REQUEST` (con `suspend_pattern_finished`). |
| `HAPTICS_PATTERN_FACTORY_RESET` (`7`) | `pattern_factory_reset` | `3 × [(200,127), (100,0)]` | `6` | `900 ms` | `EV_BTN_FACTORY_THRESHOLD` a los 15 s (con `factory_pattern_finished`). |
| `HAPTICS_PATTERN_ACK_CONNECTION` (`8`) | `pattern_ack_connection` | `3 × [(200,127), (100,0)]` | `6` | `900 ms` | Provisión inicial exitosa de un nuevo `APP_ID` (en reconexión está silenciado). |

- **11–12. Variables estáticas de estado ([`src/haptics.c:33-58, 203`](../../../firmware/src/haptics.c#L33-L58))**:
  - `drv2605_addr` (`uint16_t`), `haptics_ready` (`bool`), `haptic_enabled` (`bool`), `i2c_suspended` (`bool`, línea 203), `haptics_allowed` (`atomic_t`, inicializado en `0` = bloqueado hasta que `battery_init` mida `> 3500 mV` o la FSM confirme `battery_level == 0`), `active_pattern`, `active_step_index`, `pattern_completion`, `haptics_pattern_work`, `haptics_effect_work`, `haptics_diagnostic_work`, `pattern_work_sync`, `effect_work_sync`, `diagnostic_work_sync`, `effect_poll_count`, `diagnostic_active` (`atomic_t`), `diagnostic_started`, `diagnostic_deadline_ms`, `diagnostic_session` y `diagnostic_callback`.
- **16. Concurrencia y restricción crítica de contexto**:
  - `haptics_play*`, `haptics_stop`, `haptics_set_allowed` y `haptics_play_effect` son llamadas desde `fsm_thread_id` (prioridad `5` preemptiva), mientras que `haptics_pattern_work_handler` y `haptics_effect_work_handler` corren en `k_sys_work_q` (prioridad `-1` cooperativa).
  - La sincronización entre ambos hilos se realiza mediante `k_work_cancel_delayable_sync(..., &pattern_work_sync)` y `&effect_work_sync`. **PRECONDICIÓN CRÍTICA**: como `k_work_cancel_delayable_sync` espera bloqueando hasta que termine cualquier ejecución en curso del work item en `k_sys_work_q`, **jamás debe llamarse `haptics_stop()`, `haptics_play*()` ni `haptics_set_allowed(false)` desde dentro de `k_sys_work_q`** (ni desde el callback `completion()`), pues provocaría un interbloqueo (*deadlock*) de `k_sys_work_q` consigo mismo. Por eso `suspend_pattern_finished` y `factory_pattern_finished` en [`src/app_state.c:65-73`](../../../firmware/src/app_state.c#L65-L73) solo encolan un evento en `event_queue`.
  - **Observación de auditoría sobre pérdida de configuración volátil tras `P0.07 = 0`**: **(e) Dependiente de esquemático externo**. Si en la PCB Joya el pin `haptic_en_gpios` (`P0.07`) controla el pin lógico `EN` del `DRV2605` manteniendo alimentado su pin `VDD`, los registros `FEEDBACK_CONTROL` (`0x1A`), `CONTROL3` (`0x1D`, ERM open-loop) y `OD_CLAMP` (`0x17 = 0x72`) escritos en `haptics_init()` **sí se conservan** cuando `EN = 0` (según datasheet TI SLOS825, `EN = 0` coloca el IC en *shutdown* preservando registros mientras `VDD` esté presente). En cambio, si `P0.07` conmutase un load-switch que corta `VDD` al `DRV2605`, al despertar en `drv2605_wake()` el chip sufriría un Power-On Reset volviendo a `OD_CLAMP` por defecto (`0x8C` ≈ `3,07 V`) y lazo cerrado ERM, dado que `drv2605_wake()` solo restaura `MODE = 0x00` y `LIBRARY = 0x01` ([`src/haptics.c:283-288`](../../../firmware/src/haptics.c#L283-L288)).

### 2.2 Referencia Función por Función (`src/haptics.c`)

#### `drv2605_write_reg` — [`src/haptics.c:137-146`](../../../firmware/src/haptics.c#L137-L146) (`static`)
- **Firma**: `static int drv2605_write_reg(uint8_t reg, uint8_t value)`
- **Comportamiento**: Construye `uint8_t data[2] = { reg, value }` y ejecuta `i2c_write(haptic_i2c, data, 2, drv2605_addr)`. Si falla (`err < 0`), invoca `diagnostics_report_error(DIAG_ERROR_I2C)` (`0xE5`) y retorna `err`. Latencia típica a `100 kHz`: 3 bytes en bus (`addr+W`, `reg`, `value` + START/ACKs/STOP ≈ 29 bits) ≈ **`0,30 ms`**; peor caso ante bloqueo SCL/fallo bus: `CONFIG_I2C_NRFX_TRANSFER_TIMEOUT = 500 ms`. Contexto: `main`, `fsm_thread_id` o `k_sys_work_q`. **(a) Implementado**.

#### `drv2605_read_reg` — [`src/haptics.c:154-161`](../../../firmware/src/haptics.c#L154-L161) (`static`)
- **Firma**: `static int drv2605_read_reg(uint8_t reg, uint8_t *value)`
- **Comportamiento**: Ejecuta `i2c_reg_read_byte(haptic_i2c, drv2605_addr, reg, value)` (transacción combinada write-restart-read de `~0,40 ms` a `100 kHz`). Ante error (`err < 0`), emite `diagnostics_report_error(DIAG_ERROR_I2C)`. **(a) Implementado**.

#### `drv2605_probe_addr` — [`src/haptics.c:168-173`](../../../firmware/src/haptics.c#L168-L173) (`static`)
- **Firma**: `static int drv2605_probe_addr(uint16_t addr)`
- **Comportamiento**: Intenta leer `DRV2605_REG_STATUS (0x00)` en `addr` directamente con `i2c_reg_read_byte` **sin** disparar `DIAG_ERROR_I2C` en caso de NACK, porque se usa durante el autodescubrimiento (`0x5A` → `0x5B`) en `haptics_init()`. **(a) Implementado**.

#### `drv2605_set_rtp` — [`src/haptics.c:180-197`](../../../firmware/src/haptics.c#L180-L197) (`static`)
- **Firma**: `static int drv2605_set_rtp(uint8_t amplitude)`
- **Comportamiento**: Escribe `DRV2605_MODE_RTP (0x05)` en `DRV2605_REG_MODE (0x01)` y luego `amplitude` en `DRV2605_REG_RTP_INPUT (0x02)` (2 escrituras I2C ≈ `0,6 ms`). Retorna `0` o el primer código negativo. **(a) Implementado**.

#### `haptics_i2c_suspend` y `haptics_i2c_resume` — [`src/haptics.c:201-229`](../../../firmware/src/haptics.c#L201-L229) (`static`)
- **Firmas**: `static int haptics_i2c_suspend(void)` / `static int haptics_i2c_resume(void)`
- **Comportamiento**: Guardadas por el flag idempotente `i2c_suspended`, ejecutan `pm_device_action_run(haptic_i2c, PM_DEVICE_ACTION_SUSPEND)` (deshabilita `TWIM0` y conmuta `P0.08`/`P0.06` al estado `i2c0_sleep` con `low-power-enable`, eliminando el consumo quiescente de `TWIM0` de ~`200–400 uA` y permitiendo que HFCLK se apague en reposo) o `PM_DEVICE_ACTION_RESUME` (restaura `i2c0_default` y re-habilita `TWIM0`). **(a) Implementado**.

#### `drv2605_idle` — [`src/haptics.c:234-255`](../../../firmware/src/haptics.c#L234-L255) (`static`)
- **Firma**: `static int drv2605_idle(void)`
- **Comportamiento**: Si `haptic_enabled == true`, ejecuta secuencialmente (continuando aunque falle un paso intermedio y reteniendo el primer error): (1) `RTP_INPUT = 0`, (2) `MODE = DRV2605_MODE_STANDBY (0x40)`, (3) `gpio_pin_set_dt(&haptic_en, 0)` y `haptic_enabled = false`. Siempre limpia `active_pattern = HAPTICS_PATTERN_NONE`, `active_step_index = 0` e invoca `haptics_i2c_suspend()`. **(a) Implementado**.

#### `drv2605_wake` — [`src/haptics.c:257-296`](../../../firmware/src/haptics.c#L257-L296) (`static`)
- **Firma**: `static int drv2605_wake(void)`
- **Comportamiento**:
  1. Verifica `atomic_get(&haptics_allowed)`; si es `0`, rechaza inmediatamente con `-EACCES` sin tocar GPIOs ni I2C.
  2. Si `haptic_enabled == true`, retorna `0` de inmediato (ya despierto).
  3. Reanuda `TWIM0` (`haptics_i2c_resume()`), sube `P0.07 = 1` (`gpio_pin_set_dt(&haptic_en, 1)`), marca `haptic_enabled = true` y **duerme `k_msleep(10)`** (`10 ms` de tiempo de encendido $t_{\text{start}}$ del DRV2605, que el datasheet especifica en `<= 1 ms` tras `EN = 1`).
  4. Escribe `MODE = DRV2605_MODE_INTERNAL_TRIGGER (0x00)` y `LIBRARY = 0x01` (ROM Library A para ERM). Si falla cualquiera de las dos escrituras, revierte `P0.07 = 0` y `haptic_enabled = false`.
- **Consecuencia de latencia**: Cuando el DRV2605 parte de reposo (`haptic_enabled == false`), `drv2605_wake()` bloquea al hilo llamante (`fsm_thread_id`) durante **`~10,7 ms`**. **(a) Implementado**.

#### `drv2605_play_effect` — [`src/haptics.c:303-332`](../../../firmware/src/haptics.c#L303-L332) (`static`)
- **Firma**: `static int drv2605_play_effect(uint8_t effect)`
- **Comportamiento**: Carga `WAVESEQ1 (0x04) = effect`, termina la cola con `WAVESEQ2 (0x05) = 0x00`, asegura `MODE (0x01) = 0x00` (*Internal Trigger*) y dispara la reproducción escribiendo `GO (0x0C) = 0x01`. **(a) Implementado** (solo llamado desde `haptics_play_effect`, actualmente sin invocadores externos).

#### `get_pattern_steps` y `get_next_step` — [`src/haptics.c:340-409`](../../../firmware/src/haptics.c#L340-L409) (`static`)
- **Firmas**: `static const struct haptic_step *get_pattern_steps(enum haptics_pattern pattern, size_t *step_count)` y `static bool get_next_step(uint8_t *amplitude, uint16_t *duration_ms)`
- **Comportamiento**: `get_pattern_steps` resuelve en $O(1)$ mediante `switch` el puntero en `.rodata` y su cardinalidad `ARRAY_SIZE`; devuelve `NULL` y `*step_count = 0` para `HAPTICS_PATTERN_NONE` o valores fuera de rango. `get_next_step` extrae el paso `steps[active_step_index]`, incrementa `active_step_index++` y devuelve `true`, o `false` al agotar la tabla. **(a) Implementado**.

#### `haptics_pattern_work_handler` — [`src/haptics.c:415-445`](../../../firmware/src/haptics.c#L415-L445) (`static`)
- **Firma**: `static void haptics_pattern_work_handler(struct k_work *work)`
- **Comportamiento**: Ejecutado en `k_sys_work_q`. Llama a `get_next_step()`:
  - Si retorna `false` (fin normal del patrón) o si `drv2605_set_rtp(amplitude)` devuelve `< 0` (fallo I2C en medio del patrón): apaga hardware e I2C con `drv2605_idle()`, captura localmente `completion = pattern_completion`, limpia `pattern_completion = NULL` **antes** de invocar `completion()` y ejecuta el callback si no era nulo.
  - Si tuvo éxito: reprograma `haptics_pattern_work` a `K_MSEC(duration_ms)`. **(a) Implementado**.

#### `haptics_effect_work_handler` — [`src/haptics.c:447-459`](../../../firmware/src/haptics.c#L447-L459) (`static`)
- **Firma**: `static void haptics_effect_work_handler(struct k_work *work)`
- **Comportamiento**: Sondea cada `10 ms` en `k_sys_work_q` el registro `DRV2605_REG_GO (0x0C)`. Cuando la lectura I2C falla, el bit `0` (`GO`) cae a `0` (efecto finalizado por el motor interno del DRV2605), o `++effect_poll_count >= 1000` (cota de seguridad máxima de `1000 × 10 ms = 10 s` frente a atascos del IC), invoca `drv2605_idle()`; de lo contrario reprograma `haptics_effect_work` a `10 ms`. **(a) Implementado**.

#### `nbm_bypass_init` — [`src/haptics.c:465-479`](../../../firmware/src/haptics.c#L465-L479) (`static`)
- **Firma**: `static int nbm_bypass_init(void)`
- **Comportamiento y análisis arqueológico**:
  - Espera `k_msleep(25)`, escribe `{0x08, 0x00}` al esclavo I2C `0x2E` (registro `COMMAND` del booster de supercapacitor Nexperia `NBM5100A`, desactivando carga activa/end-of-discharge), lee el registro `0x0A` (`SET2`) de `0x2E` y reescribe `v & ~0x10` (limpiando el bit `VDHHIZ` para conectar `VDH` en bypass directo a `VBT`).
  - **22. Clasificación**: **(d) Código residual / huérfano no utilizado**. Aunque aparece ubicada debajo del banner `PUBLIC API` (línea 462), es `static`, no tiene prototipo en `haptics.h` y no es llamada por ninguna función del repositorio (el compilador la descarta con `-ffunction-sections -Wl,--gc-sections`). Corresponde a una etapa previa de hardware con el IC `NBM5100A`, eliminado del árbol actual.

#### `haptics_init` — [`src/haptics.c:485-580`](../../../firmware/src/haptics.c#L485-L580) (prototipo en [`include/haptics.h:63`](../../../firmware/include/haptics.h#L63))
- **Firma**: `int haptics_init(void)`
- **Secuencia exacta de arranque**:
  1. Si `haptics_ready == true`, retorna `0` (idempotente).
  2. Verifica `device_is_ready(haptic_i2c)` y `gpio_is_ready_dt(&haptic_en)` (`-ENODEV` si falla).
  3. Activa `P0.07` con `gpio_pin_configure_dt(&haptic_en, GPIO_OUTPUT_ACTIVE)`, fija `haptic_enabled = true` y espera `k_msleep(10)`.
  4. Ejecuta recuperación eléctrica de bus atascado `i2c_recover_bus(haptic_i2c)` (pulsos de reloj SCL si algún esclavo retuvo SDA bajo tras un reset en mitad de trama; tolera `-ENOSYS`).
  5. Sondea `0x5A` (`DRV2605_I2C_ADDR_LOW`) y, si falla, `0x5B` (`DRV2605_I2C_ADDR_HIGH`). Si ninguno responde, salta a `fail:` (`P0.07 = 0`, `haptic_enabled = false`, retorna `-ENODEV`).
  6. Lee `STATUS (0x00)`, escribe `MODE = 0x00` (sale de standby inicial), modifica `FEEDBACK_CONTROL (0x1A)` limpiando `BIT(7)` (selecciona actuador ERM), modifica `CONTROL3 (0x1D)` activando `BIT(5)` (`ERM_OPEN_LOOP`) y limpiando `BIT(3)` (`DATA_FORMAT_RTP` con signo), y fija `OD_CLAMP (0x17) = 0x72` (`~2,5 V`).
  7. Llama a `drv2605_idle()` (apaga `RTP_INPUT`, pone `STANDBY`, baja `P0.07 = 0` y suspende `TWIM0`). Si `drv2605_idle()` triunfa, marca `haptics_ready = true` y retorna `0`.
- **Efectos sobre arranque**: No es bloqueante para la vida del producto si falla (`main()` registra el fallo en `DIAG_INIT_HAPTIC` — dejando la máscara inicial p. ej. en `0x17` en lugar de `0x1F` — y continúa operando BLE/emergencias sin vibración). Latencia en arranque normal exitoso: `~13 ms`. **(a) Implementado**.

#### `haptics_play_with_completion` y `haptics_play` — [`src/haptics.c:617-661`](../../../firmware/src/haptics.c#L617-L661)
- **Firmas**: `int haptics_play_with_completion(enum haptics_pattern pattern, void (*completion)(void))` y `void haptics_play(enum haptics_pattern pattern)`
- **Validaciones y prioridad de gestos críticos**:
  1. Notifica a `haptics_test_indicator_request(pattern != HAPTICS_PATTERN_NONE && atomic_get(&haptics_allowed))` **antes** de validar `haptics_ready`, permitiendo diagnosticar con `LED0` en una `nRF52 DK` sin `DRV2605` conectado.
  2. Si `!haptics_ready` → `-ENODEV`; si `!atomic_get(&haptics_allowed)` → `-EACCES`.
  3. **Protección de callbacks de cierre (`if (pattern_completion && !completion) return -EBUSY;`, líneas 628–630)**: impide que un patrón ordinario (`completion == NULL`, p. ej. un clic o mensaje BLE) cancele y deje huérfano un patrón crítico en curso con callback (`HAPTICS_PATTERN_SUSPEND` o `HAPTICS_PATTERN_FACTORY_RESET`), lo cual de otro modo dejaría bloqueada la máquina `hold_action` en `app_state.c`. En cambio, un nuevo patrón *con* callback (p. ej. pasar de `SUSPEND` a `FACTORY_RESET`) o una llamada previa a `haptics_stop()` sí puede reemplazarlo.
  4. Si `pattern == HAPTICS_PATTERN_NONE`, llama a `haptics_stop()` y retorna `-EINVAL`.
  5. Limpia `pattern_completion = NULL`, cancela síncronamente `haptics_pattern_work` y `haptics_effect_work`, despierta al `DRV2605` con `drv2605_wake()`, configura `active_pattern`, `active_step_index = 0`, `pattern_completion = completion` y agenda `k_work_schedule(&haptics_pattern_work, K_NO_WAIT)` (si devuelve `<= 0`, limpia y retorna `-EIO`).
  6. `haptics_play(pattern)` simplemente invoca `(void)haptics_play_with_completion(pattern, NULL)`. **(a) Implementado**.

#### `haptics_play_effect` — [`src/haptics.c:586-611`](../../../firmware/src/haptics.c#L586-L611)
- **Firma**: `void haptics_play_effect(enum haptics_effect effect)`
- **Comportamiento**: Notifica al indicador de prueba; aborta si `!haptics_ready || !atomic_get(&haptics_allowed) || pattern_completion` (respeta también patrones con callback activo); cancela síncronamente ambos works; ejecuta `drv2605_wake()`, `drv2605_play_effect((uint8_t)effect)` y agenda `haptics_effect_work` a `10 ms` con `effect_poll_count = 0`. **(a) Implementado / (d) Sin llamadores actuales en `src/`**.

#### `haptics_stop`, `haptics_set_allowed`, `haptics_is_ready`, `haptics_diagnostic_start` y `haptics_diagnostic_cancel` — [`src/haptics.c:261-347, 760-833`](../../../firmware/src/haptics.c#L760-L833)
- `void haptics_stop(void)`: Invoca primero `haptics_diagnostic_cancel()`, anula `pattern_completion = NULL`, cancela síncronamente `haptics_pattern_work` y `haptics_effect_work`, y llama a `drv2605_idle()` (o fuerza `P0.07 = 0` si `haptic_enabled` quedó encendido tras un fallo parcial de init).
- `void haptics_set_allowed(bool allowed)`: Guarda localmente `void (*completion)(void) = pattern_completion` **antes** de actualizar `atomic_set(&haptics_allowed, allowed)`. Si `!allowed` (p. ej. caída de batería a Nivel 1 o Nivel 2 en pleno gesto de suspensión o factory reset), detiene el motor con `haptics_stop()` (cancelando también cualquier diagnóstico háptico activo) e **invoca inmediatamente `completion()`** (líneas 782–784) para garantizar que la FSM reciba `EV_HAPTICS_SUSPEND_DONE` / `EV_HAPTICS_FACTORY_DONE`.
- `bool haptics_is_ready(void)`: Retorna `haptics_ready`. **(a) Implementado / (d) Sin llamadores externos**.
- `int haptics_diagnostic_start(uint32_t session, haptics_diagnostic_callback_t callback)` y `void haptics_diagnostic_cancel(void)` (junto con `haptics_diagnostic_work_handler`, `haptics_diagnostic_restore` y `haptics_diagnostic_finish`): Adquiere atómicamente `diagnostic_active` (`atomic_cas`), verifica que `haptics_allowed == 1` y que no haya patrón/efecto activo (`-EBUSY` si no), y agenda `haptics_diagnostic_work` en `k_sys_work_q`. En la primera pasada despierta al `DRV2605` (reintentando `haptics_init()` si `haptics_ready == false`), limpia flags read-to-clear leyendo `STATUS (0x00)`, escribe `MODE = DRV2605_MODE_DIAGNOSTIC (0x06)` y `GO = 1`, y fija `diagnostic_deadline_ms = +2500 ms`. Luego sondea `GO` cada `10 ms`: al bajar `GO == 0`, lee `STATUS` clasificando `HAPTICS_DIAG_ACTUATOR` (`BIT(3) | BIT(0)`), `HAPTICS_DIAG_OVER_TEMP` (`BIT(1)`) o `HAPTICS_DIAG_OK` (`0`), restaura modo `RTP` con `0` drive + `drv2605_idle()` (`haptics_diagnostic_restore()`) e invoca `diagnostic_callback(session, result, status)`. Si se cancela por desconexión, emergencia o `haptics_stop()`, `haptics_diagnostic_cancel()` limpia `diagnostic_active`, cancela síncronamente `haptics_diagnostic_work` y restaura el chip sin emitir callback. **(a) Implementado**.

---

## 3. Indicador Visual de Diagnóstico Háptico (`include/haptics_test_indicator.h` y `src/haptics_test_indicator.c`)

### 3.1 Ficha Integral y Referencia de Funciones

- **Archivos**: [`include/haptics_test_indicator.h`](../../../firmware/include/haptics_test_indicator.h) (líneas 1–11), [`src/haptics_test_indicator.c`](../../../firmware/src/haptics_test_indicator.c) (líneas 1–42), [`Kconfig`](../../../firmware/Kconfig#L5-L11) y [`CMakeLists.txt`](../../../firmware/CMakeLists.txt).
- **1–4. Responsabilidad y Compilación Condicional**: Módulo auxiliar de banco que emite un pulso visual de `200 ms` sobre el alias Devicetree `led0` cada vez que se solicita una acción háptica permitida por la política de batería, aun cuando no exista un `DRV2605` físico conectado.
  - Controlado por `CONFIG_JOYA_HAPTICS_TEST_INDICATOR` (`default n`, `depends on BOARD_NRF52DK_NRF52832 && GPIO`).
  - **En producción (`joya_nrf52/nrf52832`)**: la opción Kconfig es inalcanzable (`n`), `CMakeLists.txt` excluye `src/haptics_test_indicator.c` de la compilación (`target_sources_ifdef`) y `haptics_test_indicator.h` reemplaza la llamada por `#define haptics_test_indicator_request(battery_allows) do { } while (0)` (**coste cero en Flash, cero en RAM y cero ciclos de CPU**).
  - Si se habilita sin un alias `led0` con `status = "okay"`, falla en compilación con `#error "Haptic diagnostic requires an enabled led0 alias"` ([`src/haptics_test_indicator.c:8-10`](../../../firmware/src/haptics_test_indicator.c#L8-L10)).
- **11–12. Estado estático (solo cuando `CONFIG_JOYA_HAPTICS_TEST_INDICATOR=y`)**: `test_led` (`gpio_dt_spec` sobre `DT_ALIAS(led0)`), `test_led_ready` (`bool`), `test_led_off_work` (`k_work_delayable`).
- **Funciones**:
  - `static void test_led_off(struct k_work *work)` ([`src/haptics_test_indicator.c:15-19`](../../../firmware/src/haptics_test_indicator.c#L15-L19)): Ejecutada en `k_sys_work_q` a los `200 ms`; apaga `test_led` con `gpio_pin_set_dt(&test_led, 0)`.
  - `void haptics_test_indicator_request(bool battery_allows)` ([`src/haptics_test_indicator.c:23-42`](../../../firmware/src/haptics_test_indicator.c#L23-L42)): Si `!battery_allows`, retorna sin tocar el LED. En la primera llamada válida realiza inicialización perezosa (*lazy init*) del GPIO con `GPIO_OUTPUT_INACTIVE` y fija `test_led_ready = true`. Activa `gpio_pin_set_dt(&test_led, 1)` y reprograma `test_led_off_work` a `K_MSEC(200)` (apagando inmediatamente el pin si `k_work_reschedule` devuelve `< 0`). **(a) Implementado** (diagnóstico de placa de desarrollo).

---

## 4. Subsistema de Monitoreo de Batería (`include/battery.h` y `src/battery.c`)

### 4.1 Ficha Integral del Módulo

- **Archivos**: [`include/battery.h`](../../../firmware/include/battery.h) (líneas 1–40) y [`src/battery.c`](../../../firmware/src/battery.c) (líneas 1–385).
- **1. Responsabilidad**: Adquisición analógica de la tensión `VBAT` mediante el periférico `SAADC` del `nRF52832` (`AIN7` / `P0.31`) a través de un divisor resistivo externo (`120 kΩ / 82 kΩ`), reconstrucción aritmética redondeada en milivoltios, clasificación con histéresis direccional ascendente (`+50 mV`), filtrado antirrebote estadístico mediante ventana de **6 muestras con mayoría calificada acumulada de 5 votos**, publicación de cambios de nivel confirmados (`EV_BATTERY_NORMAL`, `EV_BATTERY_LEVEL_1`, `EV_BATTERY_LEVEL_2`) hacia la FSM y telemetría periódica o bajo demanda (`0x73`) en mV sobre GATT (`BATTERY_MEASUREMENT`).
- **2. Dependencias**:
  - Headers: `<stdint.h>`, `<errno.h>`, `<string.h>`, `<zephyr/device.h>`, `<zephyr/drivers/adc.h>`, `<zephyr/kernel.h>`, `<zephyr/sys/atomic.h>`, [`"app_state.h"`](../../../firmware/include/app_state.h), [`"ble_driver.h"`](../../../firmware/include/ble_driver.h), [`"haptics.h"`](../../../firmware/include/haptics.h).
  - Devicetree: `ADC_DT_SPEC_GET_BY_NAME(DT_PATH(zephyr_user), battery)` → `&adc` canal `0`: `NRF_SAADC_AIN7` (`P0.31`), `ADC_REF_INTERNAL` (`0,6 V`), `ADC_GAIN_1_3` (fondo de escala en pin $= 0{,}6\,\text{V} / (1/3) = 1{,}8\,\text{V}$), resolución `12 bits` (`0..4095`), tiempo de adquisición `40 us` (`TACQ = 40 us`, apto para impedancia equivalente de fuente $R_{\text{eq}} = 120\,\text{k}\Omega \parallel 82\,\text{k}\Omega \approx 48{,}71\,\text{k}\Omega$).
- **Constantes y Umbrales ([`include/battery.h:6-20`](../../../firmware/include/battery.h#L6-L20) y [`src/battery.c:15-16`](../../../firmware/src/battery.c#L15-L16))**:
  - `BATTERY_MONITOR_INTERVAL_MS = 60000` (`60 s` en régimen estacionario).
  - `BATTERY_VERIFY_INTERVAL_MS = 10000` (`10 s` entre las 6 muestras de verificación ante sospecha de cambio de nivel).
  - `BATTERY_VERIFY_SAMPLES = 6`, `BATTERY_VERIFY_MIN_VOTES = 5` (mayoría 5/6).
  - `BATTERY_RECHECK_INTERVAL_MS = 1000` (`1 s` entre muestras para `battery_request_recheck()`).
  - `BATTERY_LEVEL_1_MV = 3500` *(con comentario `//3000` en línea 13; `3000`/`2900` comentados en L16–17)* y `BATTERY_LEVEL_2_MV = 3400` *(con comentario `//2900` en línea 14)*, `BATTERY_HYSTERESIS_MV = 50`.
  - **Umbrales efectivos en `v2.4.0`**: el binario compilado aplica **`3500 mV` (Nivel 1)** y **`3400 mV` (Nivel 2)**, con recuperación ascendente en **`> 3550 mV`** y **`> 3450 mV`** respectivamente.
  - Factor del divisor resistivo (`BATTERY_R_TOP_KOHM = 120`, `BATTERY_R_BOTTOM_KOHM = 82`):
    $$V_{\text{BAT\_max\_ADC}} = 1800\,\text{mV} \times \frac{120 + 82}{82} \approx 4434\,\text{mV}$$
    cubriendo sin saturación todo el rango Li-Po / Li-Ion (`2,50 V .. 4,20 V`, e incluso `4,35 V` HV) y monedas `CR2032` (`2,0 V .. 3,3 V`). **(e) Pendiente de esquemático externo**: si el divisor `120 kΩ + 82 kΩ = 202 kΩ` está conectado permanentemente entre `VBAT` y `GND` sin MOSFET de corte, drena de forma continua $I_{\text{div}} = V_{\text{BAT}} / 202\,\text{k}\Omega \approx 18{,}3\,\mu\text{A}$ a `3,7 V`.

```mermaid
stateDiagram-v2
    [*] --> UNKNOWN: Arranque (confirmed_level = -1)
    UNKNOWN --> NORMAL: 5/6 muestras > 3500 mV (EV_BATTERY_NORMAL)
    UNKNOWN --> LEVEL_1: 5/6 muestras en L1+L2 y <5 en L2 (EV_BATTERY_LEVEL_1)
    UNKNOWN --> LEVEL_2: 5/6 muestras <= 3400 mV (EV_BATTERY_LEVEL_2)

    NORMAL --> LEVEL_1: 5/6 muestras <= 3500 mV (y <5 <= 3400 mV)
    NORMAL --> LEVEL_2: 5/6 muestras <= 3400 mV

    LEVEL_1 --> LEVEL_2: 5/6 muestras <= 3400 mV
    LEVEL_1 --> NORMAL: 5/6 muestras > 3550 mV (+50 mV histeresis)

    LEVEL_2 --> LEVEL_1: 5/6 muestras > 3450 mV (N+L1 >= 5, N < 5)
    LEVEL_2 --> NORMAL: 5/6 muestras > 3550 mV (N >= 5)
```

- **3–4. Inventario de Funciones y Estado de Uso en `v2.4.0`**:
  - **API pública activa**: `battery_init()`, `battery_get_voltage_mv()` (llamada en `main`, en `battery_monitor_work` y bajo demanda en `fsm_thread_id` al recibir `0x73`), `battery_monitor_start()`.
  - **API pública implementada pero NO invocada por ningún módulo en `v2.4.0` (d)**: `battery_monitor_stop()`, `battery_get_last_voltage_mv()`, `battery_request_recheck()`, `battery_get_recheck_level()` (junto con `EV_BATTERY_RECHECK_DONE`, que `process_event()` descarta inmediatamente con `return;` en [`src/app_state.c:536-538`](../../../firmware/src/app_state.c#L536-L538)).
  - **Funciones internas (`static`)**: `battery_classify`, `votes_at_or_below`, `votes_at_or_above`, `battery_event_for_level`, `battery_finish_verification`, `battery_monitor_work_handler`.
- **11–12 & 16. Estado interno y Concurrencia**:
  - `initialized`, `last_valid`, `last_voltage_mv` (`atomic_t`): lecturas lock-free en `O(1)`.
  - `battery_monitor_lock` (`struct k_mutex`, `20 B` en `k_mutex_area`): protege `monitoring`, `verifying`, `recheck_requested`, `recheck_level`, `monitor_generation`, `verification_count`, `votes[3]` y `confirmed_level`.
  - **Patrón de exclusión mutua con contador de generación (`monitor_generation`)**: En `battery_monitor_work_handler` ([`src/battery.c:219-239`](../../../firmware/src/battery.c#L219-L239)), el handler toma `battery_monitor_lock`, captura `generation = monitor_generation` y `was_verifying = verifying`, **libera el mutex antes de llamar a `battery_get_voltage_mv()`** (evitando retener `battery_monitor_lock` durante la conversión SAADC bloqueante) y luego readquiere el mutex verificando `!monitoring || generation != monitor_generation`. Si otro hilo ejecutó `battery_monitor_stop()` o `battery_request_recheck()` durante la lectura ADC, la muestra en vuelo queda invalidada limpiamente sin corromper la nueva ronda de votos. Del mismo modo, `ble_send_battery_measurement(voltage_mv)` se invoca **fuera** de `battery_monitor_lock` (línea 302), impidiendo cualquier inversión de orden de bloqueo con `conn_mutex` de `ble_driver.c`.

### 4.2 Referencia Función por Función (`src/battery.c`)

#### `battery_init` — [`src/battery.c:45-72`](../../../firmware/src/battery.c#L45-L72) (prototipo en [`include/battery.h:19`](../../../firmware/include/battery.h#L19))
- **Firma**: `int battery_init(void)`
- **Comportamiento**:
  1. Idempotente vía `atomic_get(&initialized)`.
  2. Comprueba `device_is_ready(battery_adc.dev)` (`-ENODEV` si falla) y configura el canal con `adc_channel_setup_dt(&battery_adc)`.
  3. Marca `atomic_set(&initialized, 1)`.
  4. **Habilitación temprana de háptica**: Toma una única lectura inmediata `battery_get_voltage_mv(&voltage_mv)`; si tiene éxito y `voltage_mv > BATTERY_LEVEL_1_MV` (`> 3500 mV`), invoca `haptics_set_allowed(true)` (líneas 67–70) sin modificar `confirmed_level` ni emitir eventos FSM. Así, si la usuaria interactúa con el botón durante los primeros 60 s del arranque antes de que concluya la primera verificación de 6 muestras, dispone ya de vibración háptica si la batería está sana. Contexto: `main()`. **(a) Implementado**.

#### `battery_get_voltage_mv` — [`src/battery.c:74-107`](../../../firmware/src/battery.c#L74-L107) (prototipo en [`include/battery.h:22`](../../../firmware/include/battery.h#L22))
- **Firma**: `int battery_get_voltage_mv(int32_t *voltage_mv)`
- **Parámetros, Retorno y Errores**: `voltage_mv` puntero de salida (`-EINVAL` si `NULL`; `-EACCES` si `!initialized`; error negativo de `adc_read_dt` o `adc_raw_to_millivolts_dt`).
- **Cálculo exacto y prevención de sesgo de truncamiento**:
  1. Ejecuta `adc_sequence_init_dt` + `adc_read_dt` sobre `int16_t sample` (`~50–100 us` bloqueando el hilo llamante por semáforo interno del driver `adc_nrfx_saadc`). Nota: en SAADC single-ended del nRF52832 el ruido térmico cerca de `0 V` podría producir una cuenta levemente negativa (`-1`..`-3`), tratada correctamente con signo en `int32_t adc_mv = sample`.
  2. Convierte cuentas crudas a mV en el pin con `adc_raw_to_millivolts_dt(&battery_adc, &adc_mv)`.
  3. Invierte el divisor resistivo redondeando al entero más cercano mediante suma de media unidad del denominador (`82 / 2 = 41`):
     $$\text{voltage\_mv} = \left\lfloor \frac{\text{adc\_mv} \times (120 + 82) + 41}{82} \right\rfloor = \left\lfloor \frac{202 \cdot \text{adc\_mv} + 41}{82} \right\rfloor$$
     Sin overflow en `int32_t` (para `adc_mv = 1800`, el numerador vale `363.641`, muy lejos de $2^{31}-1$). **(a) Implementado**.

#### `battery_classify` — [`src/battery.c:110-130`](../../../firmware/src/battery.c#L110-L130) (`static`)
- **Firma**: `static enum battery_level battery_classify(int32_t voltage_mv)`
- **Precondición**: Llamar bajo `battery_monitor_lock` (lee `confirmed_level`).
- **Lógica de histéresis asimétrica**:
  - Evalúa primero el umbral crítico: retorna `BATTERY_STATE_LEVEL_2` si `voltage_mv <= 3400 + (confirmed_level >= BATTERY_STATE_LEVEL_2 ? 50 : 0)` (es decir, `<= 3400 mV` al caer, pero exige `> 3450 mV` para salir de `LEVEL_2`).
  - Luego evalúa el umbral bajo: retorna `BATTERY_STATE_LEVEL_1` si `voltage_mv <= 3500 + (confirmed_level >= BATTERY_STATE_LEVEL_1 ? 50 : 0)` (es decir, `<= 3500 mV` al caer desde `NORMAL`, pero exige `> 3550 mV` para recuperarse a `NORMAL` tanto desde `LEVEL_1` como desde `LEVEL_2`).
  - En caso contrario retorna `BATTERY_STATE_NORMAL`. **(a) Implementado**.

#### `votes_at_or_below`, `votes_at_or_above` y `battery_event_for_level` — [`src/battery.c:132-164`](../../../firmware/src/battery.c#L132-L164) (`static`)
- `votes_at_or_below(level)`: Suma `votes[level .. BATTERY_STATE_LEVEL_2]`. Permite que una muestra aún más grave (`LEVEL_2`) cuente también a favor de degradar al menos a `LEVEL_1` (p. ej. 3 muestras `LEVEL_1` + 2 muestras `LEVEL_2` suman `5 >= 5` para confirmar `LEVEL_1`, evitando quedar ciegos en `NORMAL` cuando la batería cae rápido cruzando ambos umbrales durante la ventana de 60 s).
- `votes_at_or_above(level)`: Suma `votes[BATTERY_STATE_NORMAL .. level]`. Permite que en recuperación desde `LEVEL_2`, una mezcla como 3 muestras `NORMAL` + 2 muestras `LEVEL_1` sume `5 >= 5` para subir al menos a `LEVEL_1`.
- `battery_event_for_level(level)`: Mapea `LEVEL_2 -> EV_BATTERY_LEVEL_2`, `LEVEL_1 -> EV_BATTERY_LEVEL_1`, `NORMAL -> EV_BATTERY_NORMAL`. **(a) Implementado**.

#### `battery_finish_verification` — [`src/battery.c:166-208`](../../../firmware/src/battery.c#L166-L208) (`static`)
- **Firma**: `static void battery_finish_verification(void)`
- **Comportamiento**:
  1. Evalúa primero empeoramientos (`level` de `LEVEL_2` hacia abajo hasta `> confirmed_level` y `>= LEVEL_1`) usando `votes_at_or_below(level) >= 5`.
  2. Si no hubo empeoramiento, evalúa recuperaciones (`level` de `NORMAL` hacia arriba hasta `< confirmed_level`) usando `votes_at_or_above(level) >= 5`.
  3. Caso especial de arranque (`confirmed_level == BATTERY_STATE_UNKNOWN`, líneas 192–195): si `votes[BATTERY_STATE_NORMAL] >= 5`, fija `next = BATTERY_STATE_NORMAL`.
  4. Si `next != UNKNOWN && next != confirmed_level`, intenta `add_event(battery_event_for_level(next))`: **solo actualiza `confirmed_level = next` si `add_event` devolvió `0`** (líneas 205–207). Si `event_queue` estaba llena, conserva el `confirmed_level` previo para que la siguiente muestra periódica re-detecte la discrepancia y reintente publicar el evento en lugar de perder la transición para siempre. **(a) Implementado**.

#### `battery_monitor_work_handler` — [`src/battery.c:210-304`](../../../firmware/src/battery.c#L210-L304) (`static`)
- **Firma**: `static void battery_monitor_work_handler(struct k_work *work)`
- **Flujo temporal completo (por qué el arranque tarda ~60 s en confirmar batería)**:
  1. En `t = 0 s`, `battery_monitor_start()` agenda `battery_monitor_work` con `K_NO_WAIT` y `verifying = false`.
  2. La ejecución en `t = 0 s` toma **1 muestra exploratoria**; como `confirmed_level == -1 (UNKNOWN)` y `battery_classify(voltage_mv)` devuelve `0, 1` o `2` (`!= -1`), entra en la rama `else if` (línea 284): activa `verifying = true`, pone `verification_count = 0`, limpia `votes` (**esa primera muestra exploratoria no se contabiliza como voto**) y reprograma `battery_monitor_work` a `10 s`.
  3. En `t = 10, 20, 30, 40, 50, 60 s` (`was_verifying == true`), acumula las **6 muestras de verificación** (`verification_count` pasa de `1` a `6`). Nótese que si `battery_get_voltage_mv` fallase en una muestra (`err < 0`), `verification_count` se incrementa igualmente sin sumar voto (exigiendo que al menos 5 de los 6 intentos sean lecturas válidas concordantes).
  4. En `t = 60 s` (`verification_count == 6`), ejecuta `battery_finish_verification()` (publicando el primer `EV_BATTERY_*` que habilita el auto-advertising diferido `boot_reconnect_pending` en `app_state.c`), resuelve si había `recheck_requested`, baja `verifying = false` y pasa a cadencia estacionaria de `60000 ms`.
  5. Finalmente, fuera del mutex, si `err == 0` invoca `ble_send_battery_measurement(voltage_mv)` (emitiendo notificación de 2 bytes LE si hay sesión autenticada suscripta). Contexto: `k_sys_work_q`. **(a) Implementado**.

#### `battery_monitor_start`, `battery_monitor_stop`, `battery_get_last_voltage_mv`, `battery_request_recheck` y `battery_get_recheck_level` — [`src/battery.c:306-385`](../../../firmware/src/battery.c#L306-L385)
- `int battery_monitor_start(void)` (líneas 306–325): Requiere `initialized == 1` (`-EACCES` si no). Bajo mutex, si `!monitoring`, activa `monitoring = true`, incrementa `monitor_generation++`, resetea `verifying = false`, `verification_count = 0` y agenda `battery_monitor_work` con `K_NO_WAIT`. **(a) Implementado**.
- `int battery_monitor_stop(void)` (líneas 328–341): Bajo mutex, limpia `monitoring = false`, incrementa `monitor_generation++`, resetea banderas de verificación/recheck y llama a `k_work_cancel_delayable(&battery_monitor_work)`. **(d) API pública no invocada actualmente**.
- `int battery_get_last_voltage_mv(int32_t *voltage_mv)` (líneas 344–355): Devuelve `-EINVAL` si `NULL`, `-ENODATA` si `last_valid == 0`, o `0` copiando `atomic_get(&last_voltage_mv)`. **(d) API pública no invocada actualmente**.
- `int battery_request_recheck(void)` (líneas 357–375): Si `!monitoring`, devuelve `-EACCES`; si está activo, incrementa `monitor_generation++`, fuerza `verifying = true`, `recheck_requested = true`, `recheck_level = UNKNOWN`, `verification_count = 0`, `memset(votes, 0)` y reprograma `battery_monitor_work` con `K_NO_WAIT` (tomando 6 muestras a intervalos de `1000 ms`, total `~5 s`, tras lo cual encola `EV_BATTERY_RECHECK_DONE`). **(d) API pública no invocada actualmente**.
- `int battery_get_recheck_level(void)` (líneas 377–385): Lee `recheck_level` bajo mutex; retorna `0`, `1` o `2`, o `-ENODATA` si es `BATTERY_STATE_UNKNOWN`. **(d) API pública no invocada actualmente**.

---

## 5. Subsistema de Persistencia en Flash (`include/flash_memory.h` y `src/flash_memory.c`)

### 5.1 Ficha Integral del Módulo

- **Archivos**: [`include/flash_memory.h`](../../../firmware/include/flash_memory.h) (líneas 1–66) y [`src/flash_memory.c`](../../../firmware/src/flash_memory.c) (líneas 1–366).
- **1. Responsabilidad**: Caché autoritativo en SRAM y persistencia transaccional tolerante a fallos sobre el subsistema `Settings` / `NVS` de Zephyr (`storage_partition`, `0x0007A000..0x00080000`, `24 KiB` = 6 sectores físicos de `4096 B`) para las claves no volátiles del producto bajo el árbol `"joya"`: `joya/app_id`, `joya/emergency`, `joya/routine_event` y `joya/name` (más el ignorado compatible en carga y borrado en factory reset de la clave legada `joya/routine`). Implementa la política **RAM-first** (actualización inmediata en RAM con degradación controlada retornando `1` si la Flash falla) y vincula el evento de rutina pendiente al propietario actual (`pending_routine_owner`, marcador `0xA2`).
- **2. Dependencias**:
  - Headers: `<stdint.h>`, `<stdbool.h>`, `<stddef.h>`, `<string.h>`, `<zephyr/settings/settings.h>`, [`"app_comm.h"`](../../../firmware/include/app_comm.h), [`"emergency_phase.h"`](../../../firmware/include/emergency_phase.h), [`"diagnostics.h"`](../../../firmware/include/diagnostics.h).
  - Registro estático en linker section `settings_handler_static_area`: `SETTINGS_STATIC_HANDLER_DEFINE(joya, "joya", NULL, app_settings_set, NULL, NULL)` ([`src/flash_memory.c:147`](../../../firmware/src/flash_memory.c#L147)).
- **Esquema Físico de Claves en `Settings/NVS`**:

| Clave NVS | Tamaño payload | Formato binario | Valor RAM por defecto | Reglas de integridad en `app_settings_set` y guardado |
|---|---|---|---|---|
| `joya/app_id` | `16 B` | `uint8_t[16]` opaco *(ej. sintético de test: `00 01 .. 0F`)* | `16` bytes en `0x00` (`is_app_id_empty() == true`) | Exige `len == 16`. |
| `joya/emergency` | `1 B` | `uint8_t` (`0`=`NONE`, `1`=`PENDING_ACK`, `2`=`ACKED`) | `EMERGENCY_NONE` (`0`) | Exige `len == 1` y `stored <= 2` vía `emergency_phase_decode()`. Retrocompatible con el `bool` (`0`/`1`) de versiones previas. |
| `joya/routine_event` | `1 B` o `17 B` | Tombstone `1 B` (`0x00`) o registro `17 B`: `[0xA2, owner_app_id[16]]` | `false` (`pending_routine_owner` = ceros) | Exige `(len == 1 && clear == 0)` o `(len == 17 && record[0] == 0xA2)`. En `storage_init()` se descarta en RAM si no hay `APP_ID`, si hay emergencia activa (marcando `pending_routine_dirty = true`) o si `owner != joya_app_id`. |
| `joya/routine` *(legada)* | *(cualquiera)* | Ignorado en `settings_load()` | — | `app_settings_set` retorna `0` sin leer ni reescribir Flash; se elimina únicamente en `storage_factory_reset()`. |
| `joya/name` | `1..32 B` | Cadena C terminada en `'\0'` (`"Joya"` o `"Joya de <sufijo>"`) | `"Joya"` (`5 B` con `'\0'`) | Exige `1 <= len <= 32`, `temp[len-1] == '\0'` y `strlen(temp) == len - 1` (sin NULs embebidos). |

- **11–12. Variables globales/estáticas y hallazgos de auditoría ([`src/flash_memory.c:4-12`](../../../firmware/src/flash_memory.c#L4-L12))**:
  - `uint8_t joya_app_id[SIZE_APP_ID] = {0};` (línea 4): **Observación de encapsulamiento**: carece del calificador `static`, por lo que exporta el símbolo `joya_app_id` (`16 B` en `.bss`) en la tabla global del ELF, aunque todos los demás módulos acceden correctamente mediante `storage_get_app_id()`.
  - `static emergency_phase_t joya_emergency_phase = EMERGENCY_NONE;` (`1 B`/`4 B` en `.bss`).
  - `static bool pending_routine_event;` (`1 B`), `static bool pending_routine_dirty;` (`1 B`), `static uint8_t pending_routine_owner[SIZE_APP_ID];` (`16 B`).
  - `static bool storage_persistent_available = false;` (`1 B`).
  - `static char joya_name[JOYA_NAME_MAX_LEN + 1] = JOYA_ADV_NAME_DEFAULT;` (`32 B` en `datas`).
  - `bool storage_is_persistent_available(void)` ([`src/flash_memory.c:19-21`](../../../firmware/src/flash_memory.c#L19-L21)): **(d) Función pública sin prototipo en `include/flash_memory.h` y sin llamadores en el repositorio**.
- **16. Concurrencia**:
  - El módulo **no posee mutex propio** sobre sus cachés en RAM (`joya_app_id`, `joya_name`, `joya_emergency_phase`, `pending_routine_event`, `pending_routine_dirty`).
  - Casi todas las lecturas/escrituras ocurren desde `main()` (antes de arrancar actividad BLE autenticada) o desde `fsm_thread_id`.
  - **Excepción concurrente relevante**: `on_name_write()` y `on_name_read()` en [`src/ble_driver.c:273-345`](../../../firmware/src/ble_driver.c#L273-L345) se ejecutan en el hilo **`BT_RX`** (`rx_thread_stack`, prioridad cooperativa `-8`) e invocan directamente `storage_save_name()` y `storage_get_name()`, mientras `fsm_thread_id` (prioridad preemptiva `5`) puede leer `storage_get_name()` en `ble_start_setup_advertising(false)` o escribir `joya_name` en `storage_factory_reset()`. Dentro de Zephyr, `settings_save_one()` y `settings_delete()` sí adquieren internamente `settings_lock` (mutex de Zephyr), serializando las operaciones NVS en Flash.

```mermaid
flowchart TD
    CALL["storage_save_pending_routine_event(pending)"] --> DEDUP{"pending == pending_routine_event y !pending_routine_dirty?"}
    DEDUP -->|"Sí (idempotente, 0 escrituras Flash)"| OK0["Retorna 0"]
    DEDUP -->|"No"| RAM["Actualiza RAM: pending_routine_event = pending (y pending_routine_owner si true)"]
    RAM --> AVAIL{"storage_persistent_available?"}
    AVAIL -->|"No"| ERR0["Retorna 1"]
    AVAIL -->|"Sí"| NVS["settings_save_one('joya/routine_event', record, 1 B [0x00] o 17 B [0xA2, app_id])"]
    NVS --> RES{"ret == 0?"}
    RES -->|"Sí"| OK1["pending_routine_dirty = false; Retorna 0"]
    RES -->|"No"| ERR1["pending_routine_dirty = true; DIAG_ERROR_FLASH_WRITE; Retorna 1"]
```

### 5.2 Referencia Función por Función (`src/flash_memory.c`)

#### `app_settings_set` — [`src/flash_memory.c:36-128`](../../../firmware/src/flash_memory.c#L36-L128) (`static`)
- **Firma**: `static int app_settings_set(const char *name, size_t len, settings_read_cb read_cb, void *cb_arg)`
- **Contexto**: Invocada síncronamente por `settings_load()` durante `storage_init()` en el hilo `main`.
- **Validaciones estrictas clave por clave**:
  - `"app_id"` (líneas 42–58): exige `!next` (sin subniveles) y `len == 16`; lee directo en `joya_app_id`; exige `rc == 16`.
  - `"emergency"` (líneas 61–76): exige `!next` y `len == 1`; lee `uint8_t stored`; valida con `emergency_phase_decode(stored, &joya_emergency_phase)` (`0..2`), rechazando con `-EINVAL` cualquier byte corrupto `>= 3`.
  - `"routine"` (líneas 78–81): ignora silenciosamente (`return 0;`) cualquier registro legado escrito por firmwares `<= v2.3.3` sin tocar Flash.
  - `"routine_event"` (líneas 83–98): acepta únicamente `len == 1` con `clear == 0` (`pending_routine_event = false`) o `len == 17` con `record[0] == 0xA2` (`pending_routine_event = true` y copia `pending_routine_owner` de `16 B`).
  - `"name"` (líneas 101–125): exige `1 <= len <= 32`, lee primero en buffer temporal en stack `char temp[32]`, comprueba `temp[len - 1] == '\0'` y `strlen(temp) == len - 1` antes de copiar a `joya_name`.
  - Cualquier otra subclave retorna `-ENOENT` (línea 127).
- **Efecto sobre `storage_init`**: Si `app_settings_set` devuelve un código negativo en cualquier clave, `settings_load()` propaga el error y `storage_init()` restaura **todos** los valores por defecto en RAM y reporta `DIAG_ERROR_SETTINGS_LOAD` (`0xE2`). **(a) Implementado**.

#### `storage_init` — [`src/flash_memory.c:153-203`](../../../firmware/src/flash_memory.c#L153-L203) (prototipo en [`include/flash_memory.h:25`](../../../firmware/include/flash_memory.h))
- **Firma**: `int storage_init(void)`
- **Secuencia paso a paso**:
  1. Fija `storage_persistent_available = false` y carga valores seguros en RAM (`joya_app_id = 0`, `joya_emergency_phase = EMERGENCY_NONE`, `pending_routine_event = false`, `pending_routine_dirty = false`, `pending_routine_owner = 0`, `joya_name = "Joya"`).
  2. Ejecuta `settings_subsys_init()` (monta NVS sobre `storage_partition` ajustando a 6 sectores de `4 KiB`); si falla, retorna `err` manteniendo modo solo-RAM.
  3. Ejecuta `settings_load()`; si falla, emite `diagnostics_report_error(DIAG_ERROR_SETTINGS_LOAD)`, limpia de nuevo todas las variables RAM para descartar cargas parciales y retorna `err`.
  4. Marca `storage_persistent_available = true`.
  5. **Saneamiento post-carga en RAM de `joya/routine_event` (líneas 194–200)**: Si `memcmp(pending_routine_owner, joya_app_id, 16) != 0`, `is_app_id_empty()` o `is_in_emergency()`, limpia `pending_routine_event = false` en RAM sin reescribir Flash en cada arranque (marcando `pending_routine_dirty = true` si coexistía con emergencia para forzar escritura la próxima vez que se limpie). **(a) Implementado**.

#### `storage_save_pending_routine_event` — [`src/flash_memory.c:245-265`](../../../firmware/src/flash_memory.c#L245-L265) (prototipo en [`include/flash_memory.h:46`](../../../firmware/include/flash_memory.h))
- **Firma**: `int storage_save_pending_routine_event(bool pending)`
- **Parámetros, Retorno y Errores**:
  - `pending`: `false` (tombstone `1 B` `0x00`) o `true` (registro `17 B` `[0xA2, joya_app_id[0..15]]`).
  - Retorna `0` (éxito en RAM + Flash, o deduplicación sin escritura Flash cuando `pending == pending_routine_event && !pending_routine_dirty`), o **`1` positivo** (RAM actualizada pero Flash no disponible o `settings_save_one` falló, marcando `pending_routine_dirty = true` y emitiendo `DIAG_ERROR_FLASH_WRITE`). **(a) Implementado**.

#### `storage_save_app_id` — [`src/flash_memory.c:218-238`](../../../firmware/src/flash_memory.c#L218-L238) (prototipo en [`include/flash_memory.h:32`](../../../firmware/include/flash_memory.h))
- **Firma**: `int storage_save_app_id(const uint8_t* new_app_id)`
- **Comportamiento**: Actualiza `joya_app_id` en RAM primero y persiste `settings_save_one("joya/app_id", joya_app_id, 16)` (retornando `0`, o `1` + `DIAG_ERROR_FLASH_WRITE` si falla Flash). **(a) Implementado**.

#### `storage_save_emergency_phase` — [`src/flash_memory.c:267-290`](../../../firmware/src/flash_memory.c#L267-L290) (prototipo en [`include/flash_memory.h:41`](../../../firmware/include/flash_memory.h))
- **Firma**: `int storage_save_emergency_phase(emergency_phase_t phase)`
- **Comportamiento**: Valida `phase` $\in \{\text{NONE}, \text{PENDING\_ACK}, \text{ACKED}\}$ (`-EINVAL` si no), actualiza `joya_emergency_phase = phase` en RAM y persiste `uint8_t stored = (uint8_t)phase` en `"joya/emergency"` (`0` éxito, `1` fallo no crítico en Flash). **(a) Implementado**.

#### `storage_save_name` — [`src/flash_memory.c:292-321`](../../../firmware/src/flash_memory.c#L292-L321) (prototipo en [`include/flash_memory.h:19`](../../../firmware/include/flash_memory.h))
- **Firma**: `int storage_save_name(const char *name)`
- **Comportamiento**: Valida `name != NULL` y `1 <= strnlen(name, 32) <= 31` (`-EINVAL` si falla). Copia `len + 1` bytes (incluyendo `'\0'`) a `joya_name` en RAM y persiste `settings_save_one("joya/name", joya_name, len + 1)` (`0` éxito, `1` fallo Flash). **Atención sobre contexto de stack**: cuando se invoca desde `on_name_write()` ([`src/ble_driver.c:312`](../../../firmware/src/ble_driver.c#L312)), corre sobre `rx_thread_stack` (`BT_RX`, `1200 B` sin MPU), ejecutando toda la pila `settings_save_one` → `nvs_write` → potencial `nvs_gc` (analizado en detalle en [22_resources_performance.md](../22_resources_performance.md)). **(a) Implementado**.

#### `storage_factory_reset` — [`src/flash_memory.c:327-366`](../../../firmware/src/flash_memory.c#L327-L366) (prototipo en [`include/flash_memory.h:38`](../../../firmware/include/flash_memory.h))
- **Firma**: `int storage_factory_reset(void)`
- **Orden transaccional deliberado**:
  1. Limpia incondicionalmente en RAM `joya_app_id`, `joya_emergency_phase = EMERGENCY_NONE`, `pending_routine_event = false`, `pending_routine_dirty = false` y `joya_name = "Joya"`.
  2. Si `!storage_persistent_available`, retorna `1`.
  3. Intenta borrar **las 5 claves** en NVS aunque falle alguna intermedia: `"joya/routine"` (purga del registro legado), `"joya/routine_event"`, `"joya/app_id"`, `"joya/emergency"` y `"joya/name"`.
  4. Retorna `0` solo si las 5 eliminaciones NVS triunfaron; si retorna `1`, `factory_reset_and_reboot()` ([`src/app_state.c:121-130`](../../../firmware/src/app_state.c#L121-L130)) cancela el `sys_reboot` y permanece en `suspended_idle` para evitar resucitar credenciales cuya eliminación en Flash falló. **(a) Implementado**.

#### Accesores de lectura rápida (`O(1)`, sin acceso a Flash)
- `const char *storage_get_name(void)` ([`src/flash_memory.c:15-17`](../../../firmware/src/flash_memory.c#L15-L17)): retorna puntero a `joya_name`.
- `bool storage_is_persistent_available(void)` ([`src/flash_memory.c:19-21`](../../../firmware/src/flash_memory.c#L19-L21)): retorna `storage_persistent_available` *(d: sin prototipo en `.h`, no usada)*.
- `const uint8_t* storage_get_app_id(void)` ([`src/flash_memory.c:23-25`](../../../firmware/src/flash_memory.c#L23-L25)): retorna `joya_app_id`.
- `bool is_in_emergency(void)` ([`src/flash_memory.c:135-137`](../../../firmware/src/flash_memory.c#L135-L137)): retorna `joya_emergency_phase != EMERGENCY_NONE` (`true` tanto en `PENDING_ACK` como en `ACKED`).
- `emergency_phase_t storage_get_emergency_phase(void)` ([`src/flash_memory.c:139-141`](../../../firmware/src/flash_memory.c#L139-L141)): retorna `joya_emergency_phase`.
- `bool storage_get_pending_routine_event(void)` ([`src/flash_memory.c:240-243`](../../../firmware/src/flash_memory.c#L240-L243)): retorna `pending_routine_event`.
- `bool is_app_id_empty(void)` ([`src/flash_memory.c:205-208`](../../../firmware/src/flash_memory.c#L205-L208)): compara `memcmp(joya_app_id, zeros, 16) == 0` contra un arreglo `static const uint8_t zeros[16]` en `.rodata`.

---

## 6. Supervisor de Watchdog Hardware (`include/wdt_guard.h` y `src/wdt_guard.c`)

### 6.1 Ficha Integral del Módulo

- **Archivos**: [`include/wdt_guard.h`](../../../firmware/include/wdt_guard.h) (líneas 1–14) y [`src/wdt_guard.c`](../../../firmware/src/wdt_guard.c) (líneas 1–128).
- **1. Responsabilidad**: Configuración irreversible en arranque y alimentación supervisada del periférico hardware `NRF_WDT0` (`30 s` de ventana), condicionando cada recarga (`wdt_feed`) a tres invariantes de salud de la aplicación: (i) inicialización completa de `main()` (`main_ready == 1`), (ii) ausencia de bloqueo en un handler de la FSM por más de `15 s` (`fsm_processing`), y (iii) ausencia de inanición de `event_queue` no vacía sin incremento de `fsm_progress` durante más de `15 s`, además de una estrategia anti-bucle de reinicios cuando un WDT heredado tiene registros incompatibles.
- **2. Dependencias**: `<stdbool.h>`, `<zephyr/device.h>`, `<zephyr/drivers/watchdog.h>`, `<zephyr/kernel.h>`, `<zephyr/sys/atomic.h>`, `<hal/nrf_wdt.h>`, [`"app_state.h"`](../../../firmware/include/app_state.h) (`app_state_pending_events()`). Kconfig: `CONFIG_WATCHDOG=y`, `CONFIG_WDT_NRFX_NO_IRQ=y` (ahorra código/RAM de ISR ya que `callback = NULL` y el vencimiento resetea directamente el SoC).
- **Parámetros Temporales y Registros Hardware ([`src/wdt_guard.c:10-15, 25-30`](../../../firmware/src/wdt_guard.c#L10-L30))**:
  - `WDT_TIMEOUT_MS = 30000U`, `GUARD_INTERVAL_MS = 10000U`, `FSM_STALL_MS = 15000U`.
  - `WDT_CRV_TICKS = ((uint64_t)30000 * 32768ULL) / 1000ULL = 983040` (`0x0F0000`). En el silicio `nRF52832`, el período real hasta el reset hardware es:
    $$T_{\text{WDT}} = \frac{\text{CRV} + 1}{32\,768\,\text{Hz}} = \frac{983\,041}{32\,768} \approx 30{,}0000305\,\text{s}$$
    con una tolerancia de $\pm 500\,\text{ppm}$ del oscilador `LFCLK RC` calibrado (`\pm 15 ms`).
  - `NRF_WDT->RREN == 1U`: habilitado únicamente el canal de recarga `RR[0]` (`0x6E524635` al hacer feed).
  - `NRF_WDT->CONFIG == WDT_CONFIG_SLEEP_Msk` (`0x01`): bit `0` (`SLEEP = 1`, el contador **sigue corriendo mientras la CPU duerme en `WFE`/`System ON Idle`**) y bit `3` (`HALT = 0`, el contador **se pausa cuando un depurador SWD detiene el núcleo**).
- **Compatibilidad con `MCUboot`**: Una vez iniciado `NRF_WDT0` (`TASKS_START = 1`), solo un Power-On Reset, Brownout Reset, Pin Reset o el propio Watchdog Reset pueden detenerlo; un `NVIC_SystemReset()` / `sys_reboot(SYS_REBOOT_COLD)` **mantiene el `WDT0` corriendo** durante el reinicio y durante la ejecución de `MCUboot` (incluso durante un swap `SWAP_USING_MOVE` de cientos de milisegundos o varios segundos). Por ello `MCUboot` compila con `CONFIG_BOOT_WATCHDOG_FEED=y` y `CONFIG_BOOT_WATCHDOG_FEED_NRFX_WDT=y`, alimentando `RR[0]` mientras valida o intercambia imágenes, y al saltar de nuevo a `main()`, `wdt_guard_init()` verifica `wdt_registers_match()` y reutiliza limpiamente la configuración existente.

```mermaid
sequenceDiagram
    participant MAIN as main() (Prio 0)
    participant FSM as fsm_thread_id (Prio 5)
    participant SYSWQ as guard_work en k_sys_work_q (Prio -1)
    participant WDT as Hardware NRF_WDT0 (30 s)

    MAIN->>WDT: wdt_guard_init() -> CRV=983040, RREN=1, CONFIG=0x01, START
    Note over MAIN,WDT: Si init tarda >10 s, guard_work corre pero NO alimenta (main_ready == 0)
    MAIN->>SYSWQ: wdt_guard_main_ready() -> main_ready=1, reschedule(K_NO_WAIT)
    SYSWQ->>WDT: guard_work_handler() -> wdt_feed(RR[0]) y reschedule(10 s)

    loop Operación normal (idle o eventos rápidos)
        FSM->>FSM: k_msgq_get(K_FOREVER) [idle sano: fsm_processing=0, cola=0]
        FSM->>FSM: wdt_guard_fsm_event_begin() [fsm_started_ms=now, fsm_processing=1]
        FSM->>FSM: process_event()
        FSM->>FSM: wdt_guard_fsm_event_end() [fsm_progress++, fsm_processing=0]
        SYSWQ->>WDT: Cada 10 s: verifica stall <= 15 s y progreso de cola -> wdt_feed()
    end

    Note over FSM,WDT: Caso fallo: k_sys_work_q bloqueado, FSM bloqueada >15 s o cola estancada >15 s
    SYSWQ--xWDT: Deja de ejecutar wdt_feed()
    WDT->>MAIN: Expiración a los <= 30 s desde último feed -> Reset Hardware SoC
```

### 6.2 Referencia Función por Función (`src/wdt_guard.c`)

#### `wdt_registers_match` — [`src/wdt_guard.c:25-30`](../../../firmware/src/wdt_guard.c#L25-L30) (`static`)
- **Firma**: `static bool wdt_registers_match(void)`
- **Comportamiento**: Inspecciona directamente los registros MMIO de `NRF_WDT` (`0x40010000`): devuelve `true` sí y solo sí `CRV == 983040`, `RREN == 1U` y `CONFIG == WDT_CONFIG_SLEEP_Msk (0x01)`. **(a) Implementado**.

#### `wdt_init_failed` — [`src/wdt_guard.c:32-47`](../../../firmware/src/wdt_guard.c#L32-L47) (`static`)
- **Firma**: `static bool wdt_init_failed(void)`
- **Análisis de ramas críticas**:
  - **Rama 1 (`nrf_wdt_started_check(NRF_WDT) == true`, líneas 37–41)**: El `WDT0` ya venía corriendo tras un soft-reset desde un firmware distinto con registros `CRV`/`RREN`/`CONFIG` incompatibles (que el hardware `nRF52` prohíbe modificar hasta un WDT reset). Entra en un bucle activo infinito `for (;;) { __NOP(); }` **sin ejecutar `WFI`/`WFE`**, garantizando que la CPU permanezca despierta incluso si el firmware anterior había configurado `CONFIG.SLEEP = 0` (pausa en sleep), forzando así un único reset limpio por hardware de watchdog que borrará los registros heredados.
  - **Rama 2 (`!started`, línea 46)**: El periférico no pudo iniciarse ni está corriendo; retorna `false` para que el dispositivo arranque degradado sin WDT pero conservando capacidad de rescate por OTA BLE en lugar de entrar en un boot-loop infinito por `sys_reboot`. **(a) Implementado**.

#### `guard_work_handler` — [`src/wdt_guard.c:52-82`](../../../firmware/src/wdt_guard.c#L52-L82) (`static`)
- **Firma**: `static void guard_work_handler(struct k_work *work)`
- **Algoritmo de evaluación de salud en `k_sys_work_q` (cada `10 s`)**:
  1. Si `atomic_get(&main_ready) == 0`, omite `wdt_feed` y solo se reprograma a `10 s` (si `main()` se cuelga antes de llegar a `wdt_guard_main_ready()`, el SoC se reiniciará a los `30 s`).
  2. **Chequeo 1 — Evento FSM colgado (líneas 61–64)**: Lee `now = k_uptime_get_32()`. Si `atomic_get(&fsm_processing) != 0` y `(uint32_t)(now - (uint32_t)atomic_get(&fsm_started_ms)) > 15000U`, marca `healthy = false`. *(Nota sutil de concurrencia: en `wdt_guard_fsm_event_begin` se escribe `fsm_started_ms` antes de poner `fsm_processing = 1`, garantizando que si `fsm_processing == 1` es visible o si una nueva iteración acaba de empezar, `now - fsm_started_ms` sea `0` o un valor coherente no falso-positivo).*
  3. **Chequeo 2 — Cola `event_queue` estancada (líneas 66–73)**: Consulta `app_state_pending_events()` (`k_msgq_num_used_get(&event_queue)`):
     - Si es `0`, resetea `pending_since_ms = 0U` (dormir indefinidamente en `K_FOREVER` sin eventos es un estado saludable).
     - Si hay eventos en cola pero era la primera observación (`pending_since_ms == 0U`) o el contador monótono `fsm_progress != observed_progress` avanzó desde la revisión anterior, actualiza `pending_since_ms = now`.
     - Si la cola lleva no vacía y `fsm_progress == observed_progress` durante `(uint32_t)(now - pending_since_ms) > 15000U` (p. ej. `fsm_thread_id` bloqueado esperando un semáforo/mutex antes de desencolar o suspendido), marca `healthy = false`.
  4. **Chequeo 3 — Salud implícita de `k_sys_work_q`**: Como `guard_work` vive en `k_sys_work_q`, cualquier bloqueo de un work item en `k_sys_work_q` (`> 20..30 s`) impide ejecutar `guard_work_handler` y dispara igualmente el reset por `WDT0`.
  5. Si `healthy == true`, llama a `wdt_feed(wdt, wdt_channel)`: si el driver devuelve error `!= 0`, retorna **sin reprogramar** `guard_work` (líneas 75–78); en caso normal reprograma `guard_work` a `10000 ms` (hasta 2 oportunidades de feed dentro de cada ventana de `30 s`). **(a) Implementado**.

#### `wdt_guard_init`, `wdt_guard_main_ready`, `wdt_guard_fsm_event_begin` y `wdt_guard_fsm_event_end` — [`src/wdt_guard.c:84-128`](../../../firmware/src/wdt_guard.c#L84-L128)
- `bool wdt_guard_init(void)`: Primera línea de `main()` ([`src/main.c:12`](../../../firmware/src/main.c#L12)). Verifica `device_is_ready(wdt)` y compatibilidad si ya estaba arrancado; instala canal `0` (`0..30000 ms`, `WDT_FLAG_RESET_SOC`), invoca `wdt_setup(wdt, WDT_OPT_PAUSE_HALTED_BY_DBG)` (nota: en `wdt_nrfx.c` de Zephyr, si `NRF_WDT` ya corría tras soft-reset desde MCUboot/app previa con los mismos parámetros, `wdt_install_timeout` + `wdt_setup` re-sincronizan el estado del driver o alimentan el canal `0` validándose enseguida con `wdt_registers_match()`), fija `watchdog_ready = true`, agenda `guard_work` a `10 s` y retorna `true`.
- `void wdt_guard_main_ready(void)`: Invocada al cierre de `main()` ([`src/main.c:82`](../../../firmware/src/main.c#L82)); si `watchdog_ready`, fija `main_ready = 1` y reprograma `guard_work` con `K_NO_WAIT` para efectuar la primera recarga inmediata.
- `void wdt_guard_fsm_event_begin(void)` / `void wdt_guard_fsm_event_end(void)`: Envuelven únicamente `process_event(&entry)` en [`src/app_state.c:365-367`](../../../firmware/src/app_state.c#L365-L367) usando operaciones atómicas en `O(1)` (`~10–15 ciclos` Cortex-M4). **(a) Implementado**.

---

## 7. Recuperación ante Errores Fatales (`src/fatal_recovery.c`)

### 7.1 Ficha Integral y Referencia de Funciones

- **Archivo**: [`src/fatal_recovery.c`](../../../firmware/src/fatal_recovery.c) (líneas 1–19; sin header propio porque redefine hooks globales del kernel Zephyr y del controlador BLE).
- **1–2. Responsabilidad y Dependencias**: Sobrescribe las implementaciones débiles (`__weak`) de Zephyr para fallos fatales de CPU/kernel y aserciones internas del Link Layer BLE (`CONFIG_BT_CTLR_ASSERT_HANDLER=y` en [`prj.conf:87`](../../../firmware/prj.conf#L87)), forzando un reinicio inmediato del sistema (`NVIC_SystemReset()`) en lugar de detener el procesador en un bucle `for (;;)` que agotaría batería o dejaría inerte el dispositivo hasta que venza el watchdog (`<= 30 s`). Incluye `<zephyr/kernel.h>`, `<zephyr/fatal.h>`, `<cmsis_core.h>`.
- **Funciones implementadas**:
  1. `void k_sys_fatal_error_handler(unsigned int reason, const struct arch_esf *esf)` ([`src/fatal_recovery.c:5-11`](../../../firmware/src/fatal_recovery.c#L5-L11)):
     - Invocada desde `z_fatal_error()` en contexto de excepción ARM (`HardFault`, `BusFault`, `MemManage`, `UsageFault`), `k_panic()` o `k_oops()`.
     - Descarta `reason` y `esf` (`ARG_UNUSED`, sin vuelco a consola ni escritura Flash para no agravar una corrupción de RAM/stack en curso), ejecuta `NVIC_SystemReset()` (`__DSB()`, escribe `0x05FA0004` en `SCB->AIRCR` activando `SYSRESETREQ`, `__DSB()`, `for(;;);`) y declara `CODE_UNREACHABLE`.
  2. `void bt_ctlr_assert_handle(char *file, uint32_t line)` ([`src/fatal_recovery.c:13-19`](../../../firmware/src/fatal_recovery.c#L13-L19)):
     - Invocada mediante `BT_CTLR_ASSERT_HANDLER` cuando falla un `LL_ASSERT` de temporización crítica de radio en `subsys/bluetooth/controller/ll_sw/` (típicamente en ISR de `RADIO` o `RTC0`/`TIMER0` con prioridad `0` / Zero-Latency IRQ).
     - Descarta `file` y `line` y ejecuta `NVIC_SystemReset()` inmediato (`< 2 us` hasta reinicio del vector de reset en `0x00000000` de MCUboot).
- **19–22. Implicaciones sobre persistencia y seguridad**: Al tratarse de un soft-reset `SYSRESETREQ`, `NRF_POWER->RESETREAS` registra el bit `SREQ` (`BIT(2)`), el `WDT0` continúa activo durante el paso por MCUboot, y todas las claves ya confirmadas en `Settings/NVS` (`joya/app_id`, `joya/emergency`, `joya/routine`, `joya/name`) se restauran íntegras en `< 1 s` al reingresar en `storage_init()` (retrasándose únicamente el auto-advertising BLE a los `~60 s` de verificación de batería si no hay gesto manual previo). **(a) Implementado**.

---

## 8. Referencia Técnica de Pruebas Unitarias Nativas en Host (`tests/`)

El directorio [`tests/`](../../../tests/) contiene cuatro ejecutables C puros de validación determinista en host (`x86_64`/`POSIX` con `assert()` de `<assert.h>`, independientes de Zephyr) que formalizan las **invariantes de diseño (b)** y verifican en caja blanca la lógica crítica de fases de emergencia, política iBeacon, entrega confirmada de rutinas, traducción de comandos GATT y persistencia en Flash.

### 8.1 [`tests/test_emergency_phase.c`](../../../tests/test_emergency_phase.c) (líneas 1–72)
- **Unidades bajo prueba**: [`include/emergency_phase.h`](../../../firmware/include/emergency_phase.h) / [`src/emergency_phase.c`](../../../firmware/src/emergency_phase.c) e [`include/ibeacon_policy.h`](../../../firmware/include/ibeacon_policy.h).
- **Función**: `int main(void)` (líneas 7–72).
- **Invariantes verificadas paso a paso**:
  1. **Idempotencia de disparo y necesidad de notificación (líneas 12–16)**: `EMERGENCY_NONE` + `EMERGENCY_TRIGGER` $\to$ `EMERGENCY_PENDING_ACK` (`emergency_phase_needs_notification == true`); un segundo `EMERGENCY_TRIGGER` mantiene `EMERGENCY_PENDING_ACK`.
  2. **Persistencia a través de desconexión y reinicio (líneas 19–36)**: Codificar `phase` a `uint8_t` y decodificar con `emergency_phase_decode()` preserva tanto `EMERGENCY_PENDING_ACK` (`1`, debe reanudar reenvíos `0x04`) como `EMERGENCY_ACKED` (`2`, tras `EMERGENCY_ACK`, `needs_notification == false` pero sigue `!= EMERGENCY_NONE`, es decir, emergencia activa sin reenvíos de `0x04`).
  3. **Cierre y rechazo de entradas corruptas (líneas 38–55)**: `EMERGENCY_STOP` lleva a `EMERGENCY_NONE` (`0`); un `EMERGENCY_ACK` en `EMERGENCY_NONE` no activa emergencia; retrocompatibilidad binaria con `0` y `1` del antiguo `bool` en `joya/emergency`; `emergency_phase_decode(3, &phase)` y `emergency_phase_decode(1, NULL)` retornan `false` sin alterar `phase`; un nuevo `EMERGENCY_TRIGGER` desde `EMERGENCY_ACKED` reactiva `EMERGENCY_PENDING_ACK`.
  4. **Ortogonalidad del iBeacon (líneas 58–70)**: `ibeacon_mode_for_state(has_app_id)` depende **exclusivamente** de si existe `APP_ID` (`false` $\to$ `BLE_IBEACON_OFF`, `true` $\to$ `BLE_IBEACON_CONNECTION`), permaneciendo invariante frente a `EMERGENCY_TRIGGER`, `EMERGENCY_ACK` y `EMERGENCY_STOP`.

### 8.2 [`tests/test_routine_delivery.c`](../../../tests/test_routine_delivery.c) (líneas 1–23)
- **Unidad bajo prueba**: `routine_delivery_*` en [`include/routine_delivery.h`](../../../firmware/include/routine_delivery.h).
- **Función**: `int main(void)` (líneas 4–23).
- **Invariantes verificadas**:
  - `routine_delivery_ack` retorna `false` cuando no hay evento pendiente (línea 7) o cuando el envío aún no ocurrió en la conexión actual (`!sent_on_connection`, línea 10).
  - Tras `routine_delivery_sent`, un segundo clic `routine_delivery_press` retorna `false` conservando `pending && sent_on_connection` (evita encolar eventos indistinguibles bajo un `ACK` de 1 byte, líneas 11–13).
  - `routine_delivery_disconnect` conserva `pending == true` pero invalida `sent_on_connection`, impidiendo que un `0x46` rezagado limpie la rutina antes de reenviar `0x02` en la nueva conexión (líneas 14–15).
  - Tras reenviar y recibir `routine_delivery_ack`, el evento queda limpio (`!pending`) y un segundo `ACK` retorna `false` (líneas 16–18); `routine_delivery_clear` limpia de inmediato ante preempción por emergencia (líneas 19–21).

### 8.3 [`tests/test_routine_commands.c`](../../../tests/test_routine_commands.c) (líneas 1–64)
- **Unidad bajo prueba**: `on_rx_write_handler()` en [`src/app_comm.c`](../../../firmware/src/app_comm.c) (incluida directamente tras predefinir `APP_COMM_H` y tipos mínimos BLE).
- **Invariantes verificadas**:
  - Rechazo con `-BT_ATT_ERR_INVALID_ATTRIBUTE_LEN` (`-13`) cuando `len == 0` o `len == 2`, y con `-BT_ATT_ERR_INVALID_OFFSET` (`-7`) cuando `offset != 0` (líneas 52–55).
  - Traducción exacta de `COMMAND_ROUTINE_ACK` (`0x46`) a `EV_APP_ROUTINE_ACK` y de `COMMAND_BATTERY_DIAGNOSTIC` (`0x73`) a `EV_APP_BATTERY_DIAGNOSTIC` (líneas 56–59).
  - Ignorado silencioso (`return 1` sin encolar evento) de códigos retirados como `0x47` (líneas 60–62).

### 8.4 [`tests/test_pending_storage.c`](../../../tests/test_pending_storage.c) (líneas 1–157)
- **Técnica de prueba de caja blanca**: Define `#define FLASH_MEMORY_H`, macros y prototipos sustitutos (`SETTINGS_STATIC_HANDLER_DEFINE(...)` vacío) e **incluye directamente `#include "../src/flash_memory.c"`** (línea 25), compilando el código fuente real de producción contra un emulador en memoria de NVS (`settings[5]`: `"joya/app_id"`, `"joya/emergency"`, `"joya/routine"`, `"joya/routine_event"`, `"joya/name"`).
- **Escenarios e invariantes verificadas en `main()` (líneas 112–157)**:
  1. **Compatibilidad con registros legados `"joya/routine"` sin desgaste de Flash (líneas 115–144)**: Un registro legado `"joya/routine"` de `1 B` o `17 B` es ignorado por `storage_init()` (`legacy_reads == 0`, `writes == 0`) y tampoco es reescrito durante cambios de fase de emergencia (`PENDING_ACK` → `ACKED` → `NONE`).
  2. **Ciclo completo de `"joya/routine_event"` (líneas 145–151)**: `storage_save_pending_routine_event(true)` persiste `[0xA2, app_id]` y se restaura tras `storage_init()`; `storage_save_pending_routine_event(false)` graba `0x00` dejando `!storage_get_pending_routine_event()` tras reinicio.
  3. **Purga integral en `storage_factory_reset()` (líneas 152–155)**: Elimina tanto las claves vigentes como el registro legado `"joya/routine"` (`!legacy->valid`).

---

## 9. Resumen Consolidado de Hallazgos de Auditoría (20c)

| Categoría | Ubicación exacta | Descripción técnica del hallazgo |
|---|---|---|
| **(d) Declaración `extern` no usada** | [`include/button.h:10`](../../../firmware/include/button.h#L10) | `extern struct k_msgq event_queue;` no es usada por `button.c` (que usa `add_event()`). |
| **(a) Errata tipográfica inocua** | [`include/button.h:12`](../../../firmware/include/button.h#L12), [`src/button.c:62`](../../../firmware/src/button.c#L62) | Macro escrita `DEBOUNTE_TIME_MS` (`50 ms`). |
| **(d) Función `static` huérfana** | [`src/haptics.c:553-567`](../../../firmware/src/haptics.c#L553-L567) | `nbm_bypass_init()` (esclavo I2C `0x2E` NBM5100A) nunca es llamada; residuo de revisión hardware previa. |
| **(d) API pública no invocada** | [`src/haptics.c:674-702, 792-795`](../../../firmware/src/haptics.c#L674-L702) | `haptics_play_effect()` (`DRV2605` ROM effects `0x01`/`0x2F`) y `haptics_is_ready()` carecen de llamadores externos en `src/`. |
| **(d) APIs públicas no invocadas** | [`src/battery.c:328-385`](../../../firmware/src/battery.c#L328-L385) | `battery_monitor_stop`, `battery_get_last_voltage_mv`, `battery_request_recheck` y `battery_get_recheck_level` no tienen llamadores en `v2.4.0` (`EV_BATTERY_RECHECK_DONE` hace `return` inmediato en `app_state.c`). |
| **(a)/(b) Umbrales de batería actualizados** | [`include/battery.h:13-17`](../../../firmware/include/battery.h#L13-L17) | Umbrales efectivos compilados: `3500 mV` / `3400 mV` (`+50 mV` histéresis), conservando comentados `3000` / `2900`. |
| **(d) Símbolo público sin prototipo** | [`src/flash_memory.c:4, 19-21`](../../../firmware/src/flash_memory.c#L19-L21) | `joya_app_id` no es `static`, y `storage_is_persistent_available()` tiene linkage externo sin prototipo en `flash_memory.h` ni llamadores. |
| **(e) Dependencia de esquemático PCB** | [`src/haptics.c:349-388`](../../../firmware/src/haptics.c#L349-L388), [`src/battery.c:15-16`](../../../firmware/src/battery.c#L15-L16) | Verificar en esquemático si `P0.07` conmuta pin `EN` o `VDD` del `DRV2605` (retención de `OD_CLAMP = 0x72`) y si el divisor `120 kΩ / 82 kΩ` drena `~15–18 uA` continuos o dispone de llave de corte. |
