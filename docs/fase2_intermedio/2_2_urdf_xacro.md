# 2.2 URDF y xacro

[⬅ Anterior](2_1_tf2.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_3_gazebo.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 URDF: links y joints](#21-urdf-links-y-joints)
  - [2.2 xacro: propiedades, macros e includes](#22-xacro-propiedades-macros-e-includes)
  - [2.3 robot_state_publisher: del modelo a /tf](#23-robot_state_publisher-del-modelo-a-tf)
  - [2.4 El robot del curso: curso_robot_description](#24-el-robot-del-curso-curso_robot_description)
  - [2.5 Cuándo usar URDF y cuándo no](#25-cuándo-usar-urdf-y-cuándo-no)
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

- Describir un robot en URDF: links con `visual`, `collision` e `inertial`, y joints `fixed`, `continuous`, `revolute` y `prismatic` con su origen y su eje.
- Usar xacro para no repetir código: propiedades, expresiones `${...}`, macros con parámetros y bloques, `include`, argumentos y `xacro:if`.
- Explicar cómo `robot_state_publisher` convierte el modelo y `/joint_states` en las TF del robot, y escribir un nodo que publique `/joint_states`.
- Validar un modelo con `check_urdf` y visualizarlo en RViz.

## 1. El problema

En el [módulo 2.1](2_1_tf2.md) publicamos a mano la TF del láser con sus 0,12 m y 0,115 m. Un robot real tiene muchas más piezas: ruedas que giran, una cámara, una IMU, quizá un brazo. Cada sensor nuevo exigiría otro `static_transform_publisher`, cada rueda un nodo que calcule su TF, y además el simulador necesita saber la forma y la masa de cada pieza, RViz cómo dibujarla y el planificador su tamaño para no chocar. Si cada uno tiene su propia copia de las medidas, en cuanto se mueve un sensor las copias dejan de coincidir.

```mermaid
flowchart LR
    M["Medidas del robot<br/>(en la cabeza del ingeniero)"] --> S1[static_transform_publisher<br/>láser]
    M --> S2[static_transform_publisher<br/>cámara]
    M --> W[nodo propio<br/>TF de las ruedas]
    M --> G["Modelo del simulador<br/>(otra copia)"]
    M --> V["Marcadores de RViz<br/>(otra copia)"]
    S1 --> E["Cinco copias de las mismas medidas:<br/>mover un sensor = cinco cambios"]
    S2 --> E
    W --> E
    G --> E
    V --> E
    class S1,S2,W rosnode
    class G,V tool
    class E bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

El robot se describe **una sola vez**, en un archivo [URDF](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/URDF-Main.html) (*Unified Robot Description Format*, XML). De esa descripción salen las TF (con `robot_state_publisher`), el dibujo de RViz, el modelo físico de Gazebo ([módulo 2.3](2_3_gazebo.md)) y la huella para la navegación. Como el XML de URDF es muy repetitivo, se escribe con [xacro](https://docs.ros.org/en/rolling/Developer-Tools/Build/Using-Xacro-to-Clean-Up-a-URDF-File/Using-Xacro-to-Clean-Up-a-URDF-File.html), un lenguaje de macros que genera el URDF.

### 2.1 URDF: links y joints

Un URDF es un árbol de **links** (piezas rígidas) unidos por **joints** (articulaciones). Cada link es un frame de TF con el mismo nombre.

Un link tiene tres partes opcionales, cada una con su propio `origin` relativo al frame del link:

| Elemento | Para qué sirve | Quién lo usa |
|---|---|---|
| `<visual>` | Forma y color con que se dibuja (`box`, `cylinder`, `sphere` o una malla `mesh`) | RViz, Gazebo (render) |
| `<collision>` | Forma simplificada para calcular choques | Gazebo (física), MoveIt, navegación |
| `<inertial>` | Masa, centro de masas y tensor de inercia | Gazebo (física) |

Un joint une un link **padre** con un **hijo**. Su `<origin xyz rpy>` dice dónde está el frame del hijo respecto al del padre cuando el joint está en 0, y `<axis>` es el eje de movimiento:

| Tipo | Movimiento | Ejemplo |
|---|---|---|
| `fixed` | Ninguno | Sensores atornillados, rueda loca |
| `continuous` | Giro sin límites alrededor de `axis` | Ruedas |
| `revolute` | Giro entre `<limit lower upper>` | Articulación de un brazo |
| `prismatic` | Desplazamiento lineal entre límites | Elevador, pinza |

La especificación completa de cada etiqueta está en la [referencia XML de URDF](https://wiki.ros.org/urdf/XML) (wiki de ROS 1; el formato es el mismo en ROS 2).

### 2.2 xacro: propiedades, macros e includes

xacro procesa un `.urdf.xacro` y produce URDF puro. Sus herramientas principales, todas usadas en el robot del curso:

| Construcción | Para qué | Ejemplo en `curso_robot` |
|---|---|---|
| `<xacro:property name value>` + `${...}` | Constantes con nombre y expresiones (Python) | `${wheel_separation / 2.0}`, `${-pi/2}` |
| `<xacro:macro name params>` | Plantilla que genera XML con parámetros | `drive_wheel prefix reflect` crea link + joint de cada rueda |
| Parámetro de bloque `*origin` + `<xacro:insert_block>` | Pasar un trozo de XML a una macro | `box_inertial ... *origin` |
| `<xacro:include filename>` | Repartir el modelo en varios archivos | `common.xacro`, `wheels.xacro`, `sensors.xacro` |
| `<xacro:arg>` + `$(arg ...)` | Argumentos desde la línea de comandos o el launch | `use_gazebo:=true` |
| `<xacro:if value>` / `<xacro:unless>` | Incluir XML solo si se cumple una condición | Sensores y plugins de Gazebo |

### 2.3 robot_state_publisher: del modelo a /tf

```mermaid
flowchart LR
    X[("curso_robot.urdf.xacro<br/>+ includes")] -->|xacro| U[("URDF<br/>(texto XML)")]
    U -->|"parámetro robot_description"| RSP[robot_state_publisher]
    JS[wheel_spinner<br/>o joint_state_publisher] --> J(["/joint_states"])
    J --> RSP
    RSP -->|"joints fixed"| TFS(["/tf_static"])
    RSP -->|"joints móviles"| TF(["/tf"])
    RSP -->|"transient local"| RD(["/robot_description"])
    TFS --> RV[rviz2]
    TF --> RV
    RD --> RV
    class RSP,JS,RV rosnode
    class J,TF,TFS,RD topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

[`robot_state_publisher`](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Using-URDF-with-Robot-State-Publisher-py.html) recibe el URDF como parámetro `robot_description` y:

1. Publica en `/tf_static` las TF de todos los joints `fixed` (una vez).
2. Se suscribe a `/joint_states` (`sensor_msgs/msg/JointState`: nombres, posiciones, velocidades y esfuerzos) y, por cada mensaje, publica en `/tf` las TF de los joints móviles con su posición actual.
3. Republica el URDF en el topic `/robot_description` (transient local), que es de donde lo lee RViz.

Es decir: **tu código no publica las TF de las piezas del robot, solo el ángulo de sus joints**. Quién publica `/joint_states` depende del contexto: `joint_state_publisher_gui` (deslizadores) para probar el modelo, Gazebo en simulación ([módulo 2.3](2_3_gazebo.md)), el driver o ros2_control en el robot real ([módulo 3.6](../fase3_avanzado/3_6_ros2_control.md)), o en este módulo un nodo propio, `wheel_spinner`.

### 2.4 El robot del curso: curso_robot_description

El paquete común [curso_robot_description](../../ros2_ws/src/curso_robot_description/) describe el robot diferencial que se usa durante toda la fase 2 y la fase 3. No lo modifiques: en los ejercicios crearás tu propio robot.

```text
curso_robot_description/
├── urdf/
│   ├── curso_robot.urdf.xacro   # archivo principal: propiedades, chasis, llamadas a macros
│   ├── common.xacro             # materiales y macros de inercia (caja, cilindro, esfera)
│   ├── wheels.xacro             # macros drive_wheel y caster
│   ├── sensors.xacro            # macro curso_sensors: láser, cámara, IMU (+ Gazebo)
│   └── gazebo.xacro             # plugins DiffDrive y JointStatePublisher de Gazebo
├── launch/display.launch.py     # robot_state_publisher + joint_states + RViz
├── rviz/display.rviz
└── test/test_xacro.py           # valida el URDF con check_urdf
```

El árbol de links y joints (generado con `urdf_to_graphviz` a partir del URDF; los óvalos azules son joints y los rectángulos, links):

![Árbol de links y joints de curso_robot generado por urdf_to_graphviz](assets/2_2_urdf_to_graphviz.png)

Y el mismo árbol, con el tipo de cada joint:

```mermaid
graph TD
    bf(["base_footprint"]) -->|"base_joint · fixed<br/>z = 0.07"| bl(["base_link"])
    bl -->|"left_wheel_joint · continuous<br/>y = +0.18, eje Y"| lw(["left_wheel_link"])
    bl -->|"right_wheel_joint · continuous<br/>y = -0.18, eje Y"| rw(["right_wheel_link"])
    bl -->|"front/rear_caster_joint · fixed<br/>x = ±0.15"| ca(["front_caster_link<br/>rear_caster_link"])
    bl -->|"laser_joint · fixed<br/>x = 0.12, z = 0.115"| la(["laser_link"])
    bl -->|"camera_joint · fixed<br/>x = 0.225, z = 0.06"| cl(["camera_link"])
    cl -->|"camera_optical_joint · fixed<br/>rpy = (-π/2, 0, -π/2)"| co(["camera_optical_link"])
    bl -->|"imu_joint · fixed<br/>z = 0.03"| im(["imu_link"])
    class bf,bl,lw,rw,ca,la,cl,co,im frame
    classDef frame fill:#f9a825,stroke:#f57f17,color:#000000
```

Las decisiones de diseño más importantes:

**`base_footprint` y `base_link`.** `base_footprint` es la proyección del robot en el suelo (z = 0), sin geometría: es el frame que usan la odometría y la navegación (lo define la [REP 120](https://reps.openrobotics.org/rep-0120/), y se ha generalizado a los robots móviles). `base_link` está 0,07 m por encima, a la altura del eje de las ruedas (`wheel_radius`), y lleva el chasis. Fíjate en que el `origin` del `visual` del chasis está desplazado `chassis_z` = 0,03 m: el frame del link y el centro de su forma no tienen por qué coincidir.

**Propiedades.** Todas las medidas están al principio del archivo principal:

```xml
<xacro:property name="chassis_length" value="0.42"/>
<xacro:property name="wheel_radius" value="0.07"/>
<xacro:property name="wheel_separation" value="0.36"/>
...
<joint name="base_joint" type="fixed">
  <parent link="base_footprint"/>
  <child link="base_link"/>
  <origin xyz="0 0 ${wheel_radius}" rpy="0 0 0"/>
</joint>
```

Cambiar `wheel_radius` actualiza a la vez el tamaño de las ruedas, la altura de `base_link` y la posición de las ruedas locas.

**Macros de inercia con un bloque** (`common.xacro`). La macro recibe la masa y las medidas, calcula el tensor de un sólido homogéneo y coloca el `origin` que se le pasa como bloque:

```xml
<xacro:macro name="box_inertial" params="m x y z *origin">
  <inertial>
    <xacro:insert_block name="origin"/>
    <mass value="${m}"/>
    <inertia ixx="${m * (y*y + z*z) / 12.0}" ixy="0.0" ixz="0.0"
             iyy="${m * (x*x + z*z) / 12.0}" iyz="0.0"
             izz="${m * (x*x + y*y) / 12.0}"/>
  </inertial>
</xacro:macro>
```

**La macro de rueda** (`wheels.xacro`). Un solo bloque genera las dos ruedas; `reflect` (+1 o −1) pone cada una a su lado. El cilindro de URDF tiene su eje en Z, así que se gira −π/2 en X para alinearlo con Y, el eje de giro:

```xml
<xacro:macro name="drive_wheel" params="prefix reflect">
  <link name="${prefix}_wheel_link">
    <visual>
      <origin xyz="0 0 0" rpy="${-pi/2} 0 0"/>
      <geometry><cylinder radius="${wheel_radius}" length="${wheel_width}"/></geometry>
      <material name="black"/>
    </visual>
    ...
  </link>
  <joint name="${prefix}_wheel_joint" type="continuous">
    <parent link="base_link"/>
    <child link="${prefix}_wheel_link"/>
    <origin xyz="0 ${reflect * wheel_separation / 2.0} 0" rpy="0 0 0"/>
    <axis xyz="0 1 0"/>
  </joint>
</xacro:macro>
...
<xacro:drive_wheel prefix="left" reflect="1"/>
<xacro:drive_wheel prefix="right" reflect="-1"/>
```

Solo se gira la **forma** (el `origin` del `visual`), no el joint: así el frame de la rueda conserva los ejes del robot y el giro es «alrededor de Y» para las dos.

La **colisión** de la rueda no copia el cilindro del visual: es una esfera del mismo radio (`<sphere radius="${wheel_radius}"/>`). Para RViz da igual, pero en Gazebo el cilindro toca el suelo con una línea de 4 cm; al girar en el sitio esa línea patina y la odometría se desvía de la pose real. En una prueba (giro a 0,8 rad/s durante 3 s), `/odom` marcó 148° frente a 166° reales con el cilindro, y 153° frente a 153° con la esfera. La colisión es un modelo del **contacto**, no una copia de la forma.

**El frame óptico de la cámara** (`sensors.xacro`). Los algoritmos de visión usan otra convención de ejes: Z hacia delante, X a la derecha, Y hacia abajo. Por eso hay un segundo frame (el sufijo `_optical` lo fija la [REP 103](https://reps.openrobotics.org/rep-0103/)), sin geometría, girado respecto a `camera_link`, y es el que deben llevar las imágenes en su `header.frame_id`:

```xml
<link name="camera_optical_link"/>
<joint name="camera_optical_joint" type="fixed">
  <parent link="camera_link"/>
  <child link="camera_optical_link"/>
  <origin xyz="0 0 0" rpy="${-pi/2} 0 ${-pi/2}"/>
</joint>
```

**Includes, argumentos y `xacro:if`.** El archivo principal reúne las piezas y añade lo de Gazebo solo si se pide:

```xml
<xacro:arg name="use_gazebo" default="false"/>
<xacro:include filename="common.xacro"/>
<xacro:include filename="wheels.xacro"/>
<xacro:include filename="sensors.xacro"/>
...
<xacro:curso_sensors use_gazebo="$(arg use_gazebo)"/>
<xacro:if value="$(arg use_gazebo)">
  <xacro:include filename="gazebo.xacro"/>
</xacro:if>
```

Con `use_gazebo:=false` (lo que se usa en este módulo) el URDF solo tiene geometría; con `true` incluye los sensores simulados y los plugins que verás en el [módulo 2.3](2_3_gazebo.md). Las 80 líneas del archivo principal más sus includes se convierten en un URDF de 250 líneas.

**El launch `display.launch.py`** ejecuta xacro al lanzar y pasa el resultado a `robot_state_publisher`. Tiene tres argumentos: `joint_states` (`gui`, `jsp` o `none`), `rviz` y `use_gazebo`:

```python
robot_description = ParameterValue(
    Command([
        'xacro ', PathJoinSubstitution([pkg, 'urdf', 'curso_robot.urdf.xacro']),
        ' use_gazebo:=', use_gazebo,
    ]),
    value_type=str)
```

```bash
ros2 launch curso_robot_description display.launch.py      # con deslizadores para las ruedas
```

### 2.5 Cuándo usar URDF y cuándo no

| URDF es adecuado para... | Sus límites |
|---|---|
| Robots cuya estructura es un árbol (móviles, brazos en serie) | No representa cadenas cerradas (mecanismos de cuatro barras, robots paralelos) |
| Una única fuente de verdad para TF, RViz, simulación y planificación | Describe un solo robot, no el mundo: los entornos de Gazebo se escriben en SDF |
| Modelos que cambian con parámetros (xacro) | Las propiedades físicas avanzadas de Gazebo (rozamiento, sensores) van en bloques `<gazebo>` específicos |

## 3. Ejemplo guiado

El ejemplo reutiliza el modelo común y añade un nodo, `wheel_spinner`, que publica en `/joint_states` el ángulo de `left_wheel_joint` y `right_wheel_joint` integrando dos velocidades constantes (parámetros `left_speed` = 2,0 rad/s y `right_speed` = 1,0 rad/s, a `rate_hz` = 30 Hz). Con él, `robot_state_publisher` publica las TF de las ruedas y en RViz se ven girar.

Cada paquete tiene un launch, `spin_wheels.launch.py`, que **incluye** `display.launch.py` con `joint_states:=none` (para que no haya dos publicadores de `/joint_states`) y arranca `wheel_spinner`.

### 3.1 Python

Paquete [m2_2_urdf_xacro_py](../../ros2_ws/src/m2_2_urdf_xacro_py/):

```text
m2_2_urdf_xacro_py/
├── launch/spin_wheels.launch.py
├── m2_2_urdf_xacro_py/
│   ├── __init__.py
│   ├── py.typed
│   └── wheel_spinner.py
├── package.xml
├── resource/m2_2_urdf_xacro_py
├── setup.cfg
├── setup.py
└── test/
```

**`package.xml`**: depende de `sensor_msgs` (el mensaje `JointState`) y, al ejecutar, de `curso_robot_description`, cuyo launch incluye.

**El nodo** ([wheel_spinner.py](../../ros2_ws/src/m2_2_urdf_xacro_py/m2_2_urdf_xacro_py/wheel_spinner.py)):

```python
JOINT_NAMES = ['left_wheel_joint', 'right_wheel_joint']
...
def timer_callback(self) -> None:
    now = self.get_clock().now()
    dt = (now - self.last_time_).nanoseconds * 1e-9
    self.last_time_ = now
    for i, speed in enumerate(self.speeds_):
        angle = self.positions_[i] + speed * dt
        # Normaliza a (-π, π]: así el ángulo no crece sin fin.
        self.positions_[i] = math.atan2(math.sin(angle), math.cos(angle))
    msg = JointState()
    msg.header.stamp = now.to_msg()
    msg.name = JOINT_NAMES
    msg.position = list(self.positions_)
    msg.velocity = list(self.speeds_)
    self.publisher_.publish(msg)
```

- El `dt` se mide con el reloj del nodo en lugar de suponer 1/`rate_hz`: si un tick se retrasa, el ángulo sigue siendo correcto.
- Los nombres deben coincidir **exactamente** con los `name` de los joints del URDF.
- `header.stamp` es obligatorio: `robot_state_publisher` lo usa como instante de las TF que genera.

> **ERROR TÍPICO:** publicar solo algunos joints móviles. Los que no aparecen en ningún `/joint_states` no tienen TF, y RViz dibuja esas piezas en blanco con el aviso *No transform from [left_wheel_link] to [base_footprint]*.

**El launch** ([spin_wheels.launch.py](../../ros2_ws/src/m2_2_urdf_xacro_py/launch/spin_wheels.launch.py)):

```python
display = IncludeLaunchDescription(
    PathJoinSubstitution(
        [FindPackageShare('curso_robot_description'), 'launch', 'display.launch.py']),
    launch_arguments=[
        ('joint_states', 'none'),
        ('rviz', LaunchConfiguration('rviz')),
    ],
)
return LaunchDescription([
    DeclareLaunchArgument('rviz', default_value='true', description='Abrir RViz'),
    display,
    Node(package='m2_2_urdf_xacro_py', executable='wheel_spinner', output='screen'),
])
```

**Compilar y ejecutar**:

```bash
colcon build --symlink-install --packages-up-to m2_2_urdf_xacro_py
source install/setup.bash
ros2 launch m2_2_urdf_xacro_py spin_wheels.launch.py
```

Salida esperada:

```text
[INFO] [robot_state_publisher-1]: process started with pid [...]
[INFO] [wheel_spinner-2]: process started with pid [...]
[robot_state_publisher-1] [INFO] [...] [robot_state_publisher]: Robot initialized
[wheel_spinner-2] [INFO] [...] [wheel_spinner]: wheel_spinner: rueda izquierda a 2.00 rad/s, derecha a 1.00 rad/s (30.0 Hz)
```

`display.launch.py` elige la fuente de `/joint_states` con `IfCondition(EqualsSubstitution(joint_states, 'gui'))`. En Rolling, la condición `LaunchConfigurationEquals` que aparece en muchos tutoriales está obsoleta: funciona, pero emite `UserWarning: The 'LaunchConfigurationEquals' and 'LaunchConfigurationNotEquals' Conditions are deprecated`.

![RViz con curso_robot y sus frames; las ruedas giran a distinta velocidad](assets/2_2_rviz_curso_robot.png)

### 3.2 C++

Paquete [m2_2_urdf_xacro_cpp](../../ros2_ws/src/m2_2_urdf_xacro_cpp/):

```text
m2_2_urdf_xacro_cpp/
├── CMakeLists.txt
├── launch/spin_wheels.launch.py
├── package.xml
└── src/wheel_spinner.cpp
```

**`CMakeLists.txt`**: un ejecutable enlazado con los *targets* de `rclcpp` y `sensor_msgs`, y la carpeta `launch` instalada en `share/`:

```cmake
add_executable(wheel_spinner src/wheel_spinner.cpp)
target_compile_features(wheel_spinner PUBLIC c_std_17 cxx_std_20)
target_link_libraries(wheel_spinner ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})
install(TARGETS wheel_spinner DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})
```

**El nodo** ([wheel_spinner.cpp](../../ros2_ws/src/m2_2_urdf_xacro_cpp/src/wheel_spinner.cpp)):

```cpp
void on_timer()
{
  const rclcpp::Time now = this->now();
  const double dt = (now - last_time_).seconds();
  last_time_ = now;
  for (size_t i = 0; i < positions_.size(); ++i) {
    const double angle = positions_[i] + speeds_[i] * dt;
    positions_[i] = std::atan2(std::sin(angle), std::cos(angle));
  }
  sensor_msgs::msg::JointState msg;
  msg.header.stamp = now;
  msg.name = {"left_wheel_joint", "right_wheel_joint"};
  msg.position = positions_;
  msg.velocity = speeds_;
  publisher_->publish(msg);
}
```

Los campos `position` y `velocity` de `JointState` son `std::vector<double>`, así que se asignan directamente desde los vectores del nodo. El launch es el mismo que el de Python, cambiando el paquete del nodo.

```bash
colcon build --symlink-install --packages-up-to m2_2_urdf_xacro_cpp --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
source install/setup.bash
ros2 launch m2_2_urdf_xacro_cpp spin_wheels.launch.py
```

La salida es la misma que en Python.

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Medir `dt` | `(now - last).nanoseconds * 1e-9` | `(now - last).seconds()` |
| Listas del mensaje | `msg.position = list(...)` (copia de una lista Python) | `msg.position = positions_` (copia de un `std::vector<double>`) |
| Normalizar el ángulo | `math.atan2(math.sin(a), math.cos(a))` | `std::atan2(std::sin(a), std::cos(a))` |
| Launch | `spin_wheels.launch.py` | El mismo archivo (los launch son siempre Python) |
| Dependencias | `rclpy`, `sensor_msgs` | `rclcpp`, `sensor_msgs` |

## 4. Inspección y depuración

**Validar el modelo** sin arrancar nada:

```bash
xacro src/curso_robot_description/urdf/curso_robot.urdf.xacro > /tmp/curso_robot.urdf
check_urdf /tmp/curso_robot.urdf
```

```text
robot name is: curso_robot
---------- Successfully Parsed XML ---------------
root Link: base_footprint has 1 child(ren)
    child(1):  base_link
        child(1):  camera_link
            child(1):  camera_optical_link
        child(2):  front_caster_link
        child(3):  imu_link
        child(4):  laser_link
        child(5):  left_wheel_link
        child(6):  rear_caster_link
        child(7):  right_wheel_link
```

`urdf_to_graphviz /tmp/curso_robot.urdf curso_robot` genera `curso_robot.gv` y `curso_robot.pdf` con el árbol de la sección 2.4. Abrir el URDF generado también es útil: ahí ves los valores ya calculados, por ejemplo `<origin rpy="0 0 0" xyz="0.12 0 0.11499999999999999"/>` en `laser_joint`.

**Con el ejemplo en marcha:**

```bash
ros2 topic echo /joint_states --once
```

```text
header:
  stamp:
    sec: 1797717531
    nanosec: 94364620
  frame_id: ''
name:
- left_wheel_joint
- right_wheel_joint
position:
- 2.485280409640828
- 1.2426402048204142
velocity:
- 2.0
- 1.0
effort: []
```

La rueda izquierda lleva justo el doble de ángulo que la derecha, porque gira al doble de velocidad.

```bash
ros2 topic hz /joint_states                       # average rate: 30.022
ros2 run tf2_ros tf2_echo base_link left_wheel_link
```

```text
At time 1797717528.160953258
- Translation: [0.000, 0.180, 0.000]
- Rotation: in Quaternion (xyzw) [0.000, 0.993, 0.000, 0.120]
...
At time 1797717529.160979604
- Translation: [0.000, 0.180, 0.000]
- Rotation: in Quaternion (xyzw) [0.000, -0.637, 0.000, 0.771]
```

La traslación (0, 0,18, 0) es fija (`wheel_separation / 2`); solo cambia la rotación, y siempre alrededor de Y (solo varían las componentes `y` y `w` del cuaternión).

```bash
ros2 param get /robot_state_publisher robot_description | head -5   # el URDF que está usando
ros2 topic info /robot_description -v                               # Durability: TRANSIENT_LOCAL
```

**En RViz**, la pantalla **RobotModel** lee el modelo del topic `/robot_description` (*Description Source: Topic*) y la pantalla **TF** dibuja los frames. Con *Fixed Frame* `base_footprint` el robot queda quieto en el centro de la rejilla.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| RViz dibuja las ruedas en blanco: *No transform from [left_wheel_link]* | Nadie publica `/joint_states` para esos joints | Arranca `joint_state_publisher(_gui)` o tu nodo; comprueba los nombres con `ros2 topic echo /joint_states` |
| El robot «tiembla» o las ruedas saltan entre dos posiciones | Dos nodos publican `/joint_states` a la vez (p. ej., el GUI y `wheel_spinner`) | Usa `joint_states:=none` al incluir `display.launch.py` |
| `check_urdf`: `link 'left_wheel_link' is not unique` | Nombre repetido, por ejemplo una macro llamada dos veces con el mismo `prefix` | Revisa los parámetros de cada llamada a la macro |
| `check_urdf`: `Failed to build tree: parent link [x] of joint [j] not found` | Un joint apunta a un link que no existe (errata en el nombre) | Corrige el nombre en `<parent>`/`<child>` |
| `check_urdf`: `Failed to find root link: Two root links found: [a] and [b]` | Un link no está unido al árbol por ningún joint | Todo link, salvo la raíz, debe ser hijo de exactamente un joint |
| La rueda aparece tumbada (con el eje vertical) | El cilindro de URDF tiene el eje en Z | Gira el `origin` del `visual`/`collision` −π/2 en X (no el del joint) |
| La rueda gira «de canto» | `axis` mal elegido | Ruedas de un diferencial: `axis xyz="0 1 0"` |
| `xacro`: `error: name 'wheel_radius' is not defined` | Propiedad usada antes de definirla, o en otro archivo no incluido | Define las propiedades antes de usarlas o incluye el archivo que las define |
| launch: error al leer `robot_description` como YAML | Falta `ParameterValue(..., value_type=str)` alrededor de `Command` | Envuélvelo siempre |
| RViz (RobotModel) en blanco y sin errores | La pantalla busca el modelo en otro topic, o se abrió antes con otra QoS | *Description Source: Topic*, *Description Topic: /robot_description* |

## 6. Ejercicios

**Ejercicio 1: URDF a mano.** Escribe, **sin xacro**, el URDF de un robot diferencial sencillo: un chasis (caja de 0,30 × 0,20 × 0,08 m, 2 kg), dos ruedas motrices de 5 cm de radio y 3 cm de ancho a ±0,12 m del centro, y una rueda loca esférica detrás. Incluye `base_footprint`, y `visual`, `collision` e `inertial` en cada link. Valídalo con `check_urdf`. Crea un paquete de datos que lo instale con un launch para verlo en RViz.

<details><summary>Pista</summary>

Empieza por `base_footprint → base_link` (z = radio de la rueda). Copia la estructura de una rueda del [tutorial oficial](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Building-a-Visual-Robot-Model-with-URDF-from-Scratch.html) y recuerda girar el cilindro. La rueda loca debe tocar el suelo: su centro está a (radio_caster − radio_rueda) en z respecto a `base_link`. Para las inercias, usa las fórmulas de `common.xacro`. Un paquete `ament_python` con `packages=[]` puede instalar solo archivos de datos.

</details>

[Ver solución](soluciones/2_2_urdf_xacro.md#ejercicio-1)

**Ejercicio 2: pasarlo a xacro.** Reescribe el robot del ejercicio 1 como `.urdf.xacro`: todas las medidas como propiedades, una macro para las ruedas (con un parámetro para el lado) y una macro para la inercia del cilindro que calcule el tensor. Comprueba que el URDF generado tiene exactamente los mismos links y joints que el escrito a mano.

<details><summary>Pista</summary>

`xacro mi_robot.urdf.xacro > /tmp/generado.urdf` y luego `check_urdf` sobre el resultado. Dentro de `${...}` puedes usar `pi` y operadores de Python (`**`, `/`). La raíz `<robot>` necesita `xmlns:xacro="http://www.ros.org/wiki/xacro"`.

</details>

[Ver solución](soluciones/2_2_urdf_xacro.md#ejercicio-2)

**Ejercicio 3: verlo en RViz.** Añade a tu launch un argumento para elegir el modelo (URDF o xacro) y otro para elegir quién publica `/joint_states`: los deslizadores de `joint_state_publisher_gui` o el `wheel_spinner` de este módulo. Mueve las ruedas y comprueba en RViz que giran alrededor del eje correcto.

<details><summary>Pista</summary>

xacro acepta también un URDF puro, así que el mismo `Command(['xacro ', archivo])` sirve para los dos. Para elegir un nodo según un argumento, usa `condition=IfCondition(EqualsSubstitution(LaunchConfiguration('joint_states'), 'gui'))`. `wheel_spinner` publica `left_wheel_joint` y `right_wheel_joint`: si tus joints se llaman igual, funciona sin cambios.

</details>

[Ver solución](soluciones/2_2_urdf_xacro.md#ejercicio-3)

**Ejercicio 4 (reto abierto): amplía tu robot.** Añade a tu robot del ejercicio 2 al menos una de estas piezas: un lidar con su frame en la parte superior, una cámara con su frame óptico, o un brazo de una o dos articulaciones `revolute` con límites. Visualízalo y mueve las nuevas articulaciones con los deslizadores.

<details><summary>Pista</summary>

Para el sensor, imita `sensors.xacro` de `curso_robot_description`. Para el brazo, cada articulación necesita `<limit lower upper effort velocity>`; `joint_state_publisher_gui` creará un deslizador por cada joint móvil, con sus límites. Puedes convertir la pieza en una macro con un argumento (`xacro:arg`) para activarla o no.

</details>

[Ver solución](soluciones/2_2_urdf_xacro.md#ejercicio-4)

## 7. Resumen

- Un URDF describe el robot como un árbol de **links** (con `visual`, `collision` e `inertial`) unidos por **joints** (`fixed`, `continuous`, `revolute`, `prismatic`); cada link es un frame de TF.
- **xacro** genera el URDF a partir de propiedades, expresiones, macros, includes y condiciones, para describir cada medida una sola vez.
- `robot_state_publisher` publica en `/tf_static` los joints fijos y, a partir de `/joint_states`, en `/tf` los móviles; además republica el modelo en `/robot_description`.
- Tu código solo publica el **estado de los joints**; las TF de las piezas las calcula `robot_state_publisher`.
- `base_footprint` (en el suelo) y `base_link` (en el robot), el giro del cilindro de las ruedas y el frame óptico de la cámara son convenciones que conviene respetar.
- `check_urdf` y `urdf_to_graphviz` validan y dibujan el modelo; RViz (RobotModel + TF) lo muestra en directo.
- En Rolling, `LaunchConfigurationEquals` está obsoleto: usa `IfCondition(EqualsSubstitution(...))`.

## 8. Para saber más

- [Tutoriales de URDF](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/URDF-Main.html)
- [Construir un modelo visual desde cero](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Building-a-Visual-Robot-Model-with-URDF-from-Scratch.html)
- [Construir un modelo con articulaciones](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Building-a-Movable-Robot-Model-with-URDF.html)
- [Añadir propiedades físicas y de colisión](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Adding-Physical-and-Collision-Properties-to-a-URDF-Model.html)
- [Usar xacro para limpiar un URDF](https://docs.ros.org/en/rolling/Developer-Tools/Build/Using-Xacro-to-Clean-Up-a-URDF-File/Using-Xacro-to-Clean-Up-a-URDF-File.html)
- [URDF con robot_state_publisher (Python)](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Using-URDF-with-Robot-State-Publisher-py.html) · [(C++)](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Using-URDF-with-Robot-State-Publisher-cpp.html)
- [Exportar un URDF desde CAD](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Exporting-an-URDF-File.html)
- [Guía de usuario de RViz](https://docs.ros.org/en/rolling/Developer-Tools/Visualization/RViz/RViz-User-Guide/RViz-User-Guide.html)
- [Referencia XML de URDF](https://wiki.ros.org/urdf/XML)
- [REP 103: unidades, ejes y frames ópticos](https://reps.openrobotics.org/rep-0103/) · [REP 105: frames de robots móviles](https://reps.openrobotics.org/rep-0105/) · [REP 120: frames de humanoides (define base_footprint)](https://reps.openrobotics.org/rep-0120/)
- Paquetes en el índice de ROS: [urdf](https://index.ros.org/p/urdf/), [xacro](https://index.ros.org/p/xacro/), [robot_state_publisher](https://index.ros.org/p/robot_state_publisher/), [joint_state_publisher_gui](https://index.ros.org/p/joint_state_publisher_gui/)
- Código fuente: [xacro](https://github.com/ros/xacro) (con su [wiki](https://github.com/ros/xacro/wiki)), [urdfdom](https://github.com/ros/urdfdom), [robot_state_publisher](https://github.com/ros/robot_state_publisher), [urdf_tutorial](https://github.com/ros/urdf_tutorial)

[⬅ Anterior](2_1_tf2.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_3_gazebo.md)
