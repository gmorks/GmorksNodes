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
| W3    | Historial de imágenes                                    | **Completada** (verificada en ComfyUI real el 2026-12-02) |
| W4    | Integración con Discord (envío manual desde el historial)| **Completada** (verificada en ComfyUI real con el webhook del usuario) |
| W5    | Retiro de Tkinter (`windows.py`, `dialogs.py`)           | **Completada** (adelantada por Q4; archivos eliminados por el usuario y verificados en el repo el 2026-12-02) |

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

**Fecha de finalización:** 2026-12-02 (archivos eliminados por el usuario; revisión del repo en GitHub)
**Tipo:** bajo riesgo (solo se eliminan archivos que ya nada importa desde W1; cambio de código: un docstring en `node.py`).

### Análisis previo al borrado
- `watchpoint/__init__.py` solo importa `node.py`: no depende de `windows`, `dialogs` ni `settings`.
- Desde W1, `node.py` ya no importa `windows.py`: Tkinter dejó de cargarse. Los tres módulos solo se importaban entre sí (`windows` → `settings`, `dialogs`).
- `logger.py` no tiene referencias a Tkinter: **se queda** (el nodo y `web_bridge.py` lo usan).
- `screeninfo` y `pywin32` eran opcionales (`try/except` en `windows.py`/`dialogs.py`) y **no figuran** en `requirements.txt` ni en `pyproject.toml`: no hay dependencias que quitar.
- `watchpoint_settings.json` solo lo leía `SettingsManager` (ajustes de la ventana Tkinter: tamaño, monitor, formato de guardado).
- `preview_monitor_icon.png` solo era el icono de la ventana Tkinter (`_apply_icon`). Se conserva por ahora (posible favicon del visor).
- `web/watchpoint-floating.js` no se toca.

### Archivos eliminados (confirmado en el repo `gmorks/GmorksNodes`)
- `watchpoint/windows.py`, `watchpoint/dialogs.py`, `watchpoint/settings.py`, `watchpoint/watchpoint_settings.json`.
- Búsqueda en todo el repo (excluyendo CHANGELOG y docs históricos): no queda ninguna referencia en el código a `tkinter`, `windows`, `dialogs`, `settings`, `SettingsManager`, `WindowManager`, `screeninfo` ni `win32clipboard`. Solo el README las mencionaba y ya se actualizó (junto con el CHANGELOG).
- `watchpoint/preview_monitor_icon.png` se conserva sin uso (decisión pendiente: usarlo como favicon del visor o borrarlo).

### Verificación (simulada)
- Paquete `watchpoint` sin esos archivos, con el `logger.py` y el `__init__.py` reales: importa sin errores, registra `WatchPoint` / `👁️ Watch Point`, `watch()` funciona, `cleanup_all_watchpoints()` funciona; `tkinter`, `screeninfo` y `win32clipboard` no se cargan. Búsqueda en los `.py` restantes: sin referencias a `windows`, `dialogs`, `settings`, `WindowManager`, `SettingsManager` ni `tkinter`.
- Verificación de carga real: el repo sin esos archivos ya contenía W3, que el usuario verificó en ComfyUI real (el nodo carga y el visor funciona); se confirmó en conjunto con W4 (carga real, sin los archivos de Tkinter).

### Funciones sin equivalente en el visor (hueco reconocido)
El plan (`WATCHPOINT_WEB_REFACTOR_PLAN.md` §2) asignaba al visor "Guardar como PNG/JPEG" (botón Descargar) y "Copiar al portapapeles" (`navigator.clipboard`); **no se implementaron**. Hoy se cubren con el clic derecho del navegador ("Guardar imagen como…" / "Copiar imagen"; PNG con workflow, sin opción JPEG ni calidad configurable). Tampoco hay equivalentes de: tamaños de ventana fijos / mitad / cuarto, inicio en pantalla completa, cierre protegido (descartados: no aplican a una pestaña; el multi-monitor se resuelve arrastrando la pestaña, decisión Q2).

