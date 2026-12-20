# 3.9 Sistemas distribuidos y micro-ROS

[⬅ Anterior](3_8_moveit2.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_10_rendimiento_reproducibilidad.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Namespaces: varios robots en un mismo grafo](#21-namespaces-varios-robots-en-un-mismo-grafo)
  - [2.2 Dominios y alcance del descubrimiento: grafos separados](#22-dominios-y-alcance-del-descubrimiento-grafos-separados)
  - [2.3 El middleware: DDS o Zenoh](#23-el-middleware-dds-o-zenoh)
  - [2.4 micro-ROS: ROS 2 en un microcontrolador](#24-micro-ros-ros-2-en-un-microcontrolador)
  - [2.5 Cuándo usar cada mecanismo](#25-cuándo-usar-cada-mecanismo)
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

- Simular dos robots en el mismo mundo, cada uno en su **namespace**, y escribir nodos que trabajen con toda la flota.
- Separar sistemas que comparten red con [`ROS_DOMAIN_ID`](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Domain-ID.html) y limitar el descubrimiento con `ROS_AUTOMATIC_DISCOVERY_RANGE` y `ROS_STATIC_PEERS`.
- Explicar qué es el middleware (RMW) de ROS 2 y cambiar de DDS a [Zenoh](https://docs.ros.org/en/rolling/Get-Started/Installation/RMW-Implementations/Non-DDS-Implementations/Working-with-Zenoh.html).
- Describir la arquitectura de [micro-ROS](https://micro.vulcanexus.org/) (cliente en el microcontrolador + agente en el PC) y arrancar el agente.
- Probar una cadena de micro-ROS sin hardware con un nodo que simula la placa.

## 1. El problema

En el laboratorio hay dos robots iguales en la misma red WiFi, ejecutando el mismo software. Los dos publican `/scan` y `/odom` y escuchan `/cmd_vel`: la orden de teleoperación que era para uno mueve a los dos, y la odometría de uno se mezcla con la del otro. Además, en la misma red trabaja otro equipo con sus propios robots, y todos los nodos de todos los equipos se descubren entre sí: más tráfico, `ros2 topic list` lleno de topics ajenos y riesgo de mover un robot que no es el tuyo. Por último, quieres leer una IMU barata conectada a un microcontrolador que no puede ejecutar ROS 2 ni DDS (unos pocos cientos de KB de RAM).

```mermaid
flowchart LR
    T1[teleop equipo A] --> CV(["/cmd_vel"])
    T2[teleop equipo B] --> CV
    CV --> R1[("robot 1")]
    CV --> R2[("robot 2")]
    CV --> R3[("robot del equipo B")]
    R1 --> OD(["/odom<br/>mezcla de los tres"])
    R2 --> OD
    R3 --> OD
    MCU[("microcontrolador + IMU<br/>sin DDS")] -.-x|"¿cómo entra<br/>en el grafo?"| CV
    class T1,T2 rosnode
    class CV,OD bad
    class R1,R2,R3,MCU hw
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 ofrece un mecanismo para cada nivel del problema:

| Nivel | Mecanismo | Qué consigue |
|---|---|---|
| Robots que deben cooperar (una flota) | **Namespaces** (`/robot1/...`, `/robot2/...`) | Un único grafo en el que cada robot tiene sus propios nombres |
| Sistemas que no deben verse (dos equipos) | **`ROS_DOMAIN_ID`**, `ROS_AUTOMATIC_DISCOVERY_RANGE`, `ROS_STATIC_PEERS` | Grafos separados en la misma red |
| Red difícil (WiFi, Internet, muchos nodos) | **Middleware** (RMW): DDS o Zenoh | Elegir cómo se descubren y viajan los mensajes |
| Microcontroladores | **micro-ROS** | Nodos en la placa, conectados al grafo a través de un agente |

### 2.1 Namespaces: varios robots en un mismo grafo

Un namespace es un prefijo para todos los nombres **relativos** de un nodo ([módulo 1.7](../fase1_basico/1_7_parametros_launch.md)). Si el software del robot usa nombres relativos (`cmd_vel`, `odom`, `scan`), lanzarlo con `PushROSNamespace('robot1')` produce `/robot1/cmd_vel`, `/robot1/odom`… sin cambiar el código. Los nodos que trabajan con toda la flota viven fuera de los namespaces y usan nombres **absolutos**.

El curso incluye una simulación de dos robots, `curso_robot_gazebo/launch/multi_robot.launch.py`:

- **Un solo Gazebo** y un solo `/clock` para todos.
- Por cada robot (`robot1` en (-3, 0) mirando a +X, `robot2` en (3, -1) mirando a -X), dentro de su namespace: `robot_state_publisher`, la inserción en Gazebo y un `ros_gz_bridge` con `expand_gz_topic_names: true` (antepone el namespace a los topics de Gazebo).
- El URDF se procesa con `namespace:=robotN`, que prefija los topics **de Gazebo** del robot (los sensores y el `DiffDrive` publican en `robotN/scan`, `robotN/odom`…).

```mermaid
flowchart LR
    subgraph NS1["namespace /robot1"]
        B1[ros_gz_bridge] --> O1(["/robot1/odom"])
        B1 --> S1(["/robot1/scan"])
        C1(["/robot1/cmd_vel"]) --> B1
        RSP1[robot_state_publisher] --> TF1(["/robot1/tf_static"])
    end
    subgraph NS2["namespace /robot2"]
        B2[ros_gz_bridge] --> O2(["/robot2/odom"])
        B2 --> S2(["/robot2/scan"])
        C2(["/robot2/cmd_vel"]) --> B2
        RSP2[robot_state_publisher] --> TF2(["/robot2/tf_static"])
    end
    GZ[("Gazebo<br/>un mundo, dos robots")] <--> B1
    GZ <--> B2
    O1 --> FM["fleet_monitor<br/>(sin namespace)"]
    O2 --> FM
    FM --> MD(["/fleet/min_distance"])
    class B1,B2,RSP1,RSP2,FM rosnode
    class O1,S1,C1,TF1,O2,S2,C2,TF2,MD topic
    class GZ hw
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

**¿Y TF?** Los *frames* no tienen namespace: si los dos robots publicaran `odom → base_footprint` en el mismo `/tf`, el árbol sería incoherente. Hay dos soluciones:

| Opción | Cómo | Ventaja | Inconveniente |
|---|---|---|---|
| Un árbol TF por robot (la del curso) | Remapear `/tf` → `tf` y `/tf_static` → `tf_static`: cada robot usa `/robotN/tf` | La configuración de un robot (Nav2, EasyNav) vale tal cual para el otro; es lo que hace `nav2_bringup` | Para ver los dos robots en RViz hace falta una instancia por robot (o un nodo que los una) |
| Un único árbol con prefijos | Parámetro `frame_prefix` de `robot_state_publisher` (`robot1/base_link`…) | Un solo árbol: un RViz para toda la flota | Hay que cambiar los nombres de *frame* en todos los archivos de configuración |

### 2.2 Dominios y alcance del descubrimiento: grafos separados

Con DDS, cada nodo anuncia su existencia por *multicast* a toda la subred, y todos los nodos con el **mismo `ROS_DOMAIN_ID`** forman un único grafo. Cambiar el dominio separa grafos completos: no se ven ni se interfieren, aunque compartan red y máquina.

```mermaid
flowchart TB
    subgraph RED["Misma red WiFi"]
        subgraph D32["ROS_DOMAIN_ID=32 (equipo A)"]
            A1[robot1] --- A2[robot2] --- A3[PC de control A]
        end
        subgraph D33["ROS_DOMAIN_ID=33 (equipo B)"]
            B1[robot B] --- B3[PC de control B]
        end
    end
    A3 -.-x|"no se descubren"| B3
    class A1,A2,B1 hw
    class A3,B3 rosnode
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

- **`ROS_DOMAIN_ID`**: un número (0 por defecto). Según la [documentación](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Domain-ID.html), los valores seguros son de 0 a 101 (cada dominio usa un rango de puertos UDP).
- **`ROS_AUTOMATIC_DISCOVERY_RANGE`**: hasta dónde se busca automáticamente ([guía](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Improved-Dynamic-Discovery.html)): `SUBNET` (por defecto), `LOCALHOST` (solo esta máquina: ideal para simular sin molestar a nadie), `OFF` (nada, ni siquiera en la misma máquina) y `SYSTEM_DEFAULT` (no cambia la configuración del middleware).
- **`ROS_STATIC_PEERS`**: lista de direcciones separadas por `;` con las que conectar aunque no estén al alcance del descubrimiento automático (por ejemplo, `LOCALHOST` + la IP del robot).

> El equipo de referencia del curso define `ROS_DOMAIN_ID=32` en su entorno (módulo 0). Comprueba siempre tus variables con `printenv | grep -E 'ROS|RMW'`.

### 2.3 El middleware: DDS o Zenoh

El **RMW** (*ROS middleware interface*) es la capa que hace llegar los mensajes. ROS 2 permite cambiarlo con la variable `RMW_IMPLEMENTATION` sin recompilar ([guía](https://docs.ros.org/en/rolling/Get-Started/Installation/RMW-Implementations/Working-with-multiple-RMW-implementations.html)):

| RMW | Paquete | Descubrimiento | Comentario |
|---|---|---|---|
| Fast DDS | `rmw_fastrtps_cpp` | *Multicast* (o servidor de descubrimiento) | El predeterminado de ROS 2 |
| Cyclone DDS | `rmw_cyclonedds_cpp` | *Multicast* | El que usa el equipo de referencia del curso |
| Zenoh | `rmw_zenoh_cpp` | A través de un **router** (`rmw_zenohd`) | Pensado para WiFi, muchos nodos e Internet; menos tráfico de descubrimiento |

```mermaid
flowchart LR
    subgraph DDS["DDS: todos con todos"]
        N1[nodo] <--> N2[nodo]
        N2 <--> N3[nodo]
        N1 <--> N3
    end
    subgraph Z["Zenoh: descubrimiento por router"]
        Z1[nodo] --> ZR[("rmw_zenohd<br/>router")]
        Z2[nodo] --> ZR
        Z3[nodo] --> ZR
        Z1 <-.->|"datos directos"| Z2
    end
    class N1,N2,N3,Z1,Z2,Z3 rosnode
    class ZR tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

Todos los procesos que deban comunicarse tienen que usar **el mismo RMW**: un nodo con Zenoh no ve a uno con DDS. Con Zenoh, además, hace falta un router en marcha (`ros2 run rmw_zenoh_cpp rmw_zenohd`); sin él, los nodos arrancan pero no se descubren. Las variables `ROS_AUTOMATIC_DISCOVERY_RANGE` y `ROS_STATIC_PEERS` **no** se aplican a `rmw_zenoh`, que se configura con sus propios archivos ([rmw_zenoh](https://github.com/ros2/rmw_zenoh)).

> **Nota de instalación:** `rmw_zenoh_cpp` está publicado en apt para Rolling y está declarado en los `package.xml` de este módulo, así que `rosdep install --from-paths src --ignore-src -r -y` lo instala. La salida del [ejercicio 2](soluciones/3_9_distribuido_microros.md#ejercicio-2) se obtuvo primero en un contenedor `ros:rolling` (Ubuntu 26.04) y se repitió después en el equipo de referencia con el paquete instalado por rosdep (versión 0.14.2): el comportamiento es el mismo.

### 2.4 micro-ROS: ROS 2 en un microcontrolador

[micro-ROS](https://micro.vulcanexus.org/docs/overview/) lleva el modelo de ROS 2 (nodos, topics, servicios, parámetros) a microcontroladores con un RTOS (FreeRTOS, Zephyr, NuttX) o *bare metal*. En la placa no corre DDS, sino un cliente **XRCE-DDS** (*DDS for eXtremely Resource Constrained Environments*), muy ligero, que habla por serie, UDP o USB con un **agente** que corre en el PC. El agente crea en el grafo de ROS 2, en nombre de la placa, los publicadores y suscriptores que esta le pide.

```mermaid
sequenceDiagram
    participant MCU as Placa (cliente micro-ROS, rclc)
    participant AG as micro_ros_agent (PC)
    participant ROS as Grafo de ROS 2 (DDS)
    MCU->>AG: crear sesión (serie o UDP)
    MCU->>AG: crear nodo mcu_imu y publicador /mcu/imu
    AG->>ROS: crea el participante y el publicador DDS
    loop a 20 Hz
        MCU->>AG: muestra de la IMU (XRCE-DDS, best effort)
        AG->>ROS: publica sensor_msgs/Imu en /mcu/imu
    end
    Note over AG,ROS: El resto del sistema ve un nodo más.<br/>No sabe que está en una placa.
```

- El código de la placa se escribe en C con **rclc** (la API de micro-ROS sobre `rcl`) y se compila con las herramientas de cada plataforma ([micro_ros_platformio](https://github.com/micro-ROS/micro_ros_platformio), [micro_ros_arduino](https://github.com/micro-ROS/micro_ros_arduino) o [micro_ros_setup](https://github.com/micro-ROS/micro_ros_setup)).
- El **agente** ([micro-ROS-Agent](https://github.com/micro-ROS/micro-ROS-Agent)) es un ejecutable del PC. El proyecto publica una imagen Docker oficial, [`microros/micro-ros-agent`](https://hub.docker.com/r/microros/micro-ros-agent), con una etiqueta por distribución (también `rolling`).

> **Nota de Rolling:** el paquete `micro_ros_agent` **no** está publicado en apt para Rolling (`apt-cache policy ros-rolling-micro-ros-agent` no da ningún candidato), aunque el paquete aparece en [index.ros.org](https://index.ros.org/p/micro_ros_agent/). Alternativas: la imagen Docker oficial `microros/micro-ros-agent:rolling` (la que se usa en el curso, verificada: Ubuntu 26.04, se descarga como una imagen de 891 MB) o compilar el agente con `micro_ros_setup` en un workspace aparte. La imagen usa Fast DDS (`rmw_fastrtps_cpp`) para su lado ROS 2.
>
> **Web del proyecto:** `micro.ros.org` redirige ahora a [micro.vulcanexus.org](https://micro.vulcanexus.org/), y algunos enlaces antiguos a su documentación devuelven 404. Los enlaces de este módulo apuntan a la web nueva.

### 2.5 Cuándo usar cada mecanismo

- **Namespaces** siempre que haya más de un robot (o más de un sensor igual) en el **mismo** sistema. Escribe tus nodos con nombres relativos desde el principio: es gratis y te prepara para ello.
- **`ROS_DOMAIN_ID`** para que sistemas independientes no se vean (equipos, puestos de un aula, simulación y robot real). `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` para simular sin salir de tu máquina.
- **Zenoh** cuando DDS sufra en la red: WiFi con muchos nodos, robots que entran y salen, comunicación a través de Internet. Mide antes de cambiar (módulo 3.10).
- **micro-ROS** cuando quieras que un microcontrolador sea un nodo más (parámetros, servicios, QoS). Si solo necesitas leer un sensor, un *driver* en el PC que lea el puerto serie puede ser más sencillo.

## 3. Ejemplo guiado

`fleet_monitor`, en Python y en C++ con el mismo comportamiento, vigila la flota de la simulación de dos robots:

1. Se suscribe a `/robot1/odom` y `/robot2/odom` (la lista de robots es un parámetro).
2. Pasa cada posición de la odometría (cuyo origen es el punto donde apareció **cada** robot) al *frame* común del mundo con la pose inicial de cada robot: `x_mundo = x0 + cos(yaw0)·x − sin(yaw0)·y`, `y_mundo = y0 + sin(yaw0)·x + cos(yaw0)·y`.
3. Una vez por segundo publica en `/fleet/min_distance` (`std_msgs/Float64`) la menor distancia entre dos robots y avisa con `WARN` si baja de `warning_distance` (1.5 m).

Parámetros: `robots` (`['robot1', 'robot2']`), `initial_poses` (`[-3.0, 0.0, 0.0, 3.0, -1.0, 3.14]`: x, y, yaw de cada robot seguidos, porque un parámetro no puede ser una lista de listas) y `warning_distance`.

> **Por qué no basta con restar odometrías:** las dos odometrías empiezan en (0, 0). Al arrancar, los dos robots «están» en el origen de su `odom`, aunque en el mundo los separan 6 m. Sin pasar al *frame* del mundo, el monitor diría que están chocando. En un sistema real, ese *frame* común lo da la localización en un mapa compartido (módulo 3.1).

### 3.1 Python

```text
m3_9_distributed_py/
├── package.xml  setup.py  setup.cfg  resource/
├── m3_9_distributed_py/fleet_monitor.py
├── launch/fleet_sim.launch.py      # multi_robot.launch.py + fleet_monitor
└── test/
```

Fragmentos de [`fleet_monitor.py`](../../ros2_ws/src/m3_9_distributed_py/m3_9_distributed_py/fleet_monitor.py):

```python
self.declare_parameter('robots', ['robot1', 'robot2'])
self.declare_parameter('initial_poses', [-3.0, 0.0, 0.0, 3.0, -1.0, 3.14])
...
# Una suscripción por robot, con nombre ABSOLUTO: este nodo no está en el
# namespace de ningún robot. La lambda con valor por defecto (name=name) fija
# el robot de cada callback; sin ella, todas usarían el último de la lista.
self.subs_ = [
    self.create_subscription(
        Odometry, f'/{name}/odom',
        lambda msg, name=name: self.odom_callback(name, msg), 10)
    for name in robots]
self.pub_ = self.create_publisher(Float64, '/fleet/min_distance', 10)
self.timer_ = self.create_timer(1.0, self.report)

def odom_callback(self, name: str, msg: Odometry) -> None:
    p = msg.pose.pose.position
    self.positions_[name] = odom_to_world(self.initial_[name], p.x, p.y)
```

El launch [`fleet_sim.launch.py`](../../ros2_ws/src/m3_9_distributed_py/launch/fleet_sim.launch.py) incluye la simulación de dos robots y arranca el monitor con `use_sim_time` y las mismas poses iniciales.

Compilar y ejecutar:

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to m3_9_distributed_py
source install/setup.bash
ros2 launch m3_9_distributed_py fleet_sim.launch.py            # con la ventana de Gazebo
# Otra terminal: acercar robot1 a robot2 (0.5 m/s durante unos 8 s)
ros2 topic pub -r 10 /robot1/cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
```

Salida real (robot1 a 0.5 m/s durante 8 s y robot2 a 0.25 m/s durante 4 s, y después los dos parados; sin marcas de tiempo):

```text
[fleet_monitor-9] [INFO] [fleet_monitor]: fleet_monitor listo: robot1, robot2; aviso por debajo de 1.50 m
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-3.00, 0.00) | robot2 (3.00, -1.00) | mínima 6.08 m (robot1-robot2)
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-2.52, 0.00) | robot2 (2.72, -1.00) | mínima 5.33 m (robot1-robot2)
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-2.03, 0.00) | robot2 (2.47, -1.00) | mínima 4.61 m (robot1-robot2)
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-1.52, 0.00) | robot2 (2.21, -1.00) | mínima 3.86 m (robot1-robot2)
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-1.02, 0.00) | robot2 (2.00, -1.00) | mínima 3.18 m (robot1-robot2)
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-0.53, 0.00) | robot2 (2.00, -1.00) | mínima 2.72 m (robot1-robot2)
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-0.02, 0.00) | robot2 (2.00, -1.00) | mínima 2.25 m (robot1-robot2)
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (0.47, 0.00) | robot2 (2.00, -1.00) | mínima 1.83 m (robot1-robot2)
[fleet_monitor-9] [WARN] [fleet_monitor]: robot1 (0.96, 0.00) | robot2 (2.00, -1.00) | mínima 1.44 m (robot1-robot2): ¡demasiado cerca!
[fleet_monitor-9] [WARN] [fleet_monitor]: robot1 (1.00, 0.00) | robot2 (2.00, -1.00) | mínima 1.42 m (robot1-robot2): ¡demasiado cerca!
```

Los robots acaban a 1.42 m, a ambos lados de la pared interior del mundo (x = 1.5): el monitor solo mide distancias, no sabe nada de paredes.

![Gazebo con los dos robots del curso en el mismo mundo](assets/3_9_multi_robot_gazebo.png)

### 3.2 C++

```text
m3_9_distributed_cpp/
├── CMakeLists.txt  package.xml
├── src/fleet_monitor.cpp
└── launch/fleet_sim.launch.py
```

Fragmentos de [`fleet_monitor.cpp`](../../ros2_ws/src/m3_9_distributed_cpp/src/fleet_monitor.cpp):

```cpp
const auto robots = declare_parameter<std::vector<std::string>>(
  "robots", {"robot1", "robot2"});
const auto poses = declare_parameter<std::vector<double>>(
  "initial_poses", {-3.0, 0.0, 0.0, 3.0, -1.0, 3.14});
...
for (std::size_t i = 0; i < robots.size(); ++i) {
  const std::string name = robots[i];
  // La lambda captura "name" POR VALOR: cada callback recuerda su robot. Con
  // std::bind habría que añadir el nombre como argumento extra.
  subs_.push_back(
    create_subscription<nav_msgs::msg::Odometry>(
      "/" + name + "/odom", 10,
      [this, name](nav_msgs::msg::Odometry::ConstSharedPtr msg) {
        const auto & p = msg->pose.pose.position;
        positions_[name] = odom_to_world(initial_.at(name), p.x, p.y);
      }));
}
// create_timer usa el reloj del nodo (el de la simulación con use_sim_time),
// igual que create_timer en Python; create_wall_timer usaría el del sistema.
timer_ = create_timer(std::chrono::seconds(1), [this]() {report();});
```

Las suscripciones se guardan en un `std::vector<rclcpp::Subscription<...>::SharedPtr>`: si el `SharedPtr` se destruyera, la suscripción dejaría de existir. `std::map` mantiene los robots en orden alfabético, igual que `sorted()` en Python, para que los logs coincidan.

```bash
colcon build --symlink-install --packages-up-to m3_9_distributed_cpp \
  --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
source install/setup.bash
ros2 launch m3_9_distributed_cpp fleet_sim.launch.py gui:=false
```

Salida real con las mismas órdenes (fragmento):

```text
[fleet_monitor-9] [INFO] [fleet_monitor]: fleet_monitor listo: robot1, robot2; aviso por debajo de 1.50 m
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-3.00, 0.00) | robot2 (3.00, -1.00) | mínima 6.08 m (robot1-robot2)
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-2.55, 0.00) | robot2 (2.75, -1.00) | mínima 5.39 m (robot1-robot2)
...
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (0.44, 0.00) | robot2 (2.01, -1.00) | mínima 1.87 m (robot1-robot2)
[fleet_monitor-9] [WARN] [fleet_monitor]: robot1 (0.92, 0.00) | robot2 (2.01, -1.00) | mínima 1.48 m (robot1-robot2): ¡demasiado cerca!
[fleet_monitor-9] [WARN] [fleet_monitor]: robot1 (0.96, 0.00) | robot2 (2.01, -1.00) | mínima 1.45 m (robot1-robot2): ¡demasiado cerca!
```

Las pequeñas diferencias con Python (unos centímetros) vienen de la simulación, no del código: el instante exacto en que llega la primera orden cambia en cada ejecución.

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Parámetro lista de textos | `declare_parameter('robots', ['robot1', 'robot2'])` | `declare_parameter<std::vector<std::string>>(...)` |
| Callback con datos extra | Lambda con valor por defecto (`name=name`) | Lambda con captura por valor (`[this, name]`) |
| Guardar las suscripciones | Lista de Python | `std::vector` de `SharedPtr` |
| Timer con el reloj del nodo | `create_timer` | `create_timer` (no `create_wall_timer`) |
| Diccionario ordenado de robots | `dict` + `sorted()` | `std::map` |
| Error de configuración | `raise ValueError(...)` | `throw std::invalid_argument(...)` |

## 4. Inspección y depuración

Con `fleet_sim.launch.py` en marcha (salida real):

```text
$ ros2 node list
/clock_bridge
/fleet_monitor
/robot1/robot_state_publisher
/robot1/ros_gz_bridge
/robot2/robot_state_publisher
/robot2/ros_gz_bridge

$ ros2 topic list
/clock
/fleet/min_distance
/parameter_events
/robot1/camera/camera_info
/robot1/camera/image_raw
/robot1/cmd_vel
/robot1/imu
/robot1/joint_states
/robot1/odom
/robot1/robot_description
/robot1/scan
/robot1/tf
/robot1/tf_static
/robot2/...  (los mismos topics)
/rosout
```

Herramientas para un sistema distribuido:

| Orden | Para qué |
|---|---|
| `printenv \| grep -E 'ROS\|RMW'` | Ver dominio, alcance del descubrimiento y RMW de esta terminal: la primera comprobación ante «no se ven» |
| `ros2 doctor --report` | Informe del entorno, incluido el middleware en uso |
| `ros2 run tf2_ros tf2_echo odom base_footprint --ros-args -r /tf:=/robot1/tf -r /tf_static:=/robot1/tf_static` | TF de un robot concreto (cada uno tiene su árbol) |
| `ros2 run rviz2 rviz2 --ros-args -r /tf:=/robot1/tf -r /tf_static:=/robot1/tf_static` | Un RViz para cada robot |
| `ros2 daemon stop` | El demonio de la CLI recuerda el grafo: tras cambiar `ROS_DOMAIN_ID` o el RMW, páralo (o usa `--no-daemon`) |
| `ros2 topic info -v /mcu/imu` | QoS del publicador (útil con micro-ROS, que suele usar *best effort*) |

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| Una orden mueve a los dos robots | Los dos usan `/cmd_vel` (nombres absolutos o sin namespace) | Nombres relativos en el código y `PushROSNamespace` en el launch |
| El nodo de la flota no recibe nada | Se suscribe a `odom` (relativo) sin estar en un namespace: escucha `/odom` | Usa nombres absolutos (`/robot1/odom`) o lanza el nodo en el namespace |
| Todos los callbacks actualizan el mismo robot | Lambda en un bucle de Python sin `name=name` | Valor por defecto en la lambda o `functools.partial` |
| RViz muestra los robots superpuestos o «saltando» | Dos robots publican el mismo *frame* en el mismo `/tf` | Un árbol por robot (remapeo de `/tf`) o `frame_prefix` |
| Dos terminales no se ven | Distinto `ROS_DOMAIN_ID`, distinto RMW o `ROS_AUTOMATIC_DISCOVERY_RANGE=OFF` | `printenv \| grep -E 'ROS\|RMW'` en las dos |
| `ros2 topic list` muestra topics de otro dominio o que ya no existen | El demonio de la CLI conserva el grafo antiguo | `ros2 daemon stop` |
| Con Zenoh: `Unable to connect to a Zenoh router` y nadie se ve | No hay router en marcha | `ros2 run rmw_zenoh_cpp rmw_zenohd` antes que los nodos |
| El agente de micro-ROS arranca pero la placa no aparece | Puerto, transporte o velocidad distintos en la placa y en el agente, o el contenedor sin `--net=host` | Mismos parámetros en los dos lados; `--net=host` para UDP y DDS |
| El suscriptor no recibe la IMU de la placa | Publicador *best effort* y suscriptor *reliable* | `qos_profile_sensor_data` en el suscriptor |

## 6. Ejercicios

**Ejercicio 1 — Dos robots y dos dominios.** (a) Con `fleet_sim.launch.py`, teleopera `robot2` con `teleop_twist_keyboard` hasta provocar el aviso de `fleet_monitor`. (b) Demuestra con `talker` y `listener` que dos procesos con distinto `ROS_DOMAIN_ID` no se comunican, y prueba también `ROS_AUTOMATIC_DISCOVERY_RANGE` con los valores `OFF` y `LOCALHOST`.

<details><summary>Pista</summary>

`teleop_twist_keyboard` publica en `cmd_vel` (relativo): ejecútalo con `--ros-args -r __ns:=/robot2 -p stamped:=true`. Para (b), basta con anteponer la variable a la orden: `ROS_DOMAIN_ID=99 ros2 run demo_nodes_cpp listener`.

</details>

[Ver solución](soluciones/3_9_distribuido_microros.md#ejercicio-1)

**Ejercicio 2 — Cambiar a Zenoh.** Instala `rmw_zenoh_cpp` con rosdep, comprueba que `talker` y `listener` se comunican con `RMW_IMPLEMENTATION=rmw_zenoh_cpp` y explica qué pasa si no arrancas el router.

<details><summary>Pista</summary>

El paquete ya está declarado en el `package.xml` de `m3_9_distributed_py`. Recuerda que **todas** las terminales necesitan la misma variable `RMW_IMPLEMENTATION` y que el demonio de la CLI se arrancó con el RMW anterior.

</details>

[Ver solución](soluciones/3_9_distribuido_microros.md#ejercicio-2)

**Ejercicio 3 — Una IMU en un microcontrolador.** Arranca el agente de micro-ROS con Docker. Como alternativa sin hardware, escribe un nodo `mcu_imu` (Python y C++) que haga lo que haría el firmware de la placa: publicar `sensor_msgs/Imu` en `/mcu/imu` a 20 Hz con QoS *best effort*, simulando una placa que gira a 0.2 rad/s.

<details><summary>Pista</summary>

`docker run -it --rm --net=host microros/micro-ros-agent:rolling udp4 --port 8888`. Para el nodo, el cuaternión de un giro `yaw` sobre Z es `(0, 0, sin(yaw/2), cos(yaw/2))`, y un acelerómetro en reposo mide +9.81 m/s² en Z.

</details>

[Ver solución](soluciones/3_9_distribuido_microros.md#ejercicio-3)

**Ejercicio 4 (reto abierto) — Una flota de verdad.** Lleva la simulación a varias máquinas: Gazebo en un PC y cada «robot» (su puente y su `robot_state_publisher`) en otro, comunicados por WiFi. Mide con `ros2 topic hz` y `ros2 topic bw` cómo cambia la red con DDS y con Zenoh, y decide qué topics conviene no enviar por la red.

<details><summary>Pista</summary>

Empieza con `ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` y el mismo dominio en todas las máquinas. Las imágenes son lo que más ancho de banda consume: piensa en `image_transport` con compresión (módulo 3.7) o en no exportar la cámara. Las herramientas del módulo 3.10 te sirven para medir latencias.

</details>

[Ver solución](soluciones/3_9_distribuido_microros.md#ejercicio-4)

## 7. Resumen

- Los **namespaces** permiten varios robots iguales en un mismo grafo; el código debe usar nombres relativos y los nodos de flota, absolutos.
- TF no tiene namespaces: o un árbol por robot (`/robotN/tf`, como Nav2) o *frames* con prefijo.
- **`ROS_DOMAIN_ID`** separa grafos enteros; `ROS_AUTOMATIC_DISCOVERY_RANGE` (`LOCALHOST`, `OFF`…) y `ROS_STATIC_PEERS` controlan hasta dónde se descubre.
- El middleware se elige con `RMW_IMPLEMENTATION`; todos los procesos deben usar el mismo. Zenoh necesita un router (`rmw_zenohd`).
- **micro-ROS** = cliente XRCE-DDS en la placa (código en C con rclc) + agente en el PC; para el resto del sistema, la placa es un nodo más.
- En Rolling, el agente de micro-ROS no está en apt: se usa la imagen Docker oficial `microros/micro-ros-agent:rolling`.
- Ante «no se ven», lo primero es `printenv | grep -E 'ROS|RMW'` y `ros2 daemon stop`.

## 8. Para saber más

- [About Domain ID](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Domain-ID.html)
- [Improved Dynamic Discovery: `ROS_AUTOMATIC_DISCOVERY_RANGE` y `ROS_STATIC_PEERS`](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Improved-Dynamic-Discovery.html)
- [About Middleware Implementations](https://docs.ros.org/en/rolling/ROS-Framework/middleware/About-Middleware-Implementations.html)
- [Working with multiple RMW implementations](https://docs.ros.org/en/rolling/Get-Started/Installation/RMW-Implementations/Working-with-multiple-RMW-implementations.html)
- [Working with Zenoh](https://docs.ros.org/en/rolling/Get-Started/Installation/RMW-Implementations/Non-DDS-Implementations/Working-with-Zenoh.html) y [rmw_zenoh en GitHub](https://github.com/ros2/rmw_zenoh)
- [Nombres de topics y servicios (artículo de diseño)](https://design.ros2.org/articles/topic_and_service_names.html)
- [Lanzar varios robots en Nav2: `cloned_multi_tb3_simulation_launch.py`](https://github.com/ros-navigation/navigation2/blob/main/nav2_bringup/launch/cloned_multi_tb3_simulation_launch.py)
- [micro-ROS: visión general](https://micro.vulcanexus.org/docs/overview/), [conceptos](https://micro.vulcanexus.org/docs/concepts/) y [tutoriales](https://micro.vulcanexus.org/docs/tutorials/)
- [micro-ROS-Agent](https://github.com/micro-ROS/micro-ROS-Agent) y su [imagen Docker](https://hub.docker.com/r/microros/micro-ros-agent)
- [Hardware compatible con micro-ROS](https://micro.vulcanexus.org/docs/overview/hardware/)

[⬅ Anterior](3_8_moveit2.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_10_rendimiento_reproducibilidad.md)
