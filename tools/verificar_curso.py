#!/usr/bin/env python3
"""Comprueba los criterios de calidad del curso que no necesitan ROS en marcha.

Uso:  python3 tools/verificar_curso.py          (desde la raíz de curso_ros2)

Revisa:
  1. Páginas de módulo y de proyecto: barra de navegación al principio y al
     final, secciones de la plantilla en orden, al menos 2 diagramas Mermaid,
     y que cada ejercicio enlaza a su solución.
  2. Todas las páginas: sección «Para saber más» y marcas <!-- VERIFICAR URL -->.
  3. Paquetes: paridad Python/C++ (m<fase>_<módulo>_<tema>_py / _cpp), y que
     cada archivo de código tenga cabecera con un enlace a la documentación.
  4. Que no haya rastro de pixi, conda ni pip en el código ni en los comandos.

Complementa a tools/check_links.py (enlaces relativos) y no sustituye a
colcon build / colcon test. Solo usa la biblioteca estándar.
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
SRC = ROOT / 'ros2_ws' / 'src'

PLANTILLA = [
    '## Objetivos de aprendizaje',
    '## 1. El problema',
    '## 2. La solución',
    '## 3. Ejemplo guiado',
    '## 4. Inspección y depuración',
    '## 5. Errores frecuentes',
    '## 6. Ejercicios',
    '## 7. Resumen',
    '## 8. Para saber más',
]
# Paquetes que existen en un solo lenguaje, y por qué (lo explica su módulo).
SIN_PAREJA = {
    'm3_5_benchmark_interfaces': 'interfaces (.msg/.srv) comunes a los dos lenguajes',
}

problemas: list[str] = []


def problema(texto: str) -> None:
    problemas.append(texto)


def paginas_de_modulo() -> list[pathlib.Path]:
    """Módulos (x_y_*.md) y proyectos de las tres fases."""
    paginas = sorted(DOCS.glob('fase*/[0-9]_*.md'))
    paginas += sorted(DOCS.glob('fase*/proyecto_*.md'))
    return paginas


def revisar_modulo(pagina: pathlib.Path) -> None:
    rel = pagina.relative_to(ROOT)
    lineas = pagina.read_text(encoding='utf-8').splitlines()
    texto = '\n'.join(lineas)
    barra = [i for i, linea in enumerate(lineas) if '[🏠 Índice]' in linea]
    if not barra or barra[0] > 5:
        problema(f'{rel}: falta la barra de navegación al principio')
    if not barra or barra[-1] < len(lineas) - 4:
        problema(f'{rel}: falta la barra de navegación al final')
    # Secciones de la plantilla, en orden.
    posiciones = []
    for seccion in PLANTILLA:
        encontrada = [i for i, linea in enumerate(lineas) if linea.startswith(seccion)]
        if not encontrada:
            problema(f'{rel}: falta la sección «{seccion}»')
        else:
            posiciones.append(encontrada[0])
    if posiciones != sorted(posiciones):
        problema(f'{rel}: las secciones de la plantilla no están en orden')
    if pagina.name[0].isdigit():
        for sub in ('### 3.1 Python', '### 3.2 C++', '### 3.3 Comparativa'):
            if not any(linea.startswith(sub) for linea in lineas):
                problema(f'{rel}: falta la subsección «{sub}»')
    # Diagramas.
    diagramas = texto.count('```mermaid')
    if diagramas < 2:
        problema(f'{rel}: {diagramas} diagramas Mermaid (mínimo 2)')
    # Ejercicios: cada «**Ejercicio N...**» con un enlace a soluciones/.
    ejercicios = texto.split('## 6. Ejercicios', 1)[-1].split('## 7. Resumen', 1)[0]
    bloques = re.split(r'\n(?=\*\*Ejercicio|### Ejercicio)', ejercicios)
    bloques = [b for b in bloques if b.startswith(('**Ejercicio', '### Ejercicio'))]
    if not bloques:
        problema(f'{rel}: no se encuentran ejercicios numerados')
    for bloque in bloques:
        if 'soluciones/' not in bloque:
            titulo = bloque.splitlines()[0][:60]
            problema(f'{rel}: el ejercicio «{titulo}» no enlaza a su solución')
    if bloques and '<details>' not in ejercicios:
        problema(f'{rel}: los ejercicios no tienen pistas plegables (<details>)')


def revisar_paginas() -> int:
    todas = sorted(DOCS.rglob('*.md')) + [ROOT / 'README.md']
    for pagina in todas:
        rel = pagina.relative_to(ROOT)
        texto = pagina.read_text(encoding='utf-8')
        if not re.search(r'^##+ (\d+\. )?Para saber más', texto, re.M):
            problema(f'{rel}: falta la sección «Para saber más»')
        if 'VERIFICAR URL' in texto:
            problema(f'{rel}: {texto.count("VERIFICAR URL")} URL sin verificar')
    return len(todas)


def paquetes_del_curso() -> list[pathlib.Path]:
    return sorted(p.parent for p in SRC.rglob('package.xml') if 'externos' not in p.parts)


def revisar_paridad(paquetes: list[pathlib.Path]) -> None:
    nombres = {p.name for p in paquetes if p.parent == SRC}
    for nombre in sorted(nombres):
        m = re.fullmatch(r'(m\d+_\d+_\w+)_(py|cpp)', nombre)
        if m:
            otro = f'{m.group(1)}_{"cpp" if m.group(2) == "py" else "py"}'
            if otro not in nombres:
                problema(f'paridad: existe {nombre} pero no {otro}')
        elif nombre.startswith('m') and nombre not in SIN_PAREJA:
            problema(f'paridad: {nombre} no sigue m<fase>_<módulo>_<tema>_<py|cpp>')


def revisar_cabeceras(paquetes: list[pathlib.Path]) -> int:
    n = 0
    for paquete in paquetes:
        for archivo in paquete.rglob('*'):
            if archivo.suffix not in ('.py', '.cpp', '.hpp') or archivo.name in (
                    '__init__.py', 'setup.py') or 'test' in archivo.parts:
                continue
            n += 1
            cabecera = archivo.read_text(encoding='utf-8')[:4000]
            if 'http' not in cabecera:
                problema(f'{archivo.relative_to(ROOT)}: la cabecera no enlaza a la documentación')
    return n


def revisar_gestores() -> None:
    patron = re.compile(r'\b(pip3? install|pixi (install|run|add)|conda (install|create|activate))\b')
    revisar = [p for p in SRC.rglob('*') if p.is_file() and 'externos' not in p.parts
               and p.suffix in ('.py', '.txt', '.xml', '.sh', '.yml', '.yaml', '.toml', '')]
    revisar += list(DOCS.rglob('*.md')) + [ROOT / 'README.md']
    for archivo in revisar:
        try:
            texto = archivo.read_text(encoding='utf-8')
        except (UnicodeDecodeError, IsADirectoryError):
            continue
        en_mermaid = False
        for linea in texto.splitlines():
            # Los diagramas pueden mostrar pip o conda como lo que NO se hace.
            if linea.startswith('```'):
                en_mermaid = linea.startswith('```mermaid')
            if en_mermaid:
                continue
            # Se permite mencionarlos para decir que NO se usan.
            if patron.search(linea) and not re.search(r'\b(no|sin|prohibid|nunca)\b', linea, re.I):
                problema(f'{archivo.relative_to(ROOT)}: {linea.strip()[:90]}')
    for archivo in SRC.rglob('pixi.toml'):
        if 'externos' not in archivo.parts:
            problema(f'{archivo.relative_to(ROOT)}: archivo de pixi en un paquete del curso')


def main() -> None:
    modulos = paginas_de_modulo()
    for pagina in modulos:
        revisar_modulo(pagina)
    n_paginas = revisar_paginas()
    paquetes = paquetes_del_curso()
    revisar_paridad(paquetes)
    n_codigo = revisar_cabeceras(paquetes)
    revisar_gestores()
    print(f'Páginas de módulo y proyecto: {len(modulos)}')
    print(f'Páginas Markdown en total: {n_paginas}')
    print(f'Paquetes del curso: {len(paquetes)}; archivos de código revisados: {n_codigo}')
    for texto in problemas:
        print('  PROBLEMA:', texto)
    print(f'Problemas: {len(problemas)}')
    sys.exit(1 if problemas else 0)


if __name__ == '__main__':
    main()
