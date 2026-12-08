# Protocolo de rutina vigente

Joya no mantiene estado ON/OFF de rutina. Cada pulsación válida produce el evento `0x02`; la aplicación decide el nuevo estado. El patrón háptico de rutina se mantiene. Un único evento puede estar pendiente de confirmación y Joya retransmite `0x02` cada 5 segundos hasta recibir `0x46` (un solo byte) por una conexión autenticada.

Si falla `bt_gatt_notify()` o se desconecta el enlace, el evento continúa pendiente. Con APP_ID registrado, el evento producido sin conexión se guarda en `joya/routine_event` y se entrega después de autenticar. La emergencia tiene prioridad y descarta la rutina pendiente. La clave antigua `joya/routine` no se interpreta como estado ni evento.

Pulsaciones nuevas durante un evento pendiente se agrupan en el mismo slot; cada una conserva la vibración. El ACK no identifica eventos, por lo que la app debe tratar retransmisiones como duplicados. Un ACK tardío tras confirmar un evento y generar otro en la misma conexión puede confirmar el nuevo: el protocolo de un byte no permite distinguirlos. Para eliminar esa ambigüedad se necesitaría un identificador de evento en ambos mensajes.

`0x03`, `0x47` y `0x48` están retirados. `0x73` solicita una nueva lectura de tensión y la respuesta sale por `BATTERY_MEASUREMENT`. `0x46` con longitud distinta de uno se rechaza; sin evento pendiente no cambia nada.
