# setup.py: describe cómo instalar un paquete ament_python.
# colcon lo ejecuta por nosotros; nunca hay que llamar a "python setup.py install".
from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'p3_autonomous_nav_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Launch y configuración del experimento, en share/<paquete>/.
        # ERROR TÍPICO: olvidar estas líneas ("file ... was not found in the share directory").
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Proyecto final P3: patrulla autónoma con Nav2 o EasyNav (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # Cada entrada crea un ejecutable para `ros2 run <paquete> <ejecutable>`.
    entry_points={
        'console_scripts': [
            'patrol_manager = p3_autonomous_nav_py.patrol_manager:main',
        ],
    },
)
