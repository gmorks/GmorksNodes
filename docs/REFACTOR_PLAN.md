# Plan de unificación arquitectónica — GmorksNodes

> Documento de trabajo. Define la **estructura estándar**, los **patrones de diseño**
> y las **prácticas de mantenimiento** a adoptar en toda la suite. No es la versión final.
>
> Complementa a [`ANALYSIS.md`](ANALYSIS.md) (que describe el estado actual y los hallazgos).

**Restricción rectora:** preservar el funcionamiento de los nodos ya probados, sin regresiones.
**Identificadores intocables:** los `node_id` / claves de `NODE_CLASS_MAPPINGS` y los nombres
de los nodos **no se renombran** (romperían workflows guardados).

---

## 1. Principios rectores

1. **No romper lo que funciona.** Cambios incrementales, cada uno verificable con la carga real.
2. **Una convención para todo.** Idioma, estilo, prefijos y estructura de archivos iguales en toda la suite.
3. **Separar capas.** Lógica pura ≠ almacenamiento ≠ transporte (HTTP) ≠ interfaz (nodos/JS).
4. **Seguridad primero.** Mantener y unificar las validaciones existentes (nombres, rutas, tamaños, origen).
5. **Costo/beneficio.** Es uso personal: priorizar claridad y mantenimiento, no perfección ni publicación.

---

## 2. Estructura estándar del proyecto

### 2.1 Estructura de carpetas objetivo

Se conserva la estructura actual (un subpaquete por herramienta) porque ya funciona y
minimiza el riesgo. Los cambios son de **contenido interno** y de **utilidades compartidas**:

```
GmorksNodes/
├── __init__.py                     # Punto de entrada (registro unificado)
├── core/                           # NUEVO: utilidades compartidas por la suite
│   ├── __init__.py
│   ├── logging.py                  # Log unificado con prefijo [GmorksNodes] y nivel configurable
│   ├── paths.py                    # Resolución de rutas por __file__ y datos persistentes
│   └── atomic_io.py                # Escritura atómica + lectura JSON tolerante al BOM
│
├── character_lora/                 # (sin cambios de estructura)
├── character_library/
│   ├── constants.py                # NUEVO: límites compartidos (MAX_JSON, MAX_IMAGE, MAX_ENTRIES...)
│   └── ... (igual)
├── wp_list/
├── watchpoint/
│   ├── logger.py                   # NUEVO: WatchPointLogger
│   ├── settings.py                 # NUEVO: SettingsManager
│   ├── windows.py                  # NUEVO: WindowManager + WatchPointWindow
│   ├── dialogs.py                  # NUEVO: WatchPointSettingsDialog
│   ├── node.py                     # NUEVO: WatchPoint + registro
│   └── __init__.py                 # Reexporta (superficie pública sin cambios)
├── discord/
├── data/
├── web/                            # (sin cambios de estructura)
├── docs/
│   ├── ANALYSIS.md
│   └── REFACTOR_PLAN.md
└── (las pruebas viven FUERA del paquete: `../tests/test_smoke.py`,
     porque `__init__.py` importa módulos de ComfyUI y pytest no puede
     importar el paquete fuera de ComfyUI)
```

> **Nota sobre pruebas:** `testpaths` apunta a `../tests`. Cualquier test dentro de
> `GmorksNodes/` haría que pytest importara el paquete raíz (que requiere ComfyUI).

> **Regla:** la **superficie pública** de cada subpaquete (`NODE_CLASS_MAPPINGS`,
> `NODE_DISPLAY_NAME_MAPPINGS`, `cleanup_all_watchpoints`, `WEB_DIRECTORY`) no cambia.
> Solo se reorganiza el interior.

### 2.2 Plantilla estándar de un subpaquete

Todos los subpaquetes siguen el mismo patrón:

```
subpaquete/
├── __init__.py        # Reexporta el registro y lo mínimo público (con __all__)
├── <modulo_nodo>.py   # Definición del nodo (V1 o V3) y su NODE_CLASS_MAPPINGS
├── <modulo_logica>.py # Lógica pura (sin ComfyUI) si aplica
└── <modulo_*>.py      # Almacenamiento / transporte / utilidades
```

### 2.3 Plantilla estándar de un módulo de nodo

**V1** (diccionario):

```python
CATEGORY = "Gmorks/<Categoria>"
RETURN_TYPES = (...)
RETURN_NAMES = (...)
FUNCTION = "<metodo>"

class MiNodo:
    @classmethod
    def INPUT_TYPES(cls): ...

    def <metodo>(self, ...):
        """<docstring de función en español>"""
        ...

NODE_CLASS_MAPPINGS = {"MiNodo": MiNodo}
NODE_DISPLAY_NAME_MAPPINGS = {"MiNodo": "🎯 Mi Nodo"}
```

**V3** (`io.ComfyNode`): igual que hoy (`define_schema` / `execute` / `fingerprint_inputs`),
pero **registrando también en el diccionario raíz** (nunca vía `comfy_entrypoint`).

---

