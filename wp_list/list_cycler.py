import json
import random
from server import PromptServer
from aiohttp import web

from ..core import logging as log  # log unificado de la suite (prefijo [GmorksNodes])
from ..core import paths as core_paths  # resolución de rutas de la suite


class WPSmartListCycler:
    def __init__(self):
        """Ubica (y crea si hace falta) el archivo de estado dentro de GmorksNodes/data."""
        self.data_path = core_paths.data_dir() / "list_state.json"  # estado persistente de la suite
        self.data_path.parent.mkdir(parents=True, exist_ok=True)  # se crea la carpeta 'data' si no existe

    @classmethod
    def INPUT_TYPES(s):
        """Define las entradas del nodo: la lista, el modo de ciclado y sus parámetros."""
        return {
            "required": {
                "list_string": ("STRING", {"default": "0,1,2,3,4,5"}),
                "mode": (["increment-wrap", "random-shuffled", "fixed"],),
                "fixed_index": ("INT", {"default": 0, "min": 0, "max": 1000}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
            },
            "hidden": {"unique_id": "UNIQUE_ID"},
        }

    RETURN_TYPES = ("INT", "STRING")
    RETURN_NAMES = ("index", "index_as_string")
    FUNCTION = "get_next_value"
    CATEGORY = "Gmorks/Logic"

    @classmethod
    def IS_CHANGED(s, **kwargs):
        """
        Forzamos a ComfyUI a que ignore la caché de este nodo devolviendo
        un valor distinto en cada consulta.
        """
        return random.random()

    def load_state(self):
        """Lee el estado persistente del disco; devuelve {} si no existe o está dañado."""
        try:
            if self.data_path.exists():
                with open(self.data_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception: pass
        return {}

    def save_state(self, state):
        """Guarda el estado en disco; si falla, lo reporta por el log de la suite."""
        try:
            with open(self.data_path, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=4)
        except Exception as e:
            log.error(f"Fallo al guardar list_state.json: {e}")

    def get_next_value(self, list_string, mode, fixed_index, seed, unique_id):
        """Devuelve el siguiente valor de la lista según el modo (increment-wrap, random-shuffled, fixed)."""
        # 1. Preparar items
        items = [int(x.strip()) for x in list_string.split(",") if x.strip()] or [0]
        state = self.load_state()

        if unique_id not in state:
            state[unique_id] = {"last_idx": -1, "shuffled_list": []}

        node_state = state[unique_id]
        out_value = items[0]

        # 2. Lógica de selección
        if mode == "fixed":
            idx = fixed_index % len(items)
            out_value = items[idx]
            node_state["last_idx"] = idx

        elif mode == "increment-wrap":
            new_idx = (node_state.get("last_idx", -1) + 1) % len(items)
            out_value = items[new_idx]
            node_state["last_idx"] = new_idx

        elif mode == "random-shuffled":
            shuffled = node_state.get("shuffled_list", [])

            # Regenerar bolsa si está vacía o el tamaño de la lista cambió
            log.debug(f"Nodo {unique_id} estado actual: {node_state}")
            if not shuffled or max(shuffled, default=-1) >= len(items):
                shuffled = list(range(len(items)))
                random.shuffle(shuffled)
                log.debug(f"Nodo {unique_id} barajando nueva lista: {shuffled}")

            idx_to_use = shuffled.pop(0)
            out_value = items[idx_to_use]
            node_state["shuffled_list"] = shuffled
            node_state["last_idx"] = idx_to_use

        # 3. Guardado inmediato
        state[unique_id] = node_state
        self.save_state(state)
        log.debug(f"Nodo {unique_id} ejecutado. Resultado: {out_value}")
        return (int(out_value), str(out_value))


# --- API ENDPOINT ---
@PromptServer.instance.routes.post("/gmorks/wp/list_cycler/reset")
async def reset_node_state(request):
    """Ruta POST que olvida el estado guardado de un nodo (botón RESET del widget)."""
    json_data = await request.json()
    node_id = str(json_data.get("node_id"))
    temp_instance = WPSmartListCycler()
    state = temp_instance.load_state()
    if node_id in state:
        del state[node_id]
        temp_instance.save_state(state)
        return web.json_response({"status": "success"})
    return web.json_response({"status": "not_found"})
