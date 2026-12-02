# Lógica que arma el prompt y elige outfit, accesorio y referencia. No depende de ComfyUI (así se puede probar sola).
try:  # cuando ComfyUI carga el paquete, los imports relativos funcionan
    from . import library_store as store  # el módulo de almacenamiento, importado de forma relativa
    from ..core import logging as log  # log unificado de la suite (prefijo [GmorksNodes])
except ImportError:  # cuando se corre como script suelto (pruebas, migración) se usa el import normal
    import library_store as store  # el mismo módulo, importado de forma normal
    import sys  # para poder encontrar la carpeta core/ cuando se corre como script suelto
    from pathlib import Path as _Path  # ruta de este archivo
    _root = str(_Path(__file__).resolve().parents[1])  # raíz del paquete GmorksNodes (la que contiene core/)
    if _root not in sys.path:  # si todavía no está en el path...
        sys.path.insert(0, _root)  # ...se agrega
    from core import logging as log  # log unificado de la suite

DEFAULT_OUTFIT = "(default)"  # opción del dropdown: usar el default_outfit del personaje
NO_ACCESSORY = "ninguno"  # opción del dropdown: no agregar accesorios
ALL_ACCESSORIES = "todos"  # opción del dropdown: agregar todos los accesorios del personaje
NO_REFERENCE = "ninguna"  # opción del dropdown: no usar imagen de referencia
NO_CHARACTERS = "(sin personajes)"  # texto de relleno cuando la biblioteca está vacía
SEPARATOR = ", "  # separador entre bloques del prompt (igual que tus composers)


def as_text(value) -> str:  # convierte cualquier valor del JSON en texto (tolerante con errores de formato)
    if value is None:  # un campo vacío (null) o que falta...
        return ""  # ...cuenta como texto vacío
    if isinstance(value, (list, tuple)):  # si alguien escribió una lista en vez de texto...
        return SEPARATOR.join(t for t in (as_text(v).strip() for v in value) if t)  # ...se une con comas
    return str(value)  # cualquier otra cosa se convierte a texto


def clean(segment) -> str:  # limpia un segmento: quita espacios y comas sobrantes en los bordes
    return as_text(segment).strip(" ,\t\r\n")  # así nunca aparece ",," al unir bloques


def join_segments(*segments) -> str:  # une segmentos con ", " omitiendo los vacíos
    return SEPARATOR.join(s for s in (clean(x) for x in segments) if s)  # limpia cada uno y descarta los vacíos


def normalize_outfit(entry) -> dict:  # convierte un outfit del JSON en {upper, lower, text}
    if isinstance(entry, dict):  # lo normal: un outfit con partes y/o texto libre
        return {  # se devuelven las tres partes, vacías si faltan
            "upper": clean(entry.get("upper")),  # parte superior
            "lower": clean(entry.get("lower")),  # parte inferior
            "text": clean(entry.get("text")),  # texto libre
        }  # fin del diccionario
    return {"upper": "", "lower": "", "text": clean(entry)}  # si el outfit es solo un texto, se trata como texto libre


def accessory_text(entry) -> str:  # obtiene el texto de un accesorio
    if isinstance(entry, dict):  # tolera un accesorio escrito como {"text": "..."}
        return clean(entry.get("text"))  # se toma el campo text
    return clean(entry)  # lo normal: el accesorio es directamente un texto


def resolve_character_name(choice, index=-1) -> str:  # decide qué personaje usar (dropdown o índice)
    names = store.list_characters()  # personajes que existen en la biblioteca
    if not names:  # si no hay ninguno...
        raise store.CharacterLibraryError(  # ...se explica qué hacer
            f"No hay personajes en la biblioteca: {store.library_root()}\n  Corre migrate_csv.py para crearlos desde tu CSV, o copia ahí las carpetas de tus personajes."  # mensaje claro
        )  # fin del error
    if isinstance(index, int) and not isinstance(index, bool) and index >= 0:  # si llegó un índice válido (tu cycler)...
        return names[index % len(names)]  # ...se usa, dando la vuelta si se pasa del último
    if choice not in names:  # si el nombre del dropdown ya no existe...
        raise store.CharacterLibraryError(  # ...error claro
            f"El personaje '{choice}' no existe en {store.library_root()}. Disponibles: {', '.join(names)}. Si lo agregaste hace poco, refresca los nodos con la tecla R."  # con la lista de los que sí existen
        )  # fin del error
    return choice  # el personaje elegido en el dropdown