## 3. Convenciones de nomenclatura

| Ámbito | Convención | Estado actual | Acción |
|---|---|---|---|
| Nombres de archivo | `snake_case.py` / `kebab-case.js` | Correcto | Mantener |
| Clases de nodo | `PascalCase` | Correcto | Mantener |
| Funciones y variables | `snake_case` | Correcto | Mantener |
| Constantes de módulo | `UPPER_SNAKE` | Correcto | Mantener |
| Helpers privados | `_prefijo_guion_bajo` | Correcto | Mantener |
| **`node_id` y claves de registro** | **Congelados** | Correcto | **No cambiar** |
| **Extensiones JS (`name`)** | **`Gmorks.<Herramienta>`** | Mixto (`WatchPoint.*`, `PromptCleaner`) | **Renombrar** |
| **Prefijos de ruta HTTP** | **`/gmorks/<herramienta>/...`** | Mixto | **Evaluar (opcional)** |
| Categorías del menú | `Gmorks/<Categoria>` | Correcto | Mantener |
| Nombres visibles de nodo | `<emoji> <Nombre>` | Correcto | Mantener |

**Renombrado de extensiones JS (seguro, sin impacto en workflows):**

| Actual | Propuesto |
|---|---|
| `Gmorks.CharacterLibraryEditor` | `Gmorks.CharacterLibraryEditor` (ya cumple) |
| `WatchPoint.FloatingPreview` | `Gmorks.WatchPoint.FloatingPreview` |
| `WatchPoint.ListCyclerButtons` | `Gmorks.WPSmartListCycler.Buttons` |
| `PromptCleaner` | `Gmorks.PromptCleaner` |

> El `name` de una extensión JS es un identificador interno del frontend; cambiarlo **no**
> afecta a los workflows guardados. Aun así, verificar que no se referencie desde otro JS.

**Prefijos de ruta HTTP:** cambiar `/wp/list_cycler/reset` o `/character_library/*`
implica tocar **JS y Python a la vez**. Se marca como **opcional** y de bajo beneficio;
si se hace, hacerlo en una sola etapa con verificación conjunta.

---

## 4. Patrones de diseño a adoptar

| Patrón | Dónde | Por qué |
|---|---|---|
| **Capas explícitas** (nodo → lógica → almacenamiento → transporte) | `character_library` (ya lo cumple) | Extender el mismo modelo a `discord` y `watchpoint` |
| **Utilidades compartidas** (`core/`) | Toda la suite | Eliminar duplicación de logs, rutas y escritura atómica |
| **Constantes centralizadas** | `character_library/constants.py` | Evitar deriva de límites entre módulos |
| **Fábrica de handlers** (`_json_post`) | `editor_routes` | Ya existe; generalizar patrones equivalentes |
| **Singleton controlado** | `WindowManager`, `WatchPointLogger` | Ya existe; documentar ciclo de vida |
| **Registro de cierre** (`ShutdownRegistry`) | `watchpoint` | Ya existe; conservar |
| **Errores tipados** (`EditorError`, `CharacterLibraryError`) | `character_library` | Ya existe; replicar en los demás subpaquetes |

**Anti-patrones a eliminar**
- Flags `DEBUG`/`STRICT_MODE` sueltos sin documentar → mover a `core/` o a constante clara.
- `try/except ImportError` repetido en cada módulo → reducir a los scripts y al punto de entrada.
- Métodos de una línea (`def f(self): ...`) → expandir.
- `console.log`/logs de depuración activos → controlar por flag.

---

## 5. Prácticas de mantenimiento

### 5.1 Idioma y estilo
- **Idioma único: español** para comentarios, docstrings, mensajes de log y mensajes de error.
  (Los identificadores técnicos, los `node_id` y el código de ComfyUI permanecen como están.)
- **Indentación: 4 espacios en Python y 2 espacios en JS** (el estilo mayoritario por lenguaje).
- **Comentarios a nivel de función** (regla del usuario): toda función pública y todo helper
  lleva docstring/comentario que explica qué hace.

### 5.2 Logging
- Prefijo único `[GmorksNodes]` (ya usado en `__init__.py`) en toda la suite.
- Niveles (`debug`/`info`/`warning`/`error`) y un interruptor central
  (p. ej. variable de entorno `GMORKS_DEBUG`) que active los mensajes de depuración.
- Nada de `print()` suelto en rutas críticas; usar el helper de `core/logging`.

### 5.3 Datos y configuración
- Toda ruta a recursos (`config.ini`, `watchpoint_settings.json`, iconos, `data/`)
  se resuelve **por `__file__`** mediante `core/paths.py` (evita rutas rotas al mover archivos).
- Datos persistentes bajo `GmorksNodes/data/`; estado de usuario bajo `ComfyUI/user/` (ya es así).
- Escritura de JSON siempre atómica (un único helper en `core/atomic_io.py`).

### 5.4 Seguridad (mantener y unificar)
- Validación de nombres (`is_safe_name`) y comprobación de que la ruta queda dentro del destino.
- Cabecera `X-Character-Library` + validación de `Origin`/`Host` en rutas que escriben.
- Límites de tamaño (cuerpo JSON, subidas, zip descomprimido) centralizados.

