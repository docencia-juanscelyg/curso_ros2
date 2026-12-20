# setup.py de m2_7_components_py (módulo 2.7). colcon lo ejecuta por nosotros.
from glob import glob

from setuptools import find_packages, setup

package_name = 'm2_7_components_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Los launch se instalan en share/<paquete>/launch para `ros2 launch`.
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Módulo 2.7: nodos en un mismo proceso con un executor (Python).',
    license='Apache-2.0',
    extras_require={'test': ['pytest']},
    entry_points={
        'console_scripts': [
            # Cada nodo por separado (un proceso cada uno)...
            'camera_sim = m2_7_components_py.camera_sim:main',
            'image_processor = m2_7_components_py.image_processor:main',
            # ...y los dos juntos en un solo proceso.
            'camera_pipeline = m2_7_components_py.camera_pipeline:main',
        ],
    },
)
