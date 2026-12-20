# setup.py: describe cómo instalar un paquete ament_python.
# colcon lo ejecuta por nosotros; nunca hay que llamar a "python setup.py install".
from setuptools import find_packages, setup

package_name = 'm1_5_ej1_add_two_ints_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    # Archivos que no son código Python: el marcador del índice de paquetes
    # (para que `ros2 run` encuentre el paquete) y el propio package.xml.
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
    description='Solución 1.5 ej. 1: servicio de suma /add_two_ints (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # Cada línea crea un ejecutable para `ros2 run`: 'ejecutable = paquete.modulo:funcion'.
    # ERROR TÍPICO: crear un nodo nuevo y no declararlo aquí ("No executable found").
    entry_points={
        'console_scripts': [
            'add_two_ints_server = m1_5_ej1_add_two_ints_py.add_two_ints_server:main',
            'add_two_ints_client = m1_5_ej1_add_two_ints_py.add_two_ints_client:main',
        ],
    },
)
