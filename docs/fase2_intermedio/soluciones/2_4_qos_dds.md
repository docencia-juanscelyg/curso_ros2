# Soluciones · 2.4 Calidad de servicio (QoS) y DDS

[⬅ Volver al módulo 2.4](../2_4_qos_dds.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia; las marcas de tiempo y algunos valores cambiarán en el tuyo.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Diagnosticar una incompatibilidad.**

```bash
ros2 run m2_4_qos_py qos_talker --ros-args -p reliability:=best_effort   # terminal 1
ros2 run m2_4_qos_cpp qos_listener                                       # terminal 2
```

El listener no recibe nada (`Recibidos 0`). Si tus nodos no tuvieran callbacks de eventos, no habría ninguna otra pista en su salida. Primer paso: ¿existen los dos extremos?

```bash
ros2 topic info -v /qos_chatter
```

```text
Type: std_msgs/msg/String

Publisher count: 1

Node name: qos_talker
Node namespace: /
Topic type: std_msgs/msg/String
Topic type hash: RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18
Endpoint type: PUBLISHER
GID: 01.10.a1.1b.ef.f6.f5.58.47.b1.cf.87.00.00.28.03
QoS profile:
  Reliability: BEST_EFFORT
  History (Depth): KEEP_LAST (10)
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite

Subscription count: 1

Node name: qos_listener
Node namespace: /
Topic type: std_msgs/msg/String
Topic type hash: RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18
Endpoint type: SUBSCRIPTION
GID: 01.10.26.5e.55.dd.d6.f1.80.75.c4.8d.00.00.28.04
QoS profile:
  Reliability: RELIABLE
  History (Depth): KEEP_LAST (10)
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite
```

Mismo tipo (y mismo *hash* de tipo), un publicador y un suscriptor… pero el suscriptor **pide** `RELIABLE` y el publicador solo **ofrece** `BEST_EFFORT`. Lo confirma `ros2 topic echo` si le pedimos lo mismo que el listener:

```bash
ros2 topic echo --qos-reliability reliable /qos_chatter std_msgs/msg/String
```

```text
[WARN] [1797718838.659432737] [_ros2cli_354729]: New publisher discovered on topic '/qos_chatter', offering incompatible QoS. No messages will be received from it. Last incompatible policy: RELIABILITY
```

Sin la opción, `echo` adapta su QoS al publicador y sí recibe:

```bash
ros2 topic echo /qos_chatter std_msgs/msg/String
```

```text
data: '77:'
---
data: '78:'
---
```

Nuestros nodos, además, tienen callbacks de eventos y lo dicen explícitamente:

```text
[WARN] [1797718173.753976333] [qos_talker]: QoS incompatible con un suscriptor: política RELIABILITY (total: 1)
[WARN] [1797718173.750236819] [qos_listener]: QoS incompatible con un publicador: política RELIABILITY (total: 1)
```

**Dos formas de arreglarlo:**

1. **Bajar lo que pide el suscriptor:** `qos_listener --ros-args -p reliability:=best_effort`. Es lo correcto si el dato es de un sensor (perder alguno no importa) y no controlas el publicador. Un suscriptor `BEST_EFFORT` además es compatible con publicadores de los dos tipos.
2. **Subir lo que ofrece el publicador:** quitar `-p reliability:=best_effort` del talker. Es lo correcto si el dato no debe perderse; afecta a **todos** sus suscriptores (y a la red).

**Segunda parte: durabilidad.**

```bash
ros2 run m2_4_qos_cpp qos_talker                                                # terminal 1
ros2 run m2_4_qos_py qos_listener --ros-args -p durability:=transient_local     # terminal 2
```

```text
[INFO] [1797719102.214730033] [qos_talker]: Publicando en /qos_chatter con RELIABLE, VOLATILE, KEEP_LAST(10) a 10.0 Hz (relleno: 0 bytes)
[WARN] [1797719102.461288446] [qos_talker]: QoS incompatible con un suscriptor: política DURABILITY (total: 1)
```

```text
[INFO] [1797719102.465097793] [qos_listener]: Escuchando /qos_chatter con RELIABLE, TRANSIENT_LOCAL, KEEP_LAST(10) (procesado simulado: 0 ms)
[WARN] [1797719102.465442935] [qos_listener]: QoS incompatible con un publicador: política DURABILITY (total: 1)
[INFO] [1797719104.462152968] [qos_listener]: Recibidos 0, perdidos 0 (último: 0)
```

Ahora falla **`DURABILITY`**: el suscriptor pide que le guarden los mensajes anteriores (`TRANSIENT_LOCAL`) y el publicador no los guarda (`VOLATILE`).

Si el publicador también es `TRANSIENT_LOCAL`, se conectan, y el listener que llega 3 s tarde recibe de golpe los 10 últimos mensajes guardados (`depth` 10) y luego los nuevos:

```bash
ros2 run m2_4_qos_py qos_talker --ros-args -p durability:=transient_local        # terminal 1
ros2 run m2_4_qos_cpp qos_listener --ros-args -p durability:=transient_local     # terminal 2, 3 s después
```

```text
[INFO] [1797719112.232727059] [qos_listener]: Escuchando /qos_chatter con RELIABLE, TRANSIENT_LOCAL, KEEP_LAST(10) (procesado simulado: 0 ms)
[INFO] [1797719114.233003084] [qos_listener]: Recibidos 30, perdidos 0 (último: 47)
```

30 mensajes recibidos con el último en el 47: el primero fue el 18. Al conectarse, el talker iba por el 27 y entregó los 10 guardados (del 18 al 27).

## Ejercicio 2

**Mapa *transient local* con un suscriptor tardío.**

Paquetes: [`soluciones/m2_4_ej2_map_listener_py`](../../../ros2_ws/src/soluciones/m2_4_ej2_map_listener_py/) y [`soluciones/m2_4_ej2_map_listener_cpp`](../../../ros2_ws/src/soluciones/m2_4_ej2_map_listener_cpp/), con el nodo `map_listener` (parámetros `durability`, `transient_local` por defecto, y `timeout_s`, 3.0).

Lo esencial (Python):

```python
# Mismo perfil que el publicador salvo la durabilidad, que es lo que comparamos.
qos = QoSProfile(
    depth=1, reliability=ReliabilityPolicy.RELIABLE,
    durability=DURABILITY[durability])
self.subscription_ = self.create_subscription(
    OccupancyGrid, '/map', self.map_callback, qos)
# Timer de un solo disparo: rclpy no tiene "one-shot", así que el callback
# lo cancela la primera vez que se ejecuta.
self.timeout_timer_ = self.create_timer(timeout_s, self.on_timeout)

def on_timeout(self) -> None:
    self.timeout_timer_.cancel()
    if not self.received_:
        # ERROR TÍPICO: pensar que el publicador no funciona. Con VOLATILE,
        # solo llegan los mensajes publicados DESPUÉS de suscribirse.
        self.get_logger().warning(
            f'Sin mapa tras {self.timeout_s_:.1f} s: ¿llegaste tarde con VOLATILE?')
```

En C++, el perfil se construye con `rclcpp::QoS(rclcpp::KeepLast(1)).reliable()` y después `.transient_local()` o `.durability_volatile()`, y las celdas ocupadas se cuentan con `std::count(msg.data.begin(), msg.data.end(), 100)`.

**Prueba.** El publicador arranca primero; los listeners, unos segundos después:

```bash
ros2 run m2_4_qos_cpp map_publisher                                                    # terminal 1
ros2 run m2_4_ej2_map_listener_py map_listener                                         # terminal 2
ros2 run m2_4_ej2_map_listener_py map_listener --ros-args -p durability:=volatile
ros2 run m2_4_ej2_map_listener_cpp map_listener
ros2 run m2_4_ej2_map_listener_cpp map_listener --ros-args -p durability:=volatile
```

```text
[INFO] [1797718359.207132269] [map_publisher]: Mapa publicado una vez en /map: 20x20 celdas de 0.10 m (85 ocupadas), TRANSIENT_LOCAL
```

Python, `transient_local` y después `volatile`:

```text
[INFO] [1797718362.596870492] [map_listener]: Esperando /map con durabilidad TRANSIENT_LOCAL
[INFO] [1797718362.597501204] [map_listener]: Mapa recibido: 20x20 celdas de 0.10 m, 85 ocupadas (frame 'map')
```

```text
[INFO] [1797718368.831471116] [map_listener]: Esperando /map con durabilidad VOLATILE
[WARN] [1797718371.827620972] [map_listener]: Sin mapa tras 3.0 s: ¿llegaste tarde con VOLATILE?
```

C++, igual:

```text
[INFO] [1797718374.714379582] [map_listener]: Esperando /map con durabilidad TRANSIENT_LOCAL
[INFO] [1797718374.715803698] [map_listener]: Mapa recibido: 20x20 celdas de 0.10 m, 85 ocupadas (frame 'map')
```

```text
[INFO] [1797718381.021380877] [map_listener]: Esperando /map con durabilidad VOLATILE
[WARN] [1797718384.021755506] [map_listener]: Sin mapa tras 3.0 s: ¿llegaste tarde con VOLATILE?
```

Con `TRANSIENT_LOCAL`, el mapa llega **en menos de 2 ms** tras suscribirse, aunque se publicó 3 s antes. Las 85 celdas ocupadas son el borde (4 × 20 − 4 = 76) más el bloque central de 3 x 3 (9).

Lo mismo con `ros2 topic echo`, forzando `VOLATILE`: no recibe nada y `timeout` lo corta (código de salida 124):

```bash
timeout 5 ros2 topic echo --once --qos-durability volatile /map nav_msgs/msg/OccupancyGrid --field info.width; echo "código: $?"
```

```text
código: 124
```

Importante: los dos casos son **compatibles** (un suscriptor `VOLATILE` puede conectarse a un publicador `TRANSIENT_LOCAL`); simplemente el `VOLATILE` no recibe lo publicado antes. Si lo dejas en marcha y reinicias `map_publisher`, el listener `VOLATILE` sí recibe el mapa nuevo.

## Ejercicio 3

**Best effort frente a reliable: experimento reproducible.**

**Diseño.** Cada medida sigue el mismo guion: arrancar `qos_talker`, esperar 1 s, arrancar `qos_listener`, esperar 11 s, parar los dos (Ctrl+C) y anotar el último resumen del listener (`Recibidos R, perdidos L`). Las pérdidas se cuentan con los huecos en la numeración desde el primer mensaje recibido. Se usan los nodos de C++ para que el propio listener no sea el cuello de botella. Un guion para lanzar una medida:

```bash
ros2 run m2_4_qos_cpp qos_talker --ros-args <parámetros del talker> &
sleep 1
timeout -s INT 11 ros2 run m2_4_qos_cpp qos_listener --ros-args <parámetros del listener>
kill -INT %1
```

**Causa 1: consumidor lento.** Talker a 1000 Hz con mensajes pequeños; listener con `process_ms:=2.0` (no puede procesar más de ~500 mensajes por segundo). Cyclone DDS:

| Caso | Talker | Listener | Resultado del listener |
|---|---|---|---|
| A | `rate_hz:=1000.0` | `process_ms:=2.0` | `Recibidos 4741, perdidos 5198 (último: 10968)` |
| B | `rate_hz:=1000.0 reliability:=best_effort` | `process_ms:=2.0 reliability:=best_effort` | `Recibidos 4761, perdidos 5212 (último: 10955)` |
| C | `rate_hz:=1000.0 history:=keep_all` | `process_ms:=2.0 history:=keep_all` | `Recibidos 4712, perdidos 0 (último: 5711)` |
| D | `rate_hz:=1000.0` | (sin procesado lento) | `Recibidos 9979, perdidos 0 (último: 10952)` |

- **A y B pierden lo mismo (~52 %)**: la pérdida no está en la red, sino en la **cola del suscriptor** (`KEEP_LAST(10)`), que se llena y descarta. Aquí `RELIABLE` no ayuda.
- **C no pierde nada**, pero mira `último: 5711` frente a los ~11000 publicados: el listener va **5 s por detrás** y el retraso crece cada segundo, igual que la memoria ocupada por la cola. `KEEP_ALL` solo tiene sentido si el consumidor es, en media, más rápido que el productor.
- **D** confirma que, sin consumidor lento, no se pierde nada.

**Causa 2: mensajes muy grandes.** Talker a 100 Hz con `payload_size:=4000000` (4 MB por mensaje, 400 MB/s); listener sin procesado lento. Tres repeticiones con Cyclone DDS:

| Repetición | `BEST_EFFORT` | `RELIABLE` + `KEEP_LAST(10)` | `RELIABLE` + `KEEP_ALL` |
|---|---|---|---|
| 1 | Recibidos 983, perdidos 17 | Recibidos 983, perdidos 16 | Recibidos 917, perdidos 0 |
| 2 | Recibidos 939, perdidos 49 | Recibidos 990, perdidos 10 | Recibidos 999, perdidos 0 |
| 3 | Recibidos 970, perdidos 30 | Recibidos 1000, perdidos 0 | Recibidos 956, perdidos 0 |
| **Pérdida media** | **≈ 3.2 %** | **≈ 0.9 %** | **0 %** |

Y dos repeticiones con Fast DDS (`RMW_IMPLEMENTATION=rmw_fastrtps_cpp` en las dos terminales):

| Repetición | `BEST_EFFORT` | `RELIABLE` + `KEEP_LAST(10)` | `RELIABLE` + `KEEP_ALL` |
|---|---|---|---|
| 1 | Recibidos 14 (el middleware informa de 990 perdidos) | Recibidos 991, perdidos 1 | Recibidos 998, perdidos 0 |
| 2 | Recibidos 7 (el middleware informa de 997 perdidos) | Recibidos 840, perdidos 148 | Recibidos 998, perdidos 0 |

Con Fast DDS, el listener escribe además el evento `message_lost`, que con Cyclone DDS no llegó a dispararse:

```text
[WARN] [1797719722.795685865] [qos_listener]: El middleware informa de mensajes perdidos (total: 1002)
```

(Con `BEST_EFFORT` y Fast DDS, el contador del listener se queda corto, `perdidos 234`, porque solo cuenta los huecos entre los pocos mensajes que llegaron; el del middleware es el fiable.)

**Conclusiones:**

- `BEST_EFFORT` pierde mensajes cuando la red o los búferes no dan abasto: un mensaje grande se divide en muchos fragmentos y basta con perder uno para perder el mensaje entero. El efecto depende mucho del middleware: un 3 % con Cyclone DDS y casi el 100 % con Fast DDS en esta máquina.
- `RELIABLE` reenvía los fragmentos perdidos, pero **con `KEEP_LAST` todavía puede perder**: si los reenvíos tardan y llegan mensajes nuevos, el historial de `depth` mensajes se sobrescribe antes de completar la entrega.
- `RELIABLE` + `KEEP_ALL` no perdió ningún mensaje en ningún caso, a cambio de retraso y memoria.
- Con mensajes moderados (`payload_size:=50000` a 100 Hz, 5 MB/s), ni siquiera `BEST_EFFORT` con Fast DDS perdió un solo mensaje (`Recibidos 990, perdidos 0`) en una sola máquina: para ver pérdidas hay que forzar la carga o usar una red real (WiFi).
- Los números exactos cambian con la máquina, la carga y el búfer de red (`net.core.rmem_max`; Cyclone DDS avisa si es pequeño). Lo reproducible son las **tendencias**; por eso conviene repetir cada medida y dar la media.

## Ejercicio 4

**Reto: vigilante con *deadline*.** Una posible solución, en [`soluciones/m2_4_ej4_deadline_monitor_py`](../../../ros2_ws/src/soluciones/m2_4_ej4_deadline_monitor_py/) y [`soluciones/m2_4_ej4_deadline_monitor_cpp`](../../../ros2_ws/src/soluciones/m2_4_ej4_deadline_monitor_cpp/), nodo `deadline_monitor` con el parámetro `deadline_ms` (500).

```mermaid
stateDiagram-v2
    [*] --> RECIBIENDO
    RECIBIENDO --> SILENCIO: evento deadline<br/>(más de deadline_ms sin mensajes)
    SILENCIO --> SILENCIO: más eventos deadline (no se repite el aviso)
    SILENCIO --> RECIBIENDO: llega un mensaje
```

Lo esencial (Python):

```python
qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
qos.deadline = Duration(nanoseconds=self.deadline_ms_ * 1_000_000)
events = SubscriptionEventCallbacks(
    deadline=self.on_deadline_missed,
    incompatible_qos=self.on_incompatible_qos)

def on_deadline_missed(self, info: QoSRequestedDeadlineMissedInfo) -> None:
    # El evento se repite en cada periodo de silencio: avisamos solo al empezar.
    if not self.silent_:
        self.silent_ = True
        self.get_logger().warning(
            f'Plazo incumplido: más de {self.deadline_ms_} ms sin mensajes '
            f'(plazos incumplidos en total: {info.total_count})')
```

En C++, `qos.deadline(std::chrono::milliseconds(deadline_ms_))` y `options.event_callbacks.deadline_callback = [this](rclcpp::QOSDeadlineRequestedInfo & info) {...}`.

**Prueba.** El publicador debe **ofrecer** un *deadline* igual o menor que el pedido:

```bash
ros2 run m2_4_qos_py qos_talker --ros-args -p deadline_ms:=200      # terminal 1
ros2 run m2_4_ej4_deadline_monitor_py deadline_monitor              # terminal 2
# En la terminal 1: Ctrl+Z (congela el talker), espera unos segundos y escribe fg
```

```text
[INFO] [1797718396.168370864] [qos_talker]: Publicando en /qos_chatter con RELIABLE, VOLATILE, KEEP_LAST(10), DEADLINE(200 ms) a 10.0 Hz (relleno: 0 bytes)
```

```text
[INFO] [1797718396.128755377] [deadline_monitor]: Vigilando /qos_chatter: aviso si pasan más de 500 ms sin mensajes
[WARN] [1797718399.965037421] [deadline_monitor]: Plazo incumplido: más de 500 ms sin mensajes (plazos incumplidos en total: 1)
[INFO] [1797718402.060899090] [deadline_monitor]: Vuelven a llegar mensajes (secuencia 34)
```

La versión de C++ (con el `qos_talker` de C++) da la misma salida:

```text
[INFO] [1797718407.376340042] [deadline_monitor]: Vigilando /qos_chatter: aviso si pasan más de 500 ms sin mensajes
[WARN] [1797718411.571759428] [deadline_monitor]: Plazo incumplido: más de 500 ms sin mensajes (plazos incumplidos en total: 1)
[INFO] [1797718413.610780263] [deadline_monitor]: Vuelven a llegar mensajes (secuencia 38)
```

**Si el publicador no ofrece *deadline*** (un `qos_talker` normal), no se conectan: un *deadline* no especificado cuenta como infinito, y es mayor que los 500 ms pedidos:

```text
[WARN] [1797718419.146640463] [qos_talker]: QoS incompatible con un suscriptor: política DEADLINE (total: 1)
```

```text
[WARN] [1797718419.143137449] [deadline_monitor]: QoS incompatible con un publicador: política DEADLINE. El publicador debe ofrecer deadline_ms <= 500
```

Es la principal pega de *deadline*: obliga a cambiar el QoS del publicador. Si no puedes, la alternativa es un timer propio que compruebe cuánto hace que llegó el último mensaje (como el `scan_timeout` de `safety_stop` en el módulo 2.3).

Ideas para ampliarlo: publicar el estado en `/diagnostics` (`diagnostic_msgs/msg/DiagnosticArray`), vigilar varios topics con un parámetro de lista, o probar la política *liveliness* con `MANUAL_BY_TOPIC`.

## Para saber más

- [Referencias del módulo «2.4 Calidad de servicio (QoS) y DDS»](../2_4_qos_dds.md#8-para-saber-más)
- [Calidad de servicio (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html)
- [QoS en redes con pérdidas (tutorial)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/Working-with-topics/Quality-of-Service.html)

[⬅ Volver al módulo 2.4](../2_4_qos_dds.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)
