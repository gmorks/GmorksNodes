# Watch Point Web

## Especificación funcional y técnica preliminar

**Estado:** propuesta conceptual para evaluar después de completar la
refactorización actual de Watch Point.\
**Propósito:** documentar las ideas discutidas para orientar a una IA de
desarrollo.\
**Idioma:** español.\
**Importante:** este documento no describe una implementación existente
ni autoriza cambios inmediatos. La arquitectura y el código actuales
deberán inspeccionarse antes de tomar decisiones.

------------------------------------------------------------------------

## 1. Resumen

Watch Point es un nodo personalizado de ComfyUI cuyo propósito principal
es recibir una imagen en un punto intermedio de un workflow y mostrarla
para que el usuario pueda inspeccionar el resultado mientras el workflow
continúa ejecutándose.

La propuesta es reemplazar la ventana de escritorio basada en
**Tkinter** por una interfaz independiente en un navegador, construida
con **HTML, CSS y JavaScript**, comunicada con un backend mediante
**WebSocket y HTTP**.

La interfaz web no debe limitarse a mostrar la imagen final del
workflow. Debe mostrar la imagen que Watch Point recibe exactamente en
el punto donde está conectado.

La idea puede evolucionar para incluir historial de imágenes y envío
manual de imágenes seleccionadas a Discord mediante un webhook.

### Objetivos principales

1.  Eliminar la dependencia de Tkinter y su ventana externa.
2.  Mostrar imágenes intermedias de workflows de ComfyUI en un
    navegador.
3.  Mantener la ejecución del workflow independiente de la interfaz.
4.  Evitar que cerrar o perder la conexión del navegador pueda cerrar o
    bloquear ComfyUI.
5.  Crear una base extensible para historial de imágenes y envío a
    Discord.
6.  Reutilizar, cuando sea viable, la lógica del nodo existente que
    envía imágenes a Discord.

### No objetivos

-   No convertir Watch Point en un nodo que controle la cancelación del
    workflow.
-   No sustituir el sistema de ejecución de ComfyUI.
-   No asumir que Watch Point debe esperar una decisión del usuario para
    permitir que el workflow continúe.
-   No limitar la visualización a imágenes finales.
-   No reescribir funcionalidades que ya funcionan sin antes evaluar si
    pueden conservarse.

------------------------------------------------------------------------

## 2. Comportamiento fundamental

### 2.1 Captura de una imagen intermedia

El usuario conecta Watch Point en cualquier punto compatible de un
workflow. Cuando ComfyUI ejecuta ese nodo:

1.  Watch Point recibe el tensor de imagen correspondiente a su entrada.
2.  El nodo entrega esa imagen al servicio/backend de Watch Point.
3.  El backend publica un evento para que la interfaz web sepa que hay
    una nueva imagen.
4.  El navegador obtiene y muestra la imagen.
5.  Watch Point termina su ejecución según el comportamiento normal del
    nodo y ComfyUI continúa el workflow.

**La imagen mostrada debe ser la imagen recibida por Watch Point en ese
punto del workflow**, no una imagen obtenida al finalizar toda la
ejecución.

### 2.2 Watch Point no controla la cancelación

La decisión de cancelar un workflow se realiza directamente desde la
interfaz de ComfyUI, no desde Watch Point.

Por tanto:

-   Watch Point no necesita botones de continuar/cancelar.
-   Watch Point no necesita bloquear la ejecución esperando una
    respuesta del navegador.
-   La pérdida de conexión del navegador no debe detener el workflow.
-   La interfaz web funciona como monitor/visor, no como controlador de
    ejecución.

Esta decisión es importante para mantener el nodo desacoplado del ciclo
de ejecución de ComfyUI.

### 2.3 Varias imágenes y ejecuciones

La implementación deberá estudiar cómo identificar las imágenes y
ejecuciones para evitar mezclar eventos. Como mínimo, conviene
contemplar:

