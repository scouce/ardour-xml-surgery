# Caché de plugins: por qué "instalado" no es "disponible"

La lista de plugins del selector **no** se construye recorriendo tus carpetas de
plugins: se construye al arrancar, leyendo ficheros de caché.

```
%LOCALAPPDATA%\Mixbus11\cache\vst\*.v2i    VST2   (uno por plugin)
%LOCALAPPDATA%\Mixbus11\cache\vst\*.v3i    VST3
%LOCALAPPDATA%\Mixbus11\cache\vst2_x64_blacklist.txt
%LOCALAPPDATA%\Mixbus11\cache\vst3_x64_blacklist.txt
```

Consecuencias:

* Una ficha creada ⇒ el plugin aparece **tras reiniciar** el DAW. La sesión abierta
  no recarga la lista en caliente.
* Las rutas de `plugin-path-vst` / `plugin-path-vst3` del `config` solo sirven para
  **escanear**. El orden importa: si una carpeta no está, sus plugins no se indexan
  aunque el `.vst3`/`.dll` exista.
* El `config` se reescribe al salir: edítalo con la aplicación cerrada.

## Escáneres por línea de comandos

Los binarios del DAW se pueden usar directamente:

```bash
ardour-vst3-scanner.exe --force --verbose "C:\...\Plugin.vst3"
ardour-vst-scanner.exe  --force --verbose "C:\...\Plugin.dll"
```

Aceptan varios ficheros por invocación y escriben la ficha en la caché. Salida útil:
`Found Plugin: <nombre>` y el XML de la ficha (`category`, `n_inputs`, `n_outputs`,
`n_aux_inputs`…).

`plugin_index.py` de este repo los orquesta para escanear carpetas enteras.

## El truco `cwd + PATH` (DLLs con dependencias)

Algunos fabricantes (p. ej. los VST2 de MAGIX/Boris FX) cargan su propio runtime
desde el directorio del DLL. Invocados desde otro sitio, **bloquean el escáner
indefinidamente**. Solución verificada:

```
cwd  = carpeta del .dll
PATH = esa carpeta ; %PATH%
```

Resultado medido: 22/22 plugins indexados, 0 timeouts (sin eso: timeout en todos).
Los instrumentos de esa misma familia siguen colgándose incluso así: su runtime no
arranca fuera de su host. Ahí no hay nada que arreglar.

## Duplicados por identificador

Un plugin instalado en dos carpetas (versión normal y `_SE`, o dos productos del
mismo fabricante) comparte **unique ID**. Se indexa uno, se elige carpeta y se
borran la ficha y la ruta del duplicado; si no, aparecen dos entradas idénticas y
una de ellas puede resolver a la ruta equivocada.

## Instrumentos ≠ efectos

Un instrumento (sintes, samplers) **no aparece nunca** en la lista de inserts de una
pista de audio: aparece en el **slot de instrumento** de una pista MIDI. Si lo buscas
en el sitio equivocado, parece que falta.

## "Missing Plugins"

Si purgas la caché (o borras fichas) de plugins que una sesión usa, el DAW avisará
al abrirla y te ofrecerá olvidarlos: eso **borra los insertos** del proyecto.

> Antes de tocar `cache/vst`, copia la carpeta entera:
> `cp -r cache/vst cache/vst.bak-$(date +%H%M%S)`.

## Formatos aceptados

LV2, VST2 y VST3 (más los internos del DAW). **No** carga AAX/AVX, OpenFX de Adobe
ni plugins de vídeo: si un paquete "no aparece", comprueba el formato antes de
sospechar de la configuración.

## Licencias

Un plugin puede estar perfectamente indexado y aun así negarse a procesar por
licencia (mensajes del tipo *"the license storage is corrupted"*). En ese caso el
problema no está en la caché ni en las rutas: está en el sistema de licencias del
fabricante. Comprueba primero si la licencia existe en la máquina antes de tocar
nada del DAW.
