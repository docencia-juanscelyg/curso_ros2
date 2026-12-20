# Soluciones · 2.2 URDF y xacro

[⬅ Volver al módulo 2.2](../2_2_urdf_xacro.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

Los ejercicios 1 a 3 se resuelven en un único paquete de datos, [m2_2_ej1_simple_robot](../../../ros2_ws/src/soluciones/m2_2_ej1_simple_robot/):

```text
m2_2_ej1_simple_robot/
├── launch/display.launch.py     # model:=urdf|xacro, joint_states:=gui|jsp|spinner|none, rviz
├── package.xml
├── resource/m2_2_ej1_simple_robot
├── rviz/simple_robot.rviz
├── setup.cfg
├── setup.py                     # packages=[]: solo instala urdf/, launch/ y rviz/
├── test/test_urdf.py            # check_urdf sobre los dos modelos + mismos joints
└── urdf/
    ├── simple_robot.urdf        # ejercicio 1
    └── simple_robot.urdf.xacro  # ejercicio 2
```

## Ejercicio 1

**URDF a mano** ([simple_robot.urdf](../../../ros2_ws/src/soluciones/m2_2_ej1_simple_robot/urdf/simple_robot.urdf)).

```mermaid
graph TD
    bf(["base_footprint"]) -->|"base_joint · fixed · z = 0.05"| bl(["base_link<br/>caja 0.30 × 0.20 × 0.08"])
    bl -->|"left_wheel_joint · continuous<br/>y = +0.12, eje Y"| lw(["left_wheel_link"])
    bl -->|"right_wheel_joint · continuous<br/>y = -0.12, eje Y"| rw(["right_wheel_link"])
    bl -->|"caster_joint · fixed<br/>x = -0.11, z = -0.025"| ca(["caster_link"])
    class bf,bl,lw,rw,ca frame
    classDef frame fill:#f9a825,stroke:#f57f17,color:#000000
```

Las cuentas que hay detrás de cada número:

- `base_footprint → base_link`: z = 0,05 m, el radio de la rueda, para que `base_link` quede a la altura del eje.
- Chasis: su `origin` está en z = 0,02 m para que la caja quede un poco por encima del eje. Inercia de una caja: `ixx = m(y² + z²)/12 = 2·(0,20² + 0,08²)/12 = 0,007733`, `iyy = 2·(0,30² + 0,08²)/12 = 0,016067`, `izz = 2·(0,30² + 0,20²)/12 = 0,021667`.
- Ruedas: cilindro girado −π/2 en X (`rpy="-1.5708 0 0"`). Inercia de un cilindro de 0,2 kg: `ixx = iyy = m(3r² + h²)/12 = 0,000140`, `izz = mr²/2 = 0,000250`.
- Rueda loca: esfera de 2,5 cm. Para que toque el suelo, su centro está a 0,025 m del suelo, es decir, a 0,025 − 0,05 = −0,025 m respecto a `base_link`.

Un fragmento (la rueda izquierda; la derecha es idéntica salvo el nombre y el signo de `y`):

```xml
<link name="left_wheel_link">
  <visual>
    <origin xyz="0 0 0" rpy="-1.5708 0 0"/>
    <geometry><cylinder radius="0.05" length="0.03"/></geometry>
    <material name="black"/>
  </visual>
  <collision>
    <origin xyz="0 0 0" rpy="-1.5708 0 0"/>
    <geometry><cylinder radius="0.05" length="0.03"/></geometry>
  </collision>
  <inertial>
    <origin xyz="0 0 0" rpy="-1.5708 0 0"/>
    <mass value="0.2"/>
    <inertia ixx="0.000140" ixy="0.0" ixz="0.0" iyy="0.000140" iyz="0.0" izz="0.000250"/>
  </inertial>
</link>
<joint name="left_wheel_joint" type="continuous">
  <parent link="base_link"/>
  <child link="left_wheel_link"/>
  <origin xyz="0 0.12 0" rpy="0 0 0"/>
  <axis xyz="0 1 0"/>
</joint>
```

Validación:

```bash
check_urdf src/soluciones/m2_2_ej1_simple_robot/urdf/simple_robot.urdf
```

```text
robot name is: simple_robot
---------- Successfully Parsed XML ---------------
root Link: base_footprint has 1 child(ren)
    child(1):  base_link
        child(1):  caster_link
        child(2):  left_wheel_link
        child(3):  right_wheel_link
```

El paquete es `ament_python` sin código (`packages=[]`); su `setup.py` solo instala archivos en `share/`:

```python
data_files=[
    ...
    (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    (os.path.join('share', package_name, 'urdf'), glob('urdf/*')),
    (os.path.join('share', package_name, 'rviz'), glob('rviz/*.rviz')),
],
```

> **ERROR TÍPICO:** olvidar instalar la carpeta `urdf/`. El launch encuentra el paquete con `FindPackageShare`, pero `xacro` falla porque el archivo solo existe en el código fuente. Busca en la traza la línea `FileNotFoundError: [Errno 2] No such file or directory: '...'`. Con la versión de xacro de Rolling del equipo de referencia (2.1.1), la traza termina además en `AttributeError: module 'xml' has no attribute 'parsers'`: es un fallo del propio xacro al informar del error, no de tu paquete.

Al escribirlo a mano se ve el problema que resuelve el ejercicio 2: las dos ruedas son 20 líneas casi idénticas, y cambiar el radio exige tocar al menos seis números en sitios distintos (dos geometrías por rueda, el `origin` de `base_joint` y el del caster), además de recalcular las inercias.

## Ejercicio 2

**El mismo robot en xacro** ([simple_robot.urdf.xacro](../../../ros2_ws/src/soluciones/m2_2_ej1_simple_robot/urdf/simple_robot.urdf.xacro)). Las medidas pasan a propiedades, la inercia se calcula con una macro y las ruedas salen de una macro con `prefix` y `reflect`:

```xml
<xacro:property name="wheel_radius" value="0.05"/>
<xacro:property name="wheel_width" value="0.03"/>
<xacro:property name="wheel_mass" value="0.2"/>
<xacro:property name="wheel_y" value="0.12"/>

<xacro:macro name="cylinder_inertial" params="m r h">
  <inertial>
    <origin xyz="0 0 0" rpy="${-pi/2} 0 0"/>
    <mass value="${m}"/>
    <inertia ixx="${m*(3*r*r + h*h)/12}" ixy="0.0" ixz="0.0"
             iyy="${m*(3*r*r + h*h)/12}" iyz="0.0" izz="${m*r*r/2}"/>
  </inertial>
</xacro:macro>

<xacro:macro name="wheel" params="prefix reflect">
  <link name="${prefix}_wheel_link">
    <visual>
      <origin xyz="0 0 0" rpy="${-pi/2} 0 0"/>
      <geometry><cylinder radius="${wheel_radius}" length="${wheel_width}"/></geometry>
      <material name="black"/>
    </visual>
    <collision>...</collision>
    <xacro:cylinder_inertial m="${wheel_mass}" r="${wheel_radius}" h="${wheel_width}"/>
  </link>
  <joint name="${prefix}_wheel_joint" type="continuous">
    <parent link="base_link"/>
    <child link="${prefix}_wheel_link"/>
    <origin xyz="0 ${reflect*wheel_y} 0" rpy="0 0 0"/>
    <axis xyz="0 1 0"/>
  </joint>
</xacro:macro>

<xacro:wheel prefix="left" reflect="1"/>
<xacro:wheel prefix="right" reflect="-1"/>
```

La altura del caster también se calcula: `z = ${caster_radius - wheel_radius}`.

```bash
xacro src/soluciones/m2_2_ej1_simple_robot/urdf/simple_robot.urdf.xacro > /tmp/simple_robot.urdf
check_urdf /tmp/simple_robot.urdf        # mismo árbol que el del ejercicio 1
```

Para comprobar que los dos modelos son equivalentes, el paquete tiene un test ([test_urdf.py](../../../ros2_ws/src/soluciones/m2_2_ej1_simple_robot/test/test_urdf.py)) que pasa `check_urdf` a los dos y compara sus joints y sus tipos:

```python
def test_same_joints_in_both_models() -> None:
    def joints(doc: Document) -> dict[str, str]:
        return {j.getAttribute('name'): j.getAttribute('type')
                for j in doc.getElementsByTagName('joint')}
    urdf_joints = joints(load('urdf'))
    assert urdf_joints == joints(load('xacro'))
    assert urdf_joints['left_wheel_joint'] == 'continuous'
```

```bash
colcon build --symlink-install --packages-up-to m2_2_ej1_simple_robot
colcon test --packages-select m2_2_ej1_simple_robot
colcon test-result --verbose
```

```text
Summary: 8 tests, 0 errors, 0 failures, 1 skipped
```

> **ERROR TÍPICO:** escribir `${-pi/2}` en un `.urdf` (sin xacro). Las expresiones `${...}` solo las entiende xacro; `check_urdf` responde `Unable to parse component [${-pi/2}] to a double`. En URDF puro hay que poner el número (`-1.5708`).

## Ejercicio 3

**Verlo en RViz.** El launch [display.launch.py](../../../ros2_ws/src/soluciones/m2_2_ej1_simple_robot/launch/display.launch.py) elige el archivo con `PythonExpression` y la fuente de `/joint_states` con condiciones:

```python
model_file = PathJoinSubstitution([pkg, 'urdf', PythonExpression([
    "'simple_robot.urdf' if '", model, "' == 'urdf' else 'simple_robot.urdf.xacro'"])])
# xacro acepta también un URDF puro: el mismo Command sirve para los dos.
robot_description = ParameterValue(Command(['xacro ', model_file]), value_type=str)
...
Node(
    package='joint_state_publisher_gui',
    executable='joint_state_publisher_gui',
    condition=IfCondition(EqualsSubstitution(joint_states, 'gui')),
),
Node(
    package='m2_2_urdf_xacro_py',
    executable='wheel_spinner',
    condition=IfCondition(EqualsSubstitution(joint_states, 'spinner')),
),
```

`IfCondition(EqualsSubstitution(...))` es la forma recomendada en Rolling (la misma que usa el launch común del curso); `LaunchConfigurationEquals` está obsoleto.

```bash
ros2 launch m2_2_ej1_simple_robot display.launch.py                                   # URDF + deslizadores
ros2 launch m2_2_ej1_simple_robot display.launch.py model:=xacro joint_states:=spinner  # xacro + ruedas girando
```

Salida con `model:=xacro joint_states:=spinner`:

```text
[INFO] [robot_state_publisher-1]: process started with pid [...]
[INFO] [wheel_spinner-2]: process started with pid [...]
[robot_state_publisher-1] [INFO] [...] [robot_state_publisher]: Robot initialized
[wheel_spinner-2] [INFO] [...] [wheel_spinner]: wheel_spinner: rueda izquierda a 2.00 rad/s, derecha a 1.00 rad/s (30.0 Hz)
```

`wheel_spinner` funciona sin cambios porque este robot usa los mismos nombres de joints que `curso_robot`. Comprobación con TF:

```bash
ros2 run tf2_ros tf2_echo base_link right_wheel_link
```

```text
- Translation: [0.000, -0.120, 0.000]
- Rotation: in Quaternion (xyzw) [0.000, -0.354, 0.000, 0.935]
- Rotation: in RPY (radian) [0.000, -0.724, 0.000]
```

La rueda está en y = −0,12 m y gira solo alrededor de Y (únicamente cambia el *pitch*). La rueda loca, que es `fixed`, aparece en `/tf_static`: `tf2_echo base_footprint caster_link` da siempre `[-0.110, 0.000, 0.025]`.

![RViz con simple_robot y los deslizadores de joint_state_publisher_gui](../assets/2_2_simple_robot_rviz.png)

En la captura, `left_wheel_joint` está a 1,5 rad y su frame aparece girado respecto al de la rueda derecha. Un valor inicial también se puede fijar al arrancar: `ros2 run joint_state_publisher_gui joint_state_publisher_gui --ros-args -p zeros.left_wheel_joint:=1.5`.

## Ejercicio 4

**Reto: ampliar el robot.** Una posible solución, validada con `check_urdf`: un lidar encima del chasis y un brazo de una articulación `revolute` detrás, los dos activables con argumentos. Se añade al final de `simple_robot.urdf.xacro`, antes de `</robot>`:

```xml
  <!-- Inercia de un cilindro con el eje en Z (sin girar). -->
  <xacro:macro name="cylinder_inertial_z" params="m r h">
    <inertial>
      <mass value="${m}"/>
      <inertia ixx="${m*(3*r*r + h*h)/12}" ixy="0.0" ixz="0.0"
               iyy="${m*(3*r*r + h*h)/12}" iyz="0.0" izz="${m*r*r/2}"/>
    </inertial>
  </xacro:macro>

  <!-- ===== Reto: lidar y brazo de una articulación (activables) ===== -->
  <xacro:arg name="with_lidar" default="true"/>
  <xacro:arg name="with_arm" default="true"/>

  <xacro:if value="$(arg with_lidar)">
    <link name="laser_link">
      <visual>
        <geometry><cylinder radius="0.03" length="0.04"/></geometry>
        <material name="black"/>
      </visual>
      <collision>
        <geometry><cylinder radius="0.03" length="0.04"/></geometry>
      </collision>
      <xacro:cylinder_inertial_z m="0.1" r="0.03" h="0.04"/>
    </link>
    <joint name="laser_joint" type="fixed">
      <parent link="base_link"/>
      <child link="laser_link"/>
      <!-- Encima del chasis: 0.02 (centro de la caja) + 0.04 (media altura) + 0.02 -->
      <origin xyz="0.08 0 ${0.02 + chassis_z/2 + 0.02}" rpy="0 0 0"/>
    </joint>
  </xacro:if>

  <xacro:if value="$(arg with_arm)">
    <xacro:property name="arm_length" value="0.15"/>
    <link name="arm_link">
      <visual>
        <origin xyz="0 0 ${arm_length/2}" rpy="0 0 0"/>
        <geometry><box size="0.02 0.02 ${arm_length}"/></geometry>
        <material name="orange"/>
      </visual>
      <collision>
        <origin xyz="0 0 ${arm_length/2}" rpy="0 0 0"/>
        <geometry><box size="0.02 0.02 ${arm_length}"/></geometry>
      </collision>
      <inertial>
        <origin xyz="0 0 ${arm_length/2}" rpy="0 0 0"/>
        <mass value="0.1"/>
        <inertia ixx="${0.1*(0.02**2 + arm_length**2)/12}" ixy="0.0" ixz="0.0"
                 iyy="${0.1*(0.02**2 + arm_length**2)/12}" iyz="0.0"
                 izz="${0.1*(2*0.02**2)/12}"/>
      </inertial>
    </link>
    <!-- revolute: gira alrededor de Y entre -90° y +90°, con límites obligatorios. -->
    <joint name="arm_joint" type="revolute">
      <parent link="base_link"/>
      <child link="arm_link"/>
      <origin xyz="-0.08 0 ${0.02 + chassis_z/2}" rpy="0 0 0"/>
      <axis xyz="0 1 0"/>
      <limit lower="${-pi/2}" upper="${pi/2}" effort="5.0" velocity="1.0"/>
    </joint>
  </xacro:if>
```

```bash
xacro simple_robot.urdf.xacro > /tmp/reto.urdf && check_urdf /tmp/reto.urdf
xacro simple_robot.urdf.xacro with_arm:=false > /tmp/sin_brazo.urdf
```

```text
root Link: base_footprint has 1 child(ren)
    child(1):  base_link
        child(1):  arm_link
        child(2):  caster_link
        child(3):  laser_link
        child(4):  left_wheel_link
        child(5):  right_wheel_link
```

Detalles importantes:

- El cilindro del lidar **no** se gira (su eje vertical es el correcto), así que usa otra macro de inercia sin el giro de las ruedas.
- El `origin` del `visual` del brazo está desplazado media longitud hacia arriba: el frame `arm_link` queda en el eje de giro (la «base» del brazo) y la caja crece desde ahí. Si la caja estuviera centrada en el frame, el brazo giraría por su centro.
- Un joint `revolute` **necesita** `<limit>`, con `effort` y `velocity` además de `lower` y `upper`; sin él, `check_urdf` lo rechaza con `Joint [arm_joint] is of type REVOLUTE but it does not specify limits`.
- `joint_state_publisher_gui` creará un tercer deslizador para `arm_joint`, limitado a ±1,5708 rad. `wheel_spinner` no publica `arm_joint`, así que con `joint_states:=spinner` el brazo no tendrá TF: hay que combinarlo con otra fuente o ampliar el nodo.

Otras ampliaciones posibles: una cámara con su `camera_optical_link` (copia el patrón de `sensors.xacro` de `curso_robot_description`), un segundo eslabón en el brazo, o mover las macros a un archivo aparte y cargarlo con `xacro:include`.

## Para saber más

- [Referencias del módulo «2.2 URDF y xacro»](../2_2_urdf_xacro.md#8-para-saber-más)
- [Tutoriales de URDF](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/URDF-Main.html)
- [Construir un modelo visual desde cero](https://docs.ros.org/en/rolling/Capabilities/Simulation/URDF/Building-a-Visual-Robot-Model-with-URDF-from-Scratch.html)

[⬅ Volver al módulo 2.2](../2_2_urdf_xacro.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)