-   Identificador de ejecución o prompt de ComfyUI, si está disponible.
-   Identificador de evento o imagen.
-   Fecha y hora de recepción.
-   Identificación del nodo Watch Point emisor, si puede obtenerse de
    forma fiable.

No se debe asumir que solo habrá una imagen, un workflow o una pestaña
conectada.

------------------------------------------------------------------------

## 3. Arquitectura propuesta

### 3.1 Preferencia: servicio independiente

La dirección preferida es que Watch Point tenga un pequeño
servicio/backend independiente de la interfaz de usuario y, si resulta
viable, ejecutado en un proceso separado de ComfyUI.

El navegador se conecta a una dirección local, por ejemplo:

-   `http://127.0.0.1:8189`
-   `ws://127.0.0.1:8189`

Los puertos son ejemplos, no valores obligatorios. Deben configurarse y
evitar conflictos.

La separación en procesos es una preferencia arquitectónica para aislar
el ciclo de vida de la interfaz y las tareas auxiliares. No debe
implementarse sin estudiar primero cómo la refactorización actual
organiza los módulos y cómo ComfyUI inicia, comunica y detiene los
componentes.

### 3.2 Diagrama conceptual

``` text
                         COMFYUI
                    (proceso principal)
                            |
                            | ejecuta workflow
                            v
                     Watch Point Node
                            |
                            | entrega imagen/evento
                            v
                 Comunicación entre procesos
                    (por definir: IPC)
                            |
                            v
                 WATCH POINT BACKEND
                  (servicio independiente)
                    /             \
                   /               \
            HTTP para archivos    WebSocket
                 |                   |
                 v                   v
          Archivos de imagen    Navegador
                               HTML/CSS/JS
                                   |
                       selección / acciones UI
                                   |
                                   v
                            Backend Watch Point
                              /           \
                             v             v
                         Historial    Discord Sender
```

### 3.3 Responsabilidades separadas

**Watch Point Node (ComfyUI)**

-   Recibir la imagen intermedia.
-   Entregar la imagen y sus metadatos al backend.
-   No crear ni administrar ventanas gráficas.
-   No encargarse de renderizar la interfaz.
-   No enviar directamente a Discord como parte obligatoria de la
    ejecución.

**Backend de Watch Point**

-   Recibir imágenes de los nodos.
-   Administrar eventos y conexiones de clientes.
-   Almacenar imágenes e historial según la política configurada.
-   Servir imágenes al navegador mediante HTTP.
-   Comunicar nuevos eventos y cambios mediante WebSocket.
-   Procesar solicitudes de envío a Discord.
-   Gestionar errores, reconexiones y limpieza de archivos.

**Frontend web**

-   Mostrar las imágenes recibidas.
-   Mostrar el estado de conexión.
-   Presentar historial y selección de imágenes.
-   Permitir visualizar imágenes en mayor tamaño.
-   Enviar al backend acciones del usuario, como seleccionar imágenes o
    solicitar un envío a Discord.
-   No contener secretos, como la URL privada del webhook.

**Discord Sender**

-   Encargarse de enviar archivos al webhook.
-   Mantener la lógica de envío reutilizable, en lo posible.
-   Ejecutarse fuera del hilo de ejecución de workflows.
-   Devolver al backend el resultado del envío para actualizar la
    interfaz.

------------------------------------------------------------------------

## 4. Comunicación

### 4.1 WebSocket: eventos y acciones

WebSocket se propone para comunicación en tiempo real entre backend y
navegador.

Ejemplos conceptuales de eventos del backend:

-   `connected`: conexión establecida.
-   `image_received`: nueva imagen disponible.
-   `image_removed`: imagen retirada del historial.
-   `history_updated`: historial actualizado.
-   `discord_send_started`: envío iniciado.
-   `discord_send_succeeded`: envío completado.
-   `discord_send_failed`: envío fallido.
-   `server_status`: estado del servicio.

Ejemplos conceptuales de mensajes del navegador:

