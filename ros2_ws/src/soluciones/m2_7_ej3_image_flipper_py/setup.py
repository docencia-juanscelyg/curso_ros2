# setup.py de m2_7_ej3_image_flipper_py (solución 2.7, ejercicio 3).
from setuptools import find_packages, setup

package_name = 'm2_7_ej3_image_flipper_py'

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
    description='Solución 2.7 ej. 3: volteo de imágenes y cadena de tres nodos en un proceso.',
    license='Apache-2.0',
    extras_require={'test': ['pytest']},
    entry_points={
        'console_scripts': [
            'image_flipper = m2_7_ej3_image_flipper_py.image_flipper:main',
            'flip_pipeline = m2_7_ej3_image_flipper_py.flip_pipeline:main',
        ],
    },
)
