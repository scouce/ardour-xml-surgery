# Triaje de crashes: leer un stack en lugar de adivinar

Dos fuentes, y conviene cruzar ambas:

1. **Crash log del DAW** (DrMingw en Ardour/Mixbus):
   `%LOCALAPPDATA%\Mixbus11\CrashLog\Mixbus-<versión>-crash-<epoch>.txt`
   Contiene stack con **nombres de función**, módulos cargados y versión.
2. **Visor de eventos de Windows** (log `Application`, evento id `1000`):

```powershell
Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=(Get-Date).AddHours(-4)} |
  Where-Object { $_.Message -match 'Mixbus' } |
  Select-Object TimeCreated, @{n='Msg';e={$_.Message.Substring(0,400)}}
```

Da el módulo que falla, el **código de excepción** y el **offset**.

## Cómo interpretarlo

* **Mismo offset dos veces = reproducible**, no aleatorio. Busca la acción concreta
  que lo dispara; no es "inestabilidad".
* Lee el stack **hasta la primera función del motor** (`ardour-*.dll`). Lo de arriba
  suele ser una utilidad de mezcla (`mix_buffers*`), lo de abajo el hilo de audio.
* Si en el stack **no hay ningún plugin**, el crash no es de un plugin.
* `0xC0000005` = access violation (lectura/escritura de memoria inválida). Un buffer
  liberado mientras el hilo de audio lo mezcla produce exactamente eso.

## Ejemplo real (Mixbus 11.3)

```
ardour-3.dll!x86_avx512f_mix_buffers_no_gain      <- lectura de buffer inválido
ardour-3.dll!ARDOUR::AudioTrigger::audio_run<true>
ardour-3.dll!ARDOUR::TriggerBox::run_cycle
ARDOUR::Route::process_output_buffers -> run_route -> Graph
Exception 0xC0000005, offset 0x5b7302 (idéntico en dos crashes)
```

Lectura: el motor de disparo de clips (la página de *cues*) está mezclando el buffer
de un clip mientras ese buffer se crea o libera. Consecuencias prácticas:

* Es un bug del motor, no del proyecto ni de un plugin: no hay frames de plugin.
* Se evita no machacando el mismo slot: disparar de uno en uno, con el transporte
  parado, y guardar antes de jugar con cues.
* El informe útil para soporte es **el fichero de crash log** + versión + pasos.

## Higiene que ahorra disgustos

* Guarda **antes** de cualquier maniobra arriesgada (crashes, cambios de buffer,
  plugins nuevos). Un crash se lleva todo lo posterior al último guardado.
* El crash log se escribe en el momento: si el DAW se cuelga *sin* generar fichero,
  mira el visor de eventos igualmente.
* Anota la hora de la maniobra: con dos eventos en el visor, la hora te dice cuál es.
