"""
Solución del ejercicio 1 del módulo 2.3: otra posición y un obstáculo propio.

Qué hace:
1. Incluye la simulación común con el robot en la esquina inferior izquierda
   (x=-4.0, y=-3.0) mirando a 45° (yaw=0.785).
2. Inserta en el mundo, ya en marcha, el modelo ``models/red_barrel.sdf`` delante
   del robot (x=-2.5, y=-1.5), con ``ros_gz_sim create -file``.

Así se modifica el escenario sin copiar ni editar ``curso_world.sdf``.

Uso::

    ros2 launch m2_3_ej1_world extra_obstacle.launch.py
    ros2 launch m2_3_ej1_world extra_obstacle.launch.py gui:=false

Documentación:
    https://gazebosim.org/docs/latest/ros2_launch_gazebo/
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    """Incluye la simulación en otra posición y añade el bidón."""
    # ERROR TÍPICO: IncludeLaunchDescription NO crea un ámbito propio: los
    # launch_arguments que le pasamos (y los argumentos que declara el launch
    # incluido) quedan en el contexto de ESTE launch y pisan las
    # LaunchConfiguration del mismo nombre que usemos después. GroupAction
    # (scoped=True por defecto) encierra la inclusión en su propio ámbito.
    sim = GroupAction([
        IncludeLaunchDescription(
            PathJoinSubstitution(
                [FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
            # Lista de pares (nombre, valor): mypy la acepta, a diferencia de
            # dict.items() cuando se mezclan textos y sustituciones.
            launch_arguments=[
                ('gui', LaunchConfiguration('gui')),
                ('x', '-4.0'), ('y', '-3.0'), ('yaw', '0.785'),
            ],
        ),
    ])

    # create inserta un modelo en el mundo que ya está en marcha. -file admite
    # una ruta a un .sdf (o a un .urdf). Con -world se elige el mundo; si se
    # omite, create usa el único que hay.
    # ERROR TÍPICO: dos modelos con el mismo -name; Gazebo rechaza el segundo
    # («Entity named [...] already exists») salvo que se pase -allow_renaming.
    barrel = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-file', PathJoinSubstitution(
                [FindPackageShare('m2_3_ej1_world'), 'models', 'red_barrel.sdf']),
            '-name', 'red_barrel', '-x', '-2.5', '-y', '-1.5', '-z', '0.0',
        ],
        output='screen',
    )

    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true', description='Abrir Gazebo'),
        sim,
        barrel,
    ])