def _pick_outfit_name(name, data, outfits, choice):  # decide qué outfit usar; devuelve su nombre o None
    if choice == DEFAULT_OUTFIT:  # si se eligió "(default)"...
        default = as_text(data.get("default_outfit")).strip()  # ...se busca el default_outfit del personaje
        if not default:  # si el personaje no define uno...
            return None  # ...no se agrega ningún outfit (no es un error)
        if default not in outfits:  # si define uno que no existe (por ejemplo un typo)...
            raise store.CharacterLibraryError(  # ...error claro
                f"El default_outfit de {name} es '{default}', pero {name} no tiene ese outfit. Outfits de {name}: {', '.join(outfits) or '(ninguno)'}"  # con la lista real
            )  # fin del error
        return default  # el outfit por defecto
    if choice not in outfits:  # si se eligió un outfit que este personaje no tiene...
        raise store.CharacterLibraryError(  # ...error claro (lo que quedó decidido en la spec)
            f"{name} no tiene el outfit '{choice}'. Outfits de {name}: {', '.join(outfits) or '(ninguno)'}"  # con la lista real
        )  # fin del error
    return choice  # el outfit elegido


def build_character(character, outfit=DEFAULT_OUTFIT, accessory=NO_ACCESSORY, reference=NO_REFERENCE,
                    character_index=-1, face_extra="", outfit_override="") -> dict:  # arma todas las salidas del nodo
    name = resolve_character_name(character, character_index)  # qué personaje se usa
    data = store.load_character(name)  # sus datos (puede lanzar un error claro si el JSON está mal)
    outfits = data.get("outfits") if isinstance(data.get("outfits"), dict) else {}  # sus outfits (vacío si falta o está mal)
    accessories = data.get("accessories") if isinstance(data.get("accessories"), dict) else {}  # sus accesorios (vacío si falta)

    parts = {"upper": "", "lower": "", "text": ""}  # partes del outfit; se llenan más abajo
    override = clean(outfit_override)  # texto que reemplaza al outfit (tu wildcard o el nude)
    if override:  # si llegó un override...
        outfit_text = override  # ...ese es el outfit y no se valida el dropdown
    else:  # si no...
        chosen = _pick_outfit_name(name, data, outfits, outfit)  # ...se decide el outfit (o falla con mensaje claro)
        if chosen is None:  # si no hay outfit por defecto...
            outfit_text = ""  # ...el outfit queda vacío
        else:  # si hay outfit...
            parts = normalize_outfit(outfits[chosen])  # ...se separan sus partes
            outfit_text = join_segments(parts["upper"], parts["lower"], parts["text"])  # y se arma el texto completo

    if accessory == NO_ACCESSORY:  # sin accesorios...
        accessories_text = ""  # ...texto vacío
    elif accessory == ALL_ACCESSORIES:  # todos los accesorios...
        accessories_text = join_segments(*(accessory_text(v) for v in accessories.values()))  # ...se unen todos
    else:  # un accesorio concreto...
        accessories_text = accessory_text(accessories[accessory]) if accessory in accessories else ""  # ...si no lo tiene este personaje, simplemente no se agrega

    ref_path = None  # ruta de la imagen de referencia (None = sin referencia)
    if reference != NO_REFERENCE:  # si se pidió una referencia...
        refs = store.list_refs(name)  # ...se buscan las del personaje
        if reference not in refs:  # si no tiene esa referencia...
            raise store.CharacterLibraryError(  # ...error claro
                f"{name} no tiene la referencia '{reference}'. Referencias de {name}: {', '.join(refs) or '(ninguna)'}. Carpeta: {store.character_dir(name) / store.REFS_DIR}"  # con la lista y la carpeta
            )  # fin del error
        ref_path = refs[reference]  # ruta de la imagen elegida

    face_block = join_segments(data.get("face"), face_extra, data.get("expression"))  # rostro + extra (tu wildcard) + expresión
    hair_block = join_segments(data.get("hair_style"), data.get("hair_color"))  # peinado + color de pelo
    body = clean(data.get("body_type"))  # tipo de cuerpo
    prompt = join_segments(face_block, hair_block, body, outfit_text, accessories_text)  # el prompt completo, en el orden de tu workflow
    return {  # todas las salidas del nodo
        "name": clean(data.get("name")) or name,  # nombre (si el JSON no lo trae, se usa el de la carpeta)
        "trigger": clean(data.get("trigger")),  # trigger word
        "face_block": face_block,  # bloque de rostro
        "hair_block": hair_block,  # bloque de pelo
        "body": body,  # cuerpo
        "outfit": outfit_text,  # outfit completo
        "outfit_upper": "" if override else parts["upper"],  # parte superior (vacía si hubo override)
        "outfit_lower": "" if override else parts["lower"],  # parte inferior (vacía si hubo override)
        "accessories": accessories_text,  # accesorios elegidos
        "character_prompt": prompt,  # prompt completo del personaje
        "negative": clean(data.get("negative")),  # negativo del personaje
        "reference_path": ref_path,  # ruta de la imagen (el nodo la convierte en IMAGE)
        "reference_name": reference if ref_path else "",  # nombre de la referencia usada
    }  # fin del diccionario


