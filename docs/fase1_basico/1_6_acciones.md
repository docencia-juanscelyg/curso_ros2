# 1.6 Acciones

[⬅ Anterior](1_5_servicios.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_7_parametros_launch.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Las tres partes de una acción](#21-las-tres-partes-de-una-acción)
  - [2.2 Cómo funciona por dentro](#22-cómo-funciona-por-dentro)
  - [2.3 Estados de un objetivo](#23-estados-de-un-objetivo)
  - [2.4 Cuándo usar una acción y cuándo no](#24-cuándo-usar-una-acción-y-cuándo-no)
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

- Explicar qué es una [acción](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Actions.html) y sus tres partes: objetivo, feedback y resultado, más la cancelación.
- Escribir un servidor de acciones en Python y en C++ que acepte o rechace objetivos, publique feedback y atienda cancelaciones.
- Escribir un cliente de acciones que envíe un objetivo, reciba el feedback y, si hace falta, lo cancele.
- Lanzar, seguir y cancelar acciones desde la terminal con `ros2 action` y los servicios internos de la acción.
- Explicar por qué un servidor de acciones necesita varios hilos para poder cancelar.

## 1. El problema

Un robot móvil tiene que ir a la base de carga y cargar la batería hasta el 80 %. Cargar tarda minutos. Con un **servicio**, el cliente se quedaría esperando todo ese tiempo sin saber cómo va la carga y sin poder decir «para, que hay una misión urgente». Además, el servidor estaría bloqueado dentro de su callback, sin atender a nadie más. Con **topics** se podría publicar el progreso, pero habría que inventar a mano cómo empezar, cómo parar y cómo saber si terminó bien.

```mermaid
sequenceDiagram
    participant C as Cliente
    participant S as Servidor (servicio)
    C->>S: «carga hasta el 80 %»
    activate S
    Note over S: Carga durante minutos...<br/>callback bloqueado
    Note over C: Sin progreso.<br/>¿Va bien? ¿Se ha colgado?
    C--xS: «¡para!» (no hay forma de pedirlo)
    S-->>C: «80 %» (por fin)
    deactivate S
```

## 2. La solución

Una **acción** es la comunicación de ROS 2 para **tareas largas**: el cliente envía un **objetivo** (*goal*), el servidor informa del **progreso** (*feedback*) mientras trabaja y al final envía un **resultado** (*result*). En cualquier momento el cliente puede pedir la **cancelación**. Ejemplos típicos: navegar a un punto (Nav2 usa la acción `NavigateToPose`), mover un brazo, girar la tortuga de turtlesim a un ángulo (`/turtle1/rotate_absolute`).

```mermaid
sequenceDiagram
    participant C as charge_client
    participant S as battery_charger
    C->>S: send_goal { target_percentage: 80 }
    S-->>C: aceptado
    C->>S: get_result (se queda pendiente)
    loop cada 0,5 s
        S--)C: feedback { current_percentage }
    end
    opt El cliente cancela
        C->>S: cancel_goal
        S-->>C: cancelación aceptada
    end
    S-->>C: result { final_percentage, elapsed_seconds } + estado (SUCCEEDED / CANCELED / ABORTED)
```

### 2.1 Las tres partes de una acción

El tipo se define en un archivo `.action` con tres bloques separados por `---` (lo viste en el [módulo 1.4](1_4_interfaces.md)):

```text
# curso_interfaces/action/ChargeBattery.action
float32 target_percentage      # objetivo
---
float32 final_percentage       # resultado
float32 elapsed_seconds
---
float32 current_percentage     # feedback
```

### 2.2 Cómo funciona por dentro

Una acción **no es un mecanismo nuevo del middleware**: se construye con **tres servicios y dos topics** ocultos bajo `<nombre>/_action/` ([artículo de diseño](https://design.ros2.org/articles/actions.html)):

```mermaid
flowchart LR
    C[charge_client] -->|petición| SG{{"_action/send_goal"}}
    C -->|petición| GR{{"_action/get_result"}}
    C -->|petición| CG{{"_action/cancel_goal"}}
    SG --> S[battery_charger]
    GR --> S
    CG --> S
    S -->|publica| FB(["_action/feedback"])
    S -->|publica| ST(["_action/status"])
    FB --> C
    ST --> C
    class C,S rosnode
    class SG,GR,CG service
    class FB,ST topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef service fill:#ef6c00,stroke:#e65100,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

| Canal | Tipo | Para qué |
|---|---|---|
| `send_goal` | servicio | Enviar el objetivo; el servidor responde si lo **acepta** o lo **rechaza** |
| `get_result` | servicio | Pedir el resultado; la respuesta llega **cuando la tarea termina** |
| `cancel_goal` | servicio | Pedir la cancelación de uno o de todos los objetivos |
| `feedback` | topic | Progreso del objetivo |
| `status` | topic | Estado de todos los objetivos del servidor |

Cada objetivo tiene un **identificador único (UUID)** que el cliente genera. Con él, varios clientes pueden usar el mismo servidor y cada uno sabe qué feedback y qué resultado son suyos.

El servidor tiene **cuatro callbacks**:

1. **goal**: decide si acepta o rechaza el objetivo. Debe ser rápido.
2. **cancel**: decide si acepta una petición de cancelación.
3. **accepted**: se llama al aceptar el objetivo; decide cuándo empieza la ejecución.
4. **execute**: hace el trabajo, publica feedback y termina con `succeed`, `canceled` o `abort`.

El punto delicado es que **execute dura mucho**, y mientras tanto el nodo tiene que seguir atendiendo las peticiones de cancelación y de nuevos objetivos. Cada lenguaje lo resuelve de una forma:

- **Python**: el servidor usa un [`MultiThreadedExecutor`](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html) y un [callback group reentrante](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html), para que la cancelación se procese en otro hilo mientras `execute_callback` sigue en marcha.
- **C++**: `handle_accepted` lanza `execute` en un **hilo propio** (`std::thread`) y vuelve enseguida, así que el executor de un solo hilo sigue libre.

### 2.3 Estados de un objetivo

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED: goal aceptado
    [*] --> Rechazado: goal rechazado
    ACCEPTED --> EXECUTING: empieza execute
    EXECUTING --> CANCELING: cancelación aceptada
    EXECUTING --> SUCCEEDED: succeed()
    EXECUTING --> ABORTED: abort()
    CANCELING --> CANCELED: canceled()
    CANCELING --> SUCCEEDED: terminó antes de poder parar
    SUCCEEDED --> [*]
    ABORTED --> [*]
    CANCELED --> [*]
    Rechazado --> [*]
```

La cancelación es una **petición**, no una orden: el servidor puede rechazarla y, si la acepta, es el código de `execute` quien debe comprobar `is_cancel_requested` (Python) o `is_canceling()` (C++), parar ordenadamente y llamar a `canceled()`.

### 2.4 Cuándo usar una acción y cuándo no

| Usa una acción si... | Usa otra cosa si... |
|---|---|
| La tarea dura segundos o más (navegar, cargar, mover un brazo) | La operación es instantánea: **servicio** ([1.5](1_5_servicios.md)) |
| Quieres feedback del progreso | Solo hay datos continuos sin principio ni fin: **topic** ([1.3](1_3_topics.md)) |
| Debe poder cancelarse | No hay nada que cancelar ni que esperar |
| Quieres saber si terminó bien, mal o se canceló | |

## 3. Ejemplo guiado

Simulamos el cargador de la batería de un robot:

- **`battery_charger`** ofrece la acción `/charge_battery` (`curso_interfaces/action/ChargeBattery`). La batería empieza al 20 % y carga al 5 %/s, con feedback cada 0,5 s (2 Hz). **Rechaza** objetivos mayores que 100 o menores que la carga actual, y también un segundo objetivo mientras carga. **Acepta** la cancelación.
- **`charge_client [objetivo] [cancelar_tras_s]`** envía el objetivo (80 % por defecto), muestra el feedback y el resultado. Si recibe un segundo número, cancela al cabo de esos segundos.

### 3.1 Python

Código completo en [`ros2_ws/src/m1_6_actions_py`](../../ros2_ws/src/m1_6_actions_py/).

```text
m1_6_actions_py/
├── package.xml              ← rclpy, curso_interfaces, action_msgs (GoalStatus)
├── setup.py                 ← entry_points: battery_charger y charge_client
├── setup.cfg
├── resource/m1_6_actions_py
├── m1_6_actions_py/
│   ├── __init__.py
│   ├── py.typed
│   ├── battery_charger.py
│   └── charge_client.py
└── test/
```

**Servidor** ([`battery_charger.py`](../../ros2_ws/src/m1_6_actions_py/m1_6_actions_py/battery_charger.py)). Creación del servidor con sus callbacks:

```python
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor

self.action_server_ = ActionServer(
    self,
    ChargeBattery,
    '/charge_battery',
    execute_callback=self.execute_callback,
    goal_callback=self.goal_callback,
    # ERROR TÍPICO: sin cancel_callback, el callback por defecto RECHAZA todas las
    # cancelaciones.
    cancel_callback=self.cancel_callback,
    # Reentrante: permite ejecutar cancel_callback mientras execute_callback sigue en marcha.
    callback_group=ReentrantCallbackGroup(),
)
```

Aceptar o rechazar el objetivo (rápido, sin ejecutar la tarea):

```python
def goal_callback(self, goal_request: ChargeBattery.Goal) -> GoalResponse:
    target = goal_request.target_percentage
    with self.lock_:
        if self.busy_:
            return GoalResponse.REJECT
        if target > 100.0 or target < self.percentage_:
            return GoalResponse.REJECT
        self.busy_ = True
    return GoalResponse.ACCEPT

def cancel_callback(self, goal_handle: ServerGoalHandle) -> CancelResponse:
    return CancelResponse.ACCEPT
```

El trabajo en sí:

```python
def execute_callback(self, goal_handle: ServerGoalHandle) -> ChargeBattery.Result:
    target = goal_handle.request.target_percentage
    ...
    while True:
        if goal_handle.is_cancel_requested:     # ¿nos han pedido parar?
            goal_handle.canceled()
            break
        if self.percentage_ >= target:          # ¿hemos terminado?
            goal_handle.succeed()
            break
        time.sleep(FEEDBACK_PERIOD)             # simula el trabajo (0,5 s)
        if goal_handle.is_cancel_requested:     # la cancelación pudo llegar durante el sleep
            continue
        self.percentage_ = min(target, self.percentage_ + CHARGE_RATE * FEEDBACK_PERIOD)
        feedback.current_percentage = self.percentage_
        goal_handle.publish_feedback(feedback)
    result.final_percentage = self.percentage_
    result.elapsed_seconds = time.monotonic() - start
    return result                               # el estado lo fija succeed()/canceled()
```

- `time.sleep` dentro de un callback normalmente es mala idea, pero aquí simula un trabajo largo y **no bloquea el nodo**, porque el executor tiene otros hilos libres.
- La segunda comprobación tras el `sleep` evita publicar feedback de un objetivo que ya está en estado *canceling*.
- `busy_` se protege con un `threading.Lock`, porque ahora hay varios hilos que lo leen y lo modifican.

Y el `main`, con el executor multihilo:

```python
with rclpy.init(args=args):
    node = BatteryCharger()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    executor.spin()
```

**Cliente** ([`charge_client.py`](../../ros2_ws/src/m1_6_actions_py/m1_6_actions_py/charge_client.py)):

```python
self.client_ = ActionClient(self, ChargeBattery, '/charge_battery')

def run(self, target: float, cancel_after: float | None) -> None:
    if not self.client_.wait_for_server(timeout_sec=5.0):
        return
    goal = ChargeBattery.Goal()
    goal.target_percentage = target
    # 1) Enviar el objetivo: el future da el goal handle (aceptado o rechazado)
    send_future = self.client_.send_goal_async(goal, feedback_callback=self.feedback_callback)
    rclpy.spin_until_future_complete(self, send_future)
    goal_handle = send_future.result()
    if goal_handle is None or not goal_handle.accepted:
        self.get_logger().warning('Objetivo RECHAZADO por el servidor')
        return
    # 2) Pedir el resultado (llegará al terminar)
    result_future = goal_handle.get_result_async()
    # 3) Opcional: esperar N segundos y cancelar
    if cancel_after is not None:
        rclpy.spin_until_future_complete(self, result_future, timeout_sec=cancel_after)
        if not result_future.done():
            cancel_future = goal_handle.cancel_goal_async()
            rclpy.spin_until_future_complete(self, cancel_future)
    rclpy.spin_until_future_complete(self, result_future)
    wrapped = result_future.result()   # .status (GoalStatus) y .result (ChargeBattery.Result)
```

El feedback llega a `feedback_callback` mientras el cliente está en `spin_until_future_complete`:

```python
def feedback_callback(self, feedback_msg: FeedbackMessage[ChargeBattery.Feedback]) -> None:
    pct = feedback_msg.feedback.current_percentage
    self.get_logger().info(f'Feedback: {pct:.1f} %')
```

`feedback_msg` es un mensaje envoltorio que incluye el UUID del objetivo; los datos están en `.feedback`. El estado final se compara con las constantes de `action_msgs/msg/GoalStatus` (por eso el paquete depende de `action_msgs`).

**Compilar y ejecutar:**

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to m1_6_actions_py
source install/setup.bash
ros2 run m1_6_actions_py battery_charger            # terminal 1
```

```bash
ros2 run m1_6_actions_py charge_client 30           # terminal 2: carga hasta el 30 %
ros2 run m1_6_actions_py charge_client 10           # rechazado: ya está al 30 %
ros2 run m1_6_actions_py charge_client 90 2         # hasta el 90 %, cancelando a los 2 s
```

Salida real del cliente:

```text
[INFO] [1797711382.050934746] [charge_client]: Enviando objetivo: 30.0 %
[INFO] [1797711382.053136276] [charge_client]: Objetivo aceptado
[INFO] [1797711382.556174178] [charge_client]: Feedback: 22.5 %
[INFO] [1797711383.058264257] [charge_client]: Feedback: 25.0 %
[INFO] [1797711383.560534758] [charge_client]: Feedback: 27.5 %
[INFO] [1797711384.062350358] [charge_client]: Feedback: 30.0 %
[INFO] [1797711384.067023078] [charge_client]: Resultado [SUCCEEDED]: 30.0 % en 2.0 s

[INFO] [1797711384.780344043] [charge_client]: Enviando objetivo: 10.0 %
[WARN] [1797711384.781596858] [charge_client]: Objetivo RECHAZADO por el servidor

[INFO] [1797711385.487712595] [charge_client]: Enviando objetivo: 90.0 %
[INFO] [1797711385.488997322] [charge_client]: Objetivo aceptado
[INFO] [1797711385.991198649] [charge_client]: Feedback: 32.5 %
[INFO] [1797711386.492799864] [charge_client]: Feedback: 35.0 %
[INFO] [1797711386.994264495] [charge_client]: Feedback: 37.5 %
[INFO] [1797711387.490842584] [charge_client]: Cancelando tras 2.0 s...
[INFO] [1797711387.495533027] [charge_client]: Feedback: 40.0 %
[INFO] [1797711388.001653566] [charge_client]: Resultado [CANCELED]: 40.0 % en 2.5 s
```

Y del servidor:

```text
[INFO] [1797711380.041067438] [battery_charger]: Acción /charge_battery lista. Batería al 20.0 %
[INFO] [1797711382.052476134] [battery_charger]: Objetivo 30.0 % aceptado
[INFO] [1797711382.555880927] [battery_charger]: Cargando... 22.5 %
...
[INFO] [1797711384.063768137] [battery_charger]: Carga completada: 30.0 %
[WARN] [1797711384.781227682] [battery_charger]: Objetivo 10.0 % rechazado: debe estar entre 30.0 y 100
[INFO] [1797711385.488506330] [battery_charger]: Objetivo 90.0 % aceptado
...
[INFO] [1797711387.496219368] [battery_charger]: Cargando... 40.0 %
[INFO] [1797711387.496529478] [battery_charger]: Petición de cancelación recibida: aceptada
[INFO] [1797711387.998414618] [battery_charger]: Carga cancelada al 40.0 %
```

Fíjate en que, tras «Cancelando...», aún llega un feedback: la cancelación viaja por la red mientras el servidor ya estaba en el siguiente paso. El porcentaje final de una cancelación puede variar en un paso (37,5 % o 40 %) según cuándo llegue la petición.

### 3.2 C++

Código completo en [`ros2_ws/src/m1_6_actions_cpp`](../../ros2_ws/src/m1_6_actions_cpp/).

```text
m1_6_actions_cpp/
├── package.xml          ← rclcpp, rclcpp_action, curso_interfaces
├── CMakeLists.txt
└── src/
    ├── battery_charger.cpp
    └── charge_client.cpp
```

Las acciones en C++ están en un paquete aparte, **`rclcpp_action`**, que hay que declarar en `package.xml` y en `CMakeLists.txt`:

```cmake
find_package(rclcpp REQUIRED)
find_package(rclcpp_action REQUIRED)
find_package(curso_interfaces REQUIRED)

add_executable(battery_charger src/battery_charger.cpp)
target_link_libraries(battery_charger
  ${rclcpp_TARGETS} ${rclcpp_action_TARGETS} ${curso_interfaces_TARGETS})
```

**Servidor** ([`battery_charger.cpp`](../../ros2_ws/src/m1_6_actions_cpp/src/battery_charger.cpp)). `create_server` recibe los tres callbacks como lambdas:

```cpp
using ChargeBattery = curso_interfaces::action::ChargeBattery;
using GoalHandle = rclcpp_action::ServerGoalHandle<ChargeBattery>;

action_server_ = rclcpp_action::create_server<ChargeBattery>(
  this, "/charge_battery",
  // 1) handle_goal: aceptar o rechazar
  [this](const rclcpp_action::GoalUUID & uuid,
  std::shared_ptr<const ChargeBattery::Goal> goal) {
    (void)uuid;
    return this->handle_goal(goal);   // REJECT o ACCEPT_AND_EXECUTE
  },
  // 2) handle_cancel: aceptar o rechazar la cancelación
  [this](const std::shared_ptr<GoalHandle> goal_handle) {
    (void)goal_handle;
    return rclcpp_action::CancelResponse::ACCEPT;
  },
  // 3) handle_accepted: lanzar execute en un hilo propio y volver enseguida
  [this](const std::shared_ptr<GoalHandle> goal_handle) {
    std::thread{[this, goal_handle]() {this->execute(goal_handle);}}.detach();
  });
```

- **ERROR TÍPICO:** llamar a `execute(goal_handle)` directamente dentro de `handle_accepted`. El executor queda bloqueado hasta que termina la carga y no puede procesar la cancelación.
- `.detach()` deja el hilo funcionando por su cuenta. La lambda captura `goal_handle` (un `shared_ptr`), así que el objetivo sigue vivo mientras el hilo lo use.
- Con un hilo extra, `percentage_` y `busy_` se protegen con un `std::mutex`.

El bucle de `execute` es igual que en Python; `succeed` y `canceled` reciben el resultado:

```cpp
while (rclcpp::ok()) {
  if (goal_handle->is_canceling()) {
    fill_result(result, start);
    goal_handle->canceled(result);
    break;
  }
  if (percentage_ >= target) {
    fill_result(result, start);
    goal_handle->succeed(result);
    break;
  }
  std::this_thread::sleep_for(std::chrono::duration<double>(kFeedbackPeriod));
  if (goal_handle->is_canceling()) {
    continue;
  }
  {
    std::lock_guard<std::mutex> lock(mutex_);
    percentage_ = std::min(target, percentage_ + kChargeRate * kFeedbackPeriod);
    feedback->current_percentage = static_cast<float>(percentage_);
  }
  goal_handle->publish_feedback(feedback);
}
```

El `main` usa el `rclcpp::spin` normal, de un solo hilo: el trabajo largo ya va en su propio hilo.

**Cliente** ([`charge_client.cpp`](../../ros2_ws/src/m1_6_actions_cpp/src/charge_client.cpp)):

```cpp
auto node = rclcpp::Node::make_shared("charge_client");
auto client = rclcpp_action::create_client<ChargeBattery>(node, "/charge_battery");
if (!client->wait_for_action_server(5s)) { ... }

rclcpp_action::Client<ChargeBattery>::SendGoalOptions options;
options.feedback_callback =
  [node](GoalHandle::SharedPtr, const std::shared_ptr<const ChargeBattery::Feedback> fb) {
    RCLCPP_INFO(node->get_logger(), "Feedback: %.1f %%", fb->current_percentage);
  };

auto goal_future = client->async_send_goal(goal, options);
rclcpp::spin_until_future_complete(node, goal_future);
GoalHandle::SharedPtr goal_handle = goal_future.get();
if (!goal_handle) { /* rechazado: el goal handle es nulo */ }

auto result_future = client->async_get_result(goal_handle);
if (cancel_after) {
  if (rclcpp::spin_until_future_complete(node, result_future, timeout) ==
    rclcpp::FutureReturnCode::TIMEOUT)
  {
    auto cancel_future = client->async_cancel_goal(goal_handle);
    rclcpp::spin_until_future_complete(node, cancel_future);
  }
}
rclcpp::spin_until_future_complete(node, result_future);
auto wrapped = result_future.get();   // wrapped.code (ResultCode) y wrapped.result
```

- Aquí el nodo se crea con `rclcpp::Node::make_shared` sin clase propia: para un cliente que hace una sola tarea basta un nodo genérico. `make_shared` devuelve un `rclcpp::Node::SharedPtr` (un `std::shared_ptr<rclcpp::Node>`), que es lo que piden `create_client` y `spin_until_future_complete`.
- En C++ un objetivo rechazado da un `goal_handle` **nulo**; en Python, un goal handle con `accepted == False`.

**Compilar y ejecutar:**

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to m1_6_actions_cpp
source install/setup.bash
ros2 run m1_6_actions_cpp battery_charger           # terminal 1
ros2 run m1_6_actions_cpp charge_client 30          # terminal 2
ros2 run m1_6_actions_cpp charge_client 10
ros2 run m1_6_actions_cpp charge_client 90 2
```

Salida real del cliente (el mismo comportamiento que en Python):

```text
[INFO] [1797711390.765200774] [charge_client]: Enviando objetivo: 30.0 %
[INFO] [1797711390.765545528] [charge_client]: Objetivo aceptado
[INFO] [1797711391.266580255] [charge_client]: Feedback: 22.5 %
[INFO] [1797711391.767195605] [charge_client]: Feedback: 25.0 %
[INFO] [1797711392.267670648] [charge_client]: Feedback: 27.5 %
[INFO] [1797711392.768203254] [charge_client]: Feedback: 30.0 %
[INFO] [1797711392.768524358] [charge_client]: Resultado [SUCCEEDED]: 30.0 % en 2.0 s

[INFO] [1797711393.247676296] [charge_client]: Enviando objetivo: 10.0 %
[WARN] [1797711393.248080108] [charge_client]: Objetivo RECHAZADO por el servidor

[INFO] [1797711393.739976879] [charge_client]: Enviando objetivo: 90.0 %
[INFO] [1797711393.740545622] [charge_client]: Objetivo aceptado
[INFO] [1797711394.240994336] [charge_client]: Feedback: 32.5 %
[INFO] [1797711394.741487615] [charge_client]: Feedback: 35.0 %
[INFO] [1797711395.241979338] [charge_client]: Feedback: 37.5 %
[INFO] [1797711395.740992384] [charge_client]: Cancelando tras 2.0 s...
[INFO] [1797711395.742555927] [charge_client]: Resultado [CANCELED]: 37.5 % en 2.0 s
```

En esta ejecución la cancelación llegó durante el `sleep`, así que la carga se quedó en 37,5 % sin un feedback más. Como en Python, el porcentaje final de una cancelación puede variar en un paso.

Los dos servidores y los dos clientes son **intercambiables**: puedes usar el cliente de Python con el servidor de C++. Lo que **no** debes hacer es lanzar los dos servidores a la vez (ver [errores frecuentes](#5-errores-frecuentes)).

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`rclpy.action`) | C++ (`rclcpp_action`) |
|---|---|---|
| Dependencia extra | Ninguna (incluido en `rclpy`) | Paquete `rclcpp_action` |
| Crear el servidor | `ActionServer(node, Tipo, nombre, execute_callback=..., goal_callback=..., cancel_callback=...)` | `rclcpp_action::create_server<Tipo>(node, nombre, handle_goal, handle_cancel, handle_accepted)` |
| ¿Quién ejecuta la tarea? | `execute_callback`, en un hilo del executor | Tu propio `std::thread`, lanzado en `handle_accepted` |
| Executor del servidor | `MultiThreadedExecutor` + `ReentrantCallbackGroup` | `rclcpp::spin` (un hilo) |
| ¿Se ha pedido cancelar? | `goal_handle.is_cancel_requested` | `goal_handle->is_canceling()` |
| Terminar | `goal_handle.succeed()` y `return result` | `goal_handle->succeed(result)` |
| Cancelación por defecto | **Rechazada** si no pasas `cancel_callback` | Obligatorio pasar `handle_cancel` |
| Enviar un objetivo | `send_goal_async(goal, feedback_callback=...)` | `async_send_goal(goal, options)` |
| Objetivo rechazado | `goal_handle.accepted == False` | `goal_handle == nullptr` |
| Pedir el resultado | `goal_handle.get_result_async()` | `client->async_get_result(goal_handle)` |
| Cancelar | `goal_handle.cancel_goal_async()` | `client->async_cancel_goal(goal_handle)` |
| Estado final | `wrapped.status` (`GoalStatus.STATUS_*`) | `wrapped.code` (`rclcpp_action::ResultCode`) |

## 4. Inspección y depuración

Con `battery_charger` en marcha:

```bash
ros2 action list -t
ros2 action info /charge_battery
ros2 action type /charge_battery
ros2 interface show curso_interfaces/action/ChargeBattery
```

```text
$ ros2 action list -t
/charge_battery [curso_interfaces/action/ChargeBattery]
$ ros2 action info /charge_battery
Action: /charge_battery
Action clients: 0
Action servers: 1
    /battery_charger
```

**Enviar un objetivo desde la terminal** con feedback (`--feedback`). Antes, reinicia `battery_charger` para que vuelva a estar al 20 % (si no, rechazará objetivos menores que la carga actual):

```bash
ros2 action send_goal --feedback /charge_battery curso_interfaces/action/ChargeBattery "{target_percentage: 25.0}"
```

```text
Waiting for an action server to become available...
Sending goal:
     target_percentage: 25.0

Goal accepted with ID: bf9a9047051149b08730391dbb522e28

Feedback:
    current_percentage: 22.5

Feedback:
    current_percentage: 25.0

Result:
    final_percentage: 25.0
elapsed_seconds: 1.0046604871749878

Goal finished with status: SUCCEEDED
```

**Ver los canales ocultos** de la [sección 2.2](#22-cómo-funciona-por-dentro):

```bash
ros2 topic list --include-hidden-topics | grep charge_battery
ros2 service list --include-hidden-services | grep charge_battery
```

```text
/charge_battery/_action/feedback
/charge_battery/_action/status
/charge_battery/_action/cancel_goal
/charge_battery/_action/get_result
/charge_battery/_action/send_goal
```

Puedes seguir el progreso de cualquier objetivo, lo envíe quien lo envíe, con `ros2 topic echo /charge_battery/_action/feedback`. También el estado de todos los objetivos, con `ros2 topic echo /charge_battery/_action/status`.

**Cancelar desde la terminal.** En Rolling **no existe** `ros2 action cancel`. Hay dos formas:

1. Pulsar **Ctrl+C** en la terminal donde corre `ros2 action send_goal`: la herramienta pide la cancelación del objetivo antes de salir.
2. Llamar directamente al servicio oculto `cancel_goal`. Una petición vacía (UUID a cero y tiempo cero) cancela **todos** los objetivos del servidor:

```bash
ros2 service call /charge_battery/_action/cancel_goal action_msgs/srv/CancelGoal "{}"
```

(La sangría irregular de `elapsed_seconds` es la que produce la herramienta: se ve así).

Si el objetivo no es válido, la CLI responde `Goal was rejected.`.

**Ver el grafo**: abre `ros2 run rqt_graph rqt_graph` mientras el cliente espera el resultado y elige *Nodes/Topics (all)*. Con la casilla *Actions* (sección *Group*) marcada, los topics de la acción se resumen en un único nodo virtual; desmárcala para ver `_action/feedback` y `_action/status` por separado.

![rqt_graph con charge_client y battery_charger unidos por la acción /charge_battery](assets/1_6_rqt_graph_action.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| Python: la cancelación siempre se rechaza (el objetivo sigue hasta SUCCEEDED; `cancel_goal` devuelve `return_code` 1, *rejected*) | No se pasó `cancel_callback` al `ActionServer`: el callback por defecto rechaza todo | Pasa un `cancel_callback` que devuelva `CancelResponse.ACCEPT` |
| Python: el servidor acepta la cancelación pero sigue hasta el final y termina en SUCCEEDED | `rclpy.spin(node)` (un hilo) o callback group por defecto (excluyente): la cancelación no se procesa hasta que acaba `execute_callback` | `MultiThreadedExecutor` + `ReentrantCallbackGroup` |
| C++: el servidor no responde a nada mientras ejecuta un objetivo | `execute` llamado directamente en `handle_accepted` | Lanza `execute` en un `std::thread` y haz `detach()` |
| El objetivo nunca se cancela aunque la cancelación fue aceptada | `execute` no comprueba `is_cancel_requested` / `is_canceling()` | Comprueba la cancelación en cada iteración y llama a `canceled()` |
| Aviso `publish_feedback() called on a goal handle not in executing state` | Se publica feedback después de que el objetivo pasara a *canceling* | Comprueba la cancelación justo antes de publicar |
| C++: `unknown goal response, ignoring...` y resultado `UNKNOWN`; o `Ignoring unexpected goal response. There may be more than one action server` | Hay **dos servidores** con el mismo nombre (por ejemplo, el de Python y el de C++ a la vez) | `ros2 action info <acción>` debe mostrar un solo servidor; cierra el otro |
| `ros2 action send_goal` se queda en `Waiting for an action server to become available...` | Servidor no lanzado, nombre o tipo distinto | `ros2 action list -t` |
| `Goal was rejected.` en la CLI | El `goal_callback` del servidor lo rechazó (fuera de rango, ocupado) | Mira el log del servidor; ajusta el objetivo |
| `ros2 action cancel`: comando desconocido | No existe en ROS 2 | Ctrl+C en `send_goal` o llamada a `_action/cancel_goal` |
| Python: `AttributeError: 'RcutilsLogger' object has no attribute 'warn'` | `warn()` ya no existe en rclpy de Rolling | Usa `get_logger().warning(...)` |
| Python: falta `GoalStatus` al compilar o ejecutar | El cliente usa `action_msgs.msg.GoalStatus` pero `package.xml` no lo declara | `<depend>action_msgs</depend>` |

## 6. Ejercicios

Las soluciones están en [soluciones/1_6_acciones.md](soluciones/1_6_acciones.md).

**Ejercicio 1: cuenta atrás con feedback.** Define la acción `Countdown` (objetivo: `int32 start_from`, `float32 period`; resultado: `bool completed`, `int32 last_value`; feedback: `int32 current_value`). Escribe en Python y en C++ un servidor `countdown_server` que ofrezca `/countdown` y cuente desde `start_from` hasta 0, publicando cada número como feedback y esperando `period` segundos entre números. Debe rechazar `start_from <= 0` y admitir cancelación. Escribe también un cliente `countdown_client <inicio> <periodo>`.

<details><summary>Pista</summary>

Pon la interfaz en un paquete de interfaces propio (la solución usa `soluciones_interfaces`), no en `curso_interfaces`. Parte del código de `battery_charger`: es el mismo esquema con otro bucle. Si `period` llega a 0, usa un valor por defecto.

</details>

[Ver solución](soluciones/1_6_acciones.md#ejercicio-1)

**Ejercicio 2: cancelar `rotate_absolute` de turtlesim.** Lanza `turtlesim_node` y, solo desde la terminal, envía un objetivo a la acción `/turtle1/rotate_absolute` y cancélalo antes de que termine. Hazlo de dos formas distintas. ¿Qué devuelve el resultado al cancelar?

<details><summary>Pista</summary>

Mira el tipo con `ros2 action list -t` y `ros2 interface show`. En Rolling está en el paquete `turtlesim_msgs`. La tortuga gira despacio: un ángulo grande (por ejemplo, 3 rad) te da tiempo. Relee la [sección 4](#4-inspección-y-depuración).

</details>

[Ver solución](soluciones/1_6_acciones.md#ejercicio-2)

**Ejercicio 3 (reto): acción `GoTo(x, y)` para turtlesim.** Escribe en Python y en C++ un servidor `goto_server` que ofrezca `/goto` (`curso_interfaces/action/GoTo`) y lleve a `turtle1` al punto `(x, y)`. Para ello se suscribe a `/turtle1/pose`, publica en `/turtle1/cmd_vel` con un controlador proporcional, envía como feedback la distancia restante y termina con éxito al llegar a menos de 0,1. Debe rechazar puntos fuera de la ventana de turtlesim y admitir cancelación (parando la tortuga). Como reto abierto, ¿cómo harías que el giro y el avance fueran más suaves?

<details><summary>Pista</summary>

Distancia: `hypot(dx, dy)`. Ángulo deseado: `atan2(dy, dx)`. Error angular normalizado a `[-π, π]`. Velocidad lineal proporcional a la distancia y angular proporcional al error angular, con límites. Avanza solo si el error angular es pequeño. En Python, la suscripción a la pose debe poder ejecutarse mientras `execute_callback` está en marcha: necesitas varios hilos y un callback group reentrante.

</details>

[Ver solución](soluciones/1_6_acciones.md#ejercicio-3)

![turtlesim con la tortuga yendo a (2, 8) mediante la acción /goto](assets/1_6_turtlesim_goto.png)

## 7. Resumen

- Una **acción** sirve para tareas largas: **objetivo → feedback → resultado**, con **cancelación** opcional.
- Se construye con tres servicios (`send_goal`, `get_result`, `cancel_goal`) y dos topics (`feedback`, `status`) ocultos bajo `<acción>/_action/`.
- El servidor tiene callbacks de **goal** (aceptar/rechazar), **cancel** (aceptar/rechazar), **accepted** y **execute** (el trabajo, terminado con `succeed`, `canceled` o `abort`).
- La ejecución larga no debe bloquear el nodo: en Python, `MultiThreadedExecutor` + `ReentrantCallbackGroup`; en C++, un `std::thread` lanzado desde `handle_accepted`.
- La cancelación es cooperativa: el bucle de `execute` debe comprobarla y parar ordenadamente.
- El cliente usa futures: goal handle (¿aceptado?), resultado y cancelación.
- `ros2 action list/info/type/send_goal --feedback` permite probar acciones sin código. Para cancelar, Ctrl+C en `send_goal` o el servicio `_action/cancel_goal`.
- Un solo servidor por nombre de acción.

## 8. Para saber más

- [Acciones (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Actions.html)
- [Entender las acciones con la CLI (turtlesim)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Understanding-ROS2-Actions/Understanding-ROS2-Actions.html)
- [Servidor y cliente de acciones en Python](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html)
- [Servidor y cliente de acciones en C++](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html)
- [Artículo de diseño de las acciones](https://design.ros2.org/articles/actions.html)
- [Executors](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html)
- [Callback groups](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html)
- [`rclcpp_action` en el índice de paquetes](https://index.ros.org/p/rclcpp_action/)
- [`action_msgs` en el índice de paquetes](https://index.ros.org/p/action_msgs/)

[⬅ Anterior](1_5_servicios.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_7_parametros_launch.md)
