# Control por OSC: lo que funciona y lo que no (Mixbus 11.3)

OSC UDP `3819` en `127.0.0.1`. Con `address-only="1"` en la config se aceptan
**ambas** formas: `/strip/{ssid}/gain` y `/strip/gain {ssid, valor}`.

`ssid` = `order + 1` (pistas 1..N, mixbuses N+1..N+12, master al final).

## Verificado con evidencia (send → guardar → diff del XML)

| Acción | Dirección | Nota |
|---|---|---|
| Fader | `/strip/{ssid}/gain {dB}` | **dB directo**, la más fiable |
| Trim | `/strip/{ssid}/trimdB {dB}` | |
| Fader por curva | `/strip/{ssid}/fader {0..1}` | 0.5→−10.5 dB, 0.75→−1.0, 1.0→+6.0 |
| Mute / Solo | `/strip/{ssid}/mute` · `/solo` `{0\|1}` | |
| Pan | `/strip/{ssid}/pan_stereo_position {0..1}` | **invertido**: `osc = 1 − ardour` |
| Master | `/master/gain {dB}` · `/master/mute` | |
| Selección | `/strip/select {ssid} {1}` | habilita el namespace `/select/*` |
| Transporte | `/transport_play`, `/transport_stop`, `/loop_toggle` | |
| Marcadores | `/prev_marker`, `/next_marker`, `/add_marker` | relativo sí |
| Guardar | `/save_state` | funciona incluso con la GUI bloqueada |

## Lo que NO funciona (probado a fondo)

* **`/locate`** (segundos, muestras float o int): no mueve el playhead.
* **`/goto_marker {índice}`**: tampoco. Salto absoluto sintetizado:
  `/goto_start` + k × `/next_marker` (≈40 ms entre paquetes).
* **EQ y compresor del canal**: los strings del binario son *feedback*, no entradas.
  `/select/eq_*` y `/strip/plugin/parameter` mudos en todos los formatos probados.
  El control fino de EQ/dinámica se queda en la GUI.
* **`/access_action`** no dispara scripts Lua de usuario en esta versión.

## Cuidado con `/select/*`

Sin una llamada previa a `/strip/select`, `/select/gain` actúa sobre el **master**
(que está seleccionado por defecto). Es un clásico: subes un fader y te llevas el
master 3 dB arriba sin darte cuenta.

## Cómo verificar un comando OSC

1. `tcpdump`-mental: envía el paquete, luego `/save_state`.
2. Lee el XML y compara el valor concreto (`gaincontrol`, `pan-azimuth`, `Master
   Pan`…).
3. Si el valor no cambia, **el comando no hace lo que crees**, aunque no dé error.

No heredes listas de comandos "de la documentación": en este ecosistema la mitad de
las direcciones existen pero no están cableadas a nada.
