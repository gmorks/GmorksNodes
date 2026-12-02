// Importamos "app", el objeto principal de ComfyUI, para poder engancharnos a su interfaz
import { app } from "../../scripts/app.js";

// Abreviaturas que terminan en punto pero NO son fin de oración (así "Mr. Smith" no se parte en dos líneas)
const ABREVIATURAS = ["mr", "mrs", "ms", "dr", "st", "vs", "etc", "jr", "sr", "g", "e"];

// Lista de reglas. El ORDEN importa: se aplican de arriba hacia abajo
const REGLAS = [
  {
    id: "tabulaciones", // Nombre interno de la regla
    nombre: "Tabulaciones (de Excel) → coma y espacio", // Nombre que verás en los Ajustes de ComfyUI
    tooltip: "Al copiar celdas de Excel, cada celda queda separada por una tabulación. Esto la cambia por \", \".", // Ayuda al pasar el mouse
    defecto: true, // Viene encendida por defecto
    aplicar: (t) => t.replace(/(\S)[ \t]*\t[ \t]*(?=\S)/g, "$1, "), // Tab(s) entre dos textos → coma y espacio; las tabs al inicio o final de línea no se tocan
  },
  {
    id: "comillas_curvas", // Nombre interno de la regla (no lo cambies si ya guardaste ajustes)
    nombre: "Comillas curvas → comillas normales", // Nombre que verás en los Ajustes de ComfyUI
    tooltip: "Convierte “ ” y ‘ ’ en \" y '. No toca los apóstrofes normales (don't, dragon's).", // Ayuda al pasar el mouse
    defecto: true, // Viene encendida por defecto
    aplicar: (t) => t
      .replace(/[“”„]/g, '"') // Cambia comillas dobles curvas por comilla doble normal
      .replace(/[‘’‚]/g, "'"), // Cambia comillas simples curvas por apóstrofe normal
  },
  {
    id: "comillas_multiples", // Nombre interno
    nombre: "Comillas dobles repetidas → una sola", // Nombre visible
    tooltip: "Convierte \"\" o \"\"\" en una sola comilla.", // Ayuda
    defecto: true, // Encendida por defecto
    aplicar: (t) => t.replace(/"{2,}/g, '"'), // Busca 2 o más comillas dobles seguidas y deja una
  },
  {
    id: "guion_largo", // Nombre interno
    nombre: "Guion largo (—) → coma", // Nombre visible
    tooltip: "Cambia el guion largo típico de los LLM por una coma.", // Ayuda
    defecto: true, // Encendida por defecto
    aplicar: (t) => t.replace(/[ \t]*—[ \t]*/g, ", "), // Quita espacios alrededor del guion largo y pone ", "
  },
  {
    id: "espacios_parentesis", // Nombre interno
    nombre: "Quitar espacios dentro de paréntesis", // Nombre visible
    tooltip: "Convierte (( ((tag))) )) en ((((tag)))))). NO quita niveles de paréntesis, así el peso no cambia.", // Ayuda
    defecto: true, // Encendida por defecto
    aplicar: (t) => t
      .replace(/\([ \t]+/g, "(") // Quita los espacios que vienen después de un "("
      .replace(/[ \t]+\)/g, ")"), // Quita los espacios que vienen antes de un ")"
  },
  {
    id: "comas_duplicadas", // Nombre interno
    nombre: "Comas dobles o sueltas → una coma", // Nombre visible
    tooltip: "Arregla ',,' y ', ,' dejando una sola coma.", // Ayuda
    defecto: true, // Encendida por defecto
    aplicar: (t) => t.replace(/,([ \t]*,)+/g, ","), // Una coma seguida de más comas (con o sin espacios) se vuelve una sola
  },
  {
    id: "espacios_extra", // Nombre interno
    nombre: "Quitar espacios extra", // Nombre visible
    tooltip: "Quita espacios dobles, espacios antes de una coma y espacios al inicio o final de cada línea.", // Ayuda
    defecto: true, // Encendida por defecto
    aplicar: (t) => t
      .replace(/[ \t]{2,}/g, " ") // Dos o más espacios seguidos se vuelven uno
      .replace(/[ \t]+,/g, ",") // Quita espacios que estén justo antes de una coma
      .replace(/^[ \t]+|[ \t]+$/gm, ""), // Quita espacios al inicio y final de cada línea
  },
  {
    id: "espacio_tras_coma", // Nombre interno
    nombre: "Un espacio después de cada coma", // Nombre visible
    tooltip: "Convierte 'a,b' en 'a, b'. Respeta los saltos de línea.", // Ayuda
    defecto: true, // Encendida por defecto
    aplicar: (t) => t.replace(/,(?=[^\s)])/g, ", "), // Si después de una coma no hay espacio ni ")", agrega un espacio
  },
  {
    id: "salto_antes_break", // Nombre interno
    nombre: "Salto de línea antes de BREAK", // Nombre visible
    tooltip: "Pone cada BREAK al inicio de su propia línea. Prueba si tu modelo reacciona distinto a los saltos de línea.", // Ayuda
    defecto: true, // Encendida por defecto
    aplicar: (t) => t.replace(/([^\n])[ \t]*\bBREAK\b/g, "$1\nBREAK"), // Si BREAK no está al inicio de línea, lo baja a una línea nueva
  },
  {
    id: "salto_tras_punto", // Nombre interno
    nombre: "Salto de línea después de un punto", // Nombre visible
    tooltip: "Solo actúa con letra + punto + espacio + letra. No toca números (1.2, v1.5), '...' ni abreviaturas como Mr.", // Ayuda
    defecto: true, // Encendida por defecto
    aplicar: (t) => t.replace(
      /([A-Za-z0-9_]*[A-Za-z])\.[ \t]+(?=[A-Za-z])/g, // Palabra que termina en letra + punto + espacio, y luego otra letra
      (completo, palabra) => ABREVIATURAS.includes(palabra.toLowerCase()) // Revisa si la palabra es una abreviatura
        ? completo // Si es abreviatura, la deja igual
        : palabra + ".\n" // Si no, pone el punto y un salto de línea
    ),
  },
  {
    id: "deduplicar_tags", // Nombre interno
    nombre: "Quitar tags duplicados (experimental)", // Nombre visible
    tooltip: "Quita tags idénticos dentro de cada bloque BREAK. Ignora tags con (), <>, : y los de más de 4 palabras.", // Ayuda
    defecto: false, // APAGADA por defecto, la prendes tú en Ajustes
    aplicar: (t) => t
      .split(/(\bBREAK\b)/) // Divide el texto en bloques, conservando las palabras BREAK
      .map((bloque, i) => {
        if (i % 2 === 1) return bloque; // Las posiciones impares son la palabra BREAK: no se tocan
        const vistos = new Set(); // Aquí guardamos los tags que ya aparecieron en este bloque
        return bloque
          .split(",") // Corta el bloque en tags usando las comas
          .filter((pieza) => {
            const tag = pieza.trim().toLowerCase(); // Versión limpia y en minúsculas para comparar
            if (!tag) return true; // Si está vacío, lo deja
            if (/[()<>:\[\]{}|\n]/.test(tag)) return true; // Si tiene pesos, LoRAs, símbolos o saltos de línea, lo deja
            if (tag.split(/\s+/).length > 4) return true; // Si es muy largo (descripción), lo deja
            if (vistos.has(tag)) return false; // Si ya lo vimos antes, lo descarta
            vistos.add(tag); // Si es nuevo, lo anotamos
            return true; // Y lo conservamos
          })
          .join(","); // Vuelve a unir los tags con comas
      })
      .join(""), // Une todos los bloques de nuevo en un solo texto
  },
];

