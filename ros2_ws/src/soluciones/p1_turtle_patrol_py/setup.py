# setup.py del proyecto P1 (versión Python).
from glob import glob

from setuptools import find_packages, setup

package_name = 'p1_turtle_patrol_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Launch y configuración: se instalan en share/<paquete>/ para que
        # `ros2 launch` y get_package_share_directory() los encuentren.
        # ERROR TÍPICO: olvidar estas líneas; `ros2 launch` responde
        # "file 'patrol.launch.py' was not found".
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Proyecto P1: tortuga patrullera (solución de referencia en Python).',
    license='Apache-2.0',
    extras_require={'test': ['pytest']},
    entry_points={
        'console_scripts': [
            'goto_server = p1_turtle_patrol_py.goto_server:main',
            'patrol_controller = p1_turtle_patrol_py.patrol_controller:main',
        ],
    },
)
