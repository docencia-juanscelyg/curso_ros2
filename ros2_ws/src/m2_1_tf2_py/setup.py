# setup.py del módulo 2.1 (TF2, Python). Ver m0_0_hello_py para el detalle de
# cada campo. Aquí, además del código, se instalan el launch y la configuración
# de RViz en share/m2_1_tf2_py/ para que `ros2 launch` los encuentre.
from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'm2_1_tf2_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # ERROR TÍPICO: crear un launch y no instalarlo; `ros2 launch` responde
        # "file 'tf2_demo.launch.py' was not found in the share directory".
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*.rviz')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Módulo 2.1: difundir y usar transformaciones con tf2 (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'frame_broadcaster = m2_1_tf2_py.frame_broadcaster:main',
            'point_transformer = m2_1_tf2_py.point_transformer:main',
        ],
    },
)
