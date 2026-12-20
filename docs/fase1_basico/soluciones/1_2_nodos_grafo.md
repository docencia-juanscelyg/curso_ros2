# Soluciones · 1.2 Nodos y grafo

[⬅ Volver al módulo 1.2](../1_2_nodos_grafo.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Un nodo con un timer.** Paquetes: [`soluciones/m1_2_ej1_heartbeat_py`](../../../ros2_ws/src/soluciones/m1_2_ej1_heartbeat_py/) y [`soluciones/m1_2_ej1_heartbeat_cpp`](../../../ros2_ws/src/soluciones/m1_2_ej1_heartbeat_cpp/).

Python ([`heartbeat.py`](../../../ros2_ws/src/soluciones/m1_2_ej1_heartbeat_py/m1_2_ej1_heartbeat_py/heartbeat.py)):

```python
class Heartbeat(Node):
    RATE_HZ = 2.0

    def __init__(self) -> None:
        super().__init__('heartbeat')
        self.beats_: int = 0
        self.start_time_ = self.get_clock().now()          # reloj de ROS, no time.time()
        self.timer_ = self.create_timer(1.0 / self.RATE_HZ, self.on_timer)

    def on_timer(self) -> None:
        self.beats_ += 1
        elapsed = (self.get_clock().now() - self.start_time_).nanoseconds / 1e9
        self.get_logger().info(f'latido {self.beats_} (t = {elapsed:.2f} s)')
```

C++ ([`heartbeat.cpp`](../../../ros2_ws/src/soluciones/m1_2_ej1_heartbeat_cpp/src/heartbeat.cpp)):

```cpp
Heartbeat()
: Node("heartbeat"), beats_(0)
{
  start_time_ = this->get_clock()->now();
  timer_ = this->create_wall_timer(500ms, [this]() {this->on_timer();});
}

void on_timer()
{
  ++beats_;
  const double elapsed = (this->get_clock()->now() - start_time_).seconds();
  RCLCPP_INFO(this->get_logger(), "latido %zu (t = %.2f s)", beats_, elapsed);
}
```

¿Por qué el reloj del nodo y no `time.time()` o `std::chrono::steady_clock`? Porque el reloj de ROS respeta `use_sim_time`: en simulación (fase 2), el tiempo lo marca el simulador, y el nodo funciona igual sin cambiar el código.

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-select m1_2_ej1_heartbeat_py m1_2_ej1_heartbeat_cpp
source install/setup.bash
ros2 run m1_2_ej1_heartbeat_cpp heartbeat     # o m1_2_ej1_heartbeat_py
```

Salida real (C++; la de Python es igual):

```text
[INFO] [1797710280.971039709] [heartbeat]: latido 1 (t = 0.50 s)
[INFO] [1797710281.471031867] [heartbeat]: latido 2 (t = 1.00 s)
[INFO] [1797710281.971033405] [heartbeat]: latido 3 (t = 1.50 s)
[INFO] [1797710282.471099944] [heartbeat]: latido 4 (t = 2.00 s)
```

El primer latido llega a los 0,5 s, no a los 0 s: un timer dispara por primera vez cuando vence su **primer** periodo.

## Ejercicio 2

**Explora el grafo de turtlesim.**

```bash
# Terminal 1
ros2 run turtlesim turtlesim_node
# Terminal 2
ros2 run turtlesim turtle_teleop_key
# Terminal 3
ros2 node list
ros2 node info /teleop_turtle
ros2 node info /turtlesim
ros2 run rqt_graph rqt_graph
```

Salida real de `ros2 node list`:

```text
/teleop_turtle
/turtlesim
```

`ros2 node info /teleop_turtle` (recortada):

```text
/teleop_turtle
  Subscribers:

  Publishers:
    /parameter_events: rcl_interfaces/msg/ParameterEvent
    /rosout: rcl_interfaces/msg/Log
    /turtle1/cmd_vel: geometry_msgs/msg/Twist
```

Respuestas:

- **Nodos:** `/turtlesim` y `/teleop_turtle`. El nombre del **nodo** (`teleop_turtle`) no coincide con el del **ejecutable** (`turtle_teleop_key`).
- **Topic de teleop:** `teleop_turtle` publica `/turtle1/cmd_vel` (`geometry_msgs/msg/Twist`) y `turtlesim` está suscrito a él. Es la flecha que verás en `rqt_graph`.
- **Servicios de turtlesim:** `/clear`, `/reset`, `/spawn`, `/kill`, `/turtle1/set_pen`, `/turtle1/teleport_absolute`, `/turtle1/teleport_relative`, además de los de parámetros (`/turtlesim/get_parameters`…), que tiene todo nodo.
- **Acciones de turtlesim:** `/turtle1/rotate_absolute` (`turtlesim_msgs/action/RotateAbsolute`). `turtle_teleop_key` es su cliente: las teclas `G B V C D E R T` envían objetivos de rotación (módulo 1.6).
- Todo nodo publica también `/rosout` (logs) y `/parameter_events` (cambios de parámetros, módulo 1.7). En `rqt_graph` se ocultan con el filtro «Hide: Debug».

![rqt_graph con turtlesim y teleop](../assets/1_2_rqt_graph_turtlesim.png)

## Ejercicio 3

**Dos instancias del mismo nodo.**

**a) Instancias distinguibles.** Basta con que el nombre completo sea distinto. Se puede cambiar el nombre, el namespace o ambos:

```bash
# Terminal 1
ros2 run m1_2_nodes_py graph_explorer
# Terminal 2
ros2 run m1_2_nodes_cpp graph_explorer --ros-args -r __node:=graph_explorer_2 -r __ns:=/robot2
```

Salida real de `ros2 node list`:

```text
/graph_explorer
/robot2/graph_explorer_2
```

Salida real de la instancia remapeada (C++). Fíjate en el nombre del logger, `robot2.graph_explorer_2`, y en que ve a la otra instancia:

```text
[INFO] [1797710319.475323483] [robot2.graph_explorer_2]: Soy /robot2/graph_explorer_2 (nombre: graph_explorer_2, namespace: /robot2)
[INFO] [1797710321.475708707] [robot2.graph_explorer_2]: + aparece    /graph_explorer
[INFO] [1797710321.475822899] [robot2.graph_explorer_2]: + aparece    /robot2/graph_explorer_2
[INFO] [1797710321.475866154] [robot2.graph_explorer_2]: Nodos en el grafo (2): ['/graph_explorer', '/robot2/graph_explorer_2']
[INFO] [1797710325.475600517] [robot2.graph_explorer_2]: + aparece    /_ros2cli_daemon_41_bd50aacfdb0d4f53a3179d6ebfe87664
```

La última línea muestra el **daemon de la CLI**, que arrancó al ejecutar `ros2 node list` en otra terminal. Es un nodo más del grafo, pero **oculto** (su nombre empieza por `_`): `ros2 node list` no lo muestra salvo con `--all`, mientras que `graph_explorer` sí lo ve.

**b) El mismo nombre.**

```bash
ros2 run m1_2_nodes_py graph_explorer
ros2 run m1_2_nodes_cpp graph_explorer
ros2 node list
```

```text
WARNING: Be aware that there are nodes in the graph that share an exact name, which can have unintended side effects.
/graph_explorer
/graph_explorer
```

Y cada `graph_explorer` dice (salida real):

```text
[INFO] [1797710332.827439910] [graph_explorer]: + aparece    /_ros2cli_daemon_41_bd50aacfdb0d4f53a3179d6ebfe87664
[INFO] [1797710332.828242934] [graph_explorer]: + aparece    /graph_explorer
[INFO] [1797710332.828973484] [graph_explorer]: Nodos en el grafo (2): ['/_ros2cli_daemon_41_bd50aacfdb0d4f53a3179d6ebfe87664', '/graph_explorer']
```

**¿Por qué?** ROS 2 **no impide** arrancar dos nodos con el mismo nombre completo: el middleware los registra a los dos, y `ros2 node list` los muestra y avisa. Pero `graph_explorer` guarda los nombres en un **conjunto** (`set` / `std::set`), que elimina los duplicados: por eso solo cuenta uno. Tener nombres duplicados es mala idea porque los servicios de parámetros (`/graph_explorer/set_parameters`…), los logs y las herramientas que buscan un nodo por su nombre se vuelven ambiguos.

**c) Detectar duplicados (una propuesta).** Contar las apariciones antes de convertir a conjunto:

```python
from collections import Counter

names = [full_name(ns, name) for name, ns in self.get_node_names_and_namespaces()]
for node_name, count in Counter(names).items():
    if count > 1:
        self.get_logger().warning(f'¡{count} nodos se llaman {node_name}!')
```

```cpp
const std::vector<std::string> names = this->get_node_names();
std::map<std::string, size_t> counts;
for (const auto & n : names) {
  ++counts[n];
}
for (const auto & [node_name, count] : counts) {
  if (count > 1) {
    RCLCPP_WARN(this->get_logger(), "¡%zu nodos se llaman %s!", count, node_name.c_str());
  }
}
```

Otras ideas para ampliar el reto: ignorar los nodos ocultos, cuyo nombre empieza por `_` (como hace `ros2 node list` sin `--all`) o mostrar también los topics de cada nodo nuevo con `get_publisher_names_and_types_by_node()`.

## Para saber más

- [Referencias del módulo «1.2 Nodos y grafo»](../1_2_nodos_grafo.md#8-para-saber-más)
- [Nodos (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/About-Nodes.html)
- [Entender los nodos (tutorial)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Understanding-ROS2-Nodes/Understanding-ROS2-Nodes.html)

[⬅ Volver al módulo 1.2](../1_2_nodos_grafo.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)
