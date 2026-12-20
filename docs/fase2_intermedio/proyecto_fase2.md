# P2 Proyecto: robot diferencial simulado

[⬅ Anterior](2_8_testing.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](../fase3_avanzado/README.md)

En este proyecto integras **todo lo de la fase 2** en un robot propio completo: un robot diferencial descrito en URDF/xacro, simulado en Gazebo con láser, cámara e IMU, que se teleopera con el teclado a través de un **filtro anticolisión** gestionado (lifecycle), que sigue el obstáculo más cercano en el frame `odom` con TF2 y que tiene tests unitarios y de integración. Es también **el robot y el escenario de la fase 3**: SLAM, Nav2 y EasyNav trabajarán sobre él. Primero intenta construirlo tú siguiendo los hitos del [apartado 3](#3-ejemplo-guiado). La solución de referencia, en Python y en C++, está en `ros2_ws/src/soluciones/`.

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Requisitos](#21-requisitos)
  - [2.2 Arquitectura](#22-arquitectura)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.0 Hitos de desarrollo](#30-hitos-de-desarrollo)
  - [3.1 Paquetes comunes: descripción y simulación](#31-paquetes-comunes-descripción-y-simulación)
  - [3.2 Python](#32-python)
  - [3.3 C++](#33-c)
  - [3.4 Comparativa Python vs C++](#34-comparativa-python-vs-c)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

- Describir un robot diferencial con xacro (links, joints, inercias y sensores) y reutilizar la misma descripción en RViz y en Gazebo.
- Conectar una simulación de Gazebo con ROS 2 mediante `ros_gz_bridge` y trabajar con tiempo simulado (`use_sim_time`).
- Implementar un nodo gestionado (lifecycle) que solo actúa sobre el robot cuando está activo y que libera sus recursos al limpiarse.
- Transformar medidas de un sensor a otro frame con TF2, usando la transformación del instante de la medida, y elegir el executor adecuado para poder esperarla.
- Verificar el sistema con tests unitarios y de integración (`launch_testing`) aislados, que pasen también cuando `colcon test` ejecuta varios paquetes a la vez.

## 1. El problema

Un equipo quiere desarrollar la navegación de un robot móvil que todavía no tiene, o que no puede arriesgar en cada prueba. Necesita un **gemelo simulado** fiel: con la geometría real, con sus sensores publicando en los mismos topics y frames que el robot real, que se pueda conducir a mano sin chocar mientras se prueba, y cuyos componentes se puedan verificar automáticamente cada vez que alguien cambia el código. Si cada pieza se improvisa por separado, la geometría está repetida (y es distinta) en RViz y en el simulador, los datos del láser no se pueden situar en el mundo, un despiste al teclado estrella el robot y nadie sabe si un cambio rompió algo.

```mermaid
flowchart LR
    OP[operador<br/>teleop] -->|velocidad sin filtrar| SIM[simulador]
    SIM -.- X1[Geometría copiada a mano<br/>en RViz y en el simulador]
    SIM -.- X2[El láser mide en su frame:<br/>¿dónde está el obstáculo?]
    OP -.- X3[Un despiste y el robot<br/>choca contra la pared]
    SIM -.- X4[Sin tests: cada cambio<br/>se prueba a mano]
    class OP tool
    class SIM rosnode
    class X1,X2,X3,X4 bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

Cada problema se resuelve con una pieza de la fase 2:

| Necesidad | Pieza | Módulo |
|---|---|---|
| Una sola descripción del robot para RViz y Gazebo | Paquete [`curso_robot_description`](../../ros2_ws/src/curso_robot_description/) (xacro con el argumento `use_gazebo`) y `robot_state_publisher` | [2.2](2_2_urdf_xacro.md) |
| Simular el robot y sus sensores | Paquete [`curso_robot_gazebo`](../../ros2_ws/src/curso_robot_gazebo/): mundo, plugins de Gazebo y `ros_gz_bridge` | [2.3](2_3_gazebo.md) |
| Recibir bien los datos del láser | Suscripción con el perfil de QoS de sensores (`best effort`) | [2.4](2_4_qos_dds.md) |
| No chocar al teleoperar | Nodo gestionado `collision_guard` entre el teleop y el robot | [2.6](2_6_lifecycle.md) |
| Situar el obstáculo en el mundo | Nodo `obstacle_tracker`: TF2 `laser_link → odom` en el instante del scan | [2.1](2_1_tf2.md) |
| Esperar la TF sin bloquear el nodo | Executor multihilo en Python; hilo propio del listener en C++ | [2.5](2_5_executors.md) |
| Saber si algo se ha roto | Tests unitarios de la lógica y test de integración aislado | [2.8](2_8_testing.md) |

La lógica de decisión de `collision_guard` (cuánto frenar según la distancia) está en un módulo **sin dependencias de ROS**, `guard_logic`. Así se puede probar con un test unitario rápido, sin lanzar nodos. El nodo solo se encarga de la parte ROS: suscribirse, publicar y gestionar su ciclo de vida.

### 2.1 Requisitos

Tu sistema debe cumplir:

- **R1. Descripción.** Un xacro describe un robot diferencial con los frames `base_footprint`, `base_link`, dos ruedas motrices, dos ruedas locas, `laser_link`, `camera_link`, `camera_optical_link` e `imu_link`. Pasa `check_urdf` y se ve en RViz.
- **R2. Simulación.** Un launch arranca Gazebo con el mundo del curso, crea el robot y hace de puente para `/clock`, `/cmd_vel` (`TwistStamped`), `/odom`, `/tf`, `/joint_states`, `/scan`, `/imu` y la cámara. Todos los nodos usan `use_sim_time`.
- **R3. Filtro anticolisión.** Un nodo gestionado `collision_guard` recibe órdenes en `cmd_vel_in` y publica en `cmd_vel` a 20 Hz:
  - Hacia delante, frena de forma proporcional si el obstáculo más cercano del sector frontal (±30°) está a menos de `slow_distance` (1.0 m) y se para por debajo de `stop_distance` (0.45 m).
  - La marcha atrás y los giros en el sitio se permiten siempre, para poder salir.
  - **Hombre muerto:** si no llegan órdenes durante `cmd_timeout` (0.5 s), publica velocidad cero.
  - Solo publica cuando está activo; al desactivarse, detiene el robot.
- **R4. Seguimiento.** Un nodo `obstacle_tracker` publica el obstáculo más cercano en `odom` (`nearest_obstacle`, `PointStamped`) y un marcador para RViz (`nearest_obstacle_marker`), usando la TF del instante del scan.
- **R5. Arranque y visualización.** Un launch arranca la simulación, los dos nodos y RViz con el modelo, las TF, el láser, la odometría, la cámara y el marcador.
- **R6. Tests.** La lógica del filtro tiene tests unitarios y el nodo tiene un test de integración que comprueba que avanza, frena, se para y aplica el hombre muerto.
- **R7. Paridad.** Mismo comportamiento y mismos nombres en Python y en C++.

### 2.2 Arquitectura

```mermaid
flowchart LR
    subgraph GZ["Gazebo (curso_world)"]
        DD[plugin DiffDrive]
        SEN[sensores:<br/>láser, cámara, IMU]
        JSP[plugin JointStatePublisher]
    end
    BR[ros_gz_bridge]
    GZ <--> BR
    BR -->|publica| SCAN(["/scan"])
    BR -->|publica| ODOM(["/odom"])
    BR -->|publica| TFT(["/tf<br/>odom → base_footprint"])
    BR -->|publica| JS(["/joint_states"])
    BR -->|publica| CAM(["/camera/image_raw<br/>/imu"])
    JS --> RSP[robot_state_publisher]
    URDF[("xacro<br/>use_gazebo:=true")] -.-> RSP
    RSP -->|publica| TFT
    TELE[teleop_twist_keyboard] -->|publica| IN(["/cmd_vel_in"])
    IN --> CG[collision_guard<br/>lifecycle]
    SCAN --> CG
    CG -->|publica| CMD(["/cmd_vel"])
    CMD --> BR
    SCAN --> OT[obstacle_tracker]
    TFT --> OT
    OT -->|publica| NO(["/nearest_obstacle<br/>/nearest_obstacle_marker"])
    Y[("p2.yaml")] -.-> CG
    Y -.-> OT
    NO --> RV[RViz]
    SCAN --> RV
    CAM --> RV
    class BR,RSP,CG,OT rosnode
    class SCAN,ODOM,TFT,JS,CAM,IN,CMD,NO topic
    class DD,SEN,JSP hw
    class Y,URDF param
    class TELE,RV tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#4e342e,color:#ffffff
```

Árbol de TF del robot. Gazebo publica `odom → base_footprint` (odometría) y `robot_state_publisher` publica el resto a partir del URDF y de `/joint_states`:

```mermaid
graph TD
    O[odom] -->|plugin DiffDrive| BF[base_footprint]
    BF -->|fijo| BL[base_link]
    BL -->|continuo| LW[left_wheel_link]
    BL -->|continuo| RW[right_wheel_link]
    BL -->|fijo| FC[front_caster_link]
    BL -->|fijo| RC[rear_caster_link]
    BL -->|fijo| LS[laser_link]
    BL -->|fijo| CL[camera_link]
    CL -->|fijo| CO[camera_optical_link]
    BL -->|fijo| IM[imu_link]
    class O,BF,BL,LW,RW,FC,RC,LS,CL,CO,IM frame
    classDef frame fill:#f9a825,stroke:#f57f17,color:#000000
```

Ciclo de vida de `collision_guard`. Solo en `active` publica en `cmd_vel`; los parámetros se leen en `configure`:

```mermaid
stateDiagram-v2
    [*] --> unconfigured
    unconfigured --> inactive: configure<br/>lee parámetros, crea publicador<br/>y suscripciones
    inactive --> active: activate<br/>activa el publicador, arranca el timer
    active --> inactive: deactivate<br/>publica velocidad 0, para el timer
    inactive --> unconfigured: cleanup<br/>destruye publicador y suscripciones
    unconfigured --> finalized: shutdown
    inactive --> finalized: shutdown
    active --> finalized: shutdown
    finalized --> [*]
```

Un ciclo del timer de `collision_guard` (cada 50 ms), mensaje a mensaje:

```mermaid
sequenceDiagram
    participant T as teleop
    participant CG as collision_guard
    participant B as ros_gz_bridge
    participant G as Gazebo
    G->>B: scan (10 Hz)
    B->>CG: /scan → distancia frontal mínima
    T->>CG: /cmd_vel_in (v = 0.5)
    Note over CG: timer 20 Hz:<br/>¿orden reciente? (hombre muerto)<br/>limit_command(v, w, distancia)
    CG->>B: /cmd_vel (v limitada)
    B->>G: gz.msgs.Twist → plugin DiffDrive
```

## 3. Ejemplo guiado

### 3.0 Hitos de desarrollo

Si construyes el proyecto por tu cuenta, avanza por hitos y comprueba cada uno antes de seguir:

1. **Descripción.** Escribe el xacro del robot, compruébalo con `check_urdf` y míralo en RViz moviendo las ruedas con `joint_state_publisher_gui`. → [2.2](2_2_urdf_xacro.md)
2. **Simulación.** Crea el mundo, añade los plugins y sensores de Gazebo (solo con `use_gazebo:=true`) y el puente. Conduce el robot con `ros2 topic pub /cmd_vel`. → [2.3](2_3_gazebo.md)
3. **QoS.** Comprueba con `ros2 topic info -v /scan` que tu suscripción es compatible con el publicador. → [2.4](2_4_qos_dds.md)
4. **Lógica del filtro.** Escribe `guard_logic` sin ROS y sus tests unitarios. → [2.8](2_8_testing.md)
5. **`collision_guard`.** Envuelve la lógica en un nodo gestionado y prueba las transiciones con `ros2 lifecycle set`. → [2.6](2_6_lifecycle.md)
6. **`obstacle_tracker`.** Transforma el punto más cercano a `odom` con TF2. → [2.1](2_1_tf2.md), [2.5](2_5_executors.md)
7. **Launch, RViz y test de integración.** Un comando lo arranca todo; un `launch_testing` comprueba el filtro. → [2.8](2_8_testing.md)

> **Pista técnica clave.** El robot y su simulación son **paquetes comunes** que comparten todas las versiones del proyecto (y la fase 3): `curso_robot_description` y `curso_robot_gazebo`. Las soluciones `p2_diff_robot_py` y `p2_diff_robot_cpp` solo añaden los nodos del proyecto y su launch, que **incluye** el de la simulación.

### 3.1 Paquetes comunes: descripción y simulación

[`curso_robot_description`](../../ros2_ws/src/curso_robot_description/) (paquete `ament_cmake` solo de datos) contiene el xacro y un launch para verlo:

```text
curso_robot_description/
├── urdf/
│   ├── curso_robot.urdf.xacro   ← robot completo; argumento use_gazebo
│   ├── common.xacro             ← materiales y macros de inercia
│   ├── wheels.xacro             ← macros drive_wheel y caster
│   ├── sensors.xacro            ← láser, cámara e IMU (y sus <sensor> de Gazebo)
│   └── gazebo.xacro             ← plugins DiffDrive y JointStatePublisher
├── launch/display.launch.py     ← robot_state_publisher + joint_state_publisher(_gui) + RViz
├── rviz/display.rviz
└── test/test_xacro.py           ← procesa el xacro y pasa check_urdf
```

El argumento `use_gazebo` (por defecto `false`) añade los plugins y los sensores de Gazebo solo cuando hacen falta, así que la misma descripción sirve para RViz y para la simulación:

```xml
<xacro:arg name="use_gazebo" default="false"/>
...
<xacro:if value="$(arg use_gazebo)">
  <xacro:include filename="gazebo.xacro"/>
</xacro:if>
```

[`curso_robot_gazebo`](../../ros2_ws/src/curso_robot_gazebo/) contiene el mundo (una sala de 10 × 8 m con un muro interior con puerta y cuatro obstáculos), la configuración del puente y el launch de simulación:

```bash
ros2 launch curso_robot_description display.launch.py          # solo RViz
ros2 launch curso_robot_gazebo sim.launch.py rviz:=true        # Gazebo + puente + RViz
```

El puente se configura con un YAML. El sentido de cada topic se indica explícitamente:

```yaml
- ros_topic_name: cmd_vel
  gz_topic_name: cmd_vel
  ros_type_name: geometry_msgs/msg/TwistStamped
  gz_type_name: gz.msgs.Twist
  direction: ROS_TO_GZ
- ros_topic_name: scan
  gz_topic_name: scan
  ros_type_name: sensor_msgs/msg/LaserScan
  gz_type_name: gz.msgs.LaserScan
  direction: GZ_TO_ROS
```

Los detalles de los dos paquetes se explican en los módulos [2.2](2_2_urdf_xacro.md) y [2.3](2_3_gazebo.md).

### 3.2 Python

Solución de referencia: [`ros2_ws/src/soluciones/p2_diff_robot_py`](../../ros2_ws/src/soluciones/p2_diff_robot_py/).

```text
p2_diff_robot_py/
├── package.xml
├── setup.py                       ← entry_points + instalación de launch/, config/ y rviz/
├── config/p2.yaml                 ← parámetros de los dos nodos
├── launch/p2.launch.py            ← incluye sim.launch.py + collision_guard + obstacle_tracker + RViz
├── rviz/p2.rviz
├── p2_diff_robot_py/
│   ├── guard_logic.py             ← lógica pura, sin ROS
│   ├── collision_guard.py         ← nodo gestionado
│   └── obstacle_tracker.py        ← TF2
└── test/
    ├── test_guard_logic.py        ← pytest de la lógica
    └── test_guard_launch.py       ← launch_testing del nodo
```

**`guard_logic.py`**: la regla del filtro, una función pura fácil de probar:

```python
def limit_command(linear, angular, front_distance, limits):
    linear = max(-limits.max_linear, min(limits.max_linear, linear))     # saturar
    angular = max(-limits.max_angular, min(limits.max_angular, angular))
    if linear > 0.0:                                 # solo se limita el avance
        if front_distance <= limits.stop_distance:
            linear = 0.0
        elif front_distance < limits.slow_distance:  # rampa lineal entre stop y slow
            scale = ((front_distance - limits.stop_distance)
                     / (limits.slow_distance - limits.stop_distance))
            linear *= scale
    return linear, angular
```

**`collision_guard.py`**: hereda de `rclpy.lifecycle.LifecycleNode`. Cada transición crea o destruye lo que le corresponde:

```python
def on_configure(self, state):
    ...                                              # lee los parámetros
    if self.limits_.slow_distance <= self.limits_.stop_distance:
        return TransitionCallbackReturn.FAILURE      # configuración inválida
    self.publisher_ = self.create_lifecycle_publisher(TwistStamped, 'cmd_vel', 10)
    self.scan_sub_ = self.create_subscription(
        LaserScan, 'scan', self.on_scan, qos_profile_sensor_data)   # QoS de sensores
    self.cmd_sub_ = self.create_subscription(TwistStamped, 'cmd_vel_in', self.on_cmd, 10)
    return TransitionCallbackReturn.SUCCESS

def on_activate(self, state):
    super().on_activate(state)                       # activa los LifecyclePublisher
    self.timer_ = self.create_timer(1.0 / self.rate_hz_, self.on_timer)
    return TransitionCallbackReturn.SUCCESS
```

El timer aplica el hombre muerto y la lógica:

```python
def on_timer(self):
    age = (self.get_clock().now() - self.last_cmd_time_).nanoseconds * 1e-9
    if self.last_cmd_ is None or age > self.cmd_timeout_:
        self.publish_stop()                          # hombre muerto
        return
    v, w = limit_command(self.last_cmd_.twist.linear.x, self.last_cmd_.twist.angular.z,
                         self.front_distance_, self.limits_)
    self.publish(v, w)
```

**`obstacle_tracker.py`**: transforma el punto más cercano a `odom` con la TF **del instante del scan**, esperando como mucho `tf_timeout`:

```python
self.tf_buffer_ = Buffer()
self.tf_listener_ = TransformListener(self.tf_buffer_, self)
...
world = self.tf_buffer_.transform(local, self.target_frame_,
                                  timeout=Duration(seconds=self.tf_timeout_))
```

Esa espera solo funciona si otro hilo puede recibir `/tf` mientras tanto. Por eso `main()` usa un executor multihilo:

```python
executor = MultiThreadedExecutor()
executor.add_node(node)
executor.spin()
```

Con `rclpy.spin(node)`, que tiene un solo hilo, la espera **siempre** agota el timeout: el mismo hilo que espera es el que debería recibir la TF. En las pruebas, así fallaban 239 de cada 240 transformaciones; con el executor multihilo, solo la primera.

**`p2.launch.py`**: incluye el launch de la simulación y declara `collision_guard` como `LifecycleNode`. Con `autostart` el propio launch lo configura y lo activa:

```python
sim = IncludeLaunchDescription(
    PathJoinSubstitution([FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
    launch_arguments=[('gui', LaunchConfiguration('gui')),
                      ('rviz', TextSubstitution(text='false'))])
guard = LifecycleNode(
    package='p2_diff_robot_py', executable='collision_guard',
    name='collision_guard', namespace='',
    parameters=[params], autostart=LaunchConfiguration('autostart'), output='screen')
```

Compilar y ejecutar:

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to p2_diff_robot_py
source install/setup.bash
ros2 launch p2_diff_robot_py p2.launch.py
# En otra terminal: teleoperación a través del filtro
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args \
  -p stamped:=true -r cmd_vel:=cmd_vel_in
```

Salida esperada (extracto; se avanzó con la tecla `i` hacia el muro interior):

```text
[robot_state_publisher-2] [INFO] [robot_state_publisher]: Robot initialized
[obstacle_tracker-6] [INFO] [obstacle_tracker]: Siguiendo el obstáculo más cercano en odom
[collision_guard-5] [INFO] [collision_guard]: Configurado: parada a 0.45 m, frenado desde 1.00 m, sector ±30°
[collision_guard-5] [INFO] [collision_guard]: Activo: filtrando /cmd_vel_in -> /cmd_vel
[parameter_bridge-4] [INFO] [ros_gz_bridge]: Creating ROS->GZ Bridge: [cmd_vel (geometry_msgs/msg/TwistStamped) -> cmd_vel (gz.msgs.Twist)] (Lazy 0)
[parameter_bridge-4] [INFO] [ros_gz_bridge]: Creating GZ->ROS Bridge: [scan (gz.msgs.LaserScan) -> scan (sensor_msgs/msg/LaserScan)] (Lazy 0)
...
[create-3] [WARN] [ros_gz_sim]: World name was not provided. Using [curso_world] as the default world.
[create-3] [INFO] [ros_gz_sim]: Entity creation successful.
[obstacle_tracker-6] [INFO] [obstacle_tracker]: Obstáculo a 1.70 m (+86°) -> odom (0.25, 1.69); aproximaciones con la TF más reciente: 1
...
[obstacle_tracker-6] [INFO] [obstacle_tracker]: Obstáculo a 1.65 m (+2°) -> odom (4.42, 0.04); aproximaciones con la TF más reciente: 1
[collision_guard-5] [WARN] [collision_guard]: Obstáculo a 0.99 m: velocidad limitada a 0.49 m/s
```

El robot se detiene con el láser a unos 0.45 m del muro (en la prueba, en `odom` x = 3.85; la cara del muro está en x = 4.43). El aviso `World name was not provided` es normal: `create` toma el único mundo que hay. Si ves avisos de MESA/EGL al arrancar Gazebo sin interfaz, son del renderizado por software y no afectan.

![Gazebo con el robot del curso frente al muro interior](assets/p2_gazebo.png)

![RViz con el robot detenido frente al muro, el láser, la estela de odometría y el marcador del obstáculo más cercano](assets/p2_rviz.png)

En RViz, la esfera roja es `nearest_obstacle_marker` y las flechas son la estela de `/odom`. La vista sigue al robot (`Target Frame: base_footprint`). El panel de la cámara solo ve el muro, que está a 0.45 m.

### 3.3 C++

Solución de referencia: [`ros2_ws/src/soluciones/p2_diff_robot_cpp`](../../ros2_ws/src/soluciones/p2_diff_robot_cpp/). Tiene los mismos nodos, los mismos topics, los mismos parámetros, el mismo YAML y el mismo launch (con `package='p2_diff_robot_cpp'`).

```text
p2_diff_robot_cpp/
├── package.xml
├── CMakeLists.txt                ← biblioteca guard_logic + dos ejecutables + tests
├── include/p2_diff_robot_cpp/guard_logic.hpp
├── src/
│   ├── guard_logic.cpp
│   ├── collision_guard.cpp
│   └── obstacle_tracker.cpp
├── config/p2.yaml  launch/p2.launch.py  rviz/p2.rviz
└── test/
    ├── test_guard_logic.cpp       ← gtest de la lógica
    └── test_guard_launch.py       ← launch_testing del nodo
```

**`collision_guard.cpp`**: hereda de `rclcpp_lifecycle::LifecycleNode`. En un nodo gestionado, `create_publisher` devuelve un `LifecyclePublisher`, que descarta lo publicado mientras el nodo no está activo:

```cpp
CallbackReturn on_configure(const rclcpp_lifecycle::State &) override
{
  ...
  publisher_ = create_publisher<TwistStamped>("cmd_vel", 10);
  scan_sub_ = create_subscription<LaserScan>(
    "scan", rclcpp::SensorDataQoS(),
    [this](const LaserScan & msg) {
      front_distance_ = min_range_in_sector(
        msg.ranges, msg.angle_min, msg.angle_increment, msg.range_min, msg.range_max,
        limits_.sector_half_angle);
    });
  ...
  return CallbackReturn::SUCCESS;
}

CallbackReturn on_activate(const rclcpp_lifecycle::State & state) override
{
  LifecycleNode::on_activate(state);   // activa los LifecyclePublisher
  timer_ = create_timer(               // reloj del nodo: simulado con use_sim_time
    std::chrono::duration<double>(1.0 / rate_hz_), [this]() {on_timer();});
  return CallbackReturn::SUCCESS;
}
```

`main()` hace girar la **interfaz base** del nodo, porque `LifecycleNode` no hereda de `rclcpp::Node`. Antes registra la transición `shutdown` como *pre-shutdown callback*, para que con Ctrl+C el nodo llegue a `finalized` mientras el contexto todavía es válido:

```cpp
auto node = std::make_shared<CollisionGuard>();
std::weak_ptr<CollisionGuard> weak_node = node;
rclcpp::contexts::get_global_default_context()->add_pre_shutdown_callback(
  [weak_node]() {
    if (auto n = weak_node.lock()) {
      n->shutdown();
    }
  });
rclcpp::spin(node->get_node_base_interface());
rclcpp::shutdown();
```

Sin ese callback, en Rolling el destructor avisa `LifecycleNode is not shut down: Node still in state(3) in destructor`. Llamar a `node->shutdown()` después de `spin` no sirve: el contexto ya se ha cerrado y la transición falla con `publisher's context is invalid`.

**`obstacle_tracker.cpp`**: en C++, `TransformListener` crea por defecto **su propio hilo** para recibir `/tf`, así que la espera funciona con el executor normal:

```cpp
tf_buffer_ = std::make_unique<tf2_ros::Buffer>(get_clock());
tf_listener_ = std::make_shared<tf2_ros::TransformListener>(*tf_buffer_);
...
world = tf_buffer_->transform(local, target_frame_, tf_timeout_);
```

**`CMakeLists.txt`**: la lógica es una biblioteca, que enlazan tanto el nodo como el gtest:

```cmake
add_library(guard_logic src/guard_logic.cpp)
add_executable(collision_guard src/collision_guard.cpp)
target_link_libraries(collision_guard guard_logic
  rclcpp::rclcpp rclcpp_lifecycle::rclcpp_lifecycle
  ${geometry_msgs_TARGETS} ${sensor_msgs_TARGETS})
...
ament_add_gtest(test_guard_logic test/test_guard_logic.cpp)
target_link_libraries(test_guard_logic guard_logic)
add_launch_test(test/test_guard_launch.py TIMEOUT 60)
```

Compilar y ejecutar:

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to p2_diff_robot_cpp
source install/setup.bash
ros2 launch p2_diff_robot_cpp p2.launch.py
```

La salida es la misma que en Python (mismos mensajes de log). El robot se detiene en el mismo punto.

### 3.4 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Clase base del nodo gestionado | `rclpy.lifecycle.LifecycleNode` | `rclcpp_lifecycle::LifecycleNode` |
| Publicador gestionado | `create_lifecycle_publisher(...)` | `create_publisher<T>(...)` (devuelve un `LifecyclePublisher`) |
| Activar los publicadores | `super().on_activate(state)` | `LifecycleNode::on_activate(state)` |
| Resultado de una transición | `TransitionCallbackReturn.SUCCESS` / `FAILURE` | `CallbackReturn::SUCCESS` / `FAILURE` |
| Liberar recursos en `cleanup` | `destroy_lifecycle_publisher`, `destroy_subscription`, `destroy_timer` | `reset()` de los `shared_ptr` |
| Hacer girar el nodo | `rclpy.spin(node)` | `rclcpp::spin(node->get_node_base_interface())` |
| Cierre con Ctrl+C | `destroy_node()`, sin avisos | Transición `shutdown` en un *pre-shutdown callback* del contexto |
| QoS de sensores | `qos_profile_sensor_data` | `rclcpp::SensorDataQoS()` |
| Esperar una TF | `MultiThreadedExecutor` en `main()` | Hilo propio del `TransformListener` (por defecto) |
| Lógica sin ROS | Módulo `guard_logic.py` | Biblioteca `guard_logic` (`add_library`) |
| Test unitario | `pytest` | `gtest` (`ament_add_gtest`) |

## 4. Inspección y depuración

Con el sistema en marcha (`ros2 launch p2_diff_robot_py p2.launch.py`):

```bash
ros2 node list
ros2 lifecycle nodes
ros2 lifecycle get /collision_guard
ros2 lifecycle list /collision_guard
```

```text
/collision_guard
/launch_ros_305443
/obstacle_tracker
/robot_state_publisher
/ros_gz_bridge
---
/collision_guard
---
active [3]
---
- deactivate [4]
	Start: active
	Goal: deactivating
- shutdown [7]
	Start: active
	Goal: shuttingdown
```

Las suscripciones al láser usan el perfil de sensores (`BEST_EFFORT`), compatible con el publicador `RELIABLE` del puente (módulo [2.4](2_4_qos_dds.md)):

```bash
ros2 topic info -v /scan
```

```text
Node name: ros_gz_bridge
Endpoint type: PUBLISHER
QoS profile:
  Reliability: RELIABLE
  History (Depth): KEEP_LAST (10)
...
Node name: obstacle_tracker
Endpoint type: SUBSCRIPTION
QoS profile:
  Reliability: BEST_EFFORT
  History (Depth): KEEP_LAST (5)
```

Con el robot detenido frente al muro, `collision_guard` publica ceros con el reloj simulado y `obstacle_tracker` sitúa el muro en `odom`:

```bash
ros2 topic echo /cmd_vel --once
ros2 topic echo /nearest_obstacle --once
```

```text
header:
  stamp:
    sec: 60
    nanosec: 700000000
  frame_id: base_footprint
twist:
  linear:
    x: 0.0
...
---
header:
  stamp:
    sec: 61
    nanosec: 900000000
  frame_id: odom
point:
  x: 4.410034262740801
  y: 0.03507889865641257
  z: 0.185
```

El sello de tiempo (`sec: 60`) es tiempo **simulado**: cuenta desde que arrancó Gazebo. Desactivar el filtro detiene el robot y lo deja en `inactive`:

```bash
ros2 lifecycle set /collision_guard deactivate
ros2 lifecycle get /collision_guard
```

```text
Transitioning successful
inactive [2]
```

Para ver el árbol de TF completo, usa `ros2 run tf2_tools view_frames` (módulo [2.1](2_1_tf2.md)).

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| El robot apenas se mueve o va a tirones con el teleop | El teleop publica directamente en `/cmd_vel` (falta el remapeo) y compite con `collision_guard`, que publica ceros a 20 Hz | `-r cmd_vel:=cmd_vel_in`; comprueba que `/cmd_vel` tiene **un** publicador |
| El robot no se mueve y `collision_guard` no recibe nada | El teleop publica `Twist` y el filtro espera `TwistStamped` | `-p stamped:=true` en `teleop_twist_keyboard` |
| `collision_guard` no publica | Lanzado con `autostart:=false`: sigue en `unconfigured` | `ros2 lifecycle set /collision_guard configure` y después `activate` |
| Cambio `stop_distance` con `ros2 param set` y no tiene efecto | Los parámetros se leen en `on_configure` | `deactivate` → `cleanup` → `configure` → `activate` (ejercicio 1) |
| El nodo no recibe `/scan` con un láser real | Suscripción `RELIABLE` frente a un driver que publica `BEST_EFFORT` | Usa el perfil de sensores (`qos_profile_sensor_data` / `SensorDataQoS`) |
| No hay `/scan` ni `/imu` en la simulación | El xacro se procesó sin `use_gazebo:=true` y el robot se creó sin sensores | Revisa el `Command(['xacro ', ..., ' use_gazebo:=true'])` del launch |
| `obstacle_tracker` (Python) cae siempre a la TF más reciente o da `ExtrapolationException` | `rclpy.spin` tiene un solo hilo: mientras espera la TF nadie la recibe | `MultiThreadedExecutor` |
| Avisos de TF «extrapolation into the future» o sellos de 1970 | Un nodo no usa `use_sim_time` y mezcla tiempo real con el simulado | `use_sim_time: true` en todos los nodos (YAML y RViz) |
| Al cerrar con Ctrl+C (C++): `LifecycleNode is not shut down: Node still in state(3) in destructor` | El nodo gestionado no llegó a `finalized` | Transición `shutdown` en `add_pre_shutdown_callback` (no después de `spin`) |
| Los tests de integración pasan uno a uno y fallan con `colcon test` | `colcon test` ejecuta paquetes en paralelo y los tests comparten dominio y topics | `EnableRmwIsolation()` en el test (o `RUNNER run_test_isolated.py`) |

## 6. Ejercicios

Las soluciones están en [soluciones/proyecto_fase2.md](soluciones/proyecto_fase2.md).

**Ejercicio 1: reconfigurar un nodo gestionado.** Con el sistema en marcha, haz que el robot se detenga a 0.8 m de los obstáculos en lugar de 0.45 m. Prueba primero con `ros2 param set` y comprueba dónde se para. ¿Por qué no basta? ¿Qué secuencia de transiciones lo resuelve sin reiniciar el launch?

<details><summary>Pista</summary>

Mira en qué callback lee `collision_guard` sus parámetros. `ros2 lifecycle list /collision_guard` muestra las transiciones posibles desde el estado actual. Para medir dónde se para, `ros2 topic echo /odom --once --field pose.pose.position.x`.

</details>

[Ver solución](soluciones/proyecto_fase2.md#ejercicio-1)

**Ejercicio 2: el remapeo olvidado.** Lanza el teleop **sin** `-r cmd_vel:=cmd_vel_in` (o publica a mano en `/cmd_vel`). ¿Frena el robot ante el muro? ¿Se mueve siquiera con normalidad? Diagnostícalo solo con la CLI de `ros2`.

<details><summary>Pista</summary>

`ros2 topic info /cmd_vel` y `ros2 topic info /cmd_vel_in`. ¿Qué publica `collision_guard` cuando no recibe órdenes?

</details>

[Ver solución](soluciones/proyecto_fase2.md#ejercicio-2)

**Ejercicio 3: test del hombre muerto.** Añade al test de integración (`test/test_guard_launch.py`) un caso que compruebe que, si dejan de llegar órdenes, `collision_guard` publica velocidad cero pasado `cmd_timeout`.

<details><summary>Pista</summary>

Reutiliza `drive_towards(math.inf)` para que el robot avance, deja de publicar y procesa mensajes con `rclpy.spin_once` durante algo más que `cmd_timeout` (0.5 s). Comprueba el último mensaje recibido.

</details>

[Ver solución](soluciones/proyecto_fase2.md#ejercicio-3)

**Ejercicio 4 (reto abierto): marcha atrás segura.** Ahora la marcha atrás se permite siempre. Haz que el filtro también vigile un sector trasero y aplique la misma regla al retroceder. ¿Qué cambia en la lógica, en los tests y en los parámetros? ¿Qué haría falta si el láser no viera hacia atrás?

<details><summary>Pista</summary>

El láser del robot cubre 360°. El sector trasero es el mismo cálculo que el frontal, girado π. Empieza por la lógica pura y sus tests unitarios; el nodo solo tiene que calcular y pasar una distancia más.

</details>

[Ver solución](soluciones/proyecto_fase2.md#ejercicio-4)

## 7. Resumen

- Una única descripción xacro, con un argumento `use_gazebo`, sirve para RViz y para la simulación; `robot_state_publisher` publica sus TF a partir de `/joint_states`.
- `ros_gz_bridge` conecta Gazebo y ROS 2 topic a topic, con el sentido explícito, y `use_sim_time` hace que todos los nodos compartan el reloj de la simulación.
- Un nodo gestionado separa la configuración (`configure`) de la actuación (`activate`): solo mueve el robot cuando está activo y lo detiene al desactivarse.
- Un filtro entre el teleop y el robot (remapeando `cmd_vel` a `cmd_vel_in`) añade seguridad sin tocar ni el teleop ni el simulador.
- Para situar una medida en el mundo se usa la TF del instante de la medida; en rclpy, esperarla exige un executor multihilo.
- Separar la lógica de ROS permite probarla con tests unitarios rápidos; el test de integración comprueba el nodo de verdad y debe ir aislado para no interferir con otros tests.
- El robot y el mundo de este proyecto son la base de la fase 3.

## 8. Para saber más

- [Nodos gestionados (lifecycle)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html)
- [Artículo de diseño: ciclo de vida de los nodos](https://design.ros2.org/articles/node_lifecycle.html)
- [Usar xacro para simplificar un URDF](https://docs.ros.org/en/rolling/Developer-Tools/Build/Using-Xacro-to-Clean-Up-a-URDF-File/Using-Xacro-to-Clean-Up-a-URDF-File.html)
- [Escribir un listener de tf2 (Python)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Listener-Py.html)
- [Ajustes de calidad de servicio (QoS)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html)
- [Tests de integración con launch_testing](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Integration.html)
- [Ejecutar tests en un dominio ROS aislado](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Isolated-Tests.html)
- [Gazebo con ROS 2 (documentación de ROS 2)](https://docs.ros.org/en/rolling/Integrations-and-related/Simulators/Gazebo/Gazebo.html)
- [Integración de Gazebo con ROS 2 (documentación de Gazebo)](https://gazebosim.org/docs/latest/ros2_integration/)
- [teleop_twist_keyboard en el índice de paquetes](https://index.ros.org/p/teleop_twist_keyboard/)

[⬅ Anterior](2_8_testing.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](../fase3_avanzado/README.md)
