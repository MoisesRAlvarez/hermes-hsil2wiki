"""Pruebas de integración del conversor con una wiki temporal."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "convert.py"


class ConversionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.log = self.home / ".hermes/hsil/log.jsonl"
        self.log.parent.mkdir(parents=True)
        self.wiki = self.home / "wiki"
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        self.env.pop("WIKI_PATH", None)

    def convert(self, *args, check=True):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            env=self.env,
            capture_output=True,
            text=True,
            check=check,
        )

    def write_entries(self, *entries):
        self.log.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")

    def test_complete_entry(self):
        self.write_entries({
            "timestamp": "2026-05-09T09:00:00",
            "wins": ['Trabajo: "proyecto"', "Ejercicio"],
            "losses": ["Gasto imprevisto"],
            "patterns": ["Mayor confianza"],
            "feature_request": "Añadir aviso",
        })
        self.convert()
        page, = (self.wiki / "entities").glob("*.md")
        self.assertTrue(page.name.startswith("2026-05-09-ganancia-trabajo-proyecto-"))
        _, header, body = page.read_text(encoding="utf-8").split("---\n", 2)
        metadata = yaml.safe_load(header)
        self.assertIn('Ganancia: Trabajo: "proyecto"', metadata["title"])
        self.assertEqual(metadata["sources"], ["hsil/log.jsonl"])
        self.assertCountEqual(metadata["tags"], [
            "aprendizaje", "hsil", "habito", "productividad", "salud", "mentalidad", "finanzas"
        ])
        self.assertIn('Ganancias:\n- Trabajo: "proyecto"\n- Ejercicio\n', body)
        self.assertIn("Pérdidas:\n- Gasto imprevisto\n", body)
        self.assertIn("Patrones:\n- Mayor confianza\n", body)
        self.assertIn("Solicitud de característica: Añadir aviso", body)
        self.assertIn(f"## Entities\n- [[entities/{page.name}]]", (self.wiki / "index.md").read_text())
        self.assertIn("Entidades procesadas desde HSIL: 1", (self.wiki / "log.md").read_text())

    def test_config_and_cli_precedence(self):
        self.env["WIKI_PATH"] = str(self.home / "custom")
        wiki = Path(self.env["WIKI_PATH"])
        wiki.mkdir()
        index = wiki / "index.md"
        index.write_text("# Wiki\n> Last updated: ayer\n## Entities\n- Manual\n## Archivo\n> Last updated: 2020\n")
        (self.home / ".hermes/config.yaml").write_text("hsil2wiki:\n  max_learnings_per_run: 1\n")
        self.write_entries(*({"timestamp": f"2026-05-0{day}"} for day in (2, 1, 3)))
        with self.log.open("a") as log:
            log.write("\nmalformed\nnull\n")
        self.convert()
        self.assertIn("2026-05-03", index.read_text())
        self.assertNotIn("2026-05-02", index.read_text())
        self.convert("--limit", "2")
        self.convert("--limit", "2")
        contents = index.read_text()
        self.assertEqual(contents.count("[[entities/"), 2)
        self.assertLess(contents.index("2026-05-03"), contents.index("2026-05-02"))
        self.assertIn("Total pages: 2", contents)
        self.assertIn("- Manual", contents)
        self.assertTrue(contents.endswith("> Last updated: 2020\n"))
        self.assertFalse(self.wiki.exists())

    def test_default_limit_and_order(self):
        self.write_entries(*({"timestamp": f"2026-05-0{day}"} for day in range(1, 7)))
        self.convert()
        links = (self.wiki / "index.md").read_text().splitlines()[1:]
        self.assertEqual(len(links), 5)
        for day, link in zip(range(6, 1, -1), links):
            self.assertIn(f"2026-05-0{day}", link)

    def test_reimport_preserves_custom_label_and_favorites(self):
        self.write_entries({"timestamp": "2026-05-09"})
        self.convert()
        index = self.wiki / "index.md"
        link = index.read_text().splitlines()[1]
        custom = link.split("]]")[0] + "]] Mi etiqueta"
        edited = f"## Entities\n{custom}\n\n## Favoritos\n{link}\n"
        index.write_text(edited)
        self.convert()
        self.assertEqual(index.read_text(), edited)

    def test_reimport_keeps_notes_with_their_page(self):
        self.write_entries({"timestamp": "2026-05-09"}, {"timestamp": "2026-05-10"})
        self.convert("--limit", "1")
        index = self.wiki / "index.md"
        annotated = index.read_text() + "\n  - Nota del 10 de mayo\n"
        index.write_text(annotated)
        self.convert()
        self.convert()
        self.assertTrue(index.read_text().startswith(annotated + "- [[entities/2026-05-09"))

    def test_new_links_stay_outside_code_blocks(self):
        self.write_entries({"timestamp": "2026-05-09"}, {"timestamp": "2026-05-10"})
        self.convert("--limit", "1")
        index = self.wiki / "index.md"
        example = "\n ```text\ncontenido\n ```\n"
        index.write_text(index.read_text() + example)
        self.convert()
        self.convert()
        links, block = index.read_text().split(example)
        self.assertEqual(links.count("[[entities/"), 2)
        self.assertEqual(block, "")

    def test_indented_code_is_not_a_fence(self):
        self.write_entries({"timestamp": "2026-05-09"})
        self.convert()
        index = self.wiki / "index.md"
        edited = "Introducción\u2028con separador\n\n    ```\n\n" + index.read_text()
        index.write_text(edited)
        self.convert()
        self.assertEqual(index.read_text(), edited)

    def test_index_with_nested_fence_and_indented_heading(self):
        self.write_entries({"timestamp": "2026-05-09"})
        self.convert()
        index = self.wiki / "index.md"
        link = index.read_text().splitlines()[1]
        edited = (
            "- Ejemplo\n  ```\n  texto\n    ```\n\n"
            "## Entities\n\n    ```\n    ## Ejemplo\n    ```\n\n"
            f"{link}\n"
        )
        index.write_text(edited)
        self.convert()
        self.assertEqual(index.read_text(), edited)

    def test_empty_config_section(self):
        (self.home / ".hermes/config.yaml").write_text("hsil2wiki:\n")
        self.write_entries({"timestamp": "2026-05-09"}, {"timestamp": "2026-05-10"})
        self.convert("--limit", "1")
        self.assertEqual(len(list((self.wiki / "entities").glob("*.md"))), 1)
        self.convert()
        self.assertEqual(len(list((self.wiki / "entities").glob("*.md"))), 2)

    def test_missing_log(self):
        self.assertIn("No se encontraron aprendizajes HSIL.", self.convert().stdout)
        self.assertFalse((self.wiki / "log.md").exists())

    def test_negative_limit(self):
        self.assertEqual(self.convert("--limit", "-1", check=False).returncode, 2)
