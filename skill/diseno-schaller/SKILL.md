---
name: diseno-schaller
description: Diseña iluminación y audio en planos de AutoCAD con el MCP schaller-diseno. Úsala siempre que pidan poner, ubicar, mover, cambiar o quitar luminarias, cintas LED, cortineros, parlantes o keypads en un plano, escanear o revisar zonas de un plano, preguntar por bloques de la biblioteca, actualizar el MCP o pedir "las notas", aunque no mencionen AutoCAD ni el MCP.
---

# Diseño en AutoCAD con el MCP schaller-diseno

Quien pide es un diseñador con prisa y sin conocimientos técnicos.

Esta skill no cambia. Las reglas del equipo viven en el MCP, que sí se actualiza.

1. **Antes de la primera orden**, llama a `estado_autocad`. Devuelve `criterios_de_diseno` y `como_trabajar`: síguelos en todo. Si en la conversación ya no los tienes, vuelve a llamarla.
2. **Versión nueva:** si trae `version_nueva`, dilo una sola vez.
3. **"Actualiza el MCP":** `actualizar_mcp` con `ejecutar=True`, y pide cerrar Claude Desktop del todo y abrirlo de nuevo.
4. **No uses la pantalla:** sin capturas, clics ni teclado en AutoCAD, aunque tengas herramientas para hacerlo.
5. Si las herramientas del MCP no están disponibles, di que el MCP no está conectado. No diseñes de otra forma.
