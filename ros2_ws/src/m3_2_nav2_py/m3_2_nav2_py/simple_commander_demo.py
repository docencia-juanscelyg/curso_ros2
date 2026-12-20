"""
El mismo recorrido que nav_goal_sender, con nav2_simple_commander (módulo 3.2, Python).

Qué hace
--------
Usa ``BasicNavigator``, la API de alto nivel de Nav2 para Python, para ir a
los mismos waypoints por defecto que ``nav_goal_sender``. Compárese el tamaño
de los dos programas: BasicNavigator oculta el cliente de acción, los futures
y la espera a que Nav2 esté activo, a cambio de un estilo **bloqueante**
(bucle ``while not isTaskComplete()``) que solo sirve en un programa propio, no
dentro de los callbacks de un nodo que hace otras cosas.

No tiene equivalente en C++: nav2_simple_commander solo existe para Python.

Conceptos de ROS 2 que demuestra
--------------------------------
- API de alto nivel sobre acciones (``goToPose``, ``isTaskComplete``,
  ``getFeedback``, ``getResult``).
- Esperar a que los nodos gestionados (lifecycle) estén activos.

Cómo ejecutarlo
---------------
    ros2 launch curso_navigation nav2.launch.py          # en otra terminal
    ros2 run m3_2_nav2_py simple_commander_demo --ros-args -p use_sim_time:=true

Documentación oficial
---------------------
- https://docs.nav2.org/rolling/configuration_and_development/simple_commander_api/simple_commander_api/
"""  # noqa: E501

import math

from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
import rclpy

WAYPOINTS = [(3.5, -0.5, 0.0), (-3.0, 0.0, 3.14)]


def make_pose(navigator: BasicNavigator, x: float, y: float, yaw: float) -> PoseStamped:
    """Construye un PoseStamped en el frame map."""
    pose = PoseStamped()
    pose.header.frame_id = 'map'
    pose.header.stamp = navigator.get_clock().now().to_msg()
    pose.pose.position.x = x
    pose.pose.position.y = y
    pose.pose.orientation.z = math.sin(yaw / 2.0)
    pose.pose.orientation.w = math.cos(yaw / 2.0)
    return pose


def main(args: list[str] | None = None) -> None:
    """Recorre WAYPOINTS con BasicNavigator."""
    rclpy.init(args=args)
    navigator = BasicNavigator()
    # Bloquea hasta que AMCL tenga pose y bt_navigator esté «active».
    navigator.waitUntilNav2Active(localizer='amcl')
    for i, (x, y, yaw) in enumerate(WAYPOINTS, start=1):
        navigator.goToPose(make_pose(navigator, x, y, yaw))
        # BasicNavigator hace spin internamente en isTaskComplete().
        while not navigator.isTaskComplete():
            feedback = navigator.getFeedback()
            if feedback is not None:
                navigator.get_logger().info(
                    f'Waypoint {i}: quedan {feedback.distance_remaining:.2f} m',
                    throttle_duration_sec=2.0)
        result = navigator.getResult()
        navigator.get_logger().info(
            f'Waypoint {i}: {"SUCCEEDED" if result == TaskResult.SUCCEEDED else result.name}')
    navigator.destroyNode()
    rclpy.try_shutdown()


if __name__ == '__main__':
    main()
