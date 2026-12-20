# setup.py (ament_python). Ver comentarios detallados en m0_0_hello_py/setup.py.
from setuptools import find_packages, setup

package_name = 'm1_8_ej3_distance_py'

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
    description='Solución del ejercicio 3 del módulo 1.8: distancia desde un bag (Python).',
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
            'bag_distance = m1_8_ej3_distance_py.bag_distance:main',
        ],
    },
)
