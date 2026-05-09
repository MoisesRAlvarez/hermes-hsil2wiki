#!/usr/bin/env python3
""" (1/5)
[09/05/2026 07:06 p. m.] Hermes_bot: Convertir aprendizajes HSIL en entidades de LLM WIKI.

Uso:
    hermes run hsil2wiki          # usa valores de configuración
    hermes run hsil2wiki --limit 10   # anula el número de aprendizajes a procesar
"""

import os
import sys
import json
import datetime
import hashlib
from pathlib import Path

----------------------------------------------------------------------
HSIL_DIR = Path.home() / ".hermes" / "hsil"
LOG_FILE = HSIL_DIR / "log.jsonl"

WIKI_PATH = Path(os.getenv("WIKI_PATH", Path.home() / "wiki"))
ENTITIES_DIR = WIKI_PATH / "entities"
INDEX_FILE = WIKI_PATH / "index.md"
LOG_FILE_WIKI = WIKI_PATH / "log.md"

----------------------------------------------------------------------


def _slugify(text: str) -> str:
    """Slug simple: minúsculas, reemplazar no alfanum con guión, recortar."""
    import re
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "entrada"


def _load_recent_learnings(limit: int = 5):
    """Devolver las entradas HSIL más recientes como dicts."""
    if not LOG_FILE.exists():
        return []
    entries = []
    with LOG_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    # Ordenar más nuevo primero
    entries.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return entries[:limit]


def _determine_tags(learning: dict) -> list[str]:
    """Etiquetado heurístico basado en palabras clave en el texto del aprendizaje."""
    text_blob = " ".join(
        learning.get("wins", [])
        + learning.get("losses", [])
        + learning.get("patterns", [])
        + [learning.get("feature_request", "")]
    ).lower()

    tags = ["aprendizaje", "hsil"]
    if any(k in text_blob for k in ["habito", "rutina", "ejercicio", "meditacion", "lectura"]):
        tags.append("habito")
    if any(k in text_blob for k in ["productividad", "enfoque", "trabajo", "trabajo profundo"]):
        tags.append("productividad")
    if any(k in text_blob for k in ["salud", "sueno", "alimentacion", "ejercicio"]):
        tags.append("salud")
    if any(k in text_blob for k in ["confianza", "mental", "autoestima"]):
        tags.append("mentalidad")
    if any(k in text_blob for k in ["finanzas", "dinero", "ingreso", "gasto", "inversion"]):
        tags.append("finanzas")
    # Desduplicar
    return list(dict.fromkeys(tags))


def _create_entity(learning: dict) -> Path:
    """Crear un archivo de entidad markdown y devolver su ruta relativa a la raíz de la wiki."""
    timestamp = learning.get("timestamp", datetime.datetime.now().isoformat())
    date_part = timestamp.split("T")[0] if "T" in timestamp else timestamp[:10]

    # Construir un título desde el primer campo no vacío
    title_parts = []
    if learning.get("wins"):
        title_parts.append("Ganancia: " + "; ".join(learning["wins"])[:60])
    if learning.get("losses"):
        title_parts.append("Pérdida: " + "; ".join(learning["losses"])[:60])
    if learning.get("patterns"):
        title_parts.append("Patrón: " + "; ".join(learning["patterns"])[:60])
    if learning.get("feature_request"):
        title_parts.append("Característica: " + learning["feature_request"][:60])
    if not title_parts:
        title_parts.append("Aprendizaje")
    title = " - ".join(title_parts)

    # Sufijo único
    content_json = json.dumps(learning, sort_keys=True)
    short_hash = hashlib.md5(content_json.encode()).hexdigest()[:6]

    slug = _slugify(title)[:50]
    filename = f"{date_part}-{slug}-{short_hash}.md"
    out_path = ENTITIES_DIR / filename

    # Frontmatter
    tags = _determine_tags(learning)
    frontmatter = f"""---
title: {title}
created: {date_part}
updated: {date_part}
type: entity
tags: {tags}
sources: [hsil/{LOG_FILE.name}]
confidence: medium
---
"""

    # Cuerpo
    body_lines = []
    body_lines.append(f"Timestamp: {timestamp}\n")
    if learning.get("wins"):
        body_lines.append("Ganancias:")
        for w in learning["wins"]:
            body_lines.append(f"- {w}")
        body_lines.append("")
    if learning.get("losses"):
        body_lines.append("Pérdidas:")
        for l in learning["losses"]:
            body_lines.append(f"- {l}")
        body_lines.append("")
    if learning.get("patterns"):
        body_lines.append("Patrones:")
        for p in learning["patterns"]:
            body_lines.append(f"- {p}")
        body_lines.append("")
    if learning.get("feature_request"):
        body_lines.append(f"Solicitud de Característica: {learning['feature_request']}\n")
    body_lines.append("\n---\n")
    body_lines.append("Generado automáticamente desde aprendizaje HSIL.\n")

    out_path.write_text(frontmatter + "".join(body_lines), encoding="utf-8")
    return out_path


