# Formato de sesión (`.ardour`, `version="7003"`)

Notas verificadas contra sesiones reales de **Mixbus 11.3** (que usa el motor y el
formato de Ardour 8.x). Todo lo que sigue se puede comprobar abriendo el `.ardour`
como XML: es texto plano, legible con cualquier editor.

## 1. Esqueleto

```xml
<Session version="7003" uuid="..." name="Mi Sesión" sample-rate="48000"
         id-counter="417995" rg-counter="839" name-counter="1" event-counter="16246">
  <ProgramVersion .../>
  <EngineState .../>
  <Config>...</Config>          <!-- decenas de opciones -->
  <Sources>...</Sources>        <!-- ficheros de audio referenciados -->
  <Regions>...</Regions>
  <Locations>...</Locations>    <!-- marcadores y rangos -->
  <Routes>      ... </Routes>   <!-- aquí está todo lo interesante -->
  <Playlists>   ... </Playlists>
  <RouteGroups> ... </RouteGroups>
  <TempoMap>    ... </TempoMap>
</Session>
```

Cosas prácticas:

* `id-counter` es el contador de ids internos. Al **añadir** elementos por cirugía
  hay que incrementarlo por encima del id máximo usado, o el DAW puede reutilizar ids.
* `sample-rate` es la frecuencia de la sesión; las posiciones de los marcadores van
  en *ticks*, no en segundos (ver §4).

## 2. Rutas (`<Route>`)

Cada pista, bus y master es un `<Route>`:

```xml
<Route version="7003" id="4868" name="01 Kick" route-group="DRUMS"
       default-type="audio" active="1" metering-point="MeterPostFader">
  <PresentationInfo order="0" flags="AudioTrack,OrderSet" color="1113370111"/>
  <Pannable>
    <Controllable name="pan-azimuth" id="97"  flags="" value="0.5"/>
    <Controllable name="pan-width"   id="101" flags="" value="1"/>
    <Controllable name="pan-elevation" id="99" flags="" value="0"/>
  </Pannable>
  <Processor type="amp" name="Amp">
    <Controllable name="gaincontrol" flags="GainLike" value="1.0404"/>
  </Processor>
  <Processor type="mbsend" name="Mixbus Send">
    <!-- 12 envíos ocultos: ver mixbus-parameters.md -->
  </Processor>
</Route>
```

Trampas que cuestan horas:

| Trampa | Realidad |
|---|---|
| "El tipo de ruta está en `Route`" | Está en **`PresentationInfo flags`**: `AudioTrack`, `AudioBus`, `Mixbus`, `MasterOut`. |
| "`pan-width` es un atributo de `Route`" | Es un `<Controllable>` dentro de **`<Pannable>`**. Un `grep pan-width="0"` no encuentra nada; hay que mirar `value="0"`. |
| "El fader es un atributo" | Es el `Controllable name="gaincontrol"` del `Processor type="amp" name="Amp"`, en **lineal** (`1.0` = 0 dB). |
| "Renombrar un bus rompe el ruteo" | No: la UI cambia solo el atributo `name` del `Route`; los nombres de **puerto** no cambian y las conexiones siguen válidas. |
| "`order` es el número de bus" | `order` es la posición del strip. Los mixbuses van después de las pistas, en orden. Para el bus N: ordenar los routes con `Mixbus` en sus flags y tomar el índice N−1. |

## 3. Grupos (`<RouteGroup>`)

```xml
<RouteGroup id="900001" name="DRUMS" rgba="1113370111" routes="5346 5823 6300 "/>
```

`routes` es una lista **de ids de Route**, separada por espacios, con espacio final.
Si borras una ruta hay que quitarla también de aquí o el grupo queda apuntando a
un id inexistente.

## 4. Marcadores y tiempo (`<Locations>`)

Los `Location` con `flags="IsMark"` son marcadores. Su `start` es un **posición en
ticks en formato `b<ticks>`**:

```
ticks = segundos * BPM * 32        (a 96 BPM: 3072 ticks/s)
```

Un cambio de tempo explícito vive en `<TempoMap>`; los cambios de tonalidad no
tienen representación propia: se documentan en el nombre del marcador.

## 5. Snapshots: la trampa más cara

Una sesión puede tener **varios ficheros** en su carpeta:

```
Mi Sesion.ardour            <- canónico (lo que abre "Recientes > Mi Sesion")
Mi Sesion-Dia1.ardour       <- snapshot
Mi Sesion-Dia2.ardour       <- snapshot
```

Si editas un snapshot, el DAW sigue abriendo el canónico al elegir la sesión por
nombre, y parece que "no se ha cambiado nada". Comprobaciones útiles:

* El título de la ventana muestra `*Sesión` cuando hay cambios sin guardar.
* `<carpeta>/instant.xml` guarda `LastUsedSnapshot`.
* Si quieres que no haya ambigüedad, **sincroniza el canónico** con el snapshot
  bueno, conservando el `uuid` propio del canónico.

## 6. Qué NO tocar a mano sin necesidad

* `<Sources>` y `<Regions>`: borrar una ruta **no** borra sus ficheros de audio
  (las fuentes son compartidas), pero editar estas secciones a mano sí puede dejar
  la sesión inconsistente. Borra rutas, no fuentes.
* Los nombres de **puerto** (`<IO>`, `<Port>`): cambiarlos rompe conexiones.
