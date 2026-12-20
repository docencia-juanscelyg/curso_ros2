# P3 Proyecto final: navegación autónoma

[⬅ Anterior](3_10_rendimiento_reproducibilidad.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](../glosario.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Requisitos](#21-requisitos)
  - [2.2 Arquitectura](#22-arquitectura)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.0 Hitos de desarrollo](#30-hitos-de-desarrollo)
  - [3.1 Python](#31-python)
  - [3.2 C++](#32-c)
  - [3.3 Comparativa Python vs C++](#33-comparativa-python-vs-c)
  - [3.4 Una misión reproducible](#34-una-misión-reproducible)
  - [3.5 Del simulador al robot real](#35-del-simulador-al-robot-real)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

- Integrar en un sistema completo lo visto en el curso: parámetros y launch, servicios, acciones con feedback y cancelación, mensajes propios, nodos gestionados, simulación y navegación.
- Escribir una aplicación de navegación que funcione igual con Nav2 y con EasyNav, apoyándose en la interfaz común `NavigateToPose`.
- Hacer que la aplicación sea robusta: que arranque antes que el stack, que no se quede atascada en un punto inalcanzable, que se pueda pausar y detener de forma ordenada.
- Grabar cada misión en un bag y analizarla después, de forma que cualquiera pueda repetir el experimento.
- Preparar el paso del simulador a un robot real: qué cambia y qué se comprueba antes.

## 1. El problema

Un robot de vigilancia tiene que recorrer los puntos de control de un edificio, vuelta tras vuelta, sin nadie a los mandos. Un punto puede quedar bloqueado (una puerta cerrada, una caja en medio), y el robot no puede quedarse atascado intentándolo para siempre. Un operador tiene que poder pausarlo cuando pasa gente y reanudarlo después, y también detenerlo del todo de forma ordenada. El equipo aún no ha decidido si usará Nav2 o EasyNav, quiere demostrar con datos que la misión se cumple, y la persona que lo pruebe en el robot real no es la misma que lo programó.

```mermaid
flowchart LR
    S["script con<br/>una lista de puntos"] -->|"objetivo 1, 2, 3…"| N[stack de navegación]
    S -.- X1["Arranca antes que el stack:<br/>el primer objetivo se pierde"]
    S -.- X2["Punto inalcanzable:<br/>se queda atascado"]
    S -.- X3["Sin pausa ni parada ordenada"]
    S -.- X4["Ligado a un stack concreto"]
    N -.- X5["Nada grabado:<br/>«a mí me funcionó»"]
    class S,N rosnode
    class X1,X2,X3,X4,X5 bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

Un nodo **gestor de patrulla**, `patrol_manager`, por encima del stack de navegación. Cada necesidad se resuelve con algo que ya conoces:

| Necesidad | Pieza | Módulo |
|---|---|---|
| Ruta configurable sin recompilar | Parámetros en YAML (`waypoint_names` + `waypoints.<nombre>`) | [1.7](../fase1_basico/1_7_parametros_launch.md) |
| Pausar y reanudar | Servicio `~/pause` (`std_srvs/srv/SetBool`) | [1.5](../fase1_basico/1_5_servicios.md) |
| Ir a cada punto, con progreso y cancelación | Acción `NavigateToPose` con feedback | [1.6](../fase1_basico/1_6_acciones.md), [3.2](3_2_nav2.md) |
| Informar del estado de la misión | Mensaje propio `curso_interfaces/msg/PatrolStatus` (el del proyecto P1) | [1.4](../fase1_basico/1_4_interfaces.md) |
| Arranque y parada ordenados | Nodo gestionado (lifecycle) | [2.6](../fase2_intermedio/2_6_lifecycle.md) |
| Robot, sensores y mundo | Simulación común (`curso_robot_gazebo`) | [2.3](../fase2_intermedio/2_3_gazebo.md) |
| Mapa y localización | `curso_navigation`: mapa de slam_toolbox + AMCL | [3.1](3_1_slam_localizacion.md) |
| No depender de un stack | La acción común: Nav2 de serie, EasyNav con `easynav_nav2_bridge` | [3.2](3_2_nav2.md)–[3.5](3_5_comparativa_nav2_easynav.md) |
| No quedarse atascado | Reintentos limitados y salto al siguiente punto (`PatrolPlan`) | — |
| Lógica verificable | `PatrolPlan` sin ROS, con tests unitarios | [2.8](../fase2_intermedio/2_8_testing.md) |
| Misión reproducible | Bag de la misión, análisis desde el bag, entorno en Docker | [1.8](../fase1_basico/1_8_herramientas.md), [3.10](3_10_rendimiento_reproducibilidad.md) |

### 2.1 Requisitos

- **R1. Ruta.** El gestor lee de un YAML una lista ordenada de waypoints con nombre (`[x, y, yaw]` en `map`), el número de vueltas (`laps`, 0 = sin fin) y los reintentos por waypoint (`max_retries`). Una ruta mal escrita se rechaza en `configure`.
- **R2. Independencia del stack.** Usa solo la acción `navigate_to_pose`; un argumento del launch (`stack:=nav2|easynav`) elige el stack, sin cambiar el código.
- **R3. Arranque robusto.** El gestor no envía el primer objetivo hasta que el stack está listo (la acción existe y el localizador publica `map → base_footprint`), y si aun así el stack rechaza el objetivo, reintenta sin contarlo como fallo.
- **R4. Fallos.** Un waypoint que falla (o que supera `goal_timeout`) se reintenta `max_retries` veces; después se abandona y la patrulla sigue con el siguiente.
- **R5. Pausa.** `~/pause` con `true` cancela el objetivo en curso y el robot se detiene; con `false` reanuda hacia el mismo waypoint. Un objetivo cancelado por una pausa no cuenta como fallo.
- **R6. Ciclo de vida.** `configure` lee y valida la ruta; `activate` empieza; `deactivate` cancela y detiene el robot; `cleanup` y `shutdown` liberan todo.
- **R7. Estado.** Publica `patrol_status` a 2 Hz con el estado, el waypoint actual, las vueltas y la distancia restante (en metros, del feedback de la acción).
- **R8. Reproducibilidad.** Con `record:=true`, la misión queda en un bag con el estado y los datos del robot.
- **R9. Paridad.** Mismo comportamiento y mismos nombres en Python y en C++.

### 2.2 Arquitectura

```mermaid
flowchart LR
    subgraph SIM["Simulación (o robot real)"]
        GZ[("Gazebo<br/>curso_world")] --- BR[ros_gz_bridge]
    end
    BR --> SCAN(["/scan"])
    BR --> ODOM(["/odom"])
    BR --> TF(["/tf"])
    subgraph STACK["Stack (stack:=nav2 | easynav)"]
        NAV["Nav2<br/>bt_navigator + servidores"]
        EN["EasyNav<br/>system_main + easynav_nav2_bridge"]
    end
    SCAN --> STACK
    TF --> STACK
    PM["patrol_manager<br/>(lifecycle)"] -->|"NavigateToPose"| ACT(["/navigate_to_pose"])
    ACT --> STACK
    STACK -->|"feedback: distancia restante"| PM
    STACK --> CMD(["/cmd_vel"])
    CMD --> BR
    Y[("patrol.yaml<br/>ruta, vueltas, reintentos")] -.-> PM
    OP["operador"] -->|"~/pause (SetBool)"| PM
    OP -->|"ros2 lifecycle set"| PM
    PM -->|"PatrolStatus 2 Hz"| ST(["/patrol_status"])
    ST --> BAG[("ros2 bag record<br/>record:=true")]
    CMD --> BAG
    ODOM --> BAG
    class PM,BR,NAV,EN rosnode
    class SCAN,ODOM,TF,CMD,ST topic
    class ACT action
    class GZ hw
    class Y param
    class OP,BAG tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef action fill:#6a1b9a,stroke:#4a148c,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#4e342e,color:#ffffff
```

La ruta de `config/patrol.yaml` visita las dos salas del mundo y cruza dos veces la puerta: `puerta_oeste` (0.3, 1.6) → `sala_este_sur` (4.0, -3.0) → `sala_este_norte` (4.2, 1.2) → `puerta_este` (2.7, 1.6) → `esquina_noroeste` (-3.8, 3.0) → `inicio` (-3.0, 0.0), dos vueltas.

El estado de la misión (el campo `state` de `PatrolStatus`) y el del nodo gestionado son dos máquinas distintas: la misión solo avanza cuando el nodo está `active`.

```mermaid
stateDiagram-v2
    [*] --> IDLE: configure (ruta válida)
    IDLE --> MOVING: activate
    MOVING --> MOVING: waypoint alcanzado / siguiente
    MOVING --> MOVING: fallo → reintento o salto
    MOVING --> PAUSED: ~/pause true<br/>(cancela el objetivo)
    PAUSED --> MOVING: ~/pause false<br/>(mismo waypoint)
    MOVING --> IDLE: deactivate<br/>(cancela, el robot se detiene)
    PAUSED --> IDLE: deactivate
    MOVING --> FINISHED: última vuelta completada
    FINISHED --> [*]
```

Un waypoint inalcanzable con `max_retries: 1`:

```mermaid
sequenceDiagram
    participant PM as patrol_manager
    participant S as Stack (NavigateToPose)
    participant P as PatrolPlan
    PM->>S: objetivo «dentro_de_la_caja» (seq 1)
    S-->>PM: aceptado
    S-->>PM: ABORTED (no hay camino)
    PM->>P: on_failure()
    P-->>PM: 'retry' (reintento 1 de 1)
    PM->>S: mismo objetivo (seq 2)
    S-->>PM: ABORTED
    PM->>P: on_failure()
    P-->>PM: 'skip' (abandonados: 1)
    PM->>S: siguiente waypoint (seq 3)
```

## 3. Ejemplo guiado

La solución está en dos paquetes, [`p3_autonomous_nav_py`](../../ros2_ws/src/soluciones/p3_autonomous_nav_py/) y [`p3_autonomous_nav_cpp`](../../ros2_ws/src/soluciones/p3_autonomous_nav_cpp/), con el mismo nodo, la misma ruta y el mismo launch. Antes de leerla, intenta construirla por hitos.

### 3.0 Hitos de desarrollo

1. **La lógica sin ROS.** `PatrolPlan`: índice actual, vueltas, reintentos y saltos, con tests unitarios. → [2.8](../fase2_intermedio/2_8_testing.md)
2. **Un objetivo.** Un nodo que envía un `NavigateToPose` y espera el resultado, con Nav2 en marcha (`ros2 launch curso_navigation nav2.launch.py`). → [3.2](3_2_nav2.md)
3. **La ruta.** Lee los waypoints de un YAML y encadena objetivos. Comprueba que el primero no se pierde si lanzas el nodo antes que Nav2.
4. **Nodo gestionado.** Pasa el nodo a lifecycle y prueba las transiciones con `ros2 lifecycle set`. → [2.6](../fase2_intermedio/2_6_lifecycle.md)
5. **Pausa y estado.** El servicio `~/pause` y el topic `patrol_status`. Comprueba que una pausa no cuenta como fallo.
6. **Launch.** Un launch con `stack:=nav2|easynav`, el gestor como `LifecycleNode` y la grabación opcional.
7. **Con EasyNav.** Sin tocar el gestor, `stack:=easynav`. → [3.3](3_3_easynav_arquitectura.md)
8. **Misión grabada y analizada.** `record:=true` y un script que saque del bag los tiempos de cada tramo (ejercicio 1).

### 3.1 Python

```text
p3_autonomous_nav_py/
├── package.xml                     ← exec_depend: rclpy, nav2_msgs, std_srvs, curso_interfaces,
│                                      curso_navigation, ros2bag...
├── setup.py                        ← entry point patrol_manager; instala launch/ y config/
├── config/patrol.yaml              ← la ruta
├── launch/p3.launch.py             ← stack + patrulla + bag opcional
├── p3_autonomous_nav_py/
│   ├── patrol_logic.py             ← Waypoint y PatrolPlan (sin ROS)
│   └── patrol_manager.py           ← el nodo gestionado
└── test/test_patrol_logic.py       ← tests de PatrolPlan
```

**La lógica, sin ROS** (`patrol_logic.py`). `PatrolPlan` decide qué hacer tras cada resultado. Al estar separada del nodo, se prueba con pytest en milisegundos:

```python
def on_failure(self) -> str:
    """Devuelve 'retry' si hay que volver a intentarlo o 'skip' si se abandona."""
    if self.retries < self.max_retries:
        self.retries += 1
        return 'retry'
    self.skipped += 1
    self._advance()          # siguiente waypoint (y, si toca, siguiente vuelta)
    return 'skip'
```

**La ruta en el YAML.** Una lista de nombres y un parámetro por waypoint, que se lee mejor que una lista plana de números:

```yaml
patrol_manager:
  ros__parameters:
    use_sim_time: true
    waypoint_names: [puerta_oeste, sala_este_sur, sala_este_norte, puerta_este, esquina_noroeste, inicio]
    waypoints:
      puerta_oeste: [0.3, 1.6, 0.0]
      sala_este_sur: [4.0, -3.0, -1.57]
      ...
    laps: 2                 # 0 = patrullar sin fin
    max_retries: 1          # reintentos de un waypoint que falla
    goal_timeout: 180.0     # [s]
```

Como los nombres de los parámetros `waypoints.<nombre>` dependen de la lista, el nodo los declara en el constructor después de leer `waypoint_names`:

```python
self.declare_parameter('waypoint_names', ['inicio'])
for name in self.get_parameter('waypoint_names').value:
    # ERROR TÍPICO: no declarar los parámetros que vienen del YAML. rclpy
    # los ignora (o falla) si el nodo no los declara antes de leerlos.
    self.declare_parameter(f'waypoints.{name}', [0.0, 0.0, 0.0])
```

**El nodo gestionado** (`patrol_manager.py`) hereda de `rclpy.lifecycle.LifecycleNode`. En `on_configure` valida la ruta (si falla, devuelve `FAILURE` y el nodo vuelve a `unconfigured`) y crea el cliente de acción, el servicio y un **publicador gestionado**, que solo publica en `active`. `on_activate` arranca dos timers: el de control (10 Hz), que envía el objetivo pendiente y vigila el timeout, y el de estado (2 Hz).

El detalle más delicado es **reconocer respuestas de objetivos viejos**. Si una pausa cancela un objetivo y después se envía otro, el resultado `CANCELED` del primero llega más tarde y no debe contarse como un fallo del segundo. Cada objetivo lleva un número de secuencia, capturado en las lambdas:

```python
self.goal_seq_ += 1
seq = self.goal_seq_
# ERROR TÍPICO: no distinguir objetivos viejos de nuevos; el CANCELED de
# una pausa se interpretaría como un fallo del objetivo nuevo.
self.client_.send_goal_async(
    goal, feedback_callback=self.on_feedback).add_done_callback(
    lambda f: self.on_goal_response(f, seq))
```

```python
def on_result(self, future: Future, seq: int) -> None:
    result = future.result()
    if seq != self.goal_seq_ or result is None or self.plan_ is None:
        return                          # respuesta de un objetivo ya sustituido
    ...
    if result.status == GoalStatus.STATUS_SUCCEEDED:
        self.plan_.on_success()
    else:
        self.handle_failure()           # PatrolPlan: reintentar o saltar
```

**¿Cuándo está listo el stack?** Que el servidor de la acción exista no basta. Nav2 crea la acción al configurar `bt_navigator`, pero rechaza objetivos hasta activarlo. Y `easynav_nav2_bridge` ofrece la acción en cuanto arranca, antes de que EasyNav esté activo: **acepta** el objetivo, que se pierde por el camino, el robot no se mueve y el puente ignora los objetivos siguientes (`Trying to send new goals in state 1. Ignoring`). Lo vimos al desarrollar este proyecto, cuando el primer objetivo salió 7 ms antes de que EasyNav se activara. Por eso el gestor espera una señal común a los dos stacks: la TF `map → base_footprint` (módulo [2.1](../fase2_intermedio/2_1_tf2.md)), que sus localizadores solo publican cuando están activos. Después deja un margen de `start_delay` (2 s):

```python
def check_stack_ready(self) -> None:
    global_frame = self.get_parameter('global_frame').value
    robot_frame = self.get_parameter('robot_frame').value
    # can_transform no bloquea (sin timeout): se vuelve a mirar en el
    # siguiente ciclo del timer.
    if not self.client_.server_is_ready() or \
            not self.tf_buffer_.can_transform(global_frame, robot_frame, Time()):
        return
    self.stack_ready_ = True
    self.retry_at_ = self.now_s() + self.get_parameter('start_delay').value
```

Si aun así llega un rechazo **antes del primer objetivo aceptado**, se trata como «el stack aún no está listo» y se reintenta a los 2 s, como en el benchmark del [módulo 3.5](3_5_comparativa_nav2_easynav.md).

La pausa cancela el objetivo e invalida su número de secuencia; la reanudación solo marca el objetivo como pendiente, y el timer de control lo vuelve a enviar:

```python
def on_pause(self, request: SetBool.Request, response: SetBool.Response) -> SetBool.Response:
    if self.state_ == PatrolStatus.STATE_FINISHED:
        response.success, response.message = False, 'la patrulla ya ha terminado'
    elif request.data and self.state_ == PatrolStatus.STATE_MOVING:
        self.cancel_goal()             # cancela y hace goal_seq_ += 1
        self.state_ = PatrolStatus.STATE_PAUSED
        response.success, response.message = True, 'patrulla en pausa'
    elif not request.data and self.state_ == PatrolStatus.STATE_PAUSED:
        self.state_ = PatrolStatus.STATE_MOVING
        self.goal_pending_ = True
        response.success, response.message = True, 'patrulla reanudada'
    ...
```

**El launch** (`p3.launch.py`) reutiliza los launch de `curso_navigation`, cada uno en un `GroupAction`, y arranca el gestor como `LifecycleNode` con `autostart`, que hace las transiciones `configure` y `activate` por ti:

```python
patrol = LifecycleNode(
    package=PACKAGE, executable='patrol_manager', name='patrol_manager', namespace='',
    parameters=[LaunchConfiguration('patrol_file')],
    autostart=LaunchConfiguration('patrol_autostart'),
    output='screen',
)
```

Fíjate en los nombres de los argumentos: `patrol_file` y `patrol_autostart`, no `params_file` ni `autostart`. Un launch incluido dentro de un `GroupAction` **ve los argumentos del launch que lo incluye** ([módulo 3.2](3_2_nav2.md)), y `nav2.launch.py` ya tiene un `params_file` (su configuración) y un `autostart` (el de sus servidores). Con los nombres genéricos, Nav2 recibiría la ruta de la patrulla como configuración y `controller_server` no arrancaría (`Failed to load motion model plugin 'diff_drive': No 'plugin' param for param ns!`).

Argumentos: `stack` (`nav2` o `easynav`), `gui` y `rviz` (`true`), `patrol_autostart` (`true`), `patrol_file` (la ruta), `record` (`false`) y `bag` (`p3_<stack>`).

**Compilar y ejecutar** (con los stacks de `src/externos` ya compilados):

```bash
colcon build --symlink-install --packages-up-to p3_autonomous_nav_py p3_autonomous_nav_cpp
source install/setup.bash
ros2 launch p3_autonomous_nav_py p3.launch.py                  # Nav2, con Gazebo y RViz
ros2 launch p3_autonomous_nav_py p3.launch.py stack:=easynav   # EasyNav
```

En otra terminal:

```bash
ros2 topic echo /patrol_status
ros2 service call /patrol_manager/pause std_srvs/srv/SetBool "{data: true}"    # pausa
ros2 service call /patrol_manager/pause std_srvs/srv/SetBool "{data: false}"   # reanuda
```

Salida del gestor con Nav2, sin ventanas (`gui:=false rviz:=false record:=true`), con una pausa de 10 s en el último tramo de la primera vuelta. Fíjate en que el primer objetivo espera a que el stack esté listo y aun así Nav2 lo rechaza una vez: AMCL publica la TF antes de que `bt_navigator` se active.

```text
[patrol_manager-21] [INFO] [1797730338.041141128] [patrol_manager]: Configurado: puerta_oeste -> sala_este_sur -> sala_este_norte -> puerta_este -> esquina_noroeste -> inicio (2 vueltas)
[patrol_manager-21] [INFO] [1797730338.043282062] [patrol_manager]: Activo: patrullando
[patrol_manager-21] [INFO] [1797730341.308967677] [patrol_manager]: Stack listo (acción y TF map -> base_footprint); primer objetivo en 2 s
[patrol_manager-21] [INFO] [1797730343.332573245] [patrol_manager]: Hacia puerta_oeste (0.30, 1.60)
[patrol_manager-21] [INFO] [1797730343.334559931] [patrol_manager]: Objetivo rechazado: el stack aún no está activo; reintento en 2 s
[patrol_manager-21] [INFO] [1797730345.433883037] [patrol_manager]: Hacia puerta_oeste (0.30, 1.60)
[patrol_manager-21] [INFO] [1797730355.430905808] [patrol_manager]: puerta_oeste alcanzado
[patrol_manager-21] [INFO] [1797730355.437375053] [patrol_manager]: Hacia sala_este_sur (4.00, -3.00)
[patrol_manager-21] [INFO] [1797730375.082226360] [patrol_manager]: sala_este_sur alcanzado
...
[patrol_manager-21] [INFO] [1797730412.498729045] [patrol_manager]: Hacia inicio (-3.00, 0.00)
[patrol_manager-21] [INFO] [1797730413.462333185] [patrol_manager]: ~/pause(True): patrulla en pausa
[patrol_manager-21] [INFO] [1797730423.504373693] [patrol_manager]: ~/pause(False): patrulla reanudada
[patrol_manager-21] [INFO] [1797730423.573389403] [patrol_manager]: Hacia inicio (-3.00, 0.00)
[patrol_manager-21] [INFO] [1797730434.840677010] [patrol_manager]: inicio alcanzado
...
[patrol_manager-21] [INFO] [1797730514.290996621] [patrol_manager]: inicio alcanzado
[patrol_manager-21] [INFO] [1797730514.291271058] [patrol_manager]: Patrulla terminada: 2 vueltas, 0 objetivos abandonados
[INFO] [patrol_manager-21]: process has finished cleanly [pid 692166]
```

`/patrol_status` antes de la pausa, durante la pausa y al terminar:

```text
# antes de la pausa                      # en pausa                               # al terminar
stamp:                                   stamp:                                   stamp:
  sec: 72                                  sec: 81                                  sec: 179
  nanosec: 500000000                       nanosec: 0                               nanosec: 500000000
state: 1                                 state: 2                                 state: 3
current_waypoint: 5                      current_waypoint: 5                      current_waypoint: 0
total_waypoints: 6                       total_waypoints: 6                       total_waypoints: 6
laps_completed: 0                        laps_completed: 0                        laps_completed: 2
distance_to_waypoint: 3.126314640045166  distance_to_waypoint: 3.126314640045166  distance_to_waypoint: 0.2560660243034363
```

![Patrulla en RViz con Nav2: mapa, costmaps, camino planificado y robot](assets/p3_patrulla_rviz.png)

### 3.2 C++

```text
p3_autonomous_nav_cpp/
├── package.xml                              ← depend: rclcpp, rclcpp_lifecycle, rclcpp_action,
│                                               nav2_msgs, std_srvs, curso_interfaces...
├── CMakeLists.txt                           ← ejecutable patrol_manager + gtest de PatrolPlan
├── include/p3_autonomous_nav_cpp/patrol_logic.hpp   ← Waypoint, PatrolPlan, FailureAction
├── src/patrol_manager.cpp
├── config/patrol.yaml                       ← la misma ruta
├── launch/p3.launch.py                      ← el mismo launch, con PACKAGE = 'p3_autonomous_nav_cpp'
└── test/test_patrol_logic.cpp
```

El nodo hereda de `rclcpp_lifecycle::LifecycleNode`. Allí `create_publisher` devuelve directamente un `LifecyclePublisher`, que solo publica en `active`. El número de secuencia se captura por valor en las lambdas de `SendGoalOptions`:

```cpp
const unsigned int seq = ++goal_seq_;
rclcpp_action::Client<NavigateToPose>::SendGoalOptions options;
options.goal_response_callback = [this, seq](GoalHandle::SharedPtr handle) {
    if (seq != goal_seq_) {
      return;                     // respuesta de un objetivo ya sustituido
    }
    ...
  };
options.feedback_callback = [this](GoalHandle::SharedPtr,
  const std::shared_ptr<const NavigateToPose::Feedback> feedback) {
    distance_remaining_ = feedback->distance_remaining;
  };
options.result_callback = [this, seq](const GoalHandle::WrappedResult & result) {
    on_result(result, seq);
  };
client_->async_send_goal(goal, options);
```

`main` registra la transición `shutdown` como *pre-shutdown callback*, como en el proyecto P2. Así el nodo llega a `finalized` antes de que Ctrl+C invalide el contexto; si no, en Rolling el destructor avisa con `LifecycleNode is not shut down`. Un `LifecycleNode` no es un `rclcpp::Node`, así que se pasa su interfaz base a `spin`:

```cpp
std::weak_ptr<PatrolManager> weak_node = node;
rclcpp::contexts::get_global_default_context()->add_pre_shutdown_callback(
  [weak_node]() {
    if (auto n = weak_node.lock()) {
      n->shutdown();
    }
  });
rclcpp::spin(node->get_node_base_interface());
```

```bash
ros2 launch p3_autonomous_nav_cpp p3.launch.py stack:=easynav gui:=false rviz:=false record:=true
```

Salida con EasyNav, con una desactivación y reactivación del nodo gestionado a mitad (ejercicio 2):

```text
[patrol_manager-6] [INFO] [1797730337.453078966] [patrol_manager]: Configurado: puerta_oeste -> sala_este_sur -> sala_este_norte -> puerta_este -> esquina_noroeste -> inicio (2 vueltas)
[patrol_manager-6] [INFO] [1797730337.457889451] [patrol_manager]: Activo: patrullando
[patrol_manager-6] [INFO] [1797730342.640734205] [patrol_manager]: Stack listo (acción y TF map -> base_footprint); primer objetivo en 2 s
[patrol_manager-6] [INFO] [1797730344.640772130] [patrol_manager]: Hacia puerta_oeste (0.30, 1.60)
[patrol_manager-6] [INFO] [1797730356.688323976] [patrol_manager]: puerta_oeste alcanzado
...
[patrol_manager-6] [INFO] [1797730399.343380134] [patrol_manager]: Hacia esquina_noroeste (-3.80, 3.00)
[patrol_manager-6] [INFO] [1797730414.010876227] [patrol_manager]: Inactivo: patrulla detenida
[patrol_manager-6] [INFO] [1797730428.130597402] [patrol_manager]: ~/pause(True): nada que hacer en este estado
[patrol_manager-6] [INFO] [1797730429.596218806] [patrol_manager]: Activo: patrullando
[patrol_manager-6] [INFO] [1797730429.696179116] [patrol_manager]: Hacia esquina_noroeste (-3.80, 3.00)
[patrol_manager-6] [INFO] [1797730432.760888179] [patrol_manager]: esquina_noroeste alcanzado
...
[patrol_manager-6] [INFO] [1797730530.981792358] [patrol_manager]: inicio alcanzado
[patrol_manager-6] [INFO] [1797730530.981882808] [patrol_manager]: Patrulla terminada: 2 vueltas, 0 objetivos abandonados
[INFO] [patrol_manager-6]: process has finished cleanly [pid 692073]
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Clase base | `rclpy.lifecycle.LifecycleNode` | `rclcpp_lifecycle::LifecycleNode` |
| Publicador gestionado | `create_lifecycle_publisher(...)` | `create_publisher(...)` (ya es un `LifecyclePublisher`) |
| Activar el publicador | `super().on_activate(state)` | `LifecycleNode::on_activate(state)` |
| Objetivo rechazado | `handle.accepted == False` | `handle == nullptr` |
| ¿Stack listo? (TF sin bloquear) | `Buffer()` + `TransformListener(buf, self, spin_thread=False)`; `can_transform(g, r, Time())` | `tf2_ros::Buffer(get_clock())` + `TransformListener(*buf, this, false)`; `canTransform(g, r, tf2::TimePointZero)` |
| Feedback | `feedback_callback` en `send_goal_async` | `SendGoalOptions::feedback_callback` |
| Al cerrar con Ctrl+C | No se ejecuta `on_shutdown` (el contexto ya está apagado, ver [2.6](../fase2_intermedio/2_6_lifecycle.md)); `destroy_node()` libera los recursos | *pre-shutdown callback* que pide la transición `shutdown()` y lleva el nodo a `finalized` |
| `spin` | `rclpy.spin(node)` | `rclcpp::spin(node->get_node_base_interface())` |
| Tests de la lógica | pytest (`test_patrol_logic.py`) | gtest (`test_patrol_logic.cpp`) |

### 3.4 Una misión reproducible

Que la misión funcione en tu ordenador no basta. Para que otra persona la repita y obtenga lo mismo hacen falta tres cosas, que el curso ya te ha dado:

1. **El mismo código y las mismas dependencias.** El repositorio del curso más [`fase3.repos`](../../ros2_ws/fase3.repos) fija la rama de Nav2, slam_toolbox y EasyNav, pero una rama avanza. Para fijar el commit exacto de cada uno, genera un `.repos` con los hashes. El curso incluye [`fase3_exacto.repos`](../../ros2_ws/fase3_exacto.repos), con los commits con los que se obtuvieron todas las salidas de la fase 3:

   ```bash
   vcs export --exact src/externos > fase3_exacto.repos     # guardar
   vcs import src/externos < fase3_exacto.repos             # reproducir (sin --shallow)
   ```

   El [ejercicio 2 de 3.10](soluciones/3_10_rendimiento_reproducibilidad.md#ejercicio-2) mete el entorno en una imagen de Docker con la base fijada por digest; el mismo `Dockerfile`, con `fase3_exacto.repos` y `ros2 launch p3_autonomous_nav_py p3.launch.py gui:=false rviz:=false record:=true` como comando, empaqueta la misión.

2. **La misma configuración.** Todo lo que cambia el resultado está en archivos: `patrol.yaml`, `nav2_params.yaml` o `easynav_costmap.params.yaml`, el mapa y el mundo. Guárdalos junto al bag.

3. **Los datos de la misión.** Con `record:=true`, el bag guarda `/patrol_status`, `/cmd_vel`, `/odom`, `/tf`, `/tf_static`, `/clock` y `/scan`:

   ```text
   $ ros2 bag info p3_nav2
   Files:             0_p3_nav2_2026_12_20-02_32_17.mcap
   Bag size:          21.5 MiB
   Storage id:        mcap
   ROS Distro:        rolling
   Duration:          180.974000000s
   Start:             Jan  1 1970 01:00:00.002000000 (0.002000000)
   End:               Jan  1 1970 01:03:00.976000000 (180.976000000)
   Messages:          201825
   Topic information: Topic: /clock | Type: rosgraph_msgs/msg/Clock | Count: 180973 | Serialization Format: cdr
                      Topic: /cmd_vel | Type: geometry_msgs/msg/TwistStamped | Count: 3211 | Serialization Format: cdr
                      Topic: /odom | Type: nav_msgs/msg/Odometry | Count: 5322 | Serialization Format: cdr
                      Topic: /patrol_status | Type: curso_interfaces/msg/PatrolStatus | Count: 361 | Serialization Format: cdr
                      Topic: /scan | Type: sensor_msgs/msg/LaserScan | Count: 1810 | Serialization Format: cdr
                      Topic: /tf | Type: tf2_msgs/msg/TFMessage | Count: 10147 | Serialization Format: cdr
                      Topic: /tf_static | Type: tf2_msgs/msg/TFMessage | Count: 1 | Serialization Format: cdr
   Services:          0
   ```

   Las fechas de 1970 no son un error: con `use_sim_time`, las marcas de tiempo son las del reloj simulado, que empieza en 0. Los 180 s son los de la misión completa, pausa incluida.

Con el bag se puede analizar la misión sin volver a simular. El ejercicio 1 calcula los tiempos de cada tramo y de cada vuelta.

### 3.5 Del simulador al robot real

Todo lo anterior funciona en un robot real **sin cambiar el gestor**: solo habla con la acción `navigate_to_pose`. Lo que cambia está debajo:

| Qué | En simulación | En el robot real |
|---|---|---|
| Robot y sensores | `curso_robot_gazebo` (`sim:=true`) | El driver del robot: debe publicar `/odom`, `/scan` y la TF `odom → base_footprint`, y aceptar `/cmd_vel` (comprueba si espera `Twist` o `TwistStamped`) |
| Descripción | `curso_robot_description` | El URDF del robot, publicado por `robot_state_publisher` |
| Reloj | `use_sim_time: true` en todos los nodos | `use_sim_time: false` en todos (incluido `patrol.yaml`) |
| Mapa | `curso_world.yaml` | Uno nuevo, hecho con slam_toolbox en el sitio real ([3.1](3_1_slam_localizacion.md)) |
| Waypoints | Los del mundo simulado | Medidos en el mapa nuevo (por ejemplo, con **Publish Point** de RViz) |
| Configuración del stack | `robot_radius` 0.25 m, 0.4 m/s | La geometría y los límites reales; velocidades bajas al principio |
| Seguridad | Ninguna consecuencia | Seta de emergencia física al alcance, área despejada, `collision_monitor` (Nav2) o el reflejo de colisión (EasyNav) activos |

Los launch de `curso_navigation` tienen un argumento `sim`: con `sim:=false` no arrancan Gazebo y esperan que el robot ya esté en marcha.

Antes de soltar el robot en modo autónomo, comprueba cada capa por separado, del sensor a la misión:

```mermaid
flowchart TD
    A["1. Driver: ros2 topic hz /scan /odom<br/>y teleoperación a baja velocidad"] --> B["2. TF: ros2 run tf2_tools view_frames<br/>map → odom → base_footprint → laser_link"]
    B --> C["3. Mapa con slam_toolbox<br/>y localización con AMCL"]
    C --> D["4. Un objetivo corto desde RViz<br/>(Nav2 Goal), a baja velocidad"]
    D --> E["5. patrol_manager con 2 waypoints,<br/>laps: 1 y record:=true"]
    E --> F["6. La ruta completa,<br/>con el bag de cada misión"]
    class A,B,C,D,E,F rosnode
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
```

Si no tienes un robot real, el proyecto está completo en simulación. El ejercicio 4 propone cómo acercarse a él sin hardware.

## 4. Inspección y depuración

| Comando | Qué mirar |
|---|---|
| `ros2 lifecycle get /patrol_manager` | `active [3]` mientras patrulla; `inactive [2]` tras `deactivate` |
| `ros2 lifecycle set /patrol_manager deactivate` / `activate` | Parar y reanudar la misión entera (el robot se detiene) |
| `ros2 topic echo /patrol_status` | `state` (0 IDLE, 1 MOVING, 2 PAUSED, 3 FINISHED), waypoint, vueltas, distancia |
| `ros2 action info /navigate_to_pose` | Un cliente (`/patrol_manager`) y un servidor (`bt_navigator` o `easynav_nav2_bridge`) |
| `ros2 topic echo /navigate_to_pose/_action/status --field status_list` | Estados de los objetivos: 2 EXECUTING, 4 SUCCEEDED, 5 CANCELED, 6 ABORTED |
| `ros2 param get /patrol_manager waypoint_names` | La ruta que ha cargado de verdad |
| `ros2 run rqt_graph rqt_graph` | El gestor conectado al stack por los topics de la acción (`/navigate_to_pose/_action/...`) |

![rqt_graph del proyecto final con Nav2](assets/p3_rqt_graph.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `patrol_manager` no hace nada y `ros2 lifecycle get` dice `unconfigured` | Lanzado con `Node` en lugar de `LifecycleNode`, o sin `autostart` | `LifecycleNode(..., autostart=True)` o las transiciones a mano con `ros2 lifecycle set` |
| Nav2 no arranca: `Failed to load motion model plugin 'diff_drive': No 'plugin' param for param ns!` | Un argumento del launch padre llamado `params_file` se propaga al `nav2.launch.py` incluido | Nombres propios para los argumentos del padre (`patrol_file`) |
| Al pedir `autostart:=false` para el gestor, Nav2 tampoco activa sus servidores | El mismo problema: `nav2.launch.py` también tiene un argumento `autostart` | Un nombre propio: `patrol_autostart` |
| `Objetivo rechazado: el stack aún no está activo` al empezar | El gestor envió el objetivo antes de que Nav2 activara `bt_navigator` | Normal: reintenta cada 2 s (R3) |
| Con EasyNav, el primer objetivo se acepta pero el robot no se mueve nunca; después, `Trying to send new goals in state 1. Ignoring` | El objetivo llegó a `easynav_nav2_bridge` antes de que EasyNav estuviera activo y se perdió; el puente se queda esperando su confirmación sin timeout | Esperar a que el stack esté listo (acción **y** TF del localizador) antes del primer objetivo; si ya ha pasado, reiniciar el puente o el launch |
| Tras una pausa, el waypoint se cuenta como fallido | Se interpreta el `CANCELED` del objetivo cancelado | Número de secuencia por objetivo; ignorar respuestas de objetivos viejos |
| `/patrol_status` no publica nada aunque el nodo está activo | Falta `super().on_activate(state)` (o `LifecycleNode::on_activate`) y el publicador gestionado sigue inactivo | Llamar a la implementación base en `on_activate` y `on_deactivate` |
| `ParameterNotDeclaredException` o la ruta tiene un solo punto (`inicio`) | `waypoints.<nombre>` no declarado, o el YAML no se cargó (nombre del nodo distinto en el YAML) | Declarar cada `waypoints.<nombre>`; la clave del YAML debe ser `patrol_manager` |
| La patrulla se queda en un waypoint para siempre | El stack ni avanza ni falla (EasyNav con un objetivo fuera del mapa, ejercicio 3), y no hay timeout | `goal_timeout` y `max_retries` (R4) |
| Nav2 da el waypoint por alcanzado, pero el robot está a más de medio metro | El punto estaba dentro de un obstáculo; NavFn (`tolerance: 0.5`) planifica hasta la celda libre más cercana | Revisar la ruta; comprobar la pose final con TF si importa; `tolerance: 0.0` para que falle |
| En el robot real, los objetivos se aceptan pero el robot no se mueve | El driver espera `Twist` y el stack publica `TwistStamped` (o al revés) | Comprueba el tipo con `ros2 topic info /cmd_vel -v` y ajusta el stack (por ejemplo, `use_cmd_vel_stamped` en EasyNav) |

## 6. Ejercicios

Las soluciones están en [soluciones/proyecto_final.md](soluciones/proyecto_final.md).

**Ejercicio 1: tiempos de la misión desde el bag.** Ejecuta la patrulla con los dos stacks grabando un bag (`record:=true`) y escribe un script que lea `/patrol_status` y calcule el tiempo de cada tramo y de cada vuelta. ¿Qué stack completa antes la misión? ¿Coincide con lo que viste en el módulo 3.5?

<details><summary>Pista</summary>

El tramo termina cuando cambia `current_waypoint`, y la vuelta cuando aumenta `laps_completed`. El estado se publica a 2 Hz, así que la precisión es de ±0.5 s. Usa la marca de tiempo del mensaje (`stamp`), que está en tiempo simulado. El esqueleto del lector es el de `analyze_bags.py` (3.5).

</details>

[Ver solución](soluciones/proyecto_final.md#ejercicio-1)

**Ejercicio 2: el ciclo de vida en marcha.** Con la patrulla en curso, desactiva el nodo (`ros2 lifecycle set /patrol_manager deactivate`). ¿Qué le pasa al robot? ¿Publica algo `/patrol_status`? ¿Responde `~/pause`? Vuelve a activarlo: ¿por dónde sigue la patrulla?

<details><summary>Pista</summary>

Mira `on_deactivate` y `on_activate`: qué cancelan, qué destruyen y qué mantienen. El servicio se crea en `configure`, no en `activate`.

</details>

[Ver solución](soluciones/proyecto_final.md#ejercicio-2)

**Ejercicio 3: un punto inalcanzable.** Escribe una ruta cuyo primer waypoint esté dentro de un obstáculo (la caja `box_a` está centrada en (-2.5, 2.0)) y lánzala con `patrol_file:=`. Comprueba en el log que se reintenta, se abandona y la patrulla continúa. ¿Cuánto tarda cada stack en rendirse?

<details><summary>Pista</summary>

`laps: 1` y `max_retries: 1` bastan para verlo. La ruta del archivo debe ser absoluta (`patrol_file:=$PWD/mi_ruta.yaml`). No te fíes solo del log del gestor: mira el estado final de cada objetivo y dónde se ha quedado el robot (`ros2 run tf2_ros tf2_echo map base_footprint`). Prueba también un punto fuera del mapa.

</details>

[Ver solución](soluciones/proyecto_final.md#ejercicio-3)

**Ejercicio 4 (reto abierto): hacia el robot real.** Elige una de estas direcciones y llévala tan lejos como puedas: (a) con un robot real, recorre la lista del [apartado 3.5](#35-del-simulador-al-robot-real) y patrulla un pasillo; (b) sin robot, empaqueta la misión en Docker con `fase3_exacto.repos` y comprueba que otra persona (u otro ordenador) obtiene los mismos tiempos de tramo; (c) dos robots patrullando a la vez con namespaces ([3.9](3_9_distribuido_microros.md)), cada uno con su gestor y su stack.

<details><summary>Pista</summary>

Para (b), la imagen necesita Gazebo sin pantalla (`gui:=false rviz:=false`) y el bag como volumen montado. Para (c), el gestor ya acepta otro nombre de acción (`action_name`): con namespaces, cada gestor habla con `/<robot>/navigate_to_pose`.

</details>

[Ver solución](soluciones/proyecto_final.md#ejercicio-4)

## 7. Resumen

- Un gestor de misión por encima del stack, hablando solo con `NavigateToPose`, funciona igual con Nav2 y con EasyNav y pasa del simulador al robot real sin cambios.
- Un nodo gestionado da un arranque y una parada ordenados: `configure` valida la ruta, `activate` empieza y `deactivate` detiene el robot.
- La robustez viene de casos concretos: reintentar si el stack aún no está listo, ignorar respuestas de objetivos viejos, limitar reintentos y saltar puntos inalcanzables, y aplicar un timeout a cada objetivo.
- La lógica de decisión, sin ROS, se prueba con tests unitarios; el nodo solo traduce a ROS.
- En un launch que incluye otros, los argumentos propios necesitan nombres propios: los incluidos dentro de un `GroupAction` ven los del padre.
- Una misión grabada en un bag, con el código, las dependencias y la configuración fijados, es un experimento que otros pueden repetir.

## 8. Para saber más

- [Nodos gestionados (artículo de diseño)](https://design.ros2.org/articles/node_lifecycle.html)
- [Configuración de `bt_navigator` y `NavigateToPose` (Nav2)](https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/)
- [Configurar un robot propio para Nav2](https://docs.nav2.org/rolling/configuration_and_development/first_time_robot_setup_guide/)
- [Cómo dar órdenes a EasyNav](https://easynavigation.github.io/latest/developer_guide/commanding.html)
- [Grabar y reproducir datos con `ros2 bag`](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html)
- [vcstool](https://github.com/dirk-thomas/vcstool)
- [REP 105: frames de coordenadas de robots móviles](https://reps.openrobotics.org/rep-0105/)

[⬅ Anterior](3_10_rendimiento_reproducibilidad.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](../glosario.md)
