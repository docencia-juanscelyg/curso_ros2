# setup.py de m2_8_testing_py (módulo 2.8). colcon lo ejecuta por nosotros.
from glob import glob

from setuptools import find_packages, setup

package_name = 'm2_8_testing_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Módulo 2.8: tests unitarios, de integración y de regresión (Python).',
    license='Apache-2.0',
    # pytest es la dependencia de test; colcon test lo ejecuta sobre test/.
    extras_require={'test': ['pytest']},
    entry_points={
        'console_scripts': [
            'safety_filter_node = m2_8_testing_py.safety_filter_node:main',
        ],
    },
)
