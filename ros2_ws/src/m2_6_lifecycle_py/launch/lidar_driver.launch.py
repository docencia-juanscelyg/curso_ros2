"""
Arranca lidar_driver (Python) y lo lleva solo hasta el estado active.

Qué hace
--------
1. Lanza el nodo con ``LifecycleNode`` (no con ``Node``): así launch conoce su
   ciclo de vida y puede enviarle transiciones.
2. Emite el evento ``ChangeState(configure)`` en cuanto arranca.
3. Un ``RegisterEventHandler(OnStateTransition)`` espera a que el nodo llegue a
   ``inactive`` y entonces emite ``ChangeState(activate)``.
   Con ``activate:=false`` se queda en inactive (para practicar con
   ``ros2 lifecycle set``).

Uso::

    ros2 launch m2_6_lifecycle_py lidar_driver.launch.py
    ros2 launch m2_6_lifecycle_py lidar_driver.launch.py activate:=false rate_hz:=5.0

Documentación:
    https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-Event-Handlers.html
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent, LogInfo, RegisterEventHandler
from launch.conditions import IfCondition
from launch.events import matches_action
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import LifecycleNode
from launch_ros.event_handlers import OnStateTransition
from launch_ros.events.lifecycle import ChangeState
from launch_ros.parameter_descriptions import ParameterValue
from lifecycle_msgs.msg import Transition


def generate_launch_description() -> LaunchDescription:
    """Describe el nodo gestionado y sus transiciones automáticas."""
    # LifecycleNode exige namespace (aunque sea vacío) además de name.
    driver = LifecycleNode(
        package='m2_6_lifecycle_py',
        executable='lidar_driver',
        name='lidar_driver',
        namespace='',
        parameters=[{
            'rate_hz': ParameterValue(LaunchConfiguration('rate_hz'), value_type=float),
        }],
        output='screen',
    )

    # Evento «configura este nodo». matches_action(driver) dirige el evento a
    # ESTE LifecycleNode (podría haber varios en el mismo launch).
    configure = EmitEvent(event=ChangeState(
        lifecycle_node_matcher=matches_action(driver),
        transition_id=Transition.TRANSITION_CONFIGURE,
    ))

    # Cuando el nodo informe (topic ~/transition_event) de que ha llegado a
    # inactive, lo activamos.
    # ERROR TÍPICO: emitir configure y activate seguidos, sin esperar. Con un
    # on_configure rápido suele funcionar (y por eso el fallo pasa inadvertido),
    # pero nada garantiza el orden: si activate llega mientras el nodo sigue en
    # configuring, o si configure falla, la transición se rechaza. Encadenar con
    # OnStateTransition solo activa cuando el nodo ha llegado de verdad a inactive.
    activate_when_inactive = RegisterEventHandler(
        OnStateTransition(
            target_lifecycle_node=driver,
            goal_state='inactive',
            entities=[
                LogInfo(msg='lidar_driver está inactive: lo activo'),
                EmitEvent(event=ChangeState(
                    lifecycle_node_matcher=matches_action(driver),
                    transition_id=Transition.TRANSITION_ACTIVATE,
                )),
            ],
        ),
        condition=IfCondition(LaunchConfiguration('activate')),
    )

    return LaunchDescription([
        DeclareLaunchArgument('activate', default_value='true',
                              description='Activar el driver tras configurarlo'),
        DeclareLaunchArgument('rate_hz', default_value='10.0',
                              description='Frecuencia de publicación [Hz]'),
        # El manejador se registra ANTES de lanzar el nodo, para no perder el evento.
        activate_when_inactive,
        driver,
        configure,
    ])
