# 1.3 Topics: publicar y suscribirse

[⬅ Anterior](1_2_nodos_grafo.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_4_interfaces.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Cómo funciona por dentro](#21-cómo-funciona-por-dentro)
  - [2.2 Cuándo usar topics y cuándo no](#22-cuándo-usar-topics-y-cuándo-no)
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

- Explicar el modelo publicador/suscriptor de ROS 2 y por qué desacopla a quien produce datos de quien los consume.
- Escribir en Python y en C++ un nodo que publica un mensaje estándar (`sensor_msgs/msg/Range`) y nodos que se suscriben a él.
- Elegir la firma adecuada de un callback de suscripción en C++ (`const T &` o `T::ConstSharedPtr`).
- Inspeccionar un topic con `ros2 topic list`, `echo`, `hz`, `info -v` y `pub`.
- Decidir cuándo un topic es la herramienta adecuada y cuándo conviene un servicio o una acción.

## 1. El problema

Un robot tiene un sensor de distancia por ultrasonidos en el frontal. Sus lecturas las necesitan a la vez varios módulos: el que frena ante obstáculos, el que calcula estadísticas para diagnóstico, el que construye un mapa y el que graba datos para analizarlos después. Si el driver del sensor llama directamente a cada uno de ellos, hay que modificarlo cada vez que aparece un consumidor nuevo, y un consumidor lento o que falla bloquea al sensor y a todos los demás.

```mermaid
flowchart LR
    DRV[Driver del sensor] -->|"llamada directa"| A[Frenado de emergencia]
    DRV -->|"llamada directa"| B[Estadísticas]
    DRV -->|"llamada directa"| C[Mapa]
    DRV -->|"llamada directa"| D[Grabación]
    D --> X[Si Grabación se bloquea,<br/>el driver deja de medir]
    NEW[Nuevo consumidor] -.->|"hay que modificar<br/>y recompilar el driver"| DRV
    class DRV hw
    class A,B,C,D,NEW rosnode
    class X bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 resuelve este caso con los [**topics**](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html): canales con nombre (`/range`) y con un tipo de mensaje fijo (`sensor_msgs/msg/Range`) por los que circulan datos según el modelo **publicador/suscriptor**:

- El **publicador** envía mensajes al topic sin saber quién los recibe, ni cuántos los reciben, ni si alguien los recibe.
- Cada **suscriptor** declara qué topic le interesa y recibe una copia de cada mensaje en un *callback*, sin saber quién lo publicó.
- La comunicación es **asíncrona**: `publish()` vuelve enseguida y cada suscriptor procesa los mensajes a su ritmo.
- Un topic admite **N publicadores y M suscriptores**. Añadir un consumidor nuevo no exige tocar el publicador.

Para que publicador y suscriptor se entiendan, comparten un **tipo de mensaje**. ROS 2 incluye muchos tipos estándar: [`sensor_msgs`](https://index.ros.org/p/sensor_msgs/) (láser, cámara, IMU, distancia…), [`geometry_msgs`](https://index.ros.org/p/geometry_msgs/) (posiciones, velocidades…) y [`std_msgs`](https://index.ros.org/p/std_msgs/) (tipos básicos y `Header`). **Usa un tipo estándar siempre que exista**: así RViz, `rqt_plot`, `rosbag2` y los paquetes de otros entenderán tus datos sin hacer nada más. Cuando ningún tipo estándar describe tus datos, defines uno propio (módulo [1.4](1_4_interfaces.md)).

```mermaid
flowchart LR
    S[range_sensor] -->|publica| T(["/range<br/>sensor_msgs/msg/Range"])
    T -->|entrega| W[obstacle_warner]
    T -->|entrega| R[range_stats]
    T -.->|"entrega (futuro)"| M[mapper]
    T -.->|"entrega (módulo 1.8)"| B[ros2 bag record]
    class S,W,R,M rosnode
    class T topic
    class B tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

### 2.1 Cómo funciona por dentro

1. **Descubrimiento.** Al arrancar, cada nodo anuncia en la red (mediante DDS o Zenoh, el *middleware*) qué topics publica y a cuáles se suscribe, con su tipo y su perfil de calidad de servicio (QoS). Cuando el middleware encuentra un publicador y un suscriptor con **el mismo nombre, el mismo tipo y QoS compatibles**, los conecta directamente: no hay ningún «servidor central» por el que pasen los mensajes.
2. **Envío.** `publish()` serializa el mensaje y lo entrega al middleware, que lo envía a cada suscriptor conectado.
3. **Cola.** Cada extremo tiene una cola de tamaño limitado: la **profundidad** (*history depth*). En este módulo siempre es `10`: si llegan mensajes más rápido de lo que se procesan, se conservan los 10 más recientes y se descartan los más antiguos. Para un sensor, el dato más reciente es el que importa, así que es un buen comportamiento por defecto. El resto de opciones de QoS (fiabilidad, durabilidad…) se estudian en el módulo [2.4](../fase2_intermedio/2_4_qos_dds.md).
4. **Callback.** El *executor* (dentro de `spin`) saca los mensajes de la cola y llama al callback de la suscripción, de uno en uno.

```mermaid
sequenceDiagram
    participant P as range_sensor
    participant MW as Middleware (DDS / Zenoh)
    participant Q1 as Cola de obstacle_warner (10)
    participant Q2 as Cola de range_stats (10)
    participant CB as Callbacks (dentro de spin)
    Note over P,Q2: Descubrimiento: mismo nombre, mismo tipo, QoS compatible
    P->>MW: publish(Range) y vuelve enseguida
    par Copia para cada suscriptor
        MW->>Q1: mensaje
    and
        MW->>Q2: mensaje
    end
    Q1->>CB: range_callback(msg) en obstacle_warner
    Q2->>CB: range_callback(msg) en range_stats
    Note over Q1,Q2: Si la cola se llena, se descarta el mensaje más antiguo
```

### 2.2 Cuándo usar topics y cuándo no

| Necesidad | ¿Topic? | Alternativa |
|---|---|---|
| Flujo continuo de datos (sensores, odometría, comandos de velocidad) | ✅ Sí | — |
| Un dato que interesa a varios consumidores | ✅ Sí | — |
| Pedir algo y esperar una respuesta concreta («¿dónde está la cocina?») | ❌ No | [Servicio](1_5_servicios.md) |
| Tarea larga con progreso y posibilidad de cancelarla («ve a la cocina») | ❌ No | [Acción](1_6_acciones.md) |
| Configurar un nodo (umbral, frecuencia) | ❌ No | [Parámetro](1_7_parametros_launch.md) |
| Saber si el mensaje ha llegado | ⚠️ No directamente | Servicio o acción, o QoS *reliable* (módulo 2.4) |

## 3. Ejemplo guiado

El ejemplo tiene tres nodos y reproduce el diagrama de la solución:

- `range_sensor` publica `sensor_msgs/msg/Range` en `/range` a 5 Hz. Simula un objeto que se acerca y se aleja (sinusoide entre 0.2 m y 2.0 m, con un periodo de 10 s).
- `obstacle_warner` se suscribe a `/range` y escribe un aviso cuando la distancia es menor que 0.5 m.
- `range_stats` se suscribe a `/range` y, cada 10 mensajes, escribe la media, el mínimo y el máximo.

### 3.1 Python

Código completo en [`ros2_ws/src/m1_3_topics_py`](../../ros2_ws/src/m1_3_topics_py/).

```text
m1_3_topics_py/
├── package.xml               ← depend: rclpy, sensor_msgs
├── setup.py                  ← 3 entry_points: range_sensor, obstacle_warner, range_stats
├── setup.cfg
├── resource/m1_3_topics_py
├── m1_3_topics_py/
│   ├── __init__.py
│   ├── py.typed
│   ├── range_sensor.py       ← publicador
│   ├── obstacle_warner.py    ← suscriptor 1
│   └── range_stats.py        ← suscriptor 2
└── test/                     ← linters
```

**El publicador** ([`range_sensor.py`](../../ros2_ws/src/m1_3_topics_py/m1_3_topics_py/range_sensor.py)):

```python
from sensor_msgs.msg import Range

class RangeSensor(Node):
    def __init__(self) -> None:
        super().__init__('range_sensor')
        # create_publisher(tipo, topic, profundidad_de_la_cola)
        self.publisher_ = self.create_publisher(Range, '/range', 10)
        self.start_time_ = self.get_clock().now()
        # El timer marca el ritmo: 1/5 Hz = 0.2 s
        self.timer_ = self.create_timer(1.0 / PUBLISH_RATE_HZ, self.timer_callback)

    def timer_callback(self) -> None:
        now = self.get_clock().now()
        ...
        msg = Range()
        msg.header.stamp = now.to_msg()        # CUÁNDO se midió
        msg.header.frame_id = 'range_link'     # DÓNDE está el sensor (módulo 2.1)
        msg.radiation_type = Range.ULTRASOUND  # constante definida en Range.msg
        msg.field_of_view = 0.5
        msg.min_range = MIN_DISTANCE
        msg.max_range = MAX_DISTANCE
        msg.range = distance
        self.publisher_.publish(msg)           # no bloquea
```

- `create_publisher` recibe el **tipo** (la clase `Range`), el **nombre** del topic y la **profundidad de la cola** (10).
- Publicar desde un **timer**, y no desde un bucle `while` con `sleep`, deja al executor libre para atender otros callbacks entre una publicación y la siguiente.
- La **cabecera** (`std_msgs/Header`) indica el instante de la medida (`stamp`) y el sistema de referencia (`frame_id`). Sin ella, RViz no sabe dónde dibujar el dato y otros nodos no pueden sincronizarlo.

**Los suscriptores** ([`obstacle_warner.py`](../../ros2_ws/src/m1_3_topics_py/m1_3_topics_py/obstacle_warner.py) y [`range_stats.py`](../../ros2_ws/src/m1_3_topics_py/m1_3_topics_py/range_stats.py)):

```python
class ObstacleWarner(Node):
    def __init__(self) -> None:
        super().__init__('obstacle_warner')
        # create_subscription(tipo, topic, callback, profundidad)
        self.subscription_ = self.create_subscription(
            Range, '/range', self.range_callback, 10)

    def range_callback(self, msg: Range) -> None:
        if msg.range < WARNING_DISTANCE:
            self.get_logger().warning(f'¡Obstáculo cerca! {msg.range:.2f} m')
```

```python
class RangeStats(Node):
    def __init__(self) -> None:
        super().__init__('range_stats')
        self.readings_: list[float] = []          # estado entre callbacks
        self.subscription_ = self.create_subscription(
            Range, '/range', self.range_callback, 10)

    def range_callback(self, msg: Range) -> None:
        self.readings_.append(msg.range)
        if len(self.readings_) < WINDOW_SIZE:
            return
        ...                                       # media, mín, máx
        self.readings_.clear()
```

> **Nota de API (Rolling).** En el `rclpy` de Rolling, el método de aviso del logger es **`warning()`**. Muchos tutoriales antiguos usan `get_logger().warn(...)`, que ya no existe: el nodo se detiene con `AttributeError` la primera vez que se ejecuta esa línea.

**`setup.py`**: un `entry_point` por ejecutable:

```python
entry_points={
    'console_scripts': [
        'range_sensor = m1_3_topics_py.range_sensor:main',
        'obstacle_warner = m1_3_topics_py.obstacle_warner:main',
        'range_stats = m1_3_topics_py.range_stats:main',
    ],
},
```

**`package.xml`**: además de `rclpy`, se declara el paquete del mensaje. rosdep lo resuelve a `ros-rolling-sensor-msgs`:

```xml
<depend>rclpy</depend>
<depend>sensor_msgs</depend>
```

**Compilar y ejecutar** (tres terminales, todas desde `curso_ros2/ros2_ws` y con `source install/setup.bash`):

```bash
colcon build --symlink-install --packages-select m1_3_topics_py
source install/setup.bash
ros2 run m1_3_topics_py range_sensor      # terminal 1
ros2 run m1_3_topics_py obstacle_warner   # terminal 2
ros2 run m1_3_topics_py range_stats       # terminal 3
```

**Salida esperada:**

```text
[INFO] [1797710217.270042198] [range_sensor]: Publicando sensor_msgs/Range en /range a 5.0 Hz
```

```text
[INFO] [1797710240.725400173] [obstacle_warner]: Vigilando /range: avisaré por debajo de 0.5 m
[WARN] [1797710246.307833497] [obstacle_warner]: ¡Obstáculo cerca! 0.48 m
[WARN] [1797710246.507837582] [obstacle_warner]: ¡Obstáculo cerca! 0.41 m
[WARN] [1797710246.707902531] [obstacle_warner]: ¡Obstáculo cerca! 0.34 m
[WARN] [1797710246.907265441] [obstacle_warner]: ¡Obstáculo cerca! 0.29 m
```

```text
[INFO] [1797710217.827162711] [range_stats]: Calculando estadísticas de /range cada 10 mensajes
[INFO] [1797710219.660299727] [range_stats]: Últimas 10 lecturas: media=1.78 m, mín=1.43 m, máx=2.00 m
[INFO] [1797710221.657877164] [range_stats]: Últimas 10 lecturas: media=1.78 m, mín=1.43 m, máx=2.00 m
```

Los avisos aparecen unos 6 s después de arrancar el sensor, cuando el objeto simulado se acerca a menos de 0.5 m, y se repiten en cada ciclo de 10 s.

### 3.2 C++

Código completo en [`ros2_ws/src/m1_3_topics_cpp`](../../ros2_ws/src/m1_3_topics_cpp/). Mismos nodos, topics y mensajes de log.

```text
m1_3_topics_cpp/
├── package.xml            ← depend: rclcpp, sensor_msgs
├── CMakeLists.txt         ← 3 add_executable + install
└── src/
    ├── range_sensor.cpp
    ├── obstacle_warner.cpp
    └── range_stats.cpp
```

**El publicador** ([`range_sensor.cpp`](../../ros2_ws/src/m1_3_topics_cpp/src/range_sensor.cpp)):

```cpp
#include "sensor_msgs/msg/range.hpp"   // paquete/msg/nombre_en_snake_case.hpp

class RangeSensor : public rclcpp::Node
{
public:
  RangeSensor()
  : Node("range_sensor"), start_time_(this->now())
  {
    publisher_ = this->create_publisher<sensor_msgs::msg::Range>("/range", 10);
    auto period = std::chrono::duration<double>(1.0 / kPublishRateHz);
    timer_ = this->create_wall_timer(period, [this]() {this->timer_callback();});
  }

private:
  void timer_callback()
  {
    const rclcpp::Time now = this->now();
    ...
    sensor_msgs::msg::Range msg;               // en la pila: publish() lo copia
    msg.header.stamp = now;
    msg.header.frame_id = "range_link";
    msg.radiation_type = sensor_msgs::msg::Range::ULTRASOUND;
    msg.range = static_cast<float>(distance);  // float32 del .msg = float en C++
    publisher_->publish(msg);
  }

  rclcpp::Publisher<sensor_msgs::msg::Range>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::Time start_time_;
};
```

**Los suscriptores y las dos firmas de callback.** [`obstacle_warner.cpp`](../../ros2_ws/src/m1_3_topics_cpp/src/obstacle_warner.cpp) recibe el mensaje por **referencia constante** y [`range_stats.cpp`](../../ros2_ws/src/m1_3_topics_cpp/src/range_stats.cpp) lo recibe como **`ConstSharedPtr`**:

```cpp
// obstacle_warner: const T &  -> acceso con "."
subscription_ = this->create_subscription<sensor_msgs::msg::Range>(
  "/range", 10,
  [this](const sensor_msgs::msg::Range & msg) {this->range_callback(msg);});

// range_stats: T::ConstSharedPtr (std::shared_ptr<const T>) -> acceso con "->"
subscription_ = this->create_subscription<sensor_msgs::msg::Range>(
  "/range", 10,
  [this](sensor_msgs::msg::Range::ConstSharedPtr msg) {this->range_callback(msg);});
```

| Firma | Cuándo usarla |
|---|---|
| `const T & msg` | Por defecto: sencilla, sin copias y sin punteros. |
| `T::ConstSharedPtr msg` | Si necesitas **guardar** el mensaje para usarlo después del callback (por ejemplo, en una cola propia) sin copiarlo. |
| `T::UniquePtr msg` | Comunicación intra-proceso sin copias (módulo [2.7](../fase2_intermedio/2_7_componentes.md)). |

¿Por qué una lambda que captura `[this]` en lugar de `std::bind(&ObstacleWarner::range_callback, this, std::placeholders::_1)`? Porque la lambda muestra explícitamente el tipo del argumento (y con él, la firma elegida), se lee mejor y produce errores de compilación más claros.

**`CMakeLists.txt`**: un `add_executable` por nodo, todos enlazados con los *targets* exportados de `rclcpp` y `sensor_msgs`:

```cmake
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)

add_executable(range_sensor src/range_sensor.cpp)
target_compile_features(range_sensor PUBLIC c_std_17 cxx_std_20)
target_link_libraries(range_sensor ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})
# ... igual para obstacle_warner y range_stats

install(TARGETS range_sensor obstacle_warner range_stats
  DESTINATION lib/${PROJECT_NAME})
```

**Compilar y ejecutar:**

```bash
colcon build --symlink-install --packages-select m1_3_topics_cpp --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
source install/setup.bash
ros2 run m1_3_topics_cpp range_sensor      # terminal 1
ros2 run m1_3_topics_cpp obstacle_warner   # terminal 2
ros2 run m1_3_topics_cpp range_stats       # terminal 3
```

**Salida esperada** (idéntica a la de Python):

```text
[INFO] [1797710224.595805176] [range_sensor]: Publicando sensor_msgs/Range en /range a 5.0 Hz
```

```text
[INFO] [1797710240.461517542] [obstacle_warner]: Vigilando /range: avisaré por debajo de 0.5 m
[WARN] [1797710246.306363772] [obstacle_warner]: ¡Obstáculo cerca! 0.48 m
[WARN] [1797710246.506351446] [obstacle_warner]: ¡Obstáculo cerca! 0.41 m
[WARN] [1797710246.706399179] [obstacle_warner]: ¡Obstáculo cerca! 0.34 m
```

```text
[INFO] [1797710225.058344556] [range_stats]: Calculando estadísticas de /range cada 10 mensajes
[INFO] [1797710226.996261866] [range_stats]: Últimas 10 lecturas: media=1.78 m, mín=1.43 m, máx=2.00 m
```

Como los dos ejemplos usan los mismos nombres de topic y el mismo tipo, **puedes mezclarlos**: `range_sensor` en C++ con `obstacle_warner` en Python, o al revés. Para ROS 2 no hay diferencia.

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`rclpy`) | C++ (`rclcpp`) |
|---|---|---|
| Crear publicador | `create_publisher(Range, '/range', 10)` | `create_publisher<sensor_msgs::msg::Range>("/range", 10)` |
| Importar el mensaje | `from sensor_msgs.msg import Range` | `#include "sensor_msgs/msg/range.hpp"` |
| Crear suscriptor | `create_subscription(Range, '/range', cb, 10)` | `create_subscription<Range>("/range", 10, lambda)` (el callback va al final) |
| Firma del callback | `def cb(self, msg: Range)` | `const Range &` o `Range::ConstSharedPtr` |
| Rellenar el stamp | `now.to_msg()` | `msg.header.stamp = now;` (conversión implícita) |
| Campos `float32` | `float` de Python (64 bits; se recorta al publicar) | `float`: hay que convertir con `static_cast<float>` |
| Constantes del mensaje | `Range.ULTRASOUND` | `sensor_msgs::msg::Range::ULTRASOUND` |
| Log de aviso | `get_logger().warning(...)` | `RCLCPP_WARN(get_logger(), ...)` |
| Guardar la suscripción | Recomendable (el nodo ya guarda una referencia) | **Obligatorio** (si el `SharedPtr` se destruye, se cancela) |

## 4. Inspección y depuración

Con `range_sensor`, `obstacle_warner` y `range_stats` en marcha:

**Listar los topics y su tipo:**

```bash
ros2 topic list -t
```

```text
/parameter_events [rcl_interfaces/msg/ParameterEvent]
/range [sensor_msgs/msg/Range]
/rosout [rcl_interfaces/msg/Log]
```

**Ver los mensajes:**

```bash
ros2 topic echo /range --once
```

```text
header:
  stamp:
    sec: 1797710264
    nanosec: 682225951
  frame_id: range_link
radiation_type: 0
field_of_view: 0.5
min_range: 0.20000000298023224
max_range: 2.0
range: 0.28553763031959534
variance: 0.0
---
```

(`0.20000000298023224` no es un error: es el `float32` 0.2 mostrado con precisión de `float64`).

**Medir la frecuencia real:**

```bash
ros2 topic hz /range
```

```text
average rate: 5.000
	min: 0.200s max: 0.200s std dev: 0.00007s window: 4
average rate: 4.998
	min: 0.199s max: 0.202s std dev: 0.00056s window: 9
```

**Ver quién publica y quién se suscribe, con su QoS:**

```bash
ros2 topic info -v /range
```

```text
Type: sensor_msgs/msg/Range

Publisher count: 1

Node name: range_sensor
Node namespace: /
Topic type: sensor_msgs/msg/Range
Endpoint type: PUBLISHER
QoS profile:
  Reliability: RELIABLE
  History (Depth): KEEP_LAST (10)
  Durability: VOLATILE
  ...

Subscription count: 2

Node name: obstacle_warner
...
Node name: range_stats
...
```

Fíjate en `History (Depth): KEEP_LAST (10)`: es el `10` del código. `RELIABLE` y `VOLATILE` son los valores por defecto (módulo 2.4).

**Publicar a mano para probar un suscriptor**, sin necesidad del publicador real:

```bash
ros2 topic pub --once /range sensor_msgs/msg/Range "{range: 0.3}"
```

`obstacle_warner` responde con `[WARN] ... ¡Obstáculo cerca! 0.30 m`. Los campos que no indicas toman su valor por defecto (0).

**Ver el grafo:** `rqt_graph` dibuja un publicador conectado a dos suscriptores a través de `/range`.

![rqt_graph con range_sensor, obstacle_warner y range_stats](assets/1_3_rqt_graph.png)

**Dibujar la señal:** `ros2 run rqt_plot rqt_plot /range/range` muestra la sinusoide entre 0.2 y 2.0 m (más detalles en el módulo [1.8](1_8_herramientas.md)).

![rqt_plot de /range/range](assets/1_3_rqt_plot_range.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| El suscriptor no recibe nada y no hay ningún error | Nombre del topic distinto (`/range` frente a `/ranges`, o relativo frente a absoluto dentro de un namespace) | `ros2 topic list` y `ros2 topic info -v <topic>`: debe haber al menos 1 publicador y 1 suscriptor en **el mismo** topic |
| `ros2 topic list -t` muestra dos tipos para el mismo topic, p. ej. `/range [sensor_msgs/msg/Range, std_msgs/msg/Float32]` | Hay nodos usando tipos diferentes en el mismo topic | Usa el mismo tipo en todos los extremos. ROS 2 solo conecta publicadores y suscriptores del mismo tipo |
| `AttributeError: 'RcutilsLogger' object has no attribute 'warn'` | Código copiado de tutoriales antiguos | En Rolling, usa `get_logger().warning(...)` |
| (C++) El callback no se llama nunca | La suscripción se guardó en una variable local y se destruyó al salir del constructor | Guárdala en un miembro de la clase (`subscription_`) |
| El timer y los callbacks no se ejecutan | Falta `spin` | `rclpy.spin(node)` / `rclcpp::spin(node)` |
| (C++) Aviso de conversión de `double` a `float` | Los campos `float32` del mensaje son `float` | `static_cast<float>(valor)` |
| `ros2 topic echo <topic> <tipo>` responde `The passed message type is invalid` | La terminal no tiene activado el workspace que define el tipo | `source install/setup.bash` en esa terminal |
| Los mensajes llegan con retraso o se pierden cuando el callback es lento | La cola (10) se llena y se descartan los mensajes antiguos | Haz el callback más rápido o lleva el trabajo pesado a otro hilo (módulo [2.5](../fase2_intermedio/2_5_executors.md)) |
| El publicador y el suscriptor están en marcha, pero no se ven | QoS incompatibles, o distinto `ROS_DOMAIN_ID` o RMW | `ros2 topic info -v` (compara los QoS) y `printenv \| grep -E 'ROS\|RMW'` (módulo 2.4) |

## 6. Ejercicios

Las soluciones están en [soluciones/1_3_topics.md](soluciones/1_3_topics.md).

**Ejercicio 1: explorar topics desde la terminal.** Con turtlesim en marcha (`ros2 run turtlesim turtlesim_node` y `ros2 run turtlesim turtle_teleop_key`), averigua sin leer código:

1. Qué topics existen y de qué tipo es cada uno.
2. A qué frecuencia se publica la pose de la tortuga.
3. Qué nodos publican y se suscriben a `/turtle1/cmd_vel`.
4. Cómo mover la tortuga en línea recta **sin** el teleoperador, solo con `ros2 topic pub`.

<details><summary>Pista</summary>

`ros2 topic list -t`, `ros2 topic hz`, `ros2 topic info -v` y `ros2 topic pub --rate 1 <topic> <tipo> "<yaml>"`. Usa `ros2 interface show geometry_msgs/msg/Twist` para conocer los campos del mensaje.

</details>

[Ver solución](soluciones/1_3_topics.md#ejercicio-1)

**Ejercicio 2: tortuga en círculo.** Escribe un nodo `turtle_circle` (en Python y en C++) que haga que la tortuga de turtlesim dibuje un círculo de radio 2 publicando en `/turtle1/cmd_vel` a 10 Hz.

<details><summary>Pista</summary>

El mensaje es `geometry_msgs/msg/Twist`. Para un robot diferencial, el radio de giro es v / ω (velocidad lineal entre velocidad angular). ¿Qué ocurre si publicas el comando una sola vez en lugar de a 10 Hz?

</details>

[Ver solución](soluciones/1_3_topics.md#ejercicio-2)

**Ejercicio 3 (reto abierto): sensor de temperatura con alarma.** Crea dos nodos:

- `temperature_sensor`: publica `sensor_msgs/msg/Temperature` en `/temperature` a 2 Hz, con una temperatura simulada que oscile entre 16 °C y 34 °C.
- `temperature_alarm`: se suscribe a `/temperature` y publica `std_msgs/msg/Bool` en `/temperature_alarm`. La alarma se activa por encima de 30 °C, pero **no debe parpadear** si la lectura oscila alrededor del umbral.

Amplíalo a tu gusto: alarma de baja temperatura, varios sensores publicando en el mismo topic, un tercer nodo que cuente las alarmas…

<details><summary>Pista</summary>

Para que no parpadee, usa **histéresis**: dos umbrales, uno para activar (30 °C) y otro más bajo para desactivar (28 °C). El nodo de alarma es a la vez suscriptor y publicador.

</details>

[Ver solución](soluciones/1_3_topics.md#ejercicio-3)

## 7. Resumen

- Un **topic** es un canal con nombre y tipo por el que los nodos intercambian mensajes según el modelo **publicador/suscriptor**, de forma asíncrona y anónima.
- Un topic admite N publicadores y M suscriptores: añadir consumidores no obliga a tocar el productor.
- Usa **tipos de mensaje estándar** (`sensor_msgs`, `geometry_msgs`, `std_msgs`) siempre que existan, y rellena la cabecera (`stamp`, `frame_id`).
- La **profundidad de la cola** (10 en este módulo) limita cuántos mensajes se guardan si el consumidor va más lento.
- En C++, el callback recibe `const T &` (por defecto) o `T::ConstSharedPtr` (para guardar el mensaje). Publicadores y suscripciones deben vivir como miembros de la clase.
- En el `rclpy` de Rolling, el aviso se escribe con `get_logger().warning()`.
- `ros2 topic list -t | echo | hz | info -v | pub` son tus herramientas de diagnóstico básicas.
- Para pedir respuestas usa servicios, para tareas largas usa acciones y para configurar usa parámetros.

## 8. Para saber más

- [Topics (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Topics.html)
- [Entender los topics (tutorial con turtlesim)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/Understanding-ROS2-Topics/Understanding-ROS2-Topics.html)
- [Publicador y suscriptor en Python](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html)
- [Publicador y suscriptor en C++](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Publisher-And-Subscriber.html)
- [Topics, servicios y acciones: cuándo usar cada uno](https://docs.ros.org/en/rolling/ROS-Framework/Interfaces-Topics-Services-Actions.html)
- [Calidad de servicio (QoS)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html)
- [Nombres de topics y servicios (artículo de diseño)](https://design.ros2.org/articles/topic_and_service_names.html)
- [Paquete `sensor_msgs`](https://index.ros.org/p/sensor_msgs/)
- [REP 103: unidades y convenciones de coordenadas](https://reps.openrobotics.org/rep-0103/)

[⬅ Anterior](1_2_nodos_grafo.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_4_interfaces.md)