-   `request_history`: solicitar historial.
-   `select_images`: comunicar selección, si el estado se mantiene en
    backend.
-   `send_to_discord`: solicitar el envío de una o varias imágenes.
-   `ping`: comprobar conexión.

Los nombres anteriores son orientativos. La IA de desarrollo deberá
proponer y documentar un protocolo consistente, versionable y validado.
No se deben tratar estos nombres como una API ya existente.

### 4.2 HTTP: archivos de imagen

Se recomienda evitar enviar imágenes grandes repetidamente como Base64
dentro de mensajes WebSocket.

Preferencia:

1.  El backend recibe y almacena la imagen.
2.  El backend publica por WebSocket un evento pequeño con el
    identificador y la ruta/recurso de la imagen.
3.  El navegador obtiene la imagen mediante HTTP.

Esto separa la señalización en tiempo real de la transferencia de
archivos y evita transportar grandes cargas de imagen dentro de cada
mensaje WebSocket.

### 4.3 Comunicación entre ComfyUI y el backend

Si el backend corre en otro proceso, hace falta un mecanismo de
comunicación entre procesos (IPC). Las opciones a evaluar incluyen:

-   HTTP local.
-   WebSocket.
-   ZeroMQ.
-   Named Pipes de Windows.

La elección debe considerar compatibilidad con Windows, facilidad de
mantenimiento, manejo de desconexiones y complejidad de instalación.

No se debe asumir que el nodo puede acceder directamente a objetos
internos del backend si están en otro proceso. La frontera entre ambos
debe ser explícita.

------------------------------------------------------------------------

## 5. Interfaz web

La interfaz debe ser una aplicación web local, abierta por el usuario en
su navegador. No es necesario crear una ventana de escritorio.

### 5.1 Funciones del visor

Funciones deseables:

-   Mostrar la imagen más reciente recibida.
-   Ajustar imagen a la ventana.
-   Zoom.
-   Desplazamiento/pan cuando la imagen está ampliada.
-   Vista a tamaño completo o fullscreen.
-   Mostrar resolución y metadatos disponibles.
-   Indicar cuándo se recibe una nueva imagen.
-   Mostrar claramente el estado de conexión con el backend.

### 5.2 Historial de imágenes

Una evolución deseada es incluir una galería/historial de las imágenes
recibidas por Watch Point.

Funciones propuestas:

-   Mostrar miniaturas.
-   Seleccionar una imagen.
-   Seleccionar varias imágenes.
-   Abrir una imagen del historial en el visor principal.
-   Identificar cuándo se recibió cada imagen.
-   Mostrar información disponible sobre su origen o ejecución.
-   Eliminar imágenes del historial, si se define esa función.
-   Mantener el historial aunque se cierre y vuelva a abrir la pestaña,
    sujeto a la política de persistencia.

El historial debe tener límites configurables de cantidad, antigüedad o
espacio en disco. No se debe permitir que crezca indefinidamente.

### 5.3 Envío de imágenes a Discord desde la interfaz

La interfaz podrá permitir seleccionar una o varias imágenes del
historial y solicitar que se envíen a Discord.

Flujo conceptual:

1.  El usuario selecciona una o varias imágenes.
2.  Pulsa "Enviar a Discord".
3.  El navegador envía al backend los identificadores de las imágenes
    seleccionadas.
4.  El backend recupera los archivos.
5.  El backend ejecuta el envío en segundo plano.
6.  El backend informa el resultado mediante WebSocket.
7.  La interfaz muestra éxito o error.

El envío debe ser una acción manual e independiente de la ejecución del
workflow. No debe retrasar ni bloquear ComfyUI.

### 5.4 Diseño visual

HTML/CSS/JavaScript permite diseñar una interfaz más flexible que una
ventana Tkinter tradicional.

Posibles elementos:

