# setup.py: describe cómo instalar un paquete ament_python.
# colcon lo ejecuta por nosotros; nunca hay que llamar a "python setup.py install".
from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'm3_7_perception_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Los launch se instalan en share/<paquete>/launch, donde los busca `ros2 launch`.
        # ERROR TÍPICO: olvidar esta línea ("file ... was not found in the share directory").
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        # Configuración de RViz del módulo.
        # Configuración de RViz del módulo.
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*.rviz')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Módulo 3.7: detector por color con OpenCV y filtro de nubes de puntos (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # Cada entrada crea un ejecutable para `ros2 run <paquete> <ejecutable>`.
    entry_points={
        'console_scripts': [
            'image_processor = m3_7_perception_py.image_processor:main',
            'cloud_filter = m3_7_perception_py.cloud_filter:main',
        ],
    },
)
