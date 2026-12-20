# setup.py (ament_python). Ver comentarios detallados en m0_0_hello_py/setup.py.
from setuptools import find_packages, setup

package_name = 'm1_8_tools_py'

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
    description='Módulo 1.8: estadísticas de un bag de rosbag2 (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # Un programa que no es un nodo también se instala como ejecutable de
    # ROS 2: así se lanza con `ros2 run` igual que el resto.
    entry_points={
        'console_scripts': [
            'bag_stats = m1_8_tools_py.bag_stats:main',
        ],
    },
)
