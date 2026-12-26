# 3.5 Comparativa Nav2 vs EasyNav

[⬅ Anterior](3_4_easynav_plugins_mapas.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_6_ros2_control.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Un experimento justo](#21-un-experimento-justo)
  - [2.2 Un solo cliente para los dos stacks](#22-un-solo-cliente-para-los-dos-stacks)
  - [2.3 Las métricas](#23-las-métricas)
  - [2.4 Qué es igual y qué no en la configuración](#24-qué-es-igual-y-qué-no-en-la-configuración)
  - [2.5 Límites de la comparación](#25-límites-de-la-comparación)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.1 Python](#31-python)
  - [3.2 C++](#32-c)
  - [3.3 Comparativa Python vs C++](#33-comparativa-python-vs-c)
  - [3.4 Resultados del experimento](#34-resultados-del-experimento)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

Al terminar este módulo serás capaz de:

- Diseñar un experimento de navegación justo: mismas condiciones para los dos stacks, varias repeticiones y una sola variable que cambia.
- Usar la acción `NavigateToPose` como interfaz común a Nav2 y a EasyNav (a través de `easynav_nav2_bridge`) para medir los dos con el mismo cliente.
- Definir y medir tasa de éxito, duración, latencia de reacción, error final y suavidad del mando de velocidad.
- Grabar cada experimento en un bag y obtener de él tablas y gráficas que cualquiera pueda volver a calcular.
- Interpretar los resultados con sus límites: qué dice una comparación en simulación y qué no.

## 1. El problema

Ya sabes navegar con dos stacks: Nav2 ([3.2](3_2_nav2.md)) y EasyNav ([3.3](3_3_easynav_arquitectura.md) y [3.4](3_4_easynav_plugins_mapas.md)). Los dos llevan el robot de una sala a otra. ¿Cuál elegir para tu robot? Las impresiones («este parece más suave», «aquel tarda menos») no sirven: cada prueba se hizo con un cliente distinto, desde un sitio distinto, una sola vez, y nadie apuntó los números. Además, si los dos stacks tienen tolerancias o velocidades máximas distintas, la comparación mide la configuración, no el stack.

```mermaid
flowchart LR
    subgraph P1["Prueba con Nav2"]
        A1["RViz: Nav2 Goal<br/>a ojo"] --> N2[Nav2]
        N2 --> O1["«llega bien»"]
    end
    subgraph P2["Prueba con EasyNav"]
        A2["ros2 topic pub /goal_pose<br/>otro objetivo"] --> EN[EasyNav]
        EN --> O2["«parece más suave»"]
    end
    O1 --> D{"¿Cuál uso?"}
    O2 --> D
    D --> X["Decisión sin datos:<br/>distinto cliente, distinto objetivo,<br/>1 intento, nada grabado"]
    class N2,EN rosnode
    class A1,A2 tool
    class X bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef bad fill:#c62828,stroke:#8e0000,color:#ffffff
```

## 2. La solución

Un **benchmark**: el mismo robot, en el mismo mundo, con el mismo mapa, recorre la misma ruta varias veces con cada stack, enviada por el mismo cliente, que mide lo mismo y lo deja grabado en un [bag](https://docs.ros.org/en/lyrical/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html). Lo único que cambia entre experimentos es el stack.

### 2.1 Un experimento justo

| Qué | Valor | Por qué se fija |
|---|---|---|
| Robot y sensores | `curso_robot` de la fase 2, lidar a 10 Hz | El mismo hardware simulado para los dos |
| Mundo y mapa | `curso_world.sdf` y `curso_navigation/maps/curso_world.yaml` ([3.1](3_1_slam_localizacion.md)) | Mismos obstáculos y misma información previa |
| Pose inicial | (-3, 0, 0) en `map` | La ruta termina donde empezó: cada repetición parte del mismo sitio sin reiniciar la simulación |
| Ruta | (3.5, -0.5, 0) → (-3.5, 2.8, π) → (-3, 0, 0) | Cruza la puerta dos veces, gira 180° y termina con un tramo corto |
| Tolerancia de llegada | 0.2 m y 0.3 rad | Si un stack da por bueno llegar a 0.25 m y el otro exige 0.2 m, el primero «gana» en tiempo sin ser mejor |
| Velocidad lineal máxima | 0.4 m/s | Misma velocidad tope |
| Repeticiones | 3 rutas = 9 objetivos por stack | Una sola ejecución no distingue una diferencia real de la variación entre intentos |
| Cliente | `nav_benchmark` (Python o C++) | El mismo código mide a los dos |
| Lo que cambia | El stack: `stack:=nav2` o `stack:=easynav` | Una sola variable |

### 2.2 Un solo cliente para los dos stacks

Nav2 ofrece la acción [`nav2_msgs/action/NavigateToPose`](https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/). EasyNav se controla con su propio protocolo (`/easynav_control`, módulo [3.3](3_3_easynav_arquitectura.md)), pero el paquete [`easynav_nav2_bridge`](https://github.com/EasyNavigation/easynav_nav2_bridge) ofrece la misma acción `navigate_to_pose` y la traduce a ese protocolo. Gracias a esa interfaz común, el cliente del benchmark no sabe con qué stack habla.

```mermaid
flowchart LR
    B[nav_benchmark] -->|"NavigateToPose"| A(["/navigate_to_pose"])
    A --> BT["bt_navigator<br/>(Nav2)"]
    A --> BR["easynav_nav2_bridge"]
    BR -->|"NavigationControl"| EC(["/easynav_control"])
    EC --> SN["system_node<br/>(EasyNav)"]
    BT --> CV(["/cmd_vel"])
    SN --> CV
    CV --> GZ[("Gazebo")]
    CV --> B
    OD(["/odom"]) --> B
    TF(["/tf"]) --> B
    B -->|"NavTrial"| TR(["/benchmark/trials"])
    TR --> BAG[("ros2 bag record")]
    CV --> BAG
    OD --> BAG
    class B,BT,BR,SN rosnode
    class CV,OD,TF,TR,EC topic
    class A action
    class GZ hw
    class BAG tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef action fill:#6a1b9a,stroke:#4a148c,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

En cada experimento solo se arranca uno de los dos stacks (los dos servidores tienen el mismo nombre de acción).

### 2.3 Las métricas

Cada objetivo de la ruta es un **intento**. El cliente mide con el reloj del nodo, que con `use_sim_time` es el de Gazebo: así los tiempos no dependen de lo cargado que esté el ordenador.

```mermaid
sequenceDiagram
    participant B as nav_benchmark
    participant S as Stack (Nav2 o puente EasyNav)
    participant R as Robot (Gazebo)
    B->>S: send_goal (NavigateToPose)
    S-->>B: objetivo aceptado (t0)
    Note over B: empieza el intento
    S->>R: /cmd_vel = 0, 0 ...
    S->>R: primera orden no nula (t1)
    Note over B: latencia de reacción = t1 - t0
    loop mientras navega
        S->>R: /cmd_vel (Δv/Δt, periodo)
        R-->>B: /odom (distancia recorrida)
    end
    S-->>B: resultado SUCCEEDED / ABORTED (t2)
    Note over B: duración = t2 - t0<br/>error final con TF map → base_footprint
    B->>B: publica NavTrial en /benchmark/trials
```

| Métrica | Definición | Qué indica |
|---|---|---|
| Tasa de éxito | Intentos que terminan en `SUCCEEDED` / intentos | Fiabilidad |
| Duración | Desde la aceptación del objetivo hasta el resultado [s] | Rapidez (incluye planificar, girar y frenar) |
| Latencia de reacción | Desde la aceptación hasta la primera orden de velocidad no nula [s] | Cuánto tarda en «ponerse en marcha» |
| Distancia recorrida | Suma de tramos de `/odom` [m] | Eficiencia del camino |
| Error final | Distancia entre el objetivo y la pose final en `map` (TF) [m], y error de orientación [rad] | Precisión de llegada |
| Suavidad | Media de \|Δv/Δt\| [m/s²] y de \|Δω/Δt\| [rad/s²] entre órdenes consecutivas de `/cmd_vel` | Cuánto «tironea» el mando: menos es más suave |
| Regularidad | Periodo medio y máximo entre órdenes [ms] | Un hueco largo es un tramo en el que el robot va «a ciegas» |

Todas van en un mensaje propio, `m3_5_benchmark_interfaces/msg/NavTrial`, que se publica al terminar cada intento y se graba en el bag junto con `/cmd_vel`, `/odom`, `/tf` y `/clock`. Las métricas resumidas se pueden recalcular desde los datos en bruto (ejercicio 2).

### 2.4 Qué es igual y qué no en la configuración

Cada stack usa la configuración de su módulo ([`nav2_params.yaml`](../../ros2_ws/src/curso_navigation/config/nav2_params.yaml) y [`easynav_costmap.params.yaml`](../../ros2_ws/src/curso_navigation/config/easynav_costmap.params.yaml)), con las tolerancias de llegada igualadas para este experimento:

| | Nav2 | EasyNav |
|---|---|---|
| Localización | AMCL (`nav2_amcl`) | AMCL de EasyNav (`AMCLLocalizer`, 200 partículas) |
| Planificador | NavFn sobre el costmap global, replanifica a 1 Hz (BT) | `CostmapPlanner` (A\*), replanifica a 1 Hz |
| Controlador | Regulated Pure Pursuit, 20 Hz | Regulated Pure Pursuit (versión de EasyNav), 30 Hz |
| Velocidad lineal máxima | 0.4 m/s | 0.4 m/s |
| Velocidad angular máxima | 1.5 rad/s (`velocity_smoother`); 1.2 rad/s al girar en el sitio | 1.0 rad/s; 0.8 rad/s al girar en el sitio |
| Aceleración máxima | 1.0 m/s², 2.0 rad/s² (`velocity_smoother`) | 0.8 m/s², 2.0 rad/s² |
| Inflación | 0.55 m, `cost_scaling_factor` 3 | 0.6 m, `cost_scaling_factor` 5 |
| Tolerancia de llegada | 0.2 m / 0.3 rad (`SimpleGoalChecker`) | 0.2 m / 0.3 rad (`system_node`) |
| Cadena de mando | controlador → `velocity_smoother` → `collision_monitor` → `/cmd_vel` | controlador (o recuperación) → `VelocityMux` → `VelocitySmoother` → `/cmd_vel`, todo dentro de `controller_node` |
| Frecuencia de `/cmd_vel` | 20 Hz (`controller_frequency` y `smoothing_frequency`) | Una orden por ciclo de tiempo real del sistema (`system_node.rt_freq`, 200 Hz por defecto), aunque el controlador calcule a 30 Hz: el suavizador acerca la orden publicada a la última calculada en cada ciclo |

Las diferencias de velocidad angular y aceleración son reales y afectan a los resultados: el ejercicio 3 las iguala y mide su efecto. La frecuencia de publicación también es distinta por diseño: la explica la [guía de diseño de EasyNav](https://easynavigation.github.io/latest/developer_guide/design.html) (apartados *Velocity Output* y *Frequencies*).

### 2.5 Límites de la comparación

- **Es una simulación**: no hay deslizamiento real de ruedas, ruido de sensores realista ni latencias de red. Sirve para comparar en igualdad de condiciones, no para predecir el rendimiento en el robot real.
- **Un escenario y una configuración**: los resultados dicen cómo se comportan *estas* configuraciones *en este mundo*. Otro mundo (pasillos estrechos, obstáculos móviles) puede invertir las conclusiones.
- **Pocas repeticiones**: con 9 intentos por stack se ven diferencias grandes y consistentes. Para afirmar diferencias pequeñas hacen falta más repeticiones y un test estadístico (ejercicio 4).
- **Lo que no se mide**: consumo de CPU, facilidad de configuración, ecosistema y documentación, o comportamiento ante fallos. También cuentan al elegir.

## 3. Ejemplo guiado

El ejemplo tiene tres paquetes:

- `m3_5_benchmark_interfaces`: el mensaje `NavTrial`.
- `m3_5_benchmark_py`: el cliente `nav_benchmark`, el analizador `analyze_benchmark` y el launch del experimento.
- `m3_5_benchmark_cpp`: el mismo cliente `nav_benchmark` en C++.

El mensaje (fragmento de `msg/NavTrial.msg`):

```text
string stack                 # etiqueta del experimento: "nav2", "easynav"...
string language              # implementación del cliente: "py" o "cpp"
uint32 run                   # repetición de la ruta (0..runs-1)
uint32 goal_index            # índice del objetivo dentro de la ruta
bool success                 # true si la acción terminó en SUCCEEDED
string status                # SUCCEEDED, ABORTED, CANCELED, REJECTED o TIMEOUT
float64 duration             # [s] desde que el servidor acepta el objetivo hasta el resultado
float64 reaction_latency     # [s] desde la aceptación hasta la primera orden no nula
float64 path_length          # [m] distancia recorrida según /odom
float64 final_error          # [m] distancia entre el objetivo y la pose final en map
float64 mean_abs_linear_acc  # [m/s²] media de |Δv/Δt| entre órdenes consecutivas
float64 cmd_period_max       # [s] periodo máximo (un hueco largo = el robot va «a ciegas»)
```

### 3.1 Python

```text
m3_5_benchmark_py/
├── package.xml                  ← exec_depend: rclpy, nav2_msgs, tf2_ros, rosbag2_py,
│                                   python3-matplotlib, curso_navigation, m3_5_benchmark_interfaces...
├── setup.py                     ← entry points nav_benchmark y analyze_benchmark; instala launch/
├── launch/benchmark.launch.py   ← simulación + stack + benchmark + bag
├── m3_5_benchmark_py/
│   ├── metrics.py               ← cuentas puras (sin ROS), probadas con pytest
│   ├── nav_benchmark.py         ← el cliente que mide
│   └── analyze_bags.py          ← lee los bags y hace la tabla y las gráficas
└── test/test_metrics.py         ← 5 tests de las métricas
```

**Las métricas, sin ROS** (`metrics.py`). Separarlas del nodo permite probarlas con pytest sin arrancar nada (como en el módulo [2.8](../fase2_intermedio/2_8_testing.md)). Cada orden de velocidad actualiza la latencia de reacción, la aceleración y el periodo:

```python
def add_cmd(self, t: float, v: float, w: float) -> None:
    self.cmd_count += 1
    if self.reaction_time is None and (
            abs(v) > self.min_cmd_speed or abs(w) > self.min_cmd_speed):
        self.reaction_time = t - self.start_time      # primera orden no nula
    if self._last_cmd is not None:
        dt = t - self._last_cmd[0]
        # Dos órdenes con la misma marca de tiempo (dt = 0) no aportan
        # aceleración: dividir entre cero daría infinito.
        if dt > 1e-6:
            self._periods.append(dt)
            self._lin_acc.append(abs(v - self._last_cmd[1]) / dt)
            self._ang_acc.append(abs(w - self._last_cmd[2]) / dt)
    self._last_cmd = (t, v, w)
```

**El cliente** (`nav_benchmark.py`) es una máquina de estados sin bloqueos: un timer a 10 Hz decide cuándo enviar el siguiente objetivo y vigila el timeout, y los callbacks de la acción hacen el resto. El primer detalle importante es que **la acción existe antes de que el stack esté listo**: `bt_navigator` la crea al configurarse, pero rechaza objetivos hasta que se activa. Un rechazo antes del primer objetivo aceptado no cuenta como fallo:

```python
def on_goal_response(self, future: Future) -> None:
    self.waiting_ = False
    handle = future.result()
    if (handle is None or not handle.accepted) and not self.accepted_any_:
        # ERROR TÍPICO: suponer que server_is_ready() == «el stack está listo».
        self.get_logger().info(
            'Objetivo rechazado: el stack aún no está activo; reintento en 2 s')
        self.server_ready_time_ = self.get_clock().now()
        self.delay_ = 2.0
        return
    ...
    # El intento empieza al aceptarse: así no medimos el tiempo de envío.
    self.metrics_.reset(self.now_s())
    handle.get_result_async().add_done_callback(self.on_result)
```

El segundo: las órdenes se fechan con la **marca de tiempo del mensaje**, no con la hora de llegada. Así el periodo y las aceleraciones no dependen de cuándo el executor atiende el callback:

```python
def on_cmd(self, msg: TwistStamped) -> None:
    if not self.goal_active_:
        return
    stamp = Time.from_msg(msg.header.stamp).nanoseconds * 1e-9
    t = stamp if stamp > 0.0 else self.now_s()
    self.metrics_.add_cmd(t, msg.twist.linear.x, msg.twist.angular.z)
```

Al terminar cada intento, el error final se calcula con TF (`map → base_footprint`, módulo [2.1](../fase2_intermedio/2_1_tf2.md)) y todo se publica en un `NavTrial`. El nodo termina solo cuando acaba la ruta: `main()` gira con `spin_once` mientras `node.done` sea falso, en lugar de `spin()`.

**El launch del experimento** (`benchmark.launch.py`) junta cuatro piezas:

```python
# Un GroupAction por stack: sus argumentos no pisan los de este launch.
nav2 = GroupAction(
    [IncludeLaunchDescription(
        PathJoinSubstitution([nav_launch, 'nav2.launch.py']), launch_arguments=common)],
    condition=IfCondition(EqualsSubstitution(stack, 'nav2')))
easynav = GroupAction(
    [IncludeLaunchDescription(
        PathJoinSubstitution([nav_launch, 'easynav.launch.py']),
        launch_arguments=common + [('nav2_bridge', 'true')])],
    condition=IfCondition(EqualsSubstitution(stack, 'easynav')))

# El paquete del cliente se compone con la sustitución: m3_5_benchmark_py o _cpp.
benchmark = Node(package=['m3_5_benchmark_', language], executable='nav_benchmark', ...)

# ros2 bag record con el reloj de Gazebo; la carpeta es bench_<stack>_<language>.
record = ExecuteProcess(
    cmd=['ros2', 'bag', 'record', '--use-sim-time', '-o', LaunchConfiguration('bag'),
         '--topics'] + TOPICS, ...)

# Cuando el benchmark termina, se cierra todo el launch (y el bag se cierra bien).
shutdown_on_end = RegisterEventHandler(OnProcessExit(
    target_action=benchmark,
    on_exit=[EmitEvent(event=Shutdown(reason='benchmark terminado'))]))
```

Ese cierre automático es la razón de un cambio en el launch común de Gazebo: con `ros_gz_sim/gz_sim.launch.py`, Gazebo se lanza a través de un shell y, cuando el launch se cierra solo, el servidor de Gazebo queda **huérfano** y el siguiente experimento arranca un segundo mundo junto a él. `curso_robot_gazebo/sim.launch.py` lanza `gz sim` sin shell (módulo [2.3](../fase2_intermedio/2_3_gazebo.md)).

**Compilar y ejecutar.** Desde `ros2_ws/` (con las dependencias instaladas, ver el [README de la fase](README.md#instalar-nav2-slam_toolbox-easynav-y-el-resto-de-la-fase)):

```bash
colcon build --symlink-install --packages-up-to m3_5_benchmark_py m3_5_benchmark_cpp
source install/setup.bash
ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=nav2 language:=py runs:=3
ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=easynav language:=py runs:=3
```

Cada experimento tarda unos 4 minutos y no abre ventanas (`gui:=false` por defecto; `rviz:=true` abre RViz). La carpeta del bag no debe existir: bórrala antes de repetir, o elige otra con `bag:=<carpeta>`. Otros argumentos: `runs` (repeticiones), `label` (etiqueta de los resultados; por defecto, el nombre del stack) y, solo para EasyNav, `overrides_file` (parámetros que se aplican encima de los comunes). Salida resumida con Nav2:

```text
[INFO] [nav_benchmark-21]: process started with pid [165213]
[ros2-20] [INFO] [rosbag2_recorder]: Recording...
[nav_benchmark-21] [INFO] [nav_benchmark]: nav_benchmark [nav2]: 3 objetivos x 3 repeticiones; esperando a la acción 'navigate_to_pose'...
[ros2-20] [INFO] [rosbag2_recorder]: Sim time /clock found, starting recording.
[INFO] [create-3]: process has finished cleanly [pid 165101]
[nav_benchmark-21] [INFO] [nav_benchmark]: Servidor de acción disponible; primer objetivo en 10 s
[nav_benchmark-21] [INFO] [nav_benchmark]: [run 0] objetivo 0: (3.50, -0.50, 0.00)
[nav_benchmark-21] [INFO] [nav_benchmark]: [run 0] objetivo 0: SUCCEEDED en 21.0 s, 7.66 m, error 0.19 m, reacción 0.03 s, periodo cmd 50/50 ms
[nav_benchmark-21] [INFO] [nav_benchmark]: [run 0] objetivo 1: (-3.50, 2.80, 3.14)
[nav_benchmark-21] [INFO] [nav_benchmark]: [run 0] objetivo 1: SUCCEEDED en 24.1 s, 8.21 m, error 0.19 m, reacción 0.03 s, periodo cmd 50/51 ms
[nav_benchmark-21] [INFO] [nav_benchmark]: [run 0] objetivo 2: (-3.00, 0.00, 0.00)
[nav_benchmark-21] [INFO] [nav_benchmark]: [run 0] objetivo 2: SUCCEEDED en 10.9 s, 2.90 m, error 0.18 m, reacción 0.03 s, periodo cmd 50/50 ms
...
[nav_benchmark-21] [INFO] [nav_benchmark]: [run 2] objetivo 2: SUCCEEDED en 10.8 s, 2.89 m, error 0.18 m, reacción 0.03 s, periodo cmd 50/50 ms
[nav_benchmark-21] [INFO] [nav_benchmark]: Fin [nav2]: 9/9 objetivos alcanzados (100 %), duración media 18.7 s
[INFO] [nav_benchmark-21]: process has finished cleanly [pid 165213]
[ros2-20] [INFO] [rosbag2_recorder]: Recording stopped
[INFO] [ros2-20]: process has finished cleanly [pid 165208]
[INFO] [gazebo-1]: process has finished cleanly [pid 165099]
...
```

Antes del primer objetivo aparecen cientos de líneas de Gazebo, Nav2 y AMCL (las mismas de [3.2](3_2_nav2.md)); al final, `launch` cierra todos los procesos uno a uno. Con EasyNav la salida del cliente es igual, con `[easynav]` en lugar de `[nav2]`.

**Analizar los bags.** `analyze_benchmark` lee el topic `/benchmark/trials` de cada bag con `rosbag2_py`, agrupa por stack y lenguaje del cliente y escribe la tabla en Markdown. Con `--plot` dibuja las distribuciones y con `--csv` guarda todos los intentos:

```bash
ros2 run m3_5_benchmark_py analyze_benchmark bench_nav2_py bench_easynav_py \
  --plot comparativa.png --csv intentos.csv
```

El resultado está en el [apartado 3.4](#34-resultados-del-experimento).

### 3.2 C++

```text
m3_5_benchmark_cpp/
├── package.xml                            ← depend: rclcpp, rclcpp_action, nav2_msgs, tf2_ros...
├── CMakeLists.txt                         ← ejecutable nav_benchmark + gtest de las métricas
├── include/m3_5_benchmark_cpp/metrics.hpp ← las mismas cuentas que metrics.py (solo cabecera)
├── src/nav_benchmark.cpp                  ← el cliente
└── test/test_metrics.cpp
```

La versión C++ hace exactamente lo mismo. El envío del objetivo usa `SendGoalOptions` con dos lambdas, la de respuesta y la de resultado; capturan `this` porque el nodo vive en un `SharedPtr` que dura más que cualquier callback:

```cpp
rclcpp_action::Client<NavigateToPose>::SendGoalOptions options;
options.goal_response_callback = [this](GoalHandle::SharedPtr handle) {
    waiting_ = false;
    if (!handle && !accepted_any_) {
      // ERROR TÍPICO: suponer que action_server_is_ready() == «el stack está listo».
      RCLCPP_INFO(get_logger(), "Objetivo rechazado: el stack aún no está activo; reintento en 2 s");
      wait_start_ = now_s();
      delay_ = 2.0;
      return;
    }
    ...
    metrics_.reset(now_s());   // el intento empieza al aceptarse el objetivo
  };
options.result_callback = [this](const GoalHandle::WrappedResult & result) {
    ...
    finish_trial(status, result.code == rclcpp_action::ResultCode::SUCCEEDED);
  };
client_->async_send_goal(goal, options);
```

En rclcpp, un objetivo rechazado llega como un `handle` nulo; en rclpy, como un handle con `accepted == False`. El error final usa `tf2::TimePointZero` («la transformada más reciente»):

```cpp
const auto tf = tf_buffer_->lookupTransform(global_frame_, robot_frame_, tf2::TimePointZero);
```

En `CMakeLists.txt`, las dependencias se enlazan con `target_link_libraries(... ${nav2_msgs_TARGETS} ${m3_5_benchmark_interfaces_TARGETS} ...)` (`ament_target_dependencies` está obsoleto en Lyrical), y el test de las métricas es un `ament_add_gtest` que no necesita ROS. El launch es el mismo: `language:=cpp` lanza este cliente.

```bash
ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=nav2 language:=cpp runs:=3
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Cliente de acción | `ActionClient` + `send_goal_async` + `add_done_callback` | `rclcpp_action::create_client` + `async_send_goal(goal, SendGoalOptions)` |
| Objetivo rechazado | handle con `accepted == False` | handle nulo (`nullptr`) |
| Instante «más reciente» en TF | `Time()` | `tf2::TimePointZero` |
| Bucle principal | `rclpy.spin_once(node, timeout_sec=0.1)` mientras no `done` | `executor.spin_once(100ms)` mientras no `done()` |
| Métricas sin ROS | `metrics.py` + pytest | `metrics.hpp` + gtest |
| ¿Influye en el resultado? | No: los dos clientes miden lo mismo con el reloj de Gazebo (ver 3.4) | |

### 3.4 Resultados del experimento

Los cuatro experimentos (2 stacks × 2 clientes, 3 repeticiones de la ruta cada uno, 36 intentos en total) se ejecutaron en el equipo de referencia, con Lyrical (Nav2 1.5.4 y EasyNav 0.5.2), con:

```bash
for stack in nav2 easynav; do for lang in py cpp; do
  ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=$stack language:=$lang runs:=3
done; done
ros2 run m3_5_benchmark_py analyze_benchmark bench_nav2_py bench_nav2_cpp \
  bench_easynav_py bench_easynav_cpp --plot 3_5_benchmark.png --csv intentos.csv
```

| Métrica | easynav (cpp) | easynav (py) | nav2 (cpp) | nav2 (py) |
|---|---|---|---|---|
| Éxito | 9/9 (100 %) | 9/9 (100 %) | 9/9 (100 %) | 9/9 (100 %) |
| Tiempo hasta el objetivo [s] | 20.77 ± 6.56 | 20.72 ± 6.68 | 18.76 ± 5.99 | 18.74 ± 5.99 |
| Distancia recorrida [m] | 6.42 ± 2.69 | 6.42 ± 2.68 | 6.29 ± 2.54 | 6.27 ± 2.54 |
| Latencia de reacción [ms] | 15.67 ± 7.19 | 15.78 ± 8.23 | 48.00 ± 0.00 | 30.22 ± 1.30 |
| Error final de posición [cm] | 5.63 ± 1.40 | 5.83 ± 1.49 | 18.04 ± 0.89 | 18.51 ± 0.54 |
| Suavidad: \|Δv/Δt\| medio [m/s²] | 0.11 ± 0.02 | 0.12 ± 0.01 | 0.05 ± 0.02 | 0.05 ± 0.02 |
| Suavidad: \|Δω/Δt\| medio [rad/s²] | 0.54 ± 0.15 | 0.55 ± 0.12 | 0.27 ± 0.02 | 0.26 ± 0.04 |
| Periodo medio de /cmd_vel [ms] | 13.67 ± 0.77 | 13.45 ± 0.62 | 50.00 ± 0.00 | 50.00 ± 0.00 |
| Periodo máximo de /cmd_vel [ms] | 26.22 ± 1.48 | 26.56 ± 1.67 | 50.56 ± 0.53 | 50.33 ± 0.71 |

La tabla da media ± desviación típica de los 9 intentos de cada grupo. En tiempo y distancia, esa desviación es grande porque mezcla tres objetivos de longitud muy distinta; por objetivo, la variación entre repeticiones es de décimas de segundo:

| Objetivo | Nav2: tiempo [s] | EasyNav: tiempo [s] | Nav2: distancia [m] | EasyNav: distancia [m] |
|---|---|---|---|---|
| 1: (3.5, -0.5), sala este | 21.5 ± 0.3 | 23.7 ± 0.1 | 7.77 | 8.04 |
| 2: (-3.5, 2.8), esquina noroeste | 23.9 ± 0.4 | 26.5 ± 0.1 | 8.17 | 8.38 |
| 3: (-3.0, 0.0), salida | 10.9 ± 0.2 | 12.1 ± 0.1 | 2.90 | 2.84 |
| Ruta completa | 56.3 | 62.2 | | |

(6 intentos por celda: los clientes Python y C++ juntos.)

![Distribución de las métricas por stack y cliente](assets/3_5_benchmark.png)

**Qué dicen los datos** (de este escenario y esta configuración):

- **Fiabilidad**: empate. Los dos stacks alcanzan los 18 objetivos sin un solo fallo. En un mundo despejado y con buena localización, la tasa de éxito no distingue; para eso hace falta un escenario más difícil (ejercicio 4).
- **Rapidez**: Nav2 es un 10 % más rápido en cada objetivo (56 s frente a 62 s por ruta), con caminos parecidos (EasyNav recorre hasta 0.3 m más). La diferencia es mucho mayor que la variación entre repeticiones, así que es real **para esta configuración**. Una hipótesis razonable sale del apartado 2.4: Nav2 gira más deprisa (1.5 y 1.2 rad/s frente a 1.0 y 0.8) y acelera algo más. El ejercicio 3 la pone a prueba.
- **Precisión de llegada**: EasyNav deja el robot a 3.4–7.1 cm del objetivo; Nav2, a 17–20 cm, siempre justo dentro de la tolerancia de 0.2 m: da el objetivo por alcanzado en cuanto entra en el círculo y solo corrige la orientación. Con la misma tolerancia de sistema, el controlador de EasyNav sigue acercándose (tiene su propia tolerancia, `rpp.xy_goal_tolerance: 0.15`, y frena al aproximarse). El error de orientación es parecido en los dos (entre 0.22 y 0.30 rad, en el límite de la tolerancia de 0.3 rad).
- **Reacción**: los dos empiezan a moverse entre 8 y 48 ms después de aceptar el objetivo. EasyNav reacciona antes pero es más variable (8–31 ms), porque depende de en qué momento de su ciclo llega el objetivo. Nav2 es muy regular: 28–32 ms con el cliente Python y 48 ms exactos en los 9 intentos con el de C++. Esa diferencia entre clientes (que con Rolling no aparecía) indica que la medida incluye también cuándo atiende cada cliente sus callbacks: compara la reacción solo entre stacks medidos con el mismo cliente.
- **Suavidad del mando**: Nav2 cambia la velocidad la mitad de bruscamente (0.05 frente a 0.11–0.12 m/s² y 0.26–0.27 frente a 0.54–0.55 rad/s² de media). Ojo al leer esta métrica: compara órdenes consecutivas, y los dos stacks publican a ritmos muy distintos (Nav2 cada 50 ms; EasyNav cada 14 ms de media, con huecos de hasta 31 ms, porque publica en cada ciclo de su sistema). Es una medida de cómo de «nervioso» es el mando publicado, no de la aceleración real del robot, que se vería en `/odom`.
- **El cliente no influye** en lo que mide el stack: Python y C++ dan el mismo tiempo, distancia y error dentro de la variación entre intentos (por ejemplo, 18.74 frente a 18.76 s con Nav2). La excepción es la latencia de reacción, como se ha visto arriba. Es lo esperado: miden con el reloj de la simulación y solo esperan respuestas. Es también una comprobación de que el benchmark mide al stack y no a sí mismo.

**Qué no dicen**: cuál es «mejor». Con otra configuración (por ejemplo, los límites de giro igualados, o la tolerancia del controlador de EasyNav subida a 0.2 m) los números cambian, y en otro mundo pueden invertirse. Lo que sí deja el experimento es un procedimiento para responder a esa pregunta con tu robot y tus requisitos, y unos bags con los que cualquiera puede rehacer estas tablas.

## 4. Inspección y depuración

**Qué hay en un bag del experimento:**

```text
$ ros2 bag info bench_nav2_py
Files:             0_bench_nav2_py_2026_12_20-01_56_51.mcap
Bag size:          17.0 MiB
Storage id:        mcap
ROS Distro:        lyrical
Duration:          188.190000000s
Start:             Jan  1 1970 01:00:00.003000000 (0.003000000)
End:               Jan  1 1970 01:03:08.193000000 (188.193000000)
Messages:          207836
Topic information: Topic: /benchmark/trials | Type: m3_5_benchmark_interfaces/msg/NavTrial | Count: 9 | Serialization Format: cdr
                   Topic: /clock | Type: rosgraph_msgs/msg/Clock | Count: 188191 | Serialization Format: cdr
                   Topic: /cmd_vel | Type: geometry_msgs/msg/TwistStamped | Count: 3548 | Serialization Format: cdr
                   Topic: /odom | Type: nav_msgs/msg/Odometry | Count: 5535 | Serialization Format: cdr
                   Topic: /tf | Type: tf2_msgs/msg/TFMessage | Count: 10552 | Serialization Format: cdr
                   Topic: /tf_static | Type: tf2_msgs/msg/TFMessage | Count: 1 | Serialization Format: cdr
```

Tres detalles: las fechas son de 1970 porque el bag se grabó con `--use-sim-time` (el reloj de Gazebo empieza en 0); el formato es MCAP, el predeterminado en Lyrical; y `/clock` (a 1 kHz) es el 90 % de los mensajes. Se graba para poder reproducir el bag con su reloj (`ros2 bag play --clock`), pero si solo te interesan los resultados basta con `/benchmark/trials`.

**Ver los intentos grabados** sin el analizador:

```bash
ros2 bag play bench_nav2_py --topics /benchmark/trials &
ros2 topic echo /benchmark/trials --field status
```

**Mientras corre un experimento**, desde otra terminal (con el mismo `ROS_DOMAIN_ID`):

| Comando | Qué mirar |
|---|---|
| `ros2 action info /navigate_to_pose` | Que haya **un** servidor: `bt_navigator` o `easynav_nav2_bridge`, nunca los dos |
| `ros2 topic hz /cmd_vel` | 20 Hz con Nav2; con EasyNav, una orden por ciclo de tiempo real del sistema (más de 100 Hz en el equipo de referencia) |
| `ros2 topic echo /benchmark/trials` | Cada intento según termina |
| `ros2 run rqt_plot rqt_plot /cmd_vel/twist/linear/x /cmd_vel/twist/angular/z` | La forma del mando: rampas suaves o escalones |
| `pgrep -af gz-sim-main` | Un único servidor de Gazebo |

**Ver la ruta**: `rviz:=true` abre RViz con el mapa, el camino planificado y el robot. Para mirar con calma un intento ya grabado, reproduce el bag con `ros2 bag play` y abre RViz con `use_sim_time:=true`.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| Los primeros intentos fallan con `ABORTED` y el log de Gazebo dice `Another world of the same name is running` | Quedó un Gazebo huérfano de un experimento anterior | `pgrep -af gz-sim-main` y termina ese proceso. El launch común ya lanza Gazebo sin shell para que no ocurra |
| `Objetivo rechazado: el stack aún no está activo` al empezar | `bt_navigator` crea la acción al configurarse, pero no acepta objetivos hasta activarse | Es normal: el cliente reintenta cada 2 s. Si se repite más de un minuto, mira el `lifecycle_manager` |
| El cliente espera para siempre la acción con `stack:=easynav` | Falta el puente: `easynav.launch.py` sin `nav2_bridge:=true` | `benchmark.launch.py` ya lo pasa; si lanzas EasyNav a mano, añádelo |
| Con EasyNav, el primer objetivo se acepta pero el robot nunca se mueve; los siguientes dan `Trying to send new goals in state 1. Ignoring` | El objetivo llegó al puente antes de que EasyNav estuviera activo: el puente acepta cualquier objetivo, este se pierde y el puente se queda esperando una confirmación que no llega | Por eso el cliente espera `start_delay` tras ver el servidor. El [proyecto final](proyecto_final.md) espera, además, la TF `map → base_footprint` del localizador |
| Un stack siempre termina con un error final de ~0.22 m y el otro de ~0.15 m | Tolerancias de llegada distintas: miden la configuración, no el stack | Iguala `xy_goal_tolerance` / `yaw_goal_tolerance` con `position_tolerance` / `angle_tolerance` |
| `ros2 bag record` falla: la carpeta ya existe | El bag de una ejecución anterior | Bórrala o usa `bag:=<otra carpeta>` |
| El bag está vacío o le falta `metadata.yaml` | El grabador murió con SIGKILL (por ejemplo, al matar todo el grupo de procesos) | Cierra el launch con Ctrl+C o deja que termine solo; con `ros2 bag reindex <carpeta>` se recupera parte |
| Tiempos muy distintos entre repeticiones idénticas | El ordenador va justo y Gazebo no llega a tiempo real; o algún nodo sin `use_sim_time` | Cierra programas pesados, comprueba el factor de tiempo real (`gz topic -e -t /stats`) y que todo use `use_sim_time` |
| Conclusiones contradictorias entre dos ejecuciones | Pocas repeticiones: la diferencia entre stacks es menor que la variación entre intentos | Más repeticiones y un test estadístico (ejercicio 4) |

## 6. Ejercicios

Las soluciones están en [soluciones/3_5_comparativa_nav2_easynav.md](soluciones/3_5_comparativa_nav2_easynav.md).

**Ejercicio 1: tu propia comparativa.** Ejecuta el experimento con los dos stacks y el cliente que prefieras (`runs:=3`) y genera la tabla y la gráfica con `analyze_benchmark`. ¿Coinciden tus resultados con los del apartado 3.4? ¿Qué métricas cambian más entre repeticiones del mismo stack?

<details><summary>Pista</summary>

Cada `ros2 launch` termina solo cuando acaba la ruta. Los bags quedan en la carpeta desde la que lo lanzas (`bench_<stack>_<lenguaje>`). Pasa al analizador las carpetas de los dos bags y añade `--csv` para ver cada intento.

</details>

[Ver solución](soluciones/3_5_comparativa_nav2_easynav.md#ejercicio-1)

**Ejercicio 2: recalcular la suavidad desde los datos en bruto.** El `NavTrial` resume cada intento, pero el bag también guarda cada mensaje de `/cmd_vel`. Escribe un script que lea `/cmd_vel` de un bag y calcule, para todo el experimento, el periodo medio y máximo entre órdenes y la media de \|Δv/Δt\|. ¿Coincide con lo que dio el benchmark? ¿Por qué no exactamente?

<details><summary>Pista</summary>

Usa `rosbag2_py.SequentialReader` con un `StorageFilter(topics=['/cmd_vel'])` y `rclpy.serialization.deserialize_message` con `TwistStamped`, como hace `analyze_bags.py` con `/benchmark/trials`. El benchmark solo cuenta las órdenes **mientras hay un objetivo activo**; el bag lo tiene todo, también las pausas entre objetivos.

</details>

[Ver solución](soluciones/3_5_comparativa_nav2_easynav.md#ejercicio-2)

**Ejercicio 3: igualar los límites de giro.** En el apartado 2.4, Nav2 puede girar a 1.5 rad/s (1.2 rad/s en el sitio) y EasyNav a 1.0 (0.8 en el sitio). Repite el experimento de EasyNav con los mismos límites de giro que Nav2, sin modificar `easynav_costmap.params.yaml`, y compara la duración de los intentos con la del experimento original.

<details><summary>Pista</summary>

`easynav.launch.py` acepta un segundo archivo de parámetros, `overrides_file`, que se carga después del principal y solo contiene lo que cambia; `benchmark.launch.py` se lo pasa con el mismo nombre. Los parámetros son `robot_limits.max_angular_vel` y `rpp.rotate_to_heading_angular_vel`, del nodo `controller_node`. Con `label:=` y `bag:=` distingues la variante del experimento original en la tabla.

</details>

[Ver solución](soluciones/3_5_comparativa_nav2_easynav.md#ejercicio-3)

**Ejercicio 4 (reto abierto): un escenario que discrimine.** Con tres repeticiones en un mundo despejado, los dos stacks llegan siempre. Diseña un experimento en el que las diferencias importen: obstáculos que no están en el mapa, una puerta más estrecha o un objetivo junto a una pared. Añade al menos una métrica de seguridad (por ejemplo, la distancia mínima a un obstáculo medida con `/scan`), repite lo suficiente y decide con un test estadístico si la diferencia entre stacks es real.

<details><summary>Pista</summary>

Puedes añadir obstáculos en marcha con `ros2 run ros_gz_sim create` (módulo [2.3](../fase2_intermedio/2_3_gazebo.md)), sin tocar el mapa: así el stack solo los ve con el láser. Para la estadística basta con `scipy.stats.mannwhitneyu` (instalable con rosdep: `python3-scipy`), que no supone distribuciones normales.

</details>

[Ver solución](soluciones/3_5_comparativa_nav2_easynav.md#ejercicio-4)

## 7. Resumen

- Comparar stacks exige un experimento justo: mismo robot, mundo, mapa, pose inicial, ruta, tolerancias y velocidad tope; varias repeticiones; una sola variable.
- `NavigateToPose` es una interfaz común: Nav2 la ofrece de serie y EasyNav a través de `easynav_nav2_bridge`, así que el mismo cliente mide a los dos.
- Las métricas (éxito, duración, latencia de reacción, distancia, error final, suavidad y regularidad del mando) se miden con el reloj de la simulación y se publican en un mensaje propio, `NavTrial`.
- Cada experimento se graba en un bag con los resultados y los datos en bruto: cualquiera puede rehacer la tabla, o recalcular las métricas, sin volver a simular.
- Un cliente de acción no debe fiarse de que la acción exista: el stack puede rechazar objetivos hasta estar activo.
- Un launch que se cierra solo (`OnProcessExit` → `Shutdown`) debe lanzar Gazebo sin shell para no dejar simulaciones huérfanas.
- Los resultados valen para esta configuración y este escenario; diferencias pequeñas necesitan más repeticiones y estadística.

## 8. Para saber más

- [Configuración de `bt_navigator` y la acción `NavigateToPose` (Nav2)](https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/)
- [Guía de ajuste de Nav2](https://docs.nav2.org/lyrical/configuration_and_development/tuning_guide/)
- [Documentación de EasyNav](https://easynavigation.github.io/latest/) y [cómo dar órdenes a EasyNav](https://easynavigation.github.io/latest/developer_guide/commanding.html)
- [Repositorio de `easynav_nav2_bridge`](https://github.com/EasyNavigation/easynav_nav2_bridge)
- [Grabar y reproducir datos con `ros2 bag`](https://docs.ros.org/en/lyrical/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html)
- [Escribir un cliente de acción en C++](https://docs.ros.org/en/lyrical/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html)
- [Tests en Python](https://docs.ros.org/en/lyrical/Developer-Tools/Debugging/Testing/Python.html) y [en C++](https://docs.ros.org/en/lyrical/Developer-Tools/Debugging/Testing/Cpp.html)

[⬅ Anterior](3_4_easynav_plugins_mapas.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_6_ros2_control.md)
