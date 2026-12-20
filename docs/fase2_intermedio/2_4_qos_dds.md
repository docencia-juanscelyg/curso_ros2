# 2.4 Calidad de servicio (QoS) y DDS

[⬅ Anterior](2_3_gazebo.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_5_executors.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Las políticas de QoS](#21-las-políticas-de-qos)
  - [2.2 Perfiles predefinidos](#22-perfiles-predefinidos)
  - [2.3 Compatibilidad: lo pedido frente a lo ofrecido](#23-compatibilidad-lo-pedido-frente-a-lo-ofrecido)
  - [2.4 Durabilidad TRANSIENT_LOCAL: el suscriptor que llega tarde](#24-durabilidad-transient_local-el-suscriptor-que-llega-tarde)
  - [2.5 Eventos de QoS](#25-eventos-de-qos)
  - [2.6 El middleware: DDS y RMW](#26-el-middleware-dds-y-rmw)
  - [2.7 Qué QoS elegir](#27-qué-qos-elegir)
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

- Explicar qué controlan las políticas de QoS de fiabilidad, durabilidad, historial y profundidad, y para qué sirven *deadline*, *lifespan* y *liveliness*.
- Predecir si un publicador y un suscriptor se conectarán a partir de sus perfiles de QoS, y diagnosticar una incompatibilidad con `ros2 topic info -v` y con los eventos de QoS.
- Publicar un dato «con memoria» (`TRANSIENT_LOCAL`) para que lo reciba un nodo que arranca más tarde.
- Configurar el QoS de publicadores y suscriptores en Python y en C++, y elegir un perfil adecuado para sensores, órdenes y mapas.
- Saber qué middleware (RMW) usa tu sistema y cómo cambiarlo.

## 1. El problema

Tres situaciones reales con el robot de la fase 2:

- La cámara publica imágenes a 30 Hz por WiFi. Cuando la señal empeora, el visor de la estación de control se queda congelado varios segundos y luego muestra imágenes viejas «a cámara rápida»: el sistema se empeña en reenviar cada imagen perdida, aunque a nadie le interesen ya.
- El nodo que publica el mapa lo hace una sola vez, al arrancar. RViz, que se abre un minuto después, nunca lo muestra.
- Un nodo nuevo no recibe nada del topic `/scan`, aunque el nombre y el tipo son correctos y `ros2 topic list` lo muestra.

```mermaid
flowchart LR
    CAM[camera_driver] -->|"30 Hz por WiFi"| IMG(["/image"])
    IMG -->|"reenvía cada imagen perdida"| V["visor<br/>(se congela)"]
    MAP[map_publisher] -->|"publica una vez<br/>al arrancar"| M(["/map"])
    M -.->|"llega 1 min tarde:<br/>no recibe nada"| RV["RViz"]
    BR[ros_gz_bridge] --> S(["/scan"])
    S -.->|"nombre y tipo correctos,<br/>pero no recibe nada"| N["nodo nuevo"]
    class CAM,MAP,BR,V,N rosnode
    class IMG,M,S topic
    class RV tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

Los tres casos tienen la misma raíz: cada topic tiene necesidades de entrega distintas, y hasta ahora todos usaban la misma configuración por defecto.

## 2. La solución

En ROS 2, cada publicador y cada suscriptor tienen un **perfil de [calidad de servicio (QoS)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html)**: un conjunto de **políticas** que dicen cómo deben entregarse los mensajes. Es el número `10` que llevamos usando desde el módulo [1.3](../fase1_basico/1_3_topics.md): una forma corta de decir «perfil por defecto con profundidad 10».

### 2.1 Las políticas de QoS

| Política | Valores | Qué controla |
|---|---|---|
| **Fiabilidad** (*reliability*) | `RELIABLE` · `BEST_EFFORT` | `RELIABLE`: el middleware confirma la entrega y reenvía lo perdido (como TCP). `BEST_EFFORT`: envía una vez y no reintenta (como UDP) |
| **Durabilidad** (*durability*) | `VOLATILE` · `TRANSIENT_LOCAL` | `TRANSIENT_LOCAL`: el publicador guarda los últimos mensajes y se los entrega a los suscriptores que lleguen después. `VOLATILE`: solo reciben lo publicado tras conectarse |
| **Historial** (*history*) | `KEEP_LAST` · `KEEP_ALL` | `KEEP_LAST`: la cola guarda los N más recientes y descarta los antiguos. `KEEP_ALL`: lo guarda todo (hasta los límites del middleware) |
| **Profundidad** (*depth*) | Entero | La N de `KEEP_LAST` |
| **Deadline** | Duración | Tiempo máximo entre dos mensajes consecutivos. Si se supera, salta un evento |
| **Lifespan** | Duración | Antigüedad máxima de un mensaje: los más viejos se descartan sin entregarlos |
| **Liveliness** y *lease duration* | `AUTOMATIC` · `MANUAL_BY_TOPIC` + duración | Cómo y cada cuánto un publicador demuestra que sigue vivo |

En la práctica, las cuatro primeras se ajustan casi siempre; *deadline* sirve para detectar sensores que se paran (lo usarás en el ejercicio 4) y *lifespan* y *liveliness* se usan poco. El [artículo de diseño de *deadline*, *liveliness* y *lifespan*](https://design.ros2.org/articles/qos_deadline_liveliness_lifespan.html) los explica con detalle.

> **Ojo con `RELIABLE`:** garantiza que el middleware **reintenta** la entrega, no que el callback reciba todos los mensajes. Si el suscriptor procesa más despacio de lo que llegan, la cola `KEEP_LAST` se llena y los mensajes más antiguos se descartan igualmente. Lo medirás en el ejercicio 3.

### 2.2 Perfiles predefinidos

Para no tener que pensar cada política, ROS 2 trae perfiles para los casos típicos:

| Perfil | Python | C++ | Políticas |
|---|---|---|---|
| Por defecto (topics) | `10` o `QoSProfile(depth=10)` | `10` o `rclcpp::QoS(10)` | `RELIABLE`, `VOLATILE`, `KEEP_LAST(10)` |
| Datos de sensores | `qos_profile_sensor_data` | `rclcpp::SensorDataQoS()` | `BEST_EFFORT`, `VOLATILE`, `KEEP_LAST(5)` |
| Servicios | `qos_profile_services_default` | `rclcpp::ServicesQoS()` | `RELIABLE`, `VOLATILE`, `KEEP_LAST(10)` |
| Parámetros | `qos_profile_parameters` | `rclcpp::ParametersQoS()` | `RELIABLE`, `VOLATILE`, `KEEP_LAST(1000)` |
| Del sistema | `qos_profile_system_default` | `rclcpp::SystemDefaultsQoS()` | Los valores por defecto del middleware |

El perfil de sensores usa `BEST_EFFORT` porque para un sensor importa el dato **más reciente**: si un scan se pierde, el siguiente llega en 0.1 s y reenviar el viejo solo añadiría retraso. Es lo que hace `safety_stop` en el módulo [2.3](2_3_gazebo.md).

### 2.3 Compatibilidad: lo pedido frente a lo ofrecido

El publicador **ofrece** una calidad máxima y el suscriptor **pide** una calidad mínima. Se conectan solo si, en cada política, lo pedido no es más exigente que lo ofrecido:

| Política | Publicador ofrece | Suscriptor pide | ¿Se conectan? |
|---|---|---|---|
| Fiabilidad | `RELIABLE` | `RELIABLE` | ✅ |
| | `RELIABLE` | `BEST_EFFORT` | ✅ (la entrega es *best effort*) |
| | `BEST_EFFORT` | `BEST_EFFORT` | ✅ |
| | `BEST_EFFORT` | `RELIABLE` | ❌ |
| Durabilidad | `TRANSIENT_LOCAL` | `TRANSIENT_LOCAL` | ✅ (recibe los mensajes guardados) |
| | `TRANSIENT_LOCAL` | `VOLATILE` | ✅ (sin mensajes guardados) |
| | `VOLATILE` | `VOLATILE` | ✅ |
| | `VOLATILE` | `TRANSIENT_LOCAL` | ❌ |
| Deadline | plazo P | plazo S | ✅ si P ≤ S (sin plazo = infinito) |

El historial y la profundidad **no** afectan a la compatibilidad: cada extremo tiene su propia cola.

```mermaid
flowchart TD
    A["Publicador y suscriptor:<br/>mismo nombre y mismo tipo"] --> R{"¿El suscriptor pide RELIABLE<br/>y el publicador ofrece BEST_EFFORT?"}
    R -->|"sí"| X1["No se conectan<br/>política RELIABILITY"]
    R -->|"no"| D{"¿El suscriptor pide TRANSIENT_LOCAL<br/>y el publicador ofrece VOLATILE?"}
    D -->|"sí"| X2["No se conectan<br/>política DURABILITY"]
    D -->|"no"| DL{"¿Deadline pedido menor<br/>que el ofrecido?"}
    DL -->|"sí"| X3["No se conectan<br/>política DEADLINE"]
    DL -->|"no"| OK["Se conectan"]
    class A,OK topic
    class X1,X2,X3 bad
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

(La *liveliness* sigue la misma regla, y es raro que dé problemas.) Cuando no se conectan, **no hay ningún error**: simplemente no pasan mensajes. Por eso el tercer caso del problema era tan desconcertante.

### 2.4 Durabilidad TRANSIENT_LOCAL: el suscriptor que llega tarde

Con `TRANSIENT_LOCAL`, el publicador guarda sus últimos `depth` mensajes. Cuando aparece un suscriptor que también pide `TRANSIENT_LOCAL`, el middleware le entrega esos mensajes guardados nada más conectarse. Es el equivalente de los topics *latched* de ROS 1, y es lo que usan `map_server` (Nav2) para `/map` y `robot_state_publisher` para `/robot_description` y `/tf_static`.

```mermaid
sequenceDiagram
    participant P as map_publisher (TRANSIENT_LOCAL, depth 1)
    participant MW as Middleware
    participant L1 as map_listener (TRANSIENT_LOCAL)
    participant L2 as map_listener (VOLATILE)
    P->>MW: publish(mapa) una sola vez
    Note over MW: Guarda el último mensaje (depth 1)
    Note over L1,L2: 3 s después arrancan los suscriptores
    L1->>MW: Se suscribe pidiendo TRANSIENT_LOCAL
    MW->>L1: Entrega el mapa guardado
    L2->>MW: Se suscribe pidiendo VOLATILE
    Note over L2: Compatible, pero solo recibirá mensajes nuevos
    Note over L2: Pasados 3 s, sigue sin mapa
```

Dos detalles importantes:

- El mensaje guardado **vive en el publicador**: si el proceso termina, desaparece. Un nodo que publica un mapa una vez tiene que seguir vivo (haciendo `spin`).
- Se guardan los últimos `depth` mensajes: con `depth` 10 y un topic periódico, el que llega tarde recibe de golpe los 10 últimos. Para un mapa, `depth` 1.

### 2.5 Eventos de QoS

El middleware puede avisar a tu código de situaciones relacionadas con el QoS. Se registran como *callbacks* al crear el publicador o la suscripción:

| Evento | Lado | Cuándo salta |
|---|---|---|
| QoS incompatible (*offered/requested incompatible QoS*) | Publicador y suscriptor | Aparece en el topic un extremo con un QoS incompatible. Indica la última política incompatible |
| *Deadline* incumplido | Publicador y suscriptor | Pasa el plazo de *deadline* sin publicar o sin recibir |
| *Liveliness* perdida o cambiada | Publicador y suscriptor | Un publicador no demuestra que está vivo dentro de su *lease duration* |
| Mensaje perdido (*message lost*) | Suscriptor | El middleware descartó muestras antes de entregarlas. **Depende del RMW**: Fast DDS lo implementa; con Cyclone DDS no se disparó en nuestras pruebas |

Sin un callback, ROS 2 solo escribe un aviso genérico (en `ros2 topic echo` lo verás en el ejercicio 1). Con el callback, tu nodo puede registrarlo, publicar un diagnóstico o cambiar de comportamiento.

### 2.6 El middleware: DDS y RMW

ROS 2 no implementa la comunicación: la delega en un **middleware** a través de una capa llamada **RMW** (*ROS MiddleWare interface*). La mayoría de implementaciones usan [DDS](https://design.ros2.org/articles/ros_on_dds.html) (*Data Distribution Service*), un estándar de comunicación publicador/suscriptor de donde vienen las políticas de QoS. La variable de entorno `RMW_IMPLEMENTATION` elige cuál se usa ([implementaciones de middleware](https://docs.ros.org/en/rolling/ROS-Framework/middleware/About-Middleware-Implementations.html)):

| RMW | Middleware | Notas |
|---|---|---|
| `rmw_fastrtps_cpp` | eProsima Fast DDS | **Por defecto** en Rolling |
| `rmw_cyclonedds_cpp` | Eclipse Cyclone DDS | El que usa el equipo de referencia del curso |
| `rmw_zenoh_cpp` | Zenoh (no es DDS) | Útil en redes WiFi y multi-robot; se ve en el módulo [3.9](../fase3_avanzado/3_9_distribuido_microros.md) |

```bash
printenv RMW_IMPLEMENTATION                     # vacío = Fast DDS
ros2 doctor --report | grep -A1 "RMW MIDDLEWARE"
RMW_IMPLEMENTATION=rmw_fastrtps_cpp ros2 run m2_4_qos_py qos_talker   # cambiarlo para un proceso
```

```text
rmw_cyclonedds_cpp
   RMW MIDDLEWARE
middleware name    : rmw_cyclonedds_cpp
```

Las políticas de QoS significan lo mismo con cualquier RMW, pero **el comportamiento ante la carga no es igual**: en el ejercicio 3, el mismo experimento con mensajes de 4 MB pierde un 3 % de los mensajes *best effort* con Cyclone DDS y casi todos con Fast DDS. Usa el **mismo RMW en todos los nodos** del sistema: mezclar implementaciones puede funcionar, pero no está garantizado.

### 2.7 Qué QoS elegir

| Dato | Perfil recomendado | Por qué |
|---|---|---|
| Sensores (lidar, cámara, IMU) | `qos_profile_sensor_data` / `SensorDataQoS()` | Importa el dato más reciente, no todos |
| Órdenes de velocidad | Por defecto (`RELIABLE`, 10) | Perder una orden de «para» es peligroso |
| Mapas, descripción del robot, configuración que se publica una vez | `RELIABLE` + `TRANSIENT_LOCAL` + `depth` 1 | Los nodos que arrancan tarde también lo necesitan |
| Eventos que no deben perderse (alarmas, transiciones) | `RELIABLE` + `KEEP_ALL` o `depth` grande | Que la cola no los descarte |
| Suscriptor «universal» (herramientas, grabación) | `BEST_EFFORT` en la suscripción | Es compatible con publicadores de ambos tipos |

Regla práctica: **suscríbete con el QoS menos exigente que te sirva** y **publica con el más exigente que puedas permitirte**; así maximizas la compatibilidad.

## 3. Ejemplo guiado

Tres nodos, en Python y en C++:

- `qos_talker` publica `std_msgs/msg/String` numerados (`"17:"` + relleno opcional) en `/qos_chatter`. Su QoS se configura con los parámetros `reliability`, `durability`, `history`, `depth` y `deadline_ms`; además, `rate_hz` (10.0) y `payload_size` (0 bytes). Avisa si un suscriptor pide un QoS incompatible.
- `qos_listener` se suscribe a `/qos_chatter` con el QoS de los mismos parámetros, **cuenta los mensajes perdidos** a partir de los huecos en la numeración y, cada 2 s, escribe un resumen. `process_ms` simula un callback lento. Avisa de las incompatibilidades y de los mensajes perdidos que notifique el middleware.
- `map_publisher` publica **una vez** un mapa `nav_msgs/msg/OccupancyGrid` de 20 x 20 celdas de 0.1 m (paredes en el borde y un bloque en el centro) en `/map`, con `RELIABLE` + `TRANSIENT_LOCAL` + `depth` 1, y sigue vivo.

```mermaid
flowchart LR
    T["qos_talker<br/>reliability, durability,<br/>history, depth, deadline_ms"] -->|publica| C(["/qos_chatter<br/>std_msgs/msg/String"])
    C --> L["qos_listener<br/>mismos parámetros + process_ms"]
    MP["map_publisher<br/>RELIABLE + TRANSIENT_LOCAL, depth 1"] -->|"una vez"| M(["/map<br/>nav_msgs/msg/OccupancyGrid"])
    M -.->|"llega tarde"| E["ros2 topic echo /map<br/>o map_listener (ejercicio 2)"]
    class T,L,MP,E rosnode
    class C,M topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

### 3.1 Python

Código completo en [`ros2_ws/src/m2_4_qos_py`](../../ros2_ws/src/m2_4_qos_py/).

```text
m2_4_qos_py/
├── package.xml               ← depend: rclpy, std_msgs, nav_msgs
├── setup.py                  ← entry_points: qos_talker, qos_listener, map_publisher
├── setup.cfg
├── resource/m2_4_qos_py
├── m2_4_qos_py/
│   ├── __init__.py
│   ├── py.typed
│   ├── qos_utils.py          ← parámetros → QoSProfile (lo comparten talker y listener)
│   ├── qos_talker.py
│   ├── qos_listener.py
│   └── map_publisher.py
└── test/                     ← linters
```

**Construir el perfil a partir de parámetros** (`qos_utils.py`). `QoSProfile` recibe cada política por nombre; las enumeraciones están en `rclpy.qos`:

```python
RELIABILITY = {
    'reliable': ReliabilityPolicy.RELIABLE,
    'best_effort': ReliabilityPolicy.BEST_EFFORT,
}
# DURABILITY y HISTORY, igual

def qos_from_parameters(node: Node) -> QoSProfile:
    node.declare_parameter('reliability', 'reliable')
    ...
    qos = QoSProfile(
        reliability=RELIABILITY[rel], durability=DURABILITY[dur],
        history=HISTORY[hist], depth=depth)
    if deadline_ms > 0:
        qos.deadline = Duration(nanoseconds=deadline_ms * 1_000_000)
    return qos
```

**Publicador con evento de QoS incompatible** (`qos_talker.py`). Los callbacks de eventos se agrupan en un `PublisherEventCallbacks` y se pasan con `event_callbacks=`:

```python
events = PublisherEventCallbacks(incompatible_qos=self.on_incompatible_qos)
self.publisher_ = self.create_publisher(
    String, '/qos_chatter', qos, event_callbacks=events)

def on_incompatible_qos(self, info: QoSOfferedIncompatibleQoSInfo) -> None:
    policy = qos_policy_name_from_kind(info.last_policy_kind)   # p. ej. 'RELIABILITY'
    self.get_logger().warning(
        f'QoS incompatible con un suscriptor: política {policy} '
        f'(total: {info.total_count})')
```

**Suscriptor que cuenta pérdidas** (`qos_listener.py`). En el lado del suscriptor, `SubscriptionEventCallbacks` admite también `message_lost`:

```python
events = SubscriptionEventCallbacks(
    incompatible_qos=self.on_incompatible_qos,
    message_lost=self.on_message_lost)
self.subscription_ = self.create_subscription(
    String, '/qos_chatter', self.chatter_callback, qos, event_callbacks=events)

def chatter_callback(self, msg: String) -> None:
    seq = int(msg.data.split(':', 1)[0])
    if self.last_seq_ and seq > self.last_seq_ + 1:
        self.lost_ += seq - self.last_seq_ - 1        # hueco en la numeración
    self.last_seq_ = seq
    self.received_ += 1
    if self.process_s_ > 0.0:
        # ERROR TÍPICO: trabajo lento dentro del callback. La cola KEEP_LAST se
        # llena y se descartan los mensajes antiguos, aunque sea RELIABLE.
        time.sleep(self.process_s_)
```

**El mapa con memoria** (`map_publisher.py`):

```python
# Perfil de map_server (Nav2): RELIABLE, TRANSIENT_LOCAL y profundidad 1.
qos = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
    depth=1)
self.publisher_ = self.create_publisher(OccupancyGrid, '/map', qos)
...
self.publisher_.publish(msg)      # una sola vez, en el constructor
# ERROR TÍPICO: terminar el programa justo después de publicar. El mensaje
# guardado vive en el publicador: por eso main() sigue haciendo spin.
```

**Compilar y ejecutar:**

```bash
cd ros2_ws
colcon build --symlink-install --packages-select m2_4_qos_py
source install/setup.bash
ros2 run m2_4_qos_py qos_talker          # terminal 1
ros2 run m2_4_qos_py qos_listener        # terminal 2
```

Salida esperada:

```text
[INFO] [1797719881.291089610] [qos_talker]: Publicando en /qos_chatter con RELIABLE, VOLATILE, KEEP_LAST(10) a 10.0 Hz (relleno: 0 bytes)
[INFO] [1797719881.389691772] [qos_talker]: Mensajes publicados: 1
[INFO] [1797719883.488757236] [qos_talker]: Mensajes publicados: 22
[INFO] [1797719885.489346165] [qos_talker]: Mensajes publicados: 42
```

```text
[INFO] [1797719881.273972296] [qos_listener]: Escuchando /qos_chatter con RELIABLE, VOLATILE, KEEP_LAST(10) (procesado simulado: 0 ms)
[INFO] [1797719883.271022925] [qos_listener]: Recibidos 19, perdidos 0 (último: 19)
[INFO] [1797719885.272147195] [qos_listener]: Recibidos 39, perdidos 0 (último: 39)
```

**Ahora, rompe la compatibilidad:** reinicia el talker con `-p reliability:=best_effort`. Los dos extremos lo detectan y el listener deja de recibir:

```bash
ros2 run m2_4_qos_py qos_talker --ros-args -p reliability:=best_effort
```

```text
[INFO] [1797718173.753546545] [qos_talker]: Publicando en /qos_chatter con BEST_EFFORT, VOLATILE, KEEP_LAST(10) a 10.0 Hz (relleno: 0 bytes)
[WARN] [1797718173.753976333] [qos_talker]: QoS incompatible con un suscriptor: política RELIABILITY (total: 1)
```

```text
[WARN] [1797718183.207691846] [qos_listener]: QoS incompatible con un publicador: política RELIABILITY (total: 1)
[INFO] [1797718185.207263763] [qos_listener]: Recibidos 0, perdidos 0 (último: 0)
```

**El mapa para quien llega tarde:** arranca `map_publisher` y, unos segundos después, pide el mapa desde otra terminal:

```bash
ros2 run m2_4_qos_py map_publisher                                   # terminal 1
ros2 topic echo --once /map nav_msgs/msg/OccupancyGrid --field info  # terminal 2, más tarde
```

```text
[INFO] [1797718213.396020806] [map_publisher]: Mapa publicado una vez en /map: 20x20 celdas de 0.10 m (85 ocupadas), TRANSIENT_LOCAL
```

```text
map_load_time:
  sec: 0
  nanosec: 0
resolution: 0.10000000149011612
width: 20
height: 20
origin:
  position:
    x: -1.0
    y: -1.0
    z: 0.0
  orientation:
    x: 0.0
    y: 0.0
    z: 0.0
    w: 1.0
---
```

`ros2 topic echo` llegó 4 s tarde y aun así recibió el mapa: por defecto adapta su QoS al del publicador (pide `TRANSIENT_LOCAL` si el publicador lo ofrece). Con `--qos-durability volatile` no recibe nada (ejercicio 2).

### 3.2 C++

Código completo en [`ros2_ws/src/m2_4_qos_cpp`](../../ros2_ws/src/m2_4_qos_cpp/).

```text
m2_4_qos_cpp/
├── package.xml               ← depend: rclcpp, std_msgs, nav_msgs
├── CMakeLists.txt            ← 3 ejecutables (bucle foreach para talker y listener)
└── src/
    ├── qos_utils.hpp         ← solo cabecera: parámetros → rclcpp::QoS
    ├── qos_talker.cpp
    ├── qos_listener.cpp
    └── map_publisher.cpp
```

**`rclcpp::QoS`** exige la política de historial en el constructor y el resto se encadena con métodos:

```cpp
rclcpp::QoS qos = (hist == "keep_all") ?
  rclcpp::QoS(rclcpp::KeepAll()) :
  rclcpp::QoS(rclcpp::KeepLast(static_cast<size_t>(depth)));
qos.reliable();               // o qos.best_effort()
qos.durability_volatile();    // o qos.transient_local()
if (deadline_ms > 0) {
  qos.deadline(std::chrono::milliseconds(deadline_ms));
}
// El mapa: rclcpp::QoS(rclcpp::KeepLast(1)).reliable().transient_local()
```

**Eventos de QoS.** Se configuran en `PublisherOptions` / `SubscriptionOptions` y se pasan como último argumento:

```cpp
rclcpp::SubscriptionOptions options;
options.event_callbacks.incompatible_qos_callback =
  [this](rclcpp::QOSRequestedIncompatibleQoSInfo & info) {
    RCLCPP_WARN(
      get_logger(), "QoS incompatible con un publicador: política %s (total: %d)",
      m2_4_qos_cpp::policy_name(info.last_policy_kind).c_str(), info.total_count);
  };
options.event_callbacks.message_lost_callback =
  [this](rclcpp::QOSMessageLostInfo & info) {...};
subscription_ = create_subscription<std_msgs::msg::String>(
  "/qos_chatter", qos,
  [this](const std_msgs::msg::String & msg) {chatter_callback(msg);}, options);
```

`rclcpp::qos_policy_name_from_kind()` devuelve `"RELIABILITY_QOS_POLICY"`, mientras que la de `rclpy` devuelve `"RELIABILITY"`. `policy_name()` (en `qos_utils.hpp`) quita el sufijo para que los dos lenguajes escriban exactamente lo mismo.

**Parámetros enteros.** Los parámetros enteros de ROS 2 son de 64 bits: se declaran con `declare_parameter<int64_t>(...)`. Con `declare_parameter<int>` el valor devuelto es igualmente de 64 bits, y un `%d` en el log da un aviso de formato con `-Wall`.

**Compilar y ejecutar:**

```bash
colcon build --symlink-install --packages-select m2_4_qos_cpp
source install/setup.bash
ros2 run m2_4_qos_cpp qos_talker          # terminal 1
ros2 run m2_4_qos_cpp qos_listener        # terminal 2
ros2 run m2_4_qos_cpp map_publisher       # opcional
```

```text
[INFO] [1797719893.585166726] [qos_talker]: Publicando en /qos_chatter con RELIABLE, VOLATILE, KEEP_LAST(10) a 10.0 Hz (relleno: 0 bytes)
[INFO] [1797719893.685526040] [qos_talker]: Mensajes publicados: 1
[INFO] [1797719895.785317962] [qos_talker]: Mensajes publicados: 22
```

```text
[INFO] [1797719893.576570061] [qos_listener]: Escuchando /qos_chatter con RELIABLE, VOLATILE, KEEP_LAST(10) (procesado simulado: 0 ms)
[INFO] [1797719895.576786093] [qos_listener]: Recibidos 19, perdidos 0 (último: 19)
```

Los nodos de Python y de C++ son intercambiables: un `qos_talker` de Python con un `qos_listener` de C++ (o al revés) producen la misma salida, incluidos los avisos de incompatibilidad. Los de C++ con `reliability:=best_effort` en el talker:

```text
[WARN] [1797718183.203435990] [qos_talker]: QoS incompatible con un suscriptor: política RELIABILITY (total: 1)
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Perfil | `QoSProfile(reliability=..., durability=..., history=..., depth=...)` | `rclcpp::QoS(rclcpp::KeepLast(n)).reliable().transient_local()` |
| Perfil de sensores | `qos_profile_sensor_data` | `rclcpp::SensorDataQoS()` |
| Deadline | `qos.deadline = Duration(nanoseconds=...)` | `qos.deadline(std::chrono::milliseconds(...))` |
| Eventos del publicador | `PublisherEventCallbacks(incompatible_qos=cb)` + `event_callbacks=` | `PublisherOptions` → `event_callbacks.incompatible_qos_callback` |
| Eventos del suscriptor | `SubscriptionEventCallbacks(incompatible_qos=..., message_lost=..., deadline=...)` | `SubscriptionOptions` → `event_callbacks.*_callback` |
| Nombre de la política | `qos_policy_name_from_kind()` → `RELIABILITY` | `rclcpp::qos_policy_name_from_kind()` → `RELIABILITY_QOS_POLICY` |
| Código compartido | Módulo `qos_utils.py` | Cabecera `qos_utils.hpp` (funciones `inline`) |
| Parámetro entero | `int` de Python | `int64_t` |

## 4. Inspección y depuración

**Ver el QoS de cada extremo.** `ros2 topic info -v` es la herramienta principal: compara las líneas `Reliability` y `Durability` del publicador y del suscriptor.

```bash
ros2 topic info -v /qos_chatter
```

```text
Type: std_msgs/msg/String

Publisher count: 1

Node name: qos_talker
Node namespace: /
Topic type: std_msgs/msg/String
...
Endpoint type: PUBLISHER
QoS profile:
  Reliability: BEST_EFFORT
  History (Depth): KEEP_LAST (10)
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite

Subscription count: 1

Node name: qos_listener
...
Endpoint type: SUBSCRIPTION
QoS profile:
  Reliability: RELIABLE
  History (Depth): KEEP_LAST (10)
  Durability: VOLATILE
  ...
```

`Subscription count: 1` aunque no se conectan: `ros2 topic info` cuenta los extremos que **existen**, no los que están conectados.

**Suscribirse desde la terminal con un QoS concreto.** `ros2 topic echo` (y `ros2 topic hz`, `ros2 topic pub`) aceptan `--qos-reliability`, `--qos-durability`, `--qos-depth`, `--qos-history` y `--qos-profile` (p. ej. `sensor_data`). Sin ellas, `echo` adapta su QoS al del publicador. Si fuerzas uno incompatible, avisa:

```bash
ros2 topic echo --qos-reliability reliable /qos_chatter std_msgs/msg/String
```

```text
[WARN] [1797718838.659432737] [_ros2cli_354729]: New publisher discovered on topic '/qos_chatter', offering incompatible QoS. No messages will be received from it. Last incompatible policy: RELIABILITY
```

**Middleware y entorno.** Si dos nodos no se ven en absoluto (ni siquiera en `ros2 topic info`), el problema no es el QoS: revisa `ROS_DOMAIN_ID` y `RMW_IMPLEMENTATION` en las dos terminales (`printenv | grep -E 'ROS|RMW'`).

**QoS de nodos ajenos.** Muchos nodos declaran parámetros `qos_overrides.<topic>.<publisher|subscription>.<política>` que permiten cambiar su QoS sin tocar el código (verás algunos con `ros2 param list`). Lo explica la guía de [*QoS overrides*](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/Working-with-topics/Configuring-QoS-Overrides.html).

**En RViz**, cada display (Map, LaserScan, Image…) tiene en sus propiedades un apartado *Topic* con *Reliability Policy*, *Durability Policy* y *Depth*. Para ver un mapa publicado con `TRANSIENT_LOCAL`, la durabilidad del display debe ser *Transient Local*.

![Display Map de RViz con la durabilidad Transient Local mostrando el mapa de map_publisher](assets/2_4_rviz_map_transient_local.png)

El display *Map* de la captura está configurado con *Durability Policy: Transient Local* (se ve al desplegar Map → Topic). RViz se abrió después de que `map_publisher` publicara su único mensaje, y aun así recibe el mapa. El aviso naranja del estado global solo indica que ningún nodo publica una TF para el frame `map`.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| El suscriptor no recibe nada; nombre y tipo correctos | QoS incompatibles (p. ej. suscriptor `RELIABLE` y publicador `BEST_EFFORT`) | `ros2 topic info -v` y compara; suscríbete con `qos_profile_sensor_data` / `SensorDataQoS()` a los sensores |
| Aviso `New publisher discovered on topic ..., offering incompatible QoS` | Lo mismo, detectado por ROS 2 | La última política de la línea dice cuál cambiar |
| RViz o un nodo nuevo no recibe el mapa | El suscriptor pide `VOLATILE` y el mapa se publicó antes de conectarse | Suscríbete con `TRANSIENT_LOCAL` |
| Nadie recibe el mapa si se suscribe tarde, ni siquiera con `TRANSIENT_LOCAL` | El publicador terminó tras publicar, o publica con `VOLATILE` | Mantén vivo el publicador y usa `TRANSIENT_LOCAL` en los dos extremos |
| Suscriptor `TRANSIENT_LOCAL` que no recibe nada de un publicador normal | Pide más de lo que se ofrece: política `DURABILITY` incompatible | Usa `VOLATILE` en el suscriptor o `TRANSIENT_LOCAL` en el publicador |
| Se pierden mensajes con `RELIABLE` | Callback lento: la cola `KEEP_LAST` se llena y descarta | Callback más rápido, `depth` mayor, `KEEP_ALL` o procesar en otro hilo (módulo [2.5](2_5_executors.md)) |
| Con `KEEP_ALL`, el retraso crece sin parar | El consumidor no da abasto y la cola crece | `KEEP_ALL` solo si el consumidor es, en media, más rápido que el productor |
| Imágenes viejas y congeladas en una red mala | `RELIABLE` reenvía datos que ya no interesan | `BEST_EFFORT` para flujos de sensores |
| El evento `message_lost` nunca salta | Tu RMW no lo implementa (Cyclone DDS en nuestras pruebas) | Cuenta las pérdidas en la aplicación (números de secuencia) |
| Aviso `system rmem_max (...) is lower than the recommended minimum` (Cyclone DDS) | Búfer de recepción del sistema pequeño | Es un aviso; con mensajes muy grandes puede causar pérdidas. Se sube con `sudo sysctl -w net.core.rmem_max=8388608` |
| Dos nodos no se ven ni en `ros2 node list` | Distinto `ROS_DOMAIN_ID` o `RMW_IMPLEMENTATION` | `printenv \| grep -E 'ROS\|RMW'` en ambas terminales |
| (C++) Aviso de formato al escribir un parámetro entero con `%d` | Los enteros de ROS 2 son de 64 bits | `declare_parameter<int64_t>` y conviértelo si hace falta |

## 6. Ejercicios

Las soluciones están en [soluciones/2_4_qos_dds.md](soluciones/2_4_qos_dds.md).

**Ejercicio 1: diagnosticar una incompatibilidad.** Un compañero te dice que «el topic `/qos_chatter` no funciona». Reprodúcelo con `qos_talker --ros-args -p reliability:=best_effort` y `qos_listener` (con su QoS por defecto) y, **sin leer el código**, averigua por qué no llegan mensajes usando `ros2 topic info -v` y `ros2 topic echo`. Propón dos formas de arreglarlo. Después, repite con `qos_talker` normal y `qos_listener --ros-args -p durability:=transient_local`: ¿qué política falla ahora?

<details><summary>Pista</summary>

Compara las líneas `Reliability` y `Durability` del publicador y del suscriptor. ¿Quién pide más de lo que el otro ofrece? Puedes arreglarlo cambiando cualquiera de los dos extremos, pero no es lo mismo cambiar el publicador (afecta a todos sus suscriptores) que el suscriptor.

</details>

[Ver solución](soluciones/2_4_qos_dds.md#ejercicio-1)

**Ejercicio 2: mapa *transient local* con un suscriptor tardío.** Escribe un nodo `map_listener` (Python y C++) que se suscriba a `/map` con la durabilidad indicada por un parámetro `durability` (`transient_local` o `volatile`) y que escriba un resumen del mapa al recibirlo, o un aviso si pasados 3 s no ha llegado nada. Arranca `map_publisher`, espera unos segundos y prueba el listener con las dos durabilidades.

<details><summary>Pista</summary>

El aviso es un timer que se ejecuta una sola vez: en el callback, cancélalo (`self.timer_.cancel()` / `timer_->cancel()`). Para contar las celdas ocupadas, cuenta los valores `100` de `msg.data`.

</details>

[Ver solución](soluciones/2_4_qos_dds.md#ejercicio-2)

**Ejercicio 3: *best effort* frente a *reliable*.** Diseña y ejecuta un experimento **reproducible** (sin `sudo` ni herramientas de red) para medir cuántos mensajes se pierden con `BEST_EFFORT` y con `RELIABLE`. Usa `qos_talker` y `qos_listener` (parámetros `rate_hz`, `payload_size`, `process_ms`, `depth`, `history`) y prueba al menos dos causas de pérdida distintas: un consumidor lento y mensajes muy grandes. Repite cada medida varias veces y resume los resultados en una tabla. ¿Cuándo pierde mensajes `RELIABLE`? ¿Qué cambia con `KEEP_ALL`?

<details><summary>Pista</summary>

Consumidor lento: 1000 Hz con `process_ms:=2.0` (el listener solo puede con unos 500 mensajes por segundo). Mensajes grandes: `payload_size:=4000000` (4 MB) a 100 Hz, sin procesado lento. Arranca el listener un segundo después que el talker y para los dos a los 10 s; usa el último resumen del listener. Si tienes Fast DDS y Cyclone DDS instalados, repítelo con `RMW_IMPLEMENTATION` en cada uno.

</details>

[Ver solución](soluciones/2_4_qos_dds.md#ejercicio-3)

**Ejercicio 4 (reto abierto): vigilante de un sensor.** Escribe un nodo `deadline_monitor` (Python y C++) que vigile `/qos_chatter` con la política *deadline* (parámetro `deadline_ms`, 500 por defecto): debe avisar cuando el publicador se calle más de ese tiempo y otra vez cuando vuelva. Para probarlo, congela el `qos_talker` con Ctrl+Z en su terminal y reanúdalo con `fg`. Amplíalo como quieras: vigilar varios topics, publicar el estado en un topic de diagnóstico, usar *liveliness* en lugar de *deadline*…

<details><summary>Pista</summary>

El evento es `deadline` en `SubscriptionEventCallbacks` (Python) o `event_callbacks.deadline_callback` en `SubscriptionOptions` (C++). Ojo con la compatibilidad: el publicador tiene que **ofrecer** un *deadline* igual o menor que el que pides (`qos_talker --ros-args -p deadline_ms:=200`); sin él, no se conectan. El evento salta en cada periodo sin mensajes: guarda un estado para avisar solo una vez.

</details>

[Ver solución](soluciones/2_4_qos_dds.md#ejercicio-4)

## 7. Resumen

- Cada publicador y suscriptor tiene un **perfil de QoS**; el `10` de siempre es «perfil por defecto (`RELIABLE`, `VOLATILE`), profundidad 10».
- **Fiabilidad** (`RELIABLE` / `BEST_EFFORT`), **durabilidad** (`VOLATILE` / `TRANSIENT_LOCAL`), **historial** y **profundidad** son las políticas que ajustarás casi siempre.
- Se conectan solo si **lo pedido no supera lo ofrecido**: un suscriptor `RELIABLE` no recibe de un publicador `BEST_EFFORT`, y uno `TRANSIENT_LOCAL` no recibe de uno `VOLATILE`. No hay error: simplemente no llegan mensajes.
- `ros2 topic info -v` y los **eventos de QoS** (incompatibilidad, *deadline*, mensajes perdidos) son las herramientas para diagnosticarlo.
- Para sensores, `qos_profile_sensor_data` / `SensorDataQoS()`; para mapas y datos que se publican una vez, `RELIABLE` + `TRANSIENT_LOCAL` + `depth` 1, con el publicador vivo.
- `RELIABLE` no evita las pérdidas por una cola `KEEP_LAST` llena; `KEEP_ALL` las evita a costa de retraso y memoria.
- El middleware (RMW) se elige con `RMW_IMPLEMENTATION`: Fast DDS por defecto, Cyclone DDS como alternativa y Zenoh (módulo 3.9). Usa el mismo en todo el sistema.

## 8. Para saber más

- [Calidad de servicio (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html)
- [QoS en redes con pérdidas (tutorial)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/Working-with-topics/Quality-of-Service.html)
- [Cambiar el QoS de un nodo con parámetros (*QoS overrides*)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/Working-with-topics/Configuring-QoS-Overrides.html)
- [QoS al grabar y reproducir bags](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Overriding-QoS-Policies-For-Recording-And-Playback.html)
- [Implementaciones de middleware (RMW)](https://docs.ros.org/en/rolling/ROS-Framework/middleware/About-Middleware-Implementations.html)
- [Trabajar con varias implementaciones de RMW](https://docs.ros.org/en/rolling/Get-Started/Installation/RMW-Implementations/Working-with-multiple-RMW-implementations.html)
- [Cyclone DDS en ROS 2](https://docs.ros.org/en/rolling/Get-Started/Installation/RMW-Implementations/DDS-Implementations/Working-with-Eclipse-CycloneDDS.html)
- [Zenoh en ROS 2](https://docs.ros.org/en/rolling/Get-Started/Installation/RMW-Implementations/Non-DDS-Implementations/Working-with-Zenoh.html)
- [Ajuste de DDS (*DDS tuning*)](https://docs.ros.org/en/rolling/Developer-Tools/Build/DDS-tuning.html)
- [El ID de dominio](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Domain-ID.html)
- [Artículo de diseño: QoS en ROS 2](https://design.ros2.org/articles/qos.html)
- [Artículo de diseño: *deadline*, *liveliness* y *lifespan*](https://design.ros2.org/articles/qos_deadline_liveliness_lifespan.html)
- [Artículo de diseño: ROS sobre DDS](https://design.ros2.org/articles/ros_on_dds.html)

[⬅ Anterior](2_3_gazebo.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_5_executors.md)
