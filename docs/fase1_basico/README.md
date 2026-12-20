# Fase 1 · Básico

[⬅ Anterior](../00_preparacion/README.md) | [🏠 Índice](../../README.md) | **📂 Fase 1** | [Siguiente ➡](1_1_entorno_workspace.md)

En esta fase aprenderás los bloques fundamentales de cualquier sistema ROS 2: el workspace, los nodos y las tres formas de comunicación (topics, servicios y acciones), además de cómo configurar y arrancar un sistema completo y cómo inspeccionarlo. Todo se practica con `turtlesim` y con nodos propios, sin necesidad de simulador 3D.

## Objetivos de la fase

Al terminar esta fase serás capaz de:

- Crear y compilar un workspace con paquetes Python (`ament_python`) y C++ (`ament_cmake`).
- Escribir nodos que publiquen, se suscriban, ofrezcan servicios y acciones en los dos lenguajes.
- Definir interfaces propias (`.msg`, `.srv`, `.action`) y reutilizarlas desde varios paquetes.
- Configurar nodos con parámetros y arrancar sistemas completos con launch files, namespaces y remapeos.
- Inspeccionar, grabar y reproducir un sistema con la CLI de `ros2`, `rqt`, RViz y `rosbag2`.

## Módulos

| Módulo | Problema | Solución | Diagrama | Ejercicios |
|---|---|---|---|---|
| [1.1 Entorno y workspace](1_1_entorno_workspace.md) | El código propio tiene que convivir con el de ROS y el de otros sin conflictos | Workspace, `colcon`, paquetes `ament_python`/`ament_cmake`, underlay/overlay | Capas: ROS base → workspace propio | [Instalar y probar `talker`/`listener` · crear un paquete Python y otro C++ · reto: Dockerfile del entorno](1_1_entorno_workspace.md#6-ejercicios) |
| [1.2 Nodos y grafo](1_2_nodos_grafo.md) | Un programa monolítico es imposible de mantener | Nodos con una sola responsabilidad que se descubren por DDS | Grafo de nodos (`rqt_graph`) | [Nodo con un timer · explorar el grafo · dos instancias del mismo nodo](1_2_nodos_grafo.md#6-ejercicios) |
| [1.3 Topics: publicar y suscribirse](1_3_topics.md) | Un sensor alimenta a varios módulos a la vez | Pub/sub asíncrono, mensajes estándar | 1 publicador → topic → N suscriptores | [Sensor de temperatura + alarma · `ros2 topic` · tortuga en círculo](1_3_topics.md#6-ejercicios) |
| [1.4 Interfaces propias](1_4_interfaces.md) | Los mensajes estándar no describen mis datos | `.msg`, `.srv` y `.action` propios | Paquete de interfaces y quién lo usa | [Mensaje `BatteryStatus` · `ros2 interface show`](1_4_interfaces.md#6-ejercicios) |
| [1.5 Servicios](1_5_servicios.md) | Necesito una respuesta puntual | Petición/respuesta, llamadas síncronas y asíncronas | Secuencia cliente–servidor | [Servicio de suma · `/spawn` y `/clear` · bloqueo dentro de un callback](1_5_servicios.md#6-ejercicios) |
| [1.6 Acciones](1_6_acciones.md) | Tareas largas con progreso y cancelación | Objetivo, feedback, resultado y cancelación | Secuencia de 3 canales | [Cuenta atrás con feedback · cancelar `rotate_absolute` · reto: `GoTo(x, y)`](1_6_acciones.md#6-ejercicios) |
| [1.7 Parámetros y launch](1_7_parametros_launch.md) | Arrancar y configurar 10 nodos a mano no es viable | Parámetros en YAML, launch en Python, remapping, namespaces | Árbol de launch files | [Parámetros en caliente · launch con YAML · dos tortugas con namespaces](1_7_parametros_launch.md#6-ejercicios) |
| [1.8 Herramientas: CLI, rqt, RViz y rosbag2](1_8_herramientas.md) | No veo qué pasa dentro ni puedo repetir un experimento | CLI, `rqt`, RViz, `rosbag2` | Grabar → reproducir → analizar | [Grabar un bag · `rqt_plot` · distancia recorrida desde un bag](1_8_herramientas.md#6-ejercicios) |
| [P1 Proyecto: tortuga patrullera](proyecto_fase1.md) | Integrar todo lo anterior | Tortuga patrullera | Grafo del sistema completo | [Polígono configurable, servicio de pausa, acción `GoTo`, mensaje de estado, launch](proyecto_fase1.md#6-ejercicios) |

## Paquetes y soluciones

Los ejemplos guiados están en `ros2_ws/src/` y las soluciones de los ejercicios con código, en `ros2_ws/src/soluciones/`. Las interfaces comunes de la fase están en [`curso_interfaces`](../../ros2_ws/src/curso_interfaces/) (`Obstacle`, `GetWaypoint`, `ChargeBattery`, `GoTo`, `PatrolStatus`).

| Módulo | Ejemplo (Python · C++) | Soluciones con código | Soluciones explicadas |
|---|---|---|---|
| [1.1](1_1_entorno_workspace.md) | [`m1_1_workspace_py`](../../ros2_ws/src/m1_1_workspace_py/) · [`m1_1_workspace_cpp`](../../ros2_ws/src/m1_1_workspace_cpp/) | [`m1_1_ej2_my_first_py`](../../ros2_ws/src/soluciones/m1_1_ej2_my_first_py/)<br>[`m1_1_ej2_my_first_cpp`](../../ros2_ws/src/soluciones/m1_1_ej2_my_first_cpp/)<br>[`m1_1_ej3_docker`](../../ros2_ws/src/soluciones/m1_1_ej3_docker/) | [1_1_entorno_workspace.md](soluciones/1_1_entorno_workspace.md) |
| [1.2](1_2_nodos_grafo.md) | [`m1_2_nodes_py`](../../ros2_ws/src/m1_2_nodes_py/) · [`m1_2_nodes_cpp`](../../ros2_ws/src/m1_2_nodes_cpp/) | [`m1_2_ej1_heartbeat_py`](../../ros2_ws/src/soluciones/m1_2_ej1_heartbeat_py/)<br>[`m1_2_ej1_heartbeat_cpp`](../../ros2_ws/src/soluciones/m1_2_ej1_heartbeat_cpp/) | [1_2_nodos_grafo.md](soluciones/1_2_nodos_grafo.md) |
| [1.3](1_3_topics.md) | [`m1_3_topics_py`](../../ros2_ws/src/m1_3_topics_py/) · [`m1_3_topics_cpp`](../../ros2_ws/src/m1_3_topics_cpp/) | [`m1_3_ej2_turtle_circle_py`](../../ros2_ws/src/soluciones/m1_3_ej2_turtle_circle_py/)<br>[`m1_3_ej2_turtle_circle_cpp`](../../ros2_ws/src/soluciones/m1_3_ej2_turtle_circle_cpp/)<br>[`m1_3_ej3_temperature_py`](../../ros2_ws/src/soluciones/m1_3_ej3_temperature_py/)<br>[`m1_3_ej3_temperature_cpp`](../../ros2_ws/src/soluciones/m1_3_ej3_temperature_cpp/) | [1_3_topics.md](soluciones/1_3_topics.md) |
| [1.4](1_4_interfaces.md) | [`m1_4_interfaces_py`](../../ros2_ws/src/m1_4_interfaces_py/) · [`m1_4_interfaces_cpp`](../../ros2_ws/src/m1_4_interfaces_cpp/) | [`soluciones_interfaces`](../../ros2_ws/src/soluciones/soluciones_interfaces/)<br>[`m1_4_ej2_battery_py`](../../ros2_ws/src/soluciones/m1_4_ej2_battery_py/)<br>[`m1_4_ej2_battery_cpp`](../../ros2_ws/src/soluciones/m1_4_ej2_battery_cpp/) | [1_4_interfaces.md](soluciones/1_4_interfaces.md) |
| [1.5](1_5_servicios.md) | [`m1_5_services_py`](../../ros2_ws/src/m1_5_services_py/) · [`m1_5_services_cpp`](../../ros2_ws/src/m1_5_services_cpp/) | [`m1_5_ej1_add_two_ints_py`](../../ros2_ws/src/soluciones/m1_5_ej1_add_two_ints_py/)<br>[`m1_5_ej1_add_two_ints_cpp`](../../ros2_ws/src/soluciones/m1_5_ej1_add_two_ints_cpp/)<br>[`m1_5_ej3_deadlock_py`](../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_py/)<br>[`m1_5_ej3_deadlock_cpp`](../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_cpp/) | [1_5_servicios.md](soluciones/1_5_servicios.md) |
| [1.6](1_6_acciones.md) | [`m1_6_actions_py`](../../ros2_ws/src/m1_6_actions_py/) · [`m1_6_actions_cpp`](../../ros2_ws/src/m1_6_actions_cpp/) | [`m1_6_ej1_countdown_py`](../../ros2_ws/src/soluciones/m1_6_ej1_countdown_py/)<br>[`m1_6_ej1_countdown_cpp`](../../ros2_ws/src/soluciones/m1_6_ej1_countdown_cpp/)<br>[`m1_6_ej3_goto_py`](../../ros2_ws/src/soluciones/m1_6_ej3_goto_py/)<br>[`m1_6_ej3_goto_cpp`](../../ros2_ws/src/soluciones/m1_6_ej3_goto_cpp/) | [1_6_acciones.md](soluciones/1_6_acciones.md) |
| [1.7](1_7_parametros_launch.md) | [`m1_7_params_launch_py`](../../ros2_ws/src/m1_7_params_launch_py/) · [`m1_7_params_launch_cpp`](../../ros2_ws/src/m1_7_params_launch_cpp/) | [`m1_7_ej2_launch_yaml`](../../ros2_ws/src/soluciones/m1_7_ej2_launch_yaml/) | [1_7_parametros_launch.md](soluciones/1_7_parametros_launch.md) |
| [1.8](1_8_herramientas.md) | [`m1_8_tools_py`](../../ros2_ws/src/m1_8_tools_py/) · [`m1_8_tools_cpp`](../../ros2_ws/src/m1_8_tools_cpp/) | [`m1_8_ej3_distance_py`](../../ros2_ws/src/soluciones/m1_8_ej3_distance_py/)<br>[`m1_8_ej3_distance_cpp`](../../ros2_ws/src/soluciones/m1_8_ej3_distance_cpp/) | [1_8_herramientas.md](soluciones/1_8_herramientas.md) |
| [P1](proyecto_fase1.md) | — | [`p1_turtle_patrol_py`](../../ros2_ws/src/soluciones/p1_turtle_patrol_py/)<br>[`p1_turtle_patrol_cpp`](../../ros2_ws/src/soluciones/p1_turtle_patrol_cpp/) | [proyecto_fase1.md](soluciones/proyecto_fase1.md) |

Para compilar y probar toda la fase:

```bash
cd curso_ros2/ros2_ws
source /opt/ros/rolling/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
colcon test && colcon test-result --verbose
source install/setup.bash
```

> **Notas de Rolling que afectan a toda la fase** (cada módulo las explica en su contexto):
> - Los mensajes, servicios y acciones de turtlesim están en el paquete `turtlesim_msgs` (por ejemplo, `turtlesim_msgs/msg/Pose`).
> - En rclpy, `get_logger().warn()` ya no existe: se usa `get_logger().warning()`.
> - En CMake, `ament_target_dependencies` está obsoleto: se enlaza con `target_link_libraries(<target> ${<pkg>_TARGETS})`.
> - `ros2 bag record` exige `--topics` delante de la lista de topics.
> - Los plugins de rqt se lanzan con `ros2 run rqt_graph rqt_graph`, `ros2 run rqt_plot rqt_plot`, etc.

## Dependencias entre módulos

Una flecha `A --> B` significa «conviene haber hecho A antes de B».

```mermaid
flowchart LR
    M11[1.1 Workspace] --> M12[1.2 Nodos]
    M12 --> M13[1.3 Topics]
    M13 --> M14[1.4 Interfaces]
    M13 --> M15[1.5 Servicios]
    M14 --> M15
    M15 --> M16[1.6 Acciones]
    M14 --> M16
    M12 --> M17[1.7 Parámetros y launch]
    M13 --> M18[1.8 Herramientas]
    M16 --> P1(P1 Tortuga patrullera)
    M17 --> P1
    M18 --> P1
    class M11,M12,M13,M14,M15,M16,M17,M18 mod
    class P1 proj
    classDef mod fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef proj fill:#fff8e1,stroke:#f9a825,color:#5d4037,stroke-width:2px
```

## Para saber más

La referencia principal de cada módulo de esta fase:

- [Crear un workspace](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-A-Workspace/Creating-A-Workspace.html) (módulo [1.1](1_1_entorno_workspace.md))
- [Nodos (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/About-Nodes.html) (módulo [1.2](1_2_nodos_grafo.md))
- [Topics (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html) (módulo [1.3](1_3_topics.md))
- [Especificación de interfaces (tipos, arrays, constantes)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Interface-specifications.html) (módulo [1.4](1_4_interfaces.md))
- [Servicios (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Services.html) (módulo [1.5](1_5_servicios.md))
- [Acciones (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Actions.html) (módulo [1.6](1_6_acciones.md))
- [Parámetros (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html) (módulo [1.7](1_7_parametros_launch.md))
- [Herramientas de línea de comandos](https://docs.ros.org/en/rolling/Developer-Tools/Introspection-and-analysis/About-Command-Line-Tools.html) (módulo [1.8](1_8_herramientas.md))

[⬅ Anterior](../00_preparacion/README.md) | [🏠 Índice](../../README.md) | **📂 Fase 1** | [Siguiente ➡](1_1_entorno_workspace.md)
