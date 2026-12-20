"""
Cadena cámara → volteo → procesado en UN contenedor (solución 2.7, ej. 3).

Qué arranca:
- camera_sim (de m2_7_components_cpp) publica en /image_raw.
- image_flipper (de este paquete) voltea y publica en /image_flipped.
- image_processor (de m2_7_components_cpp), remapeado para escuchar
  /image_flipped en lugar de /image_raw.
Con ``intra_process:=true`` (por defecto) la misma imagen recorre las tres
etapas sin copiarse: la dirección de memoria de los logs es la misma.

Uso::

    ros2 launch m2_7_ej3_image_flipper_cpp flip_chain.launch.py
    ros2 launch m2_7_ej3_image_flipper_cpp flip_chain.launch.py intra_process:=false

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
    """Describe un contenedor con tres componentes encadenados."""
    # use_intra_process_comms va en extra_arguments (es una opción de
    # NodeOptions), no en parameters.
    intra = [{'use_intra_process_comms':
              ParameterValue(LaunchConfiguration('intra_process'), value_type=bool)}]

    container = ComposableNodeContainer(
        name='flip_container',
        namespace='',
        package='rclcpp_components',
        executable='component_container',
        composable_node_descriptions=[
            ComposableNode(
                package='m2_7_components_cpp',
                plugin='m2_7_components_cpp::CameraSim',
                name='camera_sim',
                extra_arguments=intra),
            ComposableNode(
                package='m2_7_ej3_image_flipper_cpp',
                plugin='m2_7_ej3_image_flipper_cpp::ImageFlipper',
                name='image_flipper',
                extra_arguments=intra),
            ComposableNode(
                package='m2_7_components_cpp',
                plugin='m2_7_components_cpp::ImageProcessor',
                name='image_processor',
                # ERROR TÍPICO: olvidar el remapeo; el procesador seguiría
                # leyendo la imagen sin voltear de /image_raw.
                remappings=[('image_raw', 'image_flipped')],
                extra_arguments=intra),
        ],
        output='screen',
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'intra_process', default_value='true',
            description='Activar la comunicación intra-proceso (cero-copia)'),
        container,
    ])
