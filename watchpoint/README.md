# Watch Point - Visor web e historial para ComfyUI

## Propósito y alcance

**Watch Point** es un nodo de ComfyUI que funciona como observador pasivo: captura las imágenes generadas por el workflow, las guarda en un historial persistente por sesión y provee un visor web completo accesible en `/gmorks/watchpoint/`.

### Funcionalidades principales:
- **Captura y almacenamiento**: guarda automáticamente las imágenes del workflow en disco
- **Visor web interactivo**: interfaz completa en navegador con zoom, navegación y comparación
- **Previsualización en vivo**: frames JPEG en tiempo real durante la generación (2 fps)
- **Historial navegable**: miniaturas, metadatos y texto de señales por imagen
- **Cancelación remota**: permite cancelar generaciones en curso desde el visor
- **Integración con Discord**: envío manual de imágenes al webhook con escalera de compresión

### Alcance:
- **Por sesión**: el historial NO sobrevive a reinicios de ComfyUI
- **Por servidor**: cada instancia de ComfyUI tiene su propio historial independiente
- **Observador**: no modifica el flujo del workflow, solo registra salidas

## Relaciones con core/ y otros módulos

### Dependencias del subpaquete `watchpoint/`:

| Archivo | Importa de | Propósito de la dependencia |
|---------|------------|------------------------------|
| `node.py` | `folder_paths` (ComfyUI) | Rutas de recursos de ComfyUI |
| `node.py` | `watchpoint.logger` | Logging estructurado del nodo |
| `node.py` | `watchpoint.history` | Guardado de imágenes en el historial |
| `node.py` | `watchpoint.web_bridge` | Publicación de eventos WebSocket |
| `web_bridge.py` | `server.PromptServer` (ComfyUI) | Acceso al servidor web y cola de ejecución |
| `web_bridge.py` | `aiohttp` | Servidor HTTP y WebSockets |
| `web_bridge.py` | `watchpoint.discord_send` | Lógica de envío a Discord |
| `web_bridge.py` | `watchpoint.history` | Operaciones sobre el historial |
| `web_bridge.py` | `watchpoint.logger` | Logging del servidor web |
| `history.py` | `core.paths` | Obtener rutas de datos (`data_dir()`) |
| `history.py` | `numpy`, `PIL` | Procesamiento de imágenes |
| `history.py` | `psutil` (opcional) | Verificación de procesos vivos |
| `history.py` | `comfy.cli_args` (ComfyUI) | Argumentos de línea de comandos |
| `history.py` | `watchpoint.logger` | Logging del historial |
| `logger.py` | `core.logging` | Logging unificado con prefijo `[GmorksNodes]` |
| `discord_send.py` | `requests` | Cliente HTTP para webhooks |
| `discord_send.py` | `PIL` | Compresión y redimensionado de imágenes |
| `discord_send.py` | `core.paths` | Obtener ruta del paquete (`package_root()`) |
| `discord_send.py` | `watchpoint.history` | Acceso a rutas de imágenes del historial |
| `discord_send.py` | `watchpoint.logger` | Logging del envío a Discord |
| `viewer/index.html` | - | Solo se comunica con rutas HTTP/WebSockets |

### Dependencias externas:
- **ComfyUI**: `folder_paths`, `server.PromptServer`, `comfy.cli_args`, `comfy_execution.progress.ProgressRegistry`
- **Python**: `numpy`, `PIL` (Pillow), `aiohttp`, `requests`, `psutil` (opcional)

### Módulos de la suite `core/`:
- **`core.paths`**: resuelve rutas del paquete (`package_root()`, `data_dir()`, `module_dir()`, `resource()`)
- **`core.logging`**: provee logging unificado con prefijo `[GmorksNodes]` y soporte para depuración vía `GMORKS_DEBUG`

## Puntos de entrada (nodos, rutas o funciones clave)

### Nodo de ComfyUI (`node.py`):
- **Clase**: `WatchPoint` (API V1 de ComfyUI)
- **Registro**: `NODE_CLASS_MAPPINGS = {"WatchPoint": WatchPoint}`
- **Categoría**: `Gmorks/Watchpoint`
- **Función principal**: `watch(images, floating_preview, monitor_preview, opt_signal_text)`
- **Métodos de limpieza**: `cleanup()`, `cleanup_all_watchpoints()`

### Servidor web (`web_bridge.py`):
- **Función de registro**: `register(routes)` - llama una sola vez al importar el paquete
- **Prefijo**: `/gmorks/watchpoint`

