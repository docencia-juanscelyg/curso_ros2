# 1.2 Nodos y grafo

[⬅ Anterior](1_1_entorno_workspace.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_3_topics.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Cómo se descubren los nodos](#21-cómo-se-descubren-los-nodos)
  - [2.2 Nombre, namespace y nombre completo](#22-nombre-namespace-y-nombre-completo)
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

- Explicar qué es un [nodo](https://docs.ros.org/en/rolling/ROS-Framework/About-Nodes.html) y por qué un sistema robótico se divide en nodos con una sola responsabilidad.
- Describir cómo se descubren los nodos entre sí a través del middleware, sin un servidor central.
- Distinguir nombre, namespace, nombre completo y nombre del logger de un nodo, y cambiarlos al lanzar el nodo, sin tocar el código.
- Inspeccionar el grafo con `ros2 node list`, `ros2 node info` y `rqt_graph`, y consultarlo desde el propio código.

## 1. El problema

Un robot móvil tiene que leer un láser y una cámara, estimar su posición, planificar una ruta, controlar los motores y mostrar una interfaz. Si todo eso va en **un único programa**, un fallo en el driver de la cámara tumba también el control de los motores. Además, no puedes reiniciar ni sustituir una parte sin parar el resto, no puedes repartir el trabajo entre varias personas y, para probar el planificador, tienes que arrancar también el hardware.

```mermaid
flowchart TB
    subgraph MONO ["robot_main (un solo proceso)"]
        direction LR
        D1[Driver del láser] --- D2[Driver de la cámara] --- P[Percepción]
        P --- L[Localización] --- PL[Planificación] --- C[Control de motores] --- UI[Interfaz]
    end
    D2 -->|excepción| CRASH["El proceso entero se cae:<br/>los motores dejan de recibir órdenes"]
    MONO --> E2[Imposible probar o reiniciar<br/>una parte por separado]
    class D1,D2,P,L,PL,C,UI hw
    class CRASH,E2 bad
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 divide el sistema en **nodos**: cada nodo es una pieza con **una sola responsabilidad** (un driver, un localizador, un planificador…) que se comunica con las demás mediante topics, servicios y acciones (módulos 1.3 a 1.6). El conjunto de nodos y de sus conexiones forma el **grafo de ROS**.

- Un nodo suele ser un proceso, pero un proceso puede contener varios nodos (composición, módulo 2.7).
- Los nodos **no se conocen de antemano**: se **descubren** solos a través del middleware.
- Cada nodo se puede arrancar, parar, reemplazar o depurar por separado, y puede estar escrito en Python o en C++. Ya lo viste con `talker` (C++) y `listener` (Python).

**Cuándo crear un nodo nuevo:** cuando una funcionalidad tiene sentido por sí misma, se puede reutilizar o probar aislada, o tiene requisitos distintos (frecuencia, lenguaje, máquina en la que se ejecuta). **Cuándo no:** dividir en exceso (un nodo por función trivial) añade latencia y complejidad. Si dos piezas siempre van juntas e intercambian muchos datos, pueden ser un solo nodo o componerse en un mismo proceso.

```mermaid
flowchart LR
    LD[laser_driver] --> SCAN(["/scan"]) --> LOC[localization]
    CD[camera_driver] --> IMG(["/image"]) --> DET[object_detector]
    LOC --> POSE(["/pose"]) --> PLAN[planner]
    DET --> OBS(["/obstacles"]) --> PLAN
    PLAN --> CMD(["/cmd_vel"]) --> MC[motor_controller]
    class LD,CD,LOC,DET,PLAN,MC rosnode
    class SCAN,IMG,POSE,OBS,CMD topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

Si `camera_driver` falla, el resto del grafo sigue funcionando y el robot puede, por ejemplo, detenerse de forma segura.

### 2.1 Cómo se descubren los nodos

ROS 2 delega las comunicaciones en un **middleware** (la capa RMW: Fast DDS por defecto, Cyclone DDS o Zenoh). Con DDS, cuando un nodo arranca, anuncia por la red su existencia y la de sus publicadores, suscriptores y servicios. Los demás nodos del **mismo dominio** (`ROS_DOMAIN_ID`) reciben el anuncio y lo guardan en su copia local del grafo. Los anuncios se repiten periódicamente, y cuando un nodo se cierra, los demás acaban borrándolo.

```mermaid
sequenceDiagram
    participant A as Nodo A (graph_explorer)
    participant M as Middleware (DDS, mismo ROS_DOMAIN_ID)
    participant B as Nodo B (turtlesim)
    A->>M: Arranca y anuncia "existo, soy /graph_explorer"
    B->>M: Arranca y anuncia "existo, soy /turtlesim, publico /turtle1/pose..."
    M-->>A: Anuncio de /turtlesim
    M-->>B: Anuncio de /graph_explorer
    Note over A,B: Cada nodo mantiene su propia copia del grafo
    A->>A: get_node_names() incluye /turtlesim
    B->>M: Se cierra (Ctrl+C)
    M-->>A: /turtlesim ya no está
    A->>A: get_node_names() ya no lo incluye
```

Consecuencias prácticas:

- **No hay un `roscore`** ni un servidor central: no hay un punto único de fallo.
- El descubrimiento **tarda un poco** (normalmente, una fracción de segundo): un nodo recién arrancado puede no ver todavía a los demás.
- Solo se ven los nodos del mismo `ROS_DOMAIN_ID` y, según `ROS_AUTOMATIC_DISCOVERY_RANGE`, solo los de la misma máquina o los de toda la subred.

### 2.2 Nombre, namespace y nombre completo

```mermaid
graph TD
    FQN["Nombre completo: /robot2/graph_explorer_2"] --> NS["Namespace: /robot2"]
    FQN --> N["Nombre: graph_explorer_2"]
    FQN --> LOG["Nombre del logger: robot2.graph_explorer_2"]
    CODE["En el código: Node('graph_explorer')"] -.->|"--ros-args -r __node:=graph_explorer_2"| N
    CODE -.->|"--ros-args -r __ns:=/robot2"| NS
    class FQN,N,NS rosnode
    class LOG,CODE param
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
```

| Concepto | Ejemplo | Para qué sirve |
|---|---|---|
| Nombre | `graph_explorer` | Identifica el nodo; lo fija el código y se puede remapear con `__node` |
| Namespace | `/robot2` | Agrupa nodos (y sus topics relativos), p. ej. por robot. Por defecto `/`. Se remapea con `__ns` |
| Nombre completo | `/robot2/graph_explorer_2` | Lo que muestran `ros2 node list` y la API del grafo. Debe ser **único** |
| Logger | `robot2.graph_explorer_2` | Etiqueta entre corchetes de cada línea de log; usa puntos en vez de `/` |

## 3. Ejemplo guiado

El ejemplo es un nodo, `graph_explorer`, que cada 2 segundos pide al middleware la lista de nodos del grafo y escribe cuáles han **aparecido** y cuáles han **desaparecido** desde la consulta anterior. Con él verás el descubrimiento en acción.

### 3.1 Python

Código completo: [`ros2_ws/src/m1_2_nodes_py`](../../ros2_ws/src/m1_2_nodes_py/).

```text
m1_2_nodes_py/
├── package.xml                  ← depend: rclpy
├── setup.py / setup.cfg         ← entry_point graph_explorer
├── resource/m1_2_nodes_py
├── m1_2_nodes_py/
│   ├── __init__.py
│   ├── py.typed
│   └── graph_explorer.py
└── test/
```

Fragmentos clave de [`graph_explorer.py`](../../ros2_ws/src/m1_2_nodes_py/m1_2_nodes_py/graph_explorer.py):

```python
def full_name(namespace: str, name: str) -> str:
    return f'{namespace.rstrip("/")}/{name}'          # ('/', 'a') -> '/a'


class GraphExplorer(Node):

    def __init__(self) -> None:
        super().__init__('graph_explorer')
        self.known_nodes_: set[str] = set()
        self.get_logger().info(
            f'Soy {self.get_fully_qualified_name()} '
            f'(nombre: {self.get_name()}, namespace: {self.get_namespace()})')
        self.timer_ = self.create_timer(2.0, self.explore)

    def explore(self) -> None:
        # [(nombre, namespace), ...] de todos los nodos descubiertos (incluido él mismo)
        current = {full_name(ns, name) for name, ns in self.get_node_names_and_namespaces()}
        appeared = sorted(current - self.known_nodes_)
        disappeared = sorted(self.known_nodes_ - current)
        ...
        self.known_nodes_ = current
```

- `get_name()`, `get_namespace()` y `get_fully_qualified_name()` devuelven los valores **reales**, después de aplicar los remapeos de la línea de comandos.
- `get_node_names_and_namespaces()` consulta la copia local del grafo que mantiene el middleware: no envía nada por la red.
- Se consulta **periódicamente** con un timer, porque el descubrimiento es asíncrono.

Compilar y ejecutar:

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-select m1_2_nodes_py
source install/setup.bash
ros2 run m1_2_nodes_py graph_explorer
```

Mientras se ejecuta, abre otra terminal y lanza `ros2 run turtlesim turtlesim_node`. Ciérralo al cabo de unos segundos. Salida real, en la que además se lanzó un nodo `heartbeat` dentro del namespace `/robot1`:

```text
[INFO] [1797710283.079173997] [graph_explorer]: Soy /graph_explorer (nombre: graph_explorer, namespace: /)
[INFO] [1797710285.081130690] [graph_explorer]: + aparece    /graph_explorer
[INFO] [1797710285.081899163] [graph_explorer]: Nodos en el grafo (1): ['/graph_explorer']
[INFO] [1797710287.080392734] [graph_explorer]: + aparece    /turtlesim
[INFO] [1797710287.080822807] [graph_explorer]: Nodos en el grafo (2): ['/graph_explorer', '/turtlesim']
[INFO] [1797710291.079642658] [graph_explorer]: + aparece    /robot1/heartbeat
[INFO] [1797710291.079802951] [graph_explorer]: Nodos en el grafo (3): ['/graph_explorer', '/robot1/heartbeat', '/turtlesim']
[INFO] [1797710293.080457350] [graph_explorer]: - desaparece /turtlesim
[INFO] [1797710293.080988153] [graph_explorer]: Nodos en el grafo (2): ['/graph_explorer', '/robot1/heartbeat']
[INFO] [1797710295.081197238] [graph_explorer]: - desaparece /robot1/heartbeat
[INFO] [1797710295.081925643] [graph_explorer]: Nodos en el grafo (1): ['/graph_explorer']
```

El propio `graph_explorer` aparece en su lista: él también es parte del grafo.

### 3.2 C++

Código completo: [`ros2_ws/src/m1_2_nodes_cpp`](../../ros2_ws/src/m1_2_nodes_cpp/).

```text
m1_2_nodes_cpp/
├── package.xml          ← depend: rclcpp
├── CMakeLists.txt       ← add_executable(graph_explorer ...) + install
└── src/
    └── graph_explorer.cpp
```

Fragmentos clave de [`graph_explorer.cpp`](../../ros2_ws/src/m1_2_nodes_cpp/src/graph_explorer.cpp):

```cpp
class GraphExplorer : public rclcpp::Node
{
public:
  GraphExplorer()
  : Node("graph_explorer")
  {
    RCLCPP_INFO(
      this->get_logger(), "Soy %s (nombre: %s, namespace: %s)",
      this->get_fully_qualified_name(), this->get_name(), this->get_namespace());
    // Lambda con [this]: más legible que std::bind(&GraphExplorer::explore, this)
    timer_ = this->create_wall_timer(2s, [this]() {this->explore();});
  }

private:
  void explore()
  {
    // Nombres COMPLETOS (/namespace/nombre) de todos los nodos descubiertos
    const std::vector<std::string> names = this->get_node_names();
    const std::set<std::string> current(names.begin(), names.end());
    std::vector<std::string> appeared, disappeared;
    std::set_difference(current.begin(), current.end(),
      known_nodes_.begin(), known_nodes_.end(), std::back_inserter(appeared));
    ...
    known_nodes_ = current;
  }

  rclcpp::TimerBase::SharedPtr timer_;
  std::set<std::string> known_nodes_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<GraphExplorer>());
  rclcpp::shutdown();
  return 0;
}
```

- En C++, `get_node_names()` ya devuelve los nombres completos. En Python hay que unir nombre y namespace.
- `std::set` mantiene los nombres ordenados y sin duplicados, igual que el `set` de Python, y `std::set_difference` calcula las diferencias.
- `rclcpp::spin(std::make_shared<GraphExplorer>())`: el `shared_ptr` temporal vive mientras dura `spin`.

```bash
colcon build --symlink-install --packages-select m1_2_nodes_cpp
source install/setup.bash
ros2 run m1_2_nodes_cpp graph_explorer
```

Salida real con el mismo escenario: idéntica, línea a línea, a la de Python.

```text
[INFO] [1797710296.356352536] [graph_explorer]: Soy /graph_explorer (nombre: graph_explorer, namespace: /)
[INFO] [1797710298.356662034] [graph_explorer]: + aparece    /graph_explorer
[INFO] [1797710298.356790559] [graph_explorer]: Nodos en el grafo (1): ['/graph_explorer']
[INFO] [1797710300.356652241] [graph_explorer]: + aparece    /turtlesim
[INFO] [1797710300.356762210] [graph_explorer]: Nodos en el grafo (2): ['/graph_explorer', '/turtlesim']
[INFO] [1797710304.356548588] [graph_explorer]: + aparece    /robot1/heartbeat
[INFO] [1797710304.356642113] [graph_explorer]: Nodos en el grafo (3): ['/graph_explorer', '/robot1/heartbeat', '/turtlesim']
[INFO] [1797710306.356665109] [graph_explorer]: - desaparece /turtlesim
[INFO] [1797710306.356789216] [graph_explorer]: Nodos en el grafo (2): ['/graph_explorer', '/robot1/heartbeat']
[INFO] [1797710308.356593130] [graph_explorer]: - desaparece /robot1/heartbeat
[INFO] [1797710308.356691673] [graph_explorer]: Nodos en el grafo (1): ['/graph_explorer']
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Listar nodos | `get_node_names_and_namespaces()` → `[(nombre, ns)]` | `get_node_names()` → `std::vector<std::string>` con nombres completos |
| Nombre completo propio | `get_fully_qualified_name()` | `get_fully_qualified_name()` (devuelve `const char *`) |
| Conjunto ordenado | `set` + `sorted()` | `std::set` (ya ordenado) |
| Diferencia de conjuntos | `a - b` | `std::set_difference(...)` |
| Callback del timer | método enlazado `self.explore` | lambda `[this]() {this->explore();}` |
| Periodo | `2.0` (segundos, `float`) | `2s` (literal de `std::chrono`) |

## 4. Inspección y depuración

```bash
ros2 node list                    # nombres completos de los nodos descubiertos
ros2 node info /graph_explorer    # publicadores, suscriptores, servicios y acciones del nodo
ros2 run rqt_graph rqt_graph                         # grafo visual de nodos y topics
```

Salida real de `ros2 node info /turtlesim` (recortada):

```text
/turtlesim
  Subscribers:
    /parameter_events: rcl_interfaces/msg/ParameterEvent
    /turtle1/cmd_vel: geometry_msgs/msg/Twist
  Publishers:
    /parameter_events: rcl_interfaces/msg/ParameterEvent
    /rosout: rcl_interfaces/msg/Log
    /turtle1/color_sensor: turtlesim_msgs/msg/Color
    /turtle1/pose: turtlesim_msgs/msg/Pose
  Service Servers:
    /clear: std_srvs/srv/Empty
    /kill: turtlesim_msgs/srv/Kill
    /reset: std_srvs/srv/Empty
    /spawn: turtlesim_msgs/srv/Spawn
    ...
  Action Servers:
    /turtle1/rotate_absolute: turtlesim_msgs/action/RotateAbsolute
```

> En Rolling, los mensajes, servicios y acciones de turtlesim están en el paquete **`turtlesim_msgs`** (por ejemplo, `turtlesim_msgs/msg/Pose`), no en `turtlesim`. Muchos tutoriales antiguos usan `turtlesim/msg/Pose`.

**Nodos ocultos de la CLI.** Si ejecutas `ros2 node list` mientras corre `graph_explorer`, en el log de `graph_explorer` aparecerán nodos con nombres como `/_ros2cli_daemon_41_...` o `/_ros2cli_109175`. Son nodos auxiliares de la herramienta `ros2`: el *daemon* mantiene en segundo plano una copia del grafo para que la CLI responda más rápido. Los nombres que empiezan por `_` se consideran **ocultos**: `ros2 node list` no los muestra, salvo que uses `ros2 node list --all`. `ros2 daemon stop` detiene el daemon.

![rqt_graph con turtlesim, teleop y graph_explorer](assets/1_2_rqt_graph.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `ros2 node list` no muestra un nodo que está en marcha | Distinto `ROS_DOMAIN_ID` o `RMW_IMPLEMENTATION` entre terminales, o el descubrimiento aún no ha terminado | `printenv \| grep -E 'ROS\|RMW'` en ambas terminales; espera un segundo y repite |
| `WARNING: Be aware that there are nodes in the graph that share an exact name` | Dos nodos con el mismo nombre completo | Remapea uno con `--ros-args -r __node:=otro` o `-r __ns:=/otro` |
| `ros2 node list` muestra nodos que ya cerraste | Copia del grafo desactualizada en el daemon de la CLI, o el proceso murió sin despedirse | Espera unos segundos o ejecuta `ros2 daemon stop` |
| El nodo no aparece en `rqt_graph` | Filtros activos («Hide: Debug», «Dead sinks»…) o grafo sin refrescar | Desmarca los filtros y pulsa el botón de refrescar |
| En C++, el timer no dispara nunca | El `TimerBase::SharedPtr` se guardó en una variable local | Guárdalo como miembro de la clase |
| `ros2 run` no encuentra el ejecutable tras renombrar el nodo | El nombre del **nodo** (en el código) y el del **ejecutable** (en `setup.py` / `CMakeLists.txt`) son cosas distintas | `ros2 pkg executables <pkg>` muestra los ejecutables reales |

## 6. Ejercicios

Las soluciones están en [soluciones/1_2_nodos_grafo.md](soluciones/1_2_nodos_grafo.md).

**Ejercicio 1: un nodo con un timer.** Escribe en Python y en C++ un nodo `heartbeat` que, dos veces por segundo, escriba «latido N» junto con el tiempo transcurrido desde que arrancó, medido con el reloj del nodo.

<details><summary>Pista</summary>

En Python, `self.get_clock().now()` devuelve un `Time`; la resta de dos `Time` es un `Duration` con `.nanoseconds`. En C++, `this->get_clock()->now()` y `(t1 - t0).seconds()`. 2 Hz equivale a un periodo de 0,5 s (`500ms`).

</details>

[Ver solución](soluciones/1_2_nodos_grafo.md#ejercicio-1)

**Ejercicio 2: explora el grafo de turtlesim.** Lanza `turtlesim_node` y `turtle_teleop_key` en dos terminales. Responde con la CLI: ¿cómo se llaman los nodos? ¿Qué topic publica `teleop_turtle` y quién lo recibe? ¿Qué servicios y acciones ofrece `turtlesim`? Comprueba tus respuestas con `ros2 run rqt_graph rqt_graph`.

<details><summary>Pista</summary>

`ros2 node list` y `ros2 node info /<nodo>`. En `rqt_graph`, elige «Nodes/Topics (all)».

</details>

[Ver solución](soluciones/1_2_nodos_grafo.md#ejercicio-2)

**Ejercicio 3 (reto abierto): dos instancias del mismo nodo.** Lanza dos `graph_explorer` (uno en Python y otro en C++) de forma que **ambos sean distinguibles** en el grafo y se vean el uno al otro. Después lánzalos con **el mismo nombre**: ¿qué dice `ros2 node list`? ¿Y `graph_explorer`? ¿Por qué? Propón cómo modificar `graph_explorer` para que detecte los nombres duplicados.

<details><summary>Pista</summary>

`--ros-args -r __node:=<nombre>` cambia el nombre y `-r __ns:=/<namespace>` el namespace. Piensa en qué hace un `set` con dos elementos iguales.

</details>

[Ver solución](soluciones/1_2_nodos_grafo.md#ejercicio-3)

## 7. Resumen

- Un **nodo** es una pieza con una sola responsabilidad; el conjunto de nodos y sus conexiones es el **grafo de ROS**.
- Dividir en nodos aísla los fallos y permite desarrollar, probar y reemplazar cada parte por separado.
- Los nodos se **descubren** solos a través del middleware (DDS por defecto), sin servidor central, y solo dentro del mismo `ROS_DOMAIN_ID`.
- El descubrimiento es asíncrono: un nodo recién arrancado puede tardar un poco en ver a los demás.
- Un nodo tiene **nombre**, **namespace** y **nombre completo** (`/ns/nombre`), que debe ser único. El logger usa puntos (`ns.nombre`).
- Nombre y namespace se cambian sin tocar el código: `--ros-args -r __node:=... -r __ns:=...`.
- La API del grafo (`get_node_names_and_namespaces()` en Python, `get_node_names()` en C++) y la CLI (`ros2 node list/info`, `rqt_graph`) permiten inspeccionarlo.

## 8. Para saber más

- [Nodos (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/About-Nodes.html)
- [Entender los nodos (tutorial)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Understanding-ROS2-Nodes/Understanding-ROS2-Nodes.html)
- [Introducción a turtlesim y rqt](https://docs.ros.org/en/rolling/Get-Started/Introducing-Turtlesim/Introducing-Turtlesim.html)
- [Domain ID](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Domain-ID.html)
- [Implementaciones de middleware](https://docs.ros.org/en/rolling/ROS-Framework/middleware/About-Middleware-Implementations.html)
- [Logging](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Logging/About-Logging.html)
- [Artículo de diseño: nombres de topics y servicios](https://design.ros2.org/articles/topic_and_service_names.html)

[⬅ Anterior](1_1_entorno_workspace.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_3_topics.md)
