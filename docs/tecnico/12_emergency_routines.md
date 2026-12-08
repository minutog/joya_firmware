# 12. Gestión de Emergencias y Rutinas

## 12.1 Propósito y Jerarquía Funcional de Negocio

 Las dos funciones primarias de producto de la pulsera Joya hacia la aplicación móvil son:
1. **Alertas de emergencia (`COMMAND_EMERGENCY = 0x04`)**: máxima prioridad funcional del sistema. Cuentan con persistencia dedicada en NVS (`joya/emergency`), acuse de recibo explícito en capa de aplicación (`COMMAND_ACK_EMERGENCY = 0x41`), cierre explícito (`COMMAND_STOP_EMERGENCY = 0x42`), calendario indefinido de retransmisiones con *backoff* progresivo, capacidad de despertar directamente desde reposo suspendido o batería crítica, e inhibición automática de funciones ordinarias mientras permanecen activas.
2. **Eventos de rutina de acompañamiento (`COMMAND_ROUTINE = 0x02`)**: prioridad subordinada a la emergencia. En la versión vigente (`v2.4.0` / commit `5eedca4`), la rutina es **sin estado (*stateless*) en Joya**: la pulsera reporta un único evento de pulsación (`0x02`, tras retirar `COMMAND_END_ROUTINE = 0x03`), persiste una ranura pendiente en NVS (`joya/routine_event`, marcador `0xA2` ligado al `APP_ID` propietario) y **reintenta `0x02` cada `5 s` hasta recibir confirmación explícita `COMMAND_ROUTINE_ACK = 0x46`** desde la aplicación autenticada, además de admitir avisos remotos de rutina de contacto (`COMMAND_FRIEND_ROUTINE = 0x45`).

La implementación se reparte entre cinco unidades de compilación:
- `[include/emergency_phase.h](../../firmware/include/emergency_phase.h)` y `[src/emergency_phase.c](../../firmware/src/emergency_phase.c)`: autómata puro de tres fases de emergencia y decodificación retrocompatible desde NVS (validado por prueba unitaria en `[tests/test_emergency_phase.c](../../tests/test_emergency_phase.c)`).
- `[include/routine_delivery.h](../../firmware/include/routine_delivery.h)`: autómata puro sin estado de negocio (`routine_delivery_t`) para encolado de ranura única, marcado `sent_on_connection` y validación de `ROUTINE_ACK` (validado en `[tests/test_routine_delivery.c](../../tests/test_routine_delivery.c)` y `[tests/test_routine_commands.c](../../tests/test_routine_commands.c)`).
- [`include/flash_memory.h`](../../firmware/include/flash_memory.h) y `[src/flash_memory.c](../../firmware/src/flash_memory.c)`: caché en RAM, persistencia en `Settings/NVS` (`joya/emergency` y `joya/routine_event`), validación de propietario `APP_ID`, migración limpia de la clave heredada `joya/routine` y bandera `pending_routine_dirty` (validada en `[tests/test_pending_storage.c](../../tests/test_pending_storage.c)`).
- `[src/app_state.c](../../firmware/src/app_state.c)` y `[include/app_state.h](../../firmware/include/app_state.h)`: orquestación con la FSM de conexión BLE, temporizadores `emergency_retry_work` y `auth_delivery_retry_work`, patrones hápticos y publicidad BLE / iBeacon.
- `[src/app_comm.c](../../firmware/src/app_comm.c)`, `[include/app_comm.h](../../firmware/include/app_comm.h)` y `[src/ble_driver.c](../../firmware/src/ble_driver.c)`: transporte GATT sobre el servicio `COMMANDS` (`TX ...5001`, `RX ...5002`).

Véanse también `[05_state_machine.md](05_state_machine.md)` para la máquina general de estados, `[11_button.md](11_button.md)` para la generación de gestos físicos, `[../ROUTINE_PROTOCOL.md](../en_curso/ROUTINE_PROTOCOL.md)` para la especificación del protocolo de rutinas y `[code_reference/20a_core_fsm_comm.md](code_reference/20a_core_fsm_comm.md)` para el análisis función por función.

---

## 12.2 Modelo Conceptual y Máquina de Fases de Emergencia

### 12.2.1 Ortogonalidad respecto de `current_state` y el Enum Residual `STATE_EMERGENCY`

**(a) Comportamiento implementado y (d) Código residual**: En `[include/app_state.h:23-32](../../firmware/include/app_state.h)`, `app_state_t` declara el enumerador `STATE_EMERGENCY`. Sin embargo, en ninguna línea del firmware se asigna `current_state = STATE_EMERGENCY;` (su única mención defensiva ocurre en una condición `OR` de recuperación en `[src/app_state.c:545](../../firmware/src/app_state.c)`).

En su lugar, **la emergencia es un estado ortogonal a la conectividad BLE**, mantenido en `static emergency_phase_t joya_emergency_phase` (`[src/flash_memory.c:5](../../firmware/src/flash_memory.c)`). Esta decisión arquitectónica **(b) Intención de diseño** es indispensable porque una emergencia activa debe sobrevivir intacta mientras `current_state` transita por desconexión (`STATE_BONDED_DISCONNECTED`), reconexión (`STATE_WAITING_NOTIFICATION_ENABLE`), espera de credencial (`STATE_SETUP_WAITING_IDENTIFIER`) y sesión autenticada (`STATE_AUTHENTICATED`), así como a través de reinicios completos del microcontrolador.

### 12.2.2 Definición Formal de `emergency_phase_t` y Compatibilidad Binaria

En `[include/emergency_phase.h:8-18](../../firmware/include/emergency_phase.h)` y `[src/emergency_phase.c:4-31](../../firmware/src/emergency_phase.c)` se definen:

