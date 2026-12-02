# Script de una sola vez: convierte tu CSV de personajes en la biblioteca (una carpeta por personaje).
# Uso:  python migrate_csv.py --csv "C:\ruta\dablc_characters_v6.csv"
# No modifica tu CSV y, por defecto, no sobrescribe carpetas que ya existan.
import argparse  # para leer las opciones de la línea de comandos
import csv  # para leer el CSV
from pathlib import Path  # rutas de archivos y carpetas

try:  # cuando se importa como parte del paquete
    from . import library_store as store  # almacenamiento de la biblioteca (import relativo)
except ImportError:  # cuando se corre como script suelto
    import library_store as store  # almacenamiento de la biblioteca (import normal)

YOKAI_PLACEHOLDER = "yokai costume"  # texto genérico para la columna yokai_cosplay cuando viene vacía
OUTFIT_COLUMNS = [  # outfits de una sola pieza: (nombre del outfit, columna del CSV)
    ("Casual", "base_casual_outfit"),  # outfit casual
    ("Ropa interior", "base_underwear"),  # ropa interior
    ("Cosplay animal", "animal_cosplay"),  # cosplay animal
]  # fin de la lista


def cell(row: dict, column: str) -> str:  # lee una celda del CSV de forma tolerante
    return (row.get(column) or "").strip()  # si la columna falta o está vacía devuelve ""; si no, el texto sin espacios


def row_to_character(row: dict) -> dict:  # convierte una fila del CSV en el diccionario de character.json
    outfits = {}  # aquí se juntan los outfits del personaje
    uniform = {}  # partes del Uniforme
    if cell(row, "upper_body_attire"):  # si hay parte superior...
        uniform["upper"] = cell(row, "upper_body_attire")  # ...se guarda
    if cell(row, "lower_body_attire"):  # si hay parte inferior...
        uniform["lower"] = cell(row, "lower_body_attire")  # ...se guarda
    if uniform:  # si el uniforme tiene al menos una parte...
        outfits["Uniforme"] = uniform  # ...se crea el outfit Uniforme
    for outfit_name, column in OUTFIT_COLUMNS:  # outfits de una sola pieza
        if cell(row, column):  # si la celda tiene texto...
            outfits[outfit_name] = {"text": cell(row, column)}  # ...se crea el outfit con ese texto
    outfits["Cosplay yokai"] = {"text": cell(row, "yokai_cosplay") or YOKAI_PLACEHOLDER}  # yokai: su texto o el placeholder
    accessories = {}  # accesorios situacionales
    if cell(row, "accessories"):  # si la celda de accesorios tiene texto...
        accessories["Accesorios"] = cell(row, "accessories")  # ...se guarda completo como un accesorio llamado "Accesorios"
    return {  # el contenido de character.json (el orden de las claves es el orden en el archivo)
        "config_version": store.SUPPORTED_VERSION,  # versión del formato
        "name": cell(row, "name"),  # nombre
        "trigger": cell(row, "lora"),  # la columna "lora" en realidad es el trigger word
        "face": cell(row, "face"),  # rostro
        "hair_style": cell(row, "hair_style"),  # peinado
        "hair_color": cell(row, "hair_color"),  # color de pelo
        "body_type": cell(row, "body_type"),  # cuerpo
        "expression": cell(row, "base_expression"),  # expresión base
        "negative": cell(row, "negative_prompt"),  # negativo del personaje
        "default_outfit": "Uniforme" if "Uniforme" in outfits else "",  # el Uniforme es el outfit por defecto (si existe)
        "outfits": outfits,  # outfits
        "accessories": accessories,  # accesorios
    }  # fin del diccionario


def migrate(csv_path, library=None, overwrite=False, dry_run=False) -> list:  # hace la migración y devuelve un resumen
    library = Path(library) if library else store.library_root()  # carpeta destino (por defecto la de la biblioteca)
    summary = []  # líneas de resumen para mostrar al final
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as handle:  # abre el CSV (utf-8-sig tolera el BOM de Excel)
        rows = list(csv.DictReader(handle))  # lee todas las filas como diccionarios
    for row in rows:  # para cada personaje...
        data = row_to_character(row)  # ...se arma su diccionario
        name = data["name"]  # su nombre
        if not store.is_safe_name(name):  # si el nombre no sirve como carpeta...
            summary.append(f"OMITIDO  {name!r}: nombre no válido (solo letras, números, espacios, _ y -)")  # ...se avisa
            continue  # ...y se sigue con el siguiente
        folder = library / name  # carpeta del personaje
        target = folder / store.CHARACTER_FILE  # su archivo character.json
        if target.exists() and not overwrite:  # si ya existe y no se pidió sobrescribir...
            summary.append(f"EXISTE   {name}: se deja como está (usa --overwrite para reemplazarlo)")  # ...se avisa
            continue  # ...y se sigue con el siguiente
        if not dry_run:  # si no es una simulación...
            store.write_json_atomic(target, data)  # ...se guarda el JSON
            (folder / store.REFS_DIR).mkdir(parents=True, exist_ok=True)  # ...y se crea la carpeta refs/ para tus imágenes
        verb = "SIMULADO" if dry_run else "CREADO  "  # palabra para el resumen
        summary.append(f"{verb} {name}: {len(data['outfits'])} outfits, {len(data['accessories'])} accesorios -> {target}")  # línea del resumen
    return summary  # se devuelve el resumen


def main() -> None:  # punto de entrada cuando se corre desde la consola
    parser = argparse.ArgumentParser(description="Convierte tu CSV de personajes en la biblioteca.")  # define las opciones
    parser.add_argument("--csv", required=True, help="Ruta de tu CSV (por ejemplo dablc_characters_v6.csv)")  # opción obligatoria
    parser.add_argument("--library", help="Carpeta destino (por defecto ComfyUI/user/character_library)")  # opción opcional
    parser.add_argument("--overwrite", action="store_true", help="Reemplaza personajes que ya existan")  # opción opcional
    parser.add_argument("--dry-run", action="store_true", help="Solo muestra lo que haría, sin escribir nada")  # opción opcional
    args = parser.parse_args()  # lee lo que escribiste en la consola
    for line in migrate(args.csv, args.library, args.overwrite, args.dry_run):  # corre la migración...
        print(line)  # ...y muestra el resumen


if __name__ == "__main__":  # solo si se corre como script (no al importarlo)
    main()  # ejecuta el programa
