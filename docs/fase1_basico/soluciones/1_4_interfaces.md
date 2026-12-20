# Soluciones · 1.4 Interfaces propias

[⬅ Volver al módulo 1.4](../1_4_interfaces.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia; las marcas de tiempo y los recuentos cambiarán en el tuyo.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Explorar interfaces.**

**1. Cuántas interfaces hay:**

```bash
ros2 interface list --only-msgs | grep -c /msg/
ros2 interface list --only-srvs | grep -c /srv/
ros2 interface list --only-actions | grep -c /action/
```

En el equipo de referencia (con `ros-rolling-desktop`, MoveIt, Gazebo y el workspace del curso) salen **419 mensajes, 162 servicios y 25 acciones**. El número depende de los paquetes que tengas instalados y del workspace que hayas activado.

**2. Constantes de `sensor_msgs/msg/Range`:**

```bash
ros2 interface show sensor_msgs/msg/Range --no-comments
```

Las constantes son las líneas con `=`:

```text
uint8 ULTRASOUND=0
uint8 INFRARED=1
```

Por eso el ejemplo del módulo 1.3 escribe `Range.ULTRASOUND` (Python) o `sensor_msgs::msg::Range::ULTRASOUND` (C++), y no un `0`.

**3. Publicar un `Obstacle` a mano:**

```bash
ros2 run m1_4_interfaces_py obstacle_logger           # terminal 1
ros2 interface proto curso_interfaces/msg/Obstacle    # terminal 2: plantilla
ros2 topic pub --once /obstacles curso_interfaces/msg/Obstacle \
  "{sensor_id: 'front_left', distance: 0.15, angle: 0.4, level: 2}"
```

Salida de `obstacle_logger`:

```text
[INFO] [1797710978.204677236] [obstacle_logger]: Escuchando /obstacles
[ERROR] [1797710979.973262208] [obstacle_logger]: [DANGER] front_left: 0.15 m a 0.40 rad
```

En YAML no se pueden usar los nombres de las constantes: hay que escribir su valor (`level: 2`). Los campos que no indicas (aquí, `header`) toman su valor por defecto.

## Ejercicio 2

**Mensaje `BatteryStatus`.** La propuesta está en [`soluciones_interfaces/msg/BatteryStatus.msg`](../../../ros2_ws/src/soluciones/soluciones_interfaces/msg/BatteryStatus.msg):

```text
uint8 HEALTH_GOOD=0
uint8 HEALTH_LOW=1          # por debajo del 20 %
uint8 HEALTH_CRITICAL=2     # por debajo del 5 %

std_msgs/Header header
float32 voltage             # tensión [V]
float32 percentage          # carga restante (0-100)
bool is_charging            # true si está conectada al cargador
uint8 health                # una de las constantes HEALTH_*
```

Decisiones de diseño:

- **Cabecera**: el instante de la medida permite sincronizarla con otros datos o detectar lecturas antiguas.
- **Constantes para la salud** en lugar de un `string` («low», «LOW», «Low»…): comparar enteros es más rápido y sin ambigüedades.
- **Unidades en los comentarios** (V, %).
- ¿Por qué no `sensor_msgs/msg/BatteryState`? Existe y es el estándar para baterías reales: tiene `voltage`, `percentage` (de 0 a 1), `power_supply_status`, `power_supply_health`, etc. En un robot real conviene usarlo. El ejercicio crea uno propio para practicar el proceso completo. Compara ambos con `ros2 interface show sensor_msgs/msg/BatteryState`.

El paquete `soluciones_interfaces` sigue la misma estructura que `curso_interfaces`: `rosidl_generate_interfaces(... DEPENDENCIES std_msgs)` en el [`CMakeLists.txt`](../../../ros2_ws/src/soluciones/soluciones_interfaces/CMakeLists.txt), y `member_of_group` en el [`package.xml`](../../../ros2_ws/src/soluciones/soluciones_interfaces/package.xml).

**Nodos:** [`m1_4_ej2_battery_py`](../../../ros2_ws/src/soluciones/m1_4_ej2_battery_py/) y [`m1_4_ej2_battery_cpp`](../../../ros2_ws/src/soluciones/m1_4_ej2_battery_cpp/). La batería se descarga un 2 % por segundo desde el 25 %. Al llegar a 0 % se carga un 5 % por segundo hasta el 100 %, y vuelta a empezar.

```python
from soluciones_interfaces.msg import BatteryStatus

def health_for(percentage: float) -> int:
    if percentage < 5.0:
        return BatteryStatus.HEALTH_CRITICAL
    if percentage < 20.0:
        return BatteryStatus.HEALTH_LOW
    return BatteryStatus.HEALTH_GOOD
...
msg = BatteryStatus()
msg.header.stamp = self.get_clock().now().to_msg()
msg.percentage = self.percentage_
msg.voltage = EMPTY_VOLTAGE + (FULL_VOLTAGE - EMPTY_VOLTAGE) * self.percentage_ / 100.0
msg.is_charging = self.is_charging_
msg.health = health_for(self.percentage_)
self.publisher_.publish(msg)
```

```cpp
#include "soluciones_interfaces/msg/battery_status.hpp"
using soluciones_interfaces::msg::BatteryStatus;
...
BatteryStatus msg;
msg.header.stamp = this->now();
msg.percentage = percentage_;
msg.voltage = kEmptyVoltage + (kFullVoltage - kEmptyVoltage) * percentage_ / 100.0F;
msg.is_charging = is_charging_;
msg.health = health_for(percentage_);
publisher_->publish(msg);
```

En el `CMakeLists.txt` de C++: `find_package(soluciones_interfaces REQUIRED)` y `target_link_libraries(battery_monitor ${rclcpp_TARGETS} ${soluciones_interfaces_TARGETS})`.

```bash
colcon build --symlink-install --packages-up-to m1_4_ej2_battery_py m1_4_ej2_battery_cpp
source install/setup.bash
ros2 run m1_4_ej2_battery_py battery_monitor      # o m1_4_ej2_battery_cpp
ros2 topic echo /battery_status                   # en otra terminal
```

Salida (Python y C++ coinciden):

```text
[INFO] [1797710467.732806485] [battery_monitor]: Publicando soluciones_interfaces/msg/BatteryStatus en /battery_status
[INFO] [1797710468.730454385] [battery_monitor]:  23.0 % | 10.98 V | descargando | GOOD
[INFO] [1797710469.729500145] [battery_monitor]:  21.0 % | 10.94 V | descargando | GOOD
[INFO] [1797710470.729683115] [battery_monitor]:  19.0 % | 10.90 V | descargando | LOW
...
[INFO] [1797710477.729312526] [battery_monitor]:   5.0 % | 10.61 V | descargando | LOW
[INFO] [1797710478.729273872] [battery_monitor]:   3.0 % | 10.56 V | descargando | CRITICAL
[INFO] [1797710479.729363567] [battery_monitor]:   1.0 % | 10.52 V | descargando | CRITICAL
[INFO] [1797710480.729301391] [battery_monitor]:   0.0 % | 10.50 V | cargando | CRITICAL
```

(Puede haber diferencias de una centésima en la tensión entre Python y C++: Python calcula en `float64` y C++ en `float`).

## Ejercicio 3

**Las interfaces de tu robot (propuesta).** No hay una única respuesta correcta. Esta es una propuesta razonada.

**a) Todos los obstáculos de un instante.** Un mensaje con un array de `Obstacle` y una cabecera común:

```text
# ObstacleArray.msg
std_msgs/Header header          # instante en que se fusionaron las detecciones
curso_interfaces/Obstacle[] obstacles
```

- Un solo mensaje por instante garantiza que el consumidor ve un conjunto **coherente** (todas las detecciones del mismo ciclo), en vez de N mensajes sueltos que podrían llegar mezclados.
- Para un número máximo conocido se puede acotar (`Obstacle[<=32] obstacles`), lo que permite reservar memoria de antemano.
- Antes de crearlo, revisa los estándares: para detecciones de visión existe `vision_msgs` (`Detection3DArray`), y para nubes de puntos, `sensor_msgs/msg/PointCloud2`.

**b) Pedir los obstáculos dentro de un radio.** Es una petición con respuesta, así que es un **servicio**:

```text
# GetObstaclesInRadius.srv
geometry_msgs/Point center      # centro de la búsqueda (frame del mapa) [m]
float32 radius                  # radio [m]
---
curso_interfaces/Obstacle[] obstacles
bool success
string message
```

**c) Aparcar en la estación de carga.** Es una tarea larga, con progreso y cancelable, así que es una **acción**:

```text
# Dock.action
string dock_id                  # estación (si hay varias)
---
bool success
string message
float32 total_time              # [s]
---
uint8 PHASE_APPROACH=0
uint8 PHASE_ALIGN=1
uint8 PHASE_CONTACT=2
uint8 phase
float32 distance_remaining      # [m]
```

Nav2 ya define acciones similares (por ejemplo, `nav2_msgs/action/DockRobot`). En un robot real, antes de inventar, compruébalo en [index.ros.org](https://index.ros.org/): reutilizar una interfaz estándar te da gratis herramientas, documentación y compatibilidad.

**Dónde colocarlas:** en un paquete `mi_robot_interfaces` (`ament_cmake`), con `DEPENDENCIES std_msgs geometry_msgs curso_interfaces`, y con esas tres dependencias también en el `package.xml`.

## Para saber más

- [Referencias del módulo «1.4 Interfaces propias»](../1_4_interfaces.md#8-para-saber-más)
- [Especificación de interfaces (tipos, arrays, constantes)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Interface-specifications.html)
- [Crear interfaces propias (tutorial)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Custom-ROS2-Interfaces.html)

[⬅ Volver al módulo 1.4](../1_4_interfaces.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)
