# 1.5 Servicios

[⬅ Anterior](1_4_interfaces.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_6_acciones.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Cómo funciona por dentro](#21-cómo-funciona-por-dentro)
  - [2.2 Llamada síncrona frente a asíncrona](#22-llamada-síncrona-frente-a-asíncrona)
  - [2.3 Cuándo usar un servicio y cuándo no](#23-cuándo-usar-un-servicio-y-cuándo-no)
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

- Explicar el modelo petición/respuesta de un [servicio](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Services.html) y en qué se diferencia de un topic.
- Escribir un servidor y un cliente de servicio en Python y en C++ con una interfaz propia (`.srv`).
- Llamar a un servicio de forma **asíncrona** (future + `spin_until_future_complete` o callback de finalización) y explicar por qué una llamada síncrona dentro de un callback bloquea el nodo.
- Inspeccionar y llamar a servicios desde la terminal con `ros2 service`.
- Decidir cuándo conviene un servicio, un topic o una acción.

## 1. El problema

El módulo de navegación de un robot de reparto necesita saber dónde está «la cocina» antes de planificar la ruta. Con lo que sabes hasta ahora tendría que publicar la pregunta en un topic y suscribirse a otro para esperar la respuesta. Pero un topic no garantiza que haya alguien escuchando, no relaciona cada respuesta con su pregunta y no avisa si nadie contesta. Si dos módulos preguntan a la vez, cada uno recibe las respuestas del otro.

```mermaid
flowchart LR
    NAV[navigation] -->|"«¿dónde está kitchen?»"| Q(["/waypoint_query"])
    DOCK[docking] -->|"«¿dónde está charger?»"| Q
    Q --> MAP[map_server]
    MAP -->|respuestas sin dueño| A(["/waypoint_answer"])
    A --> NAV
    A --> DOCK
    A -.-> X1["¿Esta respuesta es para mí?"]
    Q -.-> X2["¿Hay alguien escuchando?<br/>¿Cuánto espero?"]
    class NAV,DOCK,MAP rosnode
    class Q,A topic
    class X1,X2 bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

Un **servicio** es una comunicación **petición/respuesta, uno a uno**. Un nodo (el **servidor**) ofrece el servicio con un nombre y un tipo (`.srv`). Cualquier otro nodo (un **cliente**) le envía una petición y recibe **su** respuesta, y solo la suya. El tipo `.srv` define las dos mitades, separadas por `---` (lo viste en el [módulo 1.4](1_4_interfaces.md)):

```text
# curso_interfaces/srv/GetWaypoint.srv
string name                    # petición
---
bool found                     # respuesta
geometry_msgs/Point position
string message
```

```mermaid
sequenceDiagram
    participant C as waypoint_client
    participant S as waypoint_server
    Note over C,S: Ambos usan el servicio /get_waypoint<br/>(curso_interfaces/srv/GetWaypoint)
    C->>C: wait_for_service()
    C->>S: Request { name: "kitchen" }
    activate S
    S->>S: handle_request(): busca en el mapa
    S-->>C: Response { found: true, position: (2.0, 1.5) }
    deactivate S
    C->>C: El future se completa y se usa la respuesta
```

En el grafo, el servicio une a los dos nodos sin intermediarios:

```mermaid
flowchart LR
    C1[waypoint_client] -->|petición| S{{"/get_waypoint"}}
    C2[otro cliente] -->|petición| S
    S -->|respuesta a cada uno| SRV[waypoint_server]
    class C1,C2,SRV rosnode
    class S service
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef service fill:#ef6c00,stroke:#e65100,color:#ffffff
```

### 2.1 Cómo funciona por dentro

- Un servicio se implementa con **dos canales** del middleware: uno para las peticiones y otro para las respuestas. Cada petición lleva un identificador del cliente y un número de secuencia, y la respuesta vuelve solo a quien preguntó.
- El servidor ejecuta su **callback** una vez por petición, dentro de su executor (el mismo hilo que procesa timers y suscripciones si usas `spin`). Mientras el callback no termina, ese nodo no atiende nada más.
- Puede haber **muchos clientes** de un mismo servicio, pero debería haber **un solo servidor** por nombre. Si hay dos, ambos responden y el cliente se queda con la primera respuesta que llega.
- No hay garantía de que el servidor exista: por eso el cliente pregunta antes con `wait_for_service()`.

### 2.2 Llamada síncrona frente a asíncrona

| | Síncrona | Asíncrona |
|---|---|---|
| Python | `response = client.call(request)` | `future = client.call_async(request)` |
| C++ | No existe en rclcpp | `future = client->async_send_request(request)` |
| Comportamiento | Bloquea el hilo hasta que llega la respuesta | Vuelve **inmediatamente** con un *future* («resultado que llegará») |
| ¿Quién recibe la respuesta? | El executor, en **otro** hilo que debe estar libre | El executor, cuando se hace `spin` |

La respuesta siempre la recibe el **executor** del nodo cliente. De ahí sale la regla de oro: **nunca esperes una respuesta dentro de un callback** con el executor de un solo hilo. El callback ocupa el único hilo, el executor no puede procesar la respuesta y el nodo se queda bloqueado para siempre (*deadlock*), sin error ni aviso. La [guía oficial sobre llamadas síncronas y asíncronas](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/services/Working-with-services/Sync-Vs-Async.html) desaconseja `call()` por este motivo.

```mermaid
sequenceDiagram
    participant E as Executor (1 hilo)
    participant CB as Callback del timer
    participant S as Servidor
    E->>CB: ejecuta timer_callback()
    CB->>S: petición (call / future.wait)
    S-->>E: respuesta (queda en la cola)
    Note over E,CB: El executor está ocupado en el callback,<br/>que espera una respuesta que solo el executor<br/>puede entregar: interbloqueo
```

Las dos formas correctas son:

1. **Fuera de un callback** (por ejemplo, en `main`): `call_async` + `spin_until_future_complete`, que hace `spin` hasta que el future se completa. Es lo que hace el `waypoint_client` del ejemplo.
2. **Dentro de un callback**: `call_async` + **callback de finalización** (`future.add_done_callback(...)` en Python; segundo argumento de `async_send_request` en C++). El callback del timer solo envía la petición y termina. Lo practicarás en el [ejercicio 3](#6-ejercicios).

(Los executors multihilo y los *callback groups*, otra forma de resolverlo, se estudian en el [módulo 2.5](../fase2_intermedio/2_5_executors.md)).

### 2.3 Cuándo usar un servicio y cuándo no

| Usa un servicio si... | No lo uses si... |
|---|---|
| Necesitas una respuesta puntual a una pregunta concreta («¿dónde está X?», «reinicia la odometría») | Los datos fluyen de forma continua (sensores, odometría): usa un **topic** |
| La operación es **rápida** (milisegundos) | La tarea dura segundos o minutos, necesitas saber el progreso o poder cancelarla: usa una **acción** ([1.6](1_6_acciones.md)) |
| Quieres confirmar que alguien ha recibido y procesado la orden | Hay muchos receptores interesados en el mismo dato: usa un **topic** |

## 3. Ejemplo guiado

Dos nodos, con los mismos nombres en Python y en C++:

- **`waypoint_server`** ofrece `/get_waypoint` con un mapa fijo de tres puntos: `kitchen` (2.0, 1.5), `door` (5.0, 0.0) y `charger` (0.0, 0.0).
- **`waypoint_client <nombre>`** espera al servicio, pregunta de forma asíncrona y escribe la respuesta.

Ambos usan la interfaz `curso_interfaces/srv/GetWaypoint`, así que necesitas ese paquete compilado. `--packages-up-to` lo compila automáticamente.

### 3.1 Python

Código completo en [`ros2_ws/src/m1_5_services_py`](../../ros2_ws/src/m1_5_services_py/).

```text
m1_5_services_py/
├── package.xml               ← depende de rclpy y curso_interfaces
├── setup.py                  ← dos entry_points: waypoint_server y waypoint_client
├── setup.cfg
├── resource/m1_5_services_py
├── m1_5_services_py/
│   ├── __init__.py
│   ├── py.typed
│   ├── waypoint_server.py
│   └── waypoint_client.py
└── test/                     ← linters (flake8, pep257, mypy, xmllint, copyright)
```

**Servidor** ([`waypoint_server.py`](../../ros2_ws/src/m1_5_services_py/m1_5_services_py/waypoint_server.py)):

```python
from curso_interfaces.srv import GetWaypoint   # clase generada desde GetWaypoint.srv

class WaypointServer(Node):
    def __init__(self) -> None:
        super().__init__('waypoint_server')
        # create_service(tipo, nombre, callback): el callback se ejecuta una vez por petición
        self.srv_ = self.create_service(GetWaypoint, '/get_waypoint', self.handle_request)

    def handle_request(self, request: GetWaypoint.Request,
                       response: GetWaypoint.Response) -> GetWaypoint.Response:
        name = request.name.strip().lower()
        if name in WAYPOINTS:
            x, y = WAYPOINTS[name]
            response.found = True
            response.position.x = x
            response.position.y = y
            response.message = f'{name} está en ({x:.2f}, {y:.2f})'
        else:
            response.found = False
            response.message = f'punto desconocido: "{request.name}"'
        return response          # ERROR TÍPICO: olvidar el return
```

- rclpy crea la respuesta con los valores por defecto; el callback solo la rellena y la **devuelve**.
- El nombre `/get_waypoint` empieza por `/`, así que es **absoluto**: no le afectarán los *namespaces* del [módulo 1.7](1_7_parametros_launch.md).
- El método se llama `handle_request`, no `handle`: `rclpy.node.Node` ya tiene un atributo interno `handle`, y sobrescribirlo rompe el nodo (ver [errores frecuentes](#5-errores-frecuentes)).

**Cliente** ([`waypoint_client.py`](../../ros2_ws/src/m1_5_services_py/m1_5_services_py/waypoint_client.py)):

```python
self.client_ = self.create_client(GetWaypoint, '/get_waypoint')

def wait_for_server(self) -> bool:
    for _ in range(5):                                   # máx. 5 s, avisando cada segundo
        if self.client_.wait_for_service(timeout_sec=1.0):
            return True
        self.get_logger().info('Esperando al servicio /get_waypoint...')
    return False

def request_waypoint(self, name: str) -> GetWaypoint.Response | None:
    request = GetWaypoint.Request()
    request.name = name
    future = self.client_.call_async(request)            # vuelve inmediatamente
    rclpy.spin_until_future_complete(self, future, timeout_sec=5.0)
    if not future.done():
        self.get_logger().error('El servidor no respondió en 5 s')
        return None
    return future.result()
```

Y en `main`, los argumentos de ROS se separan de los nuestros:

```python
user_args = remove_ros_args(args if args is not None else sys.argv)
name = user_args[1] if len(user_args) > 1 else 'kitchen'
```

`remove_ros_args` quita `--ros-args ...` de la lista, así que `waypoint_client door --ros-args -r __node:=otro` sigue leyendo `door`.

**`package.xml`**: además de `rclpy`, el paquete declara la interfaz:

```xml
<depend>rclpy</depend>
<depend>curso_interfaces</depend>
```

**`setup.py`**: dos ejecutables, uno por nodo:

```python
entry_points={
    'console_scripts': [
        'waypoint_server = m1_5_services_py.waypoint_server:main',
        'waypoint_client = m1_5_services_py.waypoint_client:main',
    ],
},
```

**Compilar y ejecutar:**

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to m1_5_services_py
source install/setup.bash
ros2 run m1_5_services_py waypoint_server            # terminal 1
```

```bash
ros2 run m1_5_services_py waypoint_client kitchen    # terminal 2
ros2 run m1_5_services_py waypoint_client garage
```

Salida esperada del cliente:

```text
[INFO] [1797711369.789621635] [waypoint_client]: kitchen: x=2.00, y=1.50
[WARN] [1797711370.482943346] [waypoint_client]: No encontrado: punto desconocido: "garage"
```

Y del servidor:

```text
[INFO] [1797711367.773661130] [waypoint_server]: Servicio /get_waypoint listo. Puntos conocidos: charger, door, kitchen
[INFO] [1797711369.785436331] [waypoint_server]: Petición "kitchen" -> kitchen está en (2.00, 1.50)
[INFO] [1797711370.478648106] [waypoint_server]: Petición "garage" -> punto desconocido: "garage"
```

Si lanzas el cliente sin servidor, espera avisando cada segundo y se rinde a los 5 s:

```text
[INFO] [1797711375.625268463] [waypoint_client]: Esperando al servicio /get_waypoint...
[INFO] [1797711376.627278879] [waypoint_client]: Esperando al servicio /get_waypoint...
... (3 veces más)
[ERROR] [...] [waypoint_client]: El servicio /get_waypoint no está disponible
```

> **Nota de API (Rolling).** En rclpy de Rolling el logger ya **no tiene** el método `warn()`: `self.get_logger().warn(...)` lanza `AttributeError: 'RcutilsLogger' object has no attribute 'warn'`. Usa `warning()`. Muchos tutoriales antiguos usan `warn()`.

### 3.2 C++

Código completo en [`ros2_ws/src/m1_5_services_cpp`](../../ros2_ws/src/m1_5_services_cpp/).

```text
m1_5_services_cpp/
├── package.xml          ← depende de rclcpp y curso_interfaces
├── CMakeLists.txt       ← dos ejecutables
└── src/
    ├── waypoint_server.cpp
    └── waypoint_client.cpp
```

**Servidor** ([`waypoint_server.cpp`](../../ros2_ws/src/m1_5_services_cpp/src/waypoint_server.cpp)):

```cpp
// GetWaypoint.srv -> curso_interfaces/srv/get_waypoint.hpp (minúsculas y guiones bajos)
#include "curso_interfaces/srv/get_waypoint.hpp"

using GetWaypoint = curso_interfaces::srv::GetWaypoint;

srv_ = this->create_service<GetWaypoint>(
  "/get_waypoint",
  [this](const std::shared_ptr<GetWaypoint::Request> request,
  std::shared_ptr<GetWaypoint::Response> response) {
    this->handle_request(request, response);
  });
```

- El callback recibe la petición y la respuesta como `std::shared_ptr`. En C++ la respuesta **no se devuelve**: se rellena el objeto que nos pasan.
- Usamos una lambda que captura `[this]` en lugar de `std::bind(&WaypointServer::handle_request, this, _1, _2)`: es más legible y no necesita *placeholders*.
- `rclcpp::Service<GetWaypoint>::SharedPtr srv_` es un miembro: si fuera una variable local, el servicio desaparecería al acabar el constructor.

**Cliente** ([`waypoint_client.cpp`](../../ros2_ws/src/m1_5_services_cpp/src/waypoint_client.cpp)):

```cpp
client_ = this->create_client<GetWaypoint>("/get_waypoint");

GetWaypoint::Response::SharedPtr request_waypoint(const std::string & name)
{
  auto request = std::make_shared<GetWaypoint::Request>();
  request->name = name;
  auto future = client_->async_send_request(request);          // vuelve inmediatamente
  auto code = rclcpp::spin_until_future_complete(this->shared_from_this(), future, 5s);
  if (code != rclcpp::FutureReturnCode::SUCCESS) {
    return nullptr;
  }
  return future.get();
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  std::vector<std::string> args = rclcpp::remove_ros_arguments(argc, argv);
  const std::string name = args.size() > 1 ? args[1] : "kitchen";
  auto node = std::make_shared<WaypointClient>();
  ...
}
```

- `spin_until_future_complete` necesita el `SharedPtr` del nodo. Desde dentro de la clase se obtiene con `shared_from_this()`, que solo funciona si el nodo se creó con `std::make_shared`.
- `rclcpp::remove_ros_arguments(argc, argv)` devuelve un `std::vector<std::string>` solo con nuestros argumentos.

**`CMakeLists.txt`** (lo esencial):

```cmake
find_package(rclcpp REQUIRED)
find_package(curso_interfaces REQUIRED)

add_executable(waypoint_server src/waypoint_server.cpp)
target_link_libraries(waypoint_server ${rclcpp_TARGETS} ${curso_interfaces_TARGETS})
add_executable(waypoint_client src/waypoint_client.cpp)
target_link_libraries(waypoint_client ${rclcpp_TARGETS} ${curso_interfaces_TARGETS})

install(TARGETS waypoint_server waypoint_client DESTINATION lib/${PROJECT_NAME})
```

`${curso_interfaces_TARGETS}` contiene las bibliotecas generadas por rosidl (soporte de tipos para C++, etc.). Con eso basta para usar `curso_interfaces/srv/get_waypoint.hpp`.

**Compilar y ejecutar:**

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to m1_5_services_cpp
source install/setup.bash
ros2 run m1_5_services_cpp waypoint_server            # terminal 1
ros2 run m1_5_services_cpp waypoint_client kitchen    # terminal 2
ros2 run m1_5_services_cpp waypoint_client garage
```

Salida esperada del cliente (idéntica a la de Python):

```text
[INFO] [1797711373.205613221] [waypoint_client]: kitchen: x=2.00, y=1.50
[WARN] [1797711373.666742075] [waypoint_client]: No encontrado: punto desconocido: "garage"
```

Y del servidor:

```text
[INFO] [1797711371.169106075] [waypoint_server]: Servicio /get_waypoint listo. Puntos conocidos: charger, door, kitchen
[INFO] [1797711373.205518186] [waypoint_server]: Petición "kitchen" -> kitchen está en (2.00, 1.50)
[INFO] [1797711373.666557223] [waypoint_server]: Petición "garage" -> punto desconocido: "garage"
```

Como los dos usan el mismo servicio y el mismo tipo, **puedes mezclarlos**: el cliente de Python funciona con el servidor de C++ y viceversa.

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`rclpy`) | C++ (`rclcpp`) |
|---|---|---|
| Importar el tipo | `from curso_interfaces.srv import GetWaypoint` | `#include "curso_interfaces/srv/get_waypoint.hpp"` |
| Crear el servidor | `create_service(GetWaypoint, nombre, callback)` | `create_service<GetWaypoint>(nombre, lambda)` |
| Firma del callback | `(request, response) -> response` (se **devuelve**) | `(shared_ptr<Request>, shared_ptr<Response>)` (se **rellena**) |
| Crear el cliente | `create_client(GetWaypoint, nombre)` | `create_client<GetWaypoint>(nombre)` |
| Esperar al servidor | `wait_for_service(timeout_sec=1.0)` | `wait_for_service(1s)` |
| Llamada asíncrona | `call_async(req)` → `Future` | `async_send_request(req)` → `FutureAndRequestId` |
| Llamada síncrona | `call(req)` (peligrosa dentro de callbacks) | No existe |
| Esperar el future | `rclpy.spin_until_future_complete(node, future, timeout_sec=5.0)` | `rclcpp::spin_until_future_complete(node, future, 5s)` → `FutureReturnCode` |
| Argumentos propios | `rclpy.utilities.remove_ros_args(sys.argv)` | `rclcpp::remove_ros_arguments(argc, argv)` |
| Dependencia de la interfaz | `<depend>curso_interfaces</depend>` | Igual + `find_package` + `${curso_interfaces_TARGETS}` |

## 4. Inspección y depuración

Con `waypoint_server` en marcha:

```bash
ros2 service list            # todos los servicios
ros2 service list -t         # con su tipo
ros2 service type /get_waypoint
ros2 service find curso_interfaces/srv/GetWaypoint   # ¿quién ofrece este tipo?
ros2 service info /get_waypoint                      # cuántos clientes y servidores
ros2 interface show curso_interfaces/srv/GetWaypoint
```

Salida real (resumida):

```text
$ ros2 service list
/get_waypoint
/waypoint_server/describe_parameters
/waypoint_server/get_parameter_types
/waypoint_server/get_parameters
/waypoint_server/get_type_description
/waypoint_server/list_parameters
/waypoint_server/set_parameters
/waypoint_server/set_parameters_atomically
$ ros2 service list -t | grep get_waypoint
/get_waypoint [curso_interfaces/srv/GetWaypoint]
$ ros2 service info /get_waypoint
Type: curso_interfaces/srv/GetWaypoint
Clients count: 0
Services count: 1
```

Los servicios `/waypoint_server/...` los crea ROS 2 automáticamente en cada nodo para gestionar sus parámetros ([módulo 1.7](1_7_parametros_launch.md)).

**Llamar al servicio desde la terminal**, sin escribir un cliente. La petición se escribe en YAML:

```bash
ros2 service call /get_waypoint curso_interfaces/srv/GetWaypoint "{name: door}"
```

```text
requester: making request: curso_interfaces.srv.GetWaypoint_Request(name='door')

response:
curso_interfaces.srv.GetWaypoint_Response(found=True, position=geometry_msgs.msg.Point(x=5.0, y=0.0, z=0.0), message='door está en (5.00, 0.00)')
```

**Ver las peticiones que pasan** (como `ros2 topic echo`, pero para servicios). Requiere que el servidor o el cliente tengan activada la [introspección de servicios](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/services/Working-with-services/Understanding-ROS2-Services/Understanding-ROS2-Services.html), que por defecto está desactivada:

```bash
ros2 service echo /get_waypoint
```

**Con interfaz gráfica:** `rqt` → *Plugins* → *Services* → *Service Caller*. Elige `/get_waypoint`, escribe el nombre en el campo `name` y pulsa *Call*.

![rqt Service Caller llamando a /get_waypoint](assets/1_5_rqt_service_caller.png)

**Depurar el servidor con VS Code**: pon un punto de ruptura en `handle_request` y lanza `waypoint_server.py` con F5 (configuración *Python: nodo ROS 2 (archivo actual)*). Después, llama al servicio desde la terminal. Mientras estés parado en el punto de ruptura, el cliente esperará: es una forma muy visual de entender que el servidor atiende **una petición cada vez**.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| El cliente repite «Esperando al servicio…» y nunca conecta | Servidor no arrancado, nombre distinto (`/get_waypoints`), tipo distinto u otro `ROS_DOMAIN_ID` | `ros2 service list -t` y compara nombre y tipo; revisa `printenv \| grep ROS_DOMAIN_ID` |
| `ros2 service call` responde `The passed service type is invalid` | Tipo mal escrito o no has hecho `source install/setup.bash` (no encuentra `curso_interfaces`) | `ros2 interface show <tipo>` para comprobarlo; activa el overlay |
| El nodo se queda «congelado» al llamar a un servicio dentro de un timer o una suscripción, sin ningún error | Llamada síncrona (`call()` o esperar el future) en el executor de un solo hilo: interbloqueo | `call_async` + callback de finalización ([ejercicio 3](#6-ejercicios)) |
| C++: `Node '/x' has already been added to an executor` | `spin_until_future_complete` dentro de un callback: el nodo ya está en el executor de `spin` | Callback de respuesta en `async_send_request(req, callback)` |
| El cliente recibe una respuesta vacía (`found=False`, `message=''`) | Python: el callback no hace `return response` | Devuelve siempre la respuesta |
| `TypeError: 'method' object does not support the context manager protocol` al crear el nodo | Has llamado `handle` a un método del nodo y sobrescribe el atributo interno `Node.handle` | Usa otro nombre (`handle_request`); evita también `context`, `executor`, `clock`… |
| `AttributeError: 'RcutilsLogger' object has no attribute 'warn'` | `warn()` ya no existe en rclpy de Rolling | Usa `get_logger().warning(...)` |
| Las peticiones se atienden con mucho retraso | El callback del servidor hace un trabajo largo y bloquea el nodo | Mantén los callbacks cortos; para tareas largas usa una acción ([1.6](1_6_acciones.md)) |
| `waypoint_client --ros-args ...` toma `--ros-args` como nombre | Se leyó `sys.argv` / `argv` sin filtrar | `remove_ros_args` / `rclcpp::remove_ros_arguments` |

## 6. Ejercicios

Las soluciones están en [soluciones/1_5_servicios.md](soluciones/1_5_servicios.md).

**Ejercicio 1: servicio de suma.** Escribe en Python y en C++ un servidor `add_two_ints_server` que ofrezca `/add_two_ints` (tipo estándar `example_interfaces/srv/AddTwoInts`) y un cliente `add_two_ints_client <a> <b>` que muestre el resultado. Comprueba que el cliente de un lenguaje funciona con el servidor del otro.

<details><summary>Pista</summary>

Mira el tipo con `ros2 interface show example_interfaces/srv/AddTwoInts` (campos `a`, `b` y `sum`, todos `int64`). Añade `<depend>example_interfaces</depend>` al `package.xml`. El cliente puede ser un nodo genérico (`Node('add_two_ints_client')`) sin clase propia.

</details>

[Ver solución](soluciones/1_5_servicios.md#ejercicio-1)

**Ejercicio 2: servicios de turtlesim desde la terminal.** Lanza `turtlesim_node` y, solo con `ros2 service`, crea una segunda tortuga llamada `turtle2` en (2, 2) y borra el rastro dibujado. ¿Qué tipo tiene cada servicio? ¿Qué devuelve `/spawn`?

<details><summary>Pista</summary>

`ros2 service list -t` muestra los servicios con su tipo. En Rolling los tipos de turtlesim están en el paquete `turtlesim_msgs`. Para ver los campos de la petición: `ros2 interface show <tipo>`.

</details>

[Ver solución](soluciones/1_5_servicios.md#ejercicio-2)

**Ejercicio 3 (reto): el bloqueo dentro de un callback.** Escribe un nodo `blocking_client` que, cada segundo y dentro del callback de un timer, llame al servicio `/get_status` (`std_srvs/srv/Trigger`) esperando la respuesta (con `call()` en Python; esperando el future en C++). Escribe también un pequeño servidor `status_server`. Comprueba qué ocurre y explica por qué. Después escribe `nonblocking_client`, que haga lo mismo sin bloquearse. Investiga qué pasa si pulsas Ctrl+C en el cliente bloqueado. Como reto abierto, ¿se te ocurre otra forma de arreglarlo sin cambiar a una llamada asíncrona?

<details><summary>Pista</summary>

Relee la [sección 2.2](#22-llamada-síncrona-frente-a-asíncrona). La versión correcta envía la petición con `call_async` y procesa la respuesta en un callback de finalización. Para evitar acumular peticiones si el servidor tarda, usa un indicador «petición en curso». Para el reto abierto, busca *MultiThreadedExecutor* y *callback groups*.

</details>

[Ver solución](soluciones/1_5_servicios.md#ejercicio-3)

## 7. Resumen

- Un **servicio** es comunicación petición/respuesta uno a uno: un servidor por nombre y cualquier número de clientes.
- El tipo `.srv` define la petición y la respuesta, separadas por `---`.
- Servidor: `create_service(tipo, nombre, callback)`. En Python el callback **devuelve** la respuesta; en C++ la **rellena**.
- Cliente: `create_client` + `wait_for_service` + llamada **asíncrona** (`call_async` / `async_send_request`), que devuelve un *future*.
- Fuera de callbacks, espera con `spin_until_future_complete`; dentro de callbacks, usa un **callback de finalización**. Esperar una respuesta dentro de un callback con un executor de un hilo bloquea el nodo para siempre.
- `ros2 service list/type/info/find/call` permite explorar y probar servicios sin escribir código.
- Los servicios son para operaciones **rápidas**; para tareas largas con progreso o cancelación se usan **acciones**.

## 8. Para saber más

- [Servicios (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Services.html)
- [Entender los servicios con la CLI (turtlesim)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/services/Working-with-services/Understanding-ROS2-Services/Understanding-ROS2-Services.html)
- [Servicio y cliente en Python](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Py-Service-And-Client.html)
- [Servicio y cliente en C++](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Writing-A-Simple-Cpp-Service-And-Client.html)
- [Clientes síncronos frente a asíncronos](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/services/Working-with-services/Sync-Vs-Async.html)
- [Executors](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html)
- [`example_interfaces` en el índice de paquetes](https://index.ros.org/p/example_interfaces/)
- [`std_srvs` en el índice de paquetes](https://index.ros.org/p/std_srvs/)

[⬅ Anterior](1_4_interfaces.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_6_acciones.md)
