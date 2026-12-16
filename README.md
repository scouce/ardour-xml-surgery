# ardour-xml-surgery

Herramientas y notas para **editar sesiones de Ardour / Mixbus por XML**, con el DAW
cerrado: ruteo a mixbuses, paneo, renombrados, colores, borrado de pistas, y el
mantenimiento de la caché de plugins.

Nace de un problema muy concreto: hay cambios de sesión que la interfaz no deja
hacer (o deja hacer mal), y otros que hay que repetir en decenas de pistas. El
`.ardour` es XML legible, así que se puede editar de forma **determinista,
verificable y reversible**.

> Extraído y generalizado a partir de trabajo real en Mixbus 11.3. Este repositorio
> no contiene audio, sesiones ni ningún dato de proyectos: solo la herramienta y el
> conocimiento del formato.

## Qué hay aquí

```
ardoursession/           librería: parseo, modelo de rutas y operaciones
  session.py             lectura/escritura, mapa de parámetros, helpers
  surgery.py             operaciones concretas (idempotentes, con informe)
mbx.py                   CLI de cirugía (list, assign, master, mono, delete…)
plugin_index.py          indexado de VST2/VST3 en la caché del DAW
docs/                    el conocimiento: formato, parámetros, protocolo, caché, crashes, OSC
examples/                una sesión sintética de ejemplo
tests/                   suite de tests sobre sesiones sintéticas
```

## Instalación

Solo stdlib para la herramienta (Python ≥ 3.10). Para los tests:

```bash
pip install pytest
```

## Uso rápido (CLI)

```bash
# qué hay dentro
python mbx.py list "Mi Sesion.ardour"

# ruteo: la pista "01 Kick" al mixbus 1 (limpia cualquier otro assign)
python mbx.py assign "Mi Sesion.ardour" "01 Kick" --bus 1

# una referencia, directa al master
python mbx.py master "Mi Sesion.ardour" "99 Ref Mix"

# todo el proyecto a mono (width 0, centro)
python mbx.py mono "Mi Sesion.ardour"

# renombrar el mixbus 9
python mbx.py rename-bus "Mi Sesion.ardour" 9 NY

# borrar una pista (y limpiar su grupo)
python mbx.py delete "Mi Sesion.ardour" "29 Return vacío"

# restaurar el flag AudioBus que Lua rompe al colorear
python mbx.py fix-flags "Mi Sesion.ardour"
```

Todos los comandos aceptan `--dry` (muestra el plan y no escribe) y dejan un
`.pre-<hora>.bak` antes de sobrescribir.

## Uso como librería

```python
from ardoursession import Session, surgery

s = Session.load("Mi Sesion.ardour")
surgery.assign_to_mixbus(s, "07 Bass DI", 2)
surgery.set_track_gain_db(s, "07 Bass DI", -3.0)
surgery.rename_mixbus(s, 8, "REVERB")
print(s.bus_names())
s.save()                    # con backup automático
```

## Índice de documentación

| Documento | Qué explica |
|---|---|
| [docs/session-format.md](docs/session-format.md) | estructura del `.ardour`, flags, trampas de identificación, snapshots |
| [docs/mixbus-parameters.md](docs/mixbus-parameters.md) | el mapa de parámetros del POST oculto (`4N−2`, `4N−1`…) |
| [docs/surgery-protocol.md](docs/surgery-protocol.md) | protocolo seguro: DAW cerrado, dry-run, idempotencia, verificación independiente |
| [docs/plugin-cache.md](docs/plugin-cache.md) | caché `.v2i/.v3i`, escáneres CLI, truco `cwd+PATH`, duplicados, blacklists |
| [docs/crash-triage.md](docs/crash-triage.md) | leer crash logs y el visor de eventos; caso real AVX512/TriggerBox |
| [docs/osc-control.md](docs/osc-control.md) | direcciones OSC que funcionan y las que no |

## Alcance y no-objetivos

**Hace:** leer y editar el XML de sesión; ruteo, niveles, paneo, nombres, colores,
borrado; indexar plugins por CLI; documentar el formato con evidencia.

**No hace:** procesar audio, sustituir la UI para trabajo creativo, generar sesiones
desde cero con audio real, ni tocar plugins de vídeo (AAX/OFX no se cargan en este
host). Tampoco automatiza decisiones de mezcla: los buses, nombres y colores son
parámetros que pones tú.

## Seguridad

1. **Cierra el DAW.** Guarda desde memoria al salir y pisará tus cambios.
2. **Backup por paso.** El código lo hace, pero no lo desactives a la ligera.
3. **Dry-run con tu sesión real** antes de aplicar.
4. **Verifica por fuera**: contar rutas, listar buses con un parser distinto, abrir
   la sesión y mirar.
5. `delete` borra la **ruta**, no los ficheros de audio (las fuentes son compartidas).

## Tests

```bash
python -m pytest -q
```

Los tests construyen sesiones sintéticas (`tests/session_factory.py`) y comprueban:
mapa de parámetros, que asignar a un bus limpia los demás, idempotencia, mono, dB↔lineal,
borrado con limpieza de grupos, restauración del flag `AudioBus` y el backup al guardar.

## Licencia

MIT. Ver [LICENSE](LICENSE).

## Créditos

Ardour y Mixbus son proyectos de Ardour Community y Harrison Consoles respectivamente.
Este repositorio no es oficial ni está afiliado; documenta formato de fichero y
automatiza ediciones offline.
