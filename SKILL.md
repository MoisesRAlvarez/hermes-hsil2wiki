---
name: hsil2wiki
description: "Convertir aprendizajes HSIL (ganancias, pérdidas, patrones, solicitudes de características) en entidades de LLM WIKI."
version: 0.2.0
author: Hermes (custom)
category: productivity
metadata:
  hermes:
    tags: [hsil, wiki, aprendizajes, entidad, conversión]
---
# Conversor HSIL → LLM Wiki

Desde la raíz del repositorio, prepara el entorno con Python, PyYAML y markdown-it-py según el [README](README.md). Ejecuta el conversor para importar los registros recientes de `~/.hermes/hsil/log.jsonl`.

```bash
python scripts/convert.py --limit 1
```

Cada objeto JSON seleccionado genera una página en `~/wiki/entities/`. La página agrupa los campos `wins`, `losses`, `patterns` y `feature_request` y añade etiquetas por palabras clave. El conversor actualiza la sección `## Entities` de `index.md` y registra la operación en `log.md`.

Usa la variable de entorno `WIKI_PATH` para cambiar la raíz de la wiki. Si omites `--limit`, el conversor usa `hsil2wiki.max_learnings_per_run` de `~/.hermes/config.yaml` o el valor predeterminado de cinco registros.

Consulta el [ejemplo aislado](README.md#probar-con-datos-de-ejemplo) para probar la conversión con una wiki temporal.