| Fase (`emergency_phase_t`) | Valor `uint8_t` en `joya/emergency` | `is_in_emergency()` | `emergency_phase_needs_notification()` | Significado exacto en el protocolo y el dispositivo |
|---|---:|---|---|---|
| `EMERGENCY_NONE` | `0` (`0x00`) | `false` | `false` | Sin emergencia registrada. Rutinas (`0x02` / `0x46`), `COMMAND_FRIEND_EMERGENCY (0x44)`, `COMMAND_FRIEND_ROUTINE (0x45)` y `COMMAND_HAPTIC_DIAGNOSTIC (0x72)` habilitados; `COMMAND_FOLLOW_ME (0x43)` ignorado. |
| `EMERGENCY_PENDING_ACK` | `1` (`0x01`) | `true` | `true` | Emergencia disparada localmente con `APP_ID` válido cuyo acuse `0x41` **aún no fue recibido** desde la app. Exige enviar y reintentar periódicamente `COMMAND_EMERGENCY (0x04)` en `STATE_AUTHENTICATED` (incluyendo tras reconectar o reiniciar). |
| `EMERGENCY_ACKED` | `2` (`0x02`) | `true` | `false` | La app autenticada ya confirmó recepción mediante `COMMAND_ACK_EMERGENCY (0x41)`. **Cesan definitivamente los envíos de `0x04`** (ni siquiera tras reconectar o reiniciar), pero la emergencia sigue activa: bloquea `0x02`, `0x44`, `0x46` y `0x72`, y acepta `0x43` (`FOLLOW_ME`), `0x45` (`FRIEND_ROUTINE`), `0x73` (`BATTERY_DIAGNOSTIC`) y `0x42` (`STOP`). |

**Compatibilidad retroactiva con firmware `v1.x`–`v2.2.x`**:
Versiones anteriores almacenaban un `bool` de 1 byte (`0` = inactiva, `1` = activa) en la clave NVS `joya/emergency`. Al asignar `EMERGENCY_NONE = 0` y `EMERGENCY_PENDING_ACK = 1`, `emergency_phase_decode(uint8_t stored, emergency_phase_t *phase)` (`[src/emergency_phase.c:24-31](../../firmware/src/emergency_phase.c)`) interpreta transparentemente un `1` heredado tras actualización OTA como `EMERGENCY_PENDING_ACK`, garantizando que una alerta previa no reconocida siga notificándose. Cualquier byte corrupto `stored > 2` devuelve `false` (`-EINVAL` en `app_settings_set()`, `[src/flash_memory.c:75](../../firmware/src/flash_memory.c)`).

```mermaid
stateDiagram-v2
    [*] --> EMERGENCY_NONE: "Boot limpio / Factory Reset"
    EMERGENCY_NONE --> EMERGENCY_PENDING_ACK: "EMERGENCY_TRIGGER (EV_BTN_EMERGENCY con APP_ID)"
    EMERGENCY_NONE --> EMERGENCY_NONE: "EMERGENCY_ACK (0x41 ignorado) / EMERGENCY_STOP (0x42)"
    EMERGENCY_PENDING_ACK --> EMERGENCY_PENDING_ACK: "EMERGENCY_TRIGGER (idempotente: solo vibra 2000 ms)"
    EMERGENCY_PENDING_ACK --> EMERGENCY_ACKED: "EMERGENCY_ACK (RX 0x41 autenticado -> TX 0x05)"
    EMERGENCY_PENDING_ACK --> EMERGENCY_NONE: "EMERGENCY_STOP (RX 0x42 autenticado -> TX 0x05)"
    EMERGENCY_ACKED --> EMERGENCY_PENDING_ACK: "EMERGENCY_TRIGGER (nuevo 3-clic -> reactiva TX 0x04)"
    EMERGENCY_ACKED --> EMERGENCY_ACKED: "EMERGENCY_ACK (RX 0x41 repetido -> TX 0x05)"
    EMERGENCY_ACKED --> EMERGENCY_NONE: "EMERGENCY_STOP (RX 0x42 autenticado -> TX 0x05)"
```

### 12.2.3 Distinción Crucial entre las Cuatro Situaciones de Emergencia

Es fundamental no confundir cuatro escenarios operativos distintos:

1. **Gesto de emergencia local SIN `APP_ID` provisionado (`is_app_id_empty() == true`)**:
   En `[src/app_state.c](../../firmware/src/app_state.c)`, la escritura a `storage_save_emergency_phase()` está protegida por `if (!is_app_id_empty())`. Por tanto, si una pulsera virgen o recién restaurada de fábrica recibe `EV_BTN_EMERGENCY`:
   - Vibra localmente `HAPTICS_PATTERN_EMERGENCY` (`2000 ms`) como advertencia táctil a la usuaria.
   - Si estaba en `STATE_UNPAIRED`, pasa a `STATE_SETUP_MODE` e inicia publicidad `"Joya Setup"` (`start_advertising_with_ibeacon(true)`, **sin** activar `connection_timeout_work` de 90 s salvo en ventana crítica de 5 min).
   - **`joya_emergency_phase` permanece en `EMERGENCY_NONE (0)`** (`is_in_emergency() == false`). Si posteriormente una app se empareja y registra un `APP_ID`, **no se enviará `0x04` retroactivamente**, porque la alerta carecía de cuenta propietaria cuando ocurrió.
2. **Emergencia pendiente de ACK (`EMERGENCY_PENDING_ACK = 1`)**:
   Generada con `!is_app_id_empty()`. Persistida en RAM y Flash. El protocolo considera que el backend/teléfono **no se ha enterado todavía**; toda conexión autenticada presente o futura (incluso después de múltiples caídas de enlace o cortes de batería) recibirá `0x04` inmediatamente al habilitar `TX` CCC + autenticarse, seguido del calendario de reintentos.
3. **Emergencia reconocida por la app (`EMERGENCY_ACKED = 2`)**:
   El teléfono ya acusó recibo con `0x41` (y Joya respondió `0x05`). El protocolo asume que el protocolo de asistencia ya está en curso en el servidor/app: Joya detiene las retransmisiones de `0x04` para ahorrar radio y evitar alertas duplicadas tras reconexiones, pero **permanece en modo emergencia** para recibir pulsos de acompañamiento `COMMAND_FOLLOW_ME (0x43)` (y `COMMAND_FRIEND_ROUTINE = 0x45`) e impedir que pulsaciones accidentales disparen eventos de rutina `0x02`.
4. **Emergencia finalizada (`EMERGENCY_NONE = 0`)**:
   Alcanzada únicamente cuando la app autenticada transmite `COMMAND_STOP_EMERGENCY (0x42)` (o tras un Factory Reset de 15 s). La usuaria **no puede cancelar una emergencia desde el botón físico** (salvo borrando toda la pulsera con Factory Reset de 15 s); una pulsación de 5 s (`EV_BTN_SUSPEND_REQUEST`) desconecta BLE y silencia temporizadores en RAM, pero **conserva `joya/emergency` intacto en RAM y NVS**.

---

## 12.3 Ciclo de Vida Completo de una Emergencia

