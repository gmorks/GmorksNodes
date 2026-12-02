# Análisis — Watch Point Web (Etapa 0: inspección)

> Documento de trabajo. Responde, con base en el código real, las preguntas de
> la sección 12 de [`WatchPoint_Web_Spec.md`](WatchPoint_Web_Spec.md) antes de
> proponer ninguna arquitectura. No es la versión final.

**Fecha de revisión:** 2026-12-01
**Alcance:** `watchpoint/` (nodo + ventana Tkinter) y sus dos puntos de integración
reales: el servidor de ComfyUI (`PromptServer`) y el emisor de Discord (`discord/webhook.py`).
**Relación con otros documentos:**
[`ANALYSIS.md`](ANALYSIS.md) / [`REFACTOR_PLAN.md`](REFACTOR_PLAN.md) / [`WORK_LOG.md`](WORK_LOG.md)
cubren la homogeneización de **toda la suite** (ya completada, Etapas E0–E6 + R).
Este documento es específico del **rework Tkinter → Web de Watch Point** y usa
documentos propios para no reabrir ni mezclarse con el historial ya cerrado de
esa refactorización general.

---

## 1. Hallazgo clave antes de diseñar nada

**Ya existe una vía "web" funcionando, sin Tkinter, para la previsualización:**
el widget JS [`watchpoint-floating.js`](../web/watchpoint-floating.js). No abre
pestaña ni servidor propio: vive **dentro de la página de ComfyUI** y:

1. Escucha el evento WebSocket nativo `executed` de ComfyUI
   (`api.addEventListener("executed", ...)`, de `scripts/api.js`).
2. Filtra por `workflowNode.type === "WatchPoint"` y el widget `floating_preview`.
3. Si hay imagen, construye la URL con la ruta nativa `/view` de ComfyUI
   (`api.apiURL("/view?filename=...&type=temp&subfolder=...")`) y la asigna a un
   `<img>` flotante arrastrable.

Esto significa que **ComfyUI ya resuelve, de fábrica, dos de los problemas que
la especificación propone resolver con un backend propio**: la señalización en
tiempo real (su WebSocket) y la entrega de archivos (su ruta `/view` + el
mecanismo de "ui images" temporales que ya usa `node.py::_prepare_preview`).

La ventana **Tkinter** (`windows.py`) es un **segundo canal, paralelo e
independiente**, activado por `monitor_preview` en vez de `floating_preview`.
No usa nada de lo anterior: crea un proceso de UI nativo (hilo + `tk.Tk()`) con
su propio bucle de eventos, zoom/pan, drawer de prompt, menú contextual,
selección de monitor, fullscreen "falso" y diálogo de ajustes.

**Consecuencia para el diseño:** "eliminar Tkinter" no implica construir todo
desde cero. Implica trasladar las funciones de `WatchPointWindow`/`WindowManager`
(zoom, pan, fullscreen multi-monitor, drawer de prompt, guardar/copiar imagen,
ajustes) a una página web, reutilizando en lo posible los mismos dos mecanismos
nativos que `watchpoint-floating.js` ya usa con éxito — en vez de levantar un
servicio HTTP/WebSocket nuevo e independiente del de ComfyUI.

---

## 2. Respuestas a las preguntas de la sección 12 del Spec

### 2.1 ¿Cómo quedó organizada la refactorización actual de `watchpoint/`?

División ya hecha en la Etapa 5 del refactor general (ver `WORK_LOG.md`), **sin
cambios de comportamiento**:

