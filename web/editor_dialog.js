// Diálogo del editor de personajes. Solo usa el DOM del navegador: no depende de ComfyUI, para poder probarlo aparte.
const STYLE_ID = "cl-editor-style"; // id de la etiqueta <style> para no inyectarla dos veces
const CSS = `
.cl-overlay{--cl-accent:#3b82f6;--cl-accent-soft:rgba(59,130,246,.18);--cl-danger:#f87171;--cl-warn:#fbbf24;--cl-ok:#4ade80;--cl-line:var(--border-color,#4a4a4a);--cl-surface:var(--comfy-menu-bg,#2f2f2f);--cl-field:var(--comfy-input-bg,#1c1c1c);--cl-warn-text:var(--cl-warn);--cl-ok-text:var(--cl-ok);--cl-danger-text:var(--cl-danger);position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center;font-family:sans-serif;}
@supports (color:color-mix(in srgb,red,blue)){.cl-overlay{--cl-warn-text:color-mix(in srgb,var(--cl-warn) 46%,var(--fg-color,#ddd));--cl-ok-text:color-mix(in srgb,var(--cl-ok) 50%,var(--fg-color,#ddd));--cl-danger-text:color-mix(in srgb,var(--cl-danger) 50%,var(--fg-color,#ddd));}}
.cl-dialog{width:min(1040px,95vw);height:min(780px,92vh);display:flex;flex-direction:column;background:var(--cl-surface);color:var(--fg-color,#ddd);border:1px solid var(--cl-line);border-radius:12px;box-shadow:0 18px 60px rgba(0,0,0,.65);overflow:hidden;}
.cl-header{display:flex;align-items:center;gap:16px;padding:14px 18px;border-bottom:1px solid var(--cl-line);}
.cl-avatar{width:54px;height:54px;flex:none;border-radius:12px;overflow:hidden;background:var(--cl-field);border:1px solid var(--cl-line);display:flex;align-items:center;justify-content:center;font-size:24px;font-weight:700;}
.cl-avatar img{width:100%;height:100%;object-fit:cover;object-position:top;display:block;}
.cl-avatar.cl-noface{border-style:dashed;opacity:.75;}
.cl-who{display:flex;flex-direction:column;gap:3px;min-width:0;}
.cl-kicker{font-size:10px;letter-spacing:.14em;text-transform:uppercase;opacity:.55;}
.cl-who-row{display:flex;align-items:center;gap:10px;}
.cl-overlay .cl-picker{font-size:19px;font-weight:700;padding:3px 8px;border:1px solid transparent;background:transparent;border-radius:8px;color:inherit;cursor:pointer;max-width:320px;}
.cl-overlay select option{background:var(--cl-surface);color:var(--fg-color,#ddd);}
.cl-overlay .cl-picker:hover,.cl-overlay .cl-picker:focus{border-color:var(--cl-line);background:var(--cl-field);outline:none;}
.cl-dirty{display:none;font-size:12px;color:var(--cl-warn-text);background:rgba(251,191,36,.12);border:1px solid rgba(251,191,36,.4);border-radius:999px;padding:2px 10px;white-space:nowrap;}
.cl-dirty.cl-on{display:inline-block;}
.cl-create{display:flex;gap:4px;align-self:flex-end;padding-left:16px;border-left:1px solid var(--cl-line);}
.cl-spacer{flex:1;}
.cl-tabs{display:flex;gap:2px;padding:0 18px;border-bottom:1px solid var(--cl-line);}
.cl-tab{padding:11px 16px;border:none;border-bottom:2px solid transparent;margin-bottom:-1px;background:transparent;color:inherit;opacity:.62;cursor:pointer;font-size:14px;}
.cl-tab:hover{opacity:.92;}
.cl-tab.cl-active{opacity:1;font-weight:600;border-bottom-color:var(--cl-accent);}
.cl-count{font-size:11px;font-weight:400;margin-left:7px;padding:1px 7px;border-radius:999px;background:rgba(127,127,127,.25);}
.cl-warnmark{margin-left:6px;color:var(--cl-warn-text);}
.cl-body{flex:1;min-height:0;overflow:auto;padding:18px;background:var(--cl-field);display:flex;flex-direction:column;}
.cl-footer{display:flex;align-items:center;gap:10px;padding:12px 18px;border-top:1px solid var(--cl-line);}
.cl-status{flex:1;font-size:13px;min-width:0;}
.cl-status.cl-ok{color:var(--cl-ok-text);} .cl-status.cl-error{color:var(--cl-danger-text);}
.cl-btn,.cl-overlay select{padding:6px 14px;border:1px solid var(--cl-line);border-radius:7px;background:var(--cl-surface);color:inherit;cursor:pointer;font-size:13px;}
.cl-btn:hover:not(:disabled){border-color:var(--cl-accent);}
.cl-btn:disabled{opacity:.42;cursor:default;}
.cl-sm{padding:4px 10px;font-size:12px;}
.cl-ghost{background:transparent;border-color:transparent;opacity:.85;}
.cl-ghost:hover:not(:disabled){background:rgba(127,127,127,.18);border-color:transparent;opacity:1;}
.cl-danger{color:var(--cl-danger-text);}
.cl-danger:hover:not(:disabled){border-color:var(--cl-danger);}
.cl-primary{background:var(--cl-accent);border-color:var(--cl-accent);color:#fff;font-weight:600;opacity:1;}
.cl-primary:hover:not(:disabled){filter:brightness(1.12);border-color:var(--cl-accent);}
.cl-save{padding:7px 22px;}
.cl-section{margin-bottom:22px;}
.cl-section-title{margin:0 0 10px;font-size:11px;letter-spacing:.12em;text-transform:uppercase;opacity:.55;font-weight:600;}
.cl-form{display:grid;grid-template-columns:200px 1fr;gap:10px 14px;align-items:start;}
.cl-form label{padding-top:8px;font-size:13px;opacity:.85;}
.cl-overlay input[type=text],.cl-overlay textarea{width:100%;box-sizing:border-box;padding:8px 10px;border:1px solid var(--cl-line);border-radius:7px;background:var(--cl-surface);color:var(--input-text,#eee);font-family:inherit;font-size:13px;line-height:1.45;}
.cl-overlay input[type=text]:focus,.cl-overlay textarea:focus,.cl-overlay select:focus{outline:none;border-color:var(--cl-accent);box-shadow:0 0 0 2px var(--cl-accent-soft);}
.cl-overlay textarea{resize:vertical;}
.cl-md{flex:1;min-height:0;display:grid;grid-template-columns:270px 1fr;gap:18px;}
.cl-side{display:flex;flex-direction:column;min-height:0;border:1px solid var(--cl-line);border-radius:10px;background:var(--cl-surface);overflow:hidden;}
.cl-side-head{display:flex;align-items:center;justify-content:space-between;padding:10px 12px;border-bottom:1px solid var(--cl-line);}
.cl-side-head h3{margin:0;font-size:12px;letter-spacing:.12em;text-transform:uppercase;opacity:.75;}
.cl-overlay .cl-filter{width:auto;margin:8px 8px 0;}
.cl-list{flex:1;min-height:0;overflow:auto;padding:6px;}
.cl-list:focus-visible{outline:2px solid var(--cl-accent-soft);outline-offset:-2px;}
.cl-item{padding:8px 10px;border-radius:7px;border-left:3px solid transparent;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.cl-item:hover{background:rgba(127,127,127,.16);}
.cl-item.cl-selected{background:var(--cl-accent-soft);border-left-color:var(--cl-accent);font-weight:600;}
.cl-detail{display:flex;flex-direction:column;gap:12px;min-height:0;min-width:0;}
.cl-detail-head{display:flex;flex-wrap:wrap;align-items:center;gap:6px;}
.cl-detail-title{flex:1 1 200px;min-width:140px;font-size:19px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.cl-detail .cl-field{flex:1 1 0;min-height:92px;display:flex;flex-direction:column;}
.cl-detail .cl-field textarea{flex:1;min-height:0;resize:none;}
.cl-field label{display:block;font-size:12px;margin-bottom:4px;opacity:.8;}
.cl-empty{opacity:.7;font-size:13px;padding:8px 4px;}
.cl-modal-backdrop{position:absolute;inset:0;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;}
.cl-modal{width:min(440px,90vw);padding:18px;background:var(--cl-surface);border:1px solid var(--cl-line);border-radius:12px;box-shadow:0 12px 40px rgba(0,0,0,.5);}
.cl-modal h3{margin:0 0 8px;} .cl-modal p{margin:0 0 12px;font-size:13px;line-height:1.45;}
.cl-modal .cl-error{color:var(--cl-danger-text);font-size:12px;min-height:16px;margin:6px 0;}
.cl-row{display:flex;justify-content:flex-end;gap:8px;margin-top:10px;}
.cl-warn{color:var(--cl-warn-text);font-size:13px;margin:6px 0;} .cl-good{color:var(--cl-ok-text);font-size:13px;margin:6px 0;}
.cl-radio{display:block;margin:8px 0;font-size:13px;cursor:pointer;line-height:1.35;}
.cl-radio input{margin-right:6px;vertical-align:middle;}
.cl-drop{border:2px dashed var(--cl-line);border-radius:10px;padding:20px;text-align:center;cursor:pointer;margin:10px 0;}
.cl-drop.cl-over{border-color:var(--cl-accent);background:var(--cl-accent-soft);}
.cl-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px;margin-top:12px;}
.cl-card{border:1px solid var(--cl-line);border-radius:10px;padding:10px;background:var(--cl-surface);}
.cl-card img{width:100%;height:180px;object-fit:contain;background:#111;border-radius:6px;display:block;}
.cl-card-name{font-weight:600;margin:8px 0 2px;word-break:break-all;display:flex;align-items:center;gap:8px;}
.cl-badge{font-size:10px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;padding:1px 7px;border-radius:999px;background:var(--cl-accent-soft);color:var(--cl-accent);}
.cl-card-meta{font-size:11px;opacity:.7;margin-bottom:8px;}
.cl-toolbar{display:flex;gap:6px;flex-wrap:wrap;}
.cl-card.cl-missing{border-style:dashed;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:240px;cursor:pointer;text-align:center;}
.cl-card.cl-missing:hover{border-color:var(--cl-warn);}
.cl-missing-name{font-size:20px;font-weight:700;color:var(--cl-warn-text);margin-bottom:6px;}
`; // estilos del diálogo (usa los colores de ComfyUI cuando existen)

