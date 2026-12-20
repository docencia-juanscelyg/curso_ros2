# setup.py de la solución del ejercicio 2 del módulo 2.1 (tortuga perseguidora).
from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'm2_1_ej2_turtle_chaser_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Solución del ejercicio 2 del módulo 2.1: tortuga perseguidora con tf2 (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'turtle_tf_broadcaster = m2_1_ej2_turtle_chaser_py.turtle_tf_broadcaster:main',
            'turtle_chaser = m2_1_ej2_turtle_chaser_py.turtle_chaser:main',
        ],
    },
)
