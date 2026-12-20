#!/usr/bin/env python3
"""
Fusiona los compile_commands.json de cada paquete en uno solo.

Por qué hace falta
------------------
Con ``--cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON`` colcon genera un
``compile_commands.json`` por paquete, en ``build/<paquete>/``. La extensión
C/C++ de VS Code solo admite un archivo, así que los fusionamos en
``build/compile_commands.json``, que es la ruta configurada en
``.vscode/settings.json``.

Uso (lo invoca la tarea "colcon: build")::

    python3 ../tools/merge_compile_commands.py build

Solo usa la biblioteca estándar de Python: no añade dependencias.
"""

import json
import pathlib
import sys


def main() -> int:
    build_dir = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'build')
    if not build_dir.is_dir():
        print(f'No existe {build_dir}: compila primero el workspace.')
        return 1
    merged = []
    # Cada subdirectorio de build/ es un paquete; solo los C++ tienen el archivo.
    for cc in sorted(build_dir.glob('*/compile_commands.json')):
        merged.extend(json.loads(cc.read_text(encoding='utf-8')))
    out = build_dir / 'compile_commands.json'
    out.write_text(json.dumps(merged, indent=2), encoding='utf-8')
    print(f'{out}: {len(merged)} unidades de compilación fusionadas.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