const IDENTITY = [ // campos de la pestaña Identidad: [clave en el JSON, etiqueta, ¿texto largo?]
  ["trigger", "Trigger (LoRA)", false], // trigger word
  ["face", "Rostro", true], // rasgos del rostro
  ["hair_style", "Peinado", true], // peinado
  ["hair_color", "Color de pelo", true], // color de pelo
  ["body_type", "Cuerpo", true], // tono de piel y complexión
  ["expression", "Expresión base", true], // expresión base
  ["negative", "Negativo del personaje", true], // negativo propio
]; // fin de la lista
const OUTFIT_PARTS = [ // partes que puede tener un outfit: [clave, etiqueta]
  ["upper", "Parte superior (upper)"], // prenda de arriba
  ["lower", "Parte inferior (lower)"], // prenda de abajo
  ["text", "Texto libre (text)"], // texto libre
]; // fin de la lista
const KIND_WORD = { outfit: "outfit", accessory: "accesorio" }; // cómo se llama cada tipo en los mensajes
const REQUIRED_REFS = ["face", "body", "uniform"]; // referencias de identidad que el nodo Character Refs busca en cada personaje
const TABS = [["identity", "Identidad"], ["outfits", "Outfits"], ["accessories", "Accesorios"], ["refs", "Referencias"]]; // pestañas del editor

function ensureStyle() { // agrega los estilos a la página una sola vez
  if (document.getElementById(STYLE_ID)) return; // si ya están, no se repite
  const style = document.createElement("style"); // etiqueta <style>
  style.id = STYLE_ID; // se le pone su id
  style.textContent = CSS; // y el contenido de los estilos
  document.head.append(style); // se agrega a la página
}

function el(tag, props = {}, ...children) { // crea un elemento HTML con propiedades y contenido
  const node = document.createElement(tag); // se crea el elemento
  Object.assign(node, props); // se le asignan las propiedades (className, textContent, value...)
  node.append(...children.filter((c) => c !== "" && c != null && c !== false)); // se agregan los hijos (los textos entran como texto seguro, nunca como HTML)
  return node; // se devuelve el elemento
}

function clone(value) { // copia profunda de un dato simple (JSON)
  return JSON.parse(JSON.stringify(value)); // truco estándar: convertir a texto y volver a leer
}

