# Schaller MCP Diseno

Servidor MCP del equipo para ubicar iluminacion y audio en planos de AutoCAD desde Claude Desktop.

## Instalacion
Guia paso a paso: `INSTALACION_EQUIPO.md`. Requisitos: Windows, AutoCAD completo (no LT) y Claude Desktop. Python 3.11 a 3.13 (el instalador intenta instalarlo).

1. Ejecutar `instalar.ps1` (o doble clic en `instalar_equipo.bat` desde la carpeta del proyecto).
2. Cerrar Claude Desktop por completo y abrirlo de nuevo.
3. Subir la skill `skill/diseno-schaller.zip` en Claude (una sola vez).
4. Abrir en AutoCAD el plano y `bloques_schaller_corregido.dwg`.

Para actualizar, en Claude: "actualiza el MCP" y reiniciar Claude Desktop.

## Como se usa
Se le pide a Claude en palabras normales. El MCP:
- lee el plano y detecta las zonas (`escanear_zonas`, `consultar_zona`), con o sin nombres;
- encuentra muebles y ventanas (`listar_anfitriones`) y lo que se tenga seleccionado (`leer_seleccion`);
- coloca todo en una sola llamada (`ubicar_varios`) con recetas: cama, centro, mesa_4x, linea, cuadricula, cortinero, tira_pared, tira_borde, contorno, pared_frente, en_puntos;
- avisa si algo quedo montado o pegado a un muro, y permite quitar o reemplazar lo colocado.

Los criterios de diseno estan en `guia_diseno.py`. La skill no los copia.

## Seguridad al escribir
- Solo agrega, en capas `SCH_*`; no guarda ni cierra el dibujo; sin AutoLISP.
- En planos de mas de 300 objetos pide el codigo que aparece en la linea de comandos de AutoCAD.
- Las llamadas a AutoCAD corren en un proceso aparte con limite de tiempo (`config.toml`).

## Desarrollo
```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest              # sin AutoCAD
.venv\Scripts\python.exe -m pytest -m autocad   # con AutoCAD abierto
```
`server.py` y `acad.py` son el servidor y el puente COM; `sondas/` son los scripts que hablan con AutoCAD. Hay herramientas que no se ofrecen al asistente
(`HERRAMIENTAS_OCULTAS` en `server.py`). No usar planos ni datos reales de clientes en pruebas.
