# setup.py: describe cómo instalar un paquete ament_python.
# colcon lo ejecuta por nosotros; nunca hay que llamar a "python setup.py install".
from glob import glob

from setuptools import find_packages, setup

package_name = 'm3_10_performance_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    # Archivos obligatorios (marcador del índice y package.xml) y los launch.
    # ERROR TÍPICO: crear un launch y no instalarlo aquí; `ros2 launch` no lo encuentra.
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Módulo 3.10: medida de latencia, tracing y reproducibilidad (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # Cada entrada crea un ejecutable para `ros2 run <paquete> <ejecutable>`.
    entry_points={
        'console_scripts': [
            'latency_ping = m3_10_performance_py.latency_ping:main',
            'latency_pong = m3_10_performance_py.latency_pong:main',
            'latency_report = m3_10_performance_py.latency_report:main',
            'trace_callbacks = m3_10_performance_py.trace_callbacks:main',
        ],
    },
)
