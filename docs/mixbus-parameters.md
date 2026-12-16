# El "POST oculto": mapa de parámetros de los envíos a mixbus

Mixbus no guarda el ruteo a mixbuses como una lista de conexiones: cada ruta lleva
un `Processor` de tipo `mbsend` con **60 parámetros numerados** (12 mixbuses × 4
controles + master + pre-fader). El atributo `parameter` es la clave.

Mapa verificado (N = 1..12):

| Control | `parameter` |
|---|---|
| `Master Assign` (salida directa al master) | `0` |
| `Master Pan` | `1` |
| `Mixbus N: Assign` | `4N − 2` |
| `Mixbus N: Level` | `4N − 1` (lineal, `1` = 0 dB) |
| `Mixbus N: Pan Enable` | `4N` |
| `Mixbus N: Pan` | `4N + 1` |
| `Mixbus N: Pre Fader` | `50 + (N − 1)` |

Ejemplos: MB1 assign = **2**, MB8 = **30**, MB9 = **34**, MB12 = **46**.

```xml
<Processor type="mbsend" name="Mixbus Send">
  <Controllable name="Master Assign"  parameter="0"  value="0"/>
  <Controllable name="Master Pan"     parameter="1"  value="0.5"/>
  <Controllable name="Mixbus 1: Assign" parameter="2" value="0"/>
  <Controllable name="Mixbus 1: Level"  parameter="3" value="1"/>
  ...
  <Controllable name="Mixbus 12: Assign" parameter="46" value="0"/>
  <Controllable name="Mixbus 12: Level"  parameter="47" value="1"/>
</Processor>
```

## Reglas para un ruteo sano

1. **Un solo bus activo por pista.** Al asignar, poner a `0` todos los demás
   `Mixbus N: Assign` de esa ruta. Dos assigns activos = señal duplicada en dos
   buses y niveles imposibles de razonar.
2. **Cero pistas al master directo especiales.** Flujo de consola: cada pista va a
   su mixbus (`Master Assign = 0`). Las rutas sin bus (referencias, returns vacíos)
   son la excepción, y van con `Master Assign = 1` y todos los buses a `0`.
3. **`Level` es lineal, no dB.** `-6 dB → 0.5012`. El toolkit convierte por ti.

## Por qué esto importa (y no vale "hacerlo por la UI")

* El nombre del parámetro y su posición **no coinciden**: `Mixbus 9: Assign` es el
  parámetro 34, no el 9.
* Un assign mal puesto *parece* funcionar (el DAW no protesta) pero no enruta.
* Los scripts oficiales basados en "aux send" no aplican a Mixbus 11: los envíos
  reales viven en este processor.
* Editar el XML es además la única forma de arreglar rutas que la UI esconde
  (strips colapsados, buses `MixbusEditorHidden`).

Toda esta información se obtuvo comparando la asignación hecha a mano en una sesión
real con el XML resultante; si cambias de versión mayor, **vuelve a verificarlo**
antes de fiarte: el formato es estable, la numeración de parámetros puede no serlo.
