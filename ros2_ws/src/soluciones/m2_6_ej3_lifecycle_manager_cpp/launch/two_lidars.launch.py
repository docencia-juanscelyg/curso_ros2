"""
Dos lidar_driver gestionados y un lifecycle_manager que los arranca en orden.

Qué hace
--------
- ``front_lidar`` y ``rear_lidar``: dos instancias del ``lidar_driver`` del
  módulo 2.6 (Python), cada una con su nombre, su frame y su topic.
- ``lifecycle_manager``: espera a los dos, los configura (front, rear) y
  después los activa (front, rear). Al terminar sale; los lidar siguen activos.

Los lidar se lanzan con ``Node`` y no con ``LifecycleNode``: aquí las
transiciones las pide nuestro gestor, no launch.

Uso::

    ros2 launch m2_6_ej3_lifecycle_manager_cpp two_lidars.launch.py

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html
"""

from launch import LaunchDescription
from launch_ros.actions import Node


def lidar(name: str) -> Node:
    """Crea un lidar_driver con nombre, frame y topic propios."""
    return Node(
        package='m2_6_lifecycle_cpp',
        executable='lidar_driver',
        # name renombra el nodo: sus servicios pasan a ser /<name>/change_state...
        name=name,
        parameters=[{'frame_id': f'{name}_link'}],
        # Cada lidar publica en su propio topic: /front_lidar/scan, /rear_lidar/scan.
        # ERROR TÍPICO: dejar los dos en /scan; RViz mezclaría los barridos.
        remappings=[('scan', f'{name}/scan')],
        output='screen',
    )


def generate_launch_description() -> LaunchDescription:
    """Describe los dos lidar y el gestor."""
    manager = Node(
        package='m2_6_ej3_lifecycle_manager_cpp',
        executable='lifecycle_manager',
        # El orden de la lista es el orden de arranque.
        parameters=[{'node_names': ['front_lidar', 'rear_lidar']}],
        output='screen',
    )
    return LaunchDescription([lidar('front_lidar'), lidar('rear_lidar'), manager])
