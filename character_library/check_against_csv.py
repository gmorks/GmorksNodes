# Prueba de aceptación: compara el prompt de tu cadena actual (reconstruida) contra el del nodo nuevo.
# Uso:  python check_against_csv.py --csv "C:\ruta\dablc_characters_v6.csv"
# No toca tu biblioteca real: migra a una carpeta temporal y compara ahí.
import argparse  # para leer las opciones de la línea de comandos
import csv  # para leer el CSV
import os  # para apuntar la biblioteca a una carpeta temporal
import tempfile  # para crear esa carpeta temporal

try:  # cuando se importa como parte del paquete
    from . import character_logic as logic  # lógica del nodo (import relativo)
    from . import migrate_csv  # script de migración (import relativo)
except ImportError:  # cuando se corre como script suelto
    import character_logic as logic  # lógica del nodo (import normal)
    import migrate_csv  # script de migración (import normal)

OLD_OUTFITS = [  # (nombre del outfit nuevo, cómo lo armaba tu workflow actual con columnas del CSV)
    ("Uniforme", ("upper_body_attire", "lower_body_attire", "accessories")),  # el uniforme llevaba también los accesorios
    ("Casual", ("base_casual_outfit",)),  # casual
    ("Ropa interior", ("base_underwear",)),  # ropa interior
    ("Cosplay animal", ("animal_cosplay",)),  # cosplay animal
]  # fin de la lista


def old_chain(row: dict, columns: tuple) -> str:  # reconstruye el prompt de tu cadena actual para un outfit
    cell = lambda column: (row.get(column) or "").strip()  # lee una celda sin espacios sobrantes
    face = logic.join_segments(cell("face"), "", cell("base_expression"))  # rostro: face + (wildcard vacío) + expresión
    hair = logic.join_segments(cell("hair_style"), cell("hair_color"))  # pelo: peinado + color
    outfit = logic.join_segments(*(cell(c) for c in columns))  # outfit: las columnas que lo forman
    return logic.join_segments(face, hair, cell("body_type"), outfit)  # personaje: rostro, pelo, cuerpo, outfit


def main() -> int:  # corre la comparación y devuelve 0 si todo coincide
    parser = argparse.ArgumentParser(description="Compara tu cadena actual contra el nodo nuevo.")  # define las opciones
    parser.add_argument("--csv", required=True, help="Ruta de tu CSV")  # opción obligatoria
    args = parser.parse_args()  # lee lo que escribiste en la consola
    with open(args.csv, "r", encoding="utf-8-sig", newline="") as handle:  # abre el CSV
        rows = list(csv.DictReader(handle))  # filas como diccionarios
    mismatches = 0  # contador de diferencias
    checks = 0  # contador de comparaciones
    with tempfile.TemporaryDirectory() as tmp:  # carpeta temporal que se borra sola al terminar
        os.environ["CHARACTER_LIBRARY_PATH"] = tmp  # la biblioteca de la prueba vive ahí
        migrate_csv.migrate(args.csv)  # se migra el CSV a la carpeta temporal
        for row in rows:  # para cada personaje...
            name = (row.get("name") or "").strip()  # ...su nombre
            for outfit_name, columns in OLD_OUTFITS:  # ...y cada outfit
                expected = old_chain(row, columns)  # prompt de la cadena actual
                accessory = "Accesorios" if outfit_name == "Uniforme" else logic.NO_ACCESSORY  # el uniforme llevaba los accesorios
                new = logic.build_character(name, outfit=outfit_name, accessory=accessory)["character_prompt"]  # prompt del nodo nuevo
                checks += 1  # una comparación más
                if new != expected:  # si no coinciden...
                    mismatches += 1  # ...se cuenta
                    print(f"DIFERENTE  {name} / {outfit_name}\n  actual: {expected}\n  nuevo : {new}")  # ...y se muestran ambos
        print(f"{checks - mismatches} de {checks} comparaciones idénticas.")  # resumen final
        os.environ.pop("CHARACTER_LIBRARY_PATH", None)  # se quita la variable temporal
    return 1 if mismatches else 0  # código de salida: 0 = todo bien


if __name__ == "__main__":  # solo si se corre como script
    raise SystemExit(main())  # termina con el código de salida