| Módulo | Contenido |
|---|---|
| [`node.py`](../watchpoint/node.py) | `ShutdownRegistry` (limpieza sin `atexit`) + nodo V1 `WatchPoint` + registro + `cleanup_all_watchpoints` |
| [`windows.py`](../watchpoint/windows.py) | `Tooltip`, `WindowManager` (singleton, hilos, watchdog) + `WatchPointWindow` (UI Tkinter) |
| [`settings.py`](../watchpoint/settings.py) | `SettingsManager`: JSON en `watchpoint/watchpoint_settings.json` |
| [`dialogs.py`](../watchpoint/dialogs.py) | `WatchPointSettingsDialog` (ventana ⚙) |
| [`logger.py`](../watchpoint/logger.py) | `WatchPointLogger`: buffer en memoria (100 entradas) + log unificado para avisos/errores |
| [`__init__.py`](../watchpoint/__init__.py) | Reexporta `NODE_CLASS_MAPPINGS`, `NODE_DISPLAY_NAME_MAPPINGS`, `cleanup_all_watchpoints` |

La superficie pública (`node_id = "WatchPoint"`, nombre visible `"👁️ Watch Point"`)
está congelada; no debe tocarse en este rework.

### 2.2 ¿Qué módulos dependen de Tkinter y por qué?

Solo dos, y solo para la ventana de **monitor** (no para la previsualización flotante JS):

- **`windows.py`**: `import tkinter as tk`, `filedialog`, `messagebox`,
  `PIL.ImageTk`. Es la UI completa (canvas, toolbar, drawer, menú contextual,
  fullscreen, guardado/portapapeles).
- **`dialogs.py`**: `import tkinter as tk`. Es el diálogo de ajustes (⚙).

Motivo histórico: antes de que existiera el widget JS flotante, Tkinter era la
única forma de "sacar" la imagen de ComfyUI a una ventana visible e
independiente del grafo. Hoy ese problema ya está resuelto por el lado web con
`watchpoint-floating.js`; Tkinter sobrevive porque acumuló funciones (zoom,
multi-monitor, fullscreen, drawer) que el widget flotante nunca tuvo.

### 2.3 ¿Qué funcionalidades actuales deben preservarse?

Del nodo (`node.py`, intocable en su interfaz):
- Dos entradas booleanas independientes: `floating_preview` (hoy JS) y
  `monitor_preview` (hoy Tkinter). Comportamiento **no bloqueante**: si
  `monitor_preview=False`, la ventana existente **no se cierra**, solo deja de
  actualizarse (comentario explícito en el código, línea 92-94 de `node.py`).
- Entrada opcional `opt_signal_text` (el "prompt"/texto que se muestra en el drawer).
- Salida `images` (passthrough) + nodo `OUTPUT_NODE = True`.

De `WindowManager`/`WatchPointWindow` (si se preserva una experiencia equivalente
en la web):
- Una sola ventana global reutilizada entre ejecuciones (no una por imagen).
- Selección de monitor (vía `screeninfo`, con fallback a posición guardada).
- Zoom in/out, zoom 1:1, pan por arrastre, reset.
- Fullscreen "falso" (borderless) que detecta el monitor real bajo el centro
  de la ventana (vía `screeninfo` o la API de Windows `MonitorFromPoint`).
- Drawer lateral con el texto de `opt_signal_text`, mostrable/ocultable.
- Toolbar mostrable/ocultable; tamaño de ventana configurable (fijo o
  "Half/Quarter").
- Guardar imagen como PNG/JPEG (con calidad configurable) y copiar al
  portapapeles de Windows (`win32clipboard`, opcional).
- "Cierre protegido": la X de la ventana **minimiza** en vez de cerrar (evita
  perder la ventana por accidente).
- Persistencia de ajustes (`watchpoint_settings.json`) entre reinicios.
- Watchdog que limpia hilos/ventanas muertos cada segundo.
- `ShutdownRegistry` que limpia todo al apagar ComfyUI sin usar `atexit`.

Del lado JS (`watchpoint-floating.js`, ya es "web", se conserva tal cual salvo
que se decida fusionarlo con la nueva interfaz):
- Ventana flotante arrastrable dentro de la página de ComfyUI, con atajos de
  teclado, posicionamiento por rejilla y control de opacidad vía `localStorage`.

### 2.4 ¿Cómo recibe actualmente el nodo los tensores de imagen?

