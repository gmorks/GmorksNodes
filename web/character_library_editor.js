// Pegamento con ComfyUI: agrega el botón "Edit character" al nodo y abre el editor.
import { app } from "../../scripts/app.js"; // la aplicación de ComfyUI
import { api } from "../../scripts/api.js"; // el cliente para hablar con el servidor de ComfyUI
import { openCharacterEditor } from "./editor_dialog.js"; // el diálogo del editor

const NODE_ID = "GmorksCharacterLibrary"; // identificador del nodo (el mismo de nodes.py)

async function request(method, path, payload) { // llama a las rutas del editor
  const options = { method, headers: { "X-Character-Library": "1" } }; // cabecera propia que exige el servidor
  if (payload instanceof Blob) { // si lo que se manda es un archivo (una imagen de referencia)...
    options.headers["Content-Type"] = payload.type || "application/octet-stream"; // ...se indica su tipo
    options.body = payload; // ...y se envía tal cual
  } else if (payload !== undefined) { // si son datos normales...
    options.headers["Content-Type"] = "application/json"; // ...se indica que son JSON
    options.body = JSON.stringify(payload); // ...y se envían como texto
  } // fin del if
  const response = await api.fetchApi(path, options); // se hace la petición
  let json = null; // respuesta ya interpretada
  try { json = await response.json(); } catch (err) { json = null; } // si no es JSON, queda en null
  return { status: response.status, json }; // se devuelve código y contenido
}

app.registerExtension({ // se registra la extensión en ComfyUI
  name: "Gmorks.CharacterLibraryEditor", // nombre único de la extensión
  async nodeCreated(node) { // se ejecuta cada vez que se crea un nodo
    if (node.comfyClass !== NODE_ID) return; // solo nos interesan los Character Library
    node.addWidget("button", "Edit character", null, () => { // se agrega el botón al nodo
      const widget = (node.widgets || []).find((w) => w.name === "character"); // el dropdown "character" del nodo
      openCharacterEditor({ // se abre el editor
        initialName: widget ? widget.value : "", // empieza con el personaje elegido en el nodo
        request, // función para hablar con el servidor
        urlFor: (path) => api.apiURL(path), // arma la dirección completa de las miniaturas (respeta la ruta base de ComfyUI)
        onSaved: () => { if (app.refreshComboInNodes) app.refreshComboInNodes(); }, // al guardar, se refrescan los dropdowns (igual que la tecla R)
      }); // fin de la llamada
    }, { serialize: false }); // el botón no se guarda en el workflow
  }, // fin de nodeCreated
}); // fin del registro
