# setup.py de la solución del ejercicio 2 del módulo 3.8 (Python).
from setuptools import find_packages, setup

package_name = 'm3_8_ej2_scene_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Solución del ejercicio 2 del módulo 3.8: obstáculos en la escena (Python).',
    license='Apache-2.0',
    extras_require={'test': ['pytest']},
    entry_points={
        'console_scripts': [
            'scene_builder = m3_8_ej2_scene_py.scene_builder:main',
        ],
    },
)