`WatchPoint.watch(self, images, floating_preview, monitor_preview, opt_signal_text)`
([`node.py:85`](../watchpoint/node.py#L85)) recibe `images` como tensor por lote
(`IMAGE` estándar de ComfyUI). Si `monitor_preview`, convierte **solo
`images[0]`** a `PIL.Image` (`255.0 * tensor.cpu().numpy()` → `np.uint8`) y la
entrega a `window_manager.show_image(pil_img, opt_signal_text)`. Si
`floating_preview`, `_prepare_preview` convierte **todas** las imágenes del
lote y las guarda como PNG temporales (`folder_paths.get_temp_directory()`),
devolviendo la lista estándar `{"filename", "subfolder", "type": "temp"}` que
ComfyUI ya sabe servir por `/view` y anunciar por WebSocket.

### 2.5 ¿Qué mecanismo utiliza para crear y mostrar el preview?

Dos mecanismos **distintos y no coordinados entre sí** (ver §1):

1. **Nativo de ComfyUI** (para `floating_preview`): archivos temporales + salida
   `ui.images` del nodo → ComfyUI emite `executed` por su WebSocket → el JS
   filtra por tipo de nodo y pinta un `<img>` apuntando a `/view`.
2. **Tkinter** (para `monitor_preview`): hilo dedicado por ventana,
   `tk.Tk().mainloop()`, actualización por polling cada 33 ms
   (`root.after(33, self._update_image_loop)`) leyendo `win_data["image"]` bajo
   un `Lock`.

### 2.6 ¿Qué mecanismos de comunicación y extensiones ofrece la versión de ComfyUI objetivo?

Confirmado por el código ya existente en la suite (no son hipótesis):

- **HTTP**: `PromptServer.instance.routes` es un `aiohttp.web.RouteTableDef`
  normal. Ya se usan `routes.get(...)`/`routes.post(...)` en
  [`character_library/editor_routes.py`](../character_library/editor_routes.py)
  y en `wp_list/list_cycler.py` (ruta `/gmorks/wp/list_cycler/reset`). Se
  registran **una vez**, al importar el paquete (`__init__.py:26-32`).
- **WebSocket**: ComfyUI expone el suyo (el que usa `scripts/api.js` en el
  frontend) y ya se consume desde JS (`api.addEventListener("executed", ...)`).
  No hay precedente en la suite de **registrar una ruta WebSocket propia**
  (`aiohttp.web.WebSocketResponse`), pero es una operación estándar de aiohttp
  y el mismo `PromptServer.instance.routes` puede alojarla.
- **Extensiones JS**: `app.registerExtension({ name, setup() {...} })`, servidas
  automáticamente desde `WEB_DIRECTORY = "./web"` (ya usado por las 4
  extensiones actuales).
- **No se usa** (ni hay evidencia de que la versión objetivo lo soporte de forma
  distinta a lo anterior) ningún mecanismo de IPC fuera del proceso de ComfyUI.

### 2.7 ¿Conviene un backend dentro del proceso de ComfyUI o un proceso independiente?

**Recomendación: dentro del proceso** (reusar `PromptServer.instance`), por:

- Ya es el patrón establecido en toda la suite (`character_library`, `wp_list`)
  y funciona sin incidentes documentados en `WORK_LOG.md`.
- Un fallo en un handler HTTP/WS de aiohttp **no tumba el servidor**: aiohttp
  captura la excepción de cada petición/conexión por separado (de hecho los
  handlers ya existentes envuelven todo en `try/except` y devuelven errores
  JSON, nunca dejan caer el proceso).
- Cerrar la pestaña del navegador solo cierra **la conexión WebSocket del
  cliente**; no afecta al hilo de ejecución del workflow ni al resto del
  servidor — esto es cierto tanto si el backend vive dentro como fuera del
  proceso de ComfyUI.
- Evita inventar un protocolo IPC nodo→backend (puerto propio, arranque,
  reintentos, qué pasa si el puerto está ocupado) que el Spec reconoce como "por
  definir" y que no aporta aislamiento real adicional frente a la alternativa
  de abajo.
- Es coherente con el principio del `REFACTOR_PLAN.md` general: "es uso
  personal: priorizar claridad y mantenimiento, no perfección".

**Alternativa a registrar como pendiente de decisión del usuario:** un proceso
separado sí aislaría a Watch Point de un futuro bloqueo de larga duración del
*event loop* de aiohttp (p. ej. si otro nodo de la suite hiciera I/O síncrono
pesado en el mismo loop), pero hoy no hay evidencia de que eso ocurra, y
añadiría un nuevo punto de fallo (arranque/puerto/IPC) a cambio de un beneficio
hipotético. **Se marca como pregunta abierta para el usuario en el plan.**

### 2.8 Si fuera independiente, ¿qué IPC encajaría en Windows?

No aplica con la recomendación de §2.7. Si el usuario prefiere explorarlo más
adelante, la opción más simple en Windows sin dependencias nuevas sería HTTP
local (loopback) entre el nodo y un segundo proceso Python — no Named Pipes ni
ZeroMQ, para no sumar dependencias a una suite que hoy solo usa librería
estándar + `requests`/`PIL`/`numpy`/`screeninfo`/`pywin32` (opcionales).

### 2.9 ¿Cómo se gestionará el inicio, cierre y reinicio del backend?

Con la recomendación de §2.7, no hay "backend" que iniciar/detener por
separado: las rutas se registran una vez al importar el paquete (igual que
hoy) y viven mientras viva el proceso de ComfyUI. El único ciclo de vida nuevo
a gestionar es el de las **conexiones WebSocket de los navegadores** (pueden
abrirse y cerrarse en cualquier momento) y el de un posible **hilo/tarea de
limpieza del historial** (análogo al watchdog actual de `WindowManager`, pero
sin Tkinter).

### 2.10 ¿Cómo se evitará que la falta de backend afecte al workflow?

Como no hay proceso externo que pueda faltar, el riesgo se reduce a: "¿qué pasa
si no hay navegadores conectados cuando el nodo ejecuta?". Respuesta: el nodo
solo debe **publicar el evento y guardar el archivo**; nunca esperar una
confirmación de un cliente. Esto ya es el comportamiento actual de
`_prepare_preview` (no espera nada) y debe mantenerse igual para la nueva
historia/Discord: encolar y seguir, nunca bloquear `watch()`.

### 2.11 ¿Cómo se identificarán las imágenes y ejecuciones?

ComfyUI ya pasa al nodo, como entradas **ocultas** estándar (usadas hoy por
`discord/send_to_discord.py`), `prompt` y `extra_pnginfo`; también existe la
entrada oculta `UNIQUE_ID` (id del nodo en el grafo) en la API V1 de ComfyUI.
Watch Point hoy **no las declara**. Propuesta para el historial: añadir
`"hidden": {"prompt": "PROMPT", "unique_id": "UNIQUE_ID"}` a `INPUT_TYPES` (sin
tocar las entradas visibles) y combinarlas con una marca de tiempo + contador
monotónico propio para el identificador de evento/imagen — igual al patrón que
ya usa `core.atomic_io.unique_stamped_path`.

### 2.12 ¿Cómo se almacenará y limpiará el historial?

No existe hoy ningún historial (ninguna de las dos vías actuales guarda nada
más allá del archivo temporal de ComfyUI, que el propio ComfyUI puede purgar).
Para la Etapa 3 del Spec, la suite ya tiene las piezas: `core.paths.data_dir()`
(`GmorksNodes/data/`, ya usada por `wp_list`) y `core.atomic_io` (escritura
atómica + nombres únicos con sello de tiempo). Un directorio
`GmorksNodes/data/watchpoint_history/` con límite configurable de cantidad
(y, opcionalmente, de antigüedad/espacio) sigue el mismo patrón que
`character_library` usa para su papelera (`TRASH_DIR`).

### 2.13 ¿Qué parte del nodo Discord puede reutilizarse?

Toda la lógica de transporte: [`discord/webhook.py::DiscordSender`](../discord/webhook.py).
Ya es una clase **sin dependencias de ComfyUI** (recibe `webhook_url` y los
ajustes por constructor), ya vive separada del nodo desde la Etapa 5 del
refactor general, y ya expone exactamente lo que el Spec pide: `send_single`,
`enqueue`/`flush` (lote), compresión automática a WebP si se excede
`max_file_size_mb`, respaldo por envío individual si falla el lote, y limpieza
de temporales. Watch Point podría instanciar su propio `DiscordSender` (mismo
patrón que `send_to_discord.py`) leyendo el mismo `config.ini` de `discord/`, o
bien compartir una única instancia — **decisión de diseño pendiente, no de
investigación**: ya se confirmó que es reutilizable tal cual.

### 2.14 ¿Qué pruebas demuestran que cerrar el navegador no afecta a ComfyUI?

Propuesta (a ejecutar en la etapa de verificación de cada fase):
1. Ejecutar un workflow con Watch Point a mitad de camino (nodos antes y
   después), con la pestaña del visor abierta.
2. Cerrar la pestaña (o matar la conexión WS desde DevTools) **durante** la
   ejecución del nodo Watch Point.
3. Confirmar en la consola de ComfyUI que el workflow sigue y termina (los
   nodos posteriores se ejecutan) sin excepciones no capturadas.
4. Reabrir el visor y confirmar que puede reconectarse y (si ya existe
   historial) recuperar el estado.
5. Repetir sin ningún navegador abierto en ningún momento (caso "nadie está
   mirando"): el nodo debe terminar igual de rápido, sin timeouts.

---

## 3. Riesgos específicos de este rework

| Riesgo | Mitigación |
|---|---|
| Duplicar lo que `watchpoint-floating.js` ya resuelve (WS + `/view`) | Reusar el mismo patrón de eventos/archivos en vez de un protocolo nuevo; ver REFACTOR_PLAN §1 |
| Perder funciones de `WatchPointWindow` (zoom, multi-monitor, fullscreen, drawer) al migrar | Inventario completo en §2.3; checklist de paridad por etapa |
| Registrar una ruta WebSocket sin precedente en la suite y romper el arranque | Envolver el registro en `try/except` igual que `editor_routes` (patrón ya probado) |
| Bloquear `watch()` esperando clientes o Discord | Mantener "publicar y seguir"; Discord en background (igual que hoy) |
| Mezclar esta migración con la homogeneización general ya cerrada | Documentos y bitácora separados (este archivo + `WATCHPOINT_WEB_REFACTOR_PLAN.md` + `WATCHPOINT_WEB_WORK_LOG.md`) |
| `monitor_index`/`win32clipboard`/`screeninfo` son específicos de escritorio y no tienen equivalente directo en navegador | Evaluar por función: multi-monitor ya no aplica igual en una pestaña de navegador; se decide caso por caso en el plan, no se asume paridad 1:1 |

---

## 4. Conclusión de la Etapa 0

La migración es viable **sin** introducir un backend en otro proceso ni un
protocolo IPC nuevo: ComfyUI ya ofrece, dentro del mismo proceso, el
WebSocket y la ruta de archivos que el Spec pedía re-crear, y la suite ya
demuestra (en `character_library` y `wp_list`) que registrar rutas propias en
`PromptServer.instance` es seguro y no ha dado incidentes. El trabajo real está
en: (a) trasladar las funciones de la ventana Tkinter a una interfaz web nueva
y dedicada (no la ventanita flotante JS actual, que es muy limitada), y (b)
decidir, con el usuario, el alcance de esa interfaz (visor simple vs. historial
vs. Discord) siguiendo las etapas del Spec. El detalle de arquitectura y el
plan por etapas están en
[`WATCHPOINT_WEB_REFACTOR_PLAN.md`](WATCHPOINT_WEB_REFACTOR_PLAN.md).
