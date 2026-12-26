# Soluciones del módulo 3.4: EasyNav, plugins y mapas

[⬅ Volver al módulo 3.4](../3_4_easynav_plugins_mapas.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Por YAML.** Cada configuración se lanza por separado, con `nav_analyzer` escribiendo en el mismo CSV con otra etiqueta y el mismo objetivo:

```bash
# Configuración común (RPP)
ros2 launch curso_navigation easynav.launch.py gui:=false
ros2 run m3_4_easynav_plugins_py nav_analyzer --ros-args -p label:=rpp -p csv_file:=comparativa.csv
ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[3.5, -0.5, 0.0]"

# Con el CarrotController: solo cambia el launch (y la etiqueta)
ros2 launch m3_4_easynav_plugins_cpp carrot.launch.py gui:=false
ros2 run m3_4_easynav_plugins_py nav_analyzer --ros-args -p label:=carrot -p csv_file:=comparativa.csv
ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[3.5, -0.5, 0.0]"
```

```text
label,n,result,time_s,plan_length_m,plan_turning_rad,odom_distance_m,v_mean,v_max,w_abs_mean,w_accel_rms,cmd_samples
rpp,1,FINISHED,23.5,8.14,3.8,7.96,0.324,0.4,0.177,0.784,1631
carrot,1,FINISHED,22.63,8.09,3.8,7.94,0.331,0.4,0.208,1.134,1796
```

El planificador es el mismo, así que el plan casi no cambia (8.14 frente a 8.09 m; la pequeña diferencia viene de la pose desde la que se calcula el primer plan). Lo que cambia es lo que depende del controlador: el `CarrotController` va algo más rápido (0.331 frente a 0.324 m/s de media) y gira más y de forma más brusca (|w| medio 0.208 frente a 0.177 rad/s; brusquedad 1.13 frente a 0.78 rad/s²). El análisis está en la [sección 3.3 del módulo](../3_4_easynav_plugins_mapas.md#33-comparativa-plugin-de-serie-frente-a-plugin-propio).

Otros controladores de serie se prueban igual, con un `overrides_file` que cambie `controller_types` y el bloque del alias. `ros2 easynav plugins --controller` los lista: `MPPIController`, `MPCController`, `SerestController`, `SimpleController`… Cada uno tiene sus parámetros: copia el bloque de los PlayGrounds del Kobuki (`params/costmap.mppi.params.yaml`, `params/costmap.serest.params.yaml`) y ajusta los límites a `curso_robot`.

**En marcha.** El archivo de anulaciones debe contener ya el bloque del plugin nuevo, aunque no se use. Se puede partir del de `carrot.launch.py` cambiando solo la lista:

```bash
sed 's/controller_types: \[carrot\]/controller_types: [rpp]/' \
  install/m3_4_easynav_plugins_cpp/share/m3_4_easynav_plugins_cpp/config/carrot.params.yaml > switch.yaml
ros2 launch curso_navigation easynav.launch.py gui:=false overrides_file:=$PWD/switch.yaml   # terminal 1
ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[3.5, -0.5, 0.0]" \
  -p feedback_period:=3.0                                                               # terminal 2
```

A los 10 s de navegación, en una tercera terminal:

```bash
ros2 lifecycle set /system_node deactivate
ros2 lifecycle set /system_node cleanup
ros2 param set /controller_node controller_types "[carrot]"
ros2 lifecycle set /system_node configure
ros2 lifecycle set /system_node activate
```

Cada orden responde `Transitioning successful` (y la del parámetro, `Set parameter successful`). En el log de EasyNav:

```text
[system_main-5] [INFO]  [system_node]: Deactivating [controller_node]
...
[system_main-5] [INFO]  [system_node]: Configuring [controller_node]
[system_main-5] [INFO]  [controller_node]: Loading easynav::ControllerMethodBase carrot [m3_4_easynav_plugins_cpp/CarrotController]
[system_main-5] [INFO]  [controller_node]: [carrot] CarrotController: lookahead 0.50 m, k_angular 1.50, k_linear 0.80, v_max 0.40 m/s, w_max 1.00 rad/s
[system_main-5] [INFO]  [controller_node]: Loaded easynav::ControllerMethodBase carrot [m3_4_easynav_plugins_cpp/CarrotController]
...
[system_main-5]   controller_node: carrot [m3_4_easynav_plugins_cpp/CarrotController]
[system_main-5] [INFO]  [system_node]: Activating [controller_node]
```

Y en el cliente, la misma navegación sigue hasta el final:

```text
[INFO] [easynav_goal_client]: FEEDBACK: t=  9.2 s  pose=( 0.37,  0.75)  quedan 3.37 m  recorridos 3.53 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 10.0 s  pose=( 0.59,  0.97)  quedan 3.26 m  recorridos 3.84 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 15.2 s  pose=( 0.60,  0.98)  quedan 3.26 m  recorridos 3.86 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 18.2 s  pose=( 1.49,  1.62)  quedan 2.92 m  recorridos 4.98 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 21.3 s  pose=( 2.50,  1.06)  quedan 1.85 m  recorridos 6.19 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 24.3 s  pose=( 3.23,  0.12)  quedan 0.68 m  recorridos 7.39 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 27.3 s  pose=( 3.46, -0.41)  quedan 0.10 m  recorridos 7.97 m
[INFO] [easynav_goal_client]: Navigation succesfully finished
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 27.9 s, 7.99 m recorridos, a 0.09 m del objetivo
```

El objetivo **no se pierde**. El robot se para en (0.60, 0.98) mientras EasyNav no está activo (unos 5 s: entre el FEEDBACK de 10.0 s y el de 15.2 s no hay más mensajes) y sigue con el nuevo controlador. La navegación tarda 27.9 s en lugar de unos 23 s: esos 5 s de parada.

Antes del `configure`, `ros2 param list /controller_node` no muestra ningún parámetro `carrot.*`: los declara el plugin al cargarse, con los valores del YAML. Por eso el bloque tiene que estar en el archivo desde el arranque.

## Ejercicio 2

**Un plugin de planificador.** Paquete [`soluciones/m3_4_ej2_straight_planner_cpp`](../../../ros2_ws/src/soluciones/m3_4_ej2_straight_planner_cpp):

```text
m3_4_ej2_straight_planner_cpp/
├── package.xml                           # easynav_common, easynav_core, easynav_costmap_common, pluginlib…
├── CMakeLists.txt                        # biblioteca SHARED + registro para easynav_core
├── straight_line_planner_plugins.xml
├── include/m3_4_ej2_straight_planner_cpp/straight_line_planner.hpp
├── src/straight_line_planner.cpp
├── config/straight.params.yaml           # planner_types: [straight]
├── launch/straight.launch.py             # easynav.launch.py + overrides_file
└── test/test_straight_line_planner.cpp   # 5 casos de gtest
```

El `update()` del planificador lee tres claves, calcula y escribe una:

```cpp
// straight_line_planner.cpp (extracto)
void StraightLinePlanner::update(easynav::NavState & nav_state)
{
  if (!nav_state.has("goals") || !nav_state.has("robot_pose") || !nav_state.has("map")) {
    return;
  }
  const auto & goals = nav_state.get<nav_msgs::msg::Goals>("goals");
  if (goals.goals.empty()) {
    set_path(nav_state, nav_msgs::msg::Path());
    return;
  }
  const auto robot_pose = nav_state.get_safe<nav_msgs::msg::Odometry>("robot_pose");
  const auto & map = nav_state.get<easynav::Costmap2D>("map");

  // Segmento muestreado a la resolución del mapa (5 cm)
  auto path = straight_path(robot_pose.pose.pose, goals.goals.front().pose, map.getResolution());
  ...
  const auto blocked = first_blocked(path, map, static_cast<unsigned char>(blocking_cost_));
  if (blocked) {
    // Ruta vacía = «no hay ruta»: lo detecta el evaluador no_path de la recuperación.
    ...
    set_path(nav_state, nav_msgs::msg::Path());
    return;
  }
  set_path(nav_state, path);
}
```

`first_blocked()` recorre los puntos y comprueba el coste de su celda con `map.worldToMap()` y `map.getCost()`. Bloquea a partir de `blocking_cost` (por defecto 253, `INSCRIBED_INFLATED_OBSTACLE`: con el centro del robot ahí, el robot ya toca el obstáculo). Un punto fuera del mapa también cuenta como bloqueado. La ruta se publica, como la de los planificadores de serie, en `/planner_node/<alias>/path`.

Los tests prueban el muestreo y la detección de bloqueos con un `Costmap2D` hecho a mano (una pared de celdas letales), y cargan el plugin con pluginlib para comprobar el `path` que escribe con la pared y sin ella:

```text
Summary: 23 tests, 0 errors, 0 failures, 3 skipped
```

Lo que hay que añadir a `CMakeLists.txt` respecto al controlador del módulo es `find_package(easynav_costmap_common REQUIRED)` y el target `easynav_costmap_common::easynav_costmap_common`, donde están `Costmap2D` y los valores de coste.

**Probarlo:**

```bash
ros2 launch m3_4_ej2_straight_planner_cpp straight.launch.py gui:=false
ros2 easynav plugins --planner --grep straight
ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[0.5, 0.0, 0.0, 3.5, -0.5, 0.0]" -p feedback_period:=4.0
```

```text
- m3_4_ej2_straight_planner_cpp/StraightLinePlanner: type='m3_4_ej2_straight_planner_cpp::StraightLinePlanner

Total plugins found: 1
```

```text
[INFO] [easynav_goal_client]: [1/2] REQUEST -> (0.50, 0.00, yaw 0.00)
[INFO] [easynav_goal_client]: ACCEPT: EasyNav acepta el objetivo y empieza a navegar
[INFO] [easynav_goal_client]: FEEDBACK: t=  0.1 s  pose=(-2.98,  0.02)  quedan 3.48 m  recorridos 0.00 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  4.2 s  pose=(-1.45,  0.01)  quedan 1.95 m  recorridos 1.52 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  8.2 s  pose=( 0.11,  0.01)  quedan 0.39 m  recorridos 3.09 m
[INFO] [easynav_goal_client]: Navigation succesfully finished
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 9.1 s, 3.26 m recorridos, a 0.20 m del objetivo
[INFO] [easynav_goal_client]: Sending navigation goal
[INFO] [easynav_goal_client]: [2/2] REQUEST -> (3.50, -0.50, yaw 0.00)
[INFO] [easynav_goal_client]: ACCEPT: EasyNav acepta el objetivo y empieza a navegar
[ERROR] [easynav_goal_client]: State ACCEPTED_AND_NAVIGATING; Unexpected message: "8": "diagnostics.recovery_manager.no_path (planner produced an empty path)"
[ERROR] [easynav_goal_client]: Navegación terminada sin éxito: "diagnostics.recovery_manager.no_path (planner produced an empty path)"
[INFO] [easynav_goal_client]: Misión terminada: 1/2 objetivos alcanzados. Ctrl+C para salir.
```

```text
[system_main-5] [INFO]  [planner_node]: [straight] StraightLinePlanner: celdas con coste >= 253 bloquean la recta
[system_main-5] [WARN]  [planner_node]: Línea recta bloqueada en (1.29, -0.15): no hay ruta
[system_main-5] [INFO]  [recovery_node]: Selecting mitigation [recovery_manager.cancel_mission] for diagnostic [diagnostics.recovery_manager.no_path]
[system_main-5] [ERROR]  [system_node]: Mission aborted by recovery: diagnostics.recovery_manager.no_path (planner produced an empty path)
```

El primer objetivo se ve en línea recta y se alcanza (a 0.20 m: la `position_tolerance` del sistema). Para el segundo, la recta choca con la pared interior: a (1.29, -0.15) la celda ya está inflada (la pared está en x = 1.5). **No decide el planificador**: él solo deja `path` vacío. El evaluador `no_path` del `DiagnosticRecoveryManager` lo detecta y elige la mitigación `cancel_mission`, que aborta la misión. El cliente recibe un mensaje de tipo 8 (`ERROR` en `NavigationControl`) y su `GoalManagerClient` lo registra como inesperado antes de pasar al estado `ERROR`. Es la separación de responsabilidades de EasyNav: cada módulo hace una cosa y la recuperación decide con lo que hay en el NavState.

Ideas para mejorarlo: si la recta está bloqueada, probar a pasar por un punto intermedio (por ejemplo, el centro de la puerta) o caer al A\* de serie.

## Ejercicio 3

**Navegar sobre NavMap.** Paquete de solo datos [`soluciones/m3_4_ej3_navmap`](../../../ros2_ws/src/soluciones/m3_4_ej3_navmap), con un archivo de anulaciones, un launch y una vista de RViz:

```yaml
# m3_4_ej3_navmap/config/navmap.params.yaml (sin comentarios)
maps_manager_node:
  ros__parameters:
    map_types: [costmap, navmap]
    navmap:
      freq: 10.0
      plugin: easynav_navmap_maps_manager/NavMapMapsManager
      package: curso_navigation
      occmap_path_file: maps/curso_world.yaml
      filters: [obstacles, inflation]
      obstacles:
        plugin: easynav_navmap_maps_manager/NavMapMapsManager/ObstaclesFilter
        max_range: 5.0
        max_height: 1.0
      inflation:
        plugin: easynav_navmap_maps_manager/NavMapMapsManager/InflationFilter
        inflation_radius: 0.6
        cost_scaling_factor: 3.0

planner_node:
  ros__parameters:
    planner_types: [navmap]
    navmap:
      freq: 0.5
      plugin: easynav_navmap_planner/AStarPlanner
      cost_factor: 2.0
      cost_weight: 5.0
      continuous_replan: true
```

Tres decisiones:

- **`map_types: [costmap, navmap]`**: el localizador sigue siendo el `AMCLLocalizer` de costmap, que necesita el `Costmap2D`. EasyNav admite varios gestores de mapas a la vez: el costmap queda en `map` y el NavMap en `map.navmap`.
- **`occmap_path_file`**: el NavMap se construye al arrancar desde el mismo mapa 2D, como una superficie plana de triángulos. Con un terreno real se cargaría un `.navmap` (`navmap_path_file`) generado desde una nube de puntos con las herramientas de `navmap_tools` (`pointcloud_to_navmap`, `navmap_map_builder`, `navmap_simplify`…).
- **`freq: 0.5`** en el planificador: con `1.0`, el A\* sobre triángulos de 5 cm no mantiene la frecuencia y el nodo avisa (`[navmap] freq 1.0 Hz not kept: 0.7 Hz`).

```bash
ros2 launch m3_4_ej3_navmap navmap.launch.py gui:=false rviz:=true
ros2 run m3_4_easynav_plugins_py nav_analyzer --ros-args -p label:=navmap \
  -p path_topic:=/planner_node/navmap/path -p csv_file:=comparativa.csv
ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[3.5, -0.5, 0.0]"
```

En el log de EasyNav se cargan los dos gestores y el nuevo planificador:

```text
[system_main-5] [INFO]  [maps_manager_node]: Loading easynav::MapsManagerBase navmap [easynav_navmap_maps_manager/NavMapMapsManager]
[system_main-5] [INFO]  [maps_manager_node]: InflationFilter (NavMap): radius=0.600 cost_scaling=3.000 inscribed=0.200 borders=yes
[system_main-5] [INFO]  [maps_manager_node]: Loaded easynav::MapsManagerBase navmap [easynav_navmap_maps_manager/NavMapMapsManager]
[system_main-5] [INFO]  [planner_node]: Loaded easynav::PlannerMethodBase navmap [easynav_navmap_planner/AStarPlanner]
```

Topics nuevos: `/maps_manager_node/navmap/map`, `/maps_manager_node/navmap/map_updates`, `/maps_manager_node/navmap/incoming_occ_map`, `/maps_manager_node/navmap/incoming_pc2_map` y `/planner_node/navmap/path`.

El robot llega a (3.5, -0.5) por la puerta, como con el costmap. Las dos navegaciones en `comparativa.csv`:

```text
label,n,result,time_s,plan_length_m,plan_turning_rad,odom_distance_m,v_mean,v_max,w_abs_mean,w_accel_rms,cmd_samples
rpp,1,FINISHED,23.5,8.14,3.8,7.96,0.324,0.4,0.177,0.784,1631
navmap,1,FINISHED,23.9,7.96,1.76,7.7,0.318,0.4,0.152,0.78,1410
```

La ruta del A\* de NavMap es algo más corta (7.96 frente a 8.14 m) y gira la mitad (1.76 frente a 3.8 rad): al moverse entre triángulos vecinos, sus tramos pueden ir en cualquier dirección y no solo en las 8 de una rejilla, así que la ruta es más recta. El controlador (RPP en los dos casos) recorre 7.7 m en 23.9 s y gira menos. En un mundo plano el resultado es parecido; la ventaja del NavMap aparece con desniveles, que un costmap no puede representar.

En RViz (`rviz/navmap.rviz` del paquete), el display `NavMapDisplay` muestra la capa `inflated_obstacles` del NavMap (ver la [captura pendiente del módulo](../3_4_easynav_plugins_mapas.md#4-inspección-y-depuración)).

> **Nota de Lyrical:** el servicio `/maps_manager_node/navmap/savemap` (`std_srvs/srv/Trigger`) del `NavMapMapsManager` guarda siempre en `/tmp/map.navmap` y no rellena la respuesta (está marcado como *ToDo* en el código de `easynav_navmap_maps_manager` 0.5.1). Para generar archivos `.navmap`, usa las herramientas de `navmap_tools`.

## Ejercicio 4

**Un controlador prudente.** Paquete [`soluciones/m3_4_ej4_safe_carrot_cpp`](../../../ros2_ws/src/soluciones/m3_4_ej4_safe_carrot_cpp). El `SafeCarrotController` **hereda** del `CarrotController` del módulo, en otro paquete, sin copiar su código:

```cmake
# CMakeLists.txt (extracto)
find_package(m3_4_easynav_plugins_cpp REQUIRED)
find_package(easynav_sensors REQUIRED)        # PointPerception y PointPerceptionsOpsView
target_link_libraries(safe_carrot_controller PUBLIC
  m3_4_easynav_plugins_cpp::carrot_controller   # target exportado con ament_export_targets
  easynav_sensors::easynav_sensors
  ...)
```

```cpp
// safe_carrot_controller.cpp (extracto)
void SafeCarrotController::update_rt(easynav::NavState & nav_state)
{
  CarrotController::update_rt(nav_state);          // 1. el mando de la zanahoria
  if (!nav_state.has("cmd_vel")) {
    return;
  }
  const double dist = min_obstacle_distance(nav_state);   // 2. obstáculo más cercano delante
  const double factor = speed_factor(dist, stop_dist_, slow_dist_);
  auto cmd = nav_state.get<geometry_msgs::msg::TwistStamped>("cmd_vel");
  if (cmd.twist.linear.x > 0.0) {
    cmd.twist.linear.x *= factor;                  // solo el avance: girar no acerca al obstáculo
  }
  nav_state.set("cmd_vel", cmd);
  nav_state.set("safe_carrot.obstacle_dist", dist);
  ...
}

double SafeCarrotController::min_obstacle_distance(easynav::NavState & nav_state) const
{
  const auto & perceptions = nav_state.get_by_type<easynav::PointPerception>();
  ...
  // Fusiona los sensores en base_link y filtra una caja delante del robot
  auto view = easynav::PointPerceptionsOpsView(perceptions);
  view.fuse(robot_frame).filter(
    {0.0, -robot_radius_, 0.02},
    {lookahead_box_ + robot_radius_, robot_radius_, 2.0});
  // distancia mínima (x - radio) de los puntos que quedan
}
```

`speed_factor()` vale 0 por debajo de `stop_dist` (0.15 m), 1 por encima de `slow_dist` (0.6 m) y crece de forma lineal entre medias. Es una función pura, probada con gtest junto con la carga del plugin por pluginlib:

```text
Summary: 20 tests, 0 errors, 0 failures, 3 skipped
```

**Prueba contra una pared.** El objetivo (-4.5, 0) mirando a -x deja el robot frente a la pared oeste (x = -5):

```bash
ros2 launch m3_4_ej4_safe_carrot_cpp safe_carrot.launch.py gui:=false
ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[-4.5, 0.0, 3.14]" -p feedback_period:=1.0
ros2 easynav nav_state --duration 6      # durante la aproximación
```

```text
[system_main-5] [INFO]  [controller_node]: [safe_carrot] SafeCarrotController: frena desde 0.60 m, se para a 0.15 m (radio del robot 0.29 m)
[system_main-5] [INFO]  [controller_node]: Obstáculo a 0.57 m: velocidad al 93 %
```

```text
[INFO] [easynav_goal_client]: FEEDBACK: t=  3.3 s  pose=(-3.10, -0.02)  quedan 1.40 m  recorridos 0.16 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  4.3 s  pose=(-3.48, -0.06)  quedan 1.02 m  recorridos 0.54 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  5.3 s  pose=(-3.88, -0.05)  quedan 0.63 m  recorridos 0.94 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  6.3 s  pose=(-4.18, -0.03)  quedan 0.32 m  recorridos 1.24 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  7.3 s  pose=(-4.27, -0.02)  quedan 0.23 m  recorridos 1.34 m
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 7.8 s, 1.36 m recorridos, a 0.20 m del objetivo
```

```text
safe_carrot.obstacle_dist = [0x77ad040139b0] : 0.274833
```

Tras girar en el sitio (primeros 3 s), el robot avanza 0.38–0.40 m por segundo hasta x ≈ -3.9; después, con la pared cada vez más cerca, 0.30 m y luego solo 0.09 m en el último segundo. Al terminar, la clave propia `safe_carrot.obstacle_dist` dice que el borde del robot está a 0.27 m de la pared (factor 0.28). El mensaje de frenado solo se escribe al entrar y salir de la zona de frenado: en el ciclo RT, a 30 Hz, un mensaje por ciclo inundaría el log. En navegación normal no estorba: en otra prueba, desde (-4.1, 0) hasta (3.5, -0.5), el robot llega en 27.9 s sin entrar en la zona de frenado, porque la puerta (1.2 m) es más ancha que la caja de vigilancia (el ancho del robot).

Ideas para seguir: una caja de vigilancia que crezca con la velocidad, mirar también hacia el lado del giro, o publicar `obstacle_dist` en un topic para verlo en `rqt_plot`.

## Para saber más

- [Referencias del módulo «3.4 EasyNav: plugins y mapas»](../3_4_easynav_plugins_mapas.md#8-para-saber-más)
- [Escribir y usar plugins con pluginlib (C++)](https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Pluginlib.html)
- [Diseño de EasyNav: nodos, plugins y reconfiguración en marcha](https://easynavigation.github.io/latest/developer_guide/design.html)

[⬅ Volver al módulo 3.4](../3_4_easynav_plugins_mapas.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
