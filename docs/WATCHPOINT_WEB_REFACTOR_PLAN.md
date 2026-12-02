# Plan de migración — Watch Point Web

> Documento de trabajo. Propone la arquitectura y el plan por etapas para
> reemplazar la ventana Tkinter de Watch Point por una interfaz web, con base
> en la inspección real de [`WATCHPOINT_WEB_ANALYSIS.md`](WATCHPOINT_WEB_ANALYSIS.md)
> y en las decisiones ya fijadas por [`WatchPoint_Web_Spec.md`](WatchPoint_Web_Spec.md) §11.
> No es la versión final — **no se toca código hasta que el usuario lo apruebe**
> (Spec §12, última línea).

**Restricción rectora:** preservar las funciones de `WatchPointWindow` que el
usuario decida conservar (inventario completo en `WATCHPOINT_WEB_ANALYSIS.md` §2.3).
**Identificadores intocables:** `node_id = "WatchPoint"`, el nombre visible
`"👁️ Watch Point"` y las entradas actuales del nodo (`images`,
`floating_preview`, `monitor_preview`, `opt_signal_text`).

---

## 1. Arquitectura propuesta

### 1.1 Decisión de proceso: dentro de ComfyUI (no un servicio aparte)

A diferencia del diagrama conceptual del Spec (backend en proceso separado +
IPC), se propone **reusar el servidor de ComfyUI** (`PromptServer.instance`),
por las razones detalladas en `WATCHPOINT_WEB_ANALYSIS.md` §2.7. Esto es un
**cambio de preferencia respecto al Spec**, justificado por la inspección real
del código (tal como el propio Spec exige en su nota final), y queda como la
primera pregunta a confirmar con el usuario (ver §4).

```text
                         COMFYUI (un solo proceso)
                    ----------------------------------
                    |  PromptServer (aiohttp)         |
                    |                                  |
   Watch Point Node |  ejecuta workflow                |
         |          |         |                        |
         | imagen    |         v                        |
         v          |  watchpoint/web_bridge.py        |
  guarda archivo     |  (publica evento, guarda imagen) |
  (igual que hoy,    |         |                        |
   ui.images/temp)   |         v                        |
                    |  rutas HTTP + WebSocket propias  |
                    |  /gmorks/watchpoint/...          |
                    ----------------------------------
                                 |
                                 v
                     Pestaña dedicada del navegador
                     (HTML/CSS/JS, no embebida en el
                      grafo como watchpoint-floating.js)
                                 |
                     selección / acciones de UI
                                 |
                                 v
                   rutas HTTP + WebSocket (mismo proceso)
                       /            \
                      v              v
                  Historial      Discord Sender
                (data/watchpoint_ (discord/webhook.py,
                 history/)         ya reutilizable)
```

### 1.2 Responsabilidades (ajustadas a la decisión de §1.1)

**Nodo `WatchPoint` (`node.py`)**
- Sigue recibiendo el tensor y entregando la imagen/metadatos, **sin** crear
  ventanas ni hilos de UI propios.
- Delega en un módulo nuevo y pequeño (p. ej. `watchpoint/web_bridge.py`) que
  guarda el archivo y notifica el evento — nunca espera una respuesta.

**"Backend" = rutas nuevas en `PromptServer.instance`**
- Mismo patrón que `character_library/editor_routes.py`: un `register(routes)`
  llamado una vez desde `GmorksNodes/__init__.py`.
- HTTP: servir imágenes del historial (reusar, donde se pueda, el propio
  `/view` de ComfyUI para las imágenes "en vivo"; rutas propias solo para lo
  que ComfyUI no sirve, como miniaturas o metadatos del historial).
- WebSocket: una ruta propia (`web.WebSocketResponse`) para los eventos de la
  página dedicada, en vez de reutilizar el WS interno de `scripts/api.js` (ese
  WS está pensado para eventos del grafo, no para un protocolo propio de
  historial/selección/Discord).

**Página web dedicada (nueva, HTML/CSS/JS)**
- Se abre en una pestaña aparte (no es un widget flotante sobre el grafo).
- Visor principal + (en etapas posteriores) historial + acciones de Discord.
- No contiene el webhook ni ningún secreto.