-   Visor principal amplio.
-   Galería lateral o inferior.
-   Barra de herramientas para zoom y ajuste.
-   Panel de metadatos.
-   Selección múltiple.
-   Acciones para compartir.
-   Tema oscuro, si encaja con el diseño general de ComfyUI.

El diseño exacto queda pendiente. No es necesario implementar todas las
funciones en la primera versión.

------------------------------------------------------------------------

## 6. Integración con el nodo de Discord existente

Ya existe otro nodo del usuario cuya función es recibir una imagen y
enviarla mediante un webhook a Discord.

La propuesta es investigar si la lógica de envío puede extraerse a un
módulo reutilizable para que existan dos vías de uso:

1.  El nodo de Discord conserva su comportamiento actual de enviar
    automáticamente una imagen cuando se ejecuta.
2.  Watch Point permite enviar manualmente una o varias imágenes
    seleccionadas de su historial.

No se debe duplicar innecesariamente la implementación del webhook si
puede compartirse de forma limpia.

### Seguridad

-   La URL del webhook debe permanecer en el backend.
-   No incluir el webhook en HTML, CSS, JavaScript ni mensajes enviados
    al navegador.
-   No registrar el webhook completo en logs.
-   Validar los identificadores de imagen recibidos desde el frontend.
-   Manejar errores y límites de tamaño/cantidad de Discord.
-   Evitar bloquear el hilo principal de ComfyUI durante los envíos.

La ubicación y configuración del webhook deben decidirse después de
revisar cómo lo gestiona actualmente el nodo existente. No asumir que
debe copiarse o migrarse a una ubicación concreta.

------------------------------------------------------------------------

## 7. Aislamiento, concurrencia y resiliencia

Uno de los motivos principales para abandonar Tkinter es evitar que el
ciclo de vida de una ventana externa y sus hilos pueda afectar al
proceso de ComfyUI.

La nueva arquitectura debe preservar este objetivo.

### Requisitos

-   Cerrar la pestaña del navegador no debe cerrar ComfyUI.
-   Perder la conexión WebSocket no debe bloquear la ejecución de
    workflows.
-   Un fallo del frontend no debe tumbar el backend de ComfyUI.
-   Un fallo del envío a Discord no debe afectar a los workflows.
-   El backend debe detectar desconexiones y permitir reconexión del
    navegador.
-   La interfaz debe poder recuperar el historial al reconectarse.
-   El cierre del servicio Watch Point debe manejarse de forma
    controlada.
-   El sistema debe evitar bloqueos por operaciones lentas de disco o
    red.
-   La concurrencia de imágenes y ejecuciones debe manejarse
    explícitamente.

### Política ante desconexiones

Debe definirse qué sucede si:

-   El navegador se cierra.
-   El navegador pierde la conexión temporalmente.
-   El backend no está iniciado cuando se ejecuta el nodo.
-   El backend se reinicia durante una ejecución.
-   Discord no responde.

Como principio general, la falta de disponibilidad del visor o de
Discord no debe bloquear indefinidamente la ejecución de ComfyUI. La
política concreta de reintento, descarte o almacenamiento temporal queda
por definir.

------------------------------------------------------------------------

## 8. Persistencia y almacenamiento

El historial requiere almacenar imágenes en disco o utilizar otro
mecanismo persistente.

La implementación deberá definir:

-   Directorio de almacenamiento.
-   Convención de nombres.
-   Metadatos asociados.
-   Límite de espacio o cantidad.
-   Antigüedad máxima.
-   Cuándo y cómo eliminar imágenes.
-   Comportamiento ante archivos faltantes o corruptos.

No se ha decidido todavía si el historial será persistente entre
reinicios del backend o si tendrá sesiones temporales. La recomendación
es diseñarlo para que pueda ser persistente, pero permitir una política
de limpieza configurable.

No guardar duplicados innecesarios si una misma imagen puede
identificarse y reutilizarse de forma segura.

------------------------------------------------------------------------

## 9. Alcance por etapas