### 12.3.1 Disparo (`EV_BTN_EMERGENCY`), Despertar desde Reposo/Batería Crítica, Idempotencia y Descarte Previo de Rutinas

Cuando `process_event()` recibe `EV_BTN_EMERGENCY` (`[src/app_state.c](../../firmware/src/app_state.c)`), aplica tratamiento privilegiado incluso en modos de ahorro energético:

0. **Despertar directo desde `suspended_idle` y `critical_idle`**:
   A diferencia de `EV_BTN_1_PULSE` (que es ignorado mientras `suspended_idle == true`), `EV_BTN_EMERGENCY` **atraviesa la guarda de suspensión**:
   - Si estaba en **suspensión manual (`suspended_idle && !critical_idle`)**, limpia `suspended_idle = false` y procesa la emergencia de inmediato sin exigir doble clic previo.
   - Si estaba en **reposo crítico de batería Nivel 2 (`critical_idle == true`)**, abre automáticamente una ventana crítica de rescate de **5 minutos** (`start_critical_window()`, `suspended_idle = false`, `critical_window_open = true`) antes de continuar con el disparo de la emergencia.
   - Si había un diagnóstico háptico bajo demanda en curso, lo cancela (`haptics_diagnostic_cancel()`).

1. **Filtro de idempotencia en `EMERGENCY_PENDING_ACK`**:
   ```c
   if (emergency_phase_needs_notification(storage_get_emergency_phase())) {
       haptics_play(HAPTICS_PATTERN_EMERGENCY);
       if (current_state == STATE_UNPAIRED || current_state == STATE_BONDED_DISCONNECTED) {
           ... /* asegura publicidad activa */
       }
       return; /* The same alert is already awaiting its ACK. */
   }
   ```
   - **Si ya estaba en `EMERGENCY_PENDING_ACK`**: reproduce nuevamente la vibración larga de `2000 ms` (`HAPTICS_PATTERN_EMERGENCY`), asegura que la publicidad conectable esté activa si acaba de despertar desde `suspended_idle`/`critical_idle`, pero **no vuelve a escribir en NVS** y **no reinicia `current_retry_index`** si ya estaba conectada y autenticada.
   - **Re-disparo desde `EMERGENCY_ACKED`**: como `emergency_phase_needs_notification(EMERGENCY_ACKED)` es `false`, un nuevo triple clic transiciona `EMERGENCY_ACKED -> EMERGENCY_PENDING_ACK`, persiste `1` en `joya/emergency`, vibra `2000 ms` y reactiva inmediatamente el envío y reintentos de `COMMAND_EMERGENCY (0x04)`.

2. **Orden atómico de escritura en NVS: Limpieza de rutina ANTES de fase de emergencia**:
   Si `!is_app_id_empty()`:
   - Primero limpia `routine_delivery_clear(&routine)` en RAM e invoca `storage_save_pending_routine_event(false)` (`joya/routine_event = 0x00`).
   - Segundo invoca `storage_save_emergency_phase(EMERGENCY_PENDING_ACK)` (`joya/emergency = 0x01`).
   - **(b) Intención de diseño verificada**: grabar primero la lápida `0x00` de `joya/routine_event` garantiza que ante un corte de energía intermedio una rutina previa descartada por esta emergencia jamás pueda resucitarse; además, `storage_init()` (`[src/flash_memory.c:194-200](../../firmware/src/flash_memory.c)`) limpia en RAM y marca `pending_routine_dirty = true` si al arrancar encuentra simultáneamente `pending_routine_event && is_in_emergency()`.

3. **Confirmación háptica local**:
   Ejecuta `haptics_play(HAPTICS_PATTERN_EMERGENCY)` (`2000 ms` motor encendido a amplitud máxima RTP `127` + `100 ms` en `0`), sujeta únicamente a `haptics_allowed` (`battery_level == 0 && !critical_idle`).

4. **Acción sobre el enlace BLE**:
   - Si `current_state == STATE_AUTHENTICATED`: llama a `emergency_restart_alerts()` $\rightarrow$ transmite el primer `0x04` en el acto y arranca la escalera de reintentos.
   - Si no está autenticado: cancela `emergency_retry_work`, pone `current_retry_index = 0` y asegura la publicidad conectable (+ iBeacon si hay `APP_ID`) pasando de `STATE_UNPAIRED` a `STATE_BONDED_DISCONNECTED` (con `APP_ID`) o `STATE_SETUP_MODE` (sin `APP_ID`), o refrescando `start_advertising_with_ibeacon(false)` si ya estaba en `STATE_BONDED_DISCONNECTED`. Si estaba en tránsito de conexión (`STATE_WAITING_NOTIFICATION_ENABLE` o `STATE_SETUP_WAITING_IDENTIFIER`), aguarda a que culmine la autenticación para disparar `send_pending_after_auth()`.

### 12.3.2 Calendario Exacto de Reintentos (`EMERGENCY_RETRY_MS`)

Definido en `[include/app_comm.h:11-15](../../firmware/include/app_comm.h)` y `[src/app_state.c](../../firmware/src/app_state.c)`:

```c
const uint32_t EMERGENCY_RETRY_MS[] = {
    EMERGENCY_RETRY_INITIAL_MS,   /* 1000 ms  (idx 0) */
    EMERGENCY_RETRY_FAST_MS,      /* 2000 ms  (idx 1) */
    EMERGENCY_RETRY_MEDIUM_MS,    /* 5000 ms  (idx 2) */
    EMERGENCY_RETRY_SLOW_MS,      /* 10000 ms (idx 3) */
    EMERGENCY_RETRY_VERY_SLOW_MS  /* 30000 ms (idx 4, saturación) */
};
```

