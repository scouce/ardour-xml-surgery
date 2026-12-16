# Protocolo de cirugía seguro

Editar el `.ardour` es rápido y reversible **si se respeta el orden**. Lo que sigue
no son sugerencias: cada punto existe porque su omisión ya costó trabajo perdido.

## Regla 0 — El DAW cerrado, siempre

El DAW guarda la sesión desde memoria al salir. Si editas el fichero con la
aplicación abierta, tu cirugía desaparece en el siguiente guardado (o en el cierre).

Corolarios:

* El `config` (`%LOCALAPPDATA%\Mixbus11\config`) **también** se reescribe al salir:
  cambiar rutas de plugins con la app abierta es perder el cambio.
* Cerrar "a lo bruto" con cambios sin guardar pierde trabajo. Guarda primero
  (`/save_state` por OSC también vale) y cierra después.

## Regla 1 — Backup antes de tocar

Una copia fechada al lado del original, por paso:

```
Mi Sesion.ardour.pre-routing-153012.bak
Mi Sesion.ardour.pre-borrado-160045.bak
```

`Session.save()` lo hace automáticamente (`backup=True` por defecto).

## Regla 2 — Dry-run primero, y con datos reales

Toda operación debe poder previsualizarse. En este repo:

```bash
python mbx.py assign Sesion.ardour "01 Kick" --bus 1 --dry
```

El dry-run con la sesión real es lo que caza los errores de índice/parseo antes de
escribir nada.

## Regla 3 — Idempotencia

Ejecutar dos veces la misma operación no debe cambiar nada la segunda vez. Es la
forma más barata de detectar que tu lógica miente: si la segunda pasada reporta
cambios, algo no está quedando como crees.

```bash
python mbx.py mono Sesion.ardour          # aplica
python mbx.py mono Sesion.ardour          # debe decir "sin cambios"
```

## Regla 4 — Verificación independiente

Nunca te fíes del propio script. Después de aplicar, **verifica por otra vía**:
contar rutas, listar buses con un parser distinto, mirar el XML a mano, o abrir la
sesión y confirmar en pantalla.

Caso real: un script de borrado reportó "OK" en su propia verificación y no había
persistido nada; solo se detectó contando las `<Route>` con un parser separado.
Conclusión: la verificación va **fuera** del script que aplica.

## Regla 5 — Snapshots y canónico

Editar un snapshot no cambia lo que abre el DAW al elegir la sesión por nombre
(ver `session-format.md` §5). Decide explícitamente qué fichero es la verdad y, si
hace falta, sincroniza el canónico conservando su `uuid`.

## Regla 6 — Un cambio, un paso

Agrupar cinco cambios en una sola pasada hace imposible saber cuál rompió la sesión.
Pasos pequeños + backup por paso = siempre se puede volver atrás en 5 segundos.

## Checklist mínimo

- [ ] DAW cerrado
- [ ] Backup (o `backup=True`)
- [ ] Dry-run con la sesión real
- [ ] Aplicar
- [ ] Segunda pasada: sin cambios
- [ ] Verificación independiente (contar/parsear/ver)
- [ ] Abrir sesión y confirmar en pantalla
- [ ] Guardar y comprobar que el fichero contiene lo esperado
