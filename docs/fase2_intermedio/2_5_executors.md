# 2.5 Executors y callback groups

[⬅ Anterior](2_4_qos_dds.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_6_lifecycle.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 El executor por dentro](#21-el-executor-por-dentro)
  - [2.2 Callback groups](#22-callback-groups)
  - [2.3 Qué executors hay en Rolling](#23-qué-executors-hay-en-rolling)
  - [2.4 Cuándo usar varios hilos y cuándo no](#24-cuándo-usar-varios-hilos-y-cuándo-no)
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

- Explicar qué hace un [executor](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html) y por qué un callback lento retrasa a todos los demás del mismo nodo.
- Elegir entre `SingleThreadedExecutor` y `MultiThreadedExecutor`, y crear el executor a mano en lugar de usar `spin()`.
- Usar [callback groups](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html) *MutuallyExclusive* y *Reentrant* para decidir qué callbacks pueden ejecutarse en paralelo.
- Demostrar con medidas (`ros2 topic hz`, logs) que solo cambiar el executor **no basta**: hacen falta también los grupos.
- Resolver el interbloqueo de una llamada síncrona a un servicio dentro de un callback (el reto del [módulo 1.5](../fase1_basico/1_5_servicios.md#6-ejercicios)).

## 1. El problema

Un robot tiene un nodo que publica un *heartbeat* (latido) a 10 Hz para que el sistema de seguridad sepa que sigue vivo. El mismo nodo, cada 3 s, recalcula una ruta, y eso tarda 2 s. Mientras se calcula la ruta, el latido desaparece: el supervisor de seguridad cree que el nodo ha muerto y para el robot. No hay ningún error en el log. Solo hay un callback lento que acapara el único hilo que ejecuta callbacks.

```mermaid
flowchart LR
    T1["timer 100 ms<br/>heartbeat_callback"] --> Q["cola de callbacks listos"]
    T2["timer 3 s<br/>slow_callback (2 s)"] --> Q
    Q --> H["un solo hilo<br/>(spin)"]
    H -->|"ocupado 2 s con slow_callback"| X["heartbeat sin publicar 2 s"]
    H --> HB(["/heartbeat"])
    HB --> S[safety_monitor]
    X -.->|"«el nodo ha muerto»"| S
    class T1,T2,H rosnode
    class HB topic
    class S rosnode
    class X bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

Hasta ahora has escrito `rclpy.spin(node)` o `rclcpp::spin(node)` sin preguntarte qué hay detrás. Detrás hay un **executor**: el objeto que espera a que «pase algo» (llega un mensaje, vence un timer, llega una petición de servicio) y ejecuta el callback correspondiente. `spin()` crea un **executor de un solo hilo**: los callbacks se ejecutan **de uno en uno**, nunca a la vez.

La solución tiene dos piezas que van juntas:

1. Un **executor multihilo** (`MultiThreadedExecutor`), que tiene varios hilos para ejecutar callbacks.
2. **Callback groups**, que le dicen al executor qué callbacks **pueden** ejecutarse a la vez.

### 2.1 El executor por dentro

```mermaid
flowchart TB
    subgraph EX["Executor"]
        direction TB
        W["wait set: espera a que algo esté listo"] --> P["elige un callback listo"]
        P --> T1["hilo 1"]
        P --> T2["hilo 2 (solo multihilo)"]
    end
    subgraph N["Nodo blocking_demo"]
        direction TB
        subgraph G0["grupo por defecto (MutuallyExclusive)"]
            C0["callbacks sin grupo explícito"]
        end
        subgraph G1["heartbeat_group (MutuallyExclusive)"]
            C1["heartbeat_callback"]
        end
        subgraph G2["slow_group (MutuallyExclusive)"]
            C2["slow_callback"]
        end
    end
    N -->|"add_node()"| EX
    class W,P,T1,T2 tool
    class C0,C1,C2 rosnode
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

- `executor.add_node(node)` entrega al executor todas las entidades del nodo (timers, suscripciones, servicios, clientes…), organizadas en **callback groups**.
- En cada vuelta, el executor espera a que haya algo listo y lo ejecuta en uno de sus hilos.
- Con un solo hilo, mientras `slow_callback` duerme 2 s, el executor no puede hacer **nada** más.

### 2.2 Callback groups

Un callback group es una regla de concurrencia para los callbacks que contiene:

| Tipo | Regla | Úsalo para |
|---|---|---|
| **MutuallyExclusive** | Como mucho **un** callback del grupo a la vez | Callbacks que comparten datos sin protegerlos con mutex |
| **Reentrant** | Cualquier número a la vez, incluso el **mismo** callback varias veces | Callbacks independientes o protegidos (mutex, colas thread-safe) |

Lo que sorprende a casi todo el mundo: **cada nodo tiene un grupo por defecto, y es MutuallyExclusive**. Si no indicas grupo al crear un timer o una suscripción, va a ese grupo. Por eso un `MultiThreadedExecutor` **solo** no arregla nada: tiene varios hilos, pero el grupo por defecto le prohíbe ejecutar dos callbacks del nodo a la vez.

```mermaid
gantt
    title Un hilo o grupo compartido frente a dos hilos con grupos separados
    dateFormat X
    axisFormat %S s
    section 1 hilo o grupo por defecto
    heartbeat cada 100 ms     :done, a1, 0, 3
    slow_work 2 s             :active, a2, 3, 5
    heartbeat bloqueado       :crit, a3, 3, 5
    heartbeat cada 100 ms     :done, a4, 5, 8
    section 2 hilos y 2 grupos
    heartbeat cada 100 ms     :done, b1, 0, 8
    slow_work 2 s en otro hilo :active, b2, 3, 5
```

La documentación oficial resume la regla así: los callbacks de **grupos distintos** pueden ejecutarse en paralelo; los del mismo grupo MutuallyExclusive, no.

### 2.3 Qué executors hay en Rolling

| Executor | Python (`rclpy.executors`) | C++ (`rclcpp::executors`) |
|---|---|---|
| Un hilo | `SingleThreadedExecutor` (lo usa `rclpy.spin`) | `SingleThreadedExecutor` (lo usa `rclcpp::spin`) |
| Varios hilos | `MultiThreadedExecutor(num_threads=N)` | `MultiThreadedExecutor(rclcpp::ExecutorOptions(), N)` |
| Basado en eventos | `rclpy.experimental.EventsExecutor` (experimental) | `EventsCBGExecutor(options, N)` |

Novedades de Rolling que debes conocer:

- En C++, `rclcpp::experimental::executors::EventsExecutor` está **obsoleto**. Compilar con él da el aviso *«will be removed in m-turtle. use rclcpp::executors::EventsCBGExecutor in single-threaded mode instead»*. Su sustituto, `rclcpp::executors::EventsCBGExecutor` (cabecera `rclcpp/executors/events_cbg_executor/events_cbg_executor.hpp`), funciona con uno o varios hilos y respeta los callback groups. Su documentación dice que gasta menos CPU que los executors clásicos.
- `StaticSingleThreadedExecutor` **ya no existe** en Rolling. Si lo ves en tutoriales antiguos, usa `SingleThreadedExecutor`.
- En Python, `rclpy.executors.ThreadPoolExecutor` **no** es un executor de ROS: es la clase `concurrent.futures.ThreadPoolExecutor` de la biblioteca estándar, que rclpy importa para uso interno.

### 2.4 Cuándo usar varios hilos y cuándo no

**Úsalo** cuando un nodo mezcla callbacks rápidos y periódicos (control, latidos, publicación de sensores) con trabajo largo (planificar, procesar una imagen, esperar un servicio). También cuando un callback necesita esperar la respuesta de un servicio del propio proceso ([ejercicio 3](#6-ejercicios)).

**No lo uses** como primera opción:

- Si un callback tarda mucho, la mejor solución suele ser **no tardar**: trocear el trabajo, usar una [acción](../fase1_basico/1_6_acciones.md) o moverlo a otro nodo.
- Con varios hilos aparecen las **condiciones de carrera**: dos callbacks que modifican el mismo dato a la vez. Necesitarás mutex o dejar esos callbacks en el mismo grupo MutuallyExclusive.
- En **Python**, el [GIL](https://docs.python.org/3/glossary.html#term-global-interpreter-lock) solo deja ejecutar código Python a un hilo cada vez. Un `time.sleep` o una espera de E/S lo liberan (y el paralelismo funciona); un bucle de cálculo puro en Python, no. Lo mides en el [ejercicio 4](#6-ejercicios).

## 3. Ejemplo guiado

El nodo `blocking_demo` reproduce el problema y deja probar todas las soluciones con parámetros:

| Parámetro | Valores | Qué cambia |
|---|---|---|
| `executor` | `single` (defecto), `multi` | Tipo de executor que crea `main` |
| `num_threads` | `4` | Hilos del executor multihilo |
| `callback_groups` | `none` (defecto), `separate`, `reentrant` | `none`: grupo por defecto · `separate`: un grupo MutuallyExclusive por timer · `reentrant`: un único grupo Reentrant |
| `heartbeat_hz` | `10.0` | Frecuencia del latido |
| `slow_period` / `slow_duration` | `3.0` / `2.0` | Cada cuánto empieza `slow_work` y cuánto dura |

Publica `/heartbeat` (`std_msgs/msg/UInt32`, el número de latido). Mide con un reloj monotónico el hueco entre latidos y avisa si supera 1,5 veces el periodo.

### 3.1 Python

Código completo en [`ros2_ws/src/m2_5_executors_py`](../../ros2_ws/src/m2_5_executors_py/).

```text
m2_5_executors_py/
├── package.xml               ← depende de rclpy y std_msgs
├── setup.py                  ← entry_point: blocking_demo
├── setup.cfg
├── resource/m2_5_executors_py
├── m2_5_executors_py/
│   ├── __init__.py
│   ├── py.typed
│   └── blocking_demo.py
└── test/                     ← linters (flake8, pep257, mypy, xmllint, copyright)
```

**Los callback groups** ([`blocking_demo.py`](../../ros2_ws/src/m2_5_executors_py/m2_5_executors_py/blocking_demo.py)):

```python
from rclpy.callback_groups import (CallbackGroup, MutuallyExclusiveCallbackGroup,
                                   ReentrantCallbackGroup)

heartbeat_group: CallbackGroup | None = None      # None = grupo por defecto del nodo
slow_group: CallbackGroup | None = None
if self.group_mode_ == 'separate':
    heartbeat_group = MutuallyExclusiveCallbackGroup()
    slow_group = MutuallyExclusiveCallbackGroup()
elif self.group_mode_ == 'reentrant':
    heartbeat_group = slow_group = ReentrantCallbackGroup()
self.groups_ = (heartbeat_group, slow_group)      # guardarlos: que no se destruyan

self.heartbeat_timer_ = self.create_timer(
    1.0 / heartbeat_hz, self.heartbeat_callback, callback_group=heartbeat_group)
self.slow_timer_ = self.create_timer(
    slow_period, self.slow_callback, callback_group=slow_group)
```

- Cada `create_timer`, `create_subscription`, `create_service` o `create_client` acepta `callback_group=`. Sin él, la entidad va a `node.default_callback_group`.
- El trabajo lento es un `time.sleep(2.0)`, que libera el GIL. Representa una espera de E/S o una llamada a una biblioteca en C.

**El executor, creado a mano** en `main`:

```python
def make_executor(kind: str, num_threads: int) -> Executor:
    if kind == 'multi':
        return MultiThreadedExecutor(num_threads=num_threads)
    return SingleThreadedExecutor()            # lo mismo que usa rclpy.spin()

with rclpy.init(args=args):
    node = BlockingDemo()
    executor = make_executor(node.executor_kind_, node.num_threads_)
    executor.add_node(node)                    # el executor recibe los callbacks del nodo
    try:
        executor.spin()                        # bloquea hasta Ctrl+C
    finally:
        executor.shutdown()
        node.destroy_node()
```

El nodo guarda el tipo en `self.executor_kind_` y no en `self.executor`: `Node.executor` ya existe en rclpy (es el executor al que está añadido el nodo), y sobrescribirlo rompe el nodo.

**`package.xml`** y **`setup.py`** son como los de la fase 1: `<depend>rclpy</depend>`, `<depend>std_msgs</depend>` y un `entry_point` `blocking_demo = m2_5_executors_py.blocking_demo:main`.

Compilar y ejecutar:

```bash
cd ros2_ws
colcon build --symlink-install --packages-select m2_5_executors_py
source install/setup.bash
ros2 run m2_5_executors_py blocking_demo                       # executor single, grupo por defecto
```

Salida real: el latido desaparece 2 s cada vez que se ejecuta `slow_work`.

```text
[INFO] [blocking_demo]: executor=single, callback_groups=none
[INFO] [blocking_demo]: heartbeat #10: hueco máximo en el último segundo = 100 ms
[INFO] [blocking_demo]: heartbeat #20: hueco máximo en el último segundo = 100 ms
[INFO] [blocking_demo]: heartbeat #30: hueco máximo en el último segundo = 100 ms
[INFO] [blocking_demo]: slow_work: empieza (2.0 s)
[INFO] [blocking_demo]: slow_work: termina
[WARN] [blocking_demo]: heartbeat #31 con retraso: 2002 ms (esperado 100 ms)
[INFO] [blocking_demo]: heartbeat #40: hueco máximo en el último segundo = 2002 ms
```

Con dos hilos **y** dos grupos:

```bash
ros2 run m2_5_executors_py blocking_demo --ros-args -p executor:=multi -p callback_groups:=separate
```

```text
[INFO] [blocking_demo]: executor=multi, callback_groups=separate
[INFO] [blocking_demo]: heartbeat #10: hueco máximo en el último segundo = 101 ms
[INFO] [blocking_demo]: heartbeat #20: hueco máximo en el último segundo = 100 ms
[INFO] [blocking_demo]: slow_work: empieza (2.0 s)
[INFO] [blocking_demo]: heartbeat #30: hueco máximo en el último segundo = 100 ms
[INFO] [blocking_demo]: heartbeat #40: hueco máximo en el último segundo = 101 ms
[INFO] [blocking_demo]: heartbeat #50: hueco máximo en el último segundo = 100 ms
[INFO] [blocking_demo]: slow_work: termina
```

Los latidos siguen llegando cada ~100 ms **mientras** `slow_work` trabaja.

### 3.2 C++

Código completo en [`ros2_ws/src/m2_5_executors_cpp`](../../ros2_ws/src/m2_5_executors_cpp/).

```text
m2_5_executors_cpp/
├── package.xml               ← depende de rclcpp y std_msgs
├── CMakeLists.txt            ← un ejecutable: blocking_demo
└── src/blocking_demo.cpp
```

**Los callback groups** ([`blocking_demo.cpp`](../../ros2_ws/src/m2_5_executors_cpp/src/blocking_demo.cpp)):

```cpp
if (group_mode_ == "separate") {
  heartbeat_group_ = create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive);
  slow_group_ = create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive);
} else if (group_mode_ == "reentrant") {
  heartbeat_group_ = create_callback_group(rclcpp::CallbackGroupType::Reentrant);
  slow_group_ = heartbeat_group_;
}
// El tercer argumento de create_wall_timer es el grupo (nullptr = grupo por defecto).
heartbeat_timer_ = create_wall_timer(
  std::chrono::duration<double>(1.0 / heartbeat_hz), [this]() {heartbeat_callback();},
  heartbeat_group_);
```

- `create_callback_group` devuelve un `rclcpp::CallbackGroup::SharedPtr`. El nodo solo guarda un `weak_ptr` al grupo: si no lo guardas tú como miembro, se destruye y el executor deja de ver sus callbacks.
- Se usa una lambda `[this]() {heartbeat_callback();}` en vez de `std::bind`: se lee mejor y el compilador comprueba la firma.
- El trabajo lento es `std::this_thread::sleep_for(...)`. En C++ no hay GIL: dos hilos ejecutan código de verdad a la vez.

**El executor** en `main`:

```cpp
auto node = std::make_shared<BlockingDemo>();
std::shared_ptr<rclcpp::Executor> executor;          // puntero a la clase base
if (node->executor_kind() == "multi") {
  executor = std::make_shared<rclcpp::executors::MultiThreadedExecutor>(
    rclcpp::ExecutorOptions(), static_cast<size_t>(node->num_threads()));
} else {
  executor = std::make_shared<rclcpp::executors::SingleThreadedExecutor>();
}
executor->add_node(node);
executor->spin();
```

**`CMakeLists.txt`**: `find_package(rclcpp)` y `find_package(std_msgs)`, y `target_link_libraries(blocking_demo ${rclcpp_TARGETS} ${std_msgs_TARGETS})`. Los executors están en `rclcpp`: no hace falta ninguna dependencia más.

```bash
colcon build --symlink-install --packages-select m2_5_executors_cpp
ros2 run m2_5_executors_cpp blocking_demo
ros2 run m2_5_executors_cpp blocking_demo --ros-args -p executor:=multi -p callback_groups:=separate
```

Salida real con el executor de un hilo:

```text
[INFO] [blocking_demo]: executor=single, callback_groups=none
[INFO] [blocking_demo]: heartbeat #10: hueco máximo en el último segundo = 100 ms
[INFO] [blocking_demo]: heartbeat #20: hueco máximo en el último segundo = 100 ms
[INFO] [blocking_demo]: slow_work: empieza (2.0 s)
[INFO] [blocking_demo]: slow_work: termina
[WARN] [blocking_demo]: heartbeat #30 con retraso: 2100 ms (esperado 100 ms)
[INFO] [blocking_demo]: heartbeat #30: hueco máximo en el último segundo = 2100 ms
```

El retraso es de 2100 ms y no de 2002 ms porque en C++ los dos timers no arrancan en el mismo instante: el latido que «tocaba» justo después de empezar `slow_work` espera los 2 s enteros más lo que faltaba para su turno. El efecto es el mismo.

**Resultado de las cinco combinaciones** (Python y C++ se comportan igual):

| `executor` | `callback_groups` | Latido durante `slow_work` | Por qué |
|---|---|---|---|
| `single` | `none` | ❌ hueco de ~2 s | Un hilo: nadie más puede ejecutar nada |
| `multi` | `none` | ❌ hueco de ~2 s | Varios hilos, pero los dos timers están en el grupo por defecto (MutuallyExclusive) |
| `single` | `separate` | ❌ hueco de ~2 s | Grupos distintos, pero un solo hilo |
| `multi` | `separate` | ✅ 100–103 ms | Varios hilos y grupos distintos |
| `multi` | `reentrant` | ✅ 100–107 ms | Varios hilos y un grupo que permite concurrencia |

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`rclpy`) | C++ (`rclcpp`) |
|---|---|---|
| Executor de un hilo | `rclpy.executors.SingleThreadedExecutor()` | `rclcpp::executors::SingleThreadedExecutor` |
| Executor multihilo | `MultiThreadedExecutor(num_threads=4)` | `MultiThreadedExecutor(rclcpp::ExecutorOptions(), 4)` |
| Crear un grupo | `MutuallyExclusiveCallbackGroup()` / `ReentrantCallbackGroup()` | `create_callback_group(rclcpp::CallbackGroupType::...)` |
| Asignar el grupo | `callback_group=grupo` (argumento con nombre) | Último argumento de `create_wall_timer`; en suscripciones, `SubscriptionOptions::callback_group` |
| Grupo por defecto | `node.default_callback_group` | `node->get_node_base_interface()->get_default_callback_group()` |
| Paralelismo real | Limitado por el GIL (solo esperas y E/S) | Total |
| Executor de eventos | `rclpy.experimental.EventsExecutor` | `rclcpp::executors::EventsCBGExecutor` (el antiguo `EventsExecutor` está obsoleto) |
| Al cerrar | `executor.shutdown()` + `node.destroy_node()` | Destructores (`shared_ptr`) + `rclcpp::shutdown()` |

## 4. Inspección y depuración

Un executor no tiene comandos propios: lo que se ve desde fuera son sus **efectos**. La herramienta más directa es `ros2 topic hz`, que mide la frecuencia real de un topic:

```bash
ros2 topic hz /heartbeat --window 20
```

Con `executor:=single` (salida real): la media cae y el máximo sube a 2 s.

```text
average rate: 9.992
	min: 0.100s max: 0.100s std dev: 0.00015s window: 6
average rate: 3.448
	min: 0.099s max: 2.001s std dev: 0.57030s window: 10
average rate: 4.722
	min: 0.099s max: 2.001s std dev: 0.44728s window: 17
```

Con `executor:=multi callback_groups:=separate`:

```text
average rate: 10.000
	min: 0.095s max: 0.104s std dev: 0.00207s window: 9
average rate: 9.998
	min: 0.099s max: 0.102s std dev: 0.00066s window: 20
```

Mira el valor `max` (el peor hueco) más que la media: es el que detecta un callback que bloquea.

**Con gráficos:** `ros2 run rqt_plot rqt_plot /heartbeat/data` dibuja el número de latido. Con un hilo, la recta tiene escalones planos de 2 s.

![rqt_plot de /heartbeat/data con escalones de 2 s](assets/2_5_rqt_plot_heartbeat.png)

**`ros2 node info /blocking_demo`** lista lo que publica el nodo, pero no sus callback groups: estos solo se ven en el código.

**Depurar con VS Code**: pon un punto de ruptura en `heartbeat_callback` y lanza el nodo con F5. Con `executor:=multi`, la vista *Call Stack* muestra varios hilos: uno parado en tu punto de ruptura y los del executor esperando. Con `single` verás un único hilo.

**Ver los hilos desde fuera** (Linux): `ps -T -p $(pgrep -f blocking_demo | head -1)` lista los hilos del proceso. El executor multihilo añade los `num_threads` hilos que pidas, además de los que crea el middleware.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| Con `MultiThreadedExecutor` el callback lento sigue bloqueando a los demás | Todos los callbacks están en el grupo por defecto, que es MutuallyExclusive | Pon el callback lento (o el rápido) en otro grupo |
| Los callbacks de un grupo dejan de ejecutarse al poco de arrancar (C++) | El `CallbackGroup::SharedPtr` era una variable local y se destruyó | Guárdalo como miembro del nodo |
| El nodo se congela al llamar a un servicio dentro de un callback | Llamada síncrona con un hilo, o con el cliente en el mismo grupo MutuallyExclusive que el callback | Llamada asíncrona ([1.5](../fase1_basico/1_5_servicios.md)) o executor multihilo + grupos ([ejercicio 3](#6-ejercicios)) |
| Datos corruptos o *crash* aleatorio al pasar a multihilo | Dos callbacks de grupos distintos (o de un grupo Reentrant) modifican el mismo dato a la vez | `threading.Lock` / `std::mutex`, o deja esos callbacks en el mismo grupo MutuallyExclusive |
| En Python, con varios hilos, un cálculo largo sigue retrasando el resto | El GIL: el código Python puro no se ejecuta en paralelo | Libera el GIL (NumPy, bibliotecas en C, E/S), trocea el cálculo o pásalo a C++ u otro proceso |
| `AttributeError` o comportamiento extraño tras `self.executor = ...` en un nodo de Python | `Node.executor` ya existe en rclpy | Usa otro nombre, por ejemplo `self.executor_kind_` |
| Aviso de obsolescencia de `rclcpp::experimental::executors::EventsExecutor` al compilar | Está obsoleto en Rolling | `rclcpp::executors::EventsCBGExecutor` |
| `StaticSingleThreadedExecutor` no compila | Eliminado en Rolling | `SingleThreadedExecutor` |
| Al pulsar Ctrl+C aparece `Failed to publish log message to rosout: publisher's context is invalid` | Un hilo terminó un callback y escribió en el log después de cerrarse el contexto | Inofensivo; si quieres evitarlo, no escribas en el log tras el apagado |
| Al pulsar Ctrl+C, Python muestra a veces `Exception ignored ... Executor.__del__ ... ValueError: Guard condition was not registered` | Carrera ocasional de rclpy al destruir el executor durante el apagado | Inofensivo: el proceso ya estaba terminando |

## 6. Ejercicios

Las soluciones están en [soluciones/2_5_executors.md](soluciones/2_5_executors.md).

**Ejercicio 1: reproducir el bloqueo.** Ejecuta `blocking_demo` (Python o C++) sin parámetros y mide el topic con `ros2 topic hz /heartbeat --window 20`. ¿Cuánto vale el peor hueco? ¿Cada cuánto aparece? Cambia `slow_duration` a 0.5 y a 2.9: ¿qué ocurre con el hueco? ¿Y si `slow_duration` es mayor que `slow_period`?

<details><summary>Pista</summary>

El hueco máximo debería coincidir con `slow_duration`. Fíjate en `max` de `ros2 topic hz` y en los `[WARN]` del nodo. Los parámetros se pasan con `--ros-args -p slow_duration:=0.5`.

</details>

[Ver solución](soluciones/2_5_executors.md#ejercicio-1)

**Ejercicio 2: arreglarlo.** Prueba las cinco combinaciones de `executor` y `callback_groups` de la tabla de la [sección 3.2](#32-c) y anota el peor hueco de cada una. Explica por qué `executor:=multi` **sin** grupos no arregla nada. ¿Qué diferencia práctica hay entre `separate` y `reentrant` si añades un contador compartido entre los dos callbacks?

<details><summary>Pista</summary>

Recuerda que el grupo por defecto del nodo es MutuallyExclusive. Con `reentrant`, piensa qué pasaría si `slow_work` tardara más que `slow_period`: ¿podrían ejecutarse dos `slow_work` a la vez?

</details>

[Ver solución](soluciones/2_5_executors.md#ejercicio-2)

**Ejercicio 3: el interbloqueo de la llamada síncrona.** En el [ejercicio 3 del módulo 1.5](../fase1_basico/1_5_servicios.md#6-ejercicios) viste que una llamada síncrona dentro de un callback bloquea el nodo. Escribe en Python y en C++ un nodo `sync_caller` que ofrezca `/get_status` (`std_srvs/srv/Trigger`) y que, cada segundo y desde un timer del **mismo nodo**, lo llame **de forma síncrona** con un tiempo límite de 2 s. Haz que funcione **sin** convertir la llamada en asíncrona: solo con executor y callback groups. ¿Qué entidades tienen que poder ejecutarse mientras el timer espera?

<details><summary>Pista</summary>

En Python, `client.call(request, timeout_sec=2.0)` lanza `TimeoutError` si no hay respuesta. En C++ no hay `call()`: usa `async_send_request` y espera con `future.wait_for(...)`; si vence el tiempo, llama a `client->remove_pending_request(future)`. Mientras el timer espera, otro hilo tiene que poder atender **el servicio** y **la respuesta del cliente**.

</details>

[Ver solución](soluciones/2_5_executors.md#ejercicio-3)

**Ejercicio 4 (reto abierto): medir y diseñar.** Elige una o varias líneas de investigación:

- **El GIL en Python.** Sustituye el `time.sleep` de `slow_callback` por un bucle de cálculo puro y repite la combinación `multi` + `separate`. ¿Se mantiene el latido a 100 ms?
- **Executor de eventos.** En la versión C++, añade una opción `executor:=events` que use `rclcpp::executors::EventsCBGExecutor` y compara el uso de CPU con `top` o `pidstat` frente a los otros executors, con `heartbeat_hz:=1000`.
- **Diseño.** Diseña un nodo de un robot real con un lazo de control a 100 Hz, una suscripción a una cámara a 30 Hz y un planificador que tarda 1 s. ¿Cuántos grupos usarías, de qué tipo, y qué datos necesitarían un mutex?

<details><summary>Pista</summary>

Para el GIL: `sum(i * i for i in range(1000))` en un bucle hasta que pasen 2 s. Para el executor de eventos: la cabecera es `rclcpp/executors/events_cbg_executor/events_cbg_executor.hpp`. Para el diseño: dibuja primero qué datos comparte cada callback.

</details>

[Ver solución](soluciones/2_5_executors.md#ejercicio-4)

## 7. Resumen

- El **executor** espera a que haya trabajo listo y ejecuta los callbacks; `spin()` usa uno de **un solo hilo**.
- Con un hilo, un callback lento retrasa a **todos** los demás del nodo, sin ningún error en el log.
- `MultiThreadedExecutor` tiene varios hilos, pero **los callback groups deciden** qué puede ejecutarse a la vez.
- El grupo por defecto de cada nodo es **MutuallyExclusive**: cambiar solo el executor no arregla nada.
- **MutuallyExclusive**: uno a la vez (seguro para datos compartidos). **Reentrant**: todos a la vez (necesita protección).
- Mide con `ros2 topic hz` y fíjate en el **peor** hueco (`max`), no en la media.
- En Python, el GIL limita el paralelismo a esperas y E/S. En C++ el paralelismo es real, pero también lo son las condiciones de carrera.
- En Rolling, `EventsExecutor` (C++) está obsoleto en favor de `EventsCBGExecutor`, y `StaticSingleThreadedExecutor` ya no existe.

## 8. Para saber más

- [Executors (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html)
- [Usar callback groups](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-callback-groups.html)
- [Clientes síncronos frente a asíncronos](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/services/Working-with-services/Sync-Vs-Async.html)
- [Executors de rclcpp (código fuente, rama rolling)](https://github.com/ros2/rclcpp/tree/rolling/rclcpp/include/rclcpp/executors)
- [El GIL de Python (glosario oficial de Python)](https://docs.python.org/3/glossary.html#term-global-interpreter-lock)

[⬅ Anterior](2_4_qos_dds.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_6_lifecycle.md)