| N.º de Transmisión `TX 0x04` | Origen de la ejecución | Intervalo previo | Tiempo acumulado desde disparo/auth ($t_0 = 0$) | Valor de `current_retry_index` tras enviar | Próximo intervalo agendado |
|---:|---|---:|---:|---:|---:|
| **#1 (Inicial)** | `emergency_restart_alerts()` | `0 ms` | `0,0 s` | `0 -> 1` | `+1000 ms` (`1 s`) |
| **#2 (Reintento 1)** | `EV_EMERGENCY_RETRY` | `+1000 ms` | `1,0 s` | `1 -> 2` | `+2000 ms` (`2 s`) |
| **#3 (Reintento 2)** | `EV_EMERGENCY_RETRY` | `+2000 ms` | `3,0 s` | `2 -> 3` | `+5000 ms` (`5 s`) |
| **#4 (Reintento 3)** | `EV_EMERGENCY_RETRY` | `+5000 ms` | `8,0 s` | `3 -> 4` | `+10000 ms` (`10 s`) |
| **#5 (Reintento 4)** | `EV_EMERGENCY_RETRY` | `+10000 ms` | `18,0 s` | `4 -> 4` *(tope)* | `+30000 ms` (`30 s`) |
| **#6 (Reintento 5)** | `EV_EMERGENCY_RETRY` | `+30000 ms` | `48,0 s` | `4` | `+30000 ms` (`30 s`) |
| **#$k$ ($k \ge 6$)** | `EV_EMERGENCY_RETRY` | `+30000 ms` | $(18 + 30 \cdot (k - 5))\text{ s}$ | `4` | `+30000 ms` indefinidamente |

**Comportamiento ante fallo de `ble_send_event_authenticated(COMMAND_EMERGENCY)`**:
Si `bt_gatt_notify()` falla transitoriamente (p. ej. falta de buffers ACL TX `-ENOMEM` o CCC de `TX` deshabilitado momentáneamente `-ENOTCONN`), `[src/app_state.c:784-790](../../firmware/src/app_state.c)` ignora el error local (mientras `ble_driver.c:689` reporta `DIAG_ERROR_BLE = 0xE4` si el error provino de `bt_gatt_notify`) y **igualmente avanza y reprograma `emergency_schedule_next_retry()`**, manteniendo vivo el lazo de reintentos hasta que la app reconecte/resuscriba o envíe `0x41`/`0x42`.

### 12.3.3 Comandos desde la App Relacionados con Emergencia y Rutinas (`0x41`..`0x46`)

Todos los comandos entrantes por `COMMANDS RX (...5002)` pasan por doble barrera de seguridad: validación de formato en `on_rx_write_handler()` (`offset == 0 && len == 1`, `[src/app_comm.c](../../firmware/src/app_comm.c)`) y validación de sesión autenticada en `process_event()` (`ble_is_authenticated_conn(entry->conn)` + `current_state == STATE_AUTHENTICATED`, `[src/app_state.c](../../firmware/src/app_state.c)`).

| Comando RX | Nombre Simbólico | Requisito `is_in_emergency()` | Acción exacta en `process_event()` | Cambio en NVS | Respuesta `TX` | Háptica |
|---|---|---|---|---|---|---|
| `0x41` | `COMMAND_ACK_EMERGENCY` | **Obligatorio `true`** *(ignorado si `false`)* | `emergency_stop_alerts()` (cancela timer, `idx = 0`), transiciona a `EMERGENCY_ACKED (2)`. | `joya/emergency = 0x02` | `0x05` (`COMMAND_ACK`) | Ninguna |
| `0x42` | `COMMAND_STOP_EMERGENCY` | **Obligatorio `true`** *(ignorado si `false`)* | `emergency_stop_alerts()`, limpia `routine` + `joya/routine_event = 0`, transiciona a `EMERGENCY_NONE (0)`. | `joya/routine_event = 0x00`, `joya/emergency = 0x00` | `0x05` (`COMMAND_ACK`) | Ninguna |
| `0x43` | `COMMAND_FOLLOW_ME` | **Obligatorio `true`** *(ignorado fuera de emergencia)* | Pulso remoto de tranquilidad / seguimiento durante emergencia (`PENDING_ACK` o `ACKED`). | Sin cambios | `0x05` (`COMMAND_ACK`) | `FRIEND_MSG` (`2×200 ms`, `600 ms` total) |
| `0x44` | `COMMAND_FRIEND_EMERGENCY` | **Obligatorio `false`** *(bloqueado si `true`)* | Fuera de emergencia propia: cancela diag háptico activo y avisa emergencia de contacto. | Sin cambios | `0x05` (`COMMAND_ACK`) *(nada si bloqueado)* | `FRIEND_EMERGENCY` (`6×200 ms`, `2300 ms`) |
| `0x45` | `COMMAND_FRIEND_ROUTINE` | **Admitido en ambos (`true` y `false`)** | Aviso táctil de rutina iniciada por contacto (cancela diag háptico si estaba activo). | Sin cambios | **Ninguna** *(no envía `0x05`)* | `FRIEND_MSG` (`2×200 ms`, `600 ms` total) |
| `0x46` | `COMMAND_ROUTINE_ACK` | **Obligatorio `false`** *(ignorado si `true`)* | Si `routine_delivery_ack(&routine)` es verdadero (`sent_on_connection == true`), cancela reintentos de `0x02` y limpia la rutina pendiente. | `joya/routine_event = 0x00` | **Ninguna** *(no envía `0x05`)* | Ninguna |

```mermaid
sequenceDiagram
    participant U as "Usuaria (Botón)"
    participant FSM as "Joya (FSM + NVS)"
    participant BLE as "GATT Commands (TX/RX)"
    participant APP as "App Móvil"

    U->>FSM: 3 clics cortos -> EV_BTN_EMERGENCY
    FSM->>FSM: joya/routine_event = 0; joya/emergency = 1 (PENDING_ACK)
    FSM->>FSM: Vibra EMERGENCY (2000 ms)
    FSM->>BLE: TX 0x04 (t = 0 s)
    BLE-->>APP: Notify 0x04 (perdido / app aún procesando)
    FSM->>BLE: TX 0x04 (t = 1 s, retry #1)
    BLE-->>APP: Notify 0x04
    APP->>BLE: Write RX 0x41 (COMMAND_ACK_EMERGENCY)
    BLE->>FSM: EV_APP_ACK_EMERGENCY
    FSM->>FSM: emergency_stop_alerts(); joya/emergency = 2 (ACKED)
    FSM->>BLE: TX 0x05 (COMMAND_ACK)
    BLE-->>APP: Notify 0x05
    APP->>BLE: Write RX 0x43 (COMMAND_FOLLOW_ME)
    BLE->>FSM: EV_APP_FOLLOW_ME
    FSM->>BLE: TX 0x05 (COMMAND_ACK)
    FSM->>FSM: Vibra FRIEND_MSG (2x200 ms)
    APP->>BLE: Write RX 0x42 (COMMAND_STOP_EMERGENCY)
    BLE->>FSM: EV_APP_STOP_EMERGENCY
    FSM->>FSM: joya/routine_event = 0; joya/emergency = 0 (NONE)
    FSM->>BLE: TX 0x05 (COMMAND_ACK)
```

