# setup.py: describe cómo instalar un paquete ament_python.
# colcon lo ejecuta por nosotros; nunca hay que llamar a "python setup.py install".
from glob import glob

from setuptools import find_packages, setup

package_name = 'm3_8_moveit_py'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    # Archivos obligatorios, los launch (con prbt_params.py, que importan) y
    # la configuración de MoveItPy.
    # ERROR TÍPICO: instalar solo '*.launch.py' y olvidar prbt_params.py: el
    # launch falla con «ModuleNotFoundError: No module named 'prbt_params'».
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', glob('launch/*.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml') + glob('config/*.rviz')),
    ],
    package_data={'': ['py.typed']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Juan S. Cely G.',
    maintainer_email='juanscelyg@gmail.com',
    description='Módulo 3.8: planificar y ejecutar con MoveIt 2 (moveit_py) sobre el brazo PRBT.',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    # Cada entrada crea un ejecutable para `ros2 run <paquete> <ejecutable>`.
    entry_points={
        'console_scripts': [
            'moveit_demo = m3_8_moveit_py.moveit_demo:main',
        ],
    },
)
