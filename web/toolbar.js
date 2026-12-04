import { app } from "../../scripts/app.js";                                  // objeto principal de ComfyUI
import { api } from "../../scripts/api.js";                                  // API de ComfyUI: sirve para armar la URL correcta del servidor

const VIEWER_PATH = "/gmorks/watchpoint/";                                   // ruta del viewer dentro del servidor de ComfyUI
const WINDOW_NAME = "gmorks-watchpoint";                                     // nombre de la pestaña: así se reutiliza en vez de abrir una nueva cada vez
const ICON_CLASS = "gmorks-wp-icon";                                         // nombre de la clase CSS que dibuja nuestro ícono
const ICON_URL = new URL("./assets/wp-icon.svg", import.meta.url).href;      // ruta del SVG relativa a este archivo (no depende del nombre de la carpeta del custom node)

const style = document.createElement("style");                               // crea una etiqueta <style> para el CSS del ícono
style.textContent = `
.${ICON_CLASS} {
    display: inline-block;                                                   /* se comporta como un ícono en línea */
    width: 1.1em;                                                            /* ancho del ícono */
    height: 1.1em;                                                           /* alto del ícono */
    background-color: currentColor;                                          /* toma el color del texto del botón (se adapta al tema) */
    -webkit-mask: url("${ICON_URL}") center / contain no-repeat;             /* recorta el color con la forma del SVG (Chrome/Edge) */
    mask: url("${ICON_URL}") center / contain no-repeat;                     /* lo mismo, versión estándar */
}
`;
document.head.appendChild(style);                                            // IMPORTANTE: sin esta línea el CSS nunca se aplica a la página

function openViewer() {                                                      // lo que pasa al hacer clic en el botón
    const url = api.fileURL ? api.fileURL(VIEWER_PATH) : VIEWER_PATH;        // URL del viewer (respeta el puerto y el prefijo; si fileURL no existe, usa la ruta simple)
    const win = window.open("", WINDOW_NAME);                                // busca la pestaña del viewer; si no existe, abre una en blanco (sin recargar la existente)
    if (!win) {                                                              // si el navegador bloqueó la ventana emergente...
        console.warn("GmorksNodes: el navegador bloqueó la pestaña del viewer"); // ...se avisa en consola
        return;                                                              // ...y se termina
    }
    if (win.location.href === "about:blank") win.location.href = url;        // si la pestaña es nueva (en blanco), se carga el viewer
    win.focus();                                                             // se trae la pestaña al frente
}

app.registerExtension({                                                      // registra la extensión en ComfyUI
    name: "GmorksNodes.Toolbar",                                             // nombre de la extensión

    actionBarButtons: [                                                      // botones de la barra superior
        {
            icon: ICON_CLASS,                                                // el "ícono" es una clase CSS: aquí va la nuestra en lugar de la de lucide
            tooltip: "WatchPoint Viewer",                                    // texto al pasar el mouse
            onClick: openViewer,                                             // abre el viewer
        },
    ],
});