**Discord Sender**
- Se reutiliza `discord/webhook.py::DiscordSender` tal cual (confirmado en
  `WATCHPOINT_WEB_ANALYSIS.md` §2.13). Decisión pendiente de aprobar: ¿Watch
  Point lee su propio `config.ini` (duplicando el de `discord/`) o se comparte
  uno solo? Se decide en la Etapa 4 cuando se implemente.

### 1.3 Qué pasa con `watchpoint-floating.js`

Es una pieza ya terminada y funcional. Se propone **no tocarla** en las
primeras etapas (sigue siendo útil como "vistazo rápido" sin salir del grafo)
y revisar al final, con el usuario, si conviene fusionarla con la página
dedicada o dejarlas coexistir.

---

## 2. Qué se elimina y qué se conserva de Tkinter

| Función de `WatchPointWindow`/`WindowManager` | Destino propuesto |
|---|---|
| Mostrar imagen más reciente | Visor web (Etapa 1) |
| Zoom in/out, zoom 1:1, pan, reset | Visor web (Etapa 1), con CSS/canvas o `<img>` + transform |
| Ajustar a ventana | Visor web (Etapa 1), por defecto del layout |
| Fullscreen | Fullscreen API del navegador (Etapa 1-2); ya no hace falta detectar el monitor manualmente, el navegador lo resuelve |
| Selección de monitor | Se reevalúa: en una página de navegador normal no aplica igual; si el usuario quiere multi-monitor, la solución nativa es abrir la pestaña en la ventana de ese monitor (del propio SO/navegador), no código Python. **Pregunta abierta, ver §4.** |
| Drawer con `opt_signal_text` | Panel lateral en la página web (Etapa 1) |
| Toolbar mostrable/ocultable | Igual, en CSS/JS |
| Tamaño de ventana fijo/Half/Quarter | Ya no aplica a una pestaña; se sustituye por el redimensionado normal del navegador |
| Guardar como PNG/JPEG | Botón "Descargar" (atributo `download` del navegador) |
| Copiar al portapapeles (`win32clipboard`) | `navigator.clipboard.write()` del navegador (API estándar, sin `pywin32`) |
| Cierre protegido (minimizar en vez de cerrar) | No aplica a una pestaña de navegador; se sustituye por la reconexión de WebSocket (Etapa 2) — cerrar la pestaña nunca debe afectar a ComfyUI (ya es así) |
| `watchdog_thread` (limpieza de hilos Tkinter muertos) | Ya no hace falta: sin hilos Tkinter no hay hilos que vigilar. Se sustituye, si hace falta, por limpieza del historial en disco (Etapa 3) |
| `ShutdownRegistry` / `cleanup_all_watchpoints` | Se conserva el mecanismo (ya es independiente de Tkinter), pero su contenido se reduce a lo que de verdad necesite limpieza (p. ej. cerrar conexiones WS abiertas) |
| Diálogo de ajustes (⚙, `dialogs.py`) | Panel de ajustes en la propia página web; `SettingsManager`/JSON se conserva igual |

**Consecuencia:** `windows.py` y `dialogs.py` (los dos únicos módulos con
Tkinter) se eliminan por completo al final del proceso, no se "migran" línea a
línea.

---

## 3. Alcance por etapas (adaptado del Spec §9 a la Etapa 0 ya hecha)

Cada etapa es independiente y verificable con carga real de ComfyUI, siguiendo
la misma disciplina que `REFACTOR_PLAN.md` general (una etapa = un cambio = una
verificación).

### Etapa W0 — Esta inspección (hecha)
- `WATCHPOINT_WEB_ANALYSIS.md` + este plan. Sin tocar código.

### Etapa W1 — Visor web mínimo (reemplaza al Spec "Etapa 1")
- Nueva ruta HTTP que sirve una página estática (`/gmorks/watchpoint/`) con el
  visor: imagen más reciente, ajuste a ventana, zoom/pan básico, estado de
  conexión.
- Nueva ruta WebSocket que notifica "nueva imagen" (reusando el mismo archivo
  temporal/mecanismo que ya genera `_prepare_preview`, para no duplicar
  almacenamiento).
