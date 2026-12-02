# Registro de trabajo — Watch Point Web

> Bitácora de acciones, cambios y tareas pendientes del rework Tkinter → Web de
> Watch Point. Independiente de [`WORK_LOG.md`](WORK_LOG.md) (bitácora del
> refactor general de la suite, ya cerrado en E0–E6 + R).
>
> Documentos relacionados:
>
> - [`WatchPoint_Web_Spec.md`](WatchPoint_Web_Spec.md) — propuesta conceptual original.
> - [`WATCHPOINT_WEB_ANALYSIS.md`](WATCHPOINT_WEB_ANALYSIS.md) — inspección del código real (Etapa 0).
> - [`WATCHPOINT_WEB_REFACTOR_PLAN.md`](WATCHPOINT_WEB_REFACTOR_PLAN.md) — arquitectura y plan por etapas (W0–W5).

**Convenciones de este registro:** iguales a las de `WORK_LOG.md` general
(una entrada por etapa, con fecha/hora; tareas completadas, resultados,
problemas y resolución; tareas pendientes en la tabla final).

---

## Estado actual (resumen)

| Etapa | Descripción                                            | Estado        |
| ----- | ------------------------------------------------------- | ------------- |
| W0    | Inspección del código real + análisis + plan            | **Completada** |
| W1    | Visor web mínimo (sin Tkinter para `monitor_preview`)    | **Completada** (verificada en ComfyUI real el 2026-12-01) |
| W2    | Aislamiento y robustez (reconexión, verificación)        | **Completada** (verificada en ComfyUI real el 2026-12-01) |
| W3    | Historial de imágenes                                    | Pendiente      |
| W4    | Integración con Discord (envío manual desde el historial)| Pendiente      |
| W5    | Retiro de Tkinter (`windows.py`, `dialogs.py`)           | **Adelantada (Q4). Código listo; pendiente de que el usuario borre los archivos y verifique** |

---

## Etapa W0 — Inspección y documentación

**Fecha de finalización:** 2026-12-01
**Tipo:** sin riesgo (solo lectura y documentación; ningún archivo de código fue modificado).

### Tareas completadas
- Lectura completa de [`WatchPoint_Web_Spec.md`](WatchPoint_Web_Spec.md).
- Lectura completa del subpaquete `watchpoint/` actual (`node.py`, `windows.py`,
  `settings.py`, `dialogs.py`, `logger.py`, `__init__.py`).
- Lectura de los dos puntos de integración reales: `GmorksNodes/__init__.py`
  (registro de rutas y nodos) y `discord/webhook.py` + `discord/send_to_discord.py`
  (lógica de Discord reutilizable).
- Lectura de `web/watchpoint-floating.js` (hallazgo clave: ya existe una vía web
  sin Tkinter para la previsualización flotante, basada en el WebSocket y la
  ruta `/view` nativos de ComfyUI).
- Lectura de `character_library/editor_routes.py` como referencia del patrón ya
  probado para registrar rutas HTTP propias en `PromptServer.instance`.
- Redacción de `WATCHPOINT_WEB_ANALYSIS.md` (respuestas a las 14 preguntas de
  la sección 12 del Spec, con base en el código real).
- Redacción de `WATCHPOINT_WEB_REFACTOR_PLAN.md` (arquitectura propuesta —
  backend dentro del proceso de ComfyUI, sin IPC propio — y plan por etapas
  W1–W5, con preguntas abiertas para el usuario antes de programar).

### Resultados
- Ningún archivo de `watchpoint/`, `discord/` o `web/` fue modificado.
- Documentos nuevos: `docs/WATCHPOINT_WEB_ANALYSIS.md`,
  `docs/WATCHPOINT_WEB_REFACTOR_PLAN.md`, este `docs/WATCHPOINT_WEB_WORK_LOG.md`.

### Problemas encontrados y resolución
- Ninguno (etapa de solo lectura).

### Archivos creados en W0
- `docs/WATCHPOINT_WEB_ANALYSIS.md`
- `docs/WATCHPOINT_WEB_REFACTOR_PLAN.md`
- `docs/WATCHPOINT_WEB_WORK_LOG.md`

---

## Etapa W1 — Visor web mínimo

**Fecha de finalización:** 2026-12-01
**Tipo:** medio riesgo (modifica `node.py` y `__init__.py`; el nodo deja de usar Tkinter).
**Verificación en ComfyUI real:** confirmada por el usuario (imagen intermedia mostrada, nodos posteriores corriendo con normalidad).

### Decisiones tomadas (Q1–Q4)
- Backend en el mismo proceso de ComfyUI (rutas en `PromptServer.instance`), sin IPC.
- Sin multi-monitor forzado: la pestaña se arrastra al monitor deseado; fullscreen con la Fullscreen API.
- `monitor_preview` pasa a alimentar el visor web. No se agregó switch Tkinter/web: Tkinter se retira al confirmar W1/W2.
- Corrección al plan: ComfyUI envía `executed` solo al `client_id` que lanzó el prompt (verificado en `server.py` y `execution.py` del repo oficial), por lo que una pestaña aparte no lo recibe por el WS nativo. Por eso el visor usa un WebSocket propio con broadcast. Las imágenes sí se siguen sirviendo por `/view` nativo.