export function openCharacterEditor({ initialName = "", request, onSaved = () => {}, urlFor = (path) => path }) { // abre el editor; request habla con el servidor y urlFor arma las direcciones de las miniaturas
  ensureStyle(); // se aseguran los estilos
  const state = { // estado del editor
    names: [], // personajes disponibles
    name: "", // personaje abierto
    data: null, // copia de trabajo de sus datos
    baseline: "", // texto JSON de lo último guardado (para saber si hay cambios)
    revision: "", // revisión del archivo cuando lo abrimos
    reserved: { outfit: [], accessory: [] }, // nombres que no se pueden usar
    tab: "identity", // pestaña activa
    selOutfit: "", // outfit seleccionado en la lista
    selAccessory: "", // accesorio seleccionado en la lista
    refs: null, // referencias del personaje abierto (null = todavía cargando)
    refsError: "", // error al cargar las referencias (si lo hubo)
    missingRefs: {}, // por personaje, qué referencias de identidad le faltan (según el servidor)
    avatarV: 0, // versión del avatar (cambia cuando se modifican las referencias, para no mostrar una imagen vieja)
  }; // fin del estado
  let closeModal = null; // función para cancelar la ventanita abierta (si hay una)

  const overlay = el("div", { className: "cl-overlay" }); // fondo oscuro que cubre la pantalla
  const dialog = el("div", { className: "cl-dialog" }); // la ventana principal
  const avatar = el("div", { className: "cl-avatar cl-noface" }); // avatar del personaje (su referencia face)
  const picker = el("select", { className: "cl-picker", title: "Personaje" }); // selector de personaje
  const dirtyPill = el("span", { className: "cl-dirty", textContent: "● Sin guardar" }); // aviso de cambios pendientes
  const closeBtn = el("button", { className: "cl-btn cl-ghost cl-sm", textContent: "✕", title: "Cerrar" }); // botón de cerrar
  const newBtn = el("button", { className: "cl-btn cl-ghost cl-sm", textContent: "Nuevo", title: "Crear un personaje nuevo" }); // botón nuevo personaje
  const dupBtn = el("button", { className: "cl-btn cl-ghost cl-sm", textContent: "Duplicar", title: "Duplicar este personaje (sin sus referencias)" }); // botón duplicar personaje
  const trashBtn = el("button", { className: "cl-btn cl-ghost cl-sm cl-danger", textContent: "Eliminar", title: "Mover este personaje a la papelera" }); // botón eliminar personaje
  const tabsBar = el("div", { className: "cl-tabs" }); // barra de pestañas
  const body = el("div", { className: "cl-body" }); // contenido de la pestaña activa
  const status = el("div", { className: "cl-status" }); // mensajes de estado
  const revertBtn = el("button", { className: "cl-btn cl-ghost", textContent: "Descartar cambios" }); // botón descartar
  const saveBtn = el("button", { className: "cl-btn cl-primary cl-save", textContent: "Guardar" }); // botón guardar (la acción principal)
  const backupBtn = el("button", { className: "cl-btn cl-ghost cl-sm", textContent: "Respaldar", title: "Descarga un zip con toda la biblioteca" }); // botón respaldar
  const restoreBtn = el("button", { className: "cl-btn cl-ghost cl-sm", textContent: "Restaurar", title: "Restaura un zip de respaldo" }); // botón restaurar
  const restoreInput = el("input", { type: "file", accept: ".zip,application/zip,application/x-zip-compressed" }); // selector de archivo (oculto)
  restoreInput.style.display = "none"; // no se ve; se abre desde el botón Restaurar
  dialog.append( // se arma la ventana: personaje, creación, edición
    el("div", { className: "cl-header" }, avatar, el("div", { className: "cl-who" }, el("div", { className: "cl-kicker", textContent: "Character Library" }), el("div", { className: "cl-who-row" }, picker, dirtyPill)), el("div", { className: "cl-create" }, newBtn, dupBtn, trashBtn), el("div", { className: "cl-spacer" }), closeBtn), // encabezado en tres niveles
    tabsBar, // pestañas
    body, // contenido
    el("div", { className: "cl-footer" }, backupBtn, restoreBtn, restoreInput, status, revertBtn, saveBtn), // pie con respaldo, estado y botones
  ); // fin de la ventana
  overlay.append(dialog); // la ventana va dentro del fondo
  document.body.append(overlay); // y todo se muestra en la página
  for (const type of ["keydown", "keyup", "keypress"]) { // para los eventos de teclado...
    overlay.addEventListener(type, (event) => event.stopPropagation()); // ...se evita que lleguen a los atajos de ComfyUI (por ejemplo Ctrl+Enter)
  } // fin del bucle

  for (const type of ["dragenter", "dragover", "drop"]) { // para los eventos de arrastrar y soltar...
    overlay.addEventListener(type, (event) => { event.preventDefault(); event.stopPropagation(); }); // ...se evita que lleguen a ComfyUI (soltar una imagen fuera de la zona no debe cambiar tu workflow)
  } // fin del bucle

  function setStatus(text, kind = "") { // muestra un mensaje abajo
    status.className = "cl-status" + (kind ? " cl-" + kind : ""); // color según el tipo (ok o error)
    status.textContent = text; // el texto del mensaje
  }

  function isDirty() { // ¿hay cambios sin guardar?
    return state.data !== null && JSON.stringify(state.data) !== state.baseline; // compara con lo último guardado
  }

  function refreshChrome() { // actualiza el aviso de cambios y los botones según el estado
    dirtyPill.classList.toggle("cl-on", isDirty()); // el aviso "Sin guardar" solo se ve cuando hay cambios
    saveBtn.disabled = !isDirty(); // guardar solo si hay cambios
    revertBtn.disabled = !isDirty(); // descartar solo si hay cambios
    dupBtn.disabled = !state.data; // duplicar solo si hay un personaje abierto
    trashBtn.disabled = !state.data; // eliminar solo si hay un personaje abierto
  }

  function peek(kind) { // devuelve los outfits o accesorios SIN modificar nada (para solo mirar)
    const value = state.data && state.data[kind === "outfit" ? "outfits" : "accessories"]; // el diccionario, si existe
    return value && typeof value === "object" && !Array.isArray(value) ? value : {}; // o uno vacío
  }

  function countOf(kind) { // cuántos outfits o accesorios tiene el personaje abierto
    return Object.keys(peek(kind)).length; // el número de nombres
  }

  function bag(kind) { // devuelve el diccionario de outfits o de accesorios (lo crea si falta)
    const key = kind === "outfit" ? "outfits" : "accessories"; // clave en el JSON
    if (!state.data[key] || typeof state.data[key] !== "object" || Array.isArray(state.data[key])) state.data[key] = {}; // si falta o está mal, se crea vacío
    return state.data[key]; // el diccionario
  }

  function validateName(value, kind, ignore = "") { // revisa un nombre nuevo; devuelve el problema o ""
    const word = KIND_WORD[kind]; // "outfit" o "accesorio"
    if (!value) return "El nombre no puede estar vacío."; // vacío
    if (value.length > 100) return "El nombre es demasiado largo (máximo 100)."; // muy largo
    if (state.reserved[kind].includes(value)) return `"${value}" es un nombre reservado del nodo.`; // reservado
    const clash = Object.keys(bag(kind)).some((k) => k !== ignore && k.toLowerCase() === value.toLowerCase()); // ¿ya existe (sin distinguir mayúsculas)?
    return clash ? `Ya existe un ${word} con ese nombre.` : ""; // mensaje o vacío
  }

  function ask({ title: heading, message = "", input = false, initial = "", okLabel = "Aceptar", validate = null }) { // ventanita de pregunta o confirmación
    return new Promise((resolve) => { // devuelve una promesa con la respuesta
      const field = input ? el("input", { type: "text", value: initial }) : null; // campo de texto (si se pide)
      const error = el("div", { className: "cl-error" }); // lugar para el mensaje de error
      const ok = el("button", { className: "cl-btn cl-primary", textContent: okLabel }); // botón de aceptar
      const cancel = el("button", { className: "cl-btn", textContent: "Cancelar" }); // botón de cancelar
      const box = el("div", { className: "cl-modal" }, el("h3", { textContent: heading }), message ? el("p", { textContent: message }) : "", field, error, el("div", { className: "cl-row" }, cancel, ok)); // la ventanita
      const backdrop = el("div", { className: "cl-modal-backdrop" }, box); // fondo de la ventanita
      const finish = (value) => { closeModal = null; backdrop.remove(); resolve(value); }; // cierra y entrega la respuesta
      const submit = () => { // al aceptar
        if (!field) return finish(true); // confirmación simple: sí
        const value = field.value.trim(); // texto escrito, sin espacios en los bordes
        const problem = validate ? validate(value) : ""; // se valida
        if (problem) { error.textContent = problem; return; } // si hay problema se muestra y no se cierra
        finish(value); // todo bien: se entrega el texto
      }; // fin de submit
      ok.addEventListener("click", submit); // clic en aceptar
      cancel.addEventListener("click", () => finish(null)); // clic en cancelar
      if (field) field.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); submit(); } }); // Enter acepta
      closeModal = () => finish(null); // Escape cancela
      overlay.append(backdrop); // se muestra encima de todo
      (field || ok).focus(); // el foco va al campo o al botón
      if (field) field.select(); // y el texto se deja seleccionado
    }); // fin de la promesa
  }

  function askUnsaved({ message, saveLabel }) { // alerta de cambios sin guardar con tres opciones; devuelve "save", "discard" o null
    return new Promise((resolve) => { // devuelve una promesa con la respuesta
      const saveB = el("button", { className: "cl-btn cl-primary", textContent: saveLabel }); // guardar y continuar
      const discardB = el("button", { className: "cl-btn", textContent: "Descartar y continuar" }); // descartar los cambios
      const cancelB = el("button", { className: "cl-btn cl-ghost", textContent: "Cancelar" }); // quedarse donde estás
      const box = el("div", { className: "cl-modal" }, el("h3", { textContent: "Cambios sin guardar" }), el("p", { textContent: message }), el("div", { className: "cl-row" }, cancelB, discardB, saveB)); // la ventanita
      const backdrop = el("div", { className: "cl-modal-backdrop" }, box); // fondo de la ventanita
      const finish = (value) => { closeModal = null; backdrop.remove(); resolve(value); }; // cierra y entrega la respuesta
      saveB.addEventListener("click", () => finish("save")); // guardar
      discardB.addEventListener("click", () => finish("discard")); // descartar
      cancelB.addEventListener("click", () => finish(null)); // cancelar
      closeModal = () => finish(null); // Escape cancela
      overlay.append(backdrop); // se muestra encima de todo
      saveB.focus(); // el foco va a la opción que evita perder trabajo
    }); // fin de la promesa
  }

  async function proceedAfterUnsaved(message, saveLabel) { // ¿se puede continuar? Si hay cambios, pregunta: guardar, descartar o cancelar
    if (!isDirty()) return true; // sin cambios: adelante
    const choice = await askUnsaved({ message, saveLabel }); // se pregunta qué hacer
    if (choice === "discard") return true; // descartar: se continúa y los cambios se pierden
    if (choice === "save") return (await save()) === true; // guardar: solo se continúa si el guardado salió bien
    return false; // cancelar: no se hace nada
  }

  function textField(label, value, rows, onInput) { // crea una etiqueta + caja de texto
    const input = rows ? el("textarea", { rows }) : el("input", { type: "text" }); // textarea o input
    input.value = typeof value === "string" ? value : ""; // se muestra el valor (si no es texto, vacío)
    input.addEventListener("input", () => { onInput(input.value); refreshChrome(); }); // al escribir se actualiza el estado
    return [el("label", { textContent: label }), input]; // etiqueta y caja
  }

  function renderIdentity() { // pestaña Identidad, agrupada en secciones
    const field = (key) => { // etiqueta y caja de un campo de texto
      const [, label, multi] = IDENTITY.find((f) => f[0] === key); // su etiqueta y si es de varias líneas
      return textField(label, state.data[key], multi ? 3 : 0, (v) => { state.data[key] = v; }); // etiqueta y caja
    }; // fin de field
    const section = (heading, ...rows) => { // una sección con título y rejilla
      const form = el("div", { className: "cl-form" }); // rejilla etiqueta + caja
      for (const row of rows) form.append(...row); // cada fila es [etiqueta, caja]
      return el("div", { className: "cl-section" }, el("h4", { className: "cl-section-title", textContent: heading }), form); // la sección
    }; // fin de section
    const select = el("select"); // selector del outfit por defecto
    select.append(new Option("(ninguno)", "")); // opción vacía
    for (const name of Object.keys(peek("outfit"))) select.append(new Option(name, name)); // una opción por outfit
    select.value = typeof state.data.default_outfit === "string" ? state.data.default_outfit : ""; // valor actual
    select.addEventListener("change", () => { state.data.default_outfit = select.value; refreshChrome(); }); // al cambiar se actualiza
    body.append( // las tres secciones
      section("Identidad base", field("trigger"), [el("label", { textContent: "Outfit por defecto" }), select]), // trigger y outfit por defecto
      section("Apariencia", field("face"), field("hair_style"), field("hair_color"), field("body_type")), // rostro, pelo y cuerpo
      section("Expresión y negativo", field("expression"), field("negative")), // expresión y negativo
    ); // fin de las secciones
  }

  function renderEntriesTab(kind) { // pestaña de outfits o de accesorios: lista a la izquierda y editor grande a la derecha
    const isOutfit = kind === "outfit"; // ¿outfits o accesorios?
    const selKey = isOutfit ? "selOutfit" : "selAccessory"; // dónde se guarda la selección
    const entries = peek(kind); // el diccionario (sin modificarlo)
    const names = Object.keys(entries); // sus nombres, en orden
    if (!names.includes(state[selKey])) state[selKey] = names[0] || ""; // si la selección ya no existe, se elige la primera
    const selected = state[selKey]; // el elemento seleccionado
    const plural = isOutfit ? "Outfits" : "Accesorios"; // título de la lista
    const choose = (name) => { state[selKey] = name; renderBody(); }; // seleccionar y redibujar (la lista conserva su posición)
    const list = el("div", { className: "cl-list", tabIndex: 0 }); // la lista de nombres
    for (const name of names) { // un renglón por nombre
      const item = el("div", { className: "cl-item" + (name === selected ? " cl-selected" : ""), textContent: name, title: name }); // el renglón
      item.addEventListener("click", () => choose(name)); // clic: seleccionar
      list.append(item); // se agrega a la lista
    } // fin del bucle
    if (!names.length) list.append(el("div", { className: "cl-empty", textContent: "Todavía no hay ninguno." })); // mensaje si está vacía
    list.addEventListener("keydown", (event) => { // flechas arriba y abajo para moverse por la lista
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return; // solo esas dos teclas
      event.preventDefault(); // la lista no se desplaza sola
      const at = names.indexOf(state[selKey]); // posición actual
      const next = names[Math.min(names.length - 1, Math.max(0, at + (event.key === "ArrowDown" ? 1 : -1)))]; // el vecino
      if (next === undefined || next === state[selKey]) return; // si no hay a dónde ir, nada
      choose(next); // se selecciona
      const again = body.querySelector(".cl-list"); // la lista nueva (se redibujó)
      if (again) again.focus(); // se le devuelve el foco para seguir con las flechas
    }); // fin del teclado
    const addBtn = el("button", { className: "cl-btn cl-sm", textContent: "Agregar" }); // botón agregar
    addBtn.addEventListener("click", () => addEntry(kind)); // clic: agregar
    const side = el("div", { className: "cl-side" }, el("div", { className: "cl-side-head" }, el("h3", { textContent: plural }), addBtn)); // columna izquierda
    if (names.length > 8) { // con muchos elementos aparece un filtro
      const filter = el("input", { type: "text", className: "cl-filter", placeholder: `Filtrar ${plural.toLowerCase()}…` }); // caja de filtro
      filter.addEventListener("input", () => { // al escribir...
        const q = filter.value.trim().toLowerCase(); // lo que se busca
        for (const item of list.children) item.hidden = Boolean(q) && !item.textContent.toLowerCase().includes(q); // se ocultan los que no coinciden
      }); // fin del filtro
      side.append(filter); // se agrega
    } // fin del if
    side.append(list); // la lista va debajo
    const detail = el("div", { className: "cl-detail" }); // columna derecha
    if (!selected) { // si no hay nada seleccionado...
      detail.append(el("div", { className: "cl-empty", textContent: `Este personaje todavía no tiene ${isOutfit ? "outfits" : "accesorios"}. Usa "Agregar" para crear el primero.` })); // ...se explica
    } else { // si hay un elemento seleccionado
      const act = (text, handler, extra = "") => { const b = el("button", { className: "cl-btn cl-sm" + extra, textContent: text }); b.addEventListener("click", handler); return b; }; // botón discreto de acción
      detail.append(el("div", { className: "cl-detail-head" }, // fila del título con sus acciones
        el("div", { className: "cl-detail-title", textContent: selected, title: selected }), // nombre del elemento (grande)
        act("Duplicar", () => duplicateEntry(kind)), // duplicar
        act("Renombrar", () => renameEntry(kind)), // renombrar
        act("Copiar a todos", () => copyToAll(kind)), // copiar a los demás personajes
        act("Eliminar", () => deleteEntry(kind), " cl-danger"), // eliminar (en tono de advertencia)
      )); // fin de la fila
      const current = entries[selected]; // el contenido guardado
      if (isOutfit) { // outfit: tres partes
        const asText = typeof current === "string" ? current : ""; // si el outfit está guardado como texto simple...
        const view = current && typeof current === "object" ? current : { text: asText }; // ...se muestra como texto libre
        for (const [part, label] of OUTFIT_PARTS) { // para cada parte...
          const [lab, input] = textField(label, view[part], 4, (v) => { // ...etiqueta y caja
            const real = bag(kind); // el diccionario real
            if (!real[selected] || typeof real[selected] !== "object") real[selected] = { text: asText }; // en la primera edición se convierte a objeto
            if (v === "") delete real[selected][part]; else real[selected][part] = v; // vacío = se quita la clave
          }); // fin de textField
          detail.append(el("div", { className: "cl-field" }, lab, input)); // se agrega al editor
        } // fin del bucle
      } else { // accesorio: un solo texto
        const text = current && typeof current === "object" ? current.text : current; // su texto
        const [lab, input] = textField("Texto", text, 4, (v) => { // etiqueta y caja
          const real = bag(kind); // el diccionario real
          if (real[selected] && typeof real[selected] === "object") real[selected].text = v; else real[selected] = v; // se guarda según el formato
        }); // fin de textField
        detail.append(el("div", { className: "cl-field" }, lab, input)); // se agrega al editor
      } // fin del if
    } // fin del if
    return el("div", { className: "cl-md cl-panel" }, side, detail); // el conjunto
  }

  async function addEntry(kind) { // agregar un outfit o accesorio
    const name = await ask({ title: `Nuevo ${KIND_WORD[kind]}`, input: true, okLabel: "Agregar", validate: (v) => validateName(v, kind) }); // se pide el nombre
    if (!name) return; // si se canceló, nada
    bag(kind)[name] = kind === "outfit" ? {} : ""; // se crea vacío
    state[kind === "outfit" ? "selOutfit" : "selAccessory"] = name; // y se selecciona
    renderBody(); // se redibuja
  }

  async function duplicateEntry(kind) { // duplicar el seleccionado
    const selKey = kind === "outfit" ? "selOutfit" : "selAccessory"; // dónde está la selección
    const source = state[selKey]; // el nombre original
    let suggestion = source + " copia"; // nombre sugerido
    for (let n = 2; Object.keys(bag(kind)).some((k) => k.toLowerCase() === suggestion.toLowerCase()); n += 1) suggestion = `${source} copia ${n}`; // si ya existe, se numera
    const name = await ask({ title: `Duplicar ${KIND_WORD[kind]}`, input: true, initial: suggestion, okLabel: "Duplicar", validate: (v) => validateName(v, kind) }); // se pide el nombre
    if (!name) return; // si se canceló, nada
    bag(kind)[name] = clone(bag(kind)[source]); // se copia el contenido
    state[selKey] = name; // se selecciona la copia
    renderBody(); // se redibuja
  }

  async function renameEntry(kind) { // renombrar el seleccionado
    const selKey = kind === "outfit" ? "selOutfit" : "selAccessory"; // dónde está la selección
    const oldName = state[selKey]; // nombre actual
    const name = await ask({ title: `Renombrar ${KIND_WORD[kind]}`, input: true, initial: oldName, okLabel: "Renombrar", validate: (v) => validateName(v, kind, oldName) }); // se pide el nombre nuevo
    if (!name || name === oldName) return; // si se canceló o no cambió, nada
    const rebuilt = {}; // diccionario nuevo en el mismo orden
    for (const [k, v] of Object.entries(bag(kind))) rebuilt[k === oldName ? name : k] = v; // se copia cambiando solo el nombre
    state.data[kind === "outfit" ? "outfits" : "accessories"] = rebuilt; // se reemplaza
    if (kind === "outfit" && state.data.default_outfit === oldName) state.data.default_outfit = name; // si era el outfit por defecto, se actualiza
    state[selKey] = name; // se selecciona con el nombre nuevo
    renderBody(); // se redibuja
  }

  async function deleteEntry(kind) { // eliminar el seleccionado
    const selKey = kind === "outfit" ? "selOutfit" : "selAccessory"; // dónde está la selección
    const name = state[selKey]; // el que se va a eliminar
    const extra = kind === "outfit" && state.data.default_outfit === name ? " Era el outfit por defecto: quedará sin outfit por defecto." : ""; // aviso extra
    const yes = await ask({ title: `Eliminar ${KIND_WORD[kind]}`, message: `¿Eliminar "${name}"?${extra} Se aplica al guardar.`, okLabel: "Eliminar" }); // se confirma
    if (!yes) return; // si se canceló, nada
    delete bag(kind)[name]; // se elimina
    if (kind === "outfit" && state.data.default_outfit === name) state.data.default_outfit = ""; // se limpia el default si hacía falta
    renderBody(); // se redibuja
  }

  const enc = encodeURIComponent; // atajo para codificar textos dentro de direcciones web

  function errorText(res) { // saca el mensaje de error de una respuesta del servidor
    return (res.json && res.json.error) || `Error ${res.status}`; // el mensaje claro, o el código si no hay
  }

  async function refreshNames() { // vuelve a pedir la lista de personajes
    const res = await call("GET", "/gmorks/character_library/characters"); // se pide al servidor
    if (res.status === 200) { state.names = res.json.characters || []; state.reserved = res.json.reserved || state.reserved; state.missingRefs = res.json.missing_refs || {}; } // se guarda
    renderPicker(); // se actualiza el selector
  }

  function validateCharacterName(value) { // revisa el nombre de un personaje nuevo; devuelve el problema o ""
    if (!value) return "El nombre no puede estar vacío."; // vacío
    if (value.length > 100) return "El nombre es demasiado largo (máximo 100)."; // muy largo
    if (!/^[\p{L}\p{N}_ -]+$/u.test(value)) return "Solo letras, números, espacios, _ y -."; // caracteres permitidos
    if (value.startsWith("_")) return "No puede empezar con _."; // reservado para la papelera
    if (/^(con|prn|aux|nul|com[1-9]|lpt[1-9])$/i.test(value)) return "Ese nombre está reservado por Windows."; // nombres que Windows no permite
    if (state.names.some((n) => n.toLowerCase() === value.toLowerCase())) return "Ya existe un personaje con ese nombre."; // repetido
    return ""; // todo bien
  }

  async function newCharacter(source) { // crea un personaje vacío o duplica el actual
    if (!(await proceedAfterUnsaved(source ? "Hay cambios sin guardar en este personaje. ¿Qué quieres hacer antes de duplicarlo?" : "Hay cambios sin guardar en este personaje. ¿Qué quieres hacer antes de crear otro?", "Guardar y continuar"))) return; // si hay cambios, se pregunta: guardar, descartar o cancelar
    const name = await ask({ // se pide el nombre
      title: source ? "Duplicar personaje" : "Nuevo personaje", // título según el caso
      message: source ? `Se copian los datos de "${source}" (outfits, accesorios, texto), sin sus imágenes de referencia.` : "", // aclaración al duplicar
      input: true, initial: source ? `${source} copia` : "", okLabel: source ? "Duplicar" : "Crear", validate: validateCharacterName, // campo, valor inicial y validación
    }); // fin de la pregunta
    if (!name) return; // si se canceló, nada
    setStatus("Creando…"); // aviso
    const res = await call("POST", "/gmorks/character_library/character/create", { name, source }); // se pide al servidor
    if (res.status !== 200) { setStatus(errorText(res), "error"); return; } // si falló, se muestra el motivo
    await refreshNames(); // se actualiza la lista
    await load(res.json.name); // se abre el personaje nuevo
    setStatus(`Personaje "${name}" creado ✓`, "ok"); // aviso de éxito
    onSaved(name); // se refrescan los dropdowns de los nodos
  }

  async function trashCharacter() { // manda el personaje abierto a la papelera
    if (!state.data) return; // nada que eliminar
    const name = state.name; // el personaje
    const yes = await ask({ // se confirma
      title: "Eliminar personaje", // título
      message: `¿Eliminar a "${name}"? La carpeta completa (datos y referencias) se mueve a "_trash" dentro de la biblioteca; puedes recuperarla a mano.${isDirty() ? " Los cambios sin guardar se perderán." : ""}`, // explicación
      okLabel: "Eliminar", // texto del botón
    }); // fin de la pregunta
    if (!yes) return; // si se canceló, nada
    setStatus("Moviendo a la papelera…"); // aviso
    const res = await call("POST", "/gmorks/character_library/character/trash", { name }); // se pide al servidor
    if (res.status !== 200) { setStatus(errorText(res), "error"); return; } // si falló, se muestra el motivo
    await refreshNames(); // se actualiza la lista
    state.data = null; state.baseline = ""; state.name = ""; // ya no hay personaje abierto
    if (state.names.length) await load(state.names[0]); else { renderTabs(); renderBody(); } // se abre el primero, o se muestra el estado vacío
    setStatus(`"${name}" se movió a la papelera ✓`, "ok"); // aviso de éxito
    onSaved(name); // se refrescan los dropdowns de los nodos
  }

  async function copyToAll(kind) { // copia el outfit o accesorio seleccionado a los demás personajes
    const selKey = kind === "outfit" ? "selOutfit" : "selAccessory"; // dónde está la selección
    const name = state[selKey]; // el seleccionado
    if (!name) return; // nada seleccionado
    const yes = await ask({ // se confirma
      title: `Copiar ${KIND_WORD[kind]} a todos`, // título
      message: `Se agregará "${name}" (con el texto que ves ahora, aunque no lo hayas guardado) a los demás personajes que no tengan uno con ese nombre. No se sobrescribe nada.`, // explicación
      okLabel: "Copiar", // texto del botón
    }); // fin de la pregunta
    if (!yes) return; // si se canceló, nada
    setStatus("Copiando…"); // aviso
    const res = await call("POST", "/gmorks/character_library/entries/add_all", { kind, name, entry: clone(bag(kind)[name]), source: state.name }); // se pide al servidor
    if (res.status !== 200) { setStatus(errorText(res), "error"); return; } // si falló, se muestra el motivo
    const { added, skipped, failed } = res.json; // resultado por personaje
    const parts = [`Copiado a ${added.length} personaje(s)`]; // resumen
    if (skipped.length) parts.push(`${skipped.length} ya lo tenían`); // los que ya lo tenían
    if (failed.length) parts.push(`${failed.length} con error (${failed.map((f) => f.name).join(", ")})`); // los que fallaron
    setStatus(parts.join("; ") + ".", failed.length ? "error" : "ok"); // se muestra el resumen
    onSaved(state.name); // se refrescan los dropdowns de los nodos
  }

  function validateRefName(value) { // revisa el nombre de una referencia; devuelve el problema o ""
    if (!value) return "El nombre no puede estar vacío."; // vacío
    if (value.length > 100) return "El nombre es demasiado largo (máximo 100)."; // muy largo
    if (!/^[\p{L}\p{N}_ -]+$/u.test(value)) return "Solo letras, números, espacios, _ y -."; // caracteres permitidos
    if (value.startsWith("_")) return "No puede empezar con _."; // reservado
    return ""; // todo bien
  }

  async function loadRefs() { // pide al servidor las referencias del personaje abierto
    const forName = state.name; // para el que se pide
    state.refs = null; state.refsError = ""; renderBody(); // se muestra "Cargando…"
    if (!forName) return; // sin personaje, nada que pedir
    const res = await call("GET", `/gmorks/character_library/refs?name=${enc(forName)}`); // se pide
    if (forName !== state.name) return; // si mientras tanto cambiaste de personaje, se ignora esta respuesta
    if (res.status === 200) state.refs = res.json.refs; // se guardan
    else { state.refs = []; state.refsError = errorText(res); } // o se muestra el error
    if (state.tab === "refs") renderBody(); // se redibuja si sigues en la pestaña
  }

  async function sendRef(file, ref, overwrite) { // sube un archivo como referencia
    return call("POST", `/gmorks/character_library/ref?name=${enc(state.name)}&ref=${enc(ref)}${overwrite ? "&overwrite=1" : ""}`, file); // el cuerpo es la imagen tal cual
  }

  async function afterRefsChange() { // tras subir, renombrar o eliminar una referencia
    state.avatarV = Date.now(); // el avatar puede haber cambiado: se pide de nuevo
    await loadRefs(); // se recarga la lista
    await refreshNames(); // se actualizan las advertencias de referencias faltantes (y el avatar)
    onSaved(state.name); // se refrescan los dropdowns de los nodos
  }

  async function uploadFiles(files, presetName = "") { // sube varias imágenes (pidiendo un nombre para cada una, salvo que ya venga uno)
    for (const file of files) { // para cada archivo...
      if (!file.type.startsWith("image/")) { setStatus(`"${file.name}" no es una imagen.`, "error"); continue; } // si no es imagen, se avisa
      const suggestion = file.name.replace(/\.[^.]+$/, "").replace(/[^\p{L}\p{N}_ -]+/gu, "_").replace(/^_+/, ""); // nombre sugerido a partir del archivo
      const ref = presetName || await ask({ // el nombre viene dado (tarjeta de referencia faltante) o se pide
        title: "Nombre de la referencia", // título
        message: `Archivo: ${file.name}. Usa el mismo nombre en todos los personajes (por ejemplo face, body, uniform).`, // ayuda
        input: true, initial: suggestion, okLabel: "Subir", validate: validateRefName, // campo, valor inicial y validación
      }); // fin de la pregunta
      if (!ref) continue; // si se canceló, se sigue con el siguiente
      setStatus(`Subiendo "${ref}"…`); // aviso
      let res = await sendRef(file, ref, false); // primer intento: sin reemplazar nada
      if (res.status === 409) { // si ya existe una con ese nombre...
        const yes = await ask({ title: "Reemplazar referencia", message: `Ya existe "${res.json.exists}". ¿Reemplazarla? La anterior se guarda en refs/_old.`, okLabel: "Reemplazar" }); // ...se confirma
        if (!yes) { setStatus(""); continue; } // si no, se sigue con el siguiente
        res = await sendRef(file, ref, true); // segundo intento: reemplazando
      } // fin del if
      if (res.status !== 200) { setStatus(errorText(res), "error"); continue; } // si falló, se muestra el motivo
      setStatus(`Referencia "${ref}" subida ✓`, "ok"); // aviso de éxito
    } // fin del bucle
    await afterRefsChange(); // se actualiza todo
  }

  function pickFileFor(stem) { // abre el selector de archivos para subir una referencia con un nombre ya decidido
    const input = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp" }); // selector (no se muestra)
    input.style.display = "none"; // oculto
    overlay.append(input); // se adjunta a la ventana: algunos navegadores no abren el selector de un elemento suelto (se quita solo al cerrar el editor)
    input.addEventListener("change", () => { const chosen = input.files[0]; input.remove(); if (chosen) uploadFiles([chosen], stem); }); // al elegir, se sube con ese nombre
    input.click(); // se abre el selector
  }

  async function renameRef(ref) { // renombra una referencia
    const name = await ask({ title: "Renombrar referencia", input: true, initial: ref, okLabel: "Renombrar", validate: validateRefName }); // se pide el nombre nuevo
    if (!name || name === ref) return; // si se canceló o no cambió, nada
    const res = await call("POST", "/gmorks/character_library/ref/rename", { name: state.name, ref, new_ref: name }); // se pide al servidor
    if (res.status !== 200) { setStatus(errorText(res), "error"); return; } // si falló, se muestra el motivo
    setStatus(`Referencia renombrada a "${name}" ✓`, "ok"); // aviso de éxito
    await afterRefsChange(); // se actualiza todo
  }

  async function deleteRef(ref) { // elimina (archiva) una referencia
    const yes = await ask({ title: "Eliminar referencia", message: `¿Eliminar "${ref}"? El archivo se mueve a refs/_old, no se borra del disco.`, okLabel: "Eliminar" }); // se confirma
    if (!yes) return; // si se canceló, nada
    const res = await call("POST", "/gmorks/character_library/ref/delete", { name: state.name, ref }); // se pide al servidor
    if (res.status !== 200) { setStatus(errorText(res), "error"); return; } // si falló, se muestra el motivo
    setStatus(`Referencia "${ref}" archivada en refs/_old ✓`, "ok"); // aviso de éxito
    await afterRefsChange(); // se actualiza todo
  }

  function lackingNow() { // referencias de identidad (face, body, uniform) que le faltan al personaje abierto
    if (state.refs) { const have = state.refs.map((r) => r.name.toLowerCase()); return REQUIRED_REFS.filter((r) => !have.includes(r)); } // con la lista cargada, se calcula en vivo
    return state.name ? (state.missingRefs[state.name] || []) : []; // si no, lo que dijo el servidor
  }

  function renderRefs() { // pestaña Referencias
    body.append(el("p", { className: "cl-empty", textContent: "Las referencias se aplican al instante (no usan Guardar). Usa los mismos nombres en todos los personajes, por ejemplo face, body y uniform." })); // nota
    const input = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", multiple: true }); // selector de archivos (oculto)
    input.style.display = "none"; // no se ve; se abre desde la zona de arrastre
    const zone = el("div", { className: "cl-drop", textContent: "Arrastra imágenes aquí o haz clic para elegirlas (png, jpg, webp)" }); // zona de arrastre
    zone.addEventListener("click", () => input.click()); // clic: abre el selector de archivos
    zone.addEventListener("dragover", (e) => { e.preventDefault(); e.stopPropagation(); zone.classList.add("cl-over"); }); // al pasar con archivos encima se resalta
    zone.addEventListener("dragleave", () => zone.classList.remove("cl-over")); // al salir se quita el resalte
    zone.addEventListener("drop", (e) => { e.preventDefault(); e.stopPropagation(); zone.classList.remove("cl-over"); uploadFiles([...e.dataTransfer.files]); }); // al soltar se suben
    input.addEventListener("change", () => { const chosen = [...input.files]; input.value = ""; uploadFiles(chosen); }); // al elegir archivos se suben
    body.append(zone, input); // se muestran
    if (state.refs === null) { body.append(el("div", { className: "cl-empty", textContent: "Cargando…" })); return; } // todavía cargando
    if (state.refsError) body.append(el("div", { className: "cl-error", textContent: state.refsError })); // error al cargar
    const lacking = lackingNow(); // las de identidad que le faltan
    body.append(lacking.length ? el("div", { className: "cl-warn", textContent: `⚠ A ${state.name} le faltan para el nodo Character Refs: ${lacking.join(", ")}.` }) : el("div", { className: "cl-good", textContent: `✓ ${state.name} tiene ${REQUIRED_REFS.join(", ")}.` })); // aviso del personaje abierto
    const others = Object.entries(state.missingRefs).filter(([n]) => n !== state.name).map(([n, m]) => `${n} (${m.join(", ")})`); // otros personajes con huecos
    if (others.length) body.append(el("div", { className: "cl-warn", textContent: `⚠ Otros personajes con huecos: ${others.join("; ")}.` })); // resumen de los demás
    const have = new Map(state.refs.map((r) => [r.name.toLowerCase(), r])); // referencias existentes por nombre
    const ordered = [...REQUIRED_REFS.map((r) => have.get(r) || { missing: r }), ...state.refs.filter((r) => !REQUIRED_REFS.includes(r.name.toLowerCase()))]; // primero las tres de identidad (o su hueco) y luego las demás
    const grid = el("div", { className: "cl-grid" }); // rejilla de tarjetas
    for (const item of ordered) { // una tarjeta por referencia
      if (item.missing) { // una de identidad que falta: tarjeta para subirla con un clic
        const hole = el("div", { className: "cl-card cl-missing", title: `Subir la referencia ${item.missing}` }, el("div", { className: "cl-missing-name", textContent: item.missing }), el("div", { className: "cl-card-meta", textContent: "Falta · haz clic para subirla" })); // la tarjeta vacía
        hole.addEventListener("click", () => pickFileFor(item.missing)); // clic: elegir la imagen (el nombre ya está decidido)
        grid.append(hole); // se agrega
        continue; // siguiente
      } // fin del if
      const meta = [item.width && item.height ? `${item.width}×${item.height}` : "", `${Math.max(1, Math.round(item.size / 1024))} KB`].filter(Boolean).join(" · "); // dimensiones y peso
      const img = el("img", { src: urlFor(`/gmorks/character_library/ref_thumb?name=${enc(state.name)}&ref=${enc(item.name)}&v=${item.mtime}`), alt: item.name }); // miniatura
      const rename = el("button", { className: "cl-btn cl-sm", textContent: "Renombrar" }); // botón renombrar
      const del = el("button", { className: "cl-btn cl-sm cl-danger", textContent: "Eliminar" }); // botón eliminar
      rename.addEventListener("click", () => renameRef(item.name)); // clic: renombrar
      del.addEventListener("click", () => deleteRef(item.name)); // clic: eliminar
      const required = REQUIRED_REFS.includes(item.name.toLowerCase()); // ¿es una de identidad?
      grid.append(el("div", { className: "cl-card" }, img, el("div", { className: "cl-card-name" }, item.name, required ? el("span", { className: "cl-badge", textContent: "requerida" }) : ""), el("div", { className: "cl-card-meta", textContent: meta }), el("div", { className: "cl-toolbar" }, rename, del))); // la tarjeta
    } // fin del bucle
    body.append(grid); // se muestra la rejilla
  }

  function askRestore(preview) { // ventana de vista previa de la restauración; devuelve "add", "replace" o null
    return new Promise((resolve) => { // devuelve una promesa con la respuesta
      const existing = preview.characters.filter((c) => c.exists).length; // cuántos ya existen
      const when = preview.manifest && preview.manifest.created ? `Respaldo del ${preview.manifest.created.replace("T", " ")}.` : "Este zip no trae manifiesto (armado a mano)."; // de cuándo es
      const list = el("div", { className: "cl-list" }); // lista de personajes del zip
      for (const c of preview.characters) { // una fila por personaje
        list.append(el("div", { className: "cl-item", textContent: `${c.name} — ${c.exists ? "ya existe" : "nuevo"} (${c.refs} imagen${c.refs === 1 ? "" : "es"})`, title: c.name })); // la fila
      } // fin del bucle
      const addRadio = el("input", { type: "radio", name: "cl-restore-mode", value: "add", checked: true }); // modo: solo agregar
      const replaceRadio = el("input", { type: "radio", name: "cl-restore-mode", value: "replace", disabled: existing === 0 }); // modo: reemplazar (solo si algo existe)
      const addLabel = el("label", { className: "cl-radio" }, addRadio, ` Solo agregar los que no existen${existing ? ` (se saltan ${existing})` : ""}`); // etiqueta del primer modo
      const replaceLabel = el("label", { className: "cl-radio" }, replaceRadio, " Reemplazar los que ya existen (la carpeta actual va a _trash con fecha)"); // etiqueta del segundo modo
      const notice = existing ? el("p", { textContent: "⚠️ No todo lo del zip se restaura: en modo agregar, los personajes que ya existen se saltan completos (imágenes incluidas). Revisa el zip antes de eliminarlo." }) : ""; // aviso (solo si algo ya existe)
      const ok = el("button", { className: "cl-btn cl-primary", textContent: "Restaurar" }); // botón restaurar
      const cancel = el("button", { className: "cl-btn", textContent: "Cancelar" }); // botón cancelar
      const box = el("div", { className: "cl-modal" }, el("h3", { textContent: "Restaurar respaldo" }), el("p", { textContent: `${when} Trae ${preview.characters.length} personaje(s):` }), list, addLabel, existing ? replaceLabel : "", notice, el("div", { className: "cl-row" }, cancel, ok)); // la ventanita
      const backdrop = el("div", { className: "cl-modal-backdrop" }, box); // fondo de la ventanita
      const finish = (value) => { closeModal = null; backdrop.remove(); resolve(value); }; // cierra y entrega la respuesta
      ok.addEventListener("click", () => finish(replaceRadio.checked ? "replace" : "add")); // aceptar: el modo elegido
      cancel.addEventListener("click", () => finish(null)); // cancelar
      closeModal = () => finish(null); // Escape cancela
      overlay.append(backdrop); // se muestra encima de todo
      ok.focus(); // el foco va al botón
    }); // fin de la promesa
  }

  function downloadBackup() { // descarga el respaldo como cualquier archivo (el navegador decide dónde guardarlo)
    const link = el("a", { href: urlFor("/gmorks/character_library/backup"), download: "" }); // enlace de descarga
    document.body.append(link); // debe estar en la página para que funcione en todos los navegadores
    link.click(); // se hace clic
    link.remove(); // se quita
    setStatus("Descargando el respaldo… revisa la carpeta de descargas de tu navegador.", "ok"); // aviso
  }

  async function restoreFlow(file) { // restaura un zip: vista previa, confirmación y aplicación
    if (!(await proceedAfterUnsaved("Hay cambios sin guardar en este personaje. ¿Qué quieres hacer antes de restaurar?", "Guardar y continuar"))) return; // si hay cambios, se pregunta: guardar, descartar o cancelar
    setStatus("Revisando el respaldo…"); // aviso
    const preview = await call("POST", "/gmorks/character_library/backup/restore?mode=preview", file); // se sube el zip para validarlo (no escribe nada)
    if (preview.status !== 200) { setStatus(errorText(preview), "error"); return; } // si no es válido, se muestra el motivo
    setStatus(""); // se limpia el aviso
    const mode = await askRestore(preview.json); // se muestra la vista previa y se elige el modo
    if (!mode) return; // si se canceló, nada
    setStatus("Restaurando…"); // aviso
    const res = await call("POST", `/gmorks/character_library/backup/restore?mode=${mode}`, file); // se sube otra vez y ahora sí se restaura
    if (res.status !== 200) { setStatus(errorText(res), "error"); return; } // si falló, se muestra el motivo
    const { restored, skipped, trashed, failed } = res.json; // resultado por personaje
    await refreshNames(); // se actualiza la lista de personajes
    if (state.name && !state.names.includes(state.name)) { state.data = null; state.name = ""; } // si el abierto ya no existe, se suelta
    if (state.names.length && (!state.data || restored.includes(state.name))) await load(state.names.includes(state.name) ? state.name : state.names[0]); // se recarga el abierto (o el primero)
    const parts = [`Restaurados: ${restored.length}`]; // resumen
    if (skipped.length) parts.push(`saltados (ya existían): ${skipped.length}`); // los que se saltaron
    if (trashed.length) parts.push(`reemplazados: ${trashed.length} (los anteriores están en _trash)`); // los reemplazados
    if (failed.length) parts.push(`con error: ${failed.map((f) => `${f.name} (${f.error})`).join("; ")}`); // los que fallaron
    setStatus(parts.join(" · ") + ".", failed.length ? "error" : "ok"); // se muestra el resumen
    onSaved(state.name); // se refrescan los dropdowns de los nodos
  }

  function renderTabs() { // barra de pestañas (con conteos y una advertencia si faltan referencias)
    tabsBar.replaceChildren(); // se vacía
    const counts = { outfits: state.data ? countOf("outfit") : null, accessories: state.data ? countOf("accessory") : null, refs: state.refs ? state.refs.length : null }; // conteos por pestaña
    for (const [id, label] of TABS) { // las pestañas disponibles
      const tab = el("button", { className: "cl-tab" + (state.tab === id ? " cl-active" : "") }, label); // el botón
      if (counts[id] !== null && counts[id] !== undefined) tab.append(el("span", { className: "cl-count", textContent: String(counts[id]) })); // el conteo
      if (id === "refs" && state.name && lackingNow().length) tab.append(el("span", { className: "cl-warnmark", textContent: "⚠", title: "Faltan referencias de identidad" })); // la advertencia
      tab.addEventListener("click", () => { state.tab = id; renderTabs(); if (id === "refs") loadRefs(); else renderBody(); }); // clic: cambiar de pestaña (las referencias se piden al servidor)
      tabsBar.append(tab); // se agrega
    } // fin del bucle
  }

  function renderBody() { // contenido de la pestaña activa
    const previous = body.querySelector(".cl-list"); // la lista que había (si había)
    const previousTop = previous ? previous.scrollTop : 0; // en qué posición estaba
    const previousTab = body.dataset.tab; // en qué pestaña estaba
    body.replaceChildren(); // se vacía
    body.dataset.tab = state.tab; // se anota la pestaña actual
    renderTabs(); // los conteos pueden haber cambiado
    if (!state.data) { body.append(el("div", { className: "cl-empty", textContent: state.names.length ? "No se pudo cargar el personaje." : "No hay personajes en la biblioteca." })); refreshChrome(); return; } // sin datos: mensaje
    if (state.tab === "identity") renderIdentity(); // pestaña Identidad
    else if (state.tab === "refs") renderRefs(); // pestaña Referencias
    else body.append(renderEntriesTab(state.tab === "outfits" ? "outfit" : "accessory")); // pestañas de Outfits y de Accesorios
    const list = body.querySelector(".cl-list"); // la lista nueva (si esta pestaña tiene)
    if (list) { // si hay lista...
      if (previousTab === state.tab) list.scrollTop = previousTop; // ...conserva la posición que tenía
      const chosen = list.querySelector(".cl-selected"); // el elemento seleccionado
      if (chosen) chosen.scrollIntoView({ block: "nearest" }); // y se asegura de que se vea
    } // fin del if
    refreshChrome(); // se actualiza el aviso y los botones
  }

  function renderAvatar() { // avatar del personaje abierto: su referencia face (o su inicial si no tiene)
    const initial = (state.name || "?").trim().charAt(0).toUpperCase() || "?"; // inicial del nombre
    const hasFace = Boolean(state.name) && !(state.missingRefs[state.name] || []).includes("face"); // ¿tiene face?
    avatar.classList.toggle("cl-noface", !hasFace); // sin face: cuadro punteado
    avatar.title = hasFace ? `Referencia face de ${state.name}` : `${state.name || "Sin personaje"}: no tiene referencia face`; // ayuda al pasar el cursor
    if (!hasFace) { avatar.dataset.src = ""; avatar.replaceChildren(initial); return; } // sin face: se muestra la inicial
    const src = urlFor(`/gmorks/character_library/ref_thumb?name=${enc(state.name)}&ref=face&v=${state.avatarV}`); // dirección de la miniatura
    if (avatar.dataset.src === src) return; // si ya se está mostrando esa, no se vuelve a pedir
    avatar.dataset.src = src; // se anota
    const img = el("img", { alt: state.name, src }); // la imagen
    img.addEventListener("error", () => { avatar.dataset.src = ""; avatar.classList.add("cl-noface"); avatar.replaceChildren(initial); }); // si no carga, se muestra la inicial
    avatar.replaceChildren(img); // se muestra
  }

  function renderPicker() { // selector de personaje y avatar
    picker.replaceChildren(...state.names.map((n) => { // una opción por personaje
      const lacking = state.missingRefs[n]; // referencias que le faltan (si hay)
      const option = new Option(lacking ? `${n} ⚠` : n, n); // con una advertencia si tiene huecos
      if (lacking) option.title = `Faltan: ${lacking.join(", ")}`; // y el detalle al pasar el cursor
      return option; // la opción
    })); // fin de la lista
    if (state.name) picker.value = state.name; // se marca el actual
    renderAvatar(); // el avatar sigue al personaje
  }

  async function call(method, path, payload) { // llama al servidor; nunca lanza error
    try { // se intenta
      return await request(method, path, payload); // respuesta {status, json}
    } catch (err) { // si falla la conexión...
      return { status: 0, json: { error: "No pude contactar al servidor de ComfyUI." } }; // ...se devuelve un error claro
    } // fin del try
  }

  async function load(name) { // carga un personaje desde el servidor
    setStatus("Cargando…"); // aviso
    const res = await call("GET", `/gmorks/character_library/character?name=${encodeURIComponent(name)}`); // se pide
    if (res.status !== 200) { // si falló...
      state.name = name; state.data = null; state.baseline = ""; // ...no hay datos
      renderPicker(); renderTabs(); renderBody(); // ...se redibuja
      setStatus((res.json && res.json.error) || `Error ${res.status}`, "error"); // ...y se muestra el motivo
      return; // fin
    } // fin del if
    state.name = res.json.name; // personaje abierto
    state.data = clone(res.json.data); // copia de trabajo
    state.baseline = JSON.stringify(state.data); // referencia para detectar cambios
    state.revision = res.json.revision; // revisión del archivo
    state.reserved = res.json.reserved || state.reserved; // nombres reservados
    state.selOutfit = ""; state.selAccessory = ""; // se reinicia la selección
    state.refs = null; // las referencias del personaje anterior ya no sirven
    renderPicker(); renderTabs(); renderBody(); // se redibuja todo
    setStatus(""); // sin mensaje
    if (state.tab === "refs") await loadRefs(); // si estás en la pestaña Referencias, se cargan las del personaje nuevo
  }

  async function save() { // guarda los cambios; devuelve true si se guardó (o no había nada que guardar)
    if (!state.data) return false; // sin personaje abierto, no hay nada que guardar
    if (!isDirty()) return true; // sin cambios: nada que hacer, y no es un error
    saveBtn.disabled = true; // se evita doble clic
    setStatus("Guardando…"); // aviso
    const res = await call("POST", "/gmorks/character_library/character", { name: state.name, revision: state.revision, data: state.data }); // se manda
    if (res.status === 200) { // guardado
      state.data = clone(res.json.data); // el servidor devuelve los datos finales
      state.baseline = JSON.stringify(state.data); // nueva referencia
      state.revision = res.json.revision; // nueva revisión
      renderBody(); // se redibuja
      setStatus("Guardado ✓ (si un dropdown no se actualiza, presiona R)", "ok"); // aviso de éxito
      onSaved(state.name); // se avisa a quien abrió el editor (refresca los dropdowns)
      return true; // salió bien
    } // fin del if
    if (res.status === 409) { // el archivo cambió en disco
      status.className = "cl-status cl-error"; // color de error
      const reload = el("button", { className: "cl-btn cl-sm", textContent: "Recargar (descarta mis cambios)" }); // botón recargar
      const keep = el("button", { className: "cl-btn cl-sm", textContent: "Seguir editando" }); // botón seguir
      reload.addEventListener("click", () => load(state.name)); // recargar desde el disco
      keep.addEventListener("click", () => setStatus("")); // cerrar el aviso
      status.replaceChildren(res.json.error + " ", reload, " ", keep); // se muestra el aviso con los botones
    } else { // otro error (validación, disco...)
      setStatus((res.json && res.json.error) || `Error ${res.status}`, "error"); // se muestra el motivo
    } // fin del if
    refreshChrome(); // se actualizan los botones
    return false; // no se guardó
  }

  function close() { overlay.remove(); } // cierra el editor sin preguntar

  async function requestClose() { // cierra el editor; si hay cambios sin guardar, pregunta: guardar, descartar o cancelar
    if (!(await proceedAfterUnsaved("Hay cambios sin guardar en este personaje. ¿Qué quieres hacer antes de cerrar?", "Guardar y cerrar"))) return; // si se canceló o el guardado falló, sigue abierto
    close(); // se cierra
  }

  async function discardChanges() { // descarta los cambios y vuelve a lo guardado
    const yes = await ask({ title: "Descartar cambios", message: "¿Descartar todos los cambios sin guardar?", okLabel: "Descartar" }); // se confirma
    if (yes) await load(state.name); // se recarga desde el servidor
  }

  overlay.addEventListener("keydown", (event) => { // atajos del editor
    if (event.key === "Escape") { event.preventDefault(); if (closeModal) closeModal(); else requestClose(); } // Escape cancela la ventanita o cierra el editor
  }); // fin del atajo
  closeBtn.addEventListener("click", requestClose); // botón ✕
  saveBtn.addEventListener("click", save); // botón guardar
  revertBtn.addEventListener("click", discardChanges); // botón descartar
  newBtn.addEventListener("click", () => newCharacter("")); // botón nuevo personaje
  dupBtn.addEventListener("click", () => { if (state.name) newCharacter(state.name); }); // botón duplicar personaje
  trashBtn.addEventListener("click", trashCharacter); // botón eliminar personaje
  backupBtn.addEventListener("click", downloadBackup); // botón respaldar
  restoreBtn.addEventListener("click", () => restoreInput.click()); // botón restaurar: abre el selector de archivos
  restoreInput.addEventListener("change", () => { const chosen = restoreInput.files[0]; restoreInput.value = ""; if (chosen) restoreFlow(chosen); }); // al elegir un zip, empieza la restauración
  picker.addEventListener("change", async () => { // cambio de personaje
    const target = picker.value; // el personaje elegido
    if (isDirty()) picker.value = state.name; // mientras se pregunta, el selector sigue mostrando al personaje que tienes abierto
    if (!(await proceedAfterUnsaved("Hay cambios sin guardar en este personaje. ¿Qué quieres hacer antes de cambiar de personaje?", "Guardar y cambiar"))) { picker.value = state.name; return; } // si se canceló o el guardado falló, se regresa al anterior
    await load(target); // se carga el personaje elegido
  }); // fin del cambio de personaje

  (async () => { // arranque: se pide la lista de personajes y se abre el inicial
    renderTabs(); refreshChrome(); // dibujo inicial
    const res = await call("GET", "/gmorks/character_library/characters"); // lista de personajes
    if (res.status !== 200) { setStatus((res.json && res.json.error) || `Error ${res.status}`, "error"); return; } // si falla, se avisa
    state.names = res.json.characters || []; // personajes disponibles
    state.missingRefs = res.json.missing_refs || {}; // y qué referencias de identidad les faltan
    state.reserved = res.json.reserved || state.reserved; // nombres reservados
    renderPicker(); // se llena el selector
    if (!state.names.length) { renderBody(); setStatus("No hay personajes en la biblioteca.", "error"); return; } // sin personajes
    await load(state.names.includes(initialName) ? initialName : state.names[0]); // se abre el personaje inicial
  })(); // fin del arranque

  return { overlay, state, close }; // se devuelve lo necesario para pruebas
}
