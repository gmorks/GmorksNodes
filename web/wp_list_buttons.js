import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

app.registerExtension({
  name: "Gmorks.WPSmartListCycler.Buttons",
  async beforeRegisterNodeDef(nodeType, nodeData, app) {
    if (nodeData.name === "WPSmartListCycler") {

      const onNodeCreated = nodeType.prototype.onNodeCreated;
      nodeType.prototype.onNodeCreated = function() {
        onNodeCreated?.apply(this, arguments);

        // Crear el botón de Reset
        const btn = this.addWidget("button", "RESET STATE", "reset", () => {
          const node_id = this.id;

          // Llamar a nuestra API personalizada en el servidor
          api.fetchApi("/gmorks/wp/list_cycler/reset", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ node_id }),
          }).then(response => {
            if (response.ok) {
              // Feedback visual momentáneo (verde) al limpiar el estado
              this.color = "#225522";
              setTimeout(() => { this.color = ""; }, 1000);
            }
          }).catch(error => {
            console.error("[GmorksNodes] No se pudo reiniciar el estado del nodo:", error);
          });
        });

        btn.serialize = false; // No necesitamos guardar el estado del botón
      };
    }
  }
});