### 12.3.4 Desconexión, Reconexión, iBeacon (`v2.4.0`) y Reinicio del MCU Durante Emergencia

1. **Desconexión BLE en curso de emergencia (`EV_BLE_DISCONNECTED`, `[src/app_state.c](../../firmware/src/app_state.c)`)**:
   - En condiciones normales de batería (`!critical_window_open && battery_level != 2`), entra en `else if (is_in_emergency())`: ejecuta `emergency_stop_alerts()`, transiciona a `STATE_BONDED_DISCONNECTED` (si tiene `APP_ID`) o `STATE_SETUP_MODE` (sin `APP_ID`), e invoca `schedule_advertising_restart()` (`+10 ms` inicial y hasta 2 reintentos adicionales cada `5 s` ante `-ENOMEM`/`-EBUSY`/`-EAGAIN`).
   - Si la batería está en **Nivel 2 crítico** (`battery_level == 2 && !critical_window_open && !ota_access_is_update_active()`), prevalece la protección energética: entra en `enter_critical_idle()`, deteniendo publicidad y alertas hasta que la batería se recupere o la usuaria despierte la unidad con doble clic (`EV_BTN_2_PULSE`) o triple clic (`EV_BTN_EMERGENCY`).

2. **Reconexión posterior (`send_pending_after_auth()`, `[src/app_state.c](../../firmware/src/app_state.c)`)**:
   Cuando el teléfono reconecta, habilita notificaciones en `TX` y presenta el `APP_ID` válido:
   - Si la fase persistida es `EMERGENCY_ACKED (2)`: `emergency_phase_needs_notification()` devuelve `false` y la entrega de rutinas permanece inhibida por `is_in_emergency() == true`. **No se reenvía `0x04`**.
   - Si la fase persistida es `EMERGENCY_PENDING_ACK (1)`: `send_pending_after_auth()` invoca `emergency_restart_alerts()` (reinicia `current_retry_index = 0`, transmite `0x04` tras el `0x05` de autenticación y agenda `+1000 ms`) y reproduce íntegramente `haptics_play(HAPTICS_PATTERN_EMERGENCY)` (`2000 ms`), dado que en `v2.4.0` la reconexión con un `APP_ID` existente es silenciosa (`HAPTICS_PATTERN_ACK_CONNECTION` solo se ejecuta durante el emparejamiento inicial de un `APP_ID` nuevo, por lo que ya no pisa la vibración de emergencia pendiente).

3. **Interacción con iBeacon en `v2.4.0`**:
   El firmware emite un único UUID de conexión `a407e00a-00c1-464d-9173-2cb8be586001` (`Major = 1`, `Minor = 1`, `TX Power = -56 dBm`) en paralelo con el advertising conectable (`+4 dBm`) siempre que exista `APP_ID` y no haya conexión BLE activa, con total independencia de si `joya_emergency_phase` vale `0`, `1` o `2` (verificado en `[tests/test_emergency_phase.c](../../tests/test_emergency_phase.c)` y `[../otros/IBEACON.md](../en_curso/IBEACON.md)`). Esto permite a iOS/Android despertar la app en segundo plano por monitoreo de región iBeacon y descubrir el estado pendiente sobre GATT tras autenticar.

4. **Reinicio del MCU durante una emergencia (`WDT0`, corte de energía o `sys_reboot`)**:
   - `storage_init()` restaura `joya_emergency_phase` (`1` o `2`) desde `joya/emergency`.
   - En una imagen confirmada (`boot_is_img_confirmed() == true`), `main()` arranca en `STATE_UNPAIRED` con radio en silencio hasta la primera confirmación de batería (~`60 s`: muestra inicial en `t = 0` + 6 muestras de verificación cada `10 s`, `[src/battery.c](../../firmware/src/battery.c)`). En una imagen `Test` post-OTA con emergencia y `APP_ID` (`emergency_bonded`), pasa inmediatamente a `STATE_BONDED_DISCONNECTED` anunciando el nombre habitual para reconexión directa de la app.
   - Al llegar `EV_BATTERY_NORMAL` o `EV_BATTERY_LEVEL_1` en `t ≈ 60 s`, `boot_reconnect_pending` pasa `current_state` a `STATE_BONDED_DISCONNECTED` e inicia automáticamente `start_advertising_with_ibeacon(false)`, permitiendo al teléfono reconectar sin intervención humana y recibir `0x04` si estaba en `EMERGENCY_PENDING_ACK` (o mantener el silencio de `0x04` si ya estaba en `EMERGENCY_ACKED`).

---

## 12.4 Gestión Completa de Rutinas (`0x02` / `0x46` / `0x45`) y Entrega Confirmada

### 12.4.1 Modelo *Stateless* en Joya y Máquina de Entrega (`routine_delivery_t`)

En `v2.4.0` (véase `[../ROUTINE_PROTOCOL.md](../en_curso/ROUTINE_PROTOCOL.md)`), la pulsera **no mantiene estado de rutina activa/inactiva** ni permite cancelación por pulsación media (`COMMAND_END_ROUTINE = 0x03` y `EV_BTN_LONG_PRESS` fueron eliminados):
- `EV_BTN_1_PULSE` (1 clic corto seguido de `900 ms` sin nuevas pulsaciones) genera siempre `COMMAND_ROUTINE (0x02)`, delegando a la aplicación móvil y al backend decidir si la acción inicia, actualiza o ignora una rutina.
- El seguimiento de entrega reside en `static routine_delivery_t routine` (`[include/routine_delivery.h](../../firmware/include/routine_delivery.h)`):

```c
typedef struct {
    bool pending;
    bool sent_on_connection;
} routine_delivery_t;
```