### Archivos modificados
- `watchpoint/node.py` (docstring), este log.

---

## Etapa W3 — Historial de imágenes

**Fecha de finalización:** 2026-12-02
**Verificación en ComfyUI real:** confirmada por el usuario (historial, navegación, selección, borrado, workflow recuperable desde el PNG).
**Ajustes pedidos tras la verificación:** botón para minimizar la franja y renombrar "Seguir última" a "Más reciente" (hechos en W4).
**Tipo:** medio riesgo (archivo nuevo `history.py`; cambia `node.py`, `web_bridge.py` y `viewer/index.html`; protocolo del WebSocket pasa a v2).

### Decisiones del usuario
- **Historial por sesión de ComfyUI:** al arrancar se crea una carpeta nueva y se borran las de sesiones anteriores (no persiste entre reinicios; esto sustituye la recomendación inicial del Spec §8 de hacerlo persistente).
- **Se guardan todas las imágenes de un lote.**
- **Cada PNG lleva el workflow incrustado** (arrastrable a ComfyUI), con el mismo patrón `PngInfo` del nodo Preview Image (Discord).

### Decisiones de diseño tomadas durante la implementación
- Carpeta: `data/watchpoint_history/s-AAAAMMDD-HHMMSS-<pid>/` (ya en `.gitignore`). La limpieza solo borra carpetas con ESE nombre y cuyo proceso ya no existe (no pisa a otro ComfyUI abierto a la vez); cualquier otro archivo en `data/` no se toca.
- **Límites de seguridad dentro de la sesión** (editables al inicio de `history.py`): `MAX_ITEMS = 300` imágenes y `MAX_BYTES = 3 GB`; al pasarse se borran las más viejas, nunca las recién llegadas. Motivo: una sesión larga (p. ej. generación nocturna) no debe llenar el disco.
- `--disable-metadata` de ComfyUI se respeta (PNG sin workflow).
- ComfyUI no entrega `prompt_id` a los nodos (verificado en su código): cada imagen se identifica por nodo + hora + posición en el lote (`idx`/`count`).
- Se guarda el PNG **una sola vez** (en el historial); la ventana flotante JS recibe una copia en `temp` (sin recodificar). Las miniaturas (320 px, WebP) se generan bajo demanda en el servidor, sin frenar el workflow.
- El navegador nunca manda rutas, solo ids que se buscan en un índice en memoria (no hay forma de pedir archivos fuera del historial). El borrado exige la cabecera `X-Watchpoint: 1` y mismo origen.
- Entradas ocultas nuevas en el nodo: `prompt` (PROMPT) y `extra_pnginfo` (EXTRA_PNGINFO). No cambian nada visible; las entradas del nodo siguen intactas.

### Tareas completadas
- `watchpoint/history.py` (nuevo): sesión, limpieza segura, guardado de lotes con metadatos, límites, miniaturas, borrado y consultas.
- `watchpoint/web_bridge.py`: protocolo v2 (`connected` con todo el historial, `history_changed` con agregadas/borradas, `node_error`, `ping`/`pong`); rutas `/image`, `/text`, `/history`, `/history/delete`, `/state`.
- `watchpoint/node.py`: `watch()` guarda en el historial y alimenta la flotante; si el historial falla, el workflow continúa y la flotante usa la vía anterior.
- `watchpoint/viewer/index.html`: franja de historial (miniaturas con insignia de lote), clic para abrir, Ctrl+clic y Shift+clic para seleccionar, borrar selección, "Seguir última", flechas ←/→, tecla H; el borrado se refleja en todas las pestañas.

