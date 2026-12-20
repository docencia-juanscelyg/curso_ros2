# Soluciones · 1.8 Herramientas

[⬅ Volver al módulo 1.8](../1_8_herramientas.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Grabar un bag de turtlesim.**

```bash
# Terminal 1
ros2 run turtlesim turtlesim_node
# Terminal 2
ros2 bag record -o turtle_bag --topics /turtle1/pose /turtle1/cmd_vel
# Terminal 3: mueve la tortuga y, al acabar, Ctrl+C en la terminal 2
ros2 run turtlesim turtle_teleop_key
```

Para que este resultado sea reproducible, en el equipo de referencia la tortuga no se movió con el teclado sino con una orden conocida: 50 mensajes a 10 Hz, avanzando a 1 m/s y girando a 0,5 rad/s.

```bash
ros2 topic pub -r 10 -t 50 /turtle1/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 1.0}, angular: {z: 0.5}}"
```

```text
$ ros2 bag info turtle_bag
Files:             0_ex1_bag_2026_12_19-21_14_15.mcap
Bag size:          64.2 KiB
Storage id:        mcap
ROS Distro:        rolling
Duration:          11.824064162s
Start:             Dec 19 2026 21:14:15.236849983 (1797711255.236849983)
End:               Dec 19 2026 21:14:27.060914145 (1797711267.060914145)
Messages:          789
Topic information: Topic: /turtle1/cmd_vel | Type: geometry_msgs/msg/Twist | Count: 49 | Serialization Format: cdr
                   Topic: /turtle1/pose | Type: turtlesim_msgs/msg/Pose | Count: 740 | Serialization Format: cdr
Services:          0
Service information:
Actions:           0
Action information:
```

(El nombre del archivo `.mcap` es el del bag del equipo de referencia; en tu caso, empezará por `0_turtle_bag_`.)

Hay **49 `cmd_vel`, no 50**. El log del grabador explica por qué:

```text
[INFO] [1797711255.229036749] [rosbag2_recorder]: Subscribed to topic '/turtle1/pose'
...
[INFO] [1797711258.810877850] [rosbag2_recorder]: Subscribed to topic '/turtle1/cmd_vel'
```

`/turtle1/cmd_vel` no existía hasta que arrancó su publicador, y el grabador se suscribió al **descubrirlo**. El primer mensaje se publicó antes de que la suscripción estuviera lista y se perdió. turtlesim también es un suscriptor de `cmd_vel`, pero ya estaba conectado, así que la tortuga sí recibió los 50 mensajes.

**Reproducir solo las velocidades** en un turtlesim recién arrancado:

```bash
ros2 run turtlesim turtlesim_node                       # nuevo, tortuga en el centro
ros2 bag play turtle_bag --topics /turtle1/cmd_vel
ros2 topic echo --once /turtle1/pose                    # al terminar
```

Comparación real entre la última pose grabada y la obtenida en dos reproducciones:

| | x | y | theta |
|---|---|---|---|
| Última pose del bag (original) | 5.906 | 9.510 | 2.952 |
| Reproducción 1 | 6.015 | 9.486 | 2.896 |
| Reproducción 2 | 5.999 | 9.490 | 2.904 |

La tortuga dibuja **casi** la misma trayectoria, pero no exactamente la misma:

- **Falta el primer mensaje.** Son 0,1 s de movimiento a 0,5 rad/s: 0,05 rad menos de giro, justo la diferencia en `theta`.
- **El tiempo no es exacto.** turtlesim integra la velocidad con su propio temporizador, y los mensajes llegan con unos milisegundos de diferencia en cada ejecución. Por eso dos reproducciones tampoco coinciden entre sí. Reproducir **órdenes** en un sistema con estado acumula errores; reproducir **medidas** (la pose) no.

**¿Y si reproduces también `/turtle1/pose`?** La tortuga **no se mueve por ello**: turtlesim publica `/turtle1/pose`, pero no está suscrito a ese topic. En cambio, cualquier otro nodo suscrito a la pose recibiría **dos fuentes mezcladas**, la de turtlesim y la del bag, con saltos entre ellas. Por eso, al reproducir un bag, o se para la fuente original o se reproduce solo lo que no publica nadie más.

## Ejercicio 2

**`rqt_plot` de la pose.** No hace falta turtlesim: el bag publica la pose.

```bash
ros2 bag play -l turtle_bag --topics /turtle1/pose
ros2 run rqt_plot rqt_plot /turtle1/pose/x /turtle1/pose/y /turtle1/pose/theta
```

Cómo leer las curvas:

| Movimiento | `x` e `y` | `theta` |
|---|---|---|
| Parada | Horizontales | Horizontal |
| Avanzar en línea recta | Rectas con pendiente: la velocidad proyectada en cada eje (`v·cos θ`, `v·sin θ`) | Horizontal |
| Girar sin avanzar | Horizontales | Recta con pendiente (la velocidad angular). Al pasar de π salta a −π: turtlesim normaliza el ángulo a [−π, π] |
| Avanzar girando (el bag de referencia) | Trozos de seno y coseno: la tortuga describe un arco de circunferencia | Recta con pendiente 0,5 rad/s, de 0 a ≈ 2,95 rad |

En el bag de referencia también se ve que el movimiento dura **5,9 s**, no los 5 s de la orden: turtlesim mantiene la última velocidad durante 1 s si no recibe otra. Lo confirma el ejercicio 3.

Con `-l`, la gráfica se repite al volver a empezar el bag. Si el eje de tiempo se descoloca, pulsa el botón de autoescalado de rqt_plot.

![rqt_plot de x, y y theta de turtlesim](../assets/1_8_rqt_plot_pose.png)

## Ejercicio 3

**Distancia recorrida desde un bag.** Paquetes de solución:

- Python: [`soluciones/m1_8_ej3_distance_py`](../../../ros2_ws/src/soluciones/m1_8_ej3_distance_py/), con el programa en `m1_8_ej3_distance_py/bag_distance.py`.
- C++: [`soluciones/m1_8_ej3_distance_cpp`](../../../ros2_ws/src/soluciones/m1_8_ej3_distance_cpp/), con el programa en `src/bag_distance.cpp`.

Son `bag_stats` con otro tipo (`turtlesim_msgs/msg/Pose`) y otro cálculo. Por eso dependen de `turtlesim_msgs` en lugar de `sensor_msgs`.

```mermaid
flowchart LR
    B["turtle_bag/"] --> R["Lector con filtro<br/>/turtle1/pose"]
    R --> D["deserializar Pose"]
    D --> A{"¿hay pose<br/>anterior?"}
    A -->|no| F["guardar como primera"]
    A -->|sí| S["distancia += hypot(dx, dy)"]
    F --> P["prev = pose"]
    S --> P
    P --> R
    class B param
    class R,D,S,F,P rosnode
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
```

Núcleo en Python:

```python
while reader.has_next():
    _topic, data, recv_ns, _send_ns = reader.read_next_ext()
    pose = deserialize_message(data, Pose)
    if prev is not None:
        # turtlesim publica la pose ~62 veces por segundo: los tramos son muy
        # cortos y su suma aproxima muy bien la longitud de la trayectoria.
        distance += math.hypot(pose.x - prev.x, pose.y - prev.y)
    else:
        first = pose
        first_ns = recv_ns
    prev = last = pose
    last_ns = recv_ns
    count += 1
```

Núcleo en C++. `std::optional` hace el papel de `None`:

```cpp
std::optional<turtlesim_msgs::msg::Pose> first, prev;
while (reader.has_next()) {
  auto bag_msg = reader.read_next();
  rclcpp::SerializedMessage serialized(*bag_msg->serialized_data);
  turtlesim_msgs::msg::Pose pose;
  serialization.deserialize_message(&serialized, &pose);
  if (prev) {
    distance += std::hypot(pose.x - prev->x, pose.y - prev->y);
  } else {
    first = pose;
    first_ns = bag_msg->recv_timestamp;
  }
  prev = pose;
  last_ns = bag_msg->recv_timestamp;
  ++count;
}
```

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-select m1_8_ej3_distance_py m1_8_ej3_distance_cpp
source install/setup.bash
ros2 run m1_8_ej3_distance_py bag_distance turtle_bag
ros2 run m1_8_ej3_distance_cpp bag_distance turtle_bag
```

Salida real con el bag del ejercicio 1, idéntica en las dos versiones:

```text
Poses leídas: 740
Duración: 11.82 s
Distancia recorrida: 5.904
Desplazamiento en línea recta: 3.982
Velocidad media: 0.499 por segundo
```

**¿Cuadra el resultado?** La orden fueron 50 mensajes a 10 Hz, de modo que el último llega 4,9 s después del primero. Y turtlesim mantiene la última velocidad 1 s más, hasta que considera que ya no recibe órdenes. En total, 5,9 s a 1 m/s ≈ **5,9**: la medida coincide con la teoría. Otros detalles:

- El **desplazamiento** (3,98) es menor que la distancia porque la tortuga describe un arco: la cuerda es más corta que el arco.
- La **velocidad media** (0,499) es la mitad de 1 m/s porque la duración incluye los segundos en que la tortuga estaba parada, antes y después del movimiento. Detectar los tramos parados (velocidad < umbral) y excluirlos es una buena ampliación del reto.
- turtlesim no usa metros sino "unidades" de su mundo de 11×11. Por eso el programa no escribe unidades.

Con un topic que no está en el bag, las dos versiones avisan igual:

```text
$ ros2 run m1_8_ej3_distance_cpp bag_distance range_bag
/turtle1/pose no está en el bag o no es turtlesim_msgs/msg/Pose. Topics: ['/range']
[ros2run]: Process exited with failure 1
```

**Ideas para ampliar el reto:**

- Ángulo total girado: suma de las diferencias de `theta`, normalizadas a [−π, π] para no contar el salto de π a −π.
- Tiempo parado y en movimiento.
- Exportar la trayectoria a CSV para dibujarla fuera de ROS.
- Aceptar el topic como argumento (`--topic /turtle2/pose`). Ya está implementado: mira cómo.

## Para saber más

- [Referencias del módulo «1.8 Herramientas: CLI, rqt, RViz y rosbag2»](../1_8_herramientas.md#8-para-saber-más)
- [Herramientas de línea de comandos](https://docs.ros.org/en/rolling/Developer-Tools/Introspection-and-analysis/About-Command-Line-Tools.html)
- [Introspección y análisis](https://docs.ros.org/en/rolling/Developer-Tools/About-introspection-and-analysis.html)

[⬅ Volver al módulo 1.8](../1_8_herramientas.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)
