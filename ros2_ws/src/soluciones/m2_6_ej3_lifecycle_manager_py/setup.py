# setup.py: describe cómo instalar un paquete ament_python.
# colcon lo ejecuta por nosotros; nunca hay que llamar a "python setup.py install".
from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'm2_6_ej3_lifecycle_manager_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    # data_files: archivos que no son código Python y que deben instalarse:
    # el marcador del "resource index" (para que `ros2 run` encuentre el
    # paquete) y el package.xml son obligatorios en todo paquete ament_python.
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Instalamos los launch en share/<paquete>/launch, donde los busca
        # `ros2 launch`.
        # ERROR TÍPICO: olvidar esta línea; `ros2 launch` responde que el
        # archivo no está en el directorio share.
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    # py.typed indica a mypy y a Pylance que el paquete tiene anotaciones de tipo.
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Solución 2.6 ej. 3: gestor de ciclo de vida propio (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # entry_points: cada línea crea un ejecutable para `ros2 run`.
    # ERROR TÍPICO: añadir un nodo y olvidar declararlo aquí ("No executable found").
    entry_points={
        'console_scripts': [
            'lifecycle_manager = m2_6_ej3_lifecycle_manager_py.lifecycle_manager:main',
        ],
    },
)
