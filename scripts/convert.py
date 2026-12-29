#!/usr/bin/env python3
"""Convierte los aprendizajes recientes de HSIL en entidades Markdown."""

import argparse
import datetime
import hashlib
import json
import os
import re
from pathlib import Path

import yaml

HSIL_DIR = Path.home() / ".hermes" / "hsil"
LOG_FILE = HSIL_DIR / "log.jsonl"

WIKI_PATH = Path(os.getenv("WIKI_PATH") or Path.home() / "wiki").expanduser()
ENTITIES_DIR = WIKI_PATH / "entities"
INDEX_FILE = WIKI_PATH / "index.md"
LOG_FILE_WIKI = WIKI_PATH / "log.md"



def _slugify(text: str) -> str:
    """Slug simple: minúsculas, reemplazar no alfanum con guión, recortar."""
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
                entry = json.loads(line)
                if isinstance(entry, dict) and isinstance(entry.get("timestamp", ""), str):
                    entries.append(entry)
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
    """Crear un archivo de entidad markdown y devolver su ruta."""
    timestamp = learning.get("timestamp", datetime.datetime.now().isoformat())
    date_part = timestamp.split("T")[0] if "T" in timestamp else timestamp[:10]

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

    datetime.date.fromisoformat(date_part)

    # Sufijo estable para el mismo contenido
    content_json = json.dumps(learning, sort_keys=True)
    short_hash = hashlib.md5(content_json.encode()).hexdigest()[:6]

    slug = _slugify(title)[:50]
    filename = f"{date_part}-{slug}-{short_hash}.md"
    out_path = ENTITIES_DIR / filename

    # Frontmatter
    tags = _determine_tags(learning)
    frontmatter = f"""---
title: {json.dumps(title, ensure_ascii=False)}
created: {date_part}
updated: {date_part}
type: entity
tags: {tags}
sources: [hsil/{LOG_FILE.name}]
confidence: medium
---
"""

    body_lines = [f"Timestamp: {timestamp}", ""]
    for field, label in (("wins", "Ganancias"), ("losses", "Pérdidas"), ("patterns", "Patrones")):
        if learning.get(field):
            body_lines.append(f"{label}:")
            body_lines.extend(f"- {item}" for item in learning[field])
            body_lines.append("")
    if learning.get("feature_request"):
        body_lines.extend([f"Solicitud de característica: {learning['feature_request']}", ""])

    body_lines.extend(["---", "", "Generado automáticamente desde aprendizaje HSIL.", ""])
    out_path.write_text(frontmatter + "\n".join(body_lines), encoding="utf-8")
    return out_path


def _code_lines(lines: list[str]) -> set[int]:
    """Excluir ejemplos de código al localizar encabezados y enlaces del índice."""
    excluded = set()
    fence = None
    for i, line in enumerate(lines):
        if fence:
            excluded.add(i)
            if fence.fullmatch(line):
                fence = None
            continue
        opening = re.match(r"^ {0,3}(`{3,}(?!`)|~{3,})", line)
        if opening:
            marker = opening[1]
            if marker[0] == "`" and "`" in line[opening.end():]:
                continue
            fence = re.compile(rf" {{0,3}}{marker[0]}{{{len(marker)},}}[ \t]*")
            excluded.add(i)
    return excluded


def _update_index(new_paths: list[Path]):
    """Añadir nuevas entidades a index.md bajo el encabezado ## Entities."""
    lines = INDEX_FILE.read_text(encoding="utf-8").splitlines() if INDEX_FILE.exists() else []
    code = _code_lines(lines)
    for i, line in enumerate(lines):
        if i not in code and line == "## Entities":
            insert_at = i + 1
            break
    else:
        if lines:
            lines.append("")
        lines.append("## Entities")
        insert_at = len(lines)
    end = insert_at
    while end < len(lines):
        if end not in code and re.match(r"^\s*#{1,6}\s", lines[end]):
            break
        end += 1

    links = {}
    for path in new_paths:
        target = f"entities/{path.name}"
        links[target] = f"- [[{target}]] {path.stem.replace('-', ' ').title()}"

    # Insertar solo enlaces nuevos, sin separar los existentes de sus notas.
    positions = {}
    for i in range(insert_at, end):
        if i in code:
            continue
        match = re.match(r"^- \[\[([^\]|]+)(?:\|[^\]]*)?\]\]", lines[i])
        if match:
            positions[match[1]] = i

    additions = {}
    for target, link in links.items():
        if target in positions:
            insert_at = positions[target] + 1
            for i in range(insert_at, end):
                if i in code:
                    break
                if not lines[i].strip():
                    continue
                if not lines[i].startswith((" ", "\t")):
                    break
                insert_at = i + 1
        else:
            additions.setdefault(insert_at, []).append(link)
    for position in sorted(additions, reverse=True):
        lines[position:position] = additions[position]

    code = _code_lines(lines)
    for i, line in enumerate(lines):
        if i not in code and line.startswith("> Last updated:"):
            total = len([p for p in ENTITIES_DIR.glob("*.md") if p.is_file()])
            lines[i] = f"> Last updated: {datetime.date.today().isoformat()} | Total pages: {total}"
            break
    INDEX_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _log_wiki_action(added: int):
    """Añadir una entrada a wiki/log.md."""
    timestamp = datetime.datetime.now().isoformat()
    entry = f"## [{timestamp}] hsil2wiki | Entidades procesadas desde HSIL: {added}\n\n"
    with LOG_FILE_WIKI.open("a", encoding="utf-8") as f:
        f.write(entry)


def main():
    parser = argparse.ArgumentParser(description="Convertir aprendizajes HSIL en entidades de LLM Wiki.")
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Número de aprendizajes HSIL recientes a procesar (anula configuración).",
    )
    args = parser.parse_args()

    # Cargar configuración para obtener límite por defecto
    cfg_path = Path.home() / ".hermes" / "config.yaml"
    cfg = {}
    if cfg_path.exists():
        try:
            cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError) as exc:
            parser.error(f"No se pudo leer {cfg_path}: {exc}")
    if not isinstance(cfg, dict):
        parser.error("Se esperaba una configuración YAML con claves y valores.")
    hsil2wiki_cfg = cfg.get("hsil2wiki")
    if hsil2wiki_cfg is None:
        hsil2wiki_cfg = {}
    if not isinstance(hsil2wiki_cfg, dict):
        parser.error("Se esperaba una sección hsil2wiki con claves y valores.")
    limit = args.limit if args.limit is not None else hsil2wiki_cfg.get("max_learnings_per_run", 5)

    if type(limit) is not int or limit < 0:
        parser.error("El límite debe ser un entero no negativo.")

    ENTITIES_DIR.mkdir(parents=True, exist_ok=True)
    learnings = _load_recent_learnings(limit=limit)
    if not learnings:
        print("No se encontraron aprendizajes HSIL.")
        return

    created_paths = []
    failed = False
    for learning in learnings:
        try:
            p = _create_entity(learning)
            created_paths.append(p)
            print(f"Entidad: {p.relative_to(WIKI_PATH)}")
        except (OSError, TypeError, ValueError, AttributeError) as e:
            failed = True
            print(f"Falló al procesar aprendizaje {learning.get('timestamp')}: {e}")

    if created_paths:
        _update_index(created_paths)
        _log_wiki_action(len(created_paths))
        print(f"Entidades procesadas: {len(created_paths)}. Índice y registro actualizados.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
