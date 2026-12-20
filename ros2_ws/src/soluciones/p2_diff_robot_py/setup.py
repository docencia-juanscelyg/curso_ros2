# setup.py del proyecto P2 (ament_python).
# data_files instala en share/ lo que no es código Python: el marcador del
# índice de paquetes, package.xml, los launch, el YAML y la configuración de RViz.
# entry_points crea los ejecutables que encuentra `ros2 run`.
from glob import glob

from setuptools import find_packages, setup

package_name = 'p2_diff_robot_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
        ('share/' + package_name + '/rviz', glob('rviz/*.rviz')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Proyecto P2: robot diferencial simulado (solución de referencia en Python).',
    license='Apache-2.0',
    extras_require={'test': ['pytest']},
    entry_points={
        'console_scripts': [
            'collision_guard = p2_diff_robot_py.collision_guard:main',
            'obstacle_tracker = p2_diff_robot_py.obstacle_tracker:main',
        ],
    },
)
