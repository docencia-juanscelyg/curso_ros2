# setup.py del módulo 2.2 (URDF y xacro, Python). Instala el nodo wheel_spinner
# y el launch que lo combina con robot_state_publisher y RViz.
from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'm2_2_urdf_xacro_py'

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
    description='Módulo 2.2: publicar /joint_states para mover curso_robot (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'wheel_spinner = m2_2_urdf_xacro_py.wheel_spinner:main',
        ],
    },
)
