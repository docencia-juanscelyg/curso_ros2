# 3.10 Rendimiento y reproducibilidad

[⬅ Anterior](3_9_distribuido_microros.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](proyecto_final.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Medir bien: latencia extremo a extremo y percentiles](#21-medir-bien-latencia-extremo-a-extremo-y-percentiles)
  - [2.2 Saber dónde se va el tiempo: ros2_tracing](#22-saber-dónde-se-va-el-tiempo-ros2_tracing)
  - [2.3 Repetir el experimento: contenedor, CI y datasets](#23-repetir-el-experimento-contenedor-ci-y-datasets)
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

- Medir la latencia extremo a extremo de un topic con marcas de tiempo y resumirla con media, percentiles (p50, p95, p99) y máximo, sabiendo por qué la media sola engaña.
- Comparar con datos propios el efecto del lenguaje (Python o C++), del tamaño del mensaje y del QoS sobre la latencia y las pérdidas.
- Grabar una traza con [ros2_tracing](https://github.com/ros2/ros2_tracing) (LTTng) y averiguar cuánto dura cada callback.
- Empaquetar un experimento en un contenedor con la imagen base fijada, y comprobarlo en integración continua (CI) con GitHub Actions.
- Preparar un bag para publicarlo como dataset: recortado, comprimido, con metadatos, sumas de comprobación y una ficha que diga cómo reproducirlo.

## 1. El problema

El controlador del robot de la fase 2 funciona en tu portátil, pero en el robot da tirones de vez en cuando. Alguien dice que «C++ es más rápido» y otra persona que «es el WiFi»; nadie tiene datos. Cuando por fin mides algo, un compañero repite el experimento una semana después y obtiene otros números: tiene otra versión de ROS, otra configuración de QoS y otro mundo de simulación, y ninguno de los dos guardó exactamente con qué se midió. Sin **medidas fiables** no se puede decidir nada, y sin **reproducibilidad** las medidas no sirven a nadie más.

```mermaid
flowchart LR
    C[controlador] -->|"/cmd_vel"| T(["topic"])
    T --> D[driver]
    D -.->|"¿tirones? ¿cuándo? ¿cuánto?"| Q1["sin datos:<br/>solo opiniones"]
    E1[["experimento<br/>en mi portátil"]] -.->|"otra versión de ROS,<br/>otro QoS, otro mundo"| E2[["experimento<br/>de un compañero"]]
    E2 -.-> Q2["resultados<br/>distintos"]
    class C,D rosnode
    class T topic
    class Q1,Q2 bad
    class E1,E2 tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

Tres herramientas que se complementan: **medir** la latencia que ve la aplicación, **trazar** para saber dónde se va el tiempo y **empaquetar** el experimento para que cualquiera lo repita.

### 2.1 Medir bien: latencia extremo a extremo y percentiles

La forma más directa de medir la latencia de un topic es un **ping-pong**: un nodo publica un mensaje con la hora de envío en la cabecera (`header.stamp`), otro lo devuelve tal cual por otro topic y el primero calcula el **tiempo de ida y vuelta (RTT)** restando esa hora a la de llegada. El RTT se mide con **un solo reloj**, así que no depende de que dos máquinas estén sincronizadas. La latencia de ida (llegada menos `stamp` en el receptor) solo es fiable si los dos nodos comparten reloj, como ocurre en la misma máquina.

```mermaid
sequenceDiagram
    participant P as latency_ping
    participant D as DDS
    participant Q as latency_pong
    Note over P: t0 = now(), stamp = t0
    P->>D: /ping (Image, stamp = t0, frame_id = seq)
    D->>Q: /ping
    Note over Q: ida = now() - stamp
    Q->>D: /pong (el mismo mensaje)
    D->>P: /pong
    Note over P: RTT = now() - stamp
```

Reglas para que la medida valga algo:

- **Percentiles, no solo la media.** Un control a 100 Hz soporta una media de 1 ms, pero no un pico de 50 ms cada pocos segundos. La media esconde esos picos; **p99** (el valor que supera solo el 1 % de los mensajes) y el **máximo** los muestran. Aquí se usa el percentil por *rango más cercano* (el elemento `ceil(p/100·n)` de la lista ordenada), que da lo mismo en Python y en C++.
- **Calentamiento.** Las primeras muestras incluyen el descubrimiento DDS y las primeras reservas de memoria: se descartan (`warmup`).
- **Carga útil realista.** Medir con un `String` de 10 bytes solo mide la sobrecarga fija. Por eso el ejemplo usa `sensor_msgs/msg/Image` con la carga que se elija (1 KB, 1 MB…), como una cámara.
- **Compilar en Release.** Sin optimizar (`-O0`), C++ puede ser varias veces más lento. El `CMakeLists.txt` del ejemplo usa Release por defecto.
- **Anotar el entorno.** CPU, carga de la máquina, RMW, versión de ROS y parámetros. Si no, el número no se puede interpretar.

### 2.2 Saber dónde se va el tiempo: ros2_tracing

Un ping-pong dice **cuánto** tarda un mensaje, pero no **dónde** se va el tiempo: ¿en la serialización, en el middleware, en un callback lento, en la cola del executor? Para eso, rcl, rclcpp y el RMW llevan **tracepoints**: puntos instrumentados que, cuando hay una sesión de **[LTTng](https://lttng.org/docs/)** activa, escriben un evento con marca de tiempo de nanosegundos (`callback_start`, `callback_end`, `rclcpp_publish`, `rmw_publish`, `rmw_take`…). Si no hay sesión, su coste es despreciable, así que vienen activados en los binarios de ROS 2 (`ros2 run tracetools status` responde «Tracing enabled»).

```mermaid
flowchart LR
    subgraph proc["procesos ROS 2"]
        N1[latency_ping] --> TP1[("tracepoints<br/>rclcpp / rcl / rmw")]
        N2[latency_pong] --> TP2[("tracepoints<br/>rclcpp / rcl / rmw")]
    end
    TP1 --> S[["sesión LTTng<br/>(Trace en el launch<br/>o ros2 trace)"]]
    TP2 --> S
    S --> CTF[("traza CTF<br/>~/.ros/tracing/latency")]
    CTF --> A["tracetools_analysis<br/>(trace_callbacks)"]
    A --> R[("duración de cada callback:<br/>media, p50, p99, máx")]
    class N1,N2 rosnode
    class S,A tool
    class TP1,TP2,CTF,R param
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
```

Hay tres formas de crear la sesión: la acción `Trace` de [tracetools_launch](https://github.com/ros2/ros2_tracing) dentro de un launch (la más cómoda: la sesión empieza **antes** que los nodos), la orden `ros2 trace` o la CLI de LTTng (`lttng create/enable-event/start/stop`). La traza se analiza con [tracetools_analysis](https://github.com/ros-tracing/tracetools_analysis), que la convierte en tablas de pandas, o se lee en crudo con `babeltrace`.

**Cuándo usarlo:** para buscar la causa de una latencia alta o variable, comparar executors o comprobar que un cambio no empeora los tiempos. **Cuándo no:** para saber si «algo llega»; para eso basta `ros2 topic hz` o `ros2 topic delay`. Una traza de un sistema grande ocupa cientos de MB en pocos segundos: traza poco tiempo y filtra los eventos.

### 2.3 Repetir el experimento: contenedor, CI y datasets

Un experimento es reproducible si otra persona, con tus instrucciones, obtiene **el mismo entorno, los mismos datos de entrada y el mismo procedimiento**. En ROS 2 eso se consigue con cuatro piezas:

```mermaid
flowchart LR
    G[("código<br/>git + .repos exacto")] --> DF[("Dockerfile<br/>base fijada por digest")]
    DF --> IMG[["imagen<br/>curso-latency:rolling"]]
    P[("parámetros<br/>launch / YAML")] --> EXP
    IMG --> EXP["experimento<br/>docker run"]
    EXP --> OUT[("resultados<br/>CSV / bag + metadatos")]
    OUT --> AN["análisis<br/>latency_report"]
    G --> CI[["CI: GitHub Actions<br/>build + test + experimento"]]
    CI --> OUT
    class EXP,AN rosnode
    class IMG,CI tool
    class G,DF,P,OUT param
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
```

- **Contenedor.** Un `Dockerfile` describe el entorno como código. La clave es **fijar la imagen base por su digest** (`ros@sha256:…`) y no solo por la etiqueta `ros:rolling`, que cambia cada pocas semanas. Las dependencias se instalan con rosdep, como siempre. El reto del [módulo 1.1](../fase1_basico/1_1_entorno_workspace.md) ya construyó una imagen del curso; aquí se fija la base y el experimento es el comando por defecto.
- **Integración continua (CI).** En cada cambio, un servicio como GitHub Actions compila, ejecuta los tests y, si se quiere, un experimento corto. [setup-ros](https://github.com/ros-tooling/setup-ros) instala ROS 2 y [action-ros-ci](https://github.com/ros-tooling/action-ros-ci) hace `rosdep install`, `colcon build` y `colcon test`.
- **Datos con bags.** Un bag MCAP ([módulo 1.8](../fase1_basico/1_8_herramientas.md)) guarda los mensajes con sus marcas de tiempo. Para publicarlo como dataset: se recorta y se filtra con `ros2 bag convert`, se comprime (zstd), se le añaden metadatos (`custom_data` en `metadata.yaml`), se calculan sumas SHA-256 y se escribe una **ficha** con qué contiene, cómo se obtuvo y con qué licencia.
- **Parámetros versionados.** Todo lo que cambia el resultado va en parámetros (`rate_hz`, `payload_bytes`, `reliability`…), no en el código, y se guarda junto a los datos.

## 3. Ejemplo guiado

Dos nodos con la misma interfaz en los dos lenguajes:

- `latency_ping`: publica `/ping` (`sensor_msgs/msg/Image`) a `rate_hz` con `payload_bytes` de carga, recibe `/pong`, calcula el RTT y escribe estadísticas cada `report_period` s. Al terminar las `samples` muestras escribe el resultado final, las pérdidas y, si se indica `csv_path`, guarda todas las muestras.
- `latency_pong`: devuelve cada `/ping` por `/pong` y mide la latencia de ida.

Los dos aceptan los parámetros de QoS `reliability` (`reliable` | `best_effort`) y `depth`. Como los topics y el mensaje son los mismos, **se pueden mezclar**: ping en C++ con pong en Python, por ejemplo.

### 3.1 Python

Paquete [`m3_10_performance_py`](../../ros2_ws/src/m3_10_performance_py):

```text
m3_10_performance_py/
├── package.xml
├── setup.py / setup.cfg
├── launch/latency.launch.py          # ping + pong; termina cuando acaba ping
├── m3_10_performance_py/
│   ├── latency_stats.py              # summarize(), percentile(), QoS común
│   ├── latency_ping.py
│   ├── latency_pong.py
│   ├── latency_report.py             # compara CSV y dibuja la CDF
│   └── trace_callbacks.py            # duración de callbacks desde una traza
└── test/                             # linters + test_latency_stats.py
```

El mensaje se prepara **una vez** en el constructor; en cada envío solo cambian la secuencia y la hora:

```python
# latency_ping.py (extracto)
self.msg_ = Image()
self.msg_.height = 1
self.msg_.width = payload
self.msg_.encoding = 'mono8'
self.msg_.step = payload
self.msg_.data = bytes(payload)       # carga útil creada UNA sola vez
...
def send_ping(self) -> None:
    ...
    self.sent_ += 1
    self.msg_.header.frame_id = str(self.sent_)
    # Hora JUSTO antes de publicar: todo lo que pase después entra en el RTT.
    self.msg_.header.stamp = self.get_clock().now().to_msg()
    self.publisher_.publish(self.msg_)

def on_pong(self, msg: Image) -> None:
    now_ns = self.get_clock().now().nanoseconds
    rtt_ms = (now_ns - Time.from_msg(msg.header.stamp).nanoseconds) / 1e6
```

El nodo termina solo cuando ha recogido todas las muestras: `main()` usa `rclpy.spin_until_future_complete(node, node.done)` y el método `finish()` completa ese `Future`. Las estadísticas están en `latency_stats.py`:

```python
def percentile(sorted_values: Sequence[float], p: float) -> float:
    # ERROR TÍPICO: usar int(p / 100 * n) como índice. Con n=100 y p=99 da 99,
    # que es el ÚLTIMO elemento (el máximo), no el p99.
    rank = max(1, math.ceil(p / 100.0 * len(sorted_values)))
    return sorted_values[rank - 1]
```

El launch arranca los dos nodos con los mismos parámetros de QoS y cierra todo cuando `latency_ping` acaba, con un [manejador de eventos](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-Event-Handlers.html) `OnProcessExit`:

```python
shutdown_on_ping_exit = RegisterEventHandler(
    OnProcessExit(target_action=ping, on_exit=[EmitEvent(event=Shutdown())]))
```

En `package.xml` se declaran `rclpy`, `sensor_msgs`, `launch`, `launch_ros`, `python3-matplotlib` (para el gráfico) y, para el tracing, `tracetools_launch`, `tracetools_analysis` y `ros2trace`; rosdep los instala con apt. En `setup.py`, el launch se instala con `glob('launch/*.launch.py')` y hay cuatro ejecutables: `latency_ping`, `latency_pong`, `latency_report` y `trace_callbacks`.

Compilar y ejecutar:

```bash
cd ~/ros2_ws
colcon build --symlink-install --packages-select m3_10_performance_py
source install/setup.bash
ros2 launch m3_10_performance_py latency.launch.py csv_path:=/tmp/py_1024.csv
```

Salida real (extracto; `[...]` sustituye las marcas de tiempo):

```text
[latency_pong-1] [INFO] [...] [latency_pong]: Pong listo: /ping -> /pong, QoS reliable depth=10
[latency_ping-2] [INFO] [...] [latency_ping]: Ping a 100 Hz, carga 1024 B, 1000 muestras (+50 de calentamiento), QoS reliable depth=10
[latency_pong-1] [INFO] [...] [latency_pong]: Ida n=196 media=0.521 p50=0.358 p95=1.038 p99=1.435 max=1.506 ms
[latency_ping-2] [INFO] [...] [latency_ping]: RTT n=149 media=0.937 p50=0.676 p95=1.643 p99=1.723 max=1.804 ms
[latency_pong-1] [INFO] [...] [latency_pong]: Ida n=200 media=0.844 p50=0.914 p95=1.052 p99=2.439 max=9.052 ms
[latency_ping-2] [INFO] [...] [latency_ping]: RTT n=200 media=1.369 p50=1.538 p95=1.737 p99=3.481 max=11.946 ms
...
[latency_ping-2] [INFO] [...] [latency_ping]: RESULTADO RTT n=1000 media=0.998 p50=1.000 p95=1.667 p99=1.956 max=11.946 ms perdidos=0
[latency_ping-2] [INFO] [...] [latency_ping]: Muestras guardadas en /tmp/py_1024.csv
[INFO] [latency_ping-2]: process has finished cleanly [pid ...]
[INFO] [latency_pong-1]: sending signal 'SIGINT' to process[latency_pong-1]
```

Fíjate en el segundo informe: la media apenas sube (1,37 ms), pero hubo un mensaje de **11,9 ms**, diez veces la mediana. Eso es exactamente lo que la media esconde.

### 3.2 C++

Paquete [`m3_10_performance_cpp`](../../ros2_ws/src/m3_10_performance_cpp):

```text
m3_10_performance_cpp/
├── package.xml
├── CMakeLists.txt                    # Release por defecto + test gtest
├── launch/latency.launch.py          # igual que el de Python
├── launch/trace_latency.launch.py    # el mismo experimento con traza LTTng
├── src/latency_stats.hpp             # summarize(), percentile(), QoS común
├── src/latency_ping.cpp
├── src/latency_pong.cpp
└── test/test_latency_stats.cpp       # mismos casos que el test de Python
```

El ping es casi idéntico. Para terminar cuando acaba el experimento, `main()` espera a un `std::shared_future` que el nodo cumple en `finish()`:

```cpp
int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // make_shared crea el nodo dentro de un std::shared_ptr (Node::SharedPtr):
  // el executor y los callbacks comparten así la propiedad del objeto.
  auto node = std::make_shared<LatencyPing>();
  rclcpp::spin_until_future_complete(node, node->done());
  rclcpp::shutdown();
  return 0;
}
```

La diferencia interesante está en el pong. Su callback recibe el mensaje como `std::unique_ptr`: el mensaje es suyo y puede **moverlo** al publicador sin copiar la carga útil (con 1 MB, se nota):

```cpp
subscription_ = create_subscription<sensor_msgs::msg::Image>(
  "/ping", qos, [this](sensor_msgs::msg::Image::UniquePtr msg) {on_ping(std::move(msg));});
...
void on_ping(sensor_msgs::msg::Image::UniquePtr msg)
{
  // Guardamos la marca de tiempo ANTES de mover el mensaje.
  // ERROR TÍPICO: usar msg después de publish(std::move(msg)): ya es nullptr.
  const rclcpp::Time stamp(msg->header.stamp);
  publisher_->publish(std::move(msg));
  window_ms_.push_back((now() - stamp).seconds() * 1e3);
}
```

En `CMakeLists.txt`, además del `foreach` habitual con `target_link_libraries(... ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})`, se fija el tipo de compilación:

```cmake
# Sin tipo de compilación, CMake compila SIN optimizar (-O0). Para medir
# rendimiento eso falsea los resultados: por defecto usamos Release.
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
```

y se añade el test de las estadísticas con `ament_add_gtest`. `package.xml` declara `rclcpp`, `sensor_msgs`, `launch`, `launch_ros`, `tracetools`, `tracetools_launch` y `ros2trace`.

```bash
colcon build --symlink-install --packages-select m3_10_performance_cpp
source install/setup.bash
ros2 launch m3_10_performance_cpp latency.launch.py csv_path:=/tmp/cpp_1024.csv
```

```text
[latency_pong-1] [INFO] [...] [latency_pong]: Pong listo: /ping -> /pong, QoS reliable depth=10
[latency_ping-2] [INFO] [...] [latency_ping]: Ping a 100 Hz, carga 1024 B, 1000 muestras (+50 de calentamiento), QoS reliable depth=10
[latency_pong-1] [INFO] [...] [latency_pong]: Ida n=199 media=0.245 p50=0.215 p95=0.532 p99=0.594 max=1.213 ms
[latency_ping-2] [INFO] [...] [latency_ping]: RTT n=149 media=0.420 p50=0.403 p95=0.795 p99=0.906 max=1.374 ms
...
[latency_ping-2] [INFO] [...] [latency_ping]: RESULTADO RTT n=1000 media=0.333 p50=0.317 p95=0.664 p99=0.799 max=3.003 ms perdidos=0
[latency_ping-2] [INFO] [...] [latency_ping]: Muestras guardadas en /tmp/cpp_1024.csv
[INFO] [latency_ping-2]: process has finished cleanly [pid ...]
```

### 3.3 Comparativa Python vs C++

Primero, los **datos**. Cuatro experimentos de 1000 muestras a 100 Hz, QoS `reliable` con `depth` 10, Cyclone DDS, ping y pong del mismo lenguaje en procesos distintos. Equipo: Intel Core i9-14900HX (32 hilos), Ubuntu 26.04, con otras simulaciones de Gazebo en marcha (carga media ≈ 4,5): son números de un equipo de trabajo real, no de un banco de pruebas aislado. Tabla generada con `latency_report` (ms):

| Experimento | n | media | p50 | p95 | p99 | máx |
|---|---|---|---|---|---|---|
| Python, 1 KB | 1000 | 0.998 | 1.000 | 1.667 | 1.956 | 11.946 |
| C++, 1 KB | 1000 | 0.333 | 0.317 | 0.664 | 0.799 | 3.003 |
| Python, 1 MB | 1000 | 3.927 | 3.877 | 7.477 | 9.625 | 14.303 |
| C++, 1 MB | 1000 | 2.706 | 2.592 | 5.054 | 6.942 | 8.589 |

![Distribución acumulada del RTT de los cuatro experimentos](assets/3_10_rtt_cdf.png)

Con mensajes pequeños, C++ tiene un RTT unas tres veces menor que Python: casi todo el tiempo es la sobrecarga fija de cada mensaje (ejecutar el callback, convertir entre Python y C). Con 1 MB la diferencia se reduce (2,7 frente a 3,9 ms de media) porque domina el coste de copiar y serializar el megabyte, que en los dos casos lo hace código C. En los dos lenguajes la cola (p99 y máximo) es varias veces la mediana.

| Aspecto | Python (`rclpy`) | C++ (`rclcpp`) |
|---|---|---|
| RTT con 1 KB (p50 medido) | 1,00 ms | 0,32 ms |
| RTT con 1 MB (p50 medido) | 3,88 ms | 2,59 ms |
| Terminar al acabar el experimento | `rclpy.spin_until_future_complete(node, future)` con `rclpy.task.Future` | `rclcpp::spin_until_future_complete(node, future)` con `std::promise`/`std::shared_future` |
| Reenviar sin copiar | No: `publish(msg)` vuelve a serializar el objeto Python | Sí: callback con `UniquePtr` + `publish(std::move(msg))` |
| Optimización | No aplica (intérprete) | Hay que compilar en Release (el `CMakeLists.txt` lo fija) |
| Timers | `create_timer` (reloj del nodo; sin `use_sim_time` es la hora del sistema) | `create_wall_timer` (siempre hora del sistema) |
| Tracing | rclpy tiene pocos tracepoints: la traza muestra sobre todo rcl/rmw | rclcpp está instrumentado: callbacks, publicaciones, executor |
| Estadísticas | `latency_stats.py` (mismo formato de salida) | `latency_stats.hpp` (mismo formato de salida) |

Conclusión práctica: para un nodo que mueve muchos mensajes pequeños a alta frecuencia (control, odometría) C++ marca la diferencia; para procesar pocos mensajes grandes, Python puede bastar si su cola es aceptable. **Mídelo en tu caso.**

## 4. Inspección y depuración

**Latencia vista desde la línea de órdenes.** Sin escribir código, `ros2 topic delay` calcula la diferencia entre la hora actual y `header.stamp` (necesita mensajes con cabecera) y `ros2 topic hz` mide la frecuencia y su variación:

```bash
ros2 topic hz /ping
ros2 topic delay /ping
ros2 topic bw /ping          # ancho de banda: con 1 MB a 100 Hz, ~100 MB/s
```

**Comparar experimentos guardados.** `latency_report` lee los CSV de cualquiera de los dos lenguajes y dibuja la distribución acumulada (con `--plot`, sin abrir ventanas):

```bash
ros2 run m3_10_performance_py latency_report /tmp/py_1024.csv /tmp/cpp_1024.csv --plot cdf.png
```

```text
| Experimento | n | media | p50 | p95 | p99 | máx |
|---|---|---|---|---|---|---|
| py_1024 | 1000 | 0.998 | 1.000 | 1.667 | 1.956 | 11.946 |
| cpp_1024 | 1000 | 0.333 | 0.317 | 0.664 | 0.799 | 3.003 |

Gráfico guardado en cdf.png
```

**Trazar con ros2_tracing.** Comprueba primero que los tracepoints están compilados:

```bash
ros2 run tracetools status
```

```text
Tracing enabled
```

La forma recomendada es el launch con la acción `Trace` (el paquete `tracetools_launch` lo instala rosdep):

```python
# trace_latency.launch.py (extracto)
trace = Trace(
    session_name=LaunchConfiguration('session_name'),   # 'latency'
    events_ust=['ros2:*'],                               # solo espacio de usuario: sin root
    events_kernel=[],
)
```

```bash
ros2 launch m3_10_performance_cpp trace_latency.launch.py samples:=2000
ros2 run m3_10_performance_py trace_callbacks ~/.ros/tracing/latency
```

`trace_callbacks` usa `tracetools_analysis` para procesar la traza y escribe una tabla con la duración de cada callback (timers y suscripciones) de cada nodo.

Salida real con 1 KB (la traza queda en `~/.ros/tracing/latency`; con `ROS_TRACE_DIR` se cambia el directorio):

```text
[INFO] [tracetools_launch.action]: Writing tracing session to: /home/<usuario>/.ros/tracing/latency
[latency_ping-2] [INFO] [latency_ping]: RESULTADO RTT n=2000 media=0.504 p50=0.494 p95=0.789 p99=0.904 max=3.108 ms perdidos=0
```

```text
$ ros2 run m3_10_performance_py trace_callbacks ~/.ros/tracing/latency
converting trace directory: /home/<usuario>/.ros/tracing/latency
converted 1089208 events in 18.5 s
```

| Callback (propietario) | n | media | p50 | p99 | máx |
|---|---|---|---|---|---|
| Subscription, node: latency_pong, tid: 591023, topic: /ping | 2050 | 0.0706 | 0.0770 | 0.1410 | 0.4860 |
| Timer, node: latency_ping, tid: 591024, period: 2000 ms | 10 | 0.1169 | 0.1040 | 0.1660 | 0.1660 |
| Subscription, node: latency_ping, tid: 591024, topic: /pong | 2050 | 0.0035 | 0.0040 | 0.0080 | 0.1530 |
| Timer, node: latency_ping, tid: 591024, period: 1000 ms | 1 | 0.5610 | 0.5610 | 0.5610 | 0.5610 |
| Timer, node: latency_ping, tid: 591024, period: 10 ms | 2051 | 0.0746 | 0.0730 | 0.1640 | 0.3140 |
| Timer, node: latency_pong, tid: 591023, period: 2000 ms | 10 | 0.1014 | 0.1010 | 0.1350 | 0.1350 |

Duraciones en ms. El timer de 10 ms es el que envía cada ping (2051 = 50 de calentamiento + 2000 + el último disparo, que cancela el timer); los de 2000 ms son los informes periódicos y el de 1000 ms el que cierra la medida. Los tres callbacks del camino ping → pong → ping suman unos 0,15 ms de p50 (0,073 + 0,077 + 0,004); el resto de los 0,49 ms del RTT se va en el middleware: copias en DDS, transporte por loopback y despertar a cada executor. El ejercicio 4 hace este reparto con 1 MB.

> **La traza recoge todos tus procesos.** Una sesión LTTng de usuario graba **todos** los procesos ROS 2 del usuario, no solo los del launch: en el equipo de referencia había otras simulaciones en marcha y de 1 089 208 eventos solo 61 897 eran de `latency_ping` y `latency_pong`. Por eso `trace_callbacks` filtra por nombre de proceso (`--procname-prefix`, por defecto `latency_`): sin el filtro, `tracetools_analysis` falla con `TypeError: unhashable type: 'Series'`, porque dos procesos distintos pueden tener un nodo o un timer en la misma dirección de memoria. La traza de 1 MB del ejercicio 4 ocupó 1,2 GB por la misma razón: borra las trazas cuando acabes.

También se puede trazar con la CLI de LTTng (paquete `lttng-tools`), que es lo que hace la acción `Trace` por debajo, y que además permite filtrar los procesos al grabar:

```bash
lttng create latency --output=$HOME/.ros/tracing/latency_cli
lttng enable-event --userspace 'ros2:*'
lttng add-context --userspace --type=vpid --type=vtid --type=procname
lttng start
ros2 launch m3_10_performance_cpp latency.launch.py samples:=500
lttng stop
lttng destroy
babeltrace2 $HOME/.ros/tracing/latency_cli | grep callback_start | head -2
```

Salida real (recortada):

```text
Session latency created.
Enabled user space event rule with pattern `ros2:*` and attached to channel `channel0`
Tracing started for session `latency`
...
[00:29:33.444917883] (+0.000001027) JSCG-MSI ros2:callback_start: { cpu_id = 26 }, { vpid = 501927, vtid = 501979, procname = "parameter_bridg" }, { callback = 0x5B63C1BE4410, is_intra_process = 0 }
```

¡El primer evento no es de nuestro experimento! Es de un `parameter_bridge` de Gazebo que estaba en marcha en otro `ROS_DOMAIN_ID`. **Una sesión LTTng de espacio de usuario recoge los eventos de todos los procesos de tu usuario**, no solo los del launch: esa traza de 7,4 s tenía 415 006 eventos. Se puede filtrar al crear la regla de eventos (primero `enable-event`, que crea el canal, y después `add-context`):

```bash
lttng enable-event --userspace 'ros2:*' --filter '$ctx.procname == "latency_p*"'
lttng add-context --userspace --type=vpid --type=vtid --type=procname
```

Con el filtro, el mismo experimento dejó 16 814 eventos, todos de `latency_ping` (10 058) y `latency_pong` (6756). La otra opción es filtrar en el análisis, por `procname` o `vpid`.

**El experimento en un contenedor.** Con la imagen del [ejercicio 2](#6-ejercicios), el mismo experimento en C++ dentro de Docker, aislado de la red (`--network none`), dio `RESULTADO RTT n=1000 media=0.315 p50=0.299 p95=0.512 p99=0.598 max=0.748 ms perdidos=0`: prácticamente lo mismo que fuera, porque un contenedor no es una máquina virtual (comparte el núcleo con el anfitrión).

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| La media parece buena, pero el robot da tirones | Solo se mira la media; los picos (p99, máximo) no se ven | Informa siempre de percentiles y máximo; mira la CDF |
| Las primeras medidas son mucho peores que el resto | Descubrimiento DDS y primeras reservas de memoria | Descarta un calentamiento (`warmup`) |
| C++ sale tan lento como Python, o más | Compilado sin optimizar (`-O0`) | `--cmake-args -DCMAKE_BUILD_TYPE=Release` o fijarlo en el `CMakeLists.txt` |
| Latencia de ida negativa o absurda entre dos ordenadores | Los relojes no están sincronizados | Mide el RTT (un solo reloj) o sincroniza con PTP/NTP y anota el error |
| Con mensajes grandes, `reliable` pierde mensajes | `KEEP_LAST` con `depth` pequeño: la cola se llena y se descartan los más antiguos | Aumenta `depth`, usa `best_effort` si sirve el último dato, o reduce el tamaño |
| El launch del experimento no termina nunca | El pong sigue vivo cuando el ping acaba | Manejador `OnProcessExit` + `EmitEvent(Shutdown())` |
| `trace_callbacks` muestra callbacks «[desconocido]» | La sesión de tracing empezó después que los nodos | Usa la acción `Trace` al principio del launch o arranca `ros2 trace` antes |
| `trace_callbacks` falla con `TypeError: unhashable type: 'Series'` | La traza contiene otros procesos con nodos o timers en las mismas direcciones de memoria | Filtra por proceso (`--procname-prefix`) o graba con un filtro de LTTng |
| La traza es enorme y tiene procesos ajenos | La sesión de usuario recoge todos los procesos | Filtra por `procname`/`vpid` y traza solo unos segundos |
| Los resultados del contenedor son de root | Docker ejecuta como root por defecto | `docker run --user "$(id -u):$(id -g)" -e HOME=/tmp ...` |
| El experimento da otros números meses después | La etiqueta `ros:rolling` apunta a otra imagen | Fija la base por digest (`ros@sha256:...`) |
| Al recortar un bag desaparece `/tf_static` | Se publica una sola vez, antes del instante de corte | Extrae `/tf_static` aparte y fusiónalo (ver el ejercicio 3) |

## 6. Ejercicios

Las soluciones están en [soluciones/3_10_rendimiento_reproducibilidad.md](soluciones/3_10_rendimiento_reproducibilidad.md).

**Ejercicio 1: medir latencias.** Con los nodos del ejemplo, mide el RTT con mensajes de 4 MB a 100 Hz en tres configuraciones de QoS: `reliable` con `depth` 10, `best_effort` con `depth` 10 y `reliable` con `depth` 1. Mide también un ping en C++ contra un pong en Python con 1 KB. Resume los resultados en una tabla con `latency_report`. ¿Qué configuración pierde más mensajes? ¿Cuál tiene la peor cola? ¿Qué parte del RTT del experimento mixto atribuirías al pong en Python?

<details><summary>Pista</summary>

Usa `csv_path:=` con un nombre distinto en cada experimento y pásalos todos a `latency_report`. Para mezclar lenguajes, lanza los dos nodos con `ros2 run` en dos terminales (el pong primero). Las pérdidas salen en la línea `RESULTADO`.

</details>

[Ver solución](soluciones/3_10_rendimiento_reproducibilidad.md#ejercicio-1)

**Ejercicio 2: contenedor + CI.** Escribe un `Dockerfile` que construya **solo** el paquete `m3_10_performance_cpp` sobre una imagen `ros:rolling` **fijada por digest**, con las dependencias instaladas por rosdep, y que ejecute el experimento por defecto dejando el CSV en un volumen `/results`. Compara el resultado dentro y fuera del contenedor. Después, escribe un workflow de GitHub Actions que compile y pruebe los paquetes `m3_10_*` en Ubuntu 26.04 y guarde como artefacto el CSV de un experimento corto.

<details><summary>Pista</summary>

El digest de la imagen local sale de `docker image inspect ros:rolling --format '{{index .RepoDigests 0}}'`. Usa `ros2_ws/src` como contexto de construcción y copia solo la carpeta del paquete. Para el CI, `ros-tooling/setup-ros` y `ros-tooling/action-ros-ci` con `target-ros2-distro: rolling` y un contenedor `ubuntu:resolute`; fija las versiones de las acciones.

</details>

[Ver solución](soluciones/3_10_rendimiento_reproducibilidad.md#ejercicio-2)

**Ejercicio 3: publicar un dataset.** Graba 30 s del robot de la fase 2 moviéndose en Gazebo (`/scan`, `/odom`, `/tf`, `/tf_static`, `/imu`, `/joint_states` y `/clock`) y prepáralo para publicarlo: quita los 5 primeros segundos, comprímelo, añade metadatos (nombre, versión, robot, licencia) dentro del propio bag, calcula sumas SHA-256 y escribe la ficha del dataset. Comprueba al final que, reproduciéndolo, `tf2_echo odom laser_link` funciona.

<details><summary>Pista</summary>

Todo se hace con `ros2 bag convert` y dos YAML: uno de entrada (`input_bags`, con `start_time_ns`) y otro de salida (`output_bags`, con `storage_preset_profile: zstd_small` y `custom_data`). Antes de dar por bueno el resultado, compara `ros2 bag info` del original y del recortado topic por topic: falta algo importante. Y piensa en qué reloj llevan las cabeceras de una simulación antes de decidir qué hacer con `/clock`.

</details>

[Ver solución](soluciones/3_10_rendimiento_reproducibilidad.md#ejercicio-3)

**Ejercicio 4 (reto abierto): ¿dónde se va el tiempo?** Con la traza de `trace_latency.launch.py`, explica de dónde salen los milisegundos del RTT con 1 MB: ¿cuánto duran los callbacks del ping y del pong y cuánto es «tiempo en el middleware»? Después, intenta bajar el RTT de 1 MB con lo que quieras y demuéstralo con datos: poner ping y pong en el mismo proceso con comunicación intra-proceso ([módulo 2.7](../fase2_intermedio/2_7_componentes.md)), cambiar de RMW, usar mensajes prestados (*loaned messages*), cambiar de executor ([módulo 2.5](../fase2_intermedio/2_5_executors.md))...

<details><summary>Pista</summary>

Resta a cada RTT la duración de los callbacks implicados: lo que queda es serialización, transporte y espera en colas. Con `tracetools_analysis` también puedes cruzar `rclcpp_publish` y `callback_start` de la suscripción por la dirección del mensaje. Para cada cambio, mide al menos 2000 muestras y compara las CDF, no solo la media.

</details>

[Ver solución](soluciones/3_10_rendimiento_reproducibilidad.md#ejercicio-4)

## 7. Resumen

- La latencia se mide extremo a extremo con un ping-pong: la hora de envío en `header.stamp` y el RTT con un solo reloj.
- Se informa con media, **p50, p95, p99 y máximo**, tras descartar un calentamiento: la media sola esconde los picos que causan los tirones.
- En el equipo de referencia, con 1 KB, C++ tiene un RTT tres veces menor que Python; con 1 MB la diferencia se reduce porque domina la copia de datos.
- Con mensajes grandes, el QoS decide qué se sacrifica: `reliable` con cola corta pierde y tiene cola larga; `best_effort` pierde más pero mantiene la latencia baja.
- `ros2_tracing` registra con LTTng eventos de rclcpp, rcl y el RMW sin coste cuando no se usa; `tracetools_analysis` calcula la duración de cada callback.
- Un experimento reproducible tiene el entorno en un contenedor con la base fijada por digest, los parámetros versionados y un CI que lo comprueba en cada cambio.
- Un dataset publicable es un bag recortado, comprimido, con metadatos, sumas SHA-256 y una ficha que explica cómo se obtuvo y cómo reproducirlo.

## 8. Para saber más

- [Tracing: trazar y analizar una aplicación con ros2_tracing](https://docs.ros.org/en/rolling/Developer-Tools/Introspection-and-analysis/Tracing/ROS2-Tracing-Trace-and-Analyze.html)
- [ros2_tracing (código y documentación)](https://github.com/ros2/ros2_tracing)
- [tracetools_analysis](https://github.com/ros-tracing/tracetools_analysis)
- [Documentación de LTTng](https://lttng.org/docs/)
- [Configuración de calidad de servicio (QoS)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html)
- [Comunicación intra-proceso](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/intra-process/Intra-Process-Communication.html)
- [Mensajes prestados (zero-copy)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Configure-ZeroCopy-loaned-messages.html)
- [Programación en tiempo real](https://docs.ros.org/en/rolling/Capabilities/Motion-planning/Real-Time-Programming.html)
- [ROS 2 con VS Code y Docker](https://docs.ros.org/en/rolling/Developer-Tools/Build/Setup-ROS-2-with-VSCode-and-Docker-Container.html)
- [Dos nodos en uno o varios contenedores Docker](https://docs.ros.org/en/rolling/Developer-Tools/Build/Run-2-nodes-in-single-or-separate-docker-containers.html)
- [Grabar y reproducir datos (rosbag2)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html)
- [rosbag2: `ros2 bag convert` y opciones de grabación](https://github.com/ros2/rosbag2)
- [Imagen oficial de ROS en Docker Hub](https://hub.docker.com/_/ros)
- [setup-ros](https://github.com/ros-tooling/setup-ros) y [action-ros-ci](https://github.com/ros-tooling/action-ros-ci)

[⬅ Anterior](3_9_distribuido_microros.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](proyecto_final.md)
