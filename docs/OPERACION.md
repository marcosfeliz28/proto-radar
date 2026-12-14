# Operación de Proto Radar en Windows

El Programador de tareas y el reinicio no se probaron en la PC de Marcos. No se creó ninguna tarea. No detener, duplicar ni reutilizar la base de observación ORD-018 para probar este guion.

## Iniciar y verificar

1. En la carpeta `app`, confirma Python con `py -3 --version` y obtén su ruta con `py -3 -c "import sys; print(sys.executable)"`. Identifica la base activa (`RADAR_DB`, o `app\radar.sqlite` si no se configuró) y prepara una carpeta privada de registro fuera del repo.
2. En una ventana de mantenimiento, ejecuta `py -3 -B radar.py --check` con la configuración prevista. Antes de iniciar, verifica que el puerto elegido esté libre, `HOST=127.0.0.1`, modo LAN apagado, Telegram sin configurar en variables y `.env`, y sin claves de Binance. No usar `--open`.
3. Para persistir: en [Programador de tareas](https://learn.microsoft.com/en-us/windows/win32/taskschd/boottrigger), crea una tarea `Proto Radar` con cuenta ordinaria, sin privilegios elevados, opción de ejecutar aunque la sesión esté cerrada y desencadenador **al iniciar el sistema** con un minuto de retraso. Si Windows solicita credencial, introdúcela tú en el diálogo del sistema. Usa la ruta de `app` como «Iniciar en» y una acción que lance el Python verificado. Ejemplo de programa `C:\Windows\System32\cmd.exe`, argumentos:

```text
/d /c "set "RADAR_LAN=0" && set "HOST=127.0.0.1" && set "RADAR_DB=C:\RadarDatos\radar.sqlite" && "C:\RutaPython\python.exe" -u -B radar.py >> "C:\RadarDatos\logs\radar.log" 2>&1"
```

Sustituye rutas y crea antes las carpetas. En Configuración, permite arranque manual y tres reintentos, quita el límite de duración y elige [no iniciar otra instancia](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-multipleinstances). La tarea no impide suspensión. Si se configura para correr con batería, evalúa autonomía primero.

Prueba manualmente antes del reinicio: `Invoke-RestMethod http://127.0.0.1:8765/health` y abre `/next/`. Cargar el panel no demuestra que el proveedor responda. Revisa Historial y las últimas líneas del registro con `Get-Content ... -Tail 50`. Si el proveedor devuelve 403 o 451, detén y registra el bloqueo; no busques un rodeo. En ventana de mantenimiento, verifica un reinicio real, sin depender de iniciar sesión. Registra fecha, hora, evidencia y problemas.

Para detener, deshabilita la tarea, selecciona **Finalizar** y verifica el puerto con `Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue`. No termines procesos sin identificar. Para reanudar: **Habilitar → Ejecutar**. La salida se agrega al log; archívalo de forma privada, con la tarea detenida. Para prueba LAN manual sigue RDR-013 después de su integración. No redirijas su consola porque puede mostrar la clave; no abras puertos del router.

## Captura diaria de observación (ORD-024)

1. Tras revisar e integrar la rama, desde `app` prueba `py -3 -B tools/captura_diaria.py --port 8765`; usa el puerto que muestra la consola del Radar (ahora 8765, no el anterior 18764).
2. Obtén la ruta absoluta de Python con `py -3 -c "import sys; print(sys.executable)"`.
3. En **Programador de tareas → Crear tarea**, usa tu cuenta ordinaria, sin privilegios elevados; introduce tú cualquier credencial que pida Windows.
4. Selecciona un desencadenador **Diariamente** a la hora local elegida (21:25 en Santo Domingo = 01:25 UTC al día siguiente).
5. Acción **Iniciar un programa**: ruta de Python del paso 2; argumentos `-B "C:\Ruta\proto-radar\app\tools\captura_diaria.py" --port 8765 --formato-evaluacion`; «Iniciar en»: ruta absoluta de `app`.
6. Marca **No iniciar otra instancia**; ejecuta una vez y revisa el resultado y `%LOCALAPPDATA%\ProtoRadar\capturas`. Solo Marcos crea la tarea.

La captura consulta solo el puerto local, sin redirecciones ni credenciales. Para `/api/episodes` reúne una lista única por ID (`limit=500`, máximo 100 páginas y 32 MiB de cuerpos), con `complete: true` solo si cubre el total anunciado sin inconsistencias. Si falla una página, cambia el total o se repite un ID, conserva solo las filas únicas ya recogidas e indica el fallo y el desplazamiento. Salida 0: las cuatro rutas válidas y episodios completos; 1: hueco documentado; 2: error de uso o escritura. Las consultas son secuenciales: ni siquiera `complete: true` garantiza un corte atómico ni sustituye al par conciliado de cierre de RDR-012. No publicar capturas crudas.

## Respaldo y restauración

Desde `app`, con rutas nuevas y de ejemplo:

```powershell
py -3 -B tools/respaldo.py copiar 'C:\RadarDatos\radar.sqlite' 'E:\RadarRespaldo\radar-2026-12-12.sqlite'
py -3 -B tools/respaldo.py verificar 'E:\RadarRespaldo\radar-2026-12-12.sqlite'
py -3 -B tools/respaldo.py restaurar 'E:\RadarRespaldo\radar-2026-12-12.sqlite' 'C:\RadarDatos\radar-restaurada.sqlite'
```

El destino requiere enlaces duros locales (NTFS en Windows, o un sistema compatible); si falla en exFAT o en un recurso de red, usa primero un directorio privado en NTFS. Comprueba `$LASTEXITCODE` tras cada paso y no continúes ante un fallo. No copies un SQLite abierto con el Explorador, no borres los archivos auxiliares y no pruebes sobre la base real. Verifica con datos sintéticos o copia autorizada aislada una restauración a ruta nueva, conservando la anterior. Usa almacenamiento privado cifrado y mantén otra copia fuera del mismo disco. La herramienta no purga ni sobreescribe copias. No se probó el reinicio de Windows ni Safari físico.

Para guardar pares para RDR-012, añade `--formato-evaluacion` al comando (o a sus argumentos en el Programador); solo con `ok` y episodios completos se crea `YYYYMMDDTHHMMSSZ/episodes.json` y `results.json`.
Lee esas carpetas con `tools/evaluacion.py`; una captura incompleta queda en el JSON de diagnóstico y un fallo al exportar se anota allí (salida 2). El par diario no sustituye la conciliación del cierre.
