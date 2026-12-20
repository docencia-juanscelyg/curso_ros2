# 2.6 Nodos lifecycle (gestionados)

[⬅ Anterior](2_5_executors.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_7_componentes.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 La máquina de estados](#21-la-máquina-de-estados)
  - [2.2 Quién pide las transiciones](#22-quién-pide-las-transiciones)
  - [2.3 Publicadores lifecycle](#23-publicadores-lifecycle)
  - [2.4 Cuándo usar un nodo lifecycle y cuándo no](#24-cuándo-usar-un-nodo-lifecycle-y-cuándo-no)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.1 Python](#31-python)
  - [3.2 C++](#32-c)
  - [3.3 Comparativa Python vs C++](#33-comparativa-python-vs-c)
  - [3.4 El launch que configura y activa](#34-el-launch-que-configura-y-activa)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

Al terminar este módulo serás capaz de:

- Dibujar la máquina de estados de un [nodo gestionado](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html) y decir qué hace cada transición.
- Escribir un driver como nodo lifecycle en Python (`rclpy.lifecycle`) y en C++ (`rclcpp_lifecycle`), con publicadores que solo publican cuando el nodo está activo.
- Llevar un nodo por sus estados a mano con `ros2 lifecycle` y desde un launch con `EmitEvent`/`OnStateTransition`.
- Distinguir una transición que **falla** (FAILURE) de una que **da error** (excepción → `on_error`) y recuperar el nodo.
- Apagar un nodo lifecycle de forma ordenada al pulsar Ctrl+C.

## 1. El problema

Un robot tiene un lidar, un localizador y un planificador. Al arrancar todo con un launch, los tres procesos empiezan a la vez:

- El localizador recibe barridos antes de tener el mapa.
- El planificador recibe una pose basura y envía una orden de movimiento.
- Si el puerto serie del lidar aún no está listo, el driver muere y launch no sabe si reintentar.

Tampoco hay forma de «pausar» el lidar para cambiarle un parámetro sin matar el proceso. Con nodos normales, «arrancado» significa «haciendo cosas», y no hay ningún estado intermedio.

```mermaid
flowchart LR
    L["ros2 launch"] --> D[lidar_driver]
    L --> LOC[localizer]
    L --> P[planner]
    D -->|"barridos desde el primer instante"| S(["/scan"])
    S --> LOC
    LOC -->|"pose sin mapa"| PO(["/pose"])
    PO --> P
    P -->|"orden con datos basura"| C(["/cmd_vel"])
    D -.-> X1["¿Puerto serie listo?<br/>¿Reintento sin reiniciar?"]
    P -.-> X2["¿Quién decide cuándo<br/>está todo listo?"]
    class D,LOC,P rosnode
    class S,PO,C topic
    class L tool
    class X1,X2 bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

Un **nodo lifecycle** (o nodo gestionado) tiene un **ciclo de vida** estándar, definido en el [artículo de diseño](https://design.ros2.org/articles/node_lifecycle.html). Al crearse **no hace nada**: espera a que alguien le pida pasar de un estado a otro. Cada paso (transición) ejecuta un callback tuyo (`on_configure`, `on_activate`…) donde reservas o liberas recursos.

Así, un **gestor** (tú con la CLI, un launch o un nodo como el `lifecycle_manager` de Nav2) decide **cuándo** y **en qué orden** se configura y se activa cada parte del sistema.

### 2.1 La máquina de estados

Hay cuatro **estados primarios** (estables) y seis **estados de transición** (intermedios, mientras se ejecuta tu callback):

```mermaid
stateDiagram-v2
    [*] --> unconfigured
    unconfigured --> configuring : configure
    configuring --> inactive : SUCCESS
    configuring --> unconfigured : FAILURE
    inactive --> activating : activate
    activating --> active : SUCCESS
    activating --> inactive : FAILURE
    active --> deactivating : deactivate
    deactivating --> inactive : SUCCESS
    inactive --> cleaningup : cleanup
    cleaningup --> unconfigured : SUCCESS
    unconfigured --> shuttingdown : shutdown
    inactive --> shuttingdown : shutdown
    active --> shuttingdown : shutdown
    shuttingdown --> finalized : SUCCESS
    configuring --> errorprocessing : excepción o ERROR
    activating --> errorprocessing : excepción o ERROR
    errorprocessing --> unconfigured : on_error SUCCESS
    errorprocessing --> finalized : on_error FAILURE
    finalized --> [*]
```

| Estado primario | Qué significa | Qué recursos tiene el driver |
|---|---|---|
| `unconfigured` | Recién creado o tras `cleanup` | Ninguno (solo parámetros declarados) |
| `inactive` | Configurado pero parado | Puerto abierto, publicador creado, sin publicar |
| `active` | Trabajando | Todo, publicando |
| `finalized` | Apagado; solo queda destruir el proceso | Ninguno |

Cada callback devuelve **SUCCESS** (la transición se completa), **FAILURE** (se rechaza y el nodo vuelve al estado de partida) o **ERROR**. Lanzar una excepción equivale a devolver ERROR: el nodo pasa a `errorprocessing` y se llama a `on_error`, que decide si vuelve a `unconfigured` o termina en `finalized`. En el diagrama solo se dibujan dos flechas a `errorprocessing`, pero cualquier estado de transición puede llegar a él.

### 2.2 Quién pide las transiciones

Cada nodo lifecycle crea solo estos servicios y este topic, colgados de su nombre:

| Interfaz | Tipo | Para qué |
|---|---|---|
| `~/change_state` | `lifecycle_msgs/srv/ChangeState` | Pedir una transición |
| `~/get_state` | `lifecycle_msgs/srv/GetState` | Consultar el estado actual |
| `~/get_available_states` | `lifecycle_msgs/srv/GetAvailableStates` | Todos los estados |
| `~/get_available_transitions` | `lifecycle_msgs/srv/GetAvailableTransitions` | Transiciones posibles **desde el estado actual** |
| `~/get_transition_graph` | `lifecycle_msgs/srv/GetAvailableTransitions` | El grafo completo |
| `~/transition_event` (topic) | `lifecycle_msgs/msg/TransitionEvent` | Aviso de cada transición completada |

Un gestor no es más que un cliente de esos servicios:

```mermaid
sequenceDiagram
    participant G as gestor (CLI, launch o nodo)
    participant N as lidar_driver
    G->>N: change_state(configure)
    Note over N: on_configure() lee parámetros y crea el publicador
    N-->>G: success = true
    N--)G: transition_event (configuring → inactive)
    G->>N: change_state(activate)
    Note over N: on_activate() activa el publicador y arranca el timer
    N-->>G: success = true
    N--)G: transition_event (activating → active)
    G->>N: get_state()
    N-->>G: active [3]
    G->>N: change_state(shutdown)
    Note over N: on_shutdown() libera todo
    N-->>G: success = true
```

### 2.3 Publicadores lifecycle

En un nodo lifecycle, `create_lifecycle_publisher` (Python) o `create_publisher` (C++) devuelven un **publicador gestionado**. El publicador existe desde `configure` (los suscriptores ya lo ven con `ros2 topic info`), pero **solo entrega mensajes cuando está activado**. La clase base lo activa en `on_activate` y lo desactiva en `on_deactivate`, **siempre que tu callback llame a la implementación de la clase base**.

Los **timers no están gestionados**: un timer creado en el constructor seguiría disparándose en `inactive`. Por eso el driver crea el timer en `on_activate` y lo destruye en `on_deactivate`.

### 2.4 Cuándo usar un nodo lifecycle y cuándo no

**Úsalo** para:

- **Drivers de hardware**: abrir el dispositivo en `configure`, empezar a leer en `activate` y poder reintentar o reconfigurar sin reiniciar el proceso.
- Nodos que dependen de otros para arrancar (localización, planificación).
- Sistemas donde un gestor debe garantizar el **orden** de arranque y poder **pausarlo** todo. Nav2 entero funciona así con su [`nav2_lifecycle_manager`](https://index.ros.org/p/nav2_lifecycle_manager/).

**No lo uses** para:

- Nodos sencillos y sin estado (un filtro, un conversor de mensajes). Añaden ceremonia y obligan a que alguien los active.
- Prototipos rápidos: si nadie los activa, «no funcionan», y es fácil olvidarlo.

## 3. Ejemplo guiado

El nodo `lidar_driver` simula un lidar 2D. Publica en `/scan` (`sensor_msgs/msg/LaserScan`) una sala circular de paredes onduladas que gira. Parámetros, que se **declaran** en el constructor y se **leen** en `on_configure`: `frame_id` (`laser_link`), `rate_hz` (10.0), `num_samples` (360), `range_min` (0.12), `range_max` (10.0) y `room_radius` (2.0).

| Transición | Callback | Qué hace el driver |
|---|---|---|
| configure | `on_configure` | Lee y valida los parámetros (FAILURE si `rate_hz <= 0`); crea el publicador |
| activate | `on_activate` | Activa el publicador (clase base) y arranca el timer |
| deactivate | `on_deactivate` | Para el timer y desactiva el publicador |
| cleanup | `on_cleanup` | Destruye el publicador |
| shutdown | `on_shutdown` | Libera todo, venga del estado que venga |
| (error) | `on_error` | Libera todo y vuelve a `unconfigured` |

### 3.1 Python

Código completo en [`ros2_ws/src/m2_6_lifecycle_py`](../../ros2_ws/src/m2_6_lifecycle_py/).

```text
m2_6_lifecycle_py/
├── package.xml               ← rclpy, sensor_msgs, lifecycle_msgs; exec: launch, launch_ros
├── setup.py                  ← entry_point lidar_driver + instala launch/
├── setup.cfg
├── resource/m2_6_lifecycle_py
├── launch/lidar_driver.launch.py
├── m2_6_lifecycle_py/
│   ├── __init__.py
│   ├── py.typed
│   └── lidar_driver.py
└── test/
```

**El nodo** ([`lidar_driver.py`](../../ros2_ws/src/m2_6_lifecycle_py/m2_6_lifecycle_py/lidar_driver.py)) hereda de `rclpy.lifecycle.LifecycleNode` en lugar de `Node`:

```python
from rclpy.lifecycle import LifecycleNode, LifecyclePublisher, LifecycleState
from rclpy.lifecycle import TransitionCallbackReturn

class LidarDriver(LifecycleNode):
    def __init__(self) -> None:
        super().__init__('lidar_driver')
        self.declare_parameter('rate_hz', 10.0)          # se declara aquí...
        self.scan_pub_: LifecyclePublisher[LaserScan] | None = None
        self.timer_: Timer | None = None

    def on_configure(self, state: LifecycleState) -> TransitionCallbackReturn:
        self.rate_hz_ = self.get_parameter('rate_hz').value   # ...y se lee aquí
        if self.rate_hz_ <= 0.0 or self.num_samples_ < 2:
            return TransitionCallbackReturn.FAILURE           # sigue en unconfigured
        self.scan_pub_ = self.create_lifecycle_publisher(LaserScan, 'scan', 10)
        return TransitionCallbackReturn.SUCCESS

    def on_activate(self, state: LifecycleState) -> TransitionCallbackReturn:
        result = super().on_activate(state)     # ERROR TÍPICO: olvidarlo → /scan mudo
        self.timer_ = self.create_timer(1.0 / self.rate_hz_, self.publish_scan)
        return result

    def on_deactivate(self, state: LifecycleState) -> TransitionCallbackReturn:
        if self.timer_ is not None:             # los timers NO son entidades gestionadas
            self.destroy_timer(self.timer_)
            self.timer_ = None
        return super().on_deactivate(state)
```

- Leer los parámetros en `on_configure` permite cambiarlos con `ros2 param set`, hacer `cleanup` + `configure` y aplicarlos **sin reiniciar el proceso**.
- `on_cleanup`, `on_shutdown` y `on_error` llaman a `release()`, que destruye el timer y el publicador con `destroy_timer` y `destroy_lifecycle_publisher`.

**Apagado con Ctrl+C.** Ctrl+C detiene `spin()`, pero **no** ejecuta `on_shutdown`. Además, el manejador de señales de rclpy ya ha apagado el contexto cuando `spin()` vuelve, así que no se puede pedir la transición `shutdown` (necesita publicar `transition_event`). El driver libera los recursos a mano:

```python
with rclpy.init(args=args):
    node = LidarDriver()
    try:
        rclpy.spin(node)
    finally:
        if not node.finalized_:      # Ctrl+C sin pasar por on_shutdown
            node.release()
        node.destroy_node()
```

**`package.xml`**: `<depend>rclpy</depend>`, `<depend>sensor_msgs</depend>` y `<depend>lifecycle_msgs</depend>`, más `<exec_depend>launch</exec_depend>` y `<exec_depend>launch_ros</exec_depend>` para el launch. `rclpy.lifecycle` forma parte de `rclpy`: no hay paquete aparte.

**`setup.py`**: el `entry_point` `lidar_driver = m2_6_lifecycle_py.lidar_driver:main` y, en `data_files`, `(os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py'))` para que `ros2 launch` encuentre el launch.

```bash
colcon build --symlink-install --packages-select m2_6_lifecycle_py
ros2 run m2_6_lifecycle_py lidar_driver
```

```text
[INFO] [lidar_driver]: Creado en estado unconfigured: esperando "configure"
```

Y no hace nada más: no publica hasta que alguien lo configure y lo active (lo haces en la [sección 4](#4-inspección-y-depuración)).

### 3.2 C++

Código completo en [`ros2_ws/src/m2_6_lifecycle_cpp`](../../ros2_ws/src/m2_6_lifecycle_cpp/).

```text
m2_6_lifecycle_cpp/
├── package.xml               ← rclcpp, rclcpp_lifecycle, lifecycle_msgs, sensor_msgs
├── CMakeLists.txt            ← ejecutable lidar_driver + install(DIRECTORY launch)
├── launch/lidar_driver.launch.py
└── src/lidar_driver.cpp
```

**El nodo** ([`lidar_driver.cpp`](../../ros2_ws/src/m2_6_lifecycle_cpp/src/lidar_driver.cpp)) hereda de `rclcpp_lifecycle::LifecycleNode`:

```cpp
using CallbackReturn = rclcpp_lifecycle::node_interfaces::LifecycleNodeInterface::CallbackReturn;

class LidarDriver : public rclcpp_lifecycle::LifecycleNode
{
public:
  LidarDriver() : LifecycleNode("lidar_driver") { /* declare_parameter... */ }

  CallbackReturn on_configure(const rclcpp_lifecycle::State &) override
  {
    // ... leer y validar parámetros (FAILURE si no son válidos) ...
    scan_pub_ = create_publisher<LaserScan>("scan", 10);   // devuelve un LifecyclePublisher
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_activate(const rclcpp_lifecycle::State & state) override
  {
    LifecycleNode::on_activate(state);                      // activa el publicador
    timer_ = create_wall_timer(
      std::chrono::duration<double>(1.0 / rate_hz_), [this]() {publish_scan();});
    return CallbackReturn::SUCCESS;
  }
  // on_deactivate: timer_.reset() + LifecycleNode::on_deactivate(state)
  // on_cleanup / on_shutdown / on_error: release() → timer_.reset(); scan_pub_.reset();

private:
  rclcpp_lifecycle::LifecyclePublisher<LaserScan>::SharedPtr scan_pub_;
  rclcpp::TimerBase::SharedPtr timer_;
};
```

- En C++ no hay `create_lifecycle_publisher`: dentro de un `LifecycleNode`, `create_publisher` ya devuelve un `LifecyclePublisher`.
- `reset()` suelta el `shared_ptr`. Si nadie más lo usa, el publicador o el timer se destruyen y desaparecen del grafo.

**`main`**, con dos detalles propios de los nodos lifecycle:

```cpp
auto node = std::make_shared<LidarDriver>();

// Ctrl+C: apagado ordenado JUSTO ANTES de que se invalide el contexto.
std::weak_ptr<LidarDriver> weak_node = node;
rclcpp::contexts::get_global_default_context()->add_pre_shutdown_callback(
  [weak_node]() {
    if (auto n = weak_node.lock()) {
      if (n->get_current_state().id() != lifecycle_msgs::msg::State::PRIMARY_STATE_FINALIZED) {
        n->shutdown();
      }
    }
  });

// LifecycleNode NO deriva de rclcpp::Node: se pasa su interfaz base.
rclcpp::spin(node->get_node_base_interface());
rclcpp::shutdown();
```

- **`rclcpp::spin(node)` no compila** con un `LifecycleNode`: `rclcpp::spin` solo acepta `rclcpp::Node::SharedPtr` o un `NodeBaseInterface`.
- **Sin el callback *pre-shutdown***, al pulsar Ctrl+C con el nodo activo, Rolling avisa al destruirlo: `[WARN] [rclcpp_lifecycle]: LifecycleNode is not shut down: Node still in state(3) in destructor`. Llamar a `node->shutdown()` **después** de `spin()` no sirve: el contexto ya no es válido y la transición no puede publicar su `transition_event`. Un callback *pre-shutdown* se ejecuta justo antes de invalidar el contexto. Captura un `weak_ptr` para que el contexto no mantenga vivo el nodo.

**`CMakeLists.txt`**: `find_package` de `rclcpp`, `rclcpp_lifecycle`, `lifecycle_msgs` y `sensor_msgs`; `target_link_libraries(lidar_driver ${rclcpp_TARGETS} ${rclcpp_lifecycle_TARGETS} ...)`; e `install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})`.

```bash
colcon build --symlink-install --packages-select m2_6_lifecycle_cpp
ros2 run m2_6_lifecycle_cpp lidar_driver
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`rclpy.lifecycle`) | C++ (`rclcpp_lifecycle`) |
|---|---|---|
| Clase base | `LifecycleNode` | `rclcpp_lifecycle::LifecycleNode` |
| Tipo de retorno | `TransitionCallbackReturn.SUCCESS/FAILURE/ERROR` | `CallbackReturn::SUCCESS/FAILURE/ERROR` |
| Argumento del callback | `state: LifecycleState` (`state.label`) | `const rclcpp_lifecycle::State &` (`state.label()`) |
| Publicador gestionado | `create_lifecycle_publisher(...)` | `create_publisher<...>(...)` (ya es gestionado) |
| Activar entidades | `super().on_activate(state)` | `LifecycleNode::on_activate(state)` |
| Destruir el publicador | `destroy_lifecycle_publisher(pub)` | `pub.reset()` |
| `spin` | `rclpy.spin(node)` | `rclcpp::spin(node->get_node_base_interface())` |
| Pedir una transición desde el propio nodo | `trigger_configure()`, `trigger_activate()`, `trigger_shutdown()`… | `configure()`, `activate()`, `shutdown()`… |
| Ctrl+C | El contexto ya está apagado: se liberan los recursos a mano y no se llama a `on_shutdown` | Callback *pre-shutdown* → `on_shutdown` |
| Dependencias | `rclpy` (incluye `lifecycle`) | `rclcpp_lifecycle` |

### 3.4 El launch que configura y activa

Configurar y activar a mano cada vez es tedioso. [`lidar_driver.launch.py`](../../ros2_ws/src/m2_6_lifecycle_py/launch/lidar_driver.launch.py) lo hace solo, con [manejadores de eventos](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-Event-Handlers.html):

```mermaid
flowchart TB
    A["LifecycleNode lidar_driver"] --> B["EmitEvent ChangeState configure"]
    B --> C{{"/lidar_driver/change_state"}}
    C --> D(["/lidar_driver/transition_event<br/>goal: inactive"])
    D --> E["RegisterEventHandler OnStateTransition<br/>goal_state = inactive"]
    E --> F["EmitEvent ChangeState activate"]
    F --> C
    class A rosnode
    class B,E,F tool
    class C service
    class D topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef service fill:#ef6c00,stroke:#e65100,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

```python
driver = LifecycleNode(package='m2_6_lifecycle_py', executable='lidar_driver',
                       name='lidar_driver', namespace='',        # namespace es obligatorio
                       parameters=[{'rate_hz': ParameterValue(LaunchConfiguration('rate_hz'),
                                                              value_type=float)}],
                       output='screen')

configure = EmitEvent(event=ChangeState(
    lifecycle_node_matcher=matches_action(driver),               # a ESTE nodo
    transition_id=Transition.TRANSITION_CONFIGURE))

activate_when_inactive = RegisterEventHandler(
    OnStateTransition(target_lifecycle_node=driver, goal_state='inactive',
                      entities=[LogInfo(msg='lidar_driver está inactive: lo activo'),
                                EmitEvent(event=ChangeState(
                                    lifecycle_node_matcher=matches_action(driver),
                                    transition_id=Transition.TRANSITION_ACTIVATE))]),
    condition=IfCondition(LaunchConfiguration('activate')))

return LaunchDescription([..., activate_when_inactive, driver, configure])
```

- `LifecycleNode` (de `launch_ros.actions`) es como `Node`, pero launch conoce su ciclo de vida: puede enviarle eventos `ChangeState` y escuchar sus transiciones.
- El manejador se registra **antes** de lanzar el nodo, para no perder el evento.
- Activar solo cuando el nodo **ha llegado** a `inactive` garantiza el orden. Emitir `configure` y `activate` seguidos suele funcionar con un `on_configure` rápido, pero nada lo garantiza: si `configure` falla o tarda, `activate` se rechaza.

```bash
ros2 launch m2_6_lifecycle_py lidar_driver.launch.py
ros2 launch m2_6_lifecycle_cpp lidar_driver.launch.py                   # mismo launch, nodo C++
ros2 launch m2_6_lifecycle_py lidar_driver.launch.py activate:=false   # se queda en inactive
```

Salida real (C++; la de Python es igual salvo las dos últimas líneas, ver [3.3](#33-comparativa-python-vs-c)), tras pulsar Ctrl+C a los pocos segundos:

```text
[INFO] [lidar_driver-1]: process started with pid [343848]
[lidar_driver-1] [INFO] [lidar_driver]: Creado en estado unconfigured: esperando "configure"
[lidar_driver-1] [INFO] [lidar_driver]: on_configure: publicador /scan creado (frame laser_link, 10.0 Hz, 360 muestras)
[INFO] [launch.user]: lidar_driver está inactive: lo activo
[lidar_driver-1] [INFO] [lidar_driver]: on_activate: publicando en /scan
[WARNING] [launch]: caught SIGINT
[INFO] [lidar_driver-1]: sending signal 'SIGINT' to process[lidar_driver-1]
[INFO] [lidar_driver-1]: process has finished cleanly [pid 343848]
[lidar_driver-1] [INFO] [rclcpp]: signal_handler(signum=2)
[lidar_driver-1] [INFO] [lidar_driver]: on_shutdown: apagado desde el estado "active"
```

**Atajo nuevo en Rolling:** `LifecycleNode(..., autostart=True)` lleva el nodo a `active` sin escribir los eventos (comprobado: se ven `on_configure` y `on_activate` seguidos). Es cómodo, pero no permite condiciones ni ordenar varios nodos. Para eso están los eventos o un gestor propio ([ejercicio 3](#6-ejercicios)).

## 4. Inspección y depuración

`ros2 lifecycle` es la herramienta para ver y mover los nodos gestionados. Con `ros2 run m2_6_lifecycle_py lidar_driver` en una terminal, en otra (salida real; es idéntica con el nodo de C++):

```text
$ ros2 lifecycle nodes
/lidar_driver
$ ros2 lifecycle get /lidar_driver
unconfigured [1]
$ ros2 lifecycle list /lidar_driver
- configure [1]
	Start: unconfigured
	Goal: configuring
- shutdown [5]
	Start: unconfigured
	Goal: shuttingdown
$ ros2 topic list
/lidar_driver/transition_event
/parameter_events
/rosout
$ ros2 lifecycle set /lidar_driver configure
Transitioning successful
$ ros2 lifecycle get /lidar_driver
inactive [2]
$ ros2 topic info /scan
Type: sensor_msgs/msg/LaserScan
Publisher count: 1
Subscription count: 0
$ ros2 topic hz /scan          # en inactive: no imprime nada
$ ros2 lifecycle set /lidar_driver activate
Transitioning successful
$ ros2 topic hz /scan
average rate: 9.999
	min: 0.095s max: 0.104s std dev: 0.00213s window: 9
$ ros2 topic echo /scan --once --field header
stamp:
  sec: 1797718519
  nanosec: 418953994
frame_id: laser_link
---
$ ros2 lifecycle set /lidar_driver deactivate
Transitioning successful
$ ros2 lifecycle set /lidar_driver cleanup
Transitioning successful
$ ros2 lifecycle get /lidar_driver
unconfigured [1]
$ ros2 lifecycle set /lidar_driver activate
Unknown transition requested, available ones are:
- configure [1]
- shutdown [5]
$ ros2 lifecycle set /lidar_driver shutdown
Transitioning successful
$ ros2 lifecycle get /lidar_driver
finalized [4]
```

Lo que muestra la secuencia:

- En `unconfigured`, `/scan` **no existe**. En `inactive` existe (un publicador), pero no llega ningún mensaje. Solo en `active` publica a 10 Hz.
- `ros2 lifecycle list` muestra las transiciones posibles **desde el estado actual**. Pedir una que no existe da `Unknown transition requested`.
- En `finalized` el proceso **sigue vivo** (hay que pararlo con Ctrl+C): un nodo finalizado ya no hace nada, pero su destrucción es cosa del proceso.

Y lo que escribe el nodo:

```text
[INFO] [lidar_driver]: Creado en estado unconfigured: esperando "configure"
[INFO] [lidar_driver]: on_configure: publicador /scan creado (frame laser_link, 10.0 Hz, 360 muestras)
[INFO] [lidar_driver]: on_activate: publicando en /scan
[INFO] [lidar_driver]: on_deactivate: publicación detenida
[INFO] [lidar_driver]: on_cleanup: recursos liberados
[INFO] [lidar_driver]: on_shutdown: apagado desde el estado "unconfigured"
```

`on_shutdown` recibe el estado **de partida** (`unconfigured`), no el de destino.

**Los servicios del ciclo de vida** (`ros2 service list -t`, filtrado):

```text
/lidar_driver/change_state [lifecycle_msgs/srv/ChangeState]
/lidar_driver/get_available_states [lifecycle_msgs/srv/GetAvailableStates]
/lidar_driver/get_available_transitions [lifecycle_msgs/srv/GetAvailableTransitions]
/lidar_driver/get_state [lifecycle_msgs/srv/GetState]
/lidar_driver/get_transition_graph [lifecycle_msgs/srv/GetAvailableTransitions]
```

`ros2 lifecycle set` no es más que un cliente de `change_state`. Lo mismo se puede hacer con `ros2 service call /lidar_driver/change_state lifecycle_msgs/srv/ChangeState "{transition: {id: 1}}"` (1 = configure, 3 = activate). Para ver las transiciones según ocurren: `ros2 topic echo /lidar_driver/transition_event`.

**En RViz** añade un display *LaserScan* con el topic `/scan` y *Fixed Frame* `laser_link`. El barrido solo aparece mientras el nodo está en `active`.

![RViz mostrando /scan del lidar_driver activo](assets/2_6_rviz_scan.png)

El estado global de RViz sale en naranja («Fixed Frame [laser_link] does not exist»): ningún nodo publica TF para `laser_link`. El LaserScan se dibuja igualmente porque está en el mismo frame que el *Fixed Frame*. Con un robot completo, `robot_state_publisher` publicaría ese frame (módulo [2.2](2_2_urdf_xacro.md)).

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| El nodo arranca y no publica nada, sin errores | Es un nodo lifecycle y nadie lo ha configurado ni activado | `ros2 lifecycle get`; actívalo a mano o con un launch |
| El nodo está `active`, pero `/scan` no publica | `on_activate` no llama a `super().on_activate()` / `LifecycleNode::on_activate()` | Llama siempre a la clase base en `on_activate` y `on_deactivate` |
| Sigue publicando en `inactive` | El timer se creó en el constructor o en `on_configure` (los timers no están gestionados) | Crea el timer en `on_activate` y destrúyelo en `on_deactivate` |
| C++: `rclcpp::spin(node)` no compila (*no matching function*) | `LifecycleNode` no deriva de `rclcpp::Node` | `rclcpp::spin(node->get_node_base_interface())` |
| C++, al pulsar Ctrl+C: `LifecycleNode is not shut down: Node still in state(3) in destructor` | Se destruye el nodo sin pasar por `shutdown` | Callback *pre-shutdown* que llame a `node->shutdown()` ([3.2](#32-c)) |
| C++: `node->shutdown()` después de `spin()` falla con `publisher's context is invalid` | Tras Ctrl+C el contexto ya no es válido | Hazlo en un callback *pre-shutdown* |
| `Unknown transition requested, available ones are: ...` | La transición no existe desde el estado actual (p. ej., `activate` desde `unconfigured`) | `ros2 lifecycle list <nodo>` y sigue el orden de la máquina de estados |
| `Transitioning failed` | El callback devolvió FAILURE (o dio error) | Mira el log del nodo y `ros2 lifecycle get` |
| El launch no activa el nodo | Se emitió `activate` sin esperar a `inactive`, o `configure` falló | `OnStateTransition(goal_state='inactive')` y revisa el log de `on_configure` |
| Launch: `TypeError: ... missing 1 required keyword-only argument: 'namespace'` | `LifecycleNode` exige `namespace=`, a diferencia de `Node` | Añade `namespace=''` |
| Al pulsar Ctrl+C en un launch, `process has died [... exit code -2]` tras ver `on_shutdown` | El proceso recibe dos SIGINT (el de la terminal y el que reenvía launch) y el segundo llega durante el apagado | Inofensivo si `on_shutdown` ya se ejecutó |

## 6. Ejercicios

Las soluciones están en [soluciones/2_6_lifecycle.md](soluciones/2_6_lifecycle.md).

**Ejercicio 1: un driver que falla.** Escribe en Python y en C++ un nodo lifecycle `failing_driver` (un lidar simulado como `lidar_driver`) con dos fallos configurables: `connect_failures` (int, 2), el número de veces que `on_configure` devuelve FAILURE («el lidar no responde») antes de conectar; y `crash_on_activate` (bool, `false`), que hace que `on_activate` lance una excepción. ¿En qué estado queda el nodo tras cada fallo? ¿Cómo lo recuperas sin reiniciar el proceso?

<details><summary>Pista</summary>

El número de intentos es estado del nodo, no un parámetro: guárdalo en un atributo. Para la excepción, implementa `on_error` y decide si devuelves SUCCESS (vuelve a `unconfigured`) o FAILURE (`finalized`). Comprueba el estado después de cada `ros2 lifecycle set` con `ros2 lifecycle get`.

</details>

[Ver solución](soluciones/2_6_lifecycle.md#ejercicio-1)

**Ejercicio 2: controlar las transiciones a mano.** Con `lidar_driver` en marcha y solo con la terminal:

1. Configúralo y comprueba que `/scan` existe, pero no publica.
2. Actívalo y mide su frecuencia.
3. Cambia `rate_hz` a 2.0 y consigue que el driver lo aplique **sin reiniciar el proceso**.
4. Intenta activar desde `unconfigured` y explica el mensaje.
5. Apágalo con `shutdown`.

<details><summary>Pista</summary>

`ros2 lifecycle set/get/list`, `ros2 topic info` y `ros2 topic hz`. Los parámetros se leen en `on_configure`: piensa qué transiciones hay que hacer para volver a pasar por ahí. `ros2 param set /lidar_driver rate_hz 2.0` funciona en cualquier estado.

</details>

[Ver solución](soluciones/2_6_lifecycle.md#ejercicio-2)

**Ejercicio 3 (reto abierto): un gestor de ciclo de vida propio.** Escribe en Python y en C++ un nodo `lifecycle_manager` que reciba una lista de nodos (`node_names`) y los lleve a `active` **en orden**: primero configura todos y después los activa todos. Debe esperar a que cada nodo exista y detenerse si una transición falla. Lánzalo con dos `lidar_driver` (`front_lidar` y `rear_lidar`, cada uno en su topic). Para ir más allá: apagado ordenado en orden inverso al pulsar Ctrl+C, un servicio para pausar y reanudar todo el sistema, o vigilancia del estado de cada nodo (como los *bonds* de Nav2).

<details><summary>Pista</summary>

Cada nodo ofrece `/<nombre>/change_state` (`lifecycle_msgs/srv/ChangeState`) y `/<nombre>/get_state`. Los identificadores de transición están en `lifecycle_msgs.msg.Transition` (`TRANSITION_CONFIGURE`, `TRANSITION_ACTIVATE`). Si haces la secuencia desde `main` (no desde un callback), puedes esperar cada respuesta con `spin_until_future_complete` sin interbloqueos. En el launch, `name=` renombra el nodo y `remappings=[('scan', ...)]` cambia su topic.

</details>

[Ver solución](soluciones/2_6_lifecycle.md#ejercicio-3)

## 7. Resumen

- Un **nodo lifecycle** no hace nada al arrancar: un gestor lo lleva por `unconfigured → inactive → active` y vuelta, hasta `finalized`.
- Cada transición ejecuta tu callback (`on_configure`, `on_activate`…), que devuelve SUCCESS, FAILURE (se rechaza) o ERROR/excepción (`on_error` decide).
- Regla práctica: **configure** reserva recursos, **activate** empieza a trabajar, **deactivate** para, **cleanup** libera y **shutdown** libera todo.
- Los **publicadores lifecycle** solo entregan mensajes en `active`, si llamas a la clase base. Los **timers** hay que gestionarlos a mano.
- Cada nodo ofrece `~/change_state`, `~/get_state`… y el topic `~/transition_event`. `ros2 lifecycle` y cualquier gestor los usan.
- En launch: `LifecycleNode` + `EmitEvent(ChangeState)` + `RegisterEventHandler(OnStateTransition)`, o `autostart=True` (nuevo en Rolling).
- En C++, `rclcpp::spin(node->get_node_base_interface())` y un callback *pre-shutdown* para cerrar ordenadamente con Ctrl+C.

## 8. Para saber más

- [Nodos gestionados (tutorial y demo)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html)
- [Artículo de diseño del ciclo de vida](https://design.ros2.org/articles/node_lifecycle.html)
- [Manejadores de eventos en launch](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-Event-Handlers.html)
- [Demo `lifecycle` (C++) en ros2/demos](https://github.com/ros2/demos/tree/rolling/lifecycle)
- [Demo `lifecycle_py` (Python) en ros2/demos](https://github.com/ros2/demos/tree/rolling/lifecycle_py)
- [`rclcpp_lifecycle` en el índice de paquetes](https://index.ros.org/p/rclcpp_lifecycle/)
- [`lifecycle_msgs` en el índice de paquetes](https://index.ros.org/p/lifecycle_msgs/)
- [Acción `LifecycleNode` de launch_ros (código fuente)](https://github.com/ros2/launch_ros/blob/rolling/launch_ros/launch_ros/actions/lifecycle_node.py)
- [`nav2_lifecycle_manager` en el índice de paquetes](https://index.ros.org/p/nav2_lifecycle_manager/)

[⬅ Anterior](2_5_executors.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_7_componentes.md)