**Reglas exactas implementadas (`routine_delivery.h` + `app_state.c`)**:
1. **Exigencia de `APP_ID` y ausencia de emergencia (`routine_delivery_press`)**: si `is_app_id_empty()` o `is_in_emergency()` es verdadero, `EV_BTN_1_PULSE` se descarta sin vibrar ni escribir en Flash.
2. **Ranura única sin cola (`pending = true, sent_on_connection = false`)**: cuando la usuaria pulsa 1 clic válido, Joya reproduce `HAPTICS_PATTERN_ROUTINE` (`200 ms` ON a `127` + `100 ms` OFF = `300 ms`), persiste `storage_save_pending_routine_event(true)` y arma `routine.pending = true`, `routine.sent_on_connection = false` (reiniciando el ciclo de entrega si ya había uno previo sin confirmar).
3. **Retransmisión periódica cada `5000 ms` (`ROUTINE_REPEAT_INTERVAL_MS`) y reintento rápido a `200 ms` (`AUTH_DELIVERY_RETRY_MS`)**:
   - Mientras `current_state == STATE_AUTHENTICATED`, `!is_in_emergency()` y `routine.pending == true`, `try_send_pending_routine()` envía `COMMAND_ROUTINE (0x02)` sobre `COMMANDS TX (...5001)`.
   - Si `ble_send_event_authenticated(COMMAND_ROUTINE) == 0`, marca `routine.sent_on_connection = true` y agenda `auth_delivery_retry_work` (`EV_AUTH_DELIVERY_RETRY`) a **`5000 ms`** para volver a notificar `0x02` periódicamente mientras no llegue `0x46`.
   - Si `ble_send_event_authenticated` falla por falta transitoria de buffers (`err != 0 && err != -ENOTCONN`), agenda reintento corto en **`200 ms`**; si falla por `-ENOTCONN` (CCC aún no suscrito), aguarda `EV_BLE_NOTIFY_ENABLED`.
   - Al desconectar o salir de sesión autenticada (`routine_delivery_on_disconnect(&routine)`), limpia `sent_on_connection = false` conservando `pending = true`.
4. **Confirmación explícita mediante `COMMAND_ROUTINE_ACK (0x46)`**:
   - Al recibir `0x46` en `STATE_AUTHENTICATED` fuera de emergencia, `routine_delivery_ack(&routine)` exige **`pending == true && sent_on_connection == true`**: solo acepta el `ACK` si `0x02` ya fue efectivamente transmitido en la conexión actual (evitando que un `0x46` rezagado limpie un clic nuevo que aún no salió por radio).
   - Al validarse, limpia `pending = false`, cancela `auth_delivery_retry_work` (si tampoco queda `auth_ack_pending`) y escribe `storage_save_pending_routine_event(false)` (`joya/routine_event = 0x00`). Joya **no** responde `0x05` a `0x46`.
5. **Aviso remoto de rutina de contacto (`COMMAND_FRIEND_ROUTINE = 0x45`)**:
   - Aceptado en `STATE_AUTHENTICATED` tanto dentro como fuera de emergencia propia; cancela cualquier diagnóstico háptico activo y reproduce `HAPTICS_PATTERN_FRIEND_MSG` (`2×200 ms`), sin alterar `routine` ni enviar `0x05`.

### 12.4.2 Formato en NVS (`joya/routine_event`), Migración desde `joya/routine` y `pending_routine_dirty`

En `[src/flash_memory.c:78-98, 194-200, 240-265, 347-352](../../firmware/src/flash_memory.c)`:

| Clave `Settings` | Estado / Longitud | Contenido exacto de bytes | Cuándo se escribe / procesa | Optimización anti-desgaste |
|---|---|---|---|---|
| **`joya/routine_event` (Tombstone)** | `1` byte | `[0x00]` | Tras recibir `COMMAND_ROUTINE_ACK (0x46)`, al disparar `EV_BTN_EMERGENCY` o al recibir `0x42` (`STOP`). *(En `storage_factory_reset()` se usa `settings_delete("joya/routine_event")`)*. | Si `!pending_routine_event && !pending_routine_dirty`, `storage_save_pending_routine_event(false)` **retorna `0` sin tocar NVS**. |
| **`joya/routine_event` (Pendiente)** | `17` bytes | `[0xA2, joya_app_id[0..15]]` | Al pulsar 1 clic válido (`EV_BTN_1_PULSE`), incluso estando conectada (porque el borrado ocurre recién al llegar `0x46`). | Si ya valía `true` y `!pending_routine_dirty`, **no reescribe NVS**. |
| **`joya/routine` *(heredada pre-`v2.4.0`)*** | Cualquier longitud | Ignorada en lectura (`return 0;`) | Compatibilidad en actualización OTA desde `v2.3.x`: `app_settings_set` ignora registros viejos sin abortar `settings_load()` ni reescribir Flash; se elimina únicamente en `storage_factory_reset()`. | `0` escrituras durante el arranque normal. |

**Saneamiento cruzado en arranque (`[src/flash_memory.c:194-200](../../firmware/src/flash_memory.c)`)**:
Tras `settings_load()`, si `pending_routine_event == true` pero `is_app_id_empty()`, `is_in_emergency()` o `memcmp(pending_routine_owner, joya_app_id, 16) != 0`, el arranque descarta `pending_routine_event = false` en RAM (y activa `pending_routine_dirty = true` si coexistía con emergencia para forzar la limpieza en Flash en la siguiente transición). Al completar `storage_init()`, `app_state_init()` sincroniza `routine_delivery_init(&routine, storage_get_pending_routine_event())`.

### 12.4.3 Garantías Reales de Entrega, Pérdidas Posibles, Duplicados y Confirmación Háptica

| Aspecto | Emergencias (`0x04` $\leftrightarrow$ `0x41` / `0x42`) | Rutinas (`0x02` $\leftrightarrow$ `0x46`) |
|---|---|---|
| **Modelo de entrega extremo a extremo** | **Al menos una vez (*at-least-once*) hasta ACK `0x41`**: persiste en `joya/emergency` y reintenta con *backoff* (`1s, 2s, 5s, 10s, 30s...`) hasta recibir `0x41` o `0x42`. | **Al menos una vez (*at-least-once*) de ranura única hasta ACK `0x46`**: persiste en `joya/routine_event` y reintenta cada **`5 s`** mientras esté autenticada hasta recibir `0x46`. |
| **¿Qué confirma la vibración háptica local?** | `HAPTICS_PATTERN_EMERGENCY` (`2000 ms`) confirma detección local del gesto de 3 clics (o reconexión con `PENDING_ACK`). | `HAPTICS_PATTERN_ROUTINE` (`200 ms`) confirma **detección local del clic**, no recepción aún por el servidor. |
| **¿Inicia advertising automáticamente al pulsar desconectado?** | **Sí** (incluso despertando desde `suspended_idle` o abriendo ventana de `5 min` en `critical_idle`). | **No** despierta desde `suspended_idle`/`critical_idle` ni fuerza cambio desde `STATE_UNPAIRED`; en `STATE_BONDED_DISCONNECTED` la publicidad + iBeacon ya están activos. |
| **Escenarios de pérdida o colapso** | Solo si: (1) no había `APP_ID` al disparar; (2) Factory Reset de 15 s antes de conectar; o (3) fallo NVS + reset del MCU antes de conectar. | 1. **Colapso de múltiples clics en ranura única**: varios `EV_BTN_1_PULSE` desconectados o antes de `0x46` se representan como un único evento `0x02` pendiente.<br/>2. **Anulación por emergencia**: disparar `EV_BTN_EMERGENCY` borra cualquier rutina pendiente.<br/>3. **Fallo NVS + reset MCU** antes de conectar. |
| **Escenarios de duplicación del comando** | **Esperado por diseño**: múltiples `0x04` antes de `0x41`; app/backend idempotentes. | **Esperado por diseño**: la app puede recibir `0x02` repetidos cada `5 s` (o tras reconectar si su `0x46` se perdió al caer el enlace); la app debe responder `0x46` de forma idempotente incluso a duplicados (`[../ROUTINE_PROTOCOL.md](../en_curso/ROUTINE_PROTOCOL.md)`). |