Se recomienda desarrollar por etapas para reducir riesgos y no mezclar
la migración de interfaz con todas las funciones futuras.

### Etapa 0: inspección de la refactorización actual

Antes de modificar código:

-   Revisar la estructura nueva de carpetas y módulos.
-   Leer el código completo del nodo y sus dependencias.
-   Identificar qué responsabilidades quedaron separadas.
-   Localizar todas las dependencias de Tkinter.
-   Identificar cómo se inicia y detiene la ventana actual.
-   Comprender cómo se entregan las imágenes a la interfaz.
-   Revisar el mecanismo actual de previews de ComfyUI.
-   Revisar el nodo existente de Discord y su gestión del webhook.
-   Documentar las funcionalidades que deben conservarse.

**No asumir que la estructura sugerida en este documento coincide con la
refactorización que está en curso.**

### Etapa 1: visor web mínimo

-   Eliminar la necesidad de una ventana Tkinter.
-   Iniciar o conectar con el backend.
-   Abrir la interfaz desde una dirección local en el navegador.
-   Recibir y mostrar la imagen intermedia enviada por Watch Point.
-   Mantener la ejecución del workflow independiente del navegador.
-   Mostrar estado de conexión y errores básicos.

Criterio de aceptación: conectar Watch Point a mitad de un workflow debe
mostrar en el navegador la imagen de ese punto, aunque haya nodos
posteriores. La interfaz no debe mostrar únicamente el resultado final.

### Etapa 2: aislamiento y robustez

-   Separar el backend en un proceso independiente, si la arquitectura y
    el entorno lo permiten.
-   Implementar IPC entre el nodo y el backend.
-   Añadir reconexión.
-   Manejar fallos y cierres de forma controlada.
-   Verificar que cerrar el navegador no afecta a ComfyUI.

### Etapa 3: historial

-   Guardar imágenes recibidas.
-   Crear galería de miniaturas.
-   Permitir seleccionar y volver a visualizar imágenes.
-   Añadir límites y limpieza del almacenamiento.

### Etapa 4: integración con Discord

-   Evaluar la reutilización de la lógica del nodo existente.
-   Mantener el webhook exclusivamente en el backend.
-   Permitir seleccionar una o varias imágenes del historial.
-   Ejecutar envíos en segundo plano.
-   Mostrar resultados y errores en la interfaz.

### Etapa 5: mejoras opcionales

Posibles mejoras futuras, no requisitos iniciales:

-   Comparación de dos imágenes.
-   Más metadatos de generación.
-   Filtros o agrupación por workflow/ejecución.
-   Varias pestañas o clientes conectados simultáneamente.
-   Configuración de retención del historial.
-   Atajos de teclado.
-   Opciones avanzadas de visualización.

------------------------------------------------------------------------

## 10. Requisitos de compatibilidad y entorno

El entorno conocido del usuario es Windows y ComfyUI. La solución debe
priorizar:

-   Compatibilidad con Windows.
-   Integración correcta con la versión de ComfyUI objetivo.
-   Instalación y actualización sencillas.
-   Evitar dependencias pesadas innecesarias.
-   No requerir servicios externos para la visualización local.
-   Poder abrirse desde un navegador moderno.
-   Mantener la configuración del usuario fuera del código fuente cuando
    corresponda.

La tecnología concreta del backend web, el framework, el servidor HTTP y
la estrategia IPC aún no están decididos. Deben elegirse tras
inspeccionar la refactorización y las dependencias existentes.

------------------------------------------------------------------------

## 11. Restricciones y decisiones ya establecidas

Estas decisiones proceden de la discusión de diseño y deben conservarse
salvo que el usuario las cambie explícitamente:

1.  El objetivo principal es visualizar imágenes intermedias recibidas
    en el punto donde se conecta Watch Point.
2.  Watch Point no debe esperar una decisión del navegador para
    continuar el workflow.
3.  Si el usuario quiere cancelar la generación, lo hará directamente
    desde ComfyUI.
