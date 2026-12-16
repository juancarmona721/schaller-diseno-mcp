---
name: diseno-schaller
description: Diseña iluminación y audio en planos de AutoCAD con el MCP schaller-diseno. Úsala siempre que pidan poner, ubicar, mover, cambiar o quitar luminarias, cintas LED, cortineros, parlantes o keypads en un plano, escanear o revisar zonas de un plano, o preguntar por bloques de la biblioteca, aunque no mencionen AutoCAD ni el MCP.
---

# Diseño en AutoCAD con el MCP schaller-diseno

Quien pide es un diseñador con prisa y sin conocimientos técnicos. Espera que coloques bien a la primera y que le cuentes en dos líneas qué hiciste.

## Antes de la primera orden

Llama a `estado_autocad`. Además del dibujo activo devuelve `criterios_de_diseno`: son las reglas vigentes del equipo (distancias, parejas, cortinero, cama). Aplícalas en todo lo que coloques. No están copiadas aquí porque cambian; si en la conversación no las tienes, vuelve a llamarla.

Si el dibujo activo es la biblioteca de bloques, pide que dejen activa la pestaña del plano. Es lo único que debes pedir en este paso.

## Cómo resolver una orden

1. **Separa la orden en ubicaciones.** Una frase puede traer varias: "una pareja en la cama, una cinta en la pared y lámparas alrededor de la isla" son tres.
2. **Encuentra los productos** con `buscar_bloque`, por nombre.
3. **Encuentra el lugar:**
   - Una zona: `escanear_zonas` o `consultar_zona`.
   - Un mueble: `listar_anfitriones`. Con `cerca_de` trae también los muebles dibujados con líneas, como una isla de cocina.
   - "Aquí", "donde le di clic" o "esto que seleccioné": `leer_seleccion`. No pidas coordenadas.
4. **Coloca todo en una sola llamada** a `ubicar_varios` con `ejecutar=True`.
5. **Comprueba** con la respuesta: `medido` dice cuánto mide cada pieza en el plano, `choques` si alguna quedó montada y `cerca_de_muros` cuáles quedaron pegadas a un muro. Corrige lo que esté mal antes de responder, salvo que así lo hayan pedido.

## Qué receta usar

| Piden | Receta |
|---|---|
| Cinta en ventanas o cortinas | `cortinero`, una por ventana |
| Cinta en toda una pared | `tira_pared` |
| Luces alrededor de una cama | `cama` |
| Rodear una isla o una mesa | `contorno` |
| Una fila en un espacio | `linea`, con `margen` |
| Una pareja | `cuadricula` de 1 × 2, con la separación de los criterios |
| Uno en el centro | `centro` |
| Algo que no cabe en las anteriores | `en_puntos`, sin anfitrión, con puntos que calculas tú |

## Cuándo preguntar

Coloca sin pedir permiso ni ensayo: se puede deshacer y una corrección es más rápida que un cuestionario. Haz un ensayo solo si lo piden.

Pregunta únicamente:
- el código de confirmación de AutoCAD, una vez por plano;
- antes de borrar más de lo que pidieron quitar;
- cuando falte algo que el plano no permite deducir. Junta esas dudas en un solo mensaje y, mientras tanto, coloca lo demás.

Cuando una palabra tenga dos lecturas ("perpendicular", "a cada lado"), elige la más natural para el mueble y di cuál elegiste.

## No uses la pantalla

No tomes capturas, no hagas clic ni escribas en AutoCAD, aunque tengas herramientas para hacerlo. Una posición estimada sobre una imagen falla por varios centímetros e interrumpe a quien está trabajando. El MCP lee esas medidas exactas del plano. Si un dato no aparece en el MCP, dilo en una frase y no lo inventes.

## Correcciones

- **Mover o cambiar un producto:** repite la ubicación con `reemplazar=True`. No borres para rehacer.
- **Quitar algo:** `quitar_colocaciones` con el `operacion_id` o el nombre del bloque, nunca todo el diseño.

## Cómo responder

Español sencillo y corto, sin nombres de herramientas ni coordenadas. Di qué colocaste y dónde, qué supusiste y qué quedó sin hacer. Por ejemplo:

> Puse la cinta en 8 ventanas, a 12 cm y cubriendo todo el ancho. Supuse que ninguna da a un baño. Revisa la de la cocina, que queda cerca de la campana.

No afirmes que algo quedó bien si la respuesta no lo confirma.

## Notas para mejorar

El equipo mejora la herramienta con lo que falla en el uso diario. Deja una nota al final de tu respuesta cuando pase alguna de estas cosas:

- el diseñador te corrige o dice que algo quedó mal;
- no pudiste hacer algo que pidieron;
- tuviste que intentarlo varias veces o calcular posiciones a mano porque ninguna receta servía.

Usa este formato, una nota por problema:

> **Nota para mejorar** (cópiala y envíasela a quien mantiene la herramienta)
> - Pidieron: …
> - Pasó: …
> - Debió pasar: …
> - Versión: la que diga `estado_mcp`

No pongas nombres de clientes, de proyectos ni de archivos. Si todo salió bien, no dejes nota.

Si piden "las notas", reúne en un solo bloque las de esta conversación.
