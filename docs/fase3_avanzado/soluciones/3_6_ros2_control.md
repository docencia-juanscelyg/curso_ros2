# Soluciones · 3.6 ros2_control

[⬅ Volver al módulo 3.6](../3_6_ros2_control.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**`diff_drive_controller` frente al `DiffDrive` de Gazebo.**

Este ejercicio no necesita un paquete: basta con lanzar cada modo y medir. Para medir con precisión se usa un pequeño nodo de Python (guárdalo como `medir_timeout.py` fuera del workspace) que publica 1.0 m/s durante 3 s, deja de publicar y lee la velocidad de `/odom`:

```python
"""Ordena 1.0 m/s durante 3 s, deja de publicar y mide /odom."""
import time

import rclpy
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry

rclpy.init()
node = rclpy.create_node('timeout_probe')
pub = node.create_publisher(TwistStamped, '/cmd_vel', 10)
last = {}
node.create_subscription(
    Odometry, '/odom', lambda m: last.update(v=m.twist.twist.linear.x), 10)

t0 = time.monotonic()
while time.monotonic() - t0 < 3.0:                 # 3 s de órdenes a ~20 Hz
    cmd = TwistStamped()
    cmd.header.stamp = node.get_clock().now().to_msg()
    cmd.twist.linear.x = 1.0
    pub.publish(cmd)
    rclpy.spin_once(node, timeout_sec=0.05)
print(f'Ordenado 1.0 m/s durante 3 s -> /odom: {last["v"]:.2f} m/s')

t1 = time.monotonic()                              # ya no se publica nada
for target in (0.3, 0.6, 1.0, 2.0):
    while time.monotonic() - t1 < target:
        rclpy.spin_once(node, timeout_sec=0.02)
    print(f'{target:.1f} s después de la última orden: {last["v"]:.2f} m/s')
node.destroy_node()
rclpy.shutdown()
```

Pasos (en cada caso, una terminal para el launch y otra para `python3 medir_timeout.py`):

```bash
source ~/ws/ros_ws/src/curso_ros2/ros2_ws/install/setup.bash
# a) Hardware simulado de ros2_control (sin Gazebo)
ros2 launch m3_6_ros2_control_cpp diffbot_sim.launch.py
# b) Gazebo con el sistema DiffDrive (modo por defecto)
ros2 launch curso_robot_gazebo sim.launch.py gui:=false
# c) Gazebo con ros2_control
ros2 launch curso_robot_gazebo sim.launch.py gui:=false use_ros2_control:=true
```

Resultados medidos (velocidad de `/odom` en m/s):

| Modo | A los 3 s de órdenes | 0.3 s después | 0.6 s | 1.0 s | 2.0 s |
|---|---|---|---|---|---|
| a) Hardware simulado + `diff_drive_controller` | 0.60 | 0.60 | 0.54 | 0.14 | -0.00 |
| b) Gazebo, sistema `DiffDrive` | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| c) Gazebo + `diff_drive_controller` | 0.61 | 0.60 | 0.56 | 0.16 | -0.00 |

Interpretación:

- **Límite de velocidad.** Con `diff_drive_controller` el robot no pasa de 0.6 m/s aunque se pidan 1.0: es `linear.x.max_velocity: 0.6` del YAML. El `DiffDrive` de Gazebo obedece la orden tal cual.
- **Parada por *timeout*.** Con `diff_drive_controller`, 0.5 s después de la última orden (`cmd_vel_timeout: 0.5`) el controlador empieza a frenar; el log muestra `Velocity command timed out. Braking.`. La frenada no es instantánea porque se aplica el límite de aceleración (1.0 m/s²): de 0.6 m/s a 0 en unos 0.6 s, de ahí los 0.54 y 0.14 m/s intermedios. El `DiffDrive` de Gazebo **mantiene la última orden para siempre**: si el nodo que publicaba se cae, el robot sigue avanzando hasta chocar.
- **a) y c) casi iguales.** El controlador es el mismo y el YAML también; solo cambia el hardware (la simulación ideal o las ruedas de Gazebo, con su rozamiento y su masa). Es exactamente lo que promete ros2_control.

> Por eso, en un robot real, el *timeout* del controlador es una medida de seguridad básica: nunca debe depender de que el nodo que da las órdenes siga vivo.