4.  El navegador es una interfaz de visualización y gestión, no un
    sustituto del control de ejecución de ComfyUI.
5.  Cerrar la pestaña no debe afectar a ComfyUI.
6.  La interfaz web debe ser independiente de la lógica de presentación
    y captura del nodo.
7.  El historial de imágenes es una ampliación deseada.
8.  El envío manual de una o varias imágenes a Discord desde el
    historial es una ampliación deseada.
9.  Existe un nodo de Discord que ya envía imágenes mediante webhook; se
    debe evaluar la reutilización de su lógica.
10. El webhook no debe exponerse al frontend.
11. La separación del backend en otro proceso es la arquitectura
    preferida para aislamiento, pero está pendiente de validar con el
    código real.
12. La refactorización actual debe terminar e inspeccionarse antes de
    decidir cómo migrar la interfaz.

------------------------------------------------------------------------

## 12. Preguntas que la IA de desarrollo debe resolver antes de programar

La IA local no debe empezar a reescribir el proyecto basándose
únicamente en este documento. Primero debe inspeccionar el código
disponible y responder:

1.  ¿Cómo quedó organizada la refactorización actual?
2.  ¿Qué módulos dependen de Tkinter y por qué?
3.  ¿Qué funcionalidades actuales deben preservarse?
4.  ¿Cómo recibe actualmente el nodo los tensores de imagen?
5.  ¿Qué mecanismo utiliza para crear y mostrar el preview?
6.  ¿Qué mecanismos de comunicación y extensiones ofrece la versión de
    ComfyUI objetivo?
7.  ¿Conviene un backend dentro del proceso de ComfyUI o un proceso
    independiente?
8.  Si es independiente, ¿qué mecanismo IPC encaja mejor en Windows y en
    este proyecto?
9.  ¿Cómo se gestionará el inicio, cierre y reinicio del backend?
10. ¿Cómo se evitará que la falta de backend afecte al workflow?
11. ¿Cómo se identificarán las imágenes y ejecuciones?
12. ¿Cómo se almacenará y limpiará el historial?
13. ¿Qué parte de la implementación del nodo de Discord puede
    reutilizarse?
14. ¿Qué pruebas permiten demostrar que cerrar el navegador no afecta a
    ComfyUI?

La IA debe presentar primero su análisis, una propuesta de arquitectura
y un plan de migración. No debe modificar el código hasta que el usuario
revise y apruebe ese plan.

------------------------------------------------------------------------

## 13. Criterios generales de aceptación

La migración se considerará satisfactoria cuando:

-   Watch Point pueda conectarse a mitad de un workflow.
-   La imagen mostrada corresponda a ese punto intermedio.
-   Los nodos posteriores puedan continuar ejecutándose normalmente.
-   No sea necesaria una ventana Tkinter.
-   El usuario pueda abrir el visor en un navegador mediante una
    dirección local.
-   Cerrar o desconectar el navegador no provoque el cierre ni el
    bloqueo de ComfyUI.
-   Los errores del visor o de Discord no interfieran con la ejecución
    de workflows.
-   Las funcionalidades existentes que se hayan acordado conservar sigan
    funcionando.
-   El código quede organizado y documentado para mantenimiento futuro.

------------------------------------------------------------------------

## 14. Nota final para la IA de desarrollo

Este documento registra una dirección de diseño, no una orden para
realizar una reescritura completa e inmediata.

La prioridad es **comprender la refactorización actual y preservar el
comportamiento que ya funciona**. Después, proponer la migración de
Tkinter a una interfaz web con el menor acoplamiento posible.

No inventar APIs de ComfyUI, rutas internas, mecanismos IPC ni
estructuras de archivos. Verificar las capacidades reales de la versión
instalada y explicar cualquier supuesto.

Cuando exista un conflicto entre esta propuesta conceptual y el
comportamiento real del código, documentarlo y solicitar una decisión
antes de eliminar o cambiar una funcionalidad.
