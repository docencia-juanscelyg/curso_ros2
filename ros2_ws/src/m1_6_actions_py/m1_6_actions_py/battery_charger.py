"""
Servidor de la acción /charge_battery (módulo 1.6, versión Python).

Qué hace
--------
Simula el cargador de la batería de un robot. Ofrece la acción
``/charge_battery`` (``curso_interfaces/action/ChargeBattery``):

- La batería empieza al 20 %. Carga a 5 %/s y envía feedback a 2 Hz (+2,5 % cada vez).
- RECHAZA objetivos mayores que 100 o menores que la carga actual.
- RECHAZA un objetivo nuevo si ya hay otro en curso (un solo cargador).
- ACEPTA la cancelación: deja de cargar y devuelve el porcentaje alcanzado.

Conceptos de ROS 2 que demuestra
--------------------------------
- ``ActionServer`` con sus cuatro callbacks: goal (aceptar/rechazar),
  cancel (aceptar/rechazar la cancelación), handle_accepted (opcional) y execute.
- Feedback periódico (``publish_feedback``) y resultado final
  (``succeed`` / ``canceled`` / ``abort``).
- ``MultiThreadedExecutor`` + ``ReentrantCallbackGroup``: necesarios para que
  la petición de cancelación se atienda MIENTRAS execute_callback está en marcha.

Cómo compilarlo y ejecutarlo
----------------------------
    cd curso_ros2/ros2_ws
    colcon build --symlink-install --packages-up-to m1_6_actions_py
    source install/setup.bash
    ros2 run m1_6_actions_py battery_charger
    # En otra terminal:
    ros2 action send_goal --feedback /charge_battery curso_interfaces/action/ChargeBattery "{target_percentage: 50.0}"

Documentación oficial
---------------------
- Acciones (conceptos): https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Actions.html
- Tutorial: https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html
- Executors: https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html
"""  # noqa: E501  (las URLs largas no se pueden partir)

import threading
import time

from curso_interfaces.action import ChargeBattery
import rclpy
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.action.server import ServerGoalHandle
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node

# Constantes de la simulación (mismas que en la versión C++).
INITIAL_PERCENTAGE = 20.0   # carga inicial [%]
CHARGE_RATE = 5.0           # velocidad de carga [%/s]
FEEDBACK_PERIOD = 0.5       # periodo del feedback [s] -> 2 Hz


class BatteryCharger(Node):
    """Nodo que ofrece la acción /charge_battery."""

    def __init__(self) -> None:
        super().__init__('battery_charger')
        self.percentage_: float = INITIAL_PERCENTAGE
        # Un lock protege el estado compartido: con un executor multihilo, el
        # callback de objetivos y el de ejecución pueden correr a la vez.
        self.lock_ = threading.Lock()
        self.busy_: bool = False

        # --- Servidor de acción ---------------------------------------------
        # ReentrantCallbackGroup: permite que los callbacks de este grupo se
        # ejecuten en paralelo (en hilos distintos del MultiThreadedExecutor).
        # Sin él, mientras execute_callback está en su bucle, la petición de
        # cancelación esperaría en la cola y no se atendería hasta el final.
        self.action_server_ = ActionServer(
            self,
            ChargeBattery,
            '/charge_battery',
            execute_callback=self.execute_callback,
            goal_callback=self.goal_callback,
            # ERROR TÍPICO: no pasar cancel_callback. El de rclpy por defecto
            # RECHAZA todas las cancelaciones.
            cancel_callback=self.cancel_callback,
            callback_group=ReentrantCallbackGroup(),
        )
        self.get_logger().info(
            f'Acción /charge_battery lista. Batería al {self.percentage_:.1f} %')

    def goal_callback(self, goal_request: ChargeBattery.Goal) -> GoalResponse:
        """Decide si se acepta un objetivo. Debe ser rápido: no ejecuta la tarea."""
        target = goal_request.target_percentage
        with self.lock_:
            if self.busy_:
                self.get_logger().warning(f'Objetivo {target:.1f} % rechazado: ya estoy cargando')
                return GoalResponse.REJECT
            if target > 100.0 or target < self.percentage_:
                self.get_logger().warning(
                    f'Objetivo {target:.1f} % rechazado: debe estar entre '
                    f'{self.percentage_:.1f} y 100')
                return GoalResponse.REJECT
            # Marcamos el cargador como ocupado YA, para que un segundo objetivo
            # que llegue antes de que empiece execute_callback se rechace.
            self.busy_ = True
        self.get_logger().info(f'Objetivo {target:.1f} % aceptado')
        return GoalResponse.ACCEPT

    def cancel_callback(self, goal_handle: ServerGoalHandle) -> CancelResponse:
        """Decide si se acepta una petición de cancelación."""
        self.get_logger().info('Petición de cancelación recibida: aceptada')
        return CancelResponse.ACCEPT

    def execute_callback(self, goal_handle: ServerGoalHandle) -> ChargeBattery.Result:
        """Ejecuta la carga. Se llama una vez por objetivo aceptado."""
        target = goal_handle.request.target_percentage
        start = time.monotonic()
        feedback = ChargeBattery.Feedback()
        result = ChargeBattery.Result()
        try:
            while True:
                # 1) ¿Nos han pedido cancelar? Se comprueba en cada iteración.
                if goal_handle.is_cancel_requested:
                    goal_handle.canceled()
                    self.get_logger().info(f'Carga cancelada al {self.percentage_:.1f} %')
                    break
                # 2) ¿Hemos llegado?
                if self.percentage_ >= target:
                    goal_handle.succeed()
                    self.get_logger().info(f'Carga completada: {self.percentage_:.1f} %')
                    break
                # 3) Avanzamos y publicamos el feedback.
                time.sleep(FEEDBACK_PERIOD)
                # La cancelación pudo llegar durante la espera: volvemos al
                # principio del bucle sin publicar más feedback.
                if goal_handle.is_cancel_requested:
                    continue
                self.percentage_ = min(target, self.percentage_ + CHARGE_RATE * FEEDBACK_PERIOD)
                feedback.current_percentage = self.percentage_
                goal_handle.publish_feedback(feedback)
                self.get_logger().info(f'Cargando... {self.percentage_:.1f} %')
        finally:
            with self.lock_:
                self.busy_ = False
        # El resultado se envía en los tres casos (éxito, cancelación, error).
        result.final_percentage = self.percentage_
        result.elapsed_seconds = time.monotonic() - start
        return result


def main(args: list[str] | None = None) -> None:
    """Punto de entrada."""
    try:
        with rclpy.init(args=args):
            node = BatteryCharger()
            # MultiThreadedExecutor: varios hilos para ejecutar callbacks en
            # paralelo. Combinado con el ReentrantCallbackGroup, permite atender
            # la cancelación (y nuevos objetivos) mientras se carga.
            # ERROR TÍPICO: usar rclpy.spin(node) (un solo hilo). La cancelación
            # no se procesa hasta que la carga termina.
            executor = MultiThreadedExecutor()
            executor.add_node(node)
            try:
                executor.spin()
            finally:
                executor.shutdown()
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