### 5.5 Pruebas y verificación
- `pytest` como herramienta única (configurada en `pyproject.toml`).
- Mantener `check_against_csv.py` como **prueba de aceptación funcional** de la biblioteca.
- Prueba de humo de importación (`tests/test_smoke.py`) para lógica pura.
- Tras cada etapa: **arrancar ComfyUI real y confirmar** los 6 nodos, las categorías y las 13 rutas.

### 5.6 Control de cambios
- Un cambio = una etapa = una verificación de carga.
- No mezclar "limpieza" con "cambio funcional" en el mismo commit.
- Registrar en `docs/` cualquier decisión que afecte a varias etapas.

---

## 6. Hoja de ruta por etapas

Cada etapa es **independiente** y **verificable**. Ordenadas por relación beneficio/riesgo.

### Etapa 0 — Base (hecha)
- `README.md`, `pyproject.toml`, `docs/`, prueba de humo. Sin tocar código de nodos.

### Etapa 1 — Correcciones puntuales (bajo riesgo)
- `wp_list_buttons.js`: declarar/quitar `DEBUG` y añadir `.catch()` + `Content-Type` al `fetch`.
- Apagar/condicionar `DEBUG` en `list_cycler.py`.
- Retirar `console.log` de depuración en `watchpoint-floating.js`.
- **Verificación:** cargar ComfyUI; botón RESET y ventana flotante siguen funcionando.

### Etapa 2 — Homogeneización de idioma y estilo (bajo riesgo)
- Traducir comentarios/docstrings de `send_to_discord.py` y `watchpoint-floating.js`.
- Unificar indentación (Python 4 / JS 2).
- **Verificación:** carga real + ejecución de los nodos afectados.

### Etapa 3 — Utilidades compartidas y constantes (riesgo bajo-medio)
- Crear `core/` (logging, paths, atomic_io) y migrar usos.
- Crear `character_library/constants.py` y unificar límites.
- **Verificación:** carga real + `pytest` + `check_against_csv.py`.

### Etapa 4 — Prefijo único de extensiones JS (bajo riesgo)
- Renombrar `name` de las extensiones a `Gmorks.*`.
- **Verificación:** todas las extensiones siguen montando (botones, atajos, ventana).

### Etapa 5 — División de módulos grandes (riesgo medio)
- Dividir `watch_point.py` en `logger/settings/windows/dialogs/node.py`.
- Separar la lógica de envío en `send_to_discord.py`.
- Conservar símbolos exportados; **verificación reforzada** (ventana, monitor, cierre, shutdown).

### Etapa 6 — (Opcional) Prefijos de ruta HTTP `Gmorks`
- Solo si se decide. Requiere cambiar JS y Python en la misma etapa.

---

## 7. Matriz de trazabilidad (qué toca cada etapa)

| Componente | E1 | E2 | E3 | E4 | E5 | E6 |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| `__init__.py` | | | ○ | | ○ | ○ |
| `character_lora` | | ○ | ○ | | | |
| `character_library/*` | | ○ | ● | | | ○ |
| `wp_list` | ● | ○ | ○ | ● | | ○ |
| `watchpoint` | ● | ● | ○ | ● | ● | |
| `discord` | | ● | ○ | | ● | |
| `web/*.js` | ● | ● | | ● | | ○ |

● = afectado directo · ○ = cambio menor/opcional

---

## 8. Criterios de aceptación (sin regresiones)

Tras **cada** etapa, la suite debe cumplir:

1. **Carga:** ComfyUI arranca y registra exactamente **6 nodos** en `NODE_CLASS_MAPPINGS`.
2. **V3 vivo:** `GmorksCharacterLibrary` y `GmorksCharacterRefs` aparecen en el menú
   (prueba de que el registro por diccionario sigue intacto).
3. **Categorías:** las 4 categorías `Gmorks/Characters`, `Gmorks/Logic`, `Gmorks/Watchpoint`,
   `Gmorks/Image` siguen presentes, con iconos.
4. **Rutas:** las 13 rutas `/character_library/*` y `/wp/list_cycler/reset` responden.
5. **Recursos:** `config.ini`, `watchpoint_settings.json` e icono se leen desde su nueva ubicación.
6. **Pruebas:** `pytest` pasa y `check_against_csv.py` reporta comparaciones idénticas.
7. **Sin identificadores cambiados:** ningún `node_id` ni clave de registro fue renombrado.

---

## 9. Qué NO hacer

- No renombrar `node_id`, claves de `NODE_CLASS_MAPPINGS` ni nombres visibles de nodo.
- No introducir `comfy_entrypoint` (el cargador ignora los nodos V3 si existe `NODE_CLASS_MAPPINGS`).
- No cambiar la estrategia de registro unificado por diccionario.
- No "limpiar" código funcional no comprendido: primero entender, luego refactorizar.
- No mezclar etapas en un mismo cambio.