// Revisa en los Ajustes si una regla está encendida o apagada
function estaActiva(regla) {
  const id = `PromptCleaner.${regla.id}`; // Arma el identificador del ajuste
  try {
    const valor = app.extensionManager.setting.get(id); // Intenta leer el ajuste (ComfyUI nuevo)
    return valor ?? regla.defecto; // Si no hay valor guardado, usa el valor por defecto
  } catch (e) {
    try {
      return app.ui.settings.getSettingValue(id, regla.defecto); // Intenta con el método de versiones anteriores
    } catch (e2) {
      return regla.defecto; // Si todo falla, usa el valor por defecto
    }
  }
}

// Aplica todas las reglas activas a un texto, una por una
function limpiar(texto) {
  let resultado = texto; // Empezamos con el texto original
  for (const regla of REGLAS) { // Recorremos las reglas en orden
    if (estaActiva(regla)) resultado = regla.aplicar(resultado); // Si está activa, la aplicamos
  }
  return resultado; // Devolvemos el texto ya limpio
}

// Muestra un mensajito flotante en la esquina de ComfyUI
function aviso(tipo, texto) {
  app.extensionManager?.toast?.add({ // El "?." evita errores si esta función no existe en tu versión
    severity: tipo, // Tipo: "info", "success", "warn" o "error"
    summary: "Prompt Cleaner", // Título del mensaje
    detail: texto, // Contenido del mensaje
    life: 2500, // Se cierra solo a los 2.5 segundos
  });
}

