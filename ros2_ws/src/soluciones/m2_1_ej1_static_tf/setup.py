# setup.py de la solución del ejercicio 1 del módulo 2.1. Paquete solo de
# launch: no tiene código Python propio (packages=[]), solo instala el launch.
from glob import glob
import os

from setuptools import setup

package_name = 'm2_1_ej1_static_tf'

setup(
    name=package_name,
    version='0.1.0',
    packages=[],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Solución del ejercicio 1 del módulo 2.1: TF estática del láser en un launch.',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
)
