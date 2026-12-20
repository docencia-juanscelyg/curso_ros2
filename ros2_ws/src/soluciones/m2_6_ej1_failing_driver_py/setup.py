# setup.py: describe cómo instalar un paquete ament_python.
# colcon lo ejecuta por nosotros; nunca hay que llamar a "python setup.py install".
from setuptools import find_packages, setup

package_name = 'm2_6_ej1_failing_driver_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    # data_files: archivos que no son código Python y que deben instalarse:
    # el marcador del "resource index" (para que `ros2 run` encuentre el
    # paquete) y el package.xml son obligatorios en todo paquete ament_python.
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    # py.typed indica a mypy y a Pylance que el paquete tiene anotaciones de tipo.
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Solución 2.6 ej. 1: driver gestionado con fallo simulado (Python).',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # entry_points: cada línea crea un ejecutable para `ros2 run`.
    # ERROR TÍPICO: añadir un nodo y olvidar declararlo aquí ("No executable found").
    entry_points={
        'console_scripts': [
            'failing_driver = m2_6_ej1_failing_driver_py.failing_driver:main',
        ],
    },
)
