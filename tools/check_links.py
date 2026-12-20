#!/usr/bin/env python3
"""
Comprueba los enlaces relativos de todos los .md del curso.

Para cada enlace ``[texto](ruta#ancla)`` o imagen ``![alt](ruta)`` que no sea
una URL externa, verifica que:

1. el archivo o directorio de destino existe;
2. si hay ``#ancla``, existe un encabezado en el destino que genera esa ancla
   (con la misma regla que GitHub y la vista previa de VS Code).

Las imágenes marcadas con ``<!-- CAPTURA PENDIENTE ... -->`` en la misma línea
se listan aparte: todavía no existen, pero están documentadas.

Uso::

    python3 tools/check_links.py [raíz_del_curso]

Solo usa la biblioteca estándar de Python.
"""

import pathlib
import re
import sys

LINK_RE = re.compile(r'(!?)\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
HEADING_RE = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
# externos: código de terceros clonado con fase3.repos (no es documentación del curso).
SKIP_DIRS = {'build', 'install', 'log', '.git', 'externos'}


def slugify(text: str) -> str:
    """Genera el ancla de un encabezado como lo hace GitHub."""
    text = re.sub(r'<[^>]+>', '', text)            # quita etiquetas HTML
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text)  # [txt](url) -> txt
    text = text.replace('`', '').strip().lower()
    # Conserva letras/dígitos Unicode, '_', '-' y espacios; elimina el resto.
    text = ''.join(c for c in text if c.isalnum() or c in ' -_')
    return text.replace(' ', '-')


def anchors_of(md: pathlib.Path) -> set[str]:
    """Devuelve el conjunto de anclas que genera un archivo Markdown."""
    result: set[str] = set()
    seen: dict[str, int] = {}
    in_code = False
    for line in md.read_text(encoding='utf-8').splitlines():
        if line.lstrip().startswith('```'):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = HEADING_RE.match(line)
        if not m:
            continue
        slug = slugify(m.group(2))
        n = seen.get(slug, 0)
        result.add(slug if n == 0 else f'{slug}-{n}')
        seen[slug] = n + 1
    # Anclas HTML explícitas: <a id="..."> o <a name="...">
    for m in re.finditer(r'<a\s+(?:id|name)="([^"]+)"', md.read_text(encoding='utf-8')):
        result.add(m.group(1))
    return result


def main() -> int:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
    errors, pending, total = [], [], 0
    cache: dict[pathlib.Path, set[str]] = {}
    for md in sorted(root.rglob('*.md')):
        if SKIP_DIRS & set(md.relative_to(root).parts):
            continue
        in_code = False
        for lineno, line in enumerate(md.read_text(encoding='utf-8').splitlines(), 1):
            if line.lstrip().startswith('```'):
                in_code = not in_code
                continue
            if in_code:
                continue
            for m in LINK_RE.finditer(line):
                is_img, target = m.group(1), m.group(3)
                if re.match(r'^[a-z]+:', target) or target.startswith('//'):
                    continue  # URL externa (http, https, mailto...)
                total += 1
                path_part, _, anchor = target.partition('#')
                dest = (md.parent / path_part).resolve() if path_part else md
                where = f'{md.relative_to(root)}:{lineno}'
                if not dest.exists():
                    if is_img and 'CAPTURA PENDIENTE' in line:
                        pending.append(f'{where}: {target}')
                    else:
                        errors.append(f'{where}: no existe -> {target}')
                    continue
                if anchor and dest.suffix == '.md':
                    if dest not in cache:
                        cache[dest] = anchors_of(dest)
                    if anchor not in cache[dest]:
                        errors.append(f'{where}: ancla inexistente -> {target}')
    print(f'Enlaces relativos revisados: {total}')
    print(f'Capturas pendientes (documentadas): {len(pending)}')
    for e in errors:
        print('ERROR', e)
    print(f'Errores: {len(errors)}')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