- El nodo sigue aceptando `monitor_preview` tal cual (compatibilidad de
  workflows guardados), pero ahora dispara el visor web en vez de Tkinter.
- **Criterio de aceptación (igual al del Spec):** conectar Watch Point a mitad
  de un workflow muestra en el navegador la imagen de ese punto, con nodos
  posteriores ejecutándose con normalidad.
- `windows.py`/`dialogs.py` **no se eliminan todavía** (se desactivan o se
  dejan en paralelo hasta confirmar paridad funcional suficiente).

### Etapa W2 — Aislamiento y robustez
- Reconexión automática del WebSocket del lado del cliente.
- Verificación explícita (ver `WATCHPOINT_WEB_ANALYSIS.md` §2.14) de que
  cerrar/perder la pestaña no afecta al workflow.
- Manejo de errores por conexión sin afectar a otras conexiones ni al proceso.

### Etapa W3 — Historial
- Directorio `GmorksNodes/data/watchpoint_history/` con límite configurable
  (cantidad; antigüedad/espacio si se decide).
- Galería de miniaturas en la página web; selección y reapertura en el visor.
- Identificación de imagen/ejecución vía `prompt`/`unique_id` ocultos +
  timestamp (ver `WATCHPOINT_WEB_ANALYSIS.md` §2.11).

### Etapa W4 — Integración con Discord
- Reutilizar `DiscordSender` desde Watch Point (sin duplicar su lógica).
- Envío manual de una o varias imágenes del historial, en segundo plano.
- Resultado reportado por el mismo WebSocket de la página (`discord_send_*`).
- El webhook nunca llega al frontend (se valida igual que en `character_library`:
  cabecera/origen antes de aceptar la acción).

### Etapa W5 — Retiro de Tkinter
- Solo tras confirmar con el usuario que la paridad funcional de §2 es
  suficiente: eliminar `windows.py` y `dialogs.py`, limpiar `node.py` de
  cualquier referencia a `window_manager`/Tkinter, simplificar
  `ShutdownRegistry` a lo que de verdad siga haciendo falta.
- Verificación reforzada (igual que la Etapa 5 del refactor general): carga
  real, varios workflows, varias conexiones simultáneas, cierre de ComfyUI.

---

## 4. Preguntas abiertas para el usuario (antes de programar la Etapa W1)

1. **Proceso único vs. separado:** ¿se aprueba la recomendación de §1.1 (reusar
   `PromptServer.instance`, sin proceso ni IPC propios), o se prefiere explorar
   igualmente un proceso independiente pese al costo adicional descrito en
   `WATCHPOINT_WEB_ANALYSIS.md` §2.7?
2. **Multi-monitor:** ¿sigue siendo un requisito (abrir el visor forzado en un
   monitor concreto) o se acepta que, al ser una pestaña de navegador normal,
   el usuario la posicione él mismo (arrastrándola a la ventana/monitor que
   quiera)?
3. **Alcance de la primera entrega:** ¿se implementa de una sola vez hasta la
   Etapa W1 (visor mínimo) y se pausa para revisión, o se prefiere ir aprobando
   etapa por etapa como en el refactor general?
4. **Retiro de Tkinter:** ¿se mantiene `monitor_preview` (ventana Tkinter) en
   paralelo durante toda la migración por si hace falta volver atrás, o se
   prefiere retirarla tan pronto el visor web cubra lo esencial (Etapa W1/W2)?

---

## 5. Qué NO hacer

- No duplicar el WebSocket/HTTP nativo de ComfyUI con un protocolo propio
  cuando baste con el mecanismo existente (`ui.images` + `/view`).
- No bloquear `watch()` esperando clientes, historial o Discord.
- No cambiar `node_id`, el nombre visible del nodo ni las entradas actuales.
- No tocar `watchpoint-floating.js` sin decisión explícita del usuario.
- No eliminar Tkinter antes de tener la paridad funcional acordada en la web.
- No mezclar esta migración con tareas del refactor general ya cerrado
  (`REFACTOR_PLAN.md` E0–E6 + R).
