# Chuleta de comandos

[⬅ Anterior](glosario.md) | [🏠 Índice](../README.md) | [Siguiente ➡](capturas_pendientes.md)

> Se amplía en cada etapa del curso. `<...>` indica un valor que debes sustituir. Entre paréntesis, el módulo donde se explica.

## Contenido

- [Entorno](#entorno)
- [rosdep](#rosdep)
- [colcon](#colcon)
- [Paquetes y nodos](#paquetes-y-nodos)
- [Topics](#topics)
- [Interfaces](#interfaces)
- [Servicios](#servicios)
- [Acciones](#acciones)
- [Parámetros](#parámetros)
- [Launch](#launch)
- [TF2](#tf2)
- [URDF y xacro](#urdf-y-xacro)
- [Simulación (Gazebo)](#simulación-gazebo)
- [Lifecycle](#lifecycle)
- [Componentes](#componentes)
- [Tests](#tests)
- [Navegación: SLAM y Nav2](#navegación-slam-y-nav2)
- [EasyNav](#easynav)
- [Comparativa y proyecto final](#comparativa-y-proyecto-final)
- [ros2_control](#ros2_control)
- [Percepción](#percepción)
- [Sistemas distribuidos](#sistemas-distribuidos)
- [MoveIt](#moveit)
- [Rendimiento y trazas](#rendimiento-y-trazas)
- [Bags (rosbag2)](#bags-rosbag2)
- [Herramientas gráficas](#herramientas-gráficas)
- [Depuración y diagnóstico](#depuración-y-diagnóstico)
- [Docker](#docker)
- [Para saber más](#para-saber-más)

## Entorno

| Comando | Qué hace |
|---|---|
| `source /opt/ros/rolling/setup.bash` | Activa ROS 2 Rolling (underlay) en esta terminal (0) |
| `source install/setup.bash` | Activa el workspace compilado (overlay) y su underlay; se ejecuta desde `ros2_ws/` (0, 1.1) |
| `source install/local_setup.bash` | Activa solo este workspace, sin su underlay (1.1) |
| `echo $AMENT_PREFIX_PATH \| tr ':' '\n'` | Muestra las capas activas en orden de búsqueda (1.1) |
| `printenv \| grep -E 'ROS\|RMW'` | Variables de ROS: distribución, dominio, middleware (0) |
| `export ROS_DOMAIN_ID=5` | Cambia el dominio de esta terminal (0) |
| `export RMW_IMPLEMENTATION=rmw_fastrtps_cpp` | Elige el middleware (0) |
| `ros2 doctor --report \| grep -A1 "RMW MIDDLEWARE"` | Middleware detectado (2.4) |
| `RMW_IMPLEMENTATION=rmw_fastrtps_cpp ros2 run <pkg> <exe>` | Cambia el middleware solo para ese proceso (2.4) |

## rosdep

| Comando | Qué hace |
|---|---|
| `sudo rosdep init` | Inicializa rosdep (una vez por equipo) (0) |
| `rosdep update` | Actualiza la base de datos de claves (**sin sudo**) (0) |
| `rosdep install --from-paths src --ignore-src -r -y` | Instala las dependencias de todos los paquetes de `src/` (0) |
| `rosdep check --from-paths src --ignore-src` | Comprueba si falta alguna dependencia, sin instalar nada (0) |
| `rosdep resolve <clave>` | Muestra a qué paquete del sistema corresponde una clave (0) |

## colcon

| Comando | Qué hace |
|---|---|
| `colcon build --symlink-install` | Compila todo el workspace (0, 1.1) |
| `colcon build --symlink-install --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON` | Ídem, generando `compile_commands.json` para IntelliSense (0) |
| `colcon build --packages-select <pkg>` | Compila solo ese paquete (1.1) |
| `colcon build --packages-up-to <pkg>` | Compila ese paquete y sus dependencias del workspace (1.1) |
| `colcon build --packages-above <pkg>` | Recompila un paquete y todos los que dependen de él (1.4) |
| `colcon build --cmake-args -DCMAKE_BUILD_TYPE=Debug` | Compila con símbolos de depuración (0) |
| `colcon build --merge-install` | Instala todos los paquetes en un único prefijo (1.1) |
| `colcon list` / `colcon graph` | Lista los paquetes / muestra sus dependencias (1.1) |
| `colcon test` / `colcon test-result --verbose` | Ejecuta los tests / muestra el resultado detallado (0) |
| `less log/latest_build/<pkg>/stdout_stderr.log` | Salida completa de la última compilación de un paquete (1.1) |
| `rm -rf build install log` | Limpia el workspace (0) |
| `colcon test --packages-select <pkg>` | Ejecuta los tests de un paquete (2.8) |
| `colcon test --event-handlers console_direct+` | Muestra la salida de los tests en vivo (2.8) |
| `colcon test-result --all` | Lista todos los archivos de resultados (2.8) |
| `colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release` | Compila optimizado (para medir rendimiento) (2.7) |

## Paquetes y nodos

| Comando | Qué hace |
|---|---|
| `ros2 pkg create --build-type ament_python --dependencies rclpy --node-name <nodo> <pkg>` | Crea un paquete Python con un nodo (1.1) |
| `ros2 pkg create --build-type ament_cmake --dependencies rclcpp --node-name <nodo> <pkg>` | Crea un paquete C++ con un nodo (1.1) |
| `ros2 pkg prefix <pkg>` | Capa (prefijo) en la que está instalado un paquete (1.1) |
| `ros2 pkg executables <pkg>` | Ejecutables de un paquete (1.1) |
| `ros2 run <pkg> <exe>` | Ejecuta un nodo (0) |
| `ros2 run <pkg> <exe> --ros-args -r __node:=<nombre> -r __ns:=/<ns>` | Lo ejecuta con otro nombre o namespace (1.2) |
| `ros2 node list` / `ros2 node list --all` | Nodos activos / incluidos los ocultos (`_...`) (1.2) |
| `ros2 node info /<nodo>` | Publicadores, suscriptores, servicios y acciones de un nodo (1.2) |

## Topics

| Comando | Qué hace |
|---|---|
| `ros2 topic list -t` | Lista los topics con su tipo (1.3) |
| `ros2 topic list --include-hidden-topics` | Incluye los topics ocultos (p. ej. `_action/feedback`) (1.6) |
| `ros2 topic echo <topic> [--once]` | Muestra los mensajes de un topic (1.3) |
| `ros2 topic echo <topic> --field <campo>` | Muestra solo un campo (1.8) |
| `ros2 topic hz <topic>` | Mide la frecuencia real de publicación (1.3) |
| `ros2 topic bw <topic>` | Mide el ancho de banda que usa un topic (1.8) |
| `ros2 topic info -v <topic>` | Publicadores, suscriptores y su QoS (1.3) |
| `ros2 topic pub --once <topic> <tipo> "<yaml>"` | Publica un mensaje a mano (`--rate N` para repetir) (1.3) |
| `ros2 topic info -v /<topic>` | QoS de cada publicador y suscriptor (2.4, P2) |
| `ros2 topic echo --qos-reliability best_effort --qos-durability transient_local /<topic>` | Se suscribe con un QoS concreto (por defecto, `echo` se adapta al publicador) (2.4) |
| `ros2 topic echo --once /scan --no-arr` | Un mensaje, sin los arrays (2.4) |
| `ros2 topic echo --once /odom --field pose.pose.position.x` | Muestra un solo campo (2.4, P2) |
| `ros2 topic hz /<topic> --window 20` | Frecuencia real; un `max` alto delata un callback bloqueante (2.5) |

## Interfaces

| Comando | Qué hace |
|---|---|
| `ros2 interface list [-m\|-s\|-a]` | Lista las interfaces (o solo mensajes, servicios o acciones) (1.4) |
| `ros2 interface package <pkg>` | Interfaces de un paquete (1.4) |
| `ros2 interface show <tipo> [--no-comments]` | Definición, con los tipos anidados expandidos (1.4) |
| `ros2 interface proto <tipo>` | Plantilla YAML para `ros2 topic pub` o `ros2 service call` (1.4) |
| `ROS_PYTHON_CHECK_FIELDS=1 ros2 run ...` | Activa la comprobación de tipos de los campos en Python (1.4) |

## Servicios

| Comando | Qué hace |
|---|---|
| `ros2 service list -t` | Lista los servicios con su tipo (1.5) |
| `ros2 service list --include-hidden-services` | Incluye los servicios ocultos (p. ej. `_action/...`) (1.6) |
| `ros2 service type /<srv>` | Muestra el tipo de un servicio (1.5) |
| `ros2 service find <tipo>` | Servicios que usan ese tipo (1.5) |
| `ros2 service info /<srv>` | Número de clientes y servidores (1.5) |
| `ros2 service call /<srv> <tipo> "{campo: valor}"` | Llama a un servicio desde la terminal (1.5) |

## Acciones

| Comando | Qué hace |
|---|---|
| `ros2 action list -t` | Lista las acciones con su tipo (1.6) |
| `ros2 action info /<accion>` | Clientes y servidores de una acción (1.6) |
| `ros2 action type /<accion>` | Muestra el tipo de una acción (1.6) |
| `ros2 action send_goal --feedback /<accion> <tipo> "{...}"` | Envía un objetivo y muestra el feedback (Ctrl+C lo cancela) (1.6) |
| `ros2 service call /<accion>/_action/cancel_goal action_msgs/srv/CancelGoal "{}"` | Cancela todos los objetivos de una acción (no existe `ros2 action cancel`) (1.6) |
| `ros2 topic echo /<accion>/_action/status` | Estado de los objetivos (1 aceptado, 2 en ejecución, 3 cancelándose, 4 terminado, 5 cancelado, 6 abortado) (P1) |

## Parámetros

| Comando | Qué hace |
|---|---|
| `ros2 param list [/<nodo>]` | Lista los parámetros (1.7) |
| `ros2 param get /<nodo> <param>` | Lee un parámetro (1.7) |
| `ros2 param describe /<nodo> <param>` | Tipo, descripción y rango de un parámetro (1.7) |
| `ros2 param set /<nodo> <param> <valor>` | Cambia un parámetro en caliente (1.7) |
| `ros2 param dump /<nodo> > params.yaml` | Guarda los parámetros de un nodo en YAML (no redirijas stderr al archivo) (1.7) |
| `ros2 param load /<nodo> params.yaml` | Carga parámetros desde un YAML (1.7) |
| `ros2 run <pkg> <exe> --ros-args -p <param>:=<valor>` | Fija un parámetro al arrancar (1.7) |
| `ros2 run <pkg> <exe> --ros-args --params-file <f>.yaml` | Carga un archivo de parámetros al arrancar (1.7) |
| `ros2 run <pkg> <exe> --ros-args -r <origen>:=<destino>` | Remapea un nombre (1.7) |

## Launch

| Comando | Qué hace |
|---|---|
| `ros2 launch <pkg> <archivo>.launch.py` | Arranca un sistema descrito en un launch file (1.7) |
| `ros2 launch <pkg> <archivo>.launch.py <arg>:=<valor>` | Pasa un argumento de launch (1.7) |
| `ros2 launch <pkg> <archivo>.launch.py -s` | Muestra los argumentos que acepta (`--show-args`) (1.7) |

## TF2

| Comando | Qué hace |
|---|---|
| `ros2 run tf2_ros tf2_echo <destino> <origen>` | Imprime cada segundo la transformación entre dos frames (2.1) |
| `ros2 run tf2_ros tf2_monitor <destino> <origen>` | Mide la cadena, la frecuencia y el retraso de las TF (2.1) |
| `ros2 run tf2_tools view_frames` | Escucha 5 s y genera `frames_<fecha>.pdf/.gv` con el árbol (2.1) |
| `ros2 run tf2_ros static_transform_publisher --x X --z Z --yaw Y --frame-id P --child-frame-id H` | Publica una TF estática (en Rolling, solo con argumentos con nombre) (2.1) |
| `ros2 topic info /tf_static -v` | Publicadores y QoS (`TRANSIENT_LOCAL`) de las TF estáticas (2.1) |

## URDF y xacro

| Comando | Qué hace |
|---|---|
| `xacro robot.urdf.xacro [arg:=valor] > robot.urdf` | Genera el URDF a partir del xacro (2.2) |
| `check_urdf robot.urdf` | Valida el URDF y muestra su árbol de links (2.2) |
| `urdf_to_graphviz robot.urdf <nombre>` | Genera `<nombre>.gv/.pdf` con links, joints y orígenes (2.2) |
| `ros2 launch curso_robot_description display.launch.py [joint_states:=gui\|jsp\|none]` | Muestra el robot del curso en RViz (2.2) |
| `ros2 param get /robot_state_publisher robot_description` | URDF que está usando `robot_state_publisher` (2.2) |
| `ros2 topic echo /joint_states --once` | Estado actual de los joints (2.2) |

## Simulación (Gazebo)

| Comando | Qué hace |
|---|---|
| `ros2 launch curso_robot_gazebo sim.launch.py [gui:=false] [rviz:=true]` | Simulación del robot del curso (2.3) |
| `gz topic -l` | Topics de Gazebo (no los de ROS) (2.3) |
| `gz model --list` | Modelos del mundo (2.3) |
| `gz model -m curso_robot -p` | Pose real del robot en Gazebo (2.3) |
| `ros2 run ros_gz_sim create -file <modelo>.sdf -name <n> -x 0 -y 0` | Inserta un modelo en el mundo en marcha (2.3) |
| `ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p stamped:=true` | Teleoperación con `TwistStamped` (2.3, P2) |
| `... -r cmd_vel:=cmd_vel_in` | Teleoperación a través del filtro de seguridad (P2) |

## Lifecycle

| Comando | Qué hace |
|---|---|
| `ros2 lifecycle nodes` | Lista los nodos gestionados (2.6) |
| `ros2 lifecycle get /<nodo>` | Estado actual del nodo (2.6) |
| `ros2 lifecycle list /<nodo>` | Transiciones posibles desde el estado actual (2.6) |
| `ros2 lifecycle set /<nodo> configure` | Pide una transición (`configure`, `activate`, `deactivate`, `cleanup`, `shutdown`) (2.6) |
| `ros2 service call /<nodo>/change_state lifecycle_msgs/srv/ChangeState "{transition: {id: 1}}"` | Lo mismo, llamando directamente al servicio (2.6) |
| `ros2 topic echo /<nodo>/transition_event` | Transiciones según ocurren (2.6) |

## Componentes

| Comando | Qué hace |
|---|---|
| `ros2 run rclcpp_components component_container` | Arranca un contenedor vacío (`/ComponentManager`) (2.7) |
| `ros2 component types` | Componentes registrados (2.7) |
| `ros2 component load /ComponentManager <pkg> <Clase> -e use_intra_process_comms:=true` | Carga un componente con intra-proceso (2.7) |
| `ros2 component list` | Contenedores y componentes cargados, con su id (2.7) |
| `ros2 component unload /ComponentManager <id>` | Descarga un componente (2.7) |
| `ros2 service list --include-hidden-services` | Incluye los servicios ocultos (`_container/...`) (2.7) |

## Tests

| Comando | Qué hace |
|---|---|
| `launch_test <archivo>.py` | Ejecuta un test de `launch_testing` (2.8) |
| `python3 -m pytest -v -k <patrón> test/<archivo>.py` | Ejecuta tests de pytest filtrados (2.8) |
| `./build/<pkg>/<test> --gtest_filter='*Patrón*'` | Ejecuta un gtest filtrado (2.8) |

## Navegación: SLAM y Nav2

Nav2 y slam_toolbox se compilan desde `src/externos` (`vcs import --shallow src/externos < fase3.repos`, en `ros2_ws/`).

| Comando | Qué hace |
|---|---|
| `ros2 launch curso_navigation slam.launch.py` | Simulación + slam_toolbox para hacer un mapa (3.1) |
| `ros2 run nav2_map_server map_saver_cli -f <nombre> --ros-args -p use_sim_time:=true` | Guarda el mapa en `<nombre>.yaml` + `.pgm` (3.1) |
| `ros2 service call /slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph "{filename: '<ruta>'}"` | Guarda el grafo de poses de slam_toolbox (3.1) |
| `ros2 launch curso_navigation localization.launch.py x:=<x> y:=<y>` | `map_server` + AMCL con pose inicial (3.1) |
| `ros2 service call /reinitialize_global_localization std_srvs/srv/Empty` | Reparte las partículas de AMCL por todo el mapa (3.1) |
| `ros2 launch curso_navigation nav2.launch.py` | Simulación + localización + Nav2 + RViz (3.2) |
| `ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose "{pose: {header: {frame_id: map}, pose: {position: {x: 3.5, y: -0.5}}}}" --feedback` | Envía un objetivo de navegación (Nav2 o el puente de EasyNav) (3.2, 3.5) |
| `ros2 param set /global_costmap/global_costmap inflation_layer.inflation_radius 0.3` | Cambia la inflación en caliente (3.2) |
| `ros2 lifecycle get /bt_navigator` | Estado de un servidor de Nav2 (3.2) |

## EasyNav

| Comando | Qué hace |
|---|---|
| `ros2 launch curso_navigation easynav.launch.py` | Simulación + EasyNav para curso_robot (3.3) |
| `ros2 launch curso_navigation easynav.launch.py nav2_bridge:=true` | Lo mismo, con el puente `NavigateToPose` (3.5) |
| `ros2 launch easynav_playground_kobuki easynav_costmap_rpp.launch.yaml` | PlayGround del Kobuki (3.3) |
| `ros2 easynav nav_state --duration 3` | Contenido del NavState (3.3) |
| `ros2 easynav goal_info --duration 3` | Objetivo activo y distancias (3.3) |
| `ros2 easynav navigation_control --duration 3` | Mensajes del protocolo `/easynav_control` (3.3) |
| `ros2 easynav timestats --duration 3` | Tiempo y frecuencia de cada función de EasyNav (3.3) |
| `ros2 easynav pause` / `ros2 easynav resume` | Pausa y reanuda la navegación activa (3.3) |
| `ros2 easynav plugins --controller` | Plugins registrados de un tipo (3.4) |
| `ros2 lifecycle set /system_node deactivate` | Detiene EasyNav para reconfigurarlo en marcha (3.4) |

## Comparativa y proyecto final

| Comando | Qué hace |
|---|---|
| `ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=<nav2\|easynav> language:=<py\|cpp> runs:=3` | Experimento completo: simulación + stack + benchmark + bag (3.5) |
| `ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=easynav overrides_file:=$PWD/cambios.yaml label:=variante bag:=bench_variante` | Experimento con parámetros de EasyNav cambiados y otra etiqueta (3.5) |
| `ros2 run m3_5_benchmark_py analyze_benchmark <bag1> <bag2> --plot cmp.png --csv intentos.csv` | Tabla de métricas y gráficas a partir de los bags (3.5) |
| `ros2 launch p3_autonomous_nav_py p3.launch.py stack:=<nav2\|easynav>` | Patrulla autónoma del proyecto final (P3) |
| `ros2 service call /patrol_manager/pause std_srvs/srv/SetBool "{data: true}"` | Pausa la patrulla (`false` la reanuda) (P3) |
| `ros2 launch p3_autonomous_nav_py p3.launch.py patrol_file:=$PWD/ruta.yaml record:=true` | Patrulla con otra ruta, grabando la misión en un bag (P3) |
| `ros2 lifecycle set /patrol_manager deactivate` | Detiene la misión entera; `activate` la reanuda por el mismo waypoint (P3) |
| `vcs export --exact src/externos > fase3_exacto.repos` | Fija los commits exactos de los repositorios clonados (P3) |

## ros2_control

| Comando | Qué hace |
|---|---|
| `ros2 launch curso_robot_gazebo sim.launch.py use_ros2_control:=true` | Simulación con gz_ros2_control + diff_drive_controller (3.6) |
| `ros2 control list_controllers` | Controladores cargados y su estado (3.6) |
| `ros2 control list_hardware_components` | Componentes de hardware y su estado (3.6) |
| `ros2 control list_hardware_interfaces` | Interfaces de mando y de estado, y quién las reclama (3.6) |
| `ros2 control switch_controllers --deactivate <c> --activate <c>` | Activa o desactiva controladores (3.6) |
| `ros2 control list_controller_types` | Tipos de controlador disponibles (plugins) (3.6) |
| `ros2 run rqt_controller_manager rqt_controller_manager` | Interfaz gráfica del controller_manager; elige `/controller_manager` en el desplegable (3.6) |
| `git -C src/externos clone --filter=blob:none --sparse --depth 1 --branch 6.14.0 https://github.com/ros-controls/ros2_control.git` y `git -C src/externos/ros2_control sparse-checkout set rqt_controller_manager` | Clona solo `rqt_controller_manager`, que no tiene binario para Ubuntu 26.04 (3.6) |

## Percepción

| Comando | Qué hace |
|---|---|
| `ros2 launch curso_robot_gazebo sim.launch.py use_depth_camera:=true` | Simulación con cámara RGB-D (3.7) |
| `ros2 topic echo --once /depth_camera/points --field header` | Frame y marca de tiempo de la nube de puntos (3.7) |

## Sistemas distribuidos

| Comando | Qué hace |
|---|---|
| `ROS_DOMAIN_ID=<n> ros2 ...` | Ejecuta en otro dominio (un grafo aislado) (3.9) |
| `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ros2 ...` | Limita el descubrimiento a la propia máquina (`OFF`: sin descubrimiento) (3.9) |
| `printenv \| grep -E 'ROS\|RMW'` | Variables de entorno de ROS 2 activas (3.9) |
| `ros2 run <pkg> <exe> --ros-args -r __ns:=/robot2` | Ejecuta un nodo en un namespace (3.9) |
| `ros2 launch curso_robot_gazebo multi_robot.launch.py` | Dos robots con namespaces en Gazebo (3.9) |
| `RMW_IMPLEMENTATION=rmw_zenoh_cpp ros2 run rmw_zenoh_cpp rmw_zenohd` | Router de Zenoh (los nodos también necesitan `RMW_IMPLEMENTATION=rmw_zenoh_cpp`) (3.9) |
| `docker run -it --rm --net=host microros/micro-ros-agent:rolling udp4 --port 8888` | Agente de micro-ROS en Docker (3.9) |

## MoveIt

| Comando | Qué hace |
|---|---|
| `ros2 launch m3_8_moveit_cpp prbt_moveit.launch.py rviz:=true` | Brazo PRBT simulado con move_group y RViz (3.8) |
| `ros2 launch m3_8_moveit_cpp demo.launch.py pipeline:=pilz planner_id:=PTP` | Demo con otro planificador (3.8) |
| `ros2 service call /get_planning_scene moveit_msgs/srv/GetPlanningScene "{components: {components: 8}}"` | Objetos de la escena de planificación (3.8) |
| `ros2 param get /move_group planning_pipelines` | Pipelines de planificación cargados (3.8) |
| `ros2 topic pub --once /rviz/moveit/update_custom_goal_state moveit_msgs/msg/RobotState "{joint_state: {name: [...], position: [...]}}"` | Coloca el objetivo del panel MotionPlanning (con **External Comm.** activado) (3.8) |
| `ros2 topic pub --once /rviz/moveit/plan std_msgs/msg/Empty "{}"` | Equivale a pulsar **Plan** en el panel MotionPlanning (3.8) |

## Rendimiento y trazas

| Comando | Qué hace |
|---|---|
| `ros2 run tracetools status` | Comprueba que las tracepoints de ROS 2 están compiladas y activas (3.10) |
| `ros2 launch m3_10_performance_cpp trace_latency.launch.py samples:=2000` | Experimento de latencia con traza LTTng (3.10) |
| `ros2 run m3_10_performance_py trace_callbacks ~/.ros/tracing/latency` | Duración de los callbacks de una traza (3.10) |
| `ros2 run m3_10_performance_py latency_report a.csv b.csv --plot cdf.png` | Tabla de percentiles y CDF de latencias (3.10) |
| `lttng enable-event --userspace 'ros2:*' --filter '$ctx.procname == "latency_p*"'` | Traza solo los procesos indicados (3.10) |

## Bags (rosbag2)

| Comando | Qué hace |
|---|---|
| `ros2 bag record -o <bag> --topics /a /b` | Graba esos topics (en Rolling, los topics van tras `--topics`) (1.8) |
| `ros2 bag record -o <bag> -a` | Graba todos los topics (1.8) |
| `ros2 bag info <bag>` | Duración, número de mensajes y topics de un bag (1.8) |
| `ros2 bag play <bag>` | Reproduce un bag (1.8) |
| `ros2 bag play <bag> -r 2 -l --topics /a` | Al doble de velocidad, en bucle y solo un topic (1.8) |
| `ros2 bag convert -i <bag> -o salida.yaml` | Recorta o convierte un bag según un YAML (`start_time_ns`, `end_time_ns`, `storage_preset_profile`) (2.8) |

## Herramientas gráficas

En Rolling, los plugins de rqt **no están en el PATH**: se lanzan con `ros2 run` o desde `rqt` → *Plugins*.

| Comando | Qué hace |
|---|---|
| `rqt` | Interfaz con todos los plugins (1.8) |
| `ros2 run rqt_graph rqt_graph` | Grafo de nodos y topics (1.2) |
| `ros2 run rqt_console rqt_console` | Logs de todos los nodos con filtros (1.8) |
| `ros2 run rqt_plot rqt_plot /<topic>/<campo>` | Gráfica temporal de un campo numérico (1.8) |
| `ros2 run rqt_reconfigure rqt_reconfigure` | Cambia parámetros con controles gráficos (1.7) |
| `rviz2` | Visualizador 3D (1.8) |
| `ros2 run rqt_tf_tree rqt_tf_tree` | Árbol de TF en directo (2.1) |
| `ros2 run rqt_image_view rqt_image_view /camera/image_raw` | Muestra un topic de imagen (2.3) |

## Depuración y diagnóstico

| Comando | Qué hace |
|---|---|
| `ros2 doctor --report` | Diagnóstico completo del sistema (0) |
| `ros2 daemon stop` | Reinicia la caché del grafo de la CLI (se relanza sola) (1.2, 1.8) |
| `ros2 run <pkg> <exe> --ros-args --log-level debug` | Muestra también los mensajes de depuración (1.8) |
| `ros2 run --prefix 'gdb -ex run --args' <pkg> <exe>` | Ejecuta un nodo C++ dentro de gdb (0) |
| `ros2 run --prefix 'gdbserver localhost:3000' <pkg> <exe>` | Lo ejecuta bajo gdbserver, para conectarse desde VS Code (0) |
| `ps -T -p <PID>` | Hilos de un proceso (executor multihilo) (2.5) |

## Docker

| Comando | Qué hace |
|---|---|
| `docker build -f src/soluciones/m1_1_ej3_docker/Dockerfile -t curso_ros2:rolling src` | Construye la imagen del curso (desde `ros2_ws/`) (1.1) |
| `docker image inspect ros:rolling --format '{{index .RepoDigests 0}}'` | Digest para fijar exactamente la imagen base (3.10) |

## Para saber más

- [Herramientas de línea de comandos](https://docs.ros.org/en/rolling/Developer-Tools/Introspection-and-analysis/About-Command-Line-Tools.html)
- [Usar colcon](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Colcon-Tutorial.html)
- [rosdep](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Rosdep.html)
- [Escribir un listener de tf2 (Python)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Listener-Py.html)
- [Usar xacro para simplificar un URDF](https://docs.ros.org/en/rolling/Developer-Tools/Build/Using-Xacro-to-Clean-Up-a-URDF-File/Using-Xacro-to-Clean-Up-a-URDF-File.html)
- [Nodos gestionados (lifecycle)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html)
- [Ejecutar tests en un dominio aislado](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Isolated-Tests.html)
- [Integración de Gazebo con ROS 2](https://gazebosim.org/docs/latest/ros2_integration/)
- [Grabar y reproducir datos](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html)
- [Nav2](https://docs.nav2.org/rolling/)
- [EasyNav](https://easynavigation.github.io/latest/)
- [ros2_control](https://control.ros.org/rolling/)
- [MoveIt 2](https://moveit.picknik.ai/main/)
- [micro-ROS](https://micro.ros.org/)
- [ros2_tracing](https://github.com/ros2/ros2_tracing)
- [rmw_zenoh](https://github.com/ros2/rmw_zenoh)

[⬅ Anterior](glosario.md) | [🏠 Índice](../README.md) | [Siguiente ➡](capturas_pendientes.md)
