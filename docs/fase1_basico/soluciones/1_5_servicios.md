# Soluciones · 1.5 Servicios

[⬅ Volver al módulo 1.5](../1_5_servicios.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia; las marcas de tiempo y los recuentos cambiarán en el tuyo.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Servicio de suma con `example_interfaces/srv/AddTwoInts`.**

Código:

| | Python | C++ |
|---|---|---|
| Paquete | [`m1_5_ej1_add_two_ints_py`](../../../ros2_ws/src/soluciones/m1_5_ej1_add_two_ints_py/) | [`m1_5_ej1_add_two_ints_cpp`](../../../ros2_ws/src/soluciones/m1_5_ej1_add_two_ints_cpp/) |
| Servidor | [`add_two_ints_server.py`](../../../ros2_ws/src/soluciones/m1_5_ej1_add_two_ints_py/m1_5_ej1_add_two_ints_py/add_two_ints_server.py) | [`add_two_ints_server.cpp`](../../../ros2_ws/src/soluciones/m1_5_ej1_add_two_ints_cpp/src/add_two_ints_server.cpp) |
| Cliente | [`add_two_ints_client.py`](../../../ros2_ws/src/soluciones/m1_5_ej1_add_two_ints_py/m1_5_ej1_add_two_ints_py/add_two_ints_client.py) | [`add_two_ints_client.cpp`](../../../ros2_ws/src/soluciones/m1_5_ej1_add_two_ints_cpp/src/add_two_ints_client.cpp) |

La interfaz es estándar:

```text
$ ros2 interface show example_interfaces/srv/AddTwoInts
int64 a
int64 b
---
int64 sum
```

Por eso el paquete solo necesita `<depend>example_interfaces</depend>` (y `find_package(example_interfaces REQUIRED)` + `${example_interfaces_TARGETS}` en C++). No hace falta crear un `.srv`.

Claves de la solución:

- El servidor solo hace `response.sum = request.a + request.b` (y, en Python, `return response`).
- El cliente valida los argumentos antes de llamar a `rclpy.init` / `rclcpp::init`. Si no son enteros, muestra el uso y termina.
- La llamada es asíncrona y se espera con `spin_until_future_complete`, como en `waypoint_client`.

Compilar y probar mezclando lenguajes (servidor Python, cliente C++):

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-select m1_5_ej1_add_two_ints_py m1_5_ej1_add_two_ints_cpp
source install/setup.bash
ros2 run m1_5_ej1_add_two_ints_py add_two_ints_server     # terminal 1
ros2 run m1_5_ej1_add_two_ints_cpp add_two_ints_client 3 4  # terminal 2
ros2 run m1_5_ej1_add_two_ints_py add_two_ints_client 3 x
```

```text
[INFO] [1797711567.848822116] [add_two_ints_client]: Resultado: 3 + 4 = 7
Los dos argumentos deben ser números enteros
```

En el servidor:

```text
[INFO] [1797711566.045439501] [add_two_ints_server]: Servicio /add_two_ints listo.
[INFO] [1797711567.848612357] [add_two_ints_server]: 3 + 4 = 7
```

También se puede probar sin cliente:

```bash
ros2 service call /add_two_ints example_interfaces/srv/AddTwoInts "{a: 3, b: 4}"
```

## Ejercicio 2

**Servicios de turtlesim desde la terminal.**

```bash
ros2 run turtlesim turtlesim_node      # terminal 1
ros2 service list -t                   # terminal 2
```

Servicios propios de turtlesim (además de los de parámetros de `/turtlesim/...`):

```text
/clear [std_srvs/srv/Empty]
/kill [turtlesim_msgs/srv/Kill]
/reset [std_srvs/srv/Empty]
/spawn [turtlesim_msgs/srv/Spawn]
/turtle1/set_pen [turtlesim_msgs/srv/SetPen]
/turtle1/teleport_absolute [turtlesim_msgs/srv/TeleportAbsolute]
/turtle1/teleport_relative [turtlesim_msgs/srv/TeleportRelative]
```

> **Nota (Rolling):** los tipos de turtlesim están en el paquete **`turtlesim_msgs`**, no en `turtlesim` como en distribuciones anteriores. Si copias `turtlesim/srv/Spawn` de un tutorial antiguo, `ros2 service call` responde que el tipo no es válido.

Campos de la petición y la respuesta de `/spawn`:

```bash
ros2 interface show turtlesim_msgs/srv/Spawn
```

```text
float32 x
float32 y
float32 theta
string name # Optional.  A unique name will be created and returned if this is empty
---
string name
```

Crear `turtle2` en (2, 2):

```bash
ros2 service call /spawn turtlesim_msgs/srv/Spawn "{x: 2.0, y: 2.0, theta: 0.0, name: 'turtle2'}"
```

```text
requester: making request: turtlesim_msgs.srv.Spawn_Request(x=2.0, y=2.0, theta=0.0, name='turtle2')

response:
turtlesim_msgs.srv.Spawn_Response(name='turtle2')
```

`/spawn` devuelve el **nombre** de la tortuga creada (útil si lo dejas vacío y turtlesim elige uno). Si repites la llamada con el mismo nombre, turtlesim no crea nada, responde `Spawn_Response(name='')` y escribe en su log `[ERROR] ... A turtle named [turtle2] already exists`.

Borrar el rastro: `/clear` es de tipo `std_srvs/srv/Empty`, sin campos en la petición ni en la respuesta:

```bash
ros2 service call /clear std_srvs/srv/Empty
```

```text
requester: making request: std_srvs.srv.Empty_Request()

response:
std_srvs.srv.Empty_Response()
```

En el log de turtlesim:

```text
[INFO] [1797711627.652215665] [turtlesim]: Spawning turtle [turtle2] at x=[2,000000], y=[2,000000], theta=[0,000000]
[INFO] [1797711628.222979021] [turtlesim]: Clearing turtlesim.
```

(Las comas decimales de `x=[2,000000]` dependen de la configuración regional del sistema).

![turtlesim con turtle1 y turtle2 tras llamar a /spawn](../assets/1_5_turtlesim_spawn.png)

## Ejercicio 3

**El bloqueo dentro de un callback.**

Código:

| | Python | C++ |
|---|---|---|
| Paquete | [`m1_5_ej3_deadlock_py`](../../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_py/) | [`m1_5_ej3_deadlock_cpp`](../../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_cpp/) |
| Servidor `/get_status` | [`status_server.py`](../../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_py/m1_5_ej3_deadlock_py/status_server.py) | [`status_server.cpp`](../../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_cpp/src/status_server.cpp) |
| Cliente que se bloquea | [`blocking_client.py`](../../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_py/m1_5_ej3_deadlock_py/blocking_client.py) | [`blocking_client.cpp`](../../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_cpp/src/blocking_client.cpp) |
| Cliente correcto | [`nonblocking_client.py`](../../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_py/m1_5_ej3_deadlock_py/nonblocking_client.py) | [`nonblocking_client.cpp`](../../../ros2_ws/src/soluciones/m1_5_ej3_deadlock_cpp/src/nonblocking_client.cpp) |

`status_server` ofrece `/get_status` (`std_srvs/srv/Trigger`) y responde `success: true` con el mensaje `todo en orden (respuesta N)`, donde N cuenta las peticiones atendidas.

### La versión que se bloquea

```python
def timer_callback(self) -> None:
    ...
    self.get_logger().info('Llamando a /get_status de forma síncrona...')
    response = self.client_.call(Trigger.Request())     # se queda aquí para siempre
    if response is not None:
        self.get_logger().info(f'Respuesta: {response.message}')
```

```cpp
void timer_callback()
{
  ...
  RCLCPP_INFO(this->get_logger(), "Llamando a /get_status de forma síncrona...");
  auto future = client_->async_send_request(std::make_shared<Trigger::Request>());
  future.wait();                                         // se queda aquí para siempre
  RCLCPP_INFO(this->get_logger(), "Respuesta: %s", future.get()->message.c_str());
}
```

```bash
ros2 run m1_5_ej3_deadlock_py status_server       # terminal 1
ros2 run m1_5_ej3_deadlock_py blocking_client     # terminal 2
```

```text
[INFO] [1797711586.396775846] [blocking_client]: Llamando a /get_status de forma síncrona...
```

Y nada más. El timer debería disparar cada segundo, pero no vuelve a escribir.

**Por qué ocurre.** El nodo usa el executor de un solo hilo de `rclpy.spin` / `rclcpp::spin`. Ese hilo entra en `timer_callback` y se queda esperando la respuesta. El servidor **sí** responde: la respuesta llega al proceso del cliente, pero la tiene que entregar el executor, y el único hilo del executor está atrapado en el callback, esperándola. Ninguno de los dos puede avanzar: es un **interbloqueo** (*deadlock*). No hay error ni aviso; el nodo, simplemente, deja de hacer cosas.

Prueba de que el servidor respondió: si después lanzas `nonblocking_client`, su primera respuesta es la número 2 (la 1 se la llevó el cliente bloqueado, que nunca la leyó).

**Ctrl+C en el cliente bloqueado:** en el equipo de referencia, el proceso **no termina** con Ctrl+C (SIGINT), ni en Python ni en C++. La biblioteca de ROS recibe la señal (en C++ se ve `signal_handler(signum=2)`) e inicia el apagado, pero el hilo sigue esperando dentro de `call()` / `future.wait()` una respuesta que ya nunca se entregará. Hay que matarlo desde otra terminal con `kill -9 <PID>` (el PID se obtiene con `pgrep -af blocking_client`). Es otro motivo para no esperar respuestas dentro de callbacks.

### La versión correcta

El callback del timer solo **envía** la petición y termina. La respuesta se procesa en otro callback cuando llega. Un indicador `pending_` evita acumular peticiones si el servidor tarda más de un periodo del timer.

```python
def timer_callback(self) -> None:
    ...
    if self.pending_:
        return
    self.get_logger().info('Llamando a /get_status de forma asíncrona...')
    self.pending_ = True
    future = self.client_.call_async(Trigger.Request())
    future.add_done_callback(self.response_callback)

def response_callback(self, future: Future) -> None:
    self.pending_ = False
    response = future.result()
    if response is not None:
        self.get_logger().info(f'Respuesta: {response.message}')
```

```cpp
void timer_callback()
{
  ...
  if (pending_) {
    return;
  }
  RCLCPP_INFO(this->get_logger(), "Llamando a /get_status de forma asíncrona...");
  pending_ = true;
  client_->async_send_request(
    std::make_shared<Trigger::Request>(),
    [this](rclcpp::Client<Trigger>::SharedFuture future) {
      pending_ = false;
      RCLCPP_INFO(this->get_logger(), "Respuesta: %s", future.get()->message.c_str());
    });
}
```

En C++ basta con pasar el callback como segundo argumento de `async_send_request`. Dentro de ese callback el future **ya está completo**, así que `future.get()` no bloquea.

```bash
ros2 run m1_5_ej3_deadlock_py nonblocking_client
```

```text
[INFO] [1797711592.487249518] [nonblocking_client]: Llamando a /get_status de forma asíncrona...
[INFO] [1797711592.487960715] [nonblocking_client]: Respuesta: todo en orden (respuesta 2)
[INFO] [1797711593.483674955] [nonblocking_client]: Llamando a /get_status de forma asíncrona...
[INFO] [1797711593.486247034] [nonblocking_client]: Respuesta: todo en orden (respuesta 3)
[INFO] [1797711594.483531334] [nonblocking_client]: Llamando a /get_status de forma asíncrona...
[INFO] [1797711594.484595345] [nonblocking_client]: Respuesta: todo en orden (respuesta 4)
```

La versión C++ (`ros2 run m1_5_ej3_deadlock_cpp nonblocking_client`) da la misma salida.

```mermaid
sequenceDiagram
    participant E as Executor (1 hilo)
    participant T as timer_callback
    participant R as response_callback
    participant S as status_server
    E->>T: dispara el timer
    T->>S: call_async (vuelve enseguida)
    T-->>E: termina
    S-->>E: respuesta
    E->>R: entrega la respuesta
    R-->>E: termina
```

### Reto abierto: arreglarlo sin llamada asíncrona

Se puede mantener la llamada síncrona si **otro hilo** puede entregar la respuesta mientras el callback espera:

1. Ejecutar el nodo con un **`MultiThreadedExecutor`**.
2. Poner el cliente (o el timer) en un **callback group** distinto, de modo que la respuesta se pueda procesar en paralelo con el callback que espera. Por ejemplo, el timer en un `MutuallyExclusiveCallbackGroup` y el cliente en otro.

Es lo que explica la [guía oficial sobre callback groups](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html). Funciona, pero introduce hilos y es más fácil equivocarse. Para la mayoría de los casos, la versión con callback de finalización es más sencilla. Los executors se estudian a fondo en el [módulo 2.5](../../fase2_intermedio/2_5_executors.md).

## Para saber más

- [Referencias del módulo «1.5 Servicios»](../1_5_servicios.md#8-para-saber-más)
- [Servicios (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Services.html)
- [Entender los servicios con la CLI (turtlesim)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/services/Working-with-services/Understanding-ROS2-Services/Understanding-ROS2-Services.html)

[⬅ Volver al módulo 1.5](../1_5_servicios.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)
