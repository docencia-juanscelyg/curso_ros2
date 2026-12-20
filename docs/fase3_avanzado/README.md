# Fase 3 · Avanzado

[⬅ Anterior](../fase2_intermedio/proyecto_fase2.md) | [🏠 Índice](../../README.md) | **📂 Fase 3** | [Siguiente ➡](3_1_slam_localizacion.md)

En esta fase el robot de la fase 2 aprende a moverse solo. Los módulos se pueden cursar de forma independiente: el diagrama indica qué conviene haber visto antes. Nav2 y EasyNav se estudian con el mismo robot y el mismo escenario para poder compararlos con métricas.

## Objetivos de la fase

Al terminar esta fase serás capaz de:

- Construir mapas con SLAM y localizar el robot con AMCL.
- Configurar y ampliar Nav2 (costmaps, planificadores, controladores, behavior trees).
- Comprender la arquitectura de EasyNav, escribir plugins y comparar ambos stacks con métricas grabadas.
- Desacoplar control y hardware con ros2_control e integrar percepción (imágenes y nubes de puntos).
- Diseñar sistemas distribuidos (multi-robot, Zenoh, micro-ROS) reproducibles y medibles.

## Módulos

| Módulo | Problema | Solución | Diagrama | Ejercicios |
|---|---|---|---|---|
| [3.1 SLAM y localización](3_1_slam_localizacion.md) | No hay mapa y el robot no sabe dónde está | `slam_toolbox`, AMCL | Sensores → mapa → pose | [Mapear el mundo · localizarse con AMCL](3_1_slam_localizacion.md#6-ejercicios) |
| [3.2 Navegación con Nav2](3_2_nav2.md) | Ir de A a B evitando obstáculos | Planificadores, controladores, costmaps, behavior trees | Arquitectura de Nav2 + un BT | [Objetivos desde RViz · ajustar costmaps · modificar un BT](3_2_nav2.md#6-ejercicios) |
| [3.3 EasyNav: arquitectura](3_3_easynav_arquitectura.md) | Los stacks acoplados son difíciles de extender y de analizar | Estado de navegación compartido como única interfaz entre módulos | Módulos en estrella alrededor del estado vs. cadena de Nav2 | [Lanzar un PlayGround · seguir el flujo del estado · comparar con Nav2](3_3_easynav_arquitectura.md#6-ejercicios) |
| [3.4 EasyNav: plugins y mapas](3_4_easynav_plugins_mapas.md) | Adaptar la navegación a exteriores o terreno 3D | Plugins con pluginlib, mapas costmap y NavMap | Ciclo con plugins intercambiables | [Cambiar de planificador · escribir un plugin propio · navegar sobre NavMap](3_4_easynav_plugins_mapas.md#6-ejercicios) |
| [3.5 Comparativa Nav2 vs EasyNav](3_5_comparativa_nav2_easynav.md) | ¿Qué stack conviene a mi robot? | Mismo escenario con los dos stacks, usando el puente `NavigateToPose` | Gráficas de métricas | [Medir latencia, tasa de éxito, tiempo y suavidad, todo grabado en bags](3_5_comparativa_nav2_easynav.md#6-ejercicios) |
| [3.6 ros2_control](3_6_ros2_control.md) | Desacoplar el control del hardware | Hardware interfaces, controller manager | Controlador ↔ interfaz ↔ hardware | [`diff_drive_controller` · hardware interface simulada](3_6_ros2_control.md#6-ejercicios) |
| [3.7 Percepción](3_7_percepcion.md) | Integrar cámaras y nubes de puntos | `cv_bridge`, `image_transport`, PCL | Pipeline de percepción | [Procesar imágenes · filtrar nubes · integrar un detector de deep learning](3_7_percepcion.md#6-ejercicios) |
| [3.8 MoveIt 2 (opcional)](3_8_moveit2.md) | Mover un brazo sin colisiones | Planning scene, planificadores, IK | Arquitectura de MoveIt | [Planificar con un brazo de ejemplo · añadir obstáculos](3_8_moveit2.md#6-ejercicios) |
| [3.9 Sistemas distribuidos y micro-ROS](3_9_distribuido_microros.md) | Varios robots y microcontroladores en el sistema | Namespaces, domain IDs, Zenoh, micro-ROS | Topología de red | [Dos robots · middleware Zenoh · IMU en un microcontrolador](3_9_distribuido_microros.md#6-ejercicios) |
| [3.10 Rendimiento y reproducibilidad](3_10_rendimiento_reproducibilidad.md) | Latencias impredecibles y experimentos difíciles de repetir | `ros2_tracing`, Docker, CI, datasets en bags | Código → contenedor → experimento | [Medir latencias · contenedor + CI · publicar un dataset](3_10_rendimiento_reproducibilidad.md#6-ejercicios) |
| [P3 Proyecto final: navegación autónoma](proyecto_final.md) | Integrar el curso completo | Navegación autónoma en simulación y, si se dispone de él, en un robot real | Arquitectura final | [Experimentos reproducibles y comparados](proyecto_final.md#6-ejercicios) |

## Paquetes y soluciones

Los ejemplos guiados están en `ros2_ws/src/` y las soluciones de los ejercicios con código, en `ros2_ws/src/soluciones/`. Además del robot de la fase 2 ([`curso_robot_description`](../../ros2_ws/src/curso_robot_description/) y [`curso_robot_gazebo`](../../ros2_ws/src/curso_robot_gazebo/)), la fase usa:

- [`curso_navigation`](../../ros2_ws/src/curso_navigation/): el mapa del mundo del curso y la configuración y los launch de slam_toolbox, AMCL, Nav2 y EasyNav, compartidos por los módulos 3.1 a 3.5 y el proyecto final.
- [`m3_5_benchmark_interfaces`](../../ros2_ws/src/m3_5_benchmark_interfaces/): el mensaje `NavTrial` con las métricas de cada intento de navegación.
- `src/externos/`: Nav2, slam_toolbox y EasyNav compilados desde su código fuente (ver abajo).

| Módulo | Ejemplo (Python · C++) | Soluciones con código | Soluciones explicadas |
|---|---|---|---|
| [3.1](3_1_slam_localizacion.md) | [`m3_1_slam_py`](../../ros2_ws/src/m3_1_slam_py/) · [`m3_1_slam_cpp`](../../ros2_ws/src/m3_1_slam_cpp/) | — | [3_1_slam_localizacion.md](soluciones/3_1_slam_localizacion.md) |
| [3.2](3_2_nav2.md) | [`m3_2_nav2_py`](../../ros2_ws/src/m3_2_nav2_py/) · [`m3_2_nav2_cpp`](../../ros2_ws/src/m3_2_nav2_cpp/) | [`m3_2_ej3_custom_bt`](../../ros2_ws/src/soluciones/m3_2_ej3_custom_bt/) | [3_2_nav2.md](soluciones/3_2_nav2.md) |
| [3.3](3_3_easynav_arquitectura.md) | [`m3_3_easynav_py`](../../ros2_ws/src/m3_3_easynav_py/) · [`m3_3_easynav_cpp`](../../ros2_ws/src/m3_3_easynav_cpp/) | [`m3_3_ej4_patrol_py`](../../ros2_ws/src/soluciones/m3_3_ej4_patrol_py/)<br>[`m3_3_ej4_patrol_cpp`](../../ros2_ws/src/soluciones/m3_3_ej4_patrol_cpp/) | [3_3_easynav_arquitectura.md](soluciones/3_3_easynav_arquitectura.md) |
| [3.4](3_4_easynav_plugins_mapas.md) | [`m3_4_easynav_plugins_py`](../../ros2_ws/src/m3_4_easynav_plugins_py/) · [`m3_4_easynav_plugins_cpp`](../../ros2_ws/src/m3_4_easynav_plugins_cpp/) | [`m3_4_ej2_straight_planner_cpp`](../../ros2_ws/src/soluciones/m3_4_ej2_straight_planner_cpp/)<br>[`m3_4_ej3_navmap`](../../ros2_ws/src/soluciones/m3_4_ej3_navmap/)<br>[`m3_4_ej4_safe_carrot_cpp`](../../ros2_ws/src/soluciones/m3_4_ej4_safe_carrot_cpp/) | [3_4_easynav_plugins_mapas.md](soluciones/3_4_easynav_plugins_mapas.md) |
| [3.5](3_5_comparativa_nav2_easynav.md) | [`m3_5_benchmark_py`](../../ros2_ws/src/m3_5_benchmark_py/) · [`m3_5_benchmark_cpp`](../../ros2_ws/src/m3_5_benchmark_cpp/) | — | [3_5_comparativa_nav2_easynav.md](soluciones/3_5_comparativa_nav2_easynav.md) |
| [3.6](3_6_ros2_control.md) | [`m3_6_ros2_control_py`](../../ros2_ws/src/m3_6_ros2_control_py/) · [`m3_6_ros2_control_cpp`](../../ros2_ws/src/m3_6_ros2_control_cpp/) | [`m3_6_ej2_motor_lag_cpp`](../../ros2_ws/src/soluciones/m3_6_ej2_motor_lag_cpp/) | [3_6_ros2_control.md](soluciones/3_6_ros2_control.md) |
| [3.7](3_7_percepcion.md) | [`m3_7_perception_py`](../../ros2_ws/src/m3_7_perception_py/) · [`m3_7_perception_cpp`](../../ros2_ws/src/m3_7_perception_cpp/) | [`m3_7_ej2_nearest_obstacle_py`](../../ros2_ws/src/soluciones/m3_7_ej2_nearest_obstacle_py/)<br>[`m3_7_ej2_nearest_obstacle_cpp`](../../ros2_ws/src/soluciones/m3_7_ej2_nearest_obstacle_cpp/) | [3_7_percepcion.md](soluciones/3_7_percepcion.md) |
| [3.8](3_8_moveit2.md) | [`m3_8_moveit_py`](../../ros2_ws/src/m3_8_moveit_py/) · [`m3_8_moveit_cpp`](../../ros2_ws/src/m3_8_moveit_cpp/) | [`m3_8_ej2_scene_py`](../../ros2_ws/src/soluciones/m3_8_ej2_scene_py/)<br>[`m3_8_ej2_scene_cpp`](../../ros2_ws/src/soluciones/m3_8_ej2_scene_cpp/) | [3_8_moveit2.md](soluciones/3_8_moveit2.md) |
| [3.9](3_9_distribuido_microros.md) | [`m3_9_distributed_py`](../../ros2_ws/src/m3_9_distributed_py/) · [`m3_9_distributed_cpp`](../../ros2_ws/src/m3_9_distributed_cpp/) | [`m3_9_ej3_mcu_imu_py`](../../ros2_ws/src/soluciones/m3_9_ej3_mcu_imu_py/)<br>[`m3_9_ej3_mcu_imu_cpp`](../../ros2_ws/src/soluciones/m3_9_ej3_mcu_imu_cpp/) | [3_9_distribuido_microros.md](soluciones/3_9_distribuido_microros.md) |
| [3.10](3_10_rendimiento_reproducibilidad.md) | [`m3_10_performance_py`](../../ros2_ws/src/m3_10_performance_py/) · [`m3_10_performance_cpp`](../../ros2_ws/src/m3_10_performance_cpp/) | [`m3_10_ej2_docker_ci`](../../ros2_ws/src/soluciones/m3_10_ej2_docker_ci/)<br>[`m3_10_ej3_dataset`](../../ros2_ws/src/soluciones/m3_10_ej3_dataset/)<br>[`m3_10_ej4_intra_process_cpp`](../../ros2_ws/src/soluciones/m3_10_ej4_intra_process_cpp/) | [3_10_rendimiento_reproducibilidad.md](soluciones/3_10_rendimiento_reproducibilidad.md) |
| [P3](proyecto_final.md) | — | [`p3_autonomous_nav_py`](../../ros2_ws/src/soluciones/p3_autonomous_nav_py/)<br>[`p3_autonomous_nav_cpp`](../../ros2_ws/src/soluciones/p3_autonomous_nav_cpp/) | [proyecto_final.md](soluciones/proyecto_final.md) |

### Nav2, slam_toolbox y EasyNav desde el código fuente

Al escribir el curso, ninguno de estos stacks tiene paquetes binarios de Rolling para Ubuntu 26.04 (`apt-cache policy ros-rolling-nav2-bringup` no ofrece candidato), así que se clonan en `src/externos/` con [`vcstool`](https://github.com/dirk-thomas/vcstool) a partir de [`ros2_ws/fase3.repos`](../../ros2_ws/fase3.repos), que fija el repositorio y la rama de cada uno:

| Repositorio | Rama | Para qué |
|---|---|---|
| [ros-navigation/navigation2](https://github.com/ros-navigation/navigation2) | `main` | Nav2 (3.2, 3.5, P3) |
| [SteveMacenski/slam_toolbox](https://github.com/SteveMacenski/slam_toolbox) | `ros2` | SLAM (3.1) |
| [EasyNavigation/EasyNavigation](https://github.com/EasyNavigation/EasyNavigation) | `rolling` | Núcleo de EasyNav (3.3) |
| [EasyNavigation/easynav_plugins](https://github.com/EasyNavigation/easynav_plugins) | `rolling` | Plugins de mapas, localización, planificación y control (3.3, 3.4) |
| [EasyNavigation/NavMap](https://github.com/EasyNavigation/NavMap) | `rolling` | Mapas NavMap (3.4) |
| [EasyNavigation/easynav_playgrounds](https://github.com/EasyNavigation/easynav_playgrounds) | `rolling` | PlayGrounds de ejemplo (3.3) |
| [EasyNavigation/easynav_nav2_bridge](https://github.com/EasyNavigation/easynav_nav2_bridge) | `rolling` | Puente `NavigateToPose` (3.5) |
| [fmrico/yaets](https://github.com/fmrico/yaets) | `rolling` | Trazas de tiempos que usa EasyNav |

Las dependencias de estos paquetes se siguen resolviendo con rosdep. Algunos repositorios traen un `pixi.toml`: el curso no lo usa.

Las ramas avanzan. Si algo deja de compilar o se comporta distinto, [`ros2_ws/fase3_exacto.repos`](../../ros2_ws/fase3_exacto.repos) fija los **commits exactos** con los que se obtuvieron todas las salidas de la fase 3: usa `vcs import src/externos < fase3_exacto.repos` (sin `--shallow`, para poder llegar a un commit concreto).

El plugin `rqt_controller_manager` (3.6) tampoco tiene binario, aunque el resto de ros2_control sí. Solo hace falta esa carpeta del repositorio, así que no va en `fase3.repos` (vcstool no sabe clonar una parte): se clona con un *sparse checkout* en el tag que coincide con el ros2_control instalado (6.14.0 al escribir el curso; ver la nota del módulo [3.6](3_6_ros2_control.md#4-inspección-y-depuración)).

```bash
cd curso_ros2/ros2_ws
vcs import --shallow src/externos < fase3.repos
git -C src/externos clone --filter=blob:none --sparse --depth 1 --branch 6.14.0 \
    https://github.com/ros-controls/ros2_control.git
git -C src/externos/ros2_control sparse-checkout set rqt_controller_manager
source /opt/ros/rolling/setup.bash
rosdep install --from-paths src --ignore-src -r -y
# 1) Los stacks externos, sin sus tests (unos 5 min en un equipo de 32 hilos)
colcon build --symlink-install --packages-up-to nav2_bringup nav2_simple_commander \
  nav2_rviz_plugins slam_toolbox easynav easynav_playground_kobuki easynav_nav2_bridge \
  --cmake-args -DBUILD_TESTING=OFF
# 2) El resto del curso
colcon build --symlink-install --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
# Tests solo de los paquetes del curso: se excluyen los de src/externos
colcon test --packages-skip $(colcon list --base-paths src/externos --names-only)
colcon test-result --verbose
source install/setup.bash
```

> **Notas de Rolling que afectan a toda la fase** (cada módulo las explica en su contexto):
> - Sin binarios de Nav2, slam_toolbox, EasyNav, `rqt_controller_manager` ni del agente de micro-ROS para Ubuntu 26.04: los cuatro primeros se compilan desde `src/externos/`; el agente de micro-ROS se usa con su imagen oficial de Docker (3.9).
> - `panda_moveit_config` no está en apt y su código declara `moveit_fake_controller_manager`, que ya no existe: el módulo 3.8 usa el brazo **PRBT** (`moveit_resources_prbt_moveit_config`), que sí se instala con rosdep.
> - Nav2: `bt_navigator` rechaza objetivos hasta que está activo aunque la acción ya exista, así que los clientes reintentan; en el controlador RPP, `desired_linear_vel` ahora se llama `max_linear_vel`; `NavigateThroughPoses.poses` es de tipo `nav_msgs/Goals`.
> - EasyNav: con `use_cmd_vel_stamped` publica en `cmd_vel_stamped` (se remapea a `/cmd_vel`); sin permiso para `SCHED_FIFO` funciona con prioridad normal.
> - El launch común de Gazebo lanza `gz sim` **sin shell**: con `ros_gz_sim/gz_sim.launch.py`, un launch que termina solo (como el de la comparativa 3.5) deja el servidor de Gazebo huérfano (módulo [2.3](../fase2_intermedio/2_3_gazebo.md)).

## Dependencias entre módulos

Una flecha `A --> B` significa «conviene haber hecho A antes de B».

```mermaid
flowchart LR
    F2(Fase 2) --> M31[3.1 SLAM y localización]
    M31 --> M32[3.2 Nav2]
    M31 --> M33[3.3 EasyNav: arquitectura]
    M33 --> M34[3.4 EasyNav: plugins y mapas]
    M32 --> M35[3.5 Nav2 vs EasyNav]
    M34 --> M35
    F2 --> M36[3.6 ros2_control]
    F2 --> M37[3.7 Percepción]
    F2 --> M38[3.8 MoveIt 2]
    F2 --> M39[3.9 Distribuido y micro-ROS]
    F2 --> M310[3.10 Rendimiento y reproducibilidad]
    M35 --> P3(P3 Proyecto final)
    M310 --> P3
    class M31,M32,M33,M34,M35,M36,M37,M38,M39,M310 mod
    class P3,F2 proj
    classDef mod fill:#e3f2fd,stroke:#1565c0,color:#0d47a1
    classDef proj fill:#fff8e1,stroke:#f9a825,color:#5d4037,stroke-width:2px
```

## Para saber más

La referencia principal de cada módulo de esta fase:

- [Nav2: navegar mientras se cartografía (SLAM)](https://docs.nav2.org/rolling/tutorials/general_tutorials/navigation2_with_slam/navigation2_with_slam/) (módulo [3.1](3_1_slam_localizacion.md))
- [Nav2: primeros pasos](https://docs.nav2.org/rolling/getting_started/) y [conceptos de navegación](https://docs.nav2.org/rolling/getting_started/navigation_concepts/) (módulo [3.2](3_2_nav2.md))
- [Documentación de EasyNav](https://easynavigation.github.io/) (módulo [3.3](3_3_easynav_arquitectura.md))
- [Escribir y usar plugins con pluginlib (C++)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Pluginlib.html) (módulo [3.4](3_4_easynav_plugins_mapas.md))
- [Configuración de `bt_navigator` y la acción `NavigateToPose` (Nav2)](https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/) (módulo [3.5](3_5_comparativa_nav2_easynav.md))
- [ros2_control: Getting Started](https://control.ros.org/rolling/doc/getting_started/getting_started.html) (módulo [3.6](3_6_ros2_control.md))
- [cv_bridge (código y tutoriales)](https://github.com/ros-perception/vision_opencv/tree/rolling/cv_bridge) (módulo [3.7](3_7_percepcion.md))
- [Documentación de MoveIt 2 (rama main)](https://moveit.picknik.ai/main/index.html) (módulo [3.8](3_8_moveit2.md))
- [About Domain ID](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Domain-ID.html) (módulo [3.9](3_9_distribuido_microros.md))
- [Tracing: trazar y analizar una aplicación con ros2_tracing](https://docs.ros.org/en/rolling/Developer-Tools/Introspection-and-analysis/Tracing/ROS2-Tracing-Trace-and-Analyze.html) (módulo [3.10](3_10_rendimiento_reproducibilidad.md))

[⬅ Anterior](../fase2_intermedio/proyecto_fase2.md) | [🏠 Índice](../../README.md) | **📂 Fase 3** | [Siguiente ➡](3_1_slam_localizacion.md)
