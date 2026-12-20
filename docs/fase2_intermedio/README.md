# Fase 2 · Intermedio

[⬅ Anterior](../fase1_basico/proyecto_fase1.md) | [🏠 Índice](../../README.md) | **📂 Fase 2** | [Siguiente ➡](2_1_tf2.md)

En esta fase construirás un robot propio: lo describirás con URDF/xacro, lo situarás en el espacio con TF2, lo simularás en Gazebo y harás que su software sea robusto (QoS, executors, lifecycle, componentes) y esté probado con tests. El robot diferencial y el mundo de esta fase son los mismos que usará la fase 3 para SLAM y navegación.

## Objetivos de la fase

Al terminar esta fase serás capaz de:

- Razonar con árboles de transformaciones (TF2) y transformar datos entre frames.
- Describir un robot diferencial con URDF/xacro y visualizarlo en RViz.
- Simular el robot y sus sensores en Gazebo y conectarlo a ROS 2 con `ros_gz_bridge`.
- Elegir perfiles de QoS, executors y callback groups adecuados y diagnosticar incompatibilidades.
- Usar nodos gestionados y componentes, y proteger el código con tests unitarios y de integración.

## Módulos

| Módulo | Problema | Solución | Diagrama | Ejercicios |
|---|---|---|---|---|
| [2.1 TF2: transformaciones](2_1_tf2.md) | El láser mide en su propio frame y necesito los datos en el mapa | Árbol de transformaciones estáticas y dinámicas | `map → odom → base_link → laser` | [Transformación estática del láser · tortuga perseguidora · `view_frames`](2_1_tf2.md#6-ejercicios) |
| [2.2 URDF y xacro](2_2_urdf_xacro.md) | Describir la geometría y la cinemática del robot | Links, joints, `robot_state_publisher` | Robot con sus frames superpuestos | [URDF de un robot diferencial · pasarlo a xacro · verlo en RViz](2_2_urdf_xacro.md#6-ejercicios) |
| [2.3 Simulación con Gazebo](2_3_gazebo.md) | No puedo probarlo todo con el robot real | Gazebo recomendado para Rolling + `ros_gz_bridge` | Puente Gazebo ↔ ROS 2 | [Robot en un mundo · láser y cámara · teleoperación](2_3_gazebo.md#6-ejercicios) |
| [2.4 QoS y DDS](2_4_qos_dds.md) | Mensajes perdidos por WiFi o un nodo que llega tarde | Fiabilidad, durabilidad, historial | Matriz de compatibilidad de QoS | [Diagnosticar una incompatibilidad · mapa *transient local* · *best effort* vs *reliable*](2_4_qos_dds.md#6-ejercicios) |
| [2.5 Executors y callback groups](2_5_executors.md) | Un callback lento bloquea el resto | Executors multihilo y callback groups | Línea temporal de callbacks | [Reproducir el bloqueo · arreglarlo](2_5_executors.md#6-ejercicios) |
| [2.6 Nodos lifecycle (gestionados)](2_6_lifecycle.md) | Arranque y parada ordenados | Nodos gestionados | Máquina de estados | [Driver como nodo gestionado · controlar sus transiciones](2_6_lifecycle.md#6-ejercicios) |
| [2.7 Componentes y comunicación intra-proceso](2_7_componentes.md) | Copiar imágenes entre procesos es caro | Composición e intra-process | Un proceso vs varios | [Componer cámara + procesado · comparar latencias](2_7_componentes.md#6-ejercicios) |
| [2.8 Testing](2_8_testing.md) | ¿He roto algo? | `pytest`/`gtest`, `launch_testing`, bags | Pipeline de tests | [Tests unitarios · `launch_testing` · regresión con un bag](2_8_testing.md#6-ejercicios) |
| [P2 Proyecto: robot diferencial simulado](proyecto_fase2.md) | Tener un robot propio completo | Robot diferencial simulado | Arquitectura del robot | [URDF, sensores, teleoperación, RViz y tests](proyecto_fase2.md#6-ejercicios) |

## Paquetes y soluciones

Los ejemplos guiados están en `ros2_ws/src/` y las soluciones de los ejercicios con código, en `ros2_ws/src/soluciones/`. El robot del curso está en dos paquetes comunes, que usan los módulos 2.2, 2.3, 2.8, el proyecto P2 y la fase 3:

- [`curso_robot_description`](../../ros2_ws/src/curso_robot_description/): xacro del robot diferencial (con láser, cámara e IMU) y launch para verlo en RViz.
- [`curso_robot_gazebo`](../../ros2_ws/src/curso_robot_gazebo/): mundo de Gazebo, configuración de `ros_gz_bridge` y launch de simulación.

| Módulo | Ejemplo (Python · C++) | Soluciones con código | Soluciones explicadas |
|---|---|---|---|
| [2.1](2_1_tf2.md) | [`m2_1_tf2_py`](../../ros2_ws/src/m2_1_tf2_py/) · [`m2_1_tf2_cpp`](../../ros2_ws/src/m2_1_tf2_cpp/) | [`m2_1_ej1_static_tf`](../../ros2_ws/src/soluciones/m2_1_ej1_static_tf/)<br>[`m2_1_ej2_turtle_chaser_py`](../../ros2_ws/src/soluciones/m2_1_ej2_turtle_chaser_py/)<br>[`m2_1_ej2_turtle_chaser_cpp`](../../ros2_ws/src/soluciones/m2_1_ej2_turtle_chaser_cpp/) | [2_1_tf2.md](soluciones/2_1_tf2.md) |
| [2.2](2_2_urdf_xacro.md) | [`m2_2_urdf_xacro_py`](../../ros2_ws/src/m2_2_urdf_xacro_py/) · [`m2_2_urdf_xacro_cpp`](../../ros2_ws/src/m2_2_urdf_xacro_cpp/) | [`m2_2_ej1_simple_robot`](../../ros2_ws/src/soluciones/m2_2_ej1_simple_robot/) | [2_2_urdf_xacro.md](soluciones/2_2_urdf_xacro.md) |
| [2.3](2_3_gazebo.md) | [`m2_3_gazebo_py`](../../ros2_ws/src/m2_3_gazebo_py/) · [`m2_3_gazebo_cpp`](../../ros2_ws/src/m2_3_gazebo_cpp/) | [`m2_3_ej1_world`](../../ros2_ws/src/soluciones/m2_3_ej1_world/)<br>[`m2_3_ej4_wanderer_py`](../../ros2_ws/src/soluciones/m2_3_ej4_wanderer_py/)<br>[`m2_3_ej4_wanderer_cpp`](../../ros2_ws/src/soluciones/m2_3_ej4_wanderer_cpp/) | [2_3_gazebo.md](soluciones/2_3_gazebo.md) |
| [2.4](2_4_qos_dds.md) | [`m2_4_qos_py`](../../ros2_ws/src/m2_4_qos_py/) · [`m2_4_qos_cpp`](../../ros2_ws/src/m2_4_qos_cpp/) | [`m2_4_ej2_map_listener_py`](../../ros2_ws/src/soluciones/m2_4_ej2_map_listener_py/)<br>[`m2_4_ej2_map_listener_cpp`](../../ros2_ws/src/soluciones/m2_4_ej2_map_listener_cpp/)<br>[`m2_4_ej4_deadline_monitor_py`](../../ros2_ws/src/soluciones/m2_4_ej4_deadline_monitor_py/)<br>[`m2_4_ej4_deadline_monitor_cpp`](../../ros2_ws/src/soluciones/m2_4_ej4_deadline_monitor_cpp/) | [2_4_qos_dds.md](soluciones/2_4_qos_dds.md) |
| [2.5](2_5_executors.md) | [`m2_5_executors_py`](../../ros2_ws/src/m2_5_executors_py/) · [`m2_5_executors_cpp`](../../ros2_ws/src/m2_5_executors_cpp/) | [`m2_5_ej3_sync_call_py`](../../ros2_ws/src/soluciones/m2_5_ej3_sync_call_py/)<br>[`m2_5_ej3_sync_call_cpp`](../../ros2_ws/src/soluciones/m2_5_ej3_sync_call_cpp/) | [2_5_executors.md](soluciones/2_5_executors.md) |
| [2.6](2_6_lifecycle.md) | [`m2_6_lifecycle_py`](../../ros2_ws/src/m2_6_lifecycle_py/) · [`m2_6_lifecycle_cpp`](../../ros2_ws/src/m2_6_lifecycle_cpp/) | [`m2_6_ej1_failing_driver_py`](../../ros2_ws/src/soluciones/m2_6_ej1_failing_driver_py/)<br>[`m2_6_ej1_failing_driver_cpp`](../../ros2_ws/src/soluciones/m2_6_ej1_failing_driver_cpp/)<br>[`m2_6_ej3_lifecycle_manager_py`](../../ros2_ws/src/soluciones/m2_6_ej3_lifecycle_manager_py/)<br>[`m2_6_ej3_lifecycle_manager_cpp`](../../ros2_ws/src/soluciones/m2_6_ej3_lifecycle_manager_cpp/) | [2_6_lifecycle.md](soluciones/2_6_lifecycle.md) |
| [2.7](2_7_componentes.md) | [`m2_7_components_py`](../../ros2_ws/src/m2_7_components_py/) · [`m2_7_components_cpp`](../../ros2_ws/src/m2_7_components_cpp/) | [`m2_7_ej3_image_flipper_py`](../../ros2_ws/src/soluciones/m2_7_ej3_image_flipper_py/)<br>[`m2_7_ej3_image_flipper_cpp`](../../ros2_ws/src/soluciones/m2_7_ej3_image_flipper_cpp/) | [2_7_componentes.md](soluciones/2_7_componentes.md) |
| [2.8](2_8_testing.md) | [`m2_8_testing_py`](../../ros2_ws/src/m2_8_testing_py/) · [`m2_8_testing_cpp`](../../ros2_ws/src/m2_8_testing_cpp/) | [`m2_8_ej1_unit_tests_py`](../../ros2_ws/src/soluciones/m2_8_ej1_unit_tests_py/)<br>[`m2_8_ej1_unit_tests_cpp`](../../ros2_ws/src/soluciones/m2_8_ej1_unit_tests_cpp/)<br>[`m2_8_ej2_launch_test_py`](../../ros2_ws/src/soluciones/m2_8_ej2_launch_test_py/)<br>[`m2_8_ej2_launch_test_cpp`](../../ros2_ws/src/soluciones/m2_8_ej2_launch_test_cpp/)<br>[`m2_8_ej3_bag_regression_py`](../../ros2_ws/src/soluciones/m2_8_ej3_bag_regression_py/)<br>[`m2_8_ej3_bag_regression_cpp`](../../ros2_ws/src/soluciones/m2_8_ej3_bag_regression_cpp/) | [2_8_testing.md](soluciones/2_8_testing.md) |
| [P2](proyecto_fase2.md) | — | [`p2_diff_robot_py`](../../ros2_ws/src/soluciones/p2_diff_robot_py/)<br>[`p2_diff_robot_cpp`](../../ros2_ws/src/soluciones/p2_diff_robot_cpp/) | [proyecto_fase2.md](soluciones/proyecto_fase2.md) |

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
> - **Gazebo Rotary** es la versión recomendada para Rolling y llega como versión previa en los paquetes *vendor* (`gz sim` 11.0.0~pre3 al escribir el curso). No hay paquete `ros-rolling-ros-gz`: se declaran `ros_gz_sim` y `ros_gz_bridge` y rosdep los instala.
> - En SDF 1.12, `<gz_frame_id>` está obsoleto: los sensores usan `<frame_id>`. El sistema `JointStatePublisher` publica a 1 kHz si no se le da `<update_rate>`.
> - `IncludeLaunchDescription` no aísla los argumentos que pasa al launch incluido: pueden sobrescribir los del padre. Se envuelve en `GroupAction`. `LaunchConfigurationEquals` está obsoleto: se usa `IfCondition(EqualsSubstitution(...))`.
> - En rclpy, esperar una TF con timeout dentro de un callback exige un executor multihilo; en C++, el `TransformListener` tiene su propio hilo.
> - En C++, un `LifecycleNode` que no llega a `finalized` avisa al destruirse; la transición `shutdown` se registra como *pre-shutdown callback*. `EventsExecutor` está obsoleto (`EventsCBGExecutor`) y `StaticSingleThreadedExecutor` ya no existe.
> - rclpy no tiene componentes ni comunicación intra-proceso.
> - `colcon test` ejecuta los paquetes en paralelo: los tests de integración deben ir aislados (`EnableRmwIsolation` o `RUNNER run_test_isolated.py`). `ament_cppcheck` se salta con cppcheck 2.19, por lo que esos tests aparecen como *skipped*.
> - `static_transform_publisher` solo admite argumentos con nombre (`--x`, `--frame-id`...).

## Dependencias entre módulos

Una flecha `A --> B` significa «conviene haber hecho A antes de B».

```mermaid
flowchart LR
    F1(Fase 1) --> M21[2.1 TF2]
    M21 --> M22[2.2 URDF/xacro]
    M22 --> M23[2.3 Gazebo]
    F1 --> M24[2.4 QoS y DDS]
    F1 --> M25[2.5 Executors]
    M25 --> M26[2.6 Lifecycle]
    M25 --> M27[2.7 Componentes]
    F1 --> M28[2.8 Testing]
    M23 --> P2(P2 Robot diferencial simulado)
    M24 --> P2
    M26 --> P2
    M28 --> P2
    class M21,M22,M23,M24,M25,M26,M27,M28 mod
    class P2,F1 proj
    classDef mod fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef proj fill:#fff8e1,stroke:#f9a825,color:#5d4037,stroke-width:2px
```

## Para saber más

La referencia principal de cada módulo de esta fase:

- [Introducción a tf2](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Introduction-To-Tf2/Introduction-To-Tf2.html) (módulo [2.1](2_1_tf2.md))
- [Tutoriales de URDF](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/URDF-Main.html) (módulo [2.2](2_2_urdf_xacro.md))
- [Instalación de Gazebo con ROS (tabla de versiones)](https://gazebosim.org/docs/latest/ros_installation/) (módulo [2.3](2_3_gazebo.md))
- [Calidad de servicio (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html) (módulo [2.4](2_4_qos_dds.md))
- [Executors (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html) (módulo [2.5](2_5_executors.md))
- [Nodos gestionados (tutorial y demo)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html) (módulo [2.6](2_6_lifecycle.md))
- [Composición (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html) (módulo [2.7](2_7_componentes.md))
- [Testing (tutorial general)](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/About-testing.html) (módulo [2.8](2_8_testing.md))

[⬅ Anterior](../fase1_basico/proyecto_fase1.md) | [🏠 Índice](../../README.md) | **📂 Fase 2** | [Siguiente ➡](2_1_tf2.md)
