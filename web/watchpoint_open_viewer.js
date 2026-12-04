// Botón "Open viewer" en el nodo Watch Point: abre el visor web en otra pestaña.
import { app } from "../../scripts/app.js"; // la aplicación de ComfyUI
import { api } from "../../scripts/api.js"; // el cliente de ComfyUI (da la dirección base correcta)

const NODE_ID = "WatchPoint"; // identificador del nodo (el mismo de node.py)
const VIEWER_PATH = "/gmorks/watchpoint/"; // ruta del visor (la sirve watchpoint/web_bridge.py)
const TAB_NAME = "gmorks-watchpoint"; // nombre fijo de la pestaña: así se reutiliza en vez de abrir una nueva cada vez

let viewerTab = null; // la pestaña del visor que abrió este botón (o null si no hay)

function openViewer() { // abre el visor, o lo trae al frente si ya está abierto
  if (viewerTab && !viewerTab.closed) { // si la pestaña sigue abierta...
    viewerTab.focus(); // ...se trae al frente (sin recargarla, así no se pierde el zoom ni la selección)
    return; // ...y no se hace nada más
  } // fin del if
  viewerTab = window.open(api.apiURL(VIEWER_PATH), TAB_NAME); // se abre en otra pestaña (api.apiURL respeta la dirección y ruta base de ComfyUI)
  if (!viewerTab) console.warn("[GmorksNodes] El navegador bloqueó la pestaña del visor de Watch Point."); // aviso si un bloqueador de ventanas la impide
} // fin de openViewer

app.registerExtension({ // se registra la extensión en ComfyUI
  name: "Gmorks.WatchPoint.OpenViewerButton", // nombre único de la extensión (prefijo Gmorks.*)
  async nodeCreated(node) { // se ejecuta cada vez que se crea un nodo
    if (node.comfyClass !== NODE_ID) return; // solo nos interesan los Watch Point
    const button = node.addWidget("button", "Open viewer", null, openViewer, { serialize: false }); // se agrega el botón al nodo
    button.serialize = false; // el botón no se guarda en el workflow (igual que "Edit character" y "RESET STATE")
  }, // fin de nodeCreated
}); // fin del registro
