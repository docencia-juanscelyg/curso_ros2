# setup.py: describe cómo instalar un paquete ament_python.
# colcon lo ejecuta por nosotros; nunca hay que llamar a "python setup.py install".
from setuptools import find_packages, setup

package_name = 'm1_1_workspace_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    # data_files: archivos que no son código Python y que deben instalarse.
    # Los dos primeros son obligatorios en todo paquete ament_python:
    #  - el marcador en el "resource index" (para `ros2 pkg list` y `ros2 run`);
    #  - el propio package.xml.
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    # py.typed indica a mypy y a Pylance que el paquete tiene anotaciones de tipo.
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description=(
        'Módulo 1.1: nodo que muestra el share directory de los '
        'paquetes y las capas del entorno (Python).'
    ),
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # entry_points: cada línea crea un ejecutable que `ros2 run` puede lanzar.
    # Formato: 'nombre_ejecutable = paquete.modulo:funcion'.
    # ERROR TÍPICO: añadir un nodo nuevo y olvidar declararlo aquí;
    # `ros2 run` responde entonces "No executable found".
    entry_points={
        'console_scripts': [
            'workspace_info = m1_1_workspace_py.workspace_info:main',
        ],
    },
)