def _update_index(new_paths: list[Path]):
    """Añadir nuevas entidades a index.md bajo el encabezado ## Entities."""
    if not INDEX_FILE.exists():
        return
    lines = INDEX_FILE.read_text(encoding="utf-8").splitlines()
    try:
        idx = lines.index("## Entities")
    except ValueError:
        # Si el encabezado falta, añadir al final
        idx = len(lines)
    insert_at = idx + 1  # insertar justo después del encabezado
    # Insertar en orden inverso para que el más nuevo aparezca primero
    for p in reversed(new_paths):
        rel = f"entities/{p.name}"
        lines.insert(insert_at, f"- [[{rel}]] {p.stem.replace('-', ' ').title()}")
        insert_at += 1
    # Actualizar la línea "Last updated" y total count (enfoque ingenuo)
    for i, line in enumerate(lines):
        if line.startswith("> Last updated:"):
            total = len([p for p in ENTITIES_DIR.glob("*.md") if p.is_file()])
            lines[i] = f"> Last updated: {datetime.date.today().isoformat()} | Total pages: {total}"
            break
    INDEX_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _log_wiki_action(added: int):
    """Añadir una entrada a wiki/log.md."""
    timestamp = datetime.datetime.now().isoformat()
    entry = f"## [{timestamp}] hsil2wiki | Añadidas {added} entidad/entidades desde aprendizajes HSIL\n\n"
    with LOG_FILE_WIKI.open("a", encoding="utf-8") as f:
        f.write(entry)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Convertir aprendizajes HSIL en entidades de LLM Wiki.")
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Número de aprendizajes HSIL recientes a procesar (anula configuración).",
    )
    args = parser.parse_args()

    # Cargar configuración para obtener límite por defecto y ruta de wiki
    import yaml
    cfg_path = Path.home() / ".hermes" / "config.yaml"
    cfg = {}
    if cfg_path.exists():
        try:
            cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        except Exception:
            cfg = {}
    hsil2wiki_cfg = cfg.get("hsil2wiki", {})
    wiki_path_env = os.getenv("WIKI_PATH")
    if wiki_path_env:
        WIKI_PATH = Path(wiki_path_env)
        ENTITIES_DIR = WIKI_PATH / "entities"
        INDEX_FILE = WIKI_PATH / "index.md"
        LOG_FILE_WIKI = WIKI_PATH / "log.md"
    limit = args.limit if args.limit is not None else hsil2wiki_cfg.get("max_learnings_per_run", 5)

    # Asegurar que los directorios de wiki existan
    for d in [WIKI_PATH, ENTITIES_DIR]:
        d.mkdir(parents=True, exist_ok=True)

    learnings = _load_recent_learnings(limit=limit)
    if not learnings:
        print("No se encontraron aprendizajes HSIL.")
        return

    created_paths = []
    for learning in learnings:
        try:
            p = _create_entity(learning)
            created_paths.append(p)
            print(f"Creada entidad: {p.relative_to(WIKI_PATH)}")
        except Exception as e:
            print(f"Falló al procesar aprendizaje {learning.get('timestamp')}: {e}")

    if created_paths:
        _update_index(created_paths)
        _log_wiki_action(len(created_paths))
        print(f"Añadidas {len(created_paths)} entidades a la wiki y actualizado índice/log.")
    else:
        print("No se crearon entidades.")


if __name__ == "__main__":
    main()