### Tareas completadas
- `watchpoint/web_bridge.py` (nuevo): rutas `GET /gmorks/watchpoint/` (página), `/state` (último evento) y `/ws` (WebSocket, protocolo v1: `connected`, `image_received`, `ping`/`pong`), difusión a todas las pestañas, verificación de origen, cierre ordenado.
- `watchpoint/viewer/index.html` (nuevo): visor con zoom (rueda, +/−), pan por arrastre, Ajustar, 1:1, doble clic, pantalla completa, panel de texto (`opt_signal_text`), estado de conexión y reconexión automática con espera creciente.
- `watchpoint/node.py`: se quita `windows`/`window_manager`; los archivos se guardan una sola vez para floating y monitor; se agrega la entrada oculta `UNIQUE_ID` (no cambia las entradas visibles); nombres de archivo con sufijo aleatorio.
- `__init__.py`: bloque `try/except` aparte que registra las rutas del visor.

### Resultados / verificación
- Probado fuera de ComfyUI (servidor aiohttp simulado + Chromium): publicación desde otro hilo sin bloqueo (~0.3 ms), dos pestañas reciben el evento, una pestaña cerrada no afecta a la otra, origen ajeno rechazado (403), mensajes basura ignorados, publicar sin servidor no falla, 0 errores de consola en el visor.
- Criterio de aceptación del Spec §9 (imagen intermedia con nodos posteriores ejecutándose): **cumplido en ComfyUI real**. Las 5 pruebas de `WATCHPOINT_WEB_ANALYSIS.md` §2.14 se cubren en W2.

### Problemas encontrados y resolución
- Mensaje "Todavía no llegó ninguna imagen" tapaba la imagen (`display:flex` anulaba `hidden`). Corregido con `.empty[hidden]`.

### Archivos modificados / creados
- Creados: `watchpoint/web_bridge.py`, `watchpoint/viewer/index.html`.
- Modificados: `watchpoint/node.py`, `__init__.py`, este log.
- Sin tocar: `windows.py`, `dialogs.py`, `settings.py`, `web/watchpoint-floating.js` (quedan sin uso Tkinter hasta W5/retiro).

---

## Etapa W2 — Aislamiento y robustez

**Fecha de finalización:** 2026-12-01
**Verificación en ComfyUI real:** confirmada por el usuario (las 5 pruebas de abajo, sin problemas).
**Tipo:** bajo-medio riesgo (modifica `web_bridge.py`, `node.py` y `viewer/index.html`; sin cambios de interfaz del nodo).

### Huecos detectados en W1 y corregidos
- **Envío sin cola por pestaña:** un navegador lento podía retrasar o desordenar mensajes. Ahora cada pestaña tiene su cola (256 mensajes) y su "escritor" propio; si una pestaña se atrasa o no responde en 2 s por mensaje, solo ella se desconecta (el visor se reconecta solo).
- **Fallo al guardar la imagen tumbaba el workflow:** `_prepare_preview` y el anuncio al visor ahora van en `try/except` dentro de `watch()`. El error se anota en el log y se muestra en el visor (mensaje `node_error`); el workflow continúa y el passthrough de `images` no se altera.
- **Conexión "muerta en silencio" (p. ej. tras suspender el equipo):** el visor manda `ping` cada 15 s y reconecta si el servidor no dice nada en 35 s.
- **Protocolo:** el visor avisa si el servidor habla otra versión (`v`). `/state` ahora informa cuántas pestañas hay conectadas.

### Resultados / verificación (simulada, fuera de ComfyUI)
- Ráfaga de 200 eventos desde otro hilo: llegan los 200, en orden; `publish` tarda ~1 ms en total.
- Cliente que conecta y no lee, con eventos de 300 KB: la pestaña sana recibe los 60/60; la atascada cae sola; `publish` no se frena.
- Corte abrupto de TCP: la pestaña se retira y las demás siguen.
- Servidor bloqueado 1.5 s: `publish` tarda ~0.1 ms (no espera); los mensajes llegan al liberarse.
- Guardado fallido y tensor roto en `watch()`: el workflow sigue (passthrough intacto), error en log y en visor.
- Navegador real (Chromium): reconexión tras corte, tras servidor caído y vuelto a levantar, conservando el zoom manual; 0 errores JS.

### Verificación en ComfyUI real — pruebas de `WATCHPOINT_WEB_ANALYSIS.md` §2.14 (**todas superadas**)
1. Workflow con Watch Point a mitad y la pestaña abierta; cerrar la pestaña **durante** la ejecución del nodo.
2. Confirmar en la consola de ComfyUI que el workflow termina sin excepciones.
3. Reabrir el visor: debe reconectar y mostrar la última imagen.
4. Repetir sin ningún navegador abierto en ningún momento.
5. Reiniciar ComfyUI con el visor abierto: debe mostrar "Sin conexión" y reconectar solo.

### Archivos modificados
- `watchpoint/web_bridge.py`, `watchpoint/node.py`, `watchpoint/viewer/index.html`, este log.

---

## Etapa W5 — Retiro de Tkinter (adelantada por la decisión Q4)

**Fecha de finalización:** 2026-12-01 (código listo; borrado de archivos y verificación pendientes del usuario)
**Tipo:** bajo riesgo (solo se eliminan archivos que ya nada importa desde W1; cambio de código: un docstring en `node.py`).

### Análisis previo al borrado
- `watchpoint/__init__.py` solo importa `node.py`: no depende de `windows`, `dialogs` ni `settings`.
- Desde W1, `node.py` ya no importa `windows.py`: Tkinter dejó de cargarse. Los tres módulos solo se importaban entre sí (`windows` → `settings`, `dialogs`).
- `logger.py` no tiene referencias a Tkinter: **se queda** (el nodo y `web_bridge.py` lo usan).
- `screeninfo` y `pywin32` eran opcionales (`try/except` en `windows.py`/`dialogs.py`) y **no figuran** en `requirements.txt` ni en `pyproject.toml`: no hay dependencias que quitar.
- `watchpoint_settings.json` solo lo leía `SettingsManager` (ajustes de la ventana Tkinter: tamaño, monitor, formato de guardado).
- `preview_monitor_icon.png` solo era el icono de la ventana Tkinter (`_apply_icon`). Se conserva por ahora (posible favicon del visor).
- `web/watchpoint-floating.js` no se toca.

### Archivos a eliminar (por el usuario)
- `watchpoint/windows.py`, `watchpoint/dialogs.py`, `watchpoint/settings.py`, `watchpoint/watchpoint_settings.json`.

### Verificación (simulada)
- Paquete `watchpoint` sin esos archivos, con el `logger.py` y el `__init__.py` reales: importa sin errores, registra `WatchPoint` / `👁️ Watch Point`, `watch()` funciona, `cleanup_all_watchpoints()` funciona; `tkinter`, `screeninfo` y `win32clipboard` no se cargan. Búsqueda en los `.py` restantes: sin referencias a `windows`, `dialogs`, `settings`, `WindowManager`, `SettingsManager` ni `tkinter`.
- **Pendiente (ComfyUI real):** arrancar sin errores de import, correr un workflow con Watch Point y confirmar el visor.

### Archivos modificados
- `watchpoint/node.py` (docstring), este log.

---

## Tareas pendientes

| # | Tarea | Etapa | Prioridad | Estado |
|---|---|---|---|---|
| Q1 | Decidir con el usuario: proceso único (recomendado) vs. proceso separado + IPC | W1 | Alta | **Resuelta:** proceso único aprobado (Watch Point solo se usa dentro de ComfyUI) |
| Q2 | Decidir con el usuario: ¿sigue siendo requisito el multi-monitor forzado? | W1 | Media | **Resuelta:** multi-monitor forzado ya no es requisito (se arrastra la pestaña) |
| Q3 | Decidir con el usuario: ¿implementar y revisar etapa por etapa, o ir directo a W1 completa? | W1 | Media | **Resuelta:** avanzar directo hasta W1 completa; etapa por etapa solo si W1 no se puede completar |
| Q4 | Decidir con el usuario: ¿cuándo retirar Tkinter (`monitor_preview`)? | W5 | Baja | **Resuelta:** Tkinter se retira al confirmar W1/W2 (ComfyUI de prueba limpio, sin workflows de trabajo en riesgo) |
| T1 | Implementar visor web mínimo (ruta HTTP de la página + WebSocket de eventos) | W1 | Alta | Hecho (falta verificar con ComfyUI real) |
| T2 | Verificación de no bloqueo (cerrar navegador no afecta al workflow) | W2 | Alta | Hecho (verificado en ComfyUI real) |
| T3 | Historial en `data/watchpoint_history/` con límites configurables | W3 | Media | Pendiente |
| T4 | Reutilizar `DiscordSender` desde Watch Point (envío manual) | W4 | Media | Pendiente |
| T5 | Eliminar `windows.py`/`dialogs.py` tras paridad funcional acordada | W5 | Baja | Código listo; falta que el usuario borre los archivos (ver entrada W5) |

**Intocables (no renombrar nunca):** `node_id = "WatchPoint"`, el nombre visible
`"👁️ Watch Point"` y las entradas actuales del nodo (ver §restricciones de
`WATCHPOINT_WEB_REFACTOR_PLAN.md`).

---

## Plantilla para nuevas entradas

```
## Etapa WN — <título>

**Fecha de finalización:** YYYY-MM-DD HH:MM
**Tipo:** <bajo/medio/alto riesgo>

### Tareas completadas
- ...

### Resultados / verificación
- ...

### Problemas encontrados y resolución
- ...

### Archivos modificados
- ...
```
