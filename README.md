# hermes-hsil2wiki

Convierte los aprendizajes recientes del registro HSIL de Hermes en páginas Markdown para una LLM Wiki. Cada registro reúne en una sola página las ganancias, las pérdidas, los patrones y la solicitud de característica. El conversor añade metadatos YAML, asigna etiquetas por palabras clave y actualiza el índice y el historial de la wiki.

## Instalación

Necesitas Git, Python 3.10 o posterior con `venv`, PyYAML y markdown-it-py. Los comandos usan Bash y se probaron con Python 3.10.12.

```bash
git clone https://github.com/MoisesRAlvarez/hermes-hsil2wiki.git
cd hermes-hsil2wiki
python3 -m venv .venv
source .venv/bin/activate
python -m pip install 'PyYAML>=6,<7' 'markdown-it-py>=4,<5'
```

Ejecuta los ejemplos desde la raíz del repositorio con el entorno virtual activo.

## Probar con datos de ejemplo

Este ejemplo crea un directorio temporal para el registro y la wiki. La primera ejecución selecciona el aprendizaje más reciente. La segunda procesa los dos disponibles.

```bash
demo=$(mktemp -d)
mkdir -p "$demo/.hermes/hsil"
cat > "$demo/.hermes/hsil/log.jsonl" <<'JSONL'
{"timestamp":"2026-05-09T08:00:00","wins":["Lectura diaria"]}
{"timestamp":"2026-05-10T09:00:00","wins":["Trabajo profundo"],"patterns":["Mayor enfoque"]}
JSONL
HOME="$demo" WIKI_PATH="$demo/wiki" python scripts/convert.py --limit 1
cat "$demo/wiki/index.md"
HOME="$demo" WIKI_PATH="$demo/wiki" python scripts/convert.py
```

La primera ejecución imprime lo siguiente antes de consultar el índice.

```text
Entidad: entities/2026-05-10-ganancia-trabajo-profundo-patr-n-mayor-enfoque-b549cb.md
Entidades procesadas: 1. Índice y registro actualizados.
```

La página incluye las etiquetas `aprendizaje`, `hsil` y `productividad`. Al terminar la segunda ejecución, el índice contiene dos enlaces, uno por página.

## Uso con Hermes

El script lee `~/.hermes/hsil/log.jsonl` en UTF-8. Cada línea debe contener un objeto JSON. Usa `timestamp` en formato ISO 8601 con una zona horaria uniforme, ya que el orden se calcula comparando el texto de las fechas. Los campos `wins`, `losses` y `patterns` son listas de cadenas y `feature_request` es una cadena. Puedes omitir los campos sin contenido.

El conversor ignora las líneas vacías y el JSON mal formado. Si falta el registro o la selección está vacía, muestra `No se encontraron aprendizajes HSIL.`.

```bash
# Procesar hasta cinco registros con la configuración predeterminada
python scripts/convert.py

# Elegir otro destino y procesar solo el registro más reciente
WIKI_PATH="$HOME/wiki-personal" python scripts/convert.py --limit 1
```

Para cambiar el límite predeterminado, añade esta sección a `~/.hermes/config.yaml`. La opción `--limit` tiene prioridad y acepta enteros no negativos.

```yaml
hsil2wiki:
  max_learnings_per_run: 5
```

### Archivos generados

La raíz de salida es `~/wiki` o el directorio indicado por `WIKI_PATH`.

- `entities/` contiene las páginas. El nombre combina la fecha, una versión simplificada del título y un identificador corto del contenido. Repetir la conversión de un registro con la misma fecha y contenido sobrescribe su página, incluidas las ediciones manuales.
- `index.md` reúne los enlaces bajo `## Entities`. El script crea el índice y la sección si faltan, y evita repetir los enlaces generados.
- `log.md` registra la fecha y la cantidad de registros procesados en cada ejecución que escribe páginas.

## Pruebas

```bash
python -m unittest discover -s tests -v
```

Las pruebas ejecutan la interfaz de línea de comandos en directorios temporales y comprueban las páginas, los metadatos, el índice, el historial y los límites de selección.

## Estructura

| Ruta | Contenido |
| --- | --- |
| `scripts/convert.py` | Lectura del registro, selección y escritura de la wiki |
| `scripts/utils.py` | Módulo reservado para futuras utilidades |
| `tests/test_convert.py` | Pruebas de integración |
| `SKILL.md` | Descripción de la integración con Hermes |
| `CHANGELOG.md` | Historial de cambios |
| `LICENSE` | Licencia MIT |
