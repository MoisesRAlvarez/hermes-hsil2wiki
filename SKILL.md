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

## Propósito
Leer el log HSIL (`~/.hermes/hsil/log.jsonl`), extraer los aprendizajes más relevantes (ganancias, pérdidas, patrones, solicitudes de características) y convertir cada uno en una **página de entidad** en la LLM Wiki (`~/wiki/entities/`).  
La skill también actualiza `~/wiki/index.md` (agregando la nueva entidad bajo la sección *Entidades*) y añade un registro a `~/wiki/log.md`.

## Cómo funciona
1. **Cargar** el log HSIL (líneas JSONL).  
2. **Seleccionar** los top N aprendizajes por recencia (configurable vía `max_learnings_per_run`).  
3. Para cada aprendizaje, crear un archivo markdown:
   - Nombre del archivo: `<AAAA-MM-DD>-<titulo-slugificado>-<hash-corto>.md`  
   - Frontmatter incluye: `title`, `created`, `updated`, `type: entity`, `tags`, `sources` (apuntando a la entrada del log HSIL), `confidence`.  
   - Cuerpo: un resumen legible del aprendizaje (ganancias/pérdidas/patrones/solicitud de característica) y una nota corta de que fue generado automáticamente desde HSIL.  
4. **Actualizar** el índice de la wiki (`index.md`) para que la nueva entidad aparezca bajo el encabezado **Entidades**.  
5. **Añadir** una entrada de log a `wiki/log.md` documentando la ingestión.  

## Configuración
Añade lo siguiente a `~/.hermes/config.yaml` (ajusta los valores como gustes):

yaml
hsil2wiki:
  enabled: true
  max_learnings_per_run: 5   # cuántos de las entradas HSIL más recientes convertir en cada ejecución
  wiki_path: ~/wiki          # raíz de tu LLM Wiki (por defecto si no se establece)

## Uso
- **Manual**: `hermes run hsil2wiki`  
- **Automático**: añade un trabajo cron que se ejecute después del análisis HSIL (ej. `0 22 * * *`) para mantener la wiki sincronizada con los últimos aprendizajes.

## Scripts
- `convert.py` – lógica principal de conversión.  
- `utils.py` – funciones auxiliares para slugging, frontmatter, actualización de índice y logging.

## Dependencias
- Solo la biblioteca estándar de Python (usa `pathlib`, `json`, `datetime`, `hashlib`).  
- No se requieren paquetes externos.

## Ejemplo
Después de que HSIL capturara una sesión:

json
{
  "timestamp": "2026-05-09T23:12:04.123456",
  "wins": ["Completé un bloque de trabajo profundo de 30 min", "Logré inbox zero"],
  "losses": ["Perdí la meditación", "Pasé 20 min en Instagram"],
  "patterns": ["El tiempo en pantalla por la noche reduce la calidad del sueño"],
  "feature_request": "Crear un recordatorio automático de 'hora de dormir' que atenúe las luces y deshabilite notificaciones a las 21:30"
}

Ejecutar la skill creará cuatro archivos de entidad en `~/wiki/entities/` como:

- `2026-05-09-ganancia-completado-el-bloque-de-trabajo-profundo-perdida-ninguna-identif-3654c5.md`  
- `2026-05-09-perdida-perdi-la-meditacion-patron-tiempo-en-pantalla-por-la-noche-...`  
- etc.

Cada archivo enlazará a conceptos relevantes (ej. `[[seguimiento-de-habitos]]`, `[[productividad]]`) y aparecerá en el índice.

## Extensión
- Reemplaza la selección simple basada en recencia con un mecanismo de puntuación (ej. impacto de palabras clave, confianza).  
- Añade enlazado automático a conceptos existentes de la wiki vía coincidencia de etiquetas.  
- Genera páginas de comparación que agrupen ganancias vs pérdidas para un período dado.