### Resultados / verificación (simulada, fuera de ComfyUI)
- `history.py`: sesión muerta borrada, sesión de proceso vivo y carpetas/archivos ajenos intactos; metadatos incrustados; límites por cantidad y espacio; contabilidad de bytes exacta; 1, 3 y 4 canales; fallo a mitad de lote conserva lo guardado; `--disable-metadata`; ids maliciosos no producen rutas.
- Nodo: las 4 combinaciones de `floating_preview`/`monitor_preview`; fallo del historial no detiene el workflow.
- Navegador real (Chromium): lotes, seguimiento y no-robo de la vista, selección (Ctrl/Shift), borrado con confirmación reflejado en 2 pestañas, borrar la imagen actual, recargar, vaciar y volver a llenar; 0 errores JS.
- Seguridad HTTP: borrar sin cabecera 403, origen ajeno 403, JSON inválido 400, cuerpo enorme 413, ids con `../` sin efecto, imágenes con origen ajeno 403.
- Regresión de W2 con el protocolo v2: ráfaga de 200 en orden, cliente atascado, servidor bloqueado, reconexión.

### Problemas encontrados y resolución
- Plural sin acento ("imagenes") en la cabecera del historial: corregido.
- Miniaturas WebP servidas como `application/octet-stream`: ahora el tipo se fija explícitamente.

### Verificación en ComfyUI real (superada)
1. Reiniciar ComfyUI y confirmar que la consola no muestra errores al arrancar y que `/gmorks/watchpoint/state` responde.
2. Ejecutar un workflow con un lote de varias imágenes: todas aparecen en la franja con insignia `n/N`.
3. Arrastrar un PNG del historial (clic derecho → guardar, o desde la carpeta de sesión) a ComfyUI: debe recuperar el workflow.
4. Reiniciar ComfyUI: la carpeta de la sesión anterior se borra y el historial empieza vacío.
5. `git status`: `data/watchpoint_history/` no debe aparecer.

### Archivos modificados / creados
- Creado: `watchpoint/history.py`. Modificados: `watchpoint/web_bridge.py`, `watchpoint/node.py`, `watchpoint/viewer/index.html`, este log.

---

## Etapa W4 — Integración con Discord

**Fecha de finalización:** 2026-12-02
**Verificación en ComfyUI real:** el usuario confirmó que el envío a Discord funciona correctamente con su webhook real (no se detalló prueba por prueba del checklist de abajo).
**Tipo:** medio riesgo (módulo nuevo `discord_send.py`; cambian `web_bridge.py`, `history.py` y `viewer/index.html`; `discord/` y `node.py` NO se tocan).

### Requisitos del usuario
- El workflow debe conservarse siempre (Discord se usa también como respaldo).
- Si una imagen supera el límite de peso de Discord, el workflow debe poder enviarse adjunto.
- Ajustes de W3: botón para minimizar la franja del historial y renombrar "Seguir última" a "Más reciente".

### Hallazgos al revisar `discord/webhook.py` y `discord/send_to_discord.py`
- El nodo existente ya adjunta un `*_workflow.json` cuando comprime a WebP, pero solo si la compresión funciona; si el WebP sigue siendo demasiado grande o falla, el envío completo falla y **el workflow no se manda**.
- `DiscordSender` guarda estado compartido (`image_queue`, `last_status`), no devuelve resultados por imagen y escribe la imagen comprimida junto al original: no es seguro usarlo desde un hilo en segundo plano ni sirve para informar el resultado por imagen en el visor. **Desviación del plan (§1.2: "reutilizar tal cual")**: W4 reutiliza la configuración (`discord/config.ini`, mismas claves) y el criterio (WebP + `workflow.json`), pero con un módulo nuevo; `discord/` queda intacto y el nodo Preview Image (Discord) sigue igual.
- Los comentarios de `config.example` hablan de "25 MB" (límite viejo de usuarios). Para **webhooks** el límite depende del servidor (8 MB base; más con boosts) y no sigue el de las cuentas de usuario (Discord subió el de usuarios a 20 MB en agosto de 2026). No se pudo confirmar con documentación oficial de Discord (solo fuentes de terceros y reportes en GitHub). Por eso el diseño no depende de un número fijo: usa `max_file_size_mb` de tu config y aprende de las respuestas 413.
- **Seguridad (preexistente, sin corregir):** `discord/webhook.py` imprime en consola `str(e)` de errores de red, y `requests` incluye la URL completa (con el token del webhook) en esos mensajes. Solo va a la consola local, pero conviene no pegar esos logs en público. En W4 todo mensaje se limpia antes de registrarse o enviarse al navegador.
- Posible fallo de compatibilidad (preexistente): `webhook.py` considera éxito solo `status_code == 200`; W4 acepta cualquier 2xx y usa `?wait=true`.

