# 2.3 Simulación con Gazebo

[⬅ Anterior](2_2_urdf_xacro.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_4_qos_dds.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Qué versión de Gazebo usar con Rolling](#21-qué-versión-de-gazebo-usar-con-rolling)
  - [2.2 Las piezas: mundo SDF, modelos, sistemas y sensores](#22-las-piezas-mundo-sdf-modelos-sistemas-y-sensores)
  - [2.3 El puente Gazebo ↔ ROS 2](#23-el-puente-gazebo--ros-2)
  - [2.4 El tiempo de simulación](#24-el-tiempo-de-simulación)
  - [2.5 La simulación común del curso](#25-la-simulación-común-del-curso)
  - [2.6 Cuándo simular y cuándo no](#26-cuándo-simular-y-cuándo-no)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.1 Python](#31-python)
  - [3.2 C++](#32-c)
  - [3.3 Comparativa Python vs C++](#33-comparativa-python-vs-c)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

Al terminar este módulo serás capaz de:

- Explicar qué versión de Gazebo corresponde a ROS 2 Rolling y cómo se instala con rosdep a través de los paquetes *vendor*.
- Describir las piezas de una simulación: mundo SDF, modelos, sistemas (*plugins*) y sensores.
- Configurar `ros_gz_bridge` para cruzar topics entre Gazebo y ROS 2, indicando el tipo y la dirección de cada uno.
- Usar el tiempo de simulación (`/clock` y `use_sim_time`) en tus propios nodos.
- Escribir un nodo (Python y C++) que reaccione a un sensor simulado y lanzarlo junto con la simulación desde un launch propio.

## 1. El problema

Has escrito un nodo que debe frenar el robot cuando el lidar detecta una pared. Probarlo en el robot real tiene varios problemas: si el código falla, el robot choca; solo hay un robot y lo comparten varias personas; la batería dura lo que dura; y cada prueba es distinta (la persona que pasa, la luz, la posición de salida), así que no puedes repetir exactamente el mismo experimento después de cambiar una línea. Además, para algunas pruebas (que el lidar deje de publicar, que haya un obstáculo a 10 cm) tendrías que provocar a propósito situaciones peligrosas.

```mermaid
flowchart LR
    DEV[Tu nodo nuevo] -->|"cada prueba"| R[("Robot real")]
    R --> C1["Si hay un error,<br/>el robot choca"]
    R --> C2["Un solo robot<br/>para todo el equipo"]
    R --> C3["Batería y tiempo<br/>de preparación"]
    R --> C4["Ninguna prueba<br/>se repite igual"]
    class DEV rosnode
    class R hw
    class C1,C2,C3,C4 bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

Un **simulador** calcula la física del robot y del entorno y genera los datos que darían sus sensores. [**Gazebo**](https://gazebosim.org/docs/latest/getstarted/) es el simulador de referencia en ROS: simula la dinámica (motores, rozamiento, colisiones), los sensores (lidar, cámara, IMU…) y publica todo por su propio sistema de mensajería, *gz-transport*. Un nodo puente, [`ros_gz_bridge`](https://index.ros.org/p/ros_gz_bridge/), traduce esos mensajes a topics de ROS 2. Tus nodos no saben si los datos vienen de un robot real o de Gazebo: si el código funciona en simulación con los mismos topics y tipos, funcionará igual con el robot real (salvo por las diferencias físicas, que siempre existen).

### 2.1 Qué versión de Gazebo usar con Rolling

Gazebo publica una versión con nombre cada año, y cada distribución de ROS 2 tiene una **versión recomendada**. La tabla de [instalación de Gazebo con ROS](https://gazebosim.org/docs/latest/ros_installation/) (consultada al escribir este módulo) dice:

| ROS 2 | Gazebo recomendado |
|---|---|
| **Rolling** | **Gazebo Rotary** (versión en desarrollo) |
| Lyrical (LTS) | Gazebo Jetty |
| Kilted | Gazebo Ionic |
| Jazzy (LTS) | Gazebo Harmonic |

La propia tabla aclara que Rolling **sigue el desarrollo de la próxima versión de Gazebo**: sus paquetes *vendor* contienen **versiones previas** (*prereleases*) de las bibliotecas de Gazebo, compiladas desde las ramas principales, que son el mismo código que acabará siendo Gazebo Rotary. En el equipo de referencia, `gz sim --version` responde `11.0.0~pre3`. Por su parte, la [página de Gazebo de la documentación de Rolling](https://docs.ros.org/en/rolling/Integrations-and-related/Simulators/Gazebo/Gazebo.html) remite a la [REP 2000](https://reps.openrobotics.org/rep-2000/) (plataformas y versiones de cada distribución) y a la guía de gazebosim.org.

**Cómo se instala.** No instales Gazebo por separado (ni con el instalador de gazebosim.org ni con `pip`): con ROS 2 se usan los **paquetes *vendor*** (`gz_sim_vendor`, `sdformat_vendor`, `gz_transport_vendor`…), que empaquetan Gazebo dentro de `/opt/ros/rolling/opt/`. Basta con declarar en tu `package.xml` los paquetes de integración que usas y dejar que **rosdep** instale el resto:

```xml
<exec_depend>ros_gz_sim</exec_depend>      <!-- arranca Gazebo e inserta modelos -->
<exec_depend>ros_gz_bridge</exec_depend>   <!-- puente de topics -->
```

```bash
cd ros2_ws
rosdep install --from-paths src --ignore-src -r -y
```

> **Rolling:** el metapaquete `ros-rolling-ros-gz` **no existe** en apt para Rolling (otras guías lo instalan con `apt install ros-<distro>-ros-gz`). No lo necesitas: rosdep instala `ros_gz_sim`, `ros_gz_bridge` y, con ellos, los *vendor* de Gazebo.

### 2.2 Las piezas: mundo SDF, modelos, sistemas y sensores

| Pieza | Qué es | En el curso |
|---|---|---|
| **Mundo** | Archivo [SDF](http://sdformat.org/spec) (*Simulation Description Format*, XML) con la física, la luz, el suelo, los obstáculos y los sistemas globales | `curso_robot_gazebo/worlds/curso_world.sdf`: dos salas en 10 x 8 m, con una puerta y 4 obstáculos |
| **Modelo** | Un objeto del mundo (robot, caja, pared) con *links*, *joints*, colisiones y apariencia. Gazebo también acepta un URDF y lo convierte a SDF | El robot `curso_robot` (URDF del módulo [2.2](2_2_urdf_xacro.md) con `use_gazebo:=true`) |
| **Sistema** (*system*, el *plugin* de Gazebo) | Biblioteca que añade comportamiento: física, sensores, control de ruedas… Se declara con `<plugin filename="..." name="...">` | Ver la tabla de abajo |
| **Sensor** | Elemento `<sensor>` dentro de un link: genera datos y los publica en un topic de Gazebo | `gpu_lidar` (`scan`), `camera` (`camera/image_raw`), `imu` (`imu`) |

Los **sistemas** que usa el robot del curso:

| Sistema (`filename`) | Dónde | Qué hace |
|---|---|---|
| `gz-sim-physics-system` | Mundo | Calcula la dinámica y las colisiones |
| `gz-sim-user-commands-system` | Mundo | Permite crear y borrar modelos en marcha (lo usa `ros_gz_sim create`) |
| `gz-sim-scene-broadcaster-system` | Mundo | Envía la escena a la interfaz gráfica |
| `gz-sim-sensors-system` | Mundo | Genera los datos de los sensores que necesitan *render* (lidar, cámara) |
| `gz-sim-imu-system` | Mundo | Genera los datos de las IMU |
| `gz-sim-diff-drive-system` | Robot | Convierte `cmd_vel` en velocidad de las ruedas y publica `odom` y la TF `odom → base_footprint` |
| `gz-sim-joint-state-publisher-system` | Robot | Publica la posición de las ruedas en `joint_states` |

Así se declara un sensor dentro del URDF (fragmento de `curso_robot_description/urdf/sensors.xacro`):

```xml
<gazebo reference="laser_link">
  <sensor name="lidar" type="gpu_lidar">
    <frame_id>laser_link</frame_id>   <!-- frame_id de los mensajes (SDF 1.12) -->
    <topic>scan</topic>               <!-- topic de Gazebo (no de ROS) -->
    <update_rate>10</update_rate>     <!-- Hz -->
    ...
  </sensor>
</gazebo>
```

> **Rolling (Gazebo Rotary, SDF 1.12):**
>
> - La etiqueta `<gz_frame_id>` de los tutoriales antiguos está **obsoleta**: se usa `<frame_id>`. Sin ella, el `frame_id` de los mensajes sería el nombre con ámbito de Gazebo (`curso_robot::...`), que no existe en el árbol TF.
> - El sistema `JointStatePublisher` publica **en cada paso de física (1000 Hz)** si no se le pone `<update_rate>`. El robot del curso lo limita a 50 Hz.

### 2.3 El puente Gazebo ↔ ROS 2

Gazebo y ROS 2 usan sistemas de mensajería distintos: `gz topic -l` y `ros2 topic list` muestran listas diferentes, aunque los nombres se parezcan. [`ros_gz_bridge`](https://gazebosim.org/docs/latest/ros2_integration/) es un nodo de ROS 2 que se suscribe en un lado y publica en el otro. Cada topic se declara en un YAML con cuatro datos: el nombre en cada lado, el tipo en cada lado y la **dirección**:

```yaml
# curso_robot_gazebo/config/bridge.yaml (fragmento)
- ros_topic_name: "cmd_vel"
  gz_topic_name: "cmd_vel"
  ros_type_name: "geometry_msgs/msg/TwistStamped"
  gz_type_name: "gz.msgs.Twist"
  direction: ROS_TO_GZ          # las órdenes van de ROS a Gazebo
- ros_topic_name: "scan"
  gz_topic_name: "scan"
  ros_type_name: "sensor_msgs/msg/LaserScan"
  gz_type_name: "gz.msgs.LaserScan"
  direction: GZ_TO_ROS          # los datos de los sensores van de Gazebo a ROS
```

```mermaid
flowchart LR
    subgraph GZ ["Gazebo Rotary (gz-transport)"]
        DD[DiffDrive]
        JSP[JointStatePublisher]
        LID[gpu_lidar]
        CAM[camera]
        IMU[imu]
        SIM["Reloj de la simulación"]
    end
    BR["ros_gz_bridge<br/>(parameter_bridge + bridge.yaml)"]
    subgraph ROS ["ROS 2"]
        CMD(["/cmd_vel<br/>TwistStamped"])
        ODOM(["/odom"])
        TF(["/tf"])
        JS(["/joint_states"])
        SCAN(["/scan"])
        IMG(["/camera/image_raw<br/>/camera/camera_info"])
        IMUT(["/imu"])
        CLK(["/clock"])
    end
    CMD -->|"ROS_TO_GZ"| BR -->|"cmd_vel"| DD
    DD -->|"odom, tf"| BR
    JSP -->|"joint_states"| BR
    LID -->|"scan"| BR
    CAM -->|"camera/*"| BR
    IMU -->|"imu"| BR
    SIM -->|"clock"| BR
    BR -->|"GZ_TO_ROS"| ODOM
    BR --> TF
    BR --> JS
    BR --> SCAN
    BR --> IMG
    BR --> IMUT
    BR --> CLK
    class DD,JSP,LID,CAM,IMU,SIM hw
    class BR rosnode
    class CMD,ODOM,TF,JS,SCAN,IMG,IMUT,CLK topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

El puente solo traduce lo que figura en el YAML. Si un sensor nuevo «no aparece en ROS», lo primero es comprobar que su topic está en el puente.

`/cmd_vel` es de tipo **`geometry_msgs/msg/TwistStamped`** (con cabecera), no `Twist`: es lo que esperan Nav2 y ros2_control en Rolling, y el curso lo usa desde ahora para que el robot sirva sin cambios en la fase 3.

### 2.4 El tiempo de simulación

Gazebo puede ir más rápido o más lento que el tiempo real, o estar en pausa. Para que todos los nodos compartan el mismo reloj, Gazebo publica su tiempo en `/clock` y cada nodo de ROS 2 que trabaje con la simulación arranca con el parámetro **`use_sim_time:=true`**: entonces `get_clock().now()`, los timers creados con `create_timer` y las marcas de tiempo usan ese reloj en lugar del reloj del sistema. Los mensajes de la simulación llevan stamps pequeños (`sec: 55`: segundos desde que arrancó Gazebo), no la fecha actual.

Mezclar nodos con y sin `use_sim_time` produce errores difíciles de ver: TF rechaza transformaciones «del futuro» o «del pasado», RViz descarta los scans y los bags se graban con tiempos incoherentes.

### 2.5 La simulación común del curso

El paquete `curso_robot_gazebo` arranca todo con un único launch, `sim.launch.py`, que usarás en el resto de la fase 2 y en la fase 3. Sus argumentos: `world` (ruta del SDF), `gui` (`true`: abre la interfaz de Gazebo; `false`: solo el servidor, con *render* sin pantalla), `rviz` (`false`), y la pose inicial `x` (`-3.0`), `y` (`0.0`) y `yaw` (`0.0`).

```mermaid
graph TD
    A["safety_sim.launch.py<br/>(m2_3_gazebo_py o m2_3_gazebo_cpp)"] -->|"GroupAction + IncludeLaunchDescription<br/>gui, rviz, x, y, yaw"| B["sim.launch.py<br/>(curso_robot_gazebo)"]
    A --> SS["safety_stop<br/>use_sim_time: true"]
    B --> G2["servidor de Gazebo<br/>gz sim -r -s --headless-rendering curso_world.sdf"]
    B -.->|"gui:=true"| G1["interfaz de Gazebo<br/>gz sim -g"]
    B --> RSP["robot_state_publisher<br/>xacro use_gazebo:=true"]
    B --> SP["create (ros_gz_sim)<br/>lee /robot_description e inserta el robot"]
    B --> BR["parameter_bridge (ros_gz_bridge)<br/>config/bridge.yaml"]
    B -.->|"rviz:=true"| RV["rviz2<br/>rviz/sim.rviz"]
    class SS,RSP,SP,BR rosnode
    class G1,G2 hw
    class RV tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

Puntos que conviene entender del launch común:

- **Gazebo se lanza con `ExecuteProcess` y sin shell**, en dos procesos: el servidor (`-s`), siempre, y la interfaz (`-g`), solo con `gui:=true`. Muchos tutoriales incluyen `ros_gz_sim/launch/gz_sim.launch.py`, que ejecuta `gz sim` a través de `sh -c`. Funciona bien con Ctrl+C, porque la señal llega a todos los procesos de la terminal, pero cuando el launch se cierra solo (un experimento que termina con `Shutdown`, un test de `launch_testing`), la señal llega a `sh` y no a Gazebo: el servidor queda **huérfano** y sigue simulando, y el siguiente launch arranca un segundo mundo junto a él.
- **`robot_state_publisher`** procesa el xacro con `use_gazebo:=true`, que añade los sensores y los sistemas de Gazebo al URDF, y publica `/robot_description` y las TF fijas del robot.
- **`ros_gz_sim create`** lee el URDF del topic `/robot_description` y lo inserta en el mundo en la pose `x`, `y`, `yaw`. Termina en cuanto lo ha creado (`process has finished cleanly`).
- La **TF `odom → base_footprint`** la publica Gazebo (sistema DiffDrive) a través del puente; el resto del árbol, `robot_state_publisher`.
- Todos los nodos llevan `use_sim_time: true`.

### 2.6 Cuándo simular y cuándo no

| Situación | ¿Simulación? | Comentario |
|---|---|---|
| Desarrollar y depurar la lógica de un nodo | ✅ Sí | Pruebas rápidas, repetibles y sin riesgo |
| Tests automáticos y CI (módulo [2.8](2_8_testing.md)) | ✅ Sí | Gazebo funciona sin ventanas (`gui:=false`) |
| Probar casos peligrosos o raros (sensor que falla, obstáculo muy cerca) | ✅ Sí | Se provocan sin romper nada |
| Comparar algoritmos en el mismo escenario (fase 3) | ✅ Sí | Mismo mundo y misma pose de salida |
| Ajustar ganancias de control finas o el rozamiento real | ⚠️ Con cuidado | La física simulada es una aproximación |
| Validar el sistema antes de darlo por bueno | ❌ No basta | Siempre hay que probar en el robot real |

## 3. Ejemplo guiado

El ejemplo añade una **capa de seguridad** entre quien manda las órdenes (tú, un teleoperador o un planificador) y el robot. El nodo `safety_stop`:

- Se suscribe a `/scan` y calcula la distancia mínima en un sector frontal de ±20° (`sector_half_angle` = 0.35 rad).
- Se suscribe a `/cmd_vel_in`, copia cada orden en `/cmd_vel` y **anula la velocidad de avance** (`linear.x > 0`) si hay un obstáculo a menos de `stop_distance` (0.5 m), si aún no ha llegado ningún scan o si el último tiene más de `scan_timeout` (0.5 s). Retroceder y girar se permiten siempre.
- Vuelve a filtrar con cada scan: el sistema DiffDrive de Gazebo mantiene la última orden recibida, así que, si el obstáculo aparece después de la orden, hay que mandar una orden nueva con avance cero.

```mermaid
flowchart LR
    T["teleop_twist_keyboard<br/>o ros2 topic pub"] -->|publica| IN(["/cmd_vel_in"])
    IN --> SS[safety_stop]
    SCAN(["/scan"]) --> SS
    SS -->|"orden filtrada"| OUT(["/cmd_vel"])
    OUT --> BR[ros_gz_bridge]
    BR --> GZ[("Gazebo<br/>DiffDrive")]
    GZ -->|"lidar"| BR
    BR --> SCAN
    class T,SS,BR rosnode
    class IN,SCAN,OUT topic
    class GZ hw
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

### 3.1 Python

Código completo en [`ros2_ws/src/m2_3_gazebo_py`](../../ros2_ws/src/m2_3_gazebo_py/).

```text
m2_3_gazebo_py/
├── package.xml                 ← depend: rclpy, sensor_msgs, geometry_msgs
│                                 exec_depend: launch, launch_ros, curso_robot_gazebo, teleop_twist_keyboard
├── setup.py                    ← entry_point safety_stop + instala launch/
├── setup.cfg
├── resource/m2_3_gazebo_py
├── launch/safety_sim.launch.py ← simulación común + safety_stop
├── m2_3_gazebo_py/
│   ├── __init__.py
│   ├── py.typed
│   └── safety_stop.py
└── test/                       ← linters
```

**La distancia frontal** se calcula en una función pura, sin nada de ROS, para poder probarla con tests unitarios (módulo [2.8](2_8_testing.md)):

```python
def front_min_distance(ranges, angle_min, angle_increment,
                       range_min, range_max, half_angle) -> float:
    best = math.inf
    for i, r in enumerate(ranges):
        # Ángulo del haz i. En laser_link, 0 rad es hacia delante (REP 103).
        angle = angle_min + i * angle_increment
        angle = math.atan2(math.sin(angle), math.cos(angle))   # a [-pi, pi]
        if abs(angle) > half_angle:
            continue
        # ERROR TÍPICO: no filtrar las lecturas inválidas (inf, NaN, fuera de rango).
        if not math.isfinite(r) or r < range_min or r > range_max:
            continue
        best = min(best, r)
    return best
```

**Suscripciones y publicador.** El lidar usa el perfil de QoS de sensores; las órdenes, el perfil por defecto:

```python
# Lidar: best effort, profundidad 5. Un scan perdido se sustituye por el
# siguiente en 0.1 s; reenviarlo solo añadiría retraso (módulo 2.4).
self.scan_sub_ = self.create_subscription(
    LaserScan, '/scan', self.scan_callback, qos_profile_sensor_data)
# Órdenes: reliable, profundidad 10. Una orden perdida sí importa.
self.cmd_sub_ = self.create_subscription(
    TwistStamped, '/cmd_vel_in', self.cmd_callback, 10)
self.cmd_pub_ = self.create_publisher(TwistStamped, '/cmd_vel', 10)
```

**El filtro** copia la orden, anula el avance si no es seguro y avisa como mucho una vez cada 2 s:

```python
def filter_and_publish(self, cmd: TwistStamped) -> None:
    out = TwistStamped()
    out.header = cmd.header
    if out.header.stamp.sec == 0 and out.header.stamp.nanosec == 0:
        out.header.stamp = self.get_clock().now().to_msg()   # reloj de Gazebo
    out.twist = cmd.twist
    reason = self.blocking_reason()
    if reason is not None and out.twist.linear.x > 0.0:
        out.twist.linear.x = 0.0
        self.get_logger().warning(
            f'Avance bloqueado: {reason}', throttle_duration_sec=2.0)
    self.cmd_pub_.publish(out)
    self.forwarded_linear_ = out.twist.linear.x
```

**El launch** reutiliza la simulación común con `IncludeLaunchDescription`, dentro de un `GroupAction`, y le añade el nodo:

```python
# ERROR TÍPICO: IncludeLaunchDescription NO crea un ámbito propio. Los
# launch_arguments que le pasamos (y los argumentos que declara el launch
# incluido) quedan en el contexto de ESTE launch y pisan las LaunchConfiguration
# del mismo nombre que usemos después. GroupAction (scoped=True por defecto)
# encierra la inclusión en su propio ámbito.
sim = GroupAction([
    IncludeLaunchDescription(
        PathJoinSubstitution(
            [FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
        launch_arguments={
            'gui': LaunchConfiguration('gui'),
            'rviz': LaunchConfiguration('rviz'),
            'x': LaunchConfiguration('x'),
            'y': LaunchConfiguration('y'),
            'yaw': LaunchConfiguration('yaw'),
        }.items(),
    ),
])
# ERROR TÍPICO: olvidar use_sim_time (ver sección 2.4).
safety_stop = Node(
    package='m2_3_gazebo_py',
    executable='safety_stop',
    parameters=[{
        'use_sim_time': True,
        'stop_distance': ParameterValue(
            LaunchConfiguration('stop_distance'), value_type=float),
    }],
    output='screen',
)
```

`ParameterValue(..., value_type=float)` convierte el texto del argumento de launch (`'0.5'`) en un `double`. Sin él, `stop_distance:=1` llegaría como entero y el nodo fallaría al leerlo como `float`.

**`package.xml` y `setup.py`.** `curso_robot_gazebo` va como `exec_depend`: solo hace falta al ejecutar el launch, y rosdep trae a través de él Gazebo y `ros_gz_*`. `setup.py` instala el launch con `glob('launch/*.launch.py')`, igual que en el módulo [1.7](../fase1_basico/1_7_parametros_launch.md).

**Compilar y ejecutar:**

```bash
cd ros2_ws
colcon build --symlink-install --packages-up-to m2_3_gazebo_py
source install/setup.bash
ros2 launch m2_3_gazebo_py safety_sim.launch.py            # con la ventana de Gazebo
ros2 launch m2_3_gazebo_py safety_sim.launch.py gui:=false # sin ventanas
```

Espera unos 15 s a que arranque Gazebo y, en otra terminal, manda **una sola orden** de avance a `/cmd_vel_in` (no a `/cmd_vel`):

```bash
ros2 topic pub --once /cmd_vel_in geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.4}}}"
```

El robot sale de x = −3 m hacia la pared interior (x = 1.5 m) y se detiene delante de ella. Salida (resumida):

```text
[INFO] [gazebo-1]: process started with pid [274908]
[INFO] [robot_state_publisher-2]: process started with pid [274909]
[INFO] [create-3]: process started with pid [274911]
[INFO] [parameter_bridge-4]: process started with pid [274912]
[INFO] [safety_stop-5]: process started with pid [274920]
[safety_stop-5] [INFO] [1797717069.401260247] [safety_stop]: safety_stop listo: frenará si hay un obstáculo a menos de 0.50 m en ±20° (/cmd_vel_in -> /cmd_vel)
[parameter_bridge-4] [INFO] [1797717070.025882852] [ros_gz_bridge]: Creating ROS->GZ Bridge: [cmd_vel (geometry_msgs/msg/TwistStamped) -> cmd_vel (gz.msgs.Twist)] (Lazy 0)
[parameter_bridge-4] [INFO] [1797717070.032158579] [ros_gz_bridge]: Creating GZ->ROS Bridge: [scan (gz.msgs.LaserScan) -> scan (sensor_msgs/msg/LaserScan)] (Lazy 0)
...
[create-3] [WARN] [1797717071.263277885] [ros_gz_sim]: World name was not provided. Using [curso_world] as the default world.
[create-3] [INFO] [1797717071.331746143] [ros_gz_sim]: Entity creation successful.
[INFO] [create-3]: process has finished cleanly [pid 274911]
[parameter_bridge-4] [INFO] [1797717092.629636034] [ros_gz_bridge]: Passing message from ROS geometry_msgs/msg/TwistStamped to Gazebo gz.msgs.Twist (showing msg only once per type)
[safety_stop-5] [WARN] [1797717102.460665518] [safety_stop]: Avance bloqueado: obstáculo a 0.46 m
```

Comprueba que se ha parado y que **retroceder sí está permitido**:

```bash
ros2 topic echo --once /odom nav_msgs/msg/Odometry --field twist.twist.linear.x   # 0.0
ros2 topic pub --once /cmd_vel_in geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.4}}}"
#   → [WARN] ... [safety_stop]: Avance bloqueado: obstáculo a 0.36 m
ros2 topic pub --once /cmd_vel_in geometry_msgs/msg/TwistStamped "{twist: {linear: {x: -0.2}}}"
#   → el robot retrocede (en /odom, twist.twist.linear.x ≈ -0.2)
```

En `/odom`, la posición `x` pasó de 0 a 3.907 m (la odometría empieza en 0 donde nace el robot, en x = −3 m del mundo).

Fíjate en que el aviso dice **0.46 m** pero el robot terminó a **0.36 m** de la pared: el lidar publica a 10 Hz y el sistema DiffDrive limita la deceleración a 1 m/s², así que el robot recorre unos centímetros más desde que el filtro decide frenar. En un robot real, `stop_distance` debe incluir ese margen (velocidad × latencia + distancia de frenado).

![Gazebo con curso_robot detenido frente a la pared interior](assets/2_3_gazebo_safety_stop.png)

### 3.2 C++

Código completo en [`ros2_ws/src/m2_3_gazebo_cpp`](../../ros2_ws/src/m2_3_gazebo_cpp/).

```text
m2_3_gazebo_cpp/
├── package.xml                 ← depend: rclcpp, sensor_msgs, geometry_msgs (+ los mismos exec_depend)
├── CMakeLists.txt              ← ejecutable safety_stop + install(DIRECTORY launch)
├── launch/safety_sim.launch.py ← igual que el de Python, con package='m2_3_gazebo_cpp'
└── src/safety_stop.cpp
```

**Suscripciones con lambdas.** `rclcpp::SensorDataQoS()` es el equivalente de `qos_profile_sensor_data`. Los callbacks reciben `const T &`:

```cpp
// Lidar con SensorDataQoS (best effort, profundidad 5).
// Lambdas y no std::bind: el tipo del argumento queda a la vista y los
// errores de compilación son mucho más legibles.
scan_sub_ = this->create_subscription<sensor_msgs::msg::LaserScan>(
  "/scan", rclcpp::SensorDataQoS(),
  [this](const sensor_msgs::msg::LaserScan & msg) {this->scan_callback(msg);});
// Órdenes: QoS por defecto (reliable, 10). Una orden perdida sí importa.
cmd_sub_ = this->create_subscription<geometry_msgs::msg::TwistStamped>(
  "/cmd_vel_in", 10,
  [this](const geometry_msgs::msg::TwistStamped & msg) {this->cmd_callback(msg);});
cmd_pub_ = this->create_publisher<geometry_msgs::msg::TwistStamped>("/cmd_vel", 10);
```

**Aviso limitado en frecuencia.** `RCLCPP_WARN_THROTTLE` necesita el reloj del nodo y el periodo en milisegundos:

```cpp
RCLCPP_WARN_THROTTLE(
  this->get_logger(), *this->get_clock(), 2000, "Avance bloqueado: %s", reason->c_str());
```

**Estado opcional.** «Todavía no ha llegado ningún scan» se representa con `std::optional<rclcpp::Time>` (en Python, `Time | None`).

**`CMakeLists.txt`.** Se enlaza con `target_link_libraries(safety_stop ${rclcpp_TARGETS} ${sensor_msgs_TARGETS} ${geometry_msgs_TARGETS})` (`ament_target_dependencies` está obsoleto en Rolling) y el launch se instala con `install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})`.

**Compilar y ejecutar:**

```bash
colcon build --symlink-install --packages-up-to m2_3_gazebo_cpp
source install/setup.bash
ros2 launch m2_3_gazebo_cpp safety_sim.launch.py gui:=false
ros2 topic pub --once /cmd_vel_in geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.4}}}"   # otra terminal
```

Salida (resumida):

```text
[safety_stop-5] [INFO] [...] [safety_stop]: safety_stop listo: frenará si hay un obstáculo a menos de 0.50 m en ±20° (/cmd_vel_in -> /cmd_vel)
[create-3] [INFO] [...] [ros_gz_sim]: Entity creation successful.
[safety_stop-5] [WARN] [1797717178.887263102] [safety_stop]: Avance bloqueado: obstáculo a 0.48 m
```

El robot se detuvo en `x` = 3.886 m de odometría, a 2 cm de donde lo hizo la versión de Python: la pequeña diferencia se debe a en qué scan concreto cae el cruce del umbral.

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| QoS de sensores | `qos_profile_sensor_data` | `rclcpp::SensorDataQoS()` |
| Callback de suscripción | método `def scan_callback(self, msg: LaserScan)` | lambda `[this](const LaserScan & msg) {...}` |
| «Todavía no hay dato» | `Time \| None` | `std::optional<rclcpp::Time>` |
| Aviso con límite de frecuencia | `get_logger().warning(..., throttle_duration_sec=2.0)` | `RCLCPP_WARN_THROTTLE(logger, *get_clock(), 2000, ...)` |
| Infinito y NaN | `math.inf`, `math.isfinite()` | `std::numeric_limits<float>::infinity()`, `std::isfinite()` |
| Instalar el launch | `data_files` en `setup.py` | `install(DIRECTORY launch ...)` en `CMakeLists.txt` |
| Launch | Mismo archivo; solo cambia `package=` | Mismo archivo; solo cambia `package=` |

## 4. Inspección y depuración

Con `ros2 launch m2_3_gazebo_py safety_sim.launch.py gui:=false` en marcha:

**Dos mundos de topics.** Gazebo tiene los suyos (`gz topic -l`) y ROS 2 los suyos; el puente une solo los del YAML:

```bash
gz topic -l
```

```text
/camera/camera_info
/camera/image_raw
/clock
/cmd_vel
/imu
/joint_states
/odom
/scan
/scan/points
/stats
/tf
/world/curso_world/clock
/world/curso_world/pose/info
/world/curso_world/state
...
```

```bash
ros2 topic list -t
```

```text
/camera/camera_info [sensor_msgs/msg/CameraInfo]
/camera/image_raw [sensor_msgs/msg/Image]
/clock [rosgraph_msgs/msg/Clock]
/cmd_vel [geometry_msgs/msg/TwistStamped]
/cmd_vel_in [geometry_msgs/msg/TwistStamped]
/imu [sensor_msgs/msg/Imu]
/joint_states [sensor_msgs/msg/JointState]
/odom [nav_msgs/msg/Odometry]
/parameter_events [rcl_interfaces/msg/ParameterEvent]
/robot_description [std_msgs/msg/String]
/rosout [rcl_interfaces/msg/Log]
/scan [sensor_msgs/msg/LaserScan]
/tf [tf2_msgs/msg/TFMessage]
/tf_static [tf2_msgs/msg/TFMessage]
```

`/scan/points` existe en Gazebo pero no en ROS: no está en el puente.

**Frecuencia real de los sensores:**

```bash
ros2 topic hz /scan
ros2 topic hz /camera/image_raw
```

```text
average rate: 10.003
	min: 0.087s max: 0.111s std dev: 0.00753s window: 30
average rate: 14.945
	min: 0.060s max: 0.075s std dev: 0.00299s window: 30
```

**QoS de cada extremo.** El puente publica `/scan` como *reliable* y `safety_stop` se suscribe como *best effort*; es una combinación compatible (módulo [2.4](2_4_qos_dds.md)):

```bash
ros2 topic info -v /scan
```

```text
Node name: ros_gz_bridge
Endpoint type: PUBLISHER
QoS profile:
  Reliability: RELIABLE
  History (Depth): KEEP_LAST (10)
  Durability: VOLATILE
  ...
Node name: safety_stop
Endpoint type: SUBSCRIPTION
QoS profile:
  Reliability: BEST_EFFORT
  History (Depth): KEEP_LAST (5)
  Durability: VOLATILE
  ...
```

**Tiempo de simulación.** Los stamps son segundos desde que arrancó Gazebo, y el nodo tiene `use_sim_time` activado:

```bash
ros2 topic echo --once /scan --field header
ros2 param get /safety_stop use_sim_time
```

```text
stamp:
  sec: 55
  nanosec: 200000000
frame_id: laser_link
---
Boolean value is: True
```

**Posición real frente a odometría.** `/odom` es la posición que el robot *cree* tener, integrando el giro de las ruedas. Gazebo conoce la posición verdadera:

```bash
gz model -m curso_robot -p
```

Tras un rato moviéndose y girando, las dos se separan poco a poco (deriva de la odometría). Es normal, y es el problema que resuelven la localización y el SLAM del módulo [3.1](../fase3_avanzado/3_1_slam_localizacion.md). Si se separan mucho al girar en el sitio, revisa la colisión de las ruedas: con un cilindro, el contacto con el suelo patina (módulo [2.2](2_2_urdf_xacro.md)).

**Herramientas gráficas.** RViz con la configuración de la simulación muestra el robot, el láser y la imagen de la cámara; [`rqt_image_view`](https://index.ros.org/p/rqt_image_view/) muestra solo la imagen:

```bash
ros2 launch curso_robot_gazebo sim.launch.py rviz:=true
ros2 run rqt_image_view rqt_image_view /camera/image_raw
```

![RViz con curso_robot, el láser y la cámara en la simulación](assets/2_3_rviz_sim.png)

![rqt_image_view mostrando /camera/image_raw del robot simulado](assets/2_3_rqt_image_view.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `E: Unable to locate package ros-rolling-ros-gz` | El metapaquete `ros_gz` no se publica para Rolling | Declara `ros_gz_sim` y `ros_gz_bridge` en el `package.xml` y usa `rosdep install` |
| `Package 'ros_gz_sim' not found` al lanzar | Falta instalar las dependencias | `rosdep install --from-paths src --ignore-src -r -y` |
| El robot no se mueve con `ros2 topic pub /cmd_vel geometry_msgs/msg/Twist ...` | El puente espera `TwistStamped`; ROS no conecta tipos distintos (`ros2 topic list -t` muestra los dos tipos en `/cmd_vel`) | Publica `geometry_msgs/msg/TwistStamped` |
| `teleop_twist_keyboard` no mueve el robot | Por defecto publica `Twist` | Añade `-p stamped:=true` |
| El robot choca aunque `safety_stop` está en marcha | Las órdenes se publican en `/cmd_vel` y no pasan por el filtro | Publica en `/cmd_vel_in` (o remapea: `-r cmd_vel:=cmd_vel_in`) |
| El robot se para más cerca de lo previsto | Latencia del lidar (10 Hz) más distancia de frenado | Aumenta `stop_distance` o reduce la velocidad |
| `/scan` o `/camera/image_raw` no aparecen en ROS | El topic no está en el YAML del puente, o falta el sistema `gz-sim-sensors-system` en el mundo | `gz topic -l` para ver si Gazebo los publica; después revisa `bridge.yaml` |
| RViz descarta los scans (`Message Filter dropping message`) o TF habla de extrapolación | Algún nodo usa el reloj del sistema y otro el de Gazebo | `use_sim_time: true` en **todos** los nodos (también RViz) |
| Un nodo de tu launch no arranca (o arranca con otro valor) tras incluir otro launch | `IncludeLaunchDescription` no crea ámbito: sus argumentos pisan los tuyos del mismo nombre (`rviz`, `gui`, `x`…) | Envuelve la inclusión en `GroupAction([...])` |
| Aviso de que `<gz_frame_id>` está obsoleto, o `frame_id` raros como `curso_robot::...` | SDF antiguo | Usa `<frame_id>` (SDF 1.12) |
| `MESA-EGL: warning: egl: failed to create dri2 screen` con `gui:=false` | El *render* sin pantalla no encuentra un controlador gráfico acelerado | Es un aviso: los sensores funcionan igual (más despacio sin GPU) |
| Tras un launch que terminó solo, el siguiente muestra `Another world of the same name is running` y el robot se comporta de forma absurda | Quedó un servidor de Gazebo huérfano (lanzado con `shell=True`, como hace `gz_sim.launch.py`) en la misma partición | `pgrep -af gz-sim-main` y termina ese proceso; lanza Gazebo sin shell, como `sim.launch.py` |
| Al pulsar Ctrl+C: `[ERROR] [gazebo-1]: process has died [... exit code -2 ...]` | `launch` informa de que el proceso terminó por SIGINT | Normal; no es un fallo |
| La CPU va al 100 % y `/joint_states` llega a 1000 Hz | Sistema `JointStatePublisher` sin `<update_rate>` | Añade `<update_rate>50</update_rate>` |

## 6. Ejercicios

Las soluciones están en [soluciones/2_3_gazebo.md](soluciones/2_3_gazebo.md).

**Ejercicio 1: el robot en un mundo.** Crea un paquete con un launch que arranque la simulación común con el robot en otra pose (x = −4, y = −3, mirando a 45°) y que añada al mundo, ya en marcha, un obstáculo propio: un bidón rojo (cilindro de 0.25 m de radio y 0.9 m de alto) en (−2.5, −1.5). Comprueba con `/scan` a qué distancia lo ve el robot.

<details><summary>Pista</summary>

El modelo es un archivo SDF con un `<model>` estático. `ros2 run ros_gz_sim create -file <ruta.sdf> -name <nombre> -x ... -y ...` lo inserta en el mundo que está en marcha. En el launch, inclúyelo como un `Node` de `ros_gz_sim` con ejecutable `create`.

</details>

[Ver solución](soluciones/2_3_gazebo.md#ejercicio-1)

**Ejercicio 2: láser y cámara.** Con la simulación en marcha, averigua sin leer el URDF:

1. Cuántas muestras tiene cada scan, su resolución angular en grados y su rango válido.
2. El tamaño, la codificación y el `frame_id` de las imágenes, y la distancia focal de la cámara.
3. A qué frecuencia llega cada sensor.
4. Cómo se ven los dos en RViz y en `rqt_image_view`.

<details><summary>Pista</summary>

`ros2 topic echo --once /scan` es muy largo: usa `--field` para ver solo algunos campos (`--field angle_increment`) o `--no-arr` para ocultar los arrays. La distancia focal está en la matriz `k` de `/camera/camera_info`.

</details>

[Ver solución](soluciones/2_3_gazebo.md#ejercicio-2)

**Ejercicio 3: teleoperación segura.** Conduce el robot con el teclado (`teleop_twist_keyboard`) **a través de** `safety_stop` e intenta chocar con la pared. Comprueba en el grafo que tus órdenes pasan por el filtro.

<details><summary>Pista</summary>

`teleop_twist_keyboard` publica en `cmd_vel` y, por defecto, mensajes `Twist`. Hacen falta un parámetro y un remapeo.

</details>

[Ver solución](soluciones/2_3_gazebo.md#ejercicio-3)

**Ejercicio 4 (reto abierto): deambulador.** Escribe un nodo `wanderer` (Python y C++) que haga que el robot recorra el mundo sin chocar: avanza mientras el frente esté libre y, si encuentra un obstáculo, gira hacia el lado con más espacio. Sus órdenes deben pasar por `safety_stop`. Amplíalo a tu gusto: que no se quede atrapado en las esquinas, que cruce la puerta entre las dos salas, que mida cuánto tiempo pasa en cada sala…

<details><summary>Pista</summary>

Una máquina de dos estados (`FORWARD` y `TURN`) con **histéresis**: empieza a girar si el frente está a menos de 0.9 m y deja de girar cuando está libre con un margen (por ejemplo, a más de 1.17 m). Sin histéresis, el robot oscila entre los dos estados. Publica en `/cmd_vel_in` con un timer a 10 Hz.

</details>

[Ver solución](soluciones/2_3_gazebo.md#ejercicio-4)

## 7. Resumen

- Gazebo simula la física y los sensores del robot; con ROS 2 Rolling se usa **Gazebo Rotary**, distribuido como versión previa en los paquetes *vendor* e instalado con **rosdep** (no existe `ros-rolling-ros-gz`).
- Un mundo **SDF** contiene modelos; los **sistemas** (*plugins*) añaden física, sensores y control; los **sensores** publican en topics de Gazebo.
- **`ros_gz_bridge`** traduce los topics que declares en su YAML, con su tipo y su dirección (`GZ_TO_ROS` o `ROS_TO_GZ`).
- `/clock` + **`use_sim_time: true`** en todos los nodos: todos comparten el reloj de la simulación.
- En el curso, `/cmd_vel` es **`TwistStamped`**; para teleoperar, `teleop_twist_keyboard --ros-args -p stamped:=true`.
- Un launch propio reutiliza la simulación común con **`IncludeLaunchDescription`**, dentro de un **`GroupAction`** para que sus argumentos no pisen los tuyos.
- Un filtro de seguridad debe reaccionar a cada dato del sensor, no solo a cada orden, y reservar margen para la latencia y la frenada.
- `gz topic -l`, `ros2 topic list -t | hz | info -v` y `gz model -p` permiten ver los dos lados del puente.

## 8. Para saber más

- [Instalación de Gazebo con ROS (tabla de versiones)](https://gazebosim.org/docs/latest/ros_installation/)
- [Gazebo en la documentación de ROS 2 Rolling](https://docs.ros.org/en/rolling/Integrations-and-related/Simulators/Gazebo/Gazebo.html)
- [REP 2000: plataformas y versiones de cada distribución](https://reps.openrobotics.org/rep-2000/)
- [Primeros pasos con Gazebo](https://gazebosim.org/docs/latest/getstarted/)
- [Mundos SDF](https://gazebosim.org/docs/latest/sdf_worlds/)
- [Sensores en Gazebo](https://gazebosim.org/docs/latest/sensors/)
- [Usar ROS 2 con Gazebo: `ros_gz_bridge`](https://gazebosim.org/docs/latest/ros2_integration/)
- [Lanzar Gazebo desde ROS 2](https://gazebosim.org/docs/latest/ros2_launch_gazebo/)
- [Insertar un modelo desde ROS 2](https://gazebosim.org/docs/latest/ros2_spawn_model/)
- [Especificación SDF](http://sdformat.org/spec)
- [Paquete `ros_gz_bridge`](https://index.ros.org/p/ros_gz_bridge/) y [paquete `ros_gz_sim`](https://index.ros.org/p/ros_gz_sim/)
- [Launch para proyectos grandes (incluir launch files)](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-ROS2-Launch-For-Large-Projects.html)
- [Paquete `teleop_twist_keyboard`](https://index.ros.org/p/teleop_twist_keyboard/)

[⬅ Anterior](2_2_urdf_xacro.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_4_qos_dds.md)
