# setup.py de la solución de los ejercicios 1 a 3 del módulo 2.2. Paquete de
# datos: no tiene código Python propio (packages=[]); instala el URDF, el
# xacro, el launch y la configuración de RViz en share/.
from glob import glob
import os

from setuptools import setup

package_name = 'm2_2_ej1_simple_robot'

setup(
    name=package_name,
    version='0.1.0',
    packages=[],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'urdf'), glob('urdf/*')),
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*.rviz')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Solución de los ejercicios 1 a 3 del módulo 2.2: URDF y xacro a mano.',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
)