### Decisiones tomadas (el usuario autorizó continuar sin más preguntas; revisables)
- **Config compartida:** se lee `discord/config.ini` en cada envío (editarlo no requiere reiniciar). El webhook nunca llega al navegador: el visor solo manda ids y recibe `configured: true/false` + el motivo si falta algo.
- **Qué se envía:** la selección; si no hay selección, la imagen que se está viendo. Un mensaje por imagen (resultado claro por imagen), en segundo plano, una a la vez, con pausa de 0,8 s y respeto a 429.
- **Escalera de envío** (baja un escalón solo si no cabe o Discord responde 413; cada subida rechazada reduce el presupuesto para los siguientes escalones):
  1. PNG original (workflow incrustado).
  2. WebP (calidad de config, 60, 40) + `*_workflow.json` adjunto.
  3. WebP reducido (75 %, 50 %, 35 %) + `*_workflow.json` adjunto.
  4. Solo el `*_workflow.json` con un aviso en el mensaje (último recurso: el respaldo no se pierde).
- El workflow adjunto es el mismo texto incrustado en el PNG (verificado byte por byte). Si el PNG no tiene workflow (ComfyUI con `--disable-metadata`) se adjunta el `prompt`; si tampoco hay, se informa.
- `enable_compression = false` se respeta: se intenta el original aunque pase del límite; si Discord lo rechaza, se envía solo el workflow (nunca WebP).
- **Protección contra reenvíos accidentales:** confirmación si se envían varias, o si alguna ya se envió antes; tras un envío correcto, esas imágenes salen de la selección (quedan solo las fallidas, para reintentar).
- Cada imagen muestra una marca (✓ enviada / ! error) con el detalle al pasar el mouse; se conserva al recargar y se ve en todas las pestañas.
- Rutas nuevas: `GET /discord/status`, `POST /discord/send` (exige cabecera `X-Watchpoint: 1` y mismo origen). Mensajes WS nuevos: `discord_progress`, `discord_done`.
- Errores recuperables (red, 5xx, 429) se reintentan hasta 3 veces; 400/401/403/404 no se reintentan (se explica el motivo).

### Resultados / verificación (simulada, con un Discord falso programable)
- Imagen chica: PNG original, 1 petición, workflow incrustado.
- Imagen de 3,5 MB con límite de 1 MB: WebP de 0,8 MB + workflow adjunto, idéntico al incrustado.
- Config 8 MB pero servidor real de 1 MB: 2 peticiones (aprende del 413), ninguna repite un tamaño rechazado.
- Imagen de 19,4 MB con límite 0,1 MB: solo workflow (1 petición, sin subidas inútiles), con aviso en el mensaje.
- 429 (espera y reintenta), 500 dos veces (reintenta), 404 (sin reintentos), servidor caído: el token nunca aparece en mensajes, logs ni pantalla.
- Compresión desactivada; sin workflow y sin cabida; webhook vacío o de otro sitio; ids inexistentes o maliciosos: errores claros, sin peticiones a Discord.
- Navegador real (Chromium): botón deshabilitado sin webhook (con el motivo), enviar la actual, enviar varias con confirmación, aviso de ajustes, error 404, marcas, confirmación de reenvío y cancelación sin peticiones, segunda pestaña recibe avisos y marcas, minimizar/expandir (se recuerda al recargar), 0 errores JS.
- Seguridad: enviar sin cabecera 403, origen ajeno 403, JSON inválido 400, lista vacía 400, ids con `../` sin efecto.
- Regresión de W2 (estrés del WebSocket) y W3 (historial y navegador): sin cambios de comportamiento.