// Revisa si los paréntesis están bien: ninguno se cierra sin abrirse, y al final todos quedan cerrados
function parentesisOk(texto) {
  let profundidad = 0; // Cuántos paréntesis están abiertos en este momento
  for (const letra of texto) { // Recorremos el texto letra por letra
    if (letra === "(") profundidad++; // Si abre un paréntesis, sumamos uno
    if (letra === ")") profundidad--; // Si cierra un paréntesis, restamos uno
    if (profundidad < 0) return false; // Si bajó de cero, hay un ")" que sobra
  }
  return profundidad === 0; // Al final debe quedar en cero; si no, falta cerrar alguno
}

// Registramos la extensión en ComfyUI
app.registerExtension({
  name: "Gmorks.PromptCleaner", // nombre único de la extensión (prefijo de la suite)

  // Crea un interruptor en Ajustes por cada regla, así puedes probar cuáles te sirven
  settings: REGLAS.map((r) => ({
    id: `PromptCleaner.${r.id}`, // Identificador del ajuste
    name: r.nombre, // Nombre que se ve en Ajustes
    tooltip: r.tooltip, // Ayuda al pasar el mouse
    type: "boolean", // Tipo interruptor (sí/no)
    defaultValue: r.defecto, // Valor inicial
  })),

  // Se ejecuta una vez cuando ComfyUI terminó de cargar
  setup() {
    // Escuchamos todas las teclas presionadas; "true" al final nos deja actuar antes que ComfyUI
    document.addEventListener("keydown", (e) => {
      const esAtajo = (e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === "b"; // ¿Es Ctrl+Shift+B?
      if (!esAtajo) return; // Si no es el atajo, no hacemos nada
      const caja = e.target; // La caja de texto donde estás escribiendo
      if (!caja || caja.tagName !== "TEXTAREA") return; // Solo actuamos en campos de texto multilínea
      e.preventDefault(); // Evita que el navegador use este atajo para otra cosa
      e.stopPropagation(); // Evita que ComfyUI lo procese también

      const haySeleccion = caja.selectionStart !== caja.selectionEnd; // ¿Hay texto seleccionado?
      const inicio = haySeleccion ? caja.selectionStart : 0; // Si hay selección, empieza ahí; si no, al inicio de todo
      const fin = haySeleccion ? caja.selectionEnd : caja.value.length; // Si hay selección, termina ahí; si no, al final de todo
      const original = caja.value.slice(inicio, fin); // El pedazo de texto que vamos a limpiar
      const limpio = limpiar(original); // Texto ya limpio

      if (limpio === original) { // Si no cambió nada
        aviso("info", "El texto ya estaba limpio"); // Avisamos
        return; // Y terminamos
      }

      caja.setSelectionRange(inicio, fin); // Seleccionamos el pedazo a reemplazar
      const exito = document.execCommand("insertText", false, limpio); // Reemplaza "como si tú lo escribieras" (así Ctrl+Z funciona)
      if (!exito) { // Si ese método falló en tu navegador
        caja.setRangeText(limpio, inicio, fin, "end"); // Plan B: reemplazamos el texto directamente
        caja.dispatchEvent(new Event("input", { bubbles: true })); // Avisamos a ComfyUI que el texto cambió
      }
      if (haySeleccion) caja.setSelectionRange(inicio, inicio + limpio.length); // Si había selección, la volvemos a marcar

      if (!parentesisOk(caja.value)) { // Revisamos los paréntesis de TODO el campo, no solo de la selección
        aviso("warn", "Texto limpio, pero revisa tus paréntesis: hay alguno que sobra o que falta"); // Te avisamos
      } else {
        aviso("success", "Texto limpio"); // Todo bien
      }
    }, true);
  },
});