def _add_unique(target: list, items) -> None:  # agrega elementos a una lista sin repetir y conservando el orden
    for item in items:  # para cada elemento...
        if item not in target:  # ...si todavía no está...
            target.append(item)  # ...se agrega


def gather_options() -> dict:  # junta las opciones de los dropdowns leyendo toda la biblioteca
    characters = store.list_characters()  # personajes existentes
    outfits, accessories, refs = [], [], []  # listas que conservan el orden de aparición
    for name in characters:  # se revisa cada personaje
        try:  # un JSON dañado no debe romper la carga del nodo
            data = store.load_character(name)  # datos del personaje
            if isinstance(data.get("outfits"), dict):  # si tiene outfits...
                _add_unique(outfits, data["outfits"].keys())  # ...se suman sus nombres
            if isinstance(data.get("accessories"), dict):  # si tiene accesorios...
                _add_unique(accessories, data["accessories"].keys())  # ...se suman sus nombres
        except Exception as err:  # si algo falla con ese personaje...
            log.warning(f"No pude leer a '{name}' al armar los dropdowns: {err}")  # ...solo se avisa en consola
        try:  # lo mismo para las referencias
            _add_unique(refs, store.list_refs(name).keys())  # se suman los nombres de sus referencias
        except Exception as err:  # si falla...
            log.warning(f"No pude leer las referencias de '{name}': {err}")  # ...se avisa en consola
    return {  # las listas finales para los dropdowns
        "characters": characters or [NO_CHARACTERS],  # personajes (o el texto de relleno)
        "outfits": [DEFAULT_OUTFIT] + outfits,  # "(default)" primero y luego todos los outfits
        "accessories": [NO_ACCESSORY, ALL_ACCESSORIES] + accessories,  # "ninguno" y "todos" primero
        "references": [NO_REFERENCE] + refs,  # "ninguna" primero y luego las referencias
    }  # fin del diccionario


REQUIRED_REFS = ("face", "body", "uniform")  # las tres referencias de identidad que el nodo Character Refs busca en cada personaje


def find_ref_ci(character: str, stem: str):  # busca una referencia por nombre sin distinguir mayúsculas; devuelve la ruta o None
    for found, path in store.list_refs(character).items():  # para cada referencia que existe en disco...
        if found.casefold() == stem.casefold():  # ...si el nombre coincide (sin distinguir mayúsculas)...
            return path  # ...esa es la imagen
    return None  # si no hay ninguna, se devuelve None


def missing_required_refs(character: str) -> list:  # qué referencias de identidad le faltan a un personaje
    return [stem for stem in REQUIRED_REFS if find_ref_ci(character, stem) is None]  # las que no se encuentran


def resolve_refs_character(name, character, index=-1) -> str:  # decide qué personaje usa Character Refs: name conectado > índice > dropdown
    wanted = clean(name)  # el texto que llegó por la entrada name (vacío si no se conectó nada)
    if not wanted:  # si no hay name conectado...
        return resolve_character_name(character, index)  # ...se usa el índice o el dropdown, como en Character Library
    names = store.list_characters()  # personajes que existen en la biblioteca
    for folder in names:  # primero se busca por nombre de carpeta (sin distinguir mayúsculas)...
        if folder.casefold() == wanted.casefold():  # ...si coincide...
            return folder  # ...ese es el personaje
    for folder in names:  # después se busca por el campo "name" del JSON (por si no es igual al nombre de la carpeta)...
        try:  # un JSON dañado no debe impedir buscar en los demás
            if clean(store.load_character(folder).get("name")).casefold() == wanted.casefold():  # ...si coincide...
                return folder  # ...ese es el personaje
        except store.CharacterLibraryError:  # si ese JSON está mal...
            continue  # ...se sigue con el siguiente
    raise store.CharacterLibraryError(  # si no se encontró en ningún lado...
        f"El personaje '{wanted}' (de la entrada name) no existe en {store.library_root()}. Disponibles: {', '.join(names) or '(ninguno)'}."  # ...error claro
    )  # fin del error


def build_refs(name=None, character="", character_index=-1) -> dict:  # arma las tres rutas de imagen de Character Refs
    resolved = resolve_refs_character(name, character, character_index)  # qué personaje se usa
    paths = {}  # ruta de cada referencia (o None si falta)
    for stem in REQUIRED_REFS:  # para face, body y uniform...
        paths[stem] = find_ref_ci(resolved, stem)  # ...se busca la imagen
        if paths[stem] is None:  # si falta...
            log.warning(f"{resolved} no tiene la referencia '{stem}' en {store.character_dir(resolved) / store.REFS_DIR}; esa salida va vacía.")  # ...se avisa en la consola (sin error)
    return {"character": resolved, **paths}  # personaje usado y las tres rutas
