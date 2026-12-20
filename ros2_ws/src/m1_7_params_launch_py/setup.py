# setup.py del ejemplo del módulo 1.7 (ament_python).
from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'm1_7_params_launch_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Instalamos los launch y los YAML en share/<paquete>/..., que es donde
        # los buscan `ros2 launch` y FindPackageShare.
        # ERROR TÍPICO: olvidar estas líneas. `ros2 launch` responde
        # "file 'sensors.launch.py' was not found in the share directory".
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Módulo 1.7: parámetros, YAML y launch (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'range_sensor = m1_7_params_launch_py.range_sensor:main',
            'obstacle_warner = m1_7_params_launch_py.obstacle_warner:main',
        ],
    },
)
