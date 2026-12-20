# Soluciones · 1.3 Topics

[⬅ Volver al módulo 1.3](../1_3_topics.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia; las marcas de tiempo y algunos valores cambiarán en el tuyo.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Explorar topics desde la terminal.**

```bash
ros2 run turtlesim turtlesim_node        # terminal 1
ros2 run turtlesim turtle_teleop_key     # terminal 2 (opcional)
```

**1. Topics y tipos:**

```bash
ros2 topic list -t
```

```text
/parameter_events [rcl_interfaces/msg/ParameterEvent]
/rosout [rcl_interfaces/msg/Log]
/turtle1/cmd_vel [geometry_msgs/msg/Twist]
/turtle1/color_sensor [turtlesim_msgs/msg/Color]
/turtle1/pose [turtlesim_msgs/msg/Pose]
```

> En Rolling, los mensajes propios de turtlesim (`Pose`, `Color`) están en el paquete **`turtlesim_msgs`**, no en `turtlesim`. Los tutoriales antiguos que escriben `turtlesim/msg/Pose` fallan con `The passed message type is invalid`.

**2. Frecuencia de la pose:**

```bash
ros2 topic hz /turtle1/pose
```

```text
average rate: 62.476
	min: 0.015s max: 0.016s std dev: 0.00045s window: 62
```

turtlesim publica la pose a unos **62.5 Hz** (un periodo de 16 ms).

**3. Quién usa `/turtle1/cmd_vel`:**

```bash
ros2 topic info -v /turtle1/cmd_vel
```

```text
Type: geometry_msgs/msg/Twist

Publisher count: 0

Subscription count: 1

Node name: turtlesim
Node namespace: /
Topic type: geometry_msgs/msg/Twist
Endpoint type: SUBSCRIPTION
QoS profile:
  Reliability: RELIABLE
  History (Depth): KEEP_LAST (7)
  ...
```

`turtlesim` se suscribe a `/turtle1/cmd_vel` (con una cola de 7 mensajes). Si arrancas `turtle_teleop_key`, aparece como publicador (`Publisher count: 1`).

**4. Mover la tortuga solo con la CLI:**

```bash
ros2 interface show geometry_msgs/msg/Twist     # campos: linear{x,y,z}, angular{x,y,z}
ros2 topic pub --rate 1 /turtle1/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 2.0}}"
```

```text
publisher: beginning loop
publishing #1: geometry_msgs.msg.Twist(linear=geometry_msgs.msg.Vector3(x=2.0, y=0.0, z=0.0), angular=geometry_msgs.msg.Vector3(x=0.0, y=0.0, z=0.0))
...
```

La tortuga avanza en línea recta hasta chocar con el borde (`x ≈ 11.09`). Con `--once` se publica un solo mensaje y la tortuga avanza solo durante 1 segundo, el tiempo durante el que turtlesim aplica cada comando.

## Ejercicio 2

**Tortuga en círculo.** Paquetes: [`m1_3_ej2_turtle_circle_py`](../../../ros2_ws/src/soluciones/m1_3_ej2_turtle_circle_py/) y [`m1_3_ej2_turtle_circle_cpp`](../../../ros2_ws/src/soluciones/m1_3_ej2_turtle_circle_cpp/).

La idea clave: con una velocidad lineal `v` y una angular `ω` constantes, un robot diferencial describe un círculo de radio `r = v / ω`. Con `v = 2.0` y `ω = 1.0`, el radio es 2.

```python
def timer_callback(self) -> None:
    msg = Twist()
    msg.linear.x = LINEAR_SPEED     # 2.0
    msg.angular.z = ANGULAR_SPEED   # 1.0
    self.publisher_.publish(msg)
```

```cpp
void timer_callback()
{
  geometry_msgs::msg::Twist msg;
  msg.linear.x = kLinearSpeed;   // 2.0
  msg.angular.z = kAngularSpeed; // 1.0
  publisher_->publish(msg);
}
```

¿Por qué a 10 Hz y no una sola vez? turtlesim, como la mayoría de los controladores de robots reales, deja de aplicar un comando de velocidad al cabo de un tiempo (1 s) si no recibe otro. Es una medida de seguridad: si el nodo que manda se cuelga, el robot se detiene.

```bash
colcon build --symlink-install --packages-select m1_3_ej2_turtle_circle_py m1_3_ej2_turtle_circle_cpp
source install/setup.bash
ros2 run turtlesim turtlesim_node                          # terminal 1
ros2 run m1_3_ej2_turtle_circle_py turtle_circle           # terminal 2 (o _cpp)
```

```text
[INFO] [1797710544.121636802] [turtle_circle]: Publicando en /turtle1/cmd_vel: v=2.0 m/s, w=1.0 rad/s (radio 2.0)
```

Comprobaciones:

```bash
ros2 topic hz /turtle1/cmd_vel         # average rate: 10.012
ros2 topic echo /turtle1/pose --once   # linear_velocity: 2.0, angular_velocity: 1.0, x e y cambiando
```

![turtlesim dibujando un círculo](../assets/1_3_turtle_circle.png)

## Ejercicio 3

**Sensor de temperatura con alarma.** Paquetes: [`m1_3_ej3_temperature_py`](../../../ros2_ws/src/soluciones/m1_3_ej3_temperature_py/) y [`m1_3_ej3_temperature_cpp`](../../../ros2_ws/src/soluciones/m1_3_ej3_temperature_cpp/).

```mermaid
flowchart LR
    S[temperature_sensor] -->|publica| T(["/temperature<br/>sensor_msgs/msg/Temperature"])
    T --> A[temperature_alarm]
    A -->|publica| B(["/temperature_alarm<br/>std_msgs/msg/Bool"])
    class S,A rosnode
    class T,B topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

La parte interesante es la **histéresis** de `temperature_alarm`. El umbral depende del estado actual:

```mermaid
stateDiagram-v2
    [*] --> Desactivada
    Desactivada --> Activada: temperatura > 30 °C
    Activada --> Desactivada: temperatura < 28 °C
```

```python
def temperature_callback(self, msg: Temperature) -> None:
    previous = self.alarm_active_
    if not self.alarm_active_ and msg.temperature > ALARM_ON_C:      # 30 °C
        self.alarm_active_ = True
    elif self.alarm_active_ and msg.temperature < ALARM_OFF_C:      # 28 °C
        self.alarm_active_ = False
    out = Bool()
    out.data = self.alarm_active_
    self.publisher_.publish(out)          # el estado, en cada lectura
    if self.alarm_active_ != previous:    # el log, solo en los cambios
        ...
```

Con un único umbral de 30 °C, una lectura que oscile entre 29.9 y 30.1 activaría y desactivaría la alarma continuamente. Con la banda de 2 °C, eso no ocurre.

Decisiones de diseño:

- Se publica el estado **en cada lectura** y no solo en los cambios: un nodo que se suscriba tarde conoce el estado en 0.5 s como mucho. (Otra opción es la durabilidad *transient local*, que verás en el módulo 2.4).
- En el log solo se escriben los **cambios**, para no saturarlo.

```bash
colcon build --symlink-install --packages-select m1_3_ej3_temperature_py m1_3_ej3_temperature_cpp
source install/setup.bash
ros2 run m1_3_ej3_temperature_py temperature_sensor    # terminal 1
ros2 run m1_3_ej3_temperature_py temperature_alarm     # terminal 2
ros2 topic echo /temperature_alarm                     # terminal 3
```

Salida de `temperature_sensor` (Python y C++ coinciden):

```text
[INFO] [1797710468.248075345] [temperature_sensor]: Temperatura: 26.4 °C
[INFO] [1797710468.748327251] [temperature_sensor]: Temperatura: 27.8 °C
[INFO] [1797710469.249516184] [temperature_sensor]: Temperatura: 29.1 °C
[INFO] [1797710469.747848288] [temperature_sensor]: Temperatura: 30.3 °C
[INFO] [1797710470.248127960] [temperature_sensor]: Temperatura: 31.4 °C
```

Salida de `temperature_alarm`:

```text
[INFO] [1797710467.768426166] [temperature_alarm]: Alarma: se activa por encima de 30.0 °C y se desactiva por debajo de 28.0 °C
[WARN] [1797710469.748237397] [temperature_alarm]: ALARMA ACTIVADA: 30.3 °C
[INFO] [1797710476.748293461] [temperature_alarm]: Alarma desactivada: 27.8 °C
```

Fíjate en que la alarma se activa a 30.3 °C, pero no se desactiva cuando la temperatura vuelve a bajar de 30 °C, sino al bajar de 28 °C.

Ideas para ampliar el reto:

- Hacer configurables los umbrales con parámetros (módulo [1.7](../1_7_parametros_launch.md)).
- Lanzar dos `temperature_sensor` con nombres distintos (`--ros-args -r __node:=temp_2`) publicando en el mismo topic, y usar `header.frame_id` para distinguirlos.
- Añadir un nodo `alarm_counter` que cuente cuántas veces se ha activado la alarma.

## Para saber más

- [Referencias del módulo «1.3 Topics: publicar y suscribirse»](../1_3_topics.md#8-para-saber-más)
- [Topics (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html)
- [Entender los topics (tutorial con turtlesim)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/Understanding-ROS2-Topics/Understanding-ROS2-Topics.html)

[⬅ Volver al módulo 1.3](../1_3_topics.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)