### Problemas encontrados y resolución
- Con `enable_compression = false` mi primer código descartaba el original antes de intentarlo (contradecía su propio comentario): se agregó `force`.
- La selección se quedaba tras enviar (un segundo clic reenviaba): ahora se limpia y se pide confirmación si ya se envió.
- La cabecera del historial partía los botones en dos líneas y cortaba el aviso: botones sin salto de línea, la cabecera pasa a otra fila si no cabe y el aviso es más corto.

### Checklist de verificación en ComfyUI real con webhook real (superada en conjunto)
1. Copiar `discord_send.py` y reemplazar `history.py`, `web_bridge.py` y `viewer/index.html`; reiniciar ComfyUI.
2. Con `discord/config.ini` configurado, abrir el visor: "Enviar a Discord" habilitado. Sin webhook: deshabilitado con el motivo al pasar el mouse.
3. Enviar una imagen normal: llega como PNG; arrastrarla desde Discord a ComfyUI recupera el workflow.
4. Bajar temporalmente `max_file_size_mb` (p. ej. a 1) y enviar una imagen pesada: debe llegar como WebP con el `*_workflow.json` adjunto (cargar ese JSON en ComfyUI debe recuperar el workflow). Restaurar el valor.
5. Enviar con una selección de varias imágenes y confirmar el aviso de progreso y las marcas ✓.
6. Confirmar en la consola de ComfyUI que ningún mensaje muestra la URL del webhook.

### Archivos modificados / creados
- Creado: `watchpoint/discord_send.py`. Modificados: `watchpoint/web_bridge.py`, `watchpoint/history.py`, `watchpoint/viewer/index.html`, este log. Sin tocar: `discord/*`, `node.py`.

---

## Cierre del rework (2026-12-02) — versión 1.1.0

Etapas W0–W5 completadas. La suite sube a **1.1.0** (`pyproject.toml`, `CHANGELOG.md`; el
README y `requirements.txt` quedaron al día; no hacen falta paquetes nuevos: `aiohttp` y
`psutil` vienen con ComfyUI).

### Pendiente (no bloquea el cierre)
- **Decisión abierta:** agregar botones **Copiar** y **Descargar** al visor (hoy se usa el clic derecho del navegador) y usar `preview_monitor_icon.png` como favicon de la pestaña, o dejarlo así y borrar el icono.

### Observación sobre el empaquetado (preexistente, sin cambios)
`pyproject.toml` declara recursos web (`web/*.js`), pero `web/` no es un paquete de Python, así
que un paquete construido con `pip wheel` no incluye `web/*.js` ni el `__init__.py` raíz. No
afecta a cómo se usa la suite (se copia la carpeta a `custom_nodes/`), pero un paquete construido
no serviría como instalación de ComfyUI. En 1.1.0 solo se corrigió lo que sí es nuevo:
`viewer/*.html` y `*.example` se empaquetan, y `*.ini` ya no (para que el webhook no viaje).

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
| T3 | Historial en `data/watchpoint_history/` con límites configurables | W3 | Media | Hecho (verificado en ComfyUI real) |
| T4 | Envío manual a Discord desde el historial | W4 | Media | Hecho (verificado con webhook real; ver entrada W4 sobre por qué no se reutilizó `DiscordSender`) |
| T5 | Eliminar `windows.py`/`dialogs.py` tras paridad funcional acordada | W5 | Baja | Hecho (ver entrada W5; paridad parcial aceptada, ver "Funciones sin equivalente") |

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