**Rutas HTTP principales**:
- `GET /gmorks/watchpoint/` - Sirve el visor (`viewer/index.html`)
- `GET /gmorks/watchpoint/history` - Lista completa del historial
- `GET /gmorks/watchpoint/image?id=...&kind=full|thumb` - Imagen o miniatura
- `GET /gmorks/watchpoint/text?id=...` - Texto de `opt_signal_text`
- `POST /gmorks/watchpoint/history/delete` - Borrar imágenes por IDs
- `POST /gmorks/watchpoint/cancel` - Cancelar generación en curso
- `GET /gmorks/watchpoint/discord/send` - Iniciar envío a Discord
- `WS /gmorks/watchpoint/ws` - WebSocket para tiempo real

### Sistema de historial (`history.py`):
- **Función de inicialización**: `init()` - Crea sesión con timestamp y PID
- **Función principal**: `add_batch(images, prompt, extra_pnginfo)` - Guarda imágenes
- **Operaciones**: `list_public()`, `get_path()`, `get_text()`, `delete()`, `ensure_thumb()`

### Envío a Discord (`discord_send.py`):
- **Función principal**: `start_send(ids, notify)` - Envío en segundo plano
- **Lógica**: `send_entry()` - Implementa escalera de compresión y reintentos

## Datos, límites y configuración

### Almacenamiento del historial:
- **Ubicación**: `GmorksNodes/data/watchpoint_history/s-<fecha>-<pid>/`
- **Formato**: PNG con metadatos y miniaturas WebP
- **Ciclo de vida**: Por sesión (se limpian sesiones anteriores al iniciar)

### Límites del historial (`history.py`):
- **Máximo de imágenes**: 300
- **Máximo de espacio**: 3 GB
- **Tamaño de miniaturas**: 320 px (WebP calidad 80)
- **Texto máximo**: 50,000 caracteres por imagen
- **Compresión PNG**: nivel 4

### Límites del servidor web (`web_bridge.py`):
- **Timeout de envío**: 2.0 segundos
- **Cola de mensajes**: 256 por pestaña
- **Máximo POST**: 64 KB
- **IDs por petición**: 500 máximo
- **Preview en vivo**: 2 fps, máximo 512 px, JPEG calidad 70

### Límites de Discord (`discord_send.py`):
- **Escalera de compresión**: PNG original → WebP (3 calidades) → WebP reducida (3 escalas) → solo workflow.json
- **Reintentos**: 3 intentos máximo
- **Pausa entre envíos**: 0.8 segundos
- **Máximo de tareas**: 5 en cola
- **Timeouts**: (10s conectar, 90s respuesta)

### Configuración externa:
- **Discord webhook**: `GmorksNodes/discord/config.ini` - Sección `[Discord]` clave `webhook_url`
- **Compresión Discord**: Sección `[Fallback]` claves `enable_compression`, `compression_quality`, `max_file_size_mb`
- **Depuración**: Variable de entorno `GMORKS_DEBUG` (acepta `1`, `true`, `yes`, `on`)

### Protocolos y versiones:
- **WebSocket**: Versión 2 (`PROTOCOL_VERSION = 2`)
- **Mensajes WebSocket**: `connected`, `history_changed`, `discord_progress`, `discord_done`, `exec`, `live_frame`, `node_error`, `ping`/`pong`

## Cuándo abrir el código fuente

### Para entender el flujo principal:
1. **`node.py`** - Punto de entrada del nodo y lógica de captura
2. **`web_bridge.py`** - Servidor web y comunicación en tiempo real (archivo más denso)
3. **`history.py`** - Sistema de persistencia y gestión de imágenes

### Para debugging específico:
- **Problemas de red/visor**: `web_bridge.py` (rutas HTTP, WebSocket, seguridad)
- **Imágenes no se guardan**: `history.py` (límites de espacio, permisos, rutas)
- **Preview no funciona**: `web_bridge.py` (función `install_progress_hook`, hook de progreso)
- **Error en Discord**: `discord_send.py` (escalera de compresión, configuración)
- **Logging**: `logger.py` y `core/logging.py` (sistema de logging estructurado)

### Para modificar funcionalidad:
- **Nuevas rutas HTTP**: `web_bridge.py` función `register()`
- **Límites del historial**: `history.py` constantes al inicio del archivo
- **Compresión Discord**: `discord_send.py` constantes `WEBP_QUALITIES`, `SCALES`
- **Interfaz del visor**: `viewer/index.html` (HTML, CSS y JavaScript completo)

### Archivos de mayor densidad (leer por secciones):
- **`web_bridge.py`** (~24 KB): servidor WebSocket, hook de progreso, rutas HTTP
- **`viewer/index.html`** (~35+ KB): frontend completo con zoom, historial y comunicación
- **`discord_send.py`** (~15 KB): escalera de compresión y lógica de reintentos