# Paquete de soluciones de los ejercicios 2 y 3 del módulo 1.7.
# No contiene nodos propios: solo launch files y YAML, que se instalan en share/.
from glob import glob
import os

from setuptools import setup

package_name = 'm1_7_ej2_launch_yaml'

setup(
    name=package_name,
    version='0.1.0',
    packages=[],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Soluciones de los ejercicios 2 y 3 del módulo 1.7 (launch y YAML).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
)
