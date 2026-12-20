"""
Solución del reto (ejercicio 3) del módulo 1.7: dos tortugas con namespaces.

- Dos simuladores ``turtlesim_node`` (nodo ``sim``) en los namespaces
  ``turtlesim1`` y ``turtlesim2``, con colores distintos leídos del YAML.
- El nodo ``mimic`` lee la pose de la primera tortuga y envía velocidades a la
  segunda, que imita sus movimientos. Sus topics se conectan con remapeos.

Uso::

    ros2 launch m1_7_ej2_launch_yaml two_turtles.launch.py
    # en otra terminal, mueve la tortuga 1:
    ros2 run turtlesim turtle_teleop_key --ros-args -r __ns:=/turtlesim1

Documentación: https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html
"""

from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Describe los dos simuladores y el nodo mimic."""
    params_file = PathJoinSubstitution(
        [FindPackageShare('m1_7_ej2_launch_yaml'), 'config', 'two_turtles.yaml'])

    # El mismo ejecutable dos veces: el namespace evita que choquen los nombres
    # de nodos (/turtlesim1/sim y /turtlesim2/sim) y de topics
    # (/turtlesim1/turtle1/pose y /turtlesim2/turtle1/pose).
    sims = [
        Node(
            package='turtlesim',
            executable='turtlesim_node',
            namespace=ns,
            name='sim',
            parameters=[params_file],
            output='screen',
        )
        for ns in ('turtlesim1', 'turtlesim2')
    ]

    # mimic se suscribe a input/pose y publica en output/cmd_vel. Los remapeos
    # conectan esos nombres con las tortugas. Le damos el nombre 'mimic' (por
    # defecto se llama 'turtle_mimic').
    # ERROR TÍPICO: invertir la tupla. El orden es (nombre_original,
    # nombre_nuevo); al revés, la regla no coincide con ningún topic del nodo y
    # no ocurre nada, sin ningún error. Compruébalo con `ros2 node info /mimic`.
    mimic = Node(
        package='turtlesim',
        executable='mimic',
        name='mimic',
        remappings=[
            ('/input/pose', '/turtlesim1/turtle1/pose'),
            ('/output/cmd_vel', '/turtlesim2/turtle1/cmd_vel'),
        ],
        output='screen',
    )

    return LaunchDescription(sims + [mimic])
