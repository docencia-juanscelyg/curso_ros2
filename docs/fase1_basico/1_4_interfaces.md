# 1.4 Interfaces propias

[⬅ Anterior](1_3_topics.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_5_servicios.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Sintaxis de `.msg`, `.srv` y `.action`](#21-sintaxis-de-msg-srv-y-action)
  - [2.2 Qué ocurre al compilar: rosidl](#22-qué-ocurre-al-compilar-rosidl)
  - [2.3 Por qué un paquete de interfaces separado](#23-por-qué-un-paquete-de-interfaces-separado)
  - [2.4 El paquete `curso_interfaces`](#24-el-paquete-curso_interfaces)
  - [2.5 Cuándo crear una interfaz propia y cuándo no](#25-cuándo-crear-una-interfaz-propia-y-cuándo-no)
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

- Escribir archivos `.msg`, `.srv` y `.action` con tipos primitivos, mensajes anidados, arrays y constantes.
- Explicar qué genera `rosidl` a partir de esos archivos y por qué las interfaces viven en un paquete `ament_cmake` propio.
- Configurar el `package.xml` y el `CMakeLists.txt` de un paquete de interfaces (incluido `member_of_group`).
- Usar una interfaz propia desde un nodo Python y desde un nodo C++ (importación, cabecera y enlazado).
- Inspeccionar interfaces con `ros2 interface list | show | package | proto`.

## 1. El problema

El sensor de distancia del módulo 1.3 ya publica lecturas, pero el resto del robot necesita algo más elaborado: un **obstáculo** con la distancia, el ángulo, el sensor que lo detectó y un **nivel de gravedad** (informativo, aviso o peligro). Ningún mensaje estándar tiene esos campos. La tentación es meterlo todo en un `std_msgs/msg/Float32MultiArray` (`[distancia, ángulo, nivel]`) o en un `String` con formato propio. Funciona… hasta que alguien cambia el orden de los campos, olvida que el nivel `2` significa «peligro» o lee el ángulo en grados en vez de en radianes. Nada de eso da un error: solo comportamientos incorrectos.

```mermaid
flowchart LR
    D[obstacle_detector] -->|"[0.25, 0.0, 2.0]"| T(["/obstacles<br/>std_msgs/msg/Float32MultiArray"])
    T --> A["frenado<br/>lee data[0] como distancia"]
    T --> B["logger<br/>lee data[1] como distancia"]
    B --> X[Error silencioso:<br/>el contrato solo existe<br/>en la cabeza de cada autor]
    class D,A,B rosnode
    class T topic
    class X bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 permite definir **interfaces propias** en archivos de texto muy sencillos:

| Archivo | Para qué | Partes |
|---|---|---|
| `.msg` | Mensajes de [topics](1_3_topics.md) | Lista de campos |
| `.srv` | [Servicios](1_5_servicios.md) | Petición `---` respuesta |
| `.action` | [Acciones](1_6_acciones.md) | Objetivo `---` resultado `---` feedback |

La interfaz es el **contrato** entre nodos: nombres, tipos, unidades y significado de cada campo. A partir de ella, ROS 2 **genera el código** para cada lenguaje, de modo que un nodo en Python y otro en C++ intercambian exactamente la misma estructura, y el compilador (o el tipado de Python) te avisa si te equivocas de campo. Consulta la [especificación de interfaces](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Interface-specifications.html).

### 2.1 Sintaxis de `.msg`, `.srv` y `.action`

El mensaje del ejemplo, [`curso_interfaces/msg/Obstacle.msg`](../../ros2_ws/src/curso_interfaces/msg/Obstacle.msg):

```text
# Constantes: "tipo NOMBRE=valor"
uint8 LEVEL_INFO=0
uint8 LEVEL_WARNING=1
uint8 LEVEL_DANGER=2

std_msgs/Header header   # mensaje anidado (otro paquete)
string sensor_id         # tipo primitivo
float32 distance         # [m]
float32 angle            # [rad]: 0 = de frente, positivo hacia la izquierda (REP 103)
uint8 level              # una de las constantes LEVEL_*
```

Reglas básicas:

- Cada línea es `tipo nombre`. Los **nombres de campo** van en minúsculas con guiones bajos (`sensor_id`). Los **nombres de archivo** van en *CamelCase* (`Obstacle.msg`, `PatrolStatus.msg`).
- Las **constantes** (`tipo NOMBRE=valor`, en mayúsculas) no ocupan espacio en el mensaje: evitan números mágicos en el código (`Obstacle.LEVEL_DANGER` en lugar de `2`).
- Los **comentarios** (`#`) forman parte de la documentación: `ros2 interface show` los muestra. Escribe siempre las **unidades** (las del [REP 103](https://reps.openrobotics.org/rep-0103/): metros, radianes, segundos).
- Un campo puede ser **otro mensaje** (`std_msgs/Header`, `geometry_msgs/Point`) o un **array**: `float32[] values` (dinámico), `float32[3] rgb` (fijo) o `Obstacle[<=10] nearest` (dinámico con un máximo de 10).
- Se admiten valores por defecto: `uint8 level 0`.

Tipos primitivos más usados y su equivalente en cada lenguaje:

| Tipo en `.msg` | C++ | Python |
|---|---|---|
| `bool` | `bool` | `bool` |
| `int32`, `int64`, `uint8`… | `int32_t`, `int64_t`, `uint8_t`… | `int` |
| `float32` / `float64` | `float` / `double` | `float` |
| `string` | `std::string` | `str` |
| `T[]` | `std::vector<T>` | `list` (secuencia) |
| `T[N]` | `std::array<T, N>` | `list` de longitud N |

Un **servicio** ([`GetWaypoint.srv`](../../ros2_ws/src/curso_interfaces/srv/GetWaypoint.srv), módulo 1.5) separa la petición y la respuesta con `---`:

```text
string name                    # petición
---
bool found                     # respuesta
geometry_msgs/Point position
string message
```

Una **acción** ([`ChargeBattery.action`](../../ros2_ws/src/curso_interfaces/action/ChargeBattery.action), módulo 1.6) tiene tres partes:

```text
float32 target_percentage      # objetivo
---
float32 final_percentage       # resultado
float32 elapsed_seconds
---
float32 current_percentage     # feedback
```

### 2.2 Qué ocurre al compilar: rosidl

Al compilar el paquete de interfaces, `rosidl` (a través de [`rosidl_default_generators`](https://index.ros.org/p/rosidl_default_generators/)) convierte cada archivo en una descripción intermedia `.idl` y, a partir de ella, genera el código de cada lenguaje y el soporte de serialización (*typesupport*) para el middleware.

```mermaid
graph TD
    MSG[("Obstacle.msg")] --> IDL[("Obstacle.idl<br/>(formato intermedio)")]
    IDL --> GC["C: obstacle.h"]
    IDL --> GCPP["C++: curso_interfaces/msg/obstacle.hpp<br/>clase curso_interfaces::msg::Obstacle"]
    IDL --> GPY["Python: curso_interfaces.msg.Obstacle"]
    IDL --> TS["typesupport: serialización<br/>para DDS / Zenoh"]
    GCPP --> NCPP[obstacle_detector C++]
    GPY --> NPY[obstacle_detector Python]
    TS --> MW[(Middleware)]
    class MSG,IDL param
    class GC,GCPP,GPY,TS tool
    class NCPP,NPY rosnode
    class MW hw
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

Todo eso queda instalado en `install/curso_interfaces/`: las cabeceras en `include/`, el módulo Python en `lib/python3.14/site-packages/` y los `.msg`/`.idl` originales en `share/curso_interfaces/`, que es de donde los lee `ros2 interface show`.

### 2.3 Por qué un paquete de interfaces separado

- **Solo `ament_cmake` puede generar interfaces.** `rosidl_generate_interfaces()` es una función de CMake, así que un paquete `ament_python` no puede generarlas. Por eso, aunque todos tus nodos sean Python, las interfaces van en un paquete `ament_cmake`.
- **Dependencias mínimas.** Quien solo necesita el mensaje (un nodo de otro equipo, una herramienta de análisis, un `rosbag2`) depende de un paquete ligero, no de todo tu código.
- **Un único contrato.** Los paquetes Python y C++ (y los de las soluciones y el proyecto) usan la misma definición. Si cambia, se recompila y todos lo ven.

```mermaid
flowchart TD
    CI[(curso_interfaces)]
    CI --> M14P[m1_4_interfaces_py]
    CI --> M14C[m1_4_interfaces_cpp]
    CI --> M15["m1_5_services_py / _cpp<br/>(GetWaypoint)"]
    CI --> M16["m1_6_actions_py / _cpp<br/>(ChargeBattery)"]
    CI --> P1["P1 tortuga patrullera<br/>(GoTo, PatrolStatus)"]
    SI[(soluciones_interfaces)] --> E14["m1_4_ej2_battery_py / _cpp<br/>(BatteryStatus)"]
    SI --> E16["m1_6_ej1 cuenta atrás<br/>(Countdown)"]
    class CI,SI param
    class M14P,M14C,M15,M16,P1,E14,E16 rosnode
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
```

### 2.4 El paquete `curso_interfaces`

```text
curso_interfaces/
├── package.xml
├── CMakeLists.txt
├── msg/
│   ├── Obstacle.msg          ← este módulo
│   └── PatrolStatus.msg      ← proyecto P1
├── srv/
│   └── GetWaypoint.srv       ← módulo 1.5
└── action/
    ├── ChargeBattery.action  ← módulo 1.6
    └── GoTo.action           ← módulo 1.6 (reto) y P1
```

[`package.xml`](../../ros2_ws/src/curso_interfaces/package.xml) (lo esencial):

```xml
<buildtool_depend>ament_cmake</buildtool_depend>
<!-- Generador de código: solo hace falta al compilar -->
<buildtool_depend>rosidl_default_generators</buildtool_depend>

<!-- Paquetes de los tipos anidados (Header, Point, Time) -->
<depend>builtin_interfaces</depend>
<depend>geometry_msgs</depend>
<depend>std_msgs</depend>

<!-- Bibliotecas que el código generado necesita al ejecutarse -->
<exec_depend>rosidl_default_runtime</exec_depend>

<!-- OBLIGATORIO: identifica el paquete como paquete de interfaces -->
<member_of_group>rosidl_interface_packages</member_of_group>
```

`member_of_group` es la etiqueta que suele olvidarse: sin ella, CMake se detiene con `Packages installing interfaces must include '<member_of_group>rosidl_interface_packages</member_of_group>' in their package.xml`.

[`CMakeLists.txt`](../../ros2_ws/src/curso_interfaces/CMakeLists.txt) (lo esencial):

```cmake
find_package(rosidl_default_generators REQUIRED)
find_package(builtin_interfaces REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/Obstacle.msg"
  "msg/PatrolStatus.msg"
  "srv/GetWaypoint.srv"
  "action/ChargeBattery.action"
  "action/GoTo.action"
  DEPENDENCIES builtin_interfaces geometry_msgs std_msgs   # paquetes de los tipos anidados
)

ament_export_dependencies(rosidl_default_runtime)
```

Cada tipo anidado debe aparecer en **tres sitios**: en el archivo de la interfaz (`std_msgs/Header`), en `DEPENDENCIES` y en el `package.xml`.

> **Novedad de Rolling: `rosidl_auto_generate_interfaces()`.** Rolling incluye una macro que descubre sola los archivos de `msg/`, `srv/` y `action/` y toma las dependencias del `package.xml`. El curso usa la forma explícita (`rosidl_generate_interfaces`), que funciona en todas las distribuciones y deja claro qué se genera. Si quieres probar la nueva, consulta su documentación en `/opt/ros/rolling/share/rosidl_cmake/cmake/rosidl_auto_generate_interfaces.cmake`.

### 2.5 Cuándo crear una interfaz propia y cuándo no

- ✅ **Créala** cuando ningún tipo estándar describe tus datos con el significado correcto (como `Obstacle` con su nivel).
- ❌ **No la crees** si existe un tipo estándar equivalente: para una distancia, `sensor_msgs/msg/Range`; para una velocidad, `geometry_msgs/msg/Twist`; para una pose, `geometry_msgs/msg/PoseStamped`. Las herramientas (RViz, `rqt_plot`, Nav2…) solo entienden los tipos estándar.
- ❌ **No uses** `String` con JSON ni `Float32MultiArray` como «contenedor genérico»: pierdes el contrato, la documentación y las comprobaciones de tipo.
- ⚠️ **Cambiar una interfaz rompe la compatibilidad**: los nodos compilados con la versión antigua y los compilados con la nueva ya no comparten el mismo tipo. Cada tipo tiene un *hash* (`Topic type hash: RIHS01_...` en `ros2 topic info -v`) que permite detectarlo. Diseña con cuidado los mensajes que van a compartir otros equipos y recompila todo lo que los use.

## 3. Ejemplo guiado

Dos nodos que usan `curso_interfaces/msg/Obstacle` y se alimentan del `range_sensor` del módulo 1.3:

```mermaid
flowchart LR
    S["range_sensor<br/>(m1_3_topics)"] --> R(["/range<br/>sensor_msgs/msg/Range"])
    R --> D[obstacle_detector]
    D --> O(["/obstacles<br/>curso_interfaces/msg/Obstacle"])
    O --> L[obstacle_logger]
    class S,D,L rosnode
    class R,O topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

- `obstacle_detector` convierte cada `Range` en un `Obstacle`, con el nivel según la distancia: `< 0.3 m` → `LEVEL_DANGER`, `< 0.8 m` → `LEVEL_WARNING` y, si no, `LEVEL_INFO`. Solo escribe en el log los **cambios** de nivel.
- `obstacle_logger` escribe cada obstáculo con la severidad de log adecuada: `ERROR` para peligro, `WARN` para aviso e `INFO` para informativo.

`range_sensor` pertenece a otro paquete (`m1_3_topics_py` o `_cpp`). No hay dependencia de compilación entre ambos: solo comparten el topic `/range` en tiempo de ejecución.

### 3.1 Python

Código completo en [`ros2_ws/src/m1_4_interfaces_py`](../../ros2_ws/src/m1_4_interfaces_py/).

```text
m1_4_interfaces_py/
├── package.xml                 ← depend: rclpy, sensor_msgs, curso_interfaces
├── setup.py                    ← entry_points: obstacle_detector, obstacle_logger
├── m1_4_interfaces_py/
│   ├── obstacle_detector.py
│   └── obstacle_logger.py
└── ...
```

La interfaz se importa como cualquier módulo de Python, con el patrón `<paquete>.msg`, `<paquete>.srv` o `<paquete>.action` ([`obstacle_detector.py`](../../ros2_ws/src/m1_4_interfaces_py/m1_4_interfaces_py/obstacle_detector.py)):

```python
from curso_interfaces.msg import Obstacle

def classify(distance: float) -> int:
    if distance < DANGER_DISTANCE:
        return Obstacle.LEVEL_DANGER       # constante del .msg
    if distance < WARNING_DISTANCE:
        return Obstacle.LEVEL_WARNING
    return Obstacle.LEVEL_INFO

class ObstacleDetector(Node):
    ...
    def range_callback(self, msg: Range) -> None:
        obstacle = Obstacle()
        obstacle.header = msg.header        # se conserva el instante y el frame de la medida
        obstacle.sensor_id = msg.header.frame_id
        obstacle.distance = msg.range
        obstacle.angle = 0.0
        obstacle.level = classify(msg.range)
        self.publisher_.publish(obstacle)
```

> **Comprobación de tipos en Python (Rolling).** Por rendimiento, los mensajes de Python **no comprueban** el tipo ni el rango de los campos al asignarlos. `obstacle.level = 2.0` (un `float` en un `uint8`) no da error al asignarlo, pero al publicar **el proceso aborta** con `Assertion 'PyLong_Check(field)' failed`. Mientras desarrollas, ejecuta tus nodos con `ROS_PYTHON_CHECK_FIELDS=1`: el error aparece en la línea exacta de la asignación (`AssertionError: The 'level' field must be of type 'int'`).

En [`obstacle_logger.py`](../../ros2_ws/src/m1_4_interfaces_py/m1_4_interfaces_py/obstacle_logger.py), las constantes también sirven para comparar:

```python
if msg.level == Obstacle.LEVEL_DANGER:
    self.get_logger().error(text)
elif msg.level == Obstacle.LEVEL_WARNING:
    self.get_logger().warning(text)
else:
    self.get_logger().info(text)
```

En [`package.xml`](../../ros2_ws/src/m1_4_interfaces_py/package.xml) basta con declarar el paquete de interfaces como cualquier otra dependencia:

```xml
<depend>rclpy</depend>
<depend>sensor_msgs</depend>
<depend>curso_interfaces</depend>
```

Ese `<depend>` hace dos cosas: le dice a **colcon** que compile `curso_interfaces` antes que este paquete, y le dice a **rosdep** que no hace falta instalar nada (es un paquete del propio workspace).

**Compilar y ejecutar:**

```bash
colcon build --symlink-install --packages-up-to m1_4_interfaces_py m1_3_topics_py
source install/setup.bash
ros2 run m1_3_topics_py range_sensor            # terminal 1
ros2 run m1_4_interfaces_py obstacle_detector   # terminal 2
ros2 run m1_4_interfaces_py obstacle_logger     # terminal 3
```

`--packages-up-to` compila los paquetes indicados **y todas sus dependencias del workspace**, `curso_interfaces` incluido.

**Salida esperada** de `obstacle_detector`:

```text
[INFO] [1797710505.130710539] [obstacle_detector]: Convirtiendo /range en curso_interfaces/msg/Obstacle en /obstacles
[INFO] [1797710505.308326117] [obstacle_detector]: Nivel 0 a 1.43 m
[INFO] [1797710510.310270619] [obstacle_detector]: Nivel 1 a 0.77 m
[INFO] [1797710511.510381786] [obstacle_detector]: Nivel 2 a 0.29 m
[INFO] [1797710513.110365210] [obstacle_detector]: Nivel 1 a 0.34 m
```

De `obstacle_logger` (fragmento):

```text
[INFO] [1797710505.134320689] [obstacle_logger]: Escuchando /obstacles
[INFO] [1797710505.309049366] [obstacle_logger]: [INFO] range_link: 1.43 m a 0.00 rad
[WARN] [1797710510.310969273] [obstacle_logger]: [WARNING] range_link: 0.77 m a 0.00 rad
[WARN] [1797710511.310864462] [obstacle_logger]: [WARNING] range_link: 0.34 m a 0.00 rad
[ERROR] [1797710511.511158740] [obstacle_logger]: [DANGER] range_link: 0.29 m a 0.00 rad
[ERROR] [1797710511.710969465] [obstacle_logger]: [DANGER] range_link: 0.24 m a 0.00 rad
```

### 3.2 C++

Código completo en [`ros2_ws/src/m1_4_interfaces_cpp`](../../ros2_ws/src/m1_4_interfaces_cpp/).

```text
m1_4_interfaces_cpp/
├── package.xml            ← depend: rclcpp, sensor_msgs, curso_interfaces
├── CMakeLists.txt
└── src/
    ├── obstacle_detector.cpp
    └── obstacle_logger.cpp
```

La cabecera generada se llama como el archivo de la interfaz, pero en *snake_case*: `Obstacle.msg` → `curso_interfaces/msg/obstacle.hpp`; `PatrolStatus.msg` → `curso_interfaces/msg/patrol_status.hpp`. La clase vive en el espacio de nombres `<paquete>::msg` ([`obstacle_detector.cpp`](../../ros2_ws/src/m1_4_interfaces_cpp/src/obstacle_detector.cpp)):

```cpp
#include "curso_interfaces/msg/obstacle.hpp"

using curso_interfaces::msg::Obstacle;

uint8_t classify(float distance)
{
  if (distance < kDangerDistance) {
    return Obstacle::LEVEL_DANGER;      // las constantes son miembros estáticos
  }
  ...
}

void range_callback(const sensor_msgs::msg::Range & msg)
{
  Obstacle obstacle;
  obstacle.header = msg.header;
  obstacle.sensor_id = msg.header.frame_id;   // string del .msg = std::string
  obstacle.distance = msg.range;
  obstacle.angle = 0.0F;
  obstacle.level = classify(msg.range);
  publisher_->publish(obstacle);
  ...
}
```

En C++, los errores de tipo los detecta el **compilador**: asignar un `std::string` a `obstacle.distance` no compila.

[`CMakeLists.txt`](../../ros2_ws/src/m1_4_interfaces_cpp/CMakeLists.txt): el paquete de interfaces se busca y se enlaza **exactamente igual** que cualquier paquete de mensajes estándar:

```cmake
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(curso_interfaces REQUIRED)

add_executable(obstacle_detector src/obstacle_detector.cpp)
target_compile_features(obstacle_detector PUBLIC c_std_17 cxx_std_20)
target_link_libraries(obstacle_detector
  ${rclcpp_TARGETS} ${sensor_msgs_TARGETS} ${curso_interfaces_TARGETS})
```

`${curso_interfaces_TARGETS}` contiene los *targets* que `rosidl` exportó (código C++, *typesupport*…), así que no hace falta nada específico de interfaces en este paquete.

**Compilar y ejecutar:**

```bash
colcon build --symlink-install --packages-up-to m1_4_interfaces_cpp m1_3_topics_cpp --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
source install/setup.bash
ros2 run m1_3_topics_cpp range_sensor            # terminal 1
ros2 run m1_4_interfaces_cpp obstacle_detector   # terminal 2
ros2 run m1_4_interfaces_cpp obstacle_logger     # terminal 3
```

**Salida esperada** (la misma que en Python):

```text
[INFO] [1797710521.423768829] [obstacle_detector]: Convirtiendo /range en curso_interfaces/msg/Obstacle en /obstacles
[INFO] [1797710521.507128615] [obstacle_detector]: Nivel 0 a 1.32 m
[INFO] [1797710526.706831972] [obstacle_detector]: Nivel 1 a 0.77 m
[INFO] [1797710527.906887050] [obstacle_detector]: Nivel 2 a 0.29 m
[INFO] [1797710529.506792122] [obstacle_detector]: Nivel 1 a 0.34 m
```

```text
[INFO] [1797710521.425628725] [obstacle_logger]: Escuchando /obstacles
[INFO] [1797710521.507462233] [obstacle_logger]: [INFO] range_link: 1.32 m a 0.00 rad
[WARN] [1797710526.707069286] [obstacle_logger]: [WARNING] range_link: 0.77 m a 0.00 rad
[ERROR] [1797710527.907229973] [obstacle_logger]: [DANGER] range_link: 0.29 m a 0.00 rad
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Importar | `from curso_interfaces.msg import Obstacle` | `#include "curso_interfaces/msg/obstacle.hpp"` |
| Nombre del tipo | `Obstacle` | `curso_interfaces::msg::Obstacle` |
| Constantes | `Obstacle.LEVEL_DANGER` | `Obstacle::LEVEL_DANGER` |
| `string` | `str` | `std::string` (`.c_str()` para las macros de log) |
| `float32` | `float` | `float` (`0.0F`) |
| Dependencia | `<depend>curso_interfaces</depend>` | `<depend>` + `find_package` + `${curso_interfaces_TARGETS}` |
| Error de tipo en un campo | Aborta al publicar (o `AssertionError` con `ROS_PYTHON_CHECK_FIELDS=1`) | Error de compilación |

## 4. Inspección y depuración

**Listar las interfaces disponibles** (todas las del sistema y las de tu workspace):

```bash
ros2 interface list | grep -E 'curso|soluciones'
```

```text
    curso_interfaces/msg/Obstacle
    curso_interfaces/msg/PatrolStatus
    soluciones_interfaces/msg/BatteryStatus
    curso_interfaces/srv/GetWaypoint
    curso_interfaces/action/ChargeBattery
    curso_interfaces/action/GoTo
    soluciones_interfaces/action/Countdown
```

**Ver las interfaces de un paquete:**

```bash
ros2 interface package curso_interfaces
```

```text
curso_interfaces/action/GoTo
curso_interfaces/msg/PatrolStatus
curso_interfaces/srv/GetWaypoint
curso_interfaces/action/ChargeBattery
curso_interfaces/msg/Obstacle
```

**Ver la definición, con los mensajes anidados expandidos:**

```bash
ros2 interface show curso_interfaces/msg/Obstacle
```

```text
...
uint8 LEVEL_INFO=0
uint8 LEVEL_WARNING=1
uint8 LEVEL_DANGER=2

std_msgs/Header header   # instante de la medida y frame del sensor
	builtin_interfaces/Time stamp
		int32 sec
		uint32 nanosec
	string frame_id
string sensor_id         # identificador del sensor que lo detectó
float32 distance         # distancia al obstáculo [m]
float32 angle            # ángulo [rad]: 0 = de frente, positivo hacia la izquierda (REP 103)
uint8 level              # gravedad: una de las constantes LEVEL_*
```

**Obtener una plantilla YAML** para `ros2 topic pub`:

```bash
ros2 interface proto curso_interfaces/msg/Obstacle
```

```text
"header:
  stamp:
    sec: 0
    nanosec: 0
  frame_id: ''
sensor_id: ''
distance: 0.0
angle: 0.0
level: 0
"
```

**Ver los obstáculos publicados:**

```bash
ros2 topic echo /obstacles --once
```

```text
header:
  stamp:
    sec: 1797710509
    nanosec: 308204983
  frame_id: range_link
sensor_id: range_link
distance: 1.32330322265625
angle: 0.0
level: 0
---
```

![rqt_graph con range_sensor, obstacle_detector y obstacle_logger](assets/1_4_rqt_graph.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| CMake se detiene con `Packages installing interfaces must include '<member_of_group>rosidl_interface_packages</member_of_group>' in their package.xml` | Falta esa etiqueta | Añádela al `package.xml` |
| Al generar: `... interface '...' contains an unknown field type: std_msgs/Header header` | El tipo anidado no está en `DEPENDENCIES` ni en `package.xml` | Decláralo en los tres sitios: interfaz, `DEPENDENCIES` y `<depend>` |
| `ModuleNotFoundError: No module named 'curso_interfaces'` | No se ha compilado el paquete de interfaces o no se ha activado el workspace | `colcon build --packages-up-to <tu_paquete>` y `source install/setup.bash` |
| `fatal error: curso_interfaces/msg/Obstacle.hpp: No such file or directory` | La cabecera generada está en *snake_case* | `#include "curso_interfaces/msg/obstacle.hpp"` |
| Error de enlazado `undefined reference to ...rosidl_typesupport...` | No se enlazó con los targets del paquete de interfaces | `target_link_libraries(<exe> ${curso_interfaces_TARGETS})` |
| El nodo Python aborta al publicar: `Assertion 'PyLong_Check(field)' failed` | Valor de tipo incorrecto en un campo (p. ej. `float` en `uint8`) | Corrige el tipo. Para localizarlo, ejecuta con `ROS_PYTHON_CHECK_FIELDS=1` |
| Error al generar por un nombre de campo | Nombres con mayúsculas, que empiezan por número o con doble guion bajo | Campos en `snake_case` y archivos en `CamelCase` |
| Tras cambiar el `.msg`, un nodo antiguo no recibe nada o recibe datos incoherentes | El tipo cambió (`Topic type hash` distinto en `ros2 topic info -v`) y ese nodo usa la versión antigua | Recompila todos los paquetes que usan la interfaz (`--packages-above curso_interfaces`) |
| `ros2 interface show` no encuentra la interfaz | Terminal sin `source install/setup.bash` | Activa el workspace |

## 6. Ejercicios

Las soluciones están en [soluciones/1_4_interfaces.md](soluciones/1_4_interfaces.md).

**Ejercicio 1: explorar interfaces.** Usando solo la CLI:

1. ¿Cuántas interfaces hay instaladas en tu sistema? ¿Cuántas son servicios?
2. Muestra la definición de `sensor_msgs/msg/Range` y localiza sus constantes.
3. Usa `ros2 interface proto` para obtener una plantilla y publica a mano un `Obstacle` de nivel `DANGER` en `/obstacles` mientras `obstacle_logger` está en marcha.

<details><summary>Pista</summary>

`ros2 interface list --only-srvs`, `ros2 interface show` y `ros2 topic pub --once /obstacles curso_interfaces/msg/Obstacle "{...}"`. Recuerda que necesitas el workspace activado en la terminal desde la que publicas.

</details>

[Ver solución](soluciones/1_4_interfaces.md#ejercicio-1)

**Ejercicio 2: mensaje `BatteryStatus`.** Diseña un mensaje que describa el estado de la batería de un robot: tensión, porcentaje, si está cargando y una «salud» con tres niveles (buena, baja < 20 %, crítica < 5 %). Después escribe un nodo `battery_monitor` (en Python y en C++) que lo publique en `/battery_status` a 1 Hz simulando la descarga y la carga.

<details><summary>Pista</summary>

Usa constantes para la salud y una cabecera `std_msgs/Header`. El paquete `soluciones_interfaces` ya contiene la propuesta de solución: diseña tu mensaje antes de mirarla y compáralo después. Comprueba el resultado con `ros2 interface show` y `ros2 topic echo /battery_status`.

</details>

[Ver solución](soluciones/1_4_interfaces.md#ejercicio-2)

**Ejercicio 3 (reto abierto): las interfaces de tu robot.** Un robot real tiene varios sensores de distancia. Diseña (solo los archivos, en papel o en un `.md`) las interfaces que usarías para:

- publicar en un único mensaje **todos** los obstáculos detectados en un instante;
- pedir al sistema de percepción la lista de obstáculos dentro de un radio;
- una acción de «aparcar en la estación de carga».

Justifica qué reutilizas de los paquetes estándar y qué defines tú.

<details><summary>Pista</summary>

Un mensaje puede contener un array de otro mensaje (`Obstacle[] obstacles`). Antes de inventar, busca en [index.ros.org](https://index.ros.org/) si ya existe algo parecido (por ejemplo, en `vision_msgs` o en `nav2_msgs`).

</details>

[Ver solución propuesta](soluciones/1_4_interfaces.md#ejercicio-3)

## 7. Resumen

- Las **interfaces propias** (`.msg`, `.srv`, `.action`) son el contrato entre nodos: campos, tipos, unidades y constantes, documentados con comentarios.
- `rosidl` genera a partir de ellas el código C, C++ y Python y el soporte de serialización del middleware.
- Las interfaces van en un **paquete `ament_cmake` propio** con `rosidl_default_generators`, `rosidl_default_runtime` y `<member_of_group>rosidl_interface_packages</member_of_group>`.
- Cada tipo anidado se declara en la interfaz, en `DEPENDENCIES` y en el `package.xml`.
- En Python: `from pkg.msg import Tipo`. En C++: `#include "pkg/msg/tipo_snake.hpp"` y enlazar con `${pkg_TARGETS}`.
- En Rolling, Python no comprueba los tipos de los campos por defecto: usa `ROS_PYTHON_CHECK_FIELDS=1` al desarrollar.
- Reutiliza los tipos estándar siempre que puedas y crea interfaces propias solo cuando aportan significado.

## 8. Para saber más

- [Especificación de interfaces (tipos, arrays, constantes)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Interface-specifications.html)
- [Crear interfaces propias (tutorial)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Custom-ROS2-Interfaces.html)
- [Definir y usar una interfaz en el mismo paquete](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Single-Package-Define-And-Use-Interface.html)
- [Topics, servicios y acciones](https://docs.ros.org/en/rolling/ROS-Framework/Interfaces-Topics-Services-Actions.html)
- [Definición de interfaces (artículo de diseño)](https://design.ros2.org/articles/interface_definition.html)
- [`rosidl_default_generators` en el índice de paquetes](https://index.ros.org/p/rosidl_default_generators/)
- [REP 103: unidades y convenciones de coordenadas](https://reps.openrobotics.org/rep-0103/)
- [REP 144: nombres de paquetes](https://reps.openrobotics.org/rep-0144/)

[⬅ Anterior](1_3_topics.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_5_servicios.md)