---

## 12.5 Matriz Exhaustiva de Escenarios Operativos y Casos de Fallo

La siguiente tabla evalúa las garantías y limitaciones verificadas en código (`v2.4.0` / `5eedca4`) para cada combinación de estado de enlace, autenticación, suscripción GATT, energía, estado previo y fallos de subsistema:

| # | Escenario / Condición del Sistema | Comportamiento ante **Emergencia (`EV_BTN_EMERGENCY` / `0x04`)** | Comportamiento ante **Rutina (`EV_BTN_1_PULSE` / `0x02`)** | Garantías Reales y Limitaciones Exactas |
|---:|---|---|---|---|
| **1** | **Conectado y autenticado (`STATE_AUTHENTICATED`), `TX` CCC habilitado, batería normal (`Nivel 0`)** | Borra `joya/routine_event` (`0`), persiste `EMERGENCY_PENDING_ACK (1)`, vibra `2000 ms`, envía `TX 0x04` en $t=0$ y reintenta a `1s, 2s, 5s, 10s, 30s...` hasta `RX 0x41` o `0x42`. | Vibra `200 ms`, persiste `[0xA2, app_id]` en `joya/routine_event`, envía `TX 0x02` en $t=0$ y reintenta cada `5 s` hasta recibir `RX 0x46` (momento en que graba `0x00`). | Entrega *at-least-once* confirmada en capa de aplicación tanto para emergencias (`0x41`) como para rutinas (`0x46`). |
| **2** | **Conectado sin autenticar (`STATE_WAITING_NOTIFICATION_ENABLE` o `STATE_SETUP_WAITING_IDENTIFIER`) con `APP_ID` guardado** | Borra `joya/routine_event`, persiste `EMERGENCY_PENDING_ACK (1)`, vibra `2000 ms`, cancela timer de reintentos y aguarda autenticación. Al validar `APP_ID`, envía `0x05` + batería + `0x04`, vibra `2000 ms` e inicia reintentos. | Vibra `200 ms` y **persiste `[0xA2, app_id]` en `joya/routine_event`** (`pending = true, sent_on_connection = false`). Al completar autenticación y `TX` CCC, envía `0x02` tras `0x05` y reintenta cada `5 s` hasta `0x46`. | Ningún dato sensible (`0x02`, `0x04`) sale hacia un cliente no autenticado. En `v2.4.0` la reconexión autenticada ya no pisa la vibración de `EMERGENCY` con `ACK_CONNECTION`. |
| **3** | **Desconectado con `APP_ID` (`STATE_BONDED_DISCONNECTED` o `STATE_UNPAIRED` en primeros 60 s post-boot)** | Borra `joya/routine_event`, persiste `EMERGENCY_PENDING_ACK (1)`, vibra `2000 ms`, pasa a `STATE_BONDED_DISCONNECTED` y arranca inmediatamente advertising conectable + iBeacon `...6001`. | Vibra `200 ms` y persiste `[0xA2, app_id]` en `joya/routine_event`. Si ya estaba en `STATE_BONDED_DISCONNECTED`, el advertising + iBeacon siguen activos; si estaba en `STATE_UNPAIRED` post-boot, el advertising arrancará al confirmarse batería (~60 s) o con 2 clics. | Al detectar el iBeacon `...6001` y reconectar + autenticar, la app recibe automáticamente la emergencia o la rutina pendiente y la confirma con `0x41` / `0x46`. |
| **4** | **Desconectado o conectado SIN `APP_ID` (`is_app_id_empty() == true`)** | **No persiste emergencia en RAM ni NVS** (`joya_emergency_phase` queda en `0`). Vibra `2000 ms` y si estaba en `STATE_UNPAIRED` pasa a `STATE_SETUP_MODE` (`"Joya Setup"`, sin iBeacon, sin timeout de 90 s). | **Rechazado por completo**: ni vibra, ni guarda en RAM/NVS, ni inicia advertising. | Sin emparejamiento previo no existe destinatario válido; tras emparejar deberá repetirse el gesto si se desea emitir alerta. |
| **5** | **Notificaciones `TX` aún no suscritas al autenticar, o desuscritas en caliente durante `STATE_AUTHENTICATED`** | - Si `APP_ID` llega en `STATE_WAITING_NOTIFICATION_ENABLE`, autentica vía `auth_ack_pending` y envía `0x05` + `0x04` apenas se habilite `TX` CCC.<br/>- Desuscrita en caliente: `0x04` retorna `-ENOTCONN`, pero al re-suscribir `TX` (`EV_BLE_NOTIFY_ENABLED`) reenvía `0x04` al instante. | `routine.pending` permanece `true` hasta `0x46`. Mientras `TX` CCC esté apagado retorna `-ENOTCONN` sin limpiar `pending`; al habilitarse `TX` CCC (`EV_BLE_NOTIFY_ENABLED`), envía `0x02` y programa el ciclo de `5 s`. | Resiliencia completa frente a inversiones de orden `APP_ID`/`CCC` y re-suscripciones dinámicas. |
| **6** | **Reinicio del MCU (`WDT0`, brownout, reboot OTA) con evento pendiente en NVS** | Restaura `joya/emergency` (`1` o `2`). En imagen confirmada auto-publicita a los ~60 s (en imagen `Test` con `APP_ID` y emergencia publicita de inmediato en `STATE_BONDED_DISCONNECTED`). Al autenticar: si era `1`, envía `0x04`; si era `2`, mantiene modo emergencia sin reenviar `0x04`. | Restaura `joya/routine_event` (`17` bytes) verificando `owner_app_id == joya_app_id` y `!is_in_emergency()`. Auto-publicita a los ~60 s; al autenticar envía `0x02` cada `5 s` hasta recibir `0x46`. | Persistencia no volátil completa a través de reinicios y de pérdidas de enlace posteriores al primer envío si aún no llegó `0x46`. |
| **7** | **Batería Baja Nivel 1 (`battery_level == 1`, $3400 < V_{BAT} \le 3500\text{ mV}$)** | Exactamente igual que en batería normal (persiste en NVS, inicia ADV + iBeacon, envía y reintenta `0x04`), pero **sin ninguna vibración háptica** (`haptics_allowed == 0`), tampoco en `0x43`/`0x45`. | Exactamente igual que en batería normal (persiste `joya/routine_event`, envía `0x02` y espera `0x46`), pero **sin confirmación háptica**. | Se sacrifica toda retroalimentación táctil para evitar caídas $I \cdot R$ del motor ERM (`RTP = 127`) y preservar energía para el radio BLE (`+4 dBm`) y Flash. |
| **8** | **Batería Crítica Nivel 2 (`battery_level == 2`, $\le 3400\text{ mV}$) en `critical_idle` vs en `critical_window_open` (5 min)** | - En `critical_idle`: **triple clic despierta directamente** abriendo `start_critical_window()` (`5 min`), persiste `PENDING_ACK` (sin háptica) e inicia ADV + iBeacon / transmite `0x04`.<br/>- Al vencer los `5 min`, vuelve a `enter_critical_idle()` conservando `joya/emergency` en NVS. | - En `critical_idle`: **1 clic ignorado**.<br/>- Durante `critical_window_open` (`5 min`, tras 2 o 3 clics): **sí funciona** (sin háptica) si no hay emergencia activa, persistiendo `joya/routine_event` y transmitiendo `0x02`. | En `v2.4.0` se eliminó la barrera previa que obligaba a hacer doble clic antes de triple clic en batería crítica: una emergencia despierta directamente la ventana de rescate de 5 minutos. |
| **9** | **Suspensión lógica manual (`EV_BTN_SUSPEND_REQUEST`, hold `5..14,99 s`)** | - En `suspended_idle`: **triple clic despierta directamente** (`suspended_idle = false`), persiste `PENDING_ACK`, vibra `2000 ms` e inicia ADV + iBeacon.<br/>- Si se suspende durante una emergencia activa: corta BLE pero **conserva `joya/emergency`**. | - En `suspended_idle`: **1 clic ignorado**.<br/>- Si había una rutina pendiente en `joya/routine_event` y la usuaria suspende con 5 s, la rutina **se conserva en NVS** y se enviará al despertar y autenticar. | El reposo de 5 s silencia radio y clics ordinarios, pero nunca bloquea el disparo directo de una emergencia con 3 clics. |
| **10** | **Emergencia previa activa (`PENDING_ACK` vs `ACKED`) cuando ocurre nueva acción** | - Nuevo triple clic en `PENDING_ACK`: vibra `2000 ms` (idempotente en NVS/backoff; asegura ADV si despertó).<br/>- Nuevo triple clic en `ACKED`: pasa a `PENDING_ACK`, escribe en NVS y **reinicia envíos `0x04`**. | En ambos subestados (`PENDING_ACK` y `ACKED`), `EV_BTN_1_PULSE`, `0x46` (`ROUTINE_ACK`), `0x44` (`FRIEND_EMERGENCY`) y `0x72` (`HAPTIC_DIAGNOSTIC`) son **ignorados**; `0x45` (`FRIEND_ROUTINE`) **sí se reproduce**. | Protege la prioridad de la emergencia propia permitiendo a la vez recibir avisos de acompañamiento (`0x43` / `0x45`) y re-alertar con 3 clics tras un `ACK` previo. |
| **11** | **Rutina previa pendiente en `joya/routine_event` cuando ocurre nueva rutina o emergencia** | Al llegar `EV_BTN_EMERGENCY`: limpia `routine` y escribe primero tombstone `0` en `joya/routine_event` y luego `1` en `joya/emergency`, **descartando la rutina previa**. | Al llegar un nuevo `EV_BTN_1_PULSE`: mantiene `pending = true`, reinicia `sent_on_connection = false` y evita reescribir NVS si ya estaba persistida. | Un ACK `0x46` en tránsito del envío anterior no borrará el nuevo clic hasta que se transmita un nuevo `0x02` en la conexión actual. |
| **12** | **Errores de Flash/NVS (`storage_init` fallido o `settings_save_one` / `settings_delete` con error)** | Actualiza siempre `joya_emergency_phase` en RAM primero (`return 1`), emite `DIAG_ERROR_FLASH_WRITE (0xE1)` y **opera normalmente en RAM** mientras no se reinicie el MCU. | Actualiza siempre `pending_routine_event` en RAM primero, marca `pending_routine_dirty = true` ante fallo de escritura (`0xE1`) y opera normalmente con `routine` en RAM. | Degradación elegante (*fail-operational* en RAM): un fallo de memoria Flash nunca impide disparar y confirmar una emergencia o rutina en la sesión viva. |
| **13** | **Errores de envío BLE (`bt_gatt_notify < 0` o fallo al iniciar advertising)** | - Fallo en `bt_gatt_notify`: reporta `DIAG_ERROR_BLE (0xE4)`, conserva `PENDING_ACK` y reintenta en el próximo escalón (`1s..30s`).<br/>- Fallo en ADV tras desconectar: `EV_BLE_RESTART_ADVERTISING` reintenta hasta 3 veces cada `5 s`. | - Fallo transitorio (`!= -ENOTCONN`) en `try_send_pending_routine`: reporta `0xE4`, mantiene `sent_on_connection = false` y **reintenta a los `200 ms`** (`auth_delivery_retry_work`). | Ningún fallo transitorio de buffers BLE ni caída del enlace dentro del timeout de supervisión (`12 s`) da por entregada prematuramente una rutina sin `0x46`. |
