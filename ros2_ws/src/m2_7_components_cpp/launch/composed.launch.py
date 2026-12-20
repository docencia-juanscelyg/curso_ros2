"""
Carga camera_sim e image_processor en UN contenedor (un solo proceso).

Qué arranca:
- ``component_container``: un proceso vacío con un executor que espera
  componentes. Aquí se le pasan dos al arrancar (ComposableNode).
- Con ``intra_process:=true`` (por defecto) cada componente recibe
  ``use_intra_process_comms: True`` y las imágenes viajan sin copiarse.
  Con ``intra_process:=false`` comparten proceso, pero los mensajes siguen
  pasando por el middleware (serialización y copia).

Uso::

    ros2 launch m2_7_components_cpp composed.launch.py
    ros2 launch m2_7_components_cpp composed.launch.py intra_process:=false

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Launching-composable-nodes.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import ComposableNodeContainer
from launch_ros.descriptions import ComposableNode
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    """Describe un contenedor con la cámara y el procesador."""
    # ParameterValue(value_type=bool) convierte el texto 'true'/'false' del
    # argumento en un booleano de verdad.
    # ERROR TÍPICO: pasar la opción como parameters=[...]; use_intra_process_comms
    # NO es un parámetro del nodo sino una opción de NodeOptions, y va en
    # extra_arguments.
    intra = ParameterValue(LaunchConfiguration('intra_process'), value_type=bool)

    container = ComposableNodeContainer(
        name='camera_container',
        namespace='',
        package='rclcpp_components',
        executable='component_container',
        composable_node_descriptions=[
            ComposableNode(
                package='m2_7_components_cpp',
                plugin='m2_7_components_cpp::CameraSim',
                name='camera_sim',
                extra_arguments=[{'use_intra_process_comms': intra}],
            ),
            ComposableNode(
                package='m2_7_components_cpp',
                plugin='m2_7_components_cpp::ImageProcessor',
                name='image_processor',
                extra_arguments=[{'use_intra_process_comms': intra}],
            ),
        ],
        output='screen',
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'intra_process', default_value='true',
            description='Activar la comunicación intra-proceso (cero-copia)'),
        container,
    ])
