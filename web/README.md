# web/

## Responsabilidad de la carpeta

Extensiones JavaScript de ComfyUI servidas automáticamente por el framework.
ComfyUI carga estos archivos vía `WEB_DIRECTORY = "./web"` declarado en el `__init__.py` raíz.
Cada archivo registra una extensión independiente con `app.registerExtension()`.
No hay build step ni bundler: los archivos se sirven tal cual.

## Mapa de archivos y contratos

| Archivo | Extensión registrada | Qué hace |
|---|---|---|
| `character_library_editor.js` | `Gmorks.CharacterLibraryEditor` | Añade botón "Edit character" al nodo `GmorksCharacterLibrary`; abre el diálogo de edición. |
| `editor_dialog.js` | _(sin extensión)_ | Diálogo completo de edición de personajes (tabs: identidad, outfits, accesorios, refs). Exporta `openCharacterEditor()`. Importado solo por `character_library_editor.js`. |
| `prompt_cleaner.js` | `Gmorks.PromptCleaner` | 11 reglas de limpieza de texto; toggles en Settings; activación con `Ctrl+Shift+B` en textareas. |
| `toolbar.js` | `GmorksNodes.Toolbar` | Botón en la barra de acción que abre el visor WatchPoint en una pestaña. |
| `watchpoint_open_viewer.js` | `Gmorks.WatchPoint.OpenViewerButton` | Botón "Open viewer" dentro del nodo `WatchPoint`; reutiliza la misma pestaña. |
| `watchpoint-floating.js` | `Gmorks.WatchPoint.FloatingPreview` | Ventana flotante PiP que escucha eventos `executed` del nodo `WatchPoint`. Config en `localStorage` (`watchpoint-floating-config`). |
| `wp_list_buttons.js` | `Gmorks.WPSmartListCycler.Buttons` | Botón "RESET STATE" en el nodo `WPSmartListCycler`; llama `POST /gmorks/wp/list_cycler/reset`. |
| `assets/wp-icon.svg` | — | Ícono SVG para el botón de la barra de acciones (consumido por `toolbar.js` vía `new URL()`). |

**Imports internos:** solo `character_library_editor.js` importa `./editor_dialog.js`.
El resto importa únicamente `../../scripts/app.js` y `../../scripts/api.js`.

## Consumidores / Módulos vinculados

| Archivo JS | Consumido por (backend) | Rutas HTTP que llama |
|---|---|---|
| `character_library_editor.js` | Nodo `GmorksCharacterLibrary` (`character_library/`) | — |
| `editor_dialog.js` | — | `/gmorks/character_library/*` (13 rutas en `character_library/editor_routes.py`) |
| `toolbar.js` | — | — (solo abre `api.apiURL("/gmorks/watchpoint/")`) |
| `watchpoint_open_viewer.js` | Nodo `WatchPoint` (`watchpoint/`) | — (solo abre `api.apiURL("/gmorks/watchpoint/")`) |
| `watchpoint-floating.js` | Nodo `WatchPoint` (`watchpoint/`) | — (escucha eventos `executed` vía API de ComfyUI) |
| `wp_list_buttons.js` | Nodo `WPSmartListCycler` (`wp_list/`) | `POST /gmorks/wp/list_cycler/reset` |
| `prompt_cleaner.js` | — | — (solo opera en DOM) |

## Reglas al editar

- Prefijo de extensión: `Gmorks.` (o `GmorksNodes.` para compatibilidad histórica con `toolbar.js`).
- No agregar dependencias externas ni paso de compilación: los archivos se sirven como están.
- Los imports de ComfyUI siempre son `../../scripts/app.js` y `../../scripts/api.js` (rutas relativas fijas del framework).
- Botones que no deben persistir en el workflow: asignar `serialize = false`.
- Usar `api.apiURL()` para construir URLs hacia el servidor (respeta la ruta base de ComfyUI).
- CSS del diálogo de personaje: prefijo `cl-`, usar variables CSS de ComfyUI (`--comfy-menu-bg`, etc.).
- No leer módulos fuera de `web/` para entender contratos; verificar rutas HTTP con búsquedas puntuales en los submódulos Python.