## Ejercicio 2

**Hardware simulado con inercia: `MotorLagHardware`.**

Código: [`soluciones/m3_6_ej2_motor_lag_cpp`](../../../ros2_ws/src/soluciones/m3_6_ej2_motor_lag_cpp/). Solo hay versión C++: una *hardware interface* es un plugin que `controller_manager` carga con pluginlib, y pluginlib solo carga clases de C++.

```text
m3_6_ej2_motor_lag_cpp/
├── CMakeLists.txt
├── package.xml
├── m3_6_ej2_motor_lag_cpp.xml          # descripción del plugin
├── src/motor_lag_hardware.cpp          # el componente de hardware
├── urdf/motor_lag.urdf.xacro           # robot del curso + <ros2_control> con time_constant
└── launch/motor_lag_sim.launch.py      # argumento time_constant
```

**El parámetro.** El bloque `<hardware>` del URDF lleva un `<param>`; el xacro lo toma de un argumento:

```xml
<xacro:arg name="time_constant" default="0.3"/>
<ros2_control name="curso_robot_system" type="system">
  <hardware>
    <plugin>m3_6_ej2_motor_lag_cpp/MotorLagHardware</plugin>
    <!-- Los <param> llegan al plugin en hardware_parameters (como texto). -->
    <param name="time_constant">$(arg time_constant)</param>
  </hardware>
  ... las dos ruedas, igual que en ros2_control.xacro ...
</ros2_control>
```

En `on_init` se lee y se valida (un texto mal escrito debe hacer fallar el arranque, no producir un robot raro):

```cpp
const auto & hw_params = get_hardware_info().hardware_parameters;
const auto it = hw_params.find("time_constant");
if (it == hw_params.end()) {
  RCLCPP_WARN(get_logger(), "Falta time_constant: se usa 0 (motor ideal)");
} else {
  try {
    time_constant_ = std::stod(it->second);
  } catch (const std::exception &) {
    RCLCPP_FATAL(get_logger(), "time_constant no es un número: '%s'", it->second.c_str());
    return hardware_interface::CallbackReturn::ERROR;
  }
}
```

**El modelo.** Un motor de primer orden cumple `dv/dt = (v_cmd - v) / tau`. Su discretización exacta con paso `dt` es `v += (1 - e^(-dt/tau)) * (v_cmd - v)`, que no se vuelve inestable aunque `dt` sea grande:

```cpp
const double dt = period.seconds();
// Con tau = 0, alpha = 1: la velocidad salta a la ordenada (motor ideal).
const double alpha = time_constant_ > 0.0 ? 1.0 - std::exp(-dt / time_constant_) : 1.0;
for (std::size_t i = 0; i < joints_.size(); ++i) {
  velocity_[i] += alpha * (commanded_[i] - velocity_[i]);
  position_[i] += velocity_[i] * dt;
  set_state(joints_[i] + "/" + hardware_interface::HW_IF_POSITION, position_[i]);
  set_state(joints_[i] + "/" + hardware_interface::HW_IF_VELOCITY, velocity_[i]);
}
```

**Ejecutar y medir:**

```bash
colcon build --symlink-install --packages-select m3_6_ej2_motor_lag_cpp
source install/setup.bash
ros2 launch m3_6_ej2_motor_lag_cpp motor_lag_sim.launch.py time_constant:=0.5
# Otra terminal: 0.35 m/s (5 rad/s por rueda) y ver la velocidad de la rueda
ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.35}}}"
ros2 topic echo /joint_states --field velocity
```

El log confirma que el parámetro ha llegado:

```text
[ros2_control_node-2] [INFO] [controller_manager]: Loaded hardware 'curso_robot_system' from plugin 'm3_6_ej2_motor_lag_cpp/MotorLagHardware'
[ros2_control_node-2] [INFO] [controller_manager.hardware_component.system.curso_robot_system]: MotorLagHardware: 2 ruedas, time_constant = 0.500 s
```

Velocidad de la rueda izquierda medida tras empezar a publicar la orden (objetivo: 5 rad/s):

