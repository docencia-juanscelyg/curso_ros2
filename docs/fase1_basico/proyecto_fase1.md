# P1 Proyecto: tortuga patrullera

[⬅ Anterior](1_8_herramientas.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](../fase2_intermedio/README.md)

En este proyecto integras **todo lo de la fase 1** en un sistema pequeño pero completo: una tortuga de turtlesim que patrulla un polígono configurable, que se puede pausar y reanudar, que informa de su estado y que arranca con un único comando. Primero intenta construirlo tú siguiendo los hitos del [apartado 3](#3-ejemplo-guiado). La solución de referencia, en Python y en C++, está en `ros2_ws/src/soluciones/`.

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
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

- Diseñar un sistema de varios nodos y elegir, para cada interacción, entre topic, servicio, acción o parámetro, justificando la elección.
- Implementar un servidor de acciones con un bucle de control que no bloquee el resto de callbacks.
- Encadenar objetivos de una acción de forma asíncrona (feedback, resultado y cancelación) desde otro nodo.
- Configurar y arrancar el sistema completo con un launch file y un YAML, y modificarlo con argumentos y parámetros en caliente.
- Inspeccionar el sistema en marcha con la CLI de `ros2` y `rqt_graph`.

## 1. El problema

Un robot de vigilancia debe recorrer una y otra vez el perímetro de una nave. El operador quiere cambiar la forma del recorrido sin recompilar, detener el robot un momento (por ejemplo, si alguien se cruza) y reanudarlo en el mismo punto, y ver en todo momento por dónde va. Si todo esto se escribe como un único script que publica velocidades en un bucle, cada cambio obliga a tocar el código, la pausa no se puede pedir desde fuera y nadie más puede reutilizar la parte de «ir a un punto».

```mermaid
flowchart LR
    S[script monolítico<br/>bucle while + sleep] -->|velocidades| T(["/turtle1/cmd_vel"])
    S -.- X1[Polígono escrito<br/>en el código]
    S -.- X2[Sin forma de pausar<br/>desde fuera]
    S -.- X3[Nadie sabe por dónde va]
    S -.- X4[«Ir a un punto» no<br/>se puede reutilizar]
    class S rosnode
    class T topic
    class X1,X2,X3,X4 bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

Se separa el sistema en dos nodos con una sola responsabilidad cada uno (módulo [1.2](1_2_nodos_grafo.md)), y cada interacción usa la herramienta de comunicación adecuada:

| Interacción | Mecanismo | Por qué |
|---|---|---|
| Ir a un vértice | **Acción** `goto` ([`curso_interfaces/action/GoTo`](../../ros2_ws/src/curso_interfaces/action/GoTo.action)) | Tarea larga, con progreso (distancia restante) y que se debe poder cancelar (módulo [1.6](1_6_acciones.md)) |
| Pausar y reanudar | **Servicio** `~/pause` (`std_srvs/srv/SetBool`) | Orden puntual que necesita confirmación (módulo [1.5](1_5_servicios.md)) |
| Informar del estado | **Topic** `patrol_status` ([`curso_interfaces/msg/PatrolStatus`](../../ros2_ws/src/curso_interfaces/msg/PatrolStatus.msg)) | Flujo continuo que cualquiera puede escuchar (módulos [1.3](1_3_topics.md) y [1.4](1_4_interfaces.md)) |
| Forma del polígono y ganancias | **Parámetros** en un YAML | Configuración sin recompilar (módulo [1.7](1_7_parametros_launch.md)) |
| Arranque | **Launch file** | Un comando para los tres nodos (módulo [1.7](1_7_parametros_launch.md)) |
| Pose y velocidad de la tortuga | **Topics** de turtlesim | Interfaz que ya ofrece el simulador |

### 2.1 Requisitos

Tu sistema debe cumplir:

- **R1.** Un nodo `goto_server` ofrece la acción `goto`: lleva la tortuga a (x, y) con un controlador proporcional, envía la distancia restante como feedback, se puede cancelar (y entonces detiene la tortuga) y rechaza objetivos fuera del mundo (0–11) o si ya hay uno en curso.
- **R2.** Un nodo `patrol_controller` calcula los vértices de un polígono regular a partir de los parámetros `num_sides`, `radius`, `center_x` y `center_y`, y los recorre en orden enviando objetivos `goto`. El parámetro `laps` fija el número de vueltas (0 = sin fin).
- **R3.** `patrol_controller` ofrece el servicio privado `~/pause` (`SetBool`): `true` cancela el objetivo en curso y pausa; `false` reanuda **en el mismo vértice**.
- **R4.** `patrol_controller` publica `patrol_status` a 2 Hz con el estado (IDLE, MOVING, PAUSED, FINISHED), el vértice objetivo, el total de vértices, las vueltas completadas y la distancia restante.
- **R5.** Un launch file arranca turtlesim y los dos nodos, carga un YAML y acepta los argumentos `num_sides` y `laps`.
- **R6.** Mismo comportamiento y mismos nombres en Python y en C++. Se usan nombres relativos, para que el sistema funcione dentro de un namespace.

### 2.2 Arquitectura

```mermaid
flowchart LR
    Y[("patrol.yaml")] -.-> GS
    Y -.-> PC
    SIM[sim<br/>turtlesim_node] -->|publica| POSE(["/turtle1/pose"])
    POSE --> GS[goto_server]
    GS -->|publica| CMD(["/turtle1/cmd_vel"])
    CMD --> SIM
    PC[patrol_controller] ==>|objetivo / cancelación| GOTO[["/goto"]]
    GOTO ==>|feedback / resultado| PC
    GOTO --- GS
    OP[operador<br/>ros2 service call] -.->|true / false| PAUSE{{"/patrol_controller/pause"}}
    PAUSE --- PC
    PC -->|publica| ST(["/patrol_status"])
    class SIM,GS,PC rosnode
    class POSE,CMD,ST topic
    class GOTO action
    class PAUSE service
    class Y param
    class OP tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef service fill:#ef6c00,stroke:#e65100,color:#ffffff
    classDef action fill:#6a1b9a,stroke:#4a148c,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

Estados de la patrulla (constantes `STATE_*` de `PatrolStatus`):

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> MOVING: servidor goto disponible
    MOVING --> MOVING: vértice alcanzado,<br/>se envía el siguiente
    MOVING --> PAUSED: pause(true),<br/>se cancela el objetivo
    PAUSED --> MOVING: pause(false),<br/>se reenvía el mismo vértice
    MOVING --> FINISHED: laps > 0 y vueltas completadas
    FINISHED --> [*]
```

Un ciclo con pausa, mensaje a mensaje:

```mermaid
sequenceDiagram
    participant PC as patrol_controller
    participant GS as goto_server
    participant OP as operador
    PC->>GS: send_goal (vértice 0)
    GS-->>PC: objetivo aceptado
    loop cada 50 ms
        GS-->>PC: feedback (distance_remaining)
    end
    GS-->>PC: resultado SUCCEEDED
    PC->>GS: send_goal (vértice 1)
    OP->>PC: pause(true)
    PC->>GS: cancel_goal
    GS-->>PC: resultado CANCELED (tortuga detenida)
    PC-->>OP: success = true
    OP->>PC: pause(false)
    PC->>GS: send_goal (vértice 1 de nuevo)
```

## 3. Ejemplo guiado

### 3.0 Hitos de desarrollo

Si construyes el proyecto por tu cuenta, avanza por hitos y comprueba cada uno antes de seguir:

1. **Paquete y esqueleto.** Crea el paquete (`ros2 pkg create`) con las dependencias `rclpy`/`rclcpp`, `rclcpp_action`, `curso_interfaces`, `geometry_msgs`, `std_srvs` y `turtlesim_msgs`. Instálalas con `rosdep install`. → [1.1](1_1_entorno_workspace.md)
2. **`goto_server` sin acción.** Suscríbete a `turtle1/pose`, publica en `turtle1/cmd_vel` y lleva la tortuga a un punto fijo. Ajusta las ganancias. → [1.3](1_3_topics.md)
3. **`goto_server` con acción.** Convierte el punto fijo en el objetivo de `goto`, con feedback y cancelación. Pruébalo con `ros2 action send_goal --feedback`. → [1.6](1_6_acciones.md)
4. **`patrol_controller`.** Calcula el polígono, encadena objetivos, añade `~/pause` y publica `patrol_status`. → [1.4](1_4_interfaces.md), [1.5](1_5_servicios.md)
5. **Launch y YAML.** Arranca todo con un comando y prueba los argumentos. → [1.7](1_7_parametros_launch.md)
6. **Inspección.** Verifica el grafo, graba un bag y comprueba los requisitos R1-R6. → [1.8](1_8_herramientas.md)

> **Pista técnica clave.** El bucle de control del servidor dura varios segundos. Si se ejecuta en el mismo hilo que la suscripción a la pose, la pose deja de actualizarse y la tortuga gira sin control. En Python se resuelve con `MultiThreadedExecutor` + `ReentrantCallbackGroup`; en C++, ejecutando el objetivo en un `std::thread` (el patrón de los ejemplos oficiales). Los executors se estudian a fondo en el módulo [2.5](../fase2_intermedio/2_5_executors.md).

### 3.1 Python

Solución de referencia: [`ros2_ws/src/soluciones/p1_turtle_patrol_py`](../../ros2_ws/src/soluciones/p1_turtle_patrol_py/).

```text
p1_turtle_patrol_py/
├── package.xml
├── setup.py                       ← entry_points + instalación de launch/ y config/
├── setup.cfg
├── config/patrol.yaml             ← parámetros de los dos nodos
├── launch/
│   ├── patrol.launch.py           ← turtlesim + goto_server + patrol_controller
│   └── two_patrols.launch.py      ← reto: dos patrullas en namespaces
├── p1_turtle_patrol_py/
│   ├── goto_server.py
│   └── patrol_controller.py
├── resource/  └── test/
```

**`goto_server.py`**: el bucle de control corre dentro del `execute_callback`, que comparte un grupo reentrante con la suscripción:

```python
group = ReentrantCallbackGroup()
self.create_subscription(Pose, 'turtle1/pose', self._pose_callback, 10,
                         callback_group=group)
self._action_server = ActionServer(
    self, GoTo, 'goto',
    execute_callback=self._execute_callback,
    goal_callback=self._goal_callback,
    cancel_callback=self._cancel_callback,
    callback_group=group)
...
while rclpy.ok():
    if goal_handle.is_cancel_requested:      # ¿cancelado? → parar
        self._stop()
        goal_handle.canceled()
        ...
    distance = math.hypot(dx, dy)
    heading_error = normalize_angle(math.atan2(dy, dx) - pose.theta)
    cmd.angular.z = k_ang * heading_error
    if abs(heading_error) < 0.5:             # primero orientarse, luego avanzar
        cmd.linear.x = min(k_lin * distance, v_max)
    goal_handle.publish_feedback(feedback)
    time.sleep(period)
```

```python
executor = MultiThreadedExecutor()           # en main(): varios hilos
executor.add_node(node)
executor.spin()
```

**`patrol_controller.py`**: todo es asíncrono, así que basta el executor de un hilo:

```python
future = self.client_.send_goal_async(goal, feedback_callback=self._feedback_callback)
future.add_done_callback(self._goal_response_callback)      # ¿aceptado?
...
goal_handle.get_result_async().add_done_callback(self._result_callback)
...
if response.status == GoalStatus.STATUS_CANCELED:
    return                                   # pausa: nos quedamos en el mismo vértice
```

El servicio de pausa usa un **nombre privado**, `~/pause`, que se expande a `/patrol_controller/pause`. En lugar de bloquear el constructor con `wait_for_server()`, un timer comprueba periódicamente `server_is_ready()`.

**`patrol.launch.py`**: el YAML se carga primero y los argumentos de launch después, porque gana el último valor:

```python
Node(package='p1_turtle_patrol_py', executable='patrol_controller',
     name='patrol_controller', output='screen',
     parameters=[params_file,
                 {'num_sides': ParameterValue(num_sides, value_type=int),
                  'laps': ParameterValue(laps, value_type=int)}]),
```

Compilar y ejecutar:

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to p1_turtle_patrol_py
source install/setup.bash
ros2 launch p1_turtle_patrol_py patrol.launch.py num_sides:=4
```

Salida esperada (extracto; en otra terminal se pausó con `ros2 service call /patrol_controller/pause std_srvs/srv/SetBool "{data: true}"` y se reanudó con `data: false`):

```text
[patrol_controller]: Polígono de 4 vértices: (8.54, 5.54), (5.54, 8.54), (2.54, 5.54), (5.54, 2.54)
[goto_server]: Servidor de la acción goto listo.
[patrol_controller]: Vértice 0 -> (8.54, 5.54)
[goto_server]: Yendo a (8.54, 5.54)
[goto_server]: Objetivo alcanzado (error 0.095).
[patrol_controller]: Vértice 1 -> (5.54, 8.54)
...
[patrol_controller]: Vuelta 1 completada.
[patrol_controller]: Vértice 0 -> (8.54, 5.54)
[goto_server]: Yendo a (8.54, 5.54)
[patrol_controller]: Patrulla en pausa en el vértice 0.
[goto_server]: Cancelación solicitada.
[goto_server]: Objetivo cancelado.
[patrol_controller]: Vértice 0 -> (8.54, 5.54)
[patrol_controller]: Patrulla reanudada.
[goto_server]: Yendo a (8.54, 5.54)
[goto_server]: Objetivo alcanzado (error 0.095).
```

![turtlesim con la tortuga recorriendo un cuadrado](assets/p1_turtlesim_patrol.png)

### 3.2 C++

Solución de referencia: [`ros2_ws/src/soluciones/p1_turtle_patrol_cpp`](../../ros2_ws/src/soluciones/p1_turtle_patrol_cpp/). Tiene los mismos nodos, la misma acción, el mismo servicio, el mismo topic, los mismos parámetros, el mismo YAML y el mismo launch (con `package='p1_turtle_patrol_cpp'`).

```text
p1_turtle_patrol_cpp/
├── package.xml
├── CMakeLists.txt                ← dos ejecutables + install(DIRECTORY launch config)
├── config/patrol.yaml
├── launch/patrol.launch.py
└── src/
    ├── goto_server.cpp
    └── patrol_controller.cpp
```

**`goto_server.cpp`**: `handle_accepted` debe volver enseguida, así que el bucle se lanza en un hilo propio:

```cpp
action_server_ = rclcpp_action::create_server<GoTo>(
  this, "goto",
  [this](const rclcpp_action::GoalUUID & uuid, std::shared_ptr<const GoTo::Goal> goal) {
    return this->handle_goal(uuid, goal);
  },
  [this](const std::shared_ptr<GoalHandle> goal_handle) {
    return this->handle_cancel(goal_handle);
  },
  [this](const std::shared_ptr<GoalHandle> goal_handle) {
    this->handle_accepted(goal_handle);
  });
...
void handle_accepted(const std::shared_ptr<GoalHandle> goal_handle)
{
  std::thread{[this, goal_handle]() {this->execute(goal_handle);}}.detach();
}
```

La pose se comparte entre el hilo del executor y el de la acción con un `std::mutex`, y el indicador «ocupado» es un `std::atomic<bool>`. Con `busy_.exchange(true)`, comprobarlo y marcarlo es una sola operación indivisible.

**`patrol_controller.cpp`**: los tres callbacks del cliente van en `SendGoalOptions`:

```cpp
rclcpp_action::Client<GoTo>::SendGoalOptions options;
options.goal_response_callback = [this](const GoalHandle::SharedPtr & goal_handle) {...};
options.feedback_callback =
  [this](GoalHandle::SharedPtr, const std::shared_ptr<const GoTo::Feedback> feedback) {
    distance_ = feedback->distance_remaining;
  };
options.result_callback = [this](const GoalHandle::WrappedResult & result) {
    this->result_callback(result);
  };
client_->async_send_goal(goal, options);
```

**`CMakeLists.txt`**: además de los ejecutables, instala `launch/` y `config/`:

```cmake
target_link_libraries(goto_server
  ${curso_interfaces_TARGETS} ${geometry_msgs_TARGETS} ${turtlesim_msgs_TARGETS}
  rclcpp::rclcpp rclcpp_action::rclcpp_action)
install(DIRECTORY launch config DESTINATION share/${PROJECT_NAME})
```

Compilar y ejecutar (aquí con un triángulo y una sola vuelta):

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to p1_turtle_patrol_cpp
source install/setup.bash
ros2 launch p1_turtle_patrol_cpp patrol.launch.py num_sides:=3 laps:=1
```

Salida esperada (con una pausa en el vértice 1):

```text
[goto_server]: Servidor de la acción goto listo.
[patrol_controller]: Polígono de 3 vértices: (8.54, 5.54), (4.04, 8.14), (4.04, 2.95)
[patrol_controller]: Vértice 0 -> (8.54, 5.54)
[goto_server]: Yendo a (8.54, 5.54)
[goto_server]: Objetivo alcanzado (error 0.099).
[patrol_controller]: Vértice 1 -> (4.04, 8.14)
[goto_server]: Yendo a (4.04, 8.14)
[patrol_controller]: Patrulla en pausa en el vértice 1.
[goto_server]: Cancelación solicitada.
[goto_server]: Objetivo cancelado.
[patrol_controller]: Vértice 1 -> (4.04, 8.14)
[patrol_controller]: Patrulla reanudada.
[goto_server]: Yendo a (4.04, 8.14)
[goto_server]: Objetivo alcanzado (error 0.095).
[patrol_controller]: Vértice 2 -> (4.04, 2.95)
[goto_server]: Yendo a (4.04, 2.95)
[goto_server]: Objetivo alcanzado (error 0.096).
[patrol_controller]: Vuelta 1 completada.
[patrol_controller]: Patrulla terminada.
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Bucle de la acción sin bloquear | `MultiThreadedExecutor` + `ReentrantCallbackGroup`; el bucle corre en el `execute_callback` | Executor de un hilo; el bucle corre en un `std::thread` lanzado desde `handle_accepted` |
| Datos compartidos | `threading.Lock` | `std::mutex` + `std::atomic<bool>` |
| Aceptar objetivo | `GoalResponse.ACCEPT` | `GoalResponse::ACCEPT_AND_EXECUTE` |
| Terminar objetivo | `goal_handle.succeed()` + `return result` | `goal_handle->succeed(result)` |
| Enviar objetivo | `send_goal_async(goal, feedback_callback=...)` + `add_done_callback` | `async_send_goal(goal, options)` con `SendGoalOptions` |
| Estado del resultado | `response.status == GoalStatus.STATUS_CANCELED` | `result.code == rclcpp_action::ResultCode::CANCELED` |
| Cancelar | `goal_handle.cancel_goal_async()` | `client_->async_cancel_goal(goal_handle_)` |
| Leer un parámetro | `self.get_parameter('x').value` | `this->get_parameter("x").as_double()` |
| Instalar launch/YAML | `data_files` en `setup.py` | `install(DIRECTORY ...)` en `CMakeLists.txt` |

## 4. Inspección y depuración

Con el sistema en marcha (`ros2 launch p1_turtle_patrol_py patrol.launch.py`):

```bash
ros2 node list                       # /goto_server  /patrol_controller  /sim
ros2 action info /goto
ros2 topic echo /patrol_status
ros2 service call /patrol_controller/pause std_srvs/srv/SetBool "{data: true}"
```

```text
Action: /goto
Type: curso_interfaces/action/GoTo
Action clients: 1
    /patrol_controller
Action servers: 1
    /goto_server
```

```text
stamp:
  sec: 1797710228
  nanosec: 291272499
state: 1
current_waypoint: 0
total_waypoints: 4
laps_completed: 1
distance_to_waypoint: 1.8548566102981567
```

Una acción se implementa con servicios y topics «ocultos» (empiezan por `_`), que solo aparecen si los pides:

```bash
ros2 topic list --include-hidden-topics | grep goto
ros2 service list --include-hidden-services | grep goto/_action
```

```text
/goto/_action/feedback
/goto/_action/status
/goto/_action/cancel_goal
/goto/_action/get_result
/goto/_action/send_goal
```

![rqt_graph del proyecto P1](assets/p1_rqt_graph.png)

En la captura, rqt_graph agrupa los topics ocultos de la acción en la caja `/goto/_action`: a diferencia de `ros2 topic list`, los muestra sin pedirlo. La casilla «Hide: Debug» solo oculta `/rosout` y los nodos de las propias herramientas.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| La tortuga gira sin parar al recibir un objetivo (Python) | El bucle del `execute_callback` bloquea el executor de un hilo y la pose no se actualiza | `MultiThreadedExecutor` + `ReentrantCallbackGroup` para la suscripción y la acción |
| La tortuga no se detiene al pausar (C++) | `execute()` se llamó dentro de `handle_accepted`, en el hilo del executor, y la cancelación no llega | Ejecutar el objetivo en un `std::thread` |
| `patrol_controller` se queda en «Esperando al servidor...» | `goto_server` no está en marcha o está en otro namespace | `ros2 action list`; revisa los namespaces y los remapeos |
| `file 'patrol.launch.py' was not found` | Faltan `data_files` (Python) o `install(DIRECTORY ...)` (C++) | Añádelos y recompila |
| `num_sides:=3` no tiene efecto | El diccionario de argumentos va antes que el YAML en `parameters=[...]` | Pon el YAML primero: gana el último |
| `Parameter ... has invalid type: expected [integer] got [string]` | Un argumento de launch es texto | `ParameterValue(LaunchConfiguration('num_sides'), value_type=int)` |
| Tras reanudar, la tortuga salta al vértice siguiente | Se avanzó el índice al recibir un resultado `CANCELED` | Comprueba el estado del resultado antes de avanzar |
| Dos patrullas se pisan el servicio de pausa | Nombre absoluto (`/pause`) en lugar de privado (`~/pause`) o sin namespaces | Usa `~/pause` y un namespace por patrulla |

## 6. Ejercicios

Las soluciones están en [soluciones/proyecto_fase1.md](soluciones/proyecto_fase1.md).

**Ejercicio 1: otras formas.** Sin editar archivos, haz que la tortuga recorra un triángulo dos veces y se detenga. Después, un hexágono sin fin.

<details><summary>Pista</summary>

El launch declara los argumentos `num_sides` y `laps`. Consulta los argumentos disponibles con `ros2 launch p1_turtle_patrol_py patrol.launch.py --show-args`.

</details>

[Ver solución](soluciones/proyecto_fase1.md#ejercicio-1)

**Ejercicio 2: anatomía de una pausa.** Con la patrulla en marcha, escucha el topic oculto de estado de la acción y pausa y reanuda la patrulla. ¿Qué estados de objetivo aparecen y en qué orden?

<details><summary>Pista</summary>

`ros2 topic echo /goto/_action/status`. Los códigos de estado están en `action_msgs/msg/GoalStatus` (`ros2 interface show action_msgs/msg/GoalStatus`).

</details>

[Ver solución](soluciones/proyecto_fase1.md#ejercicio-2)

**Ejercicio 3: ajuste en caliente.** Con la patrulla en marcha, haz que la tortuga vaya más rápido **sin reiniciar nada**. ¿Por qué el cambio no afecta al tramo en curso, sino al siguiente?

<details><summary>Pista</summary>

`ros2 param list /goto_server`. Mira en qué momento lee el servidor los parámetros.

</details>

[Ver solución](soluciones/proyecto_fase1.md#ejercicio-3)

**Ejercicio 4 (reto abierto): dos patrullas.** Haz que dos tortugas patrullen a la vez, cada una su polígono, con servicios de pausa independientes. Después, piensa cómo lo ampliarías a N tortugas.

<details><summary>Pista</summary>

turtlesim crea tortugas nuevas con el servicio `/spawn`. Cada patrulla puede ir en su propio namespace (`PushROSNamespace`), y los nodos usan los nombres relativos `turtle1/pose` y `turtle1/cmd_vel`, que puedes remapear.

</details>

[Ver solución](soluciones/proyecto_fase1.md#ejercicio-4)

## 7. Resumen

- Un sistema ROS 2 bien diseñado reparte responsabilidades entre nodos y elige el mecanismo de cada interacción: topic para flujos, servicio para órdenes puntuales, acción para tareas largas y cancelables, y parámetro para configuración.
- Un servidor de acciones con un bucle largo no debe bloquear el executor: usa varios hilos (Python) o un hilo por objetivo (C++).
- El cliente encadena objetivos con callbacks asíncronos y distingue los resultados `SUCCEEDED` y `CANCELED`.
- Los nombres relativos y privados (`turtle1/pose`, `~/pause`) permiten reutilizar los nodos en namespaces sin tocar el código.
- Un launch file con YAML y argumentos arranca y configura todo el sistema con un comando.
- La CLI (`ros2 action info`, `ros2 topic echo`, `ros2 param set`) basta para comprobar cada requisito con el sistema en marcha.

## 8. Para saber más

- [Escribir un servidor y un cliente de acciones (Python)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html)
- [Escribir un servidor y un cliente de acciones (C++)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html)
- [Usar callback groups](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html)
- [Executors](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html)
- [Crear launch files](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html)
- [Introducción a turtlesim](https://docs.ros.org/en/rolling/Get-Started/Introducing-Turtlesim/Introducing-Turtlesim.html)
- [Artículo de diseño: acciones](https://design.ros2.org/articles/actions.html)

[⬅ Anterior](1_8_herramientas.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](../fase2_intermedio/README.md)
