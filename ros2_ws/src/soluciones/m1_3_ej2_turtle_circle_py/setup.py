# setup.py: describe cómo instalar un paquete ament_python.
# colcon lo ejecuta por nosotros; nunca hay que llamar a "python setup.py install".
from setuptools import find_packages, setup

package_name = 'm1_3_ej2_turtle_circle_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    # Archivos obligatorios: marcador del índice de paquetes y package.xml.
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
    description='Solución 1.3 ej. 2: tortuga en círculo (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # Cada entrada crea un ejecutable para `ros2 run <paquete> <ejecutable>`.
    # ERROR TÍPICO: crear un nodo nuevo y no declararlo aquí ("No executable found").
    entry_points={
        'console_scripts': [
            'turtle_circle = m1_3_ej2_turtle_circle_py.turtle_circle:main',
        ],
    },
)
