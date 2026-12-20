#!/usr/bin/env python3
"""
Genera docs/capturas_pendientes.md a partir de las marcas del curso.

Busca en todos los .md las líneas con una imagen seguida de
``<!-- CAPTURA PENDIENTE: instrucciones -->`` cuyo archivo todavía no existe, y
escribe una tabla con la imagen, la página donde aparece y cómo obtenerla.
Cuando alguien añade el PNG, basta con volver a ejecutar este script para que
la captura desaparezca de la lista.

Uso (desde la raíz del curso)::

    python3 tools/list_pending_captures.py

Solo usa la biblioteca estándar de Python.
"""

import os
import pathlib
import re
import sys

IMG_RE = re.compile(r'!\[([^\]]*)\]\(([^)\s]+)\)\s*<!--\s*CAPTURA PENDIENTE:\s*(.*?)\s*-->')
HEADING_RE = re.compile(r'^(#{1,6})\s+(.*?)\s*$')

HEADER = """# Capturas pendientes

[⬅ Anterior](chuleta_comandos.md) | [🏠 Índice](../README.md)

Esta página lista las imágenes que el curso referencia pero que aún no existen. Cada una
está marcada en su página con `<!-- CAPTURA PENDIENTE: ... -->`. Para añadir una, guarda
el PNG con el nombre indicado y vuelve a generar esta lista con
`python3 tools/list_pending_captures.py`: la captura desaparecerá de ella.

Las capturas ya hechas se pueden regenerar a partir de los ejemplos reales con
`tools/capturas/run_caps.sh <nombre>` (`--list` muestra los disponibles). Las de
VS Code se hacen con una instancia aparte, con su propia configuración y sus propias
extensiones, sin tocar la de quien ejecuta el script.

> Archivo generado automáticamente. No lo edites a mano.

"""


def slugify(text: str) -> str:
    """Ancla de un encabezado, con la misma regla que tools/check_links.py."""
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = text.replace('`', '').strip().lower()
    text = ''.join(c for c in text if c.isalnum() or c in ' -_')
    return text.replace(' ', '-')


def main() -> int:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
    docs = root / 'docs'
    rows: dict[str, list[str]] = {}
    for md in sorted(root.rglob('*.md')):
        rel = md.relative_to(root)
        if {'build', 'install', 'log', 'externos'} & set(rel.parts) or md.name == 'capturas_pendientes.md':
            continue
        heading = ''
        in_code = False
        for line in md.read_text(encoding='utf-8').splitlines():
            if line.lstrip().startswith('```'):
                in_code = not in_code
                continue
            if in_code:
                continue
            h = HEADING_RE.match(line)
            if h:
                heading = h.group(2)
                continue
            for m in IMG_RE.finditer(line):
                img = (md.parent / m.group(2)).resolve()
                if img.exists():
                    continue
                img_rel = img.relative_to(root).as_posix()
                page = os.path.relpath(md, docs).replace(os.sep, '/')
                anchor = f'#{slugify(heading)}' if heading else ''
                title = md.read_text(encoding='utf-8').splitlines()[0].lstrip('# ').strip()
                how = m.group(3).replace('|', '\\|')
                in_docs = len(rel.parts) > 2 and rel.parts[0] == 'docs'
                section = rel.parts[1] if in_docs else 'otros'
                rows.setdefault(section, []).append(
                    f'| `{img_rel}` | [{title}]({page}{anchor}) | {how} |')
    out = [HEADER]
    total = sum(len(r) for r in rows.values())
    out.append(f'**Total: {total} capturas pendientes.**\n')
    names = {'00_preparacion': 'Módulo 0', 'fase1_basico': 'Fase 1',
             'fase2_intermedio': 'Fase 2', 'fase3_avanzado': 'Fase 3'}
    for section in sorted(rows):
        out.append(f'## {names.get(section, section)}\n')
        out.append('| Archivo | Página | Cómo obtenerla |')
        out.append('|---|---|---|')
        out.extend(rows[section])
        out.append('')
    out.append('## Para saber más\n')
    out.append('- [IDEs y depuración con VS Code](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/ROS-2-IDEs.html)')
    out.append('- [Introducción a rqt](https://docs.ros.org/en/rolling/Developer-Tools/Visualization/About-RQt.html)')
    out.append('- [Guía de usuario de RViz](https://docs.ros.org/en/rolling/Developer-Tools/Visualization/RViz/RViz-User-Guide/RViz-User-Guide.html)')
    out.append('- [Sensores en Gazebo](https://gazebosim.org/docs/latest/sensors/)')
    out.append('- Para regenerar las capturas ya hechas: `tools/capturas/run_caps.sh --list`.\n')
    out.append('[⬅ Anterior](chuleta_comandos.md) | [🏠 Índice](../README.md)\n')
    (docs / 'capturas_pendientes.md').write_text('\n'.join(out), encoding='utf-8')
    print(f'docs/capturas_pendientes.md: {total} capturas pendientes.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
