# Paquete de solución del ejercicio 1 del módulo 2.3.
# No contiene nodos propios: un launch y un modelo SDF, que se instalan en share/.
from glob import glob
import os

from setuptools import setup

package_name = 'm2_3_ej1_world'

setup(
    name=package_name,
    version='0.1.0',
    packages=[],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'models'), glob('models/*.sdf')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description=('Solución del ejercicio 1 del módulo 2.3: '
                 'robot en otra posición y obstáculo propio.'),
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
)