| Tiempo | `time_constant = 0.5` | `time_constant = 0` |
|---|---|---|
| 0.5 s | 2.31 rad/s (46 %) | 5.00 rad/s (100 %) |
| 1.0 s | 4.01 rad/s (80 %) | 5.00 rad/s (100 %) |
| 1.5 s | 4.64 rad/s (93 %) | 5.00 rad/s (100 %) |
| 2.0 s | 4.87 rad/s (97 %) | 5.00 rad/s (100 %) |
| 2.5 s | 4.95 rad/s (99 %) | 5.00 rad/s (100 %) |

La curva es la de un primer orden, retrasada unos 0.2 s: antes de llegar al motor, la orden pasa por la rampa de aceleración de `diff_drive_controller` (1.0 m/s²), que tarda 0.35 s en llegar a 0.35 m/s. Un primer orden puro estaría al 63 % en `t = tau` = 0.5 s y al 95 % en `3·tau` = 1.5 s.

Observa también que la odometría ya **no** coincide con lo pedido durante el arranque: `diff_drive_controller` la calcula con la velocidad **medida** de las ruedas (`open_loop: false`), que es lo correcto en un robot real.

## Ejercicio 3

**Reto abierto: un controlador propio o un driver real.**

No hay una solución única. Una guía para cada opción:

**(a) Controlador que limita la velocidad según el láser.**

1. Crea un paquete `ament_cmake` con una clase que herede de `controller_interface::ControllerInterface` y exporta la clase con pluginlib (base `controller_interface::ControllerInterface`, archivo XML registrado con `pluginlib_export_plugin_description_file(controller_interface ...)`).
2. En `command_interface_configuration()` pide los mandos `left_wheel_joint/velocity` y `right_wheel_joint/velocity`; en `state_interface_configuration()`, lo que necesites leer.
3. Suscríbete a `/scan` en `on_configure()` y guarda el último mensaje en un `realtime_tools::RealtimeThreadSafeBox` (o el *buffer* de tiempo real que ofrezca tu versión): `update()` no puede esperar a un *mutex* bloqueante.
4. En `update()`, calcula el factor de reducción (por ejemplo, 0 por debajo de 0.3 m y 1 por encima de 1.0 m) y aplícalo a la velocidad de las ruedas.
5. Una opción elegante es convertirlo en un controlador **encadenable** (*chainable*) que exporte sus propias interfaces de referencia y se coloque delante de `diff_drive_controller`: `ros2 control list_hardware_interfaces` ya mostraba las interfaces `diff_drive_controller/linear/velocity`, que sirven justo para eso.

Comprobación: con el robot del curso en Gazebo (`use_ros2_control:=true`), avanza hacia una pared con `teleop_twist_keyboard` y verifica que se detiene antes de tocarla aunque mantengas pulsada la tecla.

**(b) Driver de una placa de motores real.**

1. Copia la estructura de `m3_6_ros2_control_cpp` y cambia `read()`/`write()` por la comunicación con tu placa (serie, CAN, I2C…). Abre el puerto en `on_configure()` y ciérralo en `on_cleanup()`.
2. En `on_activate()`, **lee la posición actual** de los encoders y úsala como estado inicial; deja los mandos a 0.
3. Si la comunicación es lenta (más de 1 ms), no bloquees el bucle: usa un hilo propio o el modo asíncrono del componente (`is_async`, visible en `ros2 control list_hardware_components`).
4. Usa el **mismo** `ros2_control.yaml` que en simulación: si la odometría no cuadra, el problema está en `wheel_radius`/`wheel_separation` o en las unidades de los encoders, no en el controlador.

Material de referencia: [Writing a new controller](https://control.ros.org/rolling/doc/ros2_controllers/doc/writing_new_controller.html), [Writing a Hardware Component](https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/writing_new_hardware_component.html) y los [ejemplos de ros2_control_demos](https://control.ros.org/rolling/doc/ros2_control_demos/doc/index.html) (el ejemplo 2 es un robot diferencial).

## Para saber más

- [Referencias del módulo «3.6 ros2_control»](../3_6_ros2_control.md#8-para-saber-más)
- [ros2_control: Getting Started](https://control.ros.org/rolling/doc/getting_started/getting_started.html)
- [Writing a Hardware Component](https://control.ros.org/rolling/doc/ros2_control/hardware_interface/doc/writing_new_hardware_component.html)

[⬅ Volver al módulo 3.6](../3_6_ros2_control.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
