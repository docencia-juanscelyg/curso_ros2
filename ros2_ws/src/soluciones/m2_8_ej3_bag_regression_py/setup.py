# setup.py de m2_8_ej3_bag_regression_py (solución 2.8, ejercicio 3).
# No instala ejecutables: el paquete solo contiene un test y su bag.
from setuptools import find_packages, setup

package_name = 'm2_8_ej3_bag_regression_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Solución 2.8 ej. 3: propiedades de seguridad sobre un bag real.',
    license='Apache-2.0',
    extras_require={'test': ['pytest']},
)
