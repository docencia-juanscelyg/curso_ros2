# Soluciones del módulo 3.3: EasyNav, arquitectura

[⬅ Volver al módulo 3.3](../3_3_easynav_arquitectura.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Lanzar el PlayGround del Kobuki.** El paquete `easynav_playground_kobuki` se instala con apt (`ros-lyrical-easynav-playground-kobuki`); los paquetes del módulo lo declaran, así que rosdep lo instala. Sin interfaz gráfica:

```bash
# Terminal 1
ros2 launch easynav_playground_kobuki easynav_costmap_rpp.launch.yaml gui:=false rviz:=false

# Terminal 2 (cuando EasyNav haya arrancado, unos 10 s después)
ros2 node list
ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[4.0, 2.0, 0.0]" -p feedback_period:=5.0
```

Nodos en marcha:

```text
/bridge_ros_gz
/bridge_ros_gz_clock
/controller_node
/localizer_node
/maps_manager_node
/planner_node
/recovery_node
/robot_state_publisher
/sensors_node
/system_node
/tf_node
```

Son los mismos siete nodos de EasyNav que con `curso_robot`, más los de la simulación del Kobuki (dos puentes con Gazebo y `robot_state_publisher`). El cliente del módulo funciona sin cambios, porque solo habla con `/easynav_control`:

```text
[INFO] [easynav_goal_client]: 1 objetivos en el frame "map". Esperando a EasyNav en /easynav_control...
[INFO] [easynav_goal_client]: Sending navigation goal
[INFO] [easynav_goal_client]: [1/1] REQUEST -> (4.00, 2.00, yaw 0.00)
[INFO] [easynav_goal_client]: ACCEPT: EasyNav acepta el objetivo y empieza a navegar
[INFO] [easynav_goal_client]: FEEDBACK: t=  0.1 s  pose=(-0.04, -0.01)  quedan 4.51 m  recorridos 0.00 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  5.2 s  pose=( 1.37,  0.29)  quedan 3.14 m  recorridos 1.56 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 10.1 s  pose=( 3.18,  1.30)  quedan 1.07 m  recorridos 3.75 m
[INFO] [easynav_goal_client]: Navigation succesfully finished
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 14.1 s, 4.79 m recorridos, a 0.04 m del objetivo
[INFO] [easynav_goal_client]: Misión terminada: 1/1 objetivos alcanzados. Ctrl+C para salir.
```

(4.0, 2.0) es un punto libre del mapa `home2` del PlayGround, alcanzable desde la posición inicial (0, 0.1). Al pulsar Ctrl+C en la terminal 1, los puentes con Gazebo terminan con `exit code -2`: es la señal SIGINT, no un fallo.

Con interfaz gráfica, los objetivos se pueden dar con *2D Goal Pose* en RViz. En Lyrical, la ventana de Gazebo hay que abrirla aparte, porque `easynav_playground_kobuki_worlds` 0.5.1 busca la GUI de Gazebo en la ruta de Gazebo Rotary (`libexec/gz/sim/`) y Gazebo Jetty la instala en `libexec/gz/sim10/` (lo explica la tabla de errores del módulo):

```bash
# Terminal 1: el PlayGround con RViz, pero sin la ventana de Gazebo
ros2 launch easynav_playground_kobuki easynav_costmap_rpp.launch.yaml gui:=false
# Terminal 2: la ventana de Gazebo, que se conecta al servidor ya en marcha
gz sim -g
```

![Vista cenital de Gazebo con la casa home2 del PlayGround del Kobuki](../assets/3_3_kobuki_playground.png)

**Comparación de los archivos de parámetros.** `params/costmap.rpp.params.yaml` del PlayGround (`ros2 pkg prefix easynav_playground_kobuki` dice dónde está) y `curso_navigation/config/easynav_costmap.params.yaml` tienen **los mismos bloques**: un bloque por nodo, con la lista `<tipo>_types`, el alias, el `plugin` y sus parámetros. La configuración del curso se escribió a partir de la del Kobuki. Lo que cambia es lo propio del robot y del mundo:

| | Kobuki (PlayGround) | curso_robot |
|---|---|---|
| Mapa | `easynav_playground_kobuki_worlds`, `maps/home2.yaml` | `curso_navigation`, `maps/curso_world.yaml` |
| Láser | `scan_raw` | `/scan` |
| Geometría | Círculo de radio 0.178 m | Huella rectangular 0.42 × 0.40 m, radio 0.29 m |
| Velocidad máxima | 0.6 m/s | 0.4 m/s |
| Inflado | 1.0 m | 0.6 m |
| Mando | `Twist` en `/cmd_vel` | `TwistStamped` (`use_cmd_vel_stamped: true` + remapeo) |
| Recuperación | Incluye `ros_graph`, `shutdown` y `human_assistance` | Sin ellas (un ejemplo de curso no debe apagar el sistema) |

## Ejercicio 2

**Seguir el flujo del estado.** Con `easynav.launch.py gui:=false` en marcha, cuatro instantáneas de `ros2 easynav nav_state` filtradas a las claves del ejercicio (sin las direcciones de memoria): antes de mandar el objetivo, navegando, en pausa y tras el FINISHED.

```bash
ros2 easynav nav_state --duration 2
ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[3.5, -0.5, 0.0]"
ros2 easynav pause
ros2 easynav resume
```

```text
=== antes del objetivo
cmd_vel : { 21.309} Twist with (0, 0, 0) (0, 0, 0)
goals : { 0 } Goals 0 with :
laser1 : { 21.3 } PointPerception with 360 points in frame [laser_link] with ts 21.3
map : Costmap2D of (200 x 160) with resolution 0.05
navigation_paused : false
navigation_state : State IDLE
path : { 0 } Path with 0 poses and length 0 m.
robot_pose : {21.284 } Odometry with pose: (x: -2.97641, y: 0.0329823, yaw: -0.0018799)
=== navegando
cmd_vel : { 32.589} Twist with (0.4, 0, 0) (0, 0, 0.171515)
goals : { 1.79773e+09 } Goals 1 with :
navigation_state : State ACTIVE
path : { 32.371 } Path with 79 poses and length 4.90175 m.
robot_pose : {32.572 } Odometry with pose: (x: 0.105509, y: 0.526846, yaw: 0.640685)
=== en pausa
cmd_vel : { 39.081} Twist with (0.4, 0, 0) (0, 0, -0.401926)
navigation_paused : true
navigation_state : State ACTIVE
path : { 38.359 } Path with 59 poses and length 3.48585 m.
robot_pose : {39.066 } Odometry with pose: (x: 1.13976, y: 1.45669, yaw: 0.555971)
=== tras el FINISHED
cmd_vel : { 57.79} Twist with (0, 0, 0) (0, 0, 0)
goals : { 0 } Goals 0 with :
navigation_state : State IDLE
path : { 54.251 } Path with 0 poses and length 0 m.
robot_pose : {57.766 } Odometry with pose: (x: 3.47386, y: -0.435567, yaw: -0.0947717)
```

Quién escribe cada clave (lo dice su contenido y el log de carga de plugins):

| Clave | Módulo | Cómo se nota |
|---|---|---|
| `laser1` | `sensors_node` (`PointPerceptionHandler`) | Se actualiza siempre, con o sin objetivo, con el sello del láser |
| `map` | `maps_manager_node` (`CostmapMapsManager`) | Existe desde el arranque; no tiene sello porque se modifica en el sitio |
| `robot_pose` | `localizer_node` (`AMCLLocalizer`) | Existe desde el arranque (pose inicial) y se mueve con el robot |
| `goals` | `GoalManager` del `system_node` | Pasa de 0 a 1 objetivo con el REQUEST y vuelve a 0 al terminar |
| `path` | `planner_node` (`CostmapPlanner`) | Vacía sin objetivo; aparece en cuanto hay `goals`; se acorta (79 → 59 poses) porque se replanifica desde la pose actual; se vacía al terminar |
| `cmd_vel` | `controller_node` (RPP) | Cero sin ruta; durante la navegación, el mando calculado en cada ciclo RT |

**La pausa.** En pausa, `navigation_paused` pasa a `true` y `navigation_state` sigue `ACTIVE`: el objetivo se conserva. La clave `cmd_vel` **sigue cambiando**, porque el controlador continúa calculando su mando en cada ciclo, pero EasyNav deja de publicarlo: durante la pausa, `ros2 topic echo --once /cmd_vel` no recibe ningún mensaje en 6 s y el robot se queda quieto (en el cliente, la pose no cambia durante esos segundos). Al reanudar, el robot sigue desde donde estaba.

Un detalle del sello de `goals`: `1.79773e+09` es una hora del reloj del sistema (en segundos desde 1970), no del simulador, porque el cliente se ejecutó sin `use_sim_time`. EasyNav lo acepta igual; si quieres que todos los sellos sean coherentes, lanza el cliente con `--ros-args -p use_sim_time:=true`.

## Ejercicio 3

**Comparar con Nav2.** Los dos stacks, sobre el mismo robot y el mismo mundo, sin interfaz gráfica, medidos 40 s después de lanzarlos:

```bash
ros2 launch curso_navigation nav2.launch.py gui:=false rviz:=false      # y después, por separado:
ros2 launch curso_navigation easynav.launch.py gui:=false
ros2 node list | wc -l ; ros2 topic list | wc -l
ros2 service list | wc -l ; ros2 action list | wc -l
ps -eo comm | sort | uniq -c            # procesos (filtrando los de la simulación)
```

| | Nav2 | EasyNav |
|---|---|---|
| Procesos de navegación | 15: `amcl`, `map_server`, `planner_server`, `controller_server`, `smoother_server`, `behavior_server`, `bt_navigator`, `waypoint_follower`, `velocity_smoother`, `collision_monitor`, `route_server`, `docking_server`, `following_server` y 2 `lifecycle_manager` | 1: `system_main` |
| Nodos (con los 3 de la simulación) | 23 | 10 |
| Topics | 93 | 39 |
| Servicios | 266 | 106 |
| Acciones | 18 (`/navigate_to_pose`, `/compute_path_to_pose`, `/follow_path`, `/spin`, `/backup`…) | 0 |

**¿Dónde está el costmap?** En Nav2 hay **dos**, cada uno un nodo propio dentro del proceso de su servidor: `/global_costmap/global_costmap` (en `planner_server`) y `/local_costmap/local_costmap` (en `controller_server`). Se publican en `/global_costmap/costmap` y `/local_costmap/costmap`, con un topic por capa. En EasyNav hay **uno**, la clave `map` del NavState, que escribe el `CostmapMapsManager`; se publica para depurar en `/maps_manager_node/costmap/map` (y el dinámico en `.../dynamic_map`).

**¿Cuánto tarda el planificador?** En EasyNav, `ros2 easynav timestats` lo da directamente (`PlannerMethodBase::internal_update`: 3.9 ± 7.5 ms, a 1 Hz; sección 4 del módulo), porque todas las funciones de EasyNav llevan trazas. En Nav2 hay que medirlo desde fuera: el tiempo entre la petición y la respuesta de la acción `/compute_path_to_pose`, el campo `planning_time` del resultado de esa acción, o trazas de `ros2_tracing` ([módulo 3.10](../3_10_rendimiento_reproducibilidad.md)). La diferencia de fondo es la de la sección 2.5: en Nav2 cada paso cruza un proceso y una interfaz de ROS 2; en EasyNav todo ocurre en el mismo ciclo y se puede medir dentro.

## Ejercicio 4

**Patrulla con pausa.** Dos paquetes con el mismo nodo, `easynav_patrol`, los mismos parámetros, servicios y mensajes:

- Python: [`soluciones/m3_3_ej4_patrol_py`](../../../ros2_ws/src/soluciones/m3_3_ej4_patrol_py) ([`easynav_patrol.py`](../../../ros2_ws/src/soluciones/m3_3_ej4_patrol_py/m3_3_ej4_patrol_py/easynav_patrol.py))
- C++: [`soluciones/m3_3_ej4_patrol_cpp`](../../../ros2_ws/src/soluciones/m3_3_ej4_patrol_cpp) ([`easynav_patrol.cpp`](../../../ros2_ws/src/soluciones/m3_3_ej4_patrol_cpp/src/easynav_patrol.cpp))

| Parámetro | Por defecto | Qué hace |
|---|---|---|
| `waypoints` | `[3.0, -1.0, 0.0, -3.0, 0.0, 3.14]` | Lista plana x, y, yaw |
| `laps` | `2` | Vueltas (0 = sin fin) |
| `frame_id` | `map` | Frame de los puntos |

La clave está en los servicios: piden la pausa y responden enseguida, sin esperar la confirmación de EasyNav, que llega después por `/easynav_control`. Esperarla dentro del callback bloquearía el executor, y con él el suscriptor que la recibe:

```python
def on_pause(self, request, response):
    # ERROR TÍPICO: pausar sin comprobar el estado. Sin navegación activa,
    # EasyNav responde REJECT y el cliente pasa a un estado de error.
    if not self.navigating():
        response.success, response.message = False, 'No hay ninguna navegación en curso'
    elif self.client_.is_paused():
        response.success, response.message = False, 'La patrulla ya está en pausa'
    else:
        self.client_.pause()
        response.success, response.message = True, 'Pausa pedida'
    return response
```

En C++ es igual, con `create_service<std_srvs::srv::Trigger>` y una lambda. Como en el ejemplo del módulo, el `GoalManagerClient` se crea en el primer ciclo del timer, así que los servicios comprueban también que el cliente ya existe (`navigating()` devuelve `false` si `client_` es nulo).

Prueba con una vuelta, pausando a los 9 s durante 5 s, intentando pausar dos veces y pidiendo una pausa al terminar:

```bash
ros2 launch curso_navigation easynav.launch.py gui:=false                  # terminal 1
ros2 run m3_3_ej4_patrol_py easynav_patrol --ros-args -p laps:=1           # terminal 2
ros2 service call /easynav_patrol/pause std_srvs/srv/Trigger                # terminal 3
ros2 service call /easynav_patrol/pause std_srvs/srv/Trigger
ros2 service call /easynav_patrol/resume std_srvs/srv/Trigger
```

Salida de la versión Python:

```text
[INFO] [easynav_patrol]: Patrulla de 2 puntos, 1 vuelta. Esperando a EasyNav...
[INFO] [easynav_patrol]: Sending navigation goal
[INFO] [easynav_patrol]: Vuelta 1, punto 1/2: (3.00, -1.00)
[INFO] [easynav_patrol]: PAUSED: robot parado
[INFO] [easynav_patrol]: RESUMED: seguimos
[INFO] [easynav_patrol]: Navigation succesfully finished
[INFO] [easynav_patrol]: Punto alcanzado en 31 s
[INFO] [easynav_patrol]: Sending navigation goal
[INFO] [easynav_patrol]: Vuelta 1, punto 2/2: (-3.00, 0.00)
[INFO] [easynav_patrol]: Navigation succesfully finished
[INFO] [easynav_patrol]: Punto alcanzado en 26 s
[INFO] [easynav_patrol]: Patrulla terminada: 1 vuelta, 2 puntos alcanzados, 0 fallidos. Ctrl+C para salir.
```

Respuestas de los servicios, en orden:

```text
std_srvs.srv.Trigger_Response(success=True, message='Pausa pedida')
std_srvs.srv.Trigger_Response(success=False, message='La patrulla ya está en pausa')
std_srvs.srv.Trigger_Response(success=True, message='Reanudación pedida')
std_srvs.srv.Trigger_Response(success=False, message='No hay ninguna navegación en curso')
```

La versión C++ da la misma salida (sin las líneas `Sending navigation goal` y `Navigation succesfully finished`, que el cliente de C++ registra en DEBUG), con el primer punto alcanzado en 34 s y el segundo en 26 s. La pausa se nota en el tiempo del primer punto: sin pausa, la misma patrulla lo alcanza en 24 s (y el segundo en 27 s).

Ideas para seguir: publicar el estado de la patrulla en un topic (`std_msgs/msg/String` o un mensaje propio), medir el tiempo por vuelta, reintentar un punto fallido N veces antes de saltarlo, o cambiar los puntos con un servicio.

## Para saber más

- [Referencias del módulo «3.3 EasyNav: arquitectura»](../3_3_easynav_arquitectura.md#8-para-saber-más)
- [Documentación de EasyNav](https://easynavigation.github.io/)
- [Diseño de EasyNav: SystemNode, ciclos y NavState](https://easynavigation.github.io/latest/developer_guide/design.html)

[⬅ Volver al módulo 3.3](../3_3_easynav_arquitectura.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
