# Soluciones · 1.6 Acciones

[⬅ Volver al módulo 1.6](../1_6_acciones.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia; las marcas de tiempo, los identificadores y los recuentos cambiarán en el tuyo.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Cuenta atrás con feedback.**

La interfaz está en el paquete de interfaces de las soluciones, [`soluciones_interfaces/action/Countdown.action`](../../../ros2_ws/src/soluciones/soluciones_interfaces/action/Countdown.action):

```text
int32 start_from            # número desde el que contar (> 0)
float32 period              # segundos entre números
---
bool completed              # false si se canceló
int32 last_value            # último número enviado
---
int32 current_value         # número actual
```

Código:

| | Python | C++ |
|---|---|---|
| Paquete | [`m1_6_ej1_countdown_py`](../../../ros2_ws/src/soluciones/m1_6_ej1_countdown_py/) | [`m1_6_ej1_countdown_cpp`](../../../ros2_ws/src/soluciones/m1_6_ej1_countdown_cpp/) |
| Servidor | [`countdown_server.py`](../../../ros2_ws/src/soluciones/m1_6_ej1_countdown_py/m1_6_ej1_countdown_py/countdown_server.py) | [`countdown_server.cpp`](../../../ros2_ws/src/soluciones/m1_6_ej1_countdown_cpp/src/countdown_server.cpp) |
| Cliente | [`countdown_client.py`](../../../ros2_ws/src/soluciones/m1_6_ej1_countdown_py/m1_6_ej1_countdown_py/countdown_client.py) | [`countdown_client.cpp`](../../../ros2_ws/src/soluciones/m1_6_ej1_countdown_cpp/src/countdown_client.cpp) |

Claves de la solución:

- Es el mismo esquema que `battery_charger`: `goal_callback` rechaza `start_from <= 0`, `cancel_callback` acepta y el bucle de `execute` comprueba la cancelación antes de cada número y después de cada espera.
- Si `period <= 0`, el servidor usa 1 s.
- Python: `MultiThreadedExecutor` + `ReentrantCallbackGroup`. C++: `execute` en un `std::thread` lanzado desde `handle_accepted`.
- El resultado indica si se completó (`completed`) y el último número enviado, útil al cancelar.

Compilar y probar (servidor C++, cliente Python):

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to m1_6_ej1_countdown_py m1_6_ej1_countdown_cpp
source install/setup.bash
ros2 run m1_6_ej1_countdown_cpp countdown_server        # terminal 1
ros2 run m1_6_ej1_countdown_py countdown_client 3 0.5   # terminal 2
ros2 run m1_6_ej1_countdown_py countdown_client 0
```

```text
[INFO] [1797711621.241121779] [countdown_client]: Feedback: 3
[INFO] [1797711621.739572419] [countdown_client]: Feedback: 2
[INFO] [1797711622.239640341] [countdown_client]: Feedback: 1
[INFO] [1797711622.740471727] [countdown_client]: Feedback: 0
[INFO] [1797711622.742299993] [countdown_client]: Resultado: completed=True, last_value=0
[WARN] [1797711623.496036147] [countdown_client]: Objetivo RECHAZADO
```

En el servidor:

```text
[INFO] [1797711618.977362701] [countdown_server]: Acción /countdown lista.
[INFO] [1797711621.237398129] [countdown_server]: Cuenta atrás desde 3 (cada 0.5 s)
[INFO] [1797711621.237524190] [countdown_server]: 3...
[INFO] [1797711621.737968644] [countdown_server]: 2...
[INFO] [1797711622.238333674] [countdown_server]: 1...
[INFO] [1797711622.738938746] [countdown_server]: 0...
[WARN] [1797711623.492485273] [countdown_server]: Objetivo rechazado: start_from=0 <= 0
```

Para probar la cancelación, lanza una cuenta larga desde la CLI y pulsa Ctrl+C:

```bash
ros2 action send_goal --feedback /countdown soluciones_interfaces/action/Countdown "{start_from: 20, period: 1.0}"
```

## Ejercicio 2

**Cancelar `/turtle1/rotate_absolute` desde la terminal.**

```bash
ros2 run turtlesim turtlesim_node                 # terminal 1
ros2 action list -t                               # terminal 2
```

```text
/turtle1/rotate_absolute [turtlesim_msgs/action/RotateAbsolute]
```

```bash
ros2 interface show turtlesim_msgs/action/RotateAbsolute
```

```text
# The desired heading in radians
float32 theta
---
# The angular displacement in radians to the starting position
float32 delta
---
# The remaining rotation in radians
float32 remaining
```

La tortuga arranca mirando a 0 rad; un objetivo de 3 rad da tiempo de sobra para cancelar.

### Forma 1: Ctrl+C en `send_goal`

```bash
ros2 action send_goal --feedback /turtle1/rotate_absolute turtlesim_msgs/action/RotateAbsolute "{theta: 3.0}"
```

Mientras salen los mensajes de feedback, pulsa **Ctrl+C**. La herramienta escribe `Canceling goal...` y pide la cancelación antes de salir, y turtlesim registra:

```text
[INFO] [...] [turtlesim]: Rotation goal canceled
```

> **Nota (Rolling):** tras `Canceling goal...`, la versión de `ros2 action send_goal` de Rolling muestra además un error `Executor is already spinning` y sale con código 1. La cancelación se produce igualmente (lo confirma el log de turtlesim), pero la herramienta no llega a imprimir el resultado. Si quieres ver el resultado, usa la forma 2.

### Forma 2: llamar al servicio oculto `cancel_goal`

Lanza el objetivo en una terminal y, desde otra, cancela:

```bash
ros2 action send_goal --feedback /turtle1/rotate_absolute turtlesim_msgs/action/RotateAbsolute "{theta: 3.0}"   # terminal 2
ros2 service call /turtle1/rotate_absolute/_action/cancel_goal action_msgs/srv/CancelGoal "{}"                 # terminal 3
```

La petición vacía deja el UUID a cero y el tiempo a cero, lo que significa «cancela **todos** los objetivos» ([`action_msgs/srv/CancelGoal`](https://index.ros.org/p/action_msgs/)). La respuesta:

```text
response:
action_msgs.srv.CancelGoal_Response(return_code=0, goals_canceling=[action_msgs.msg.GoalInfo(goal_id=unique_identifier_msgs.msg.UUID(uuid=array([200, 228, 253, 184, 225,  84,  70,  31, 191, 103, 138,   2, 110,
        92, 125, 143], dtype=uint8)), stamp=builtin_interfaces.msg.Time(sec=1797711629, nanosec=38773620))])
```

`return_code=0` (`ERROR_NONE`) indica que la cancelación se aceptó, y `goals_canceling` lista el objetivo afectado: su UUID coincide con el `Goal accepted with ID: c8e4fdb8...` que mostró `send_goal`. En la terminal de `send_goal`:

```text
Feedback:
    remaining: 0.48799991607666016

Result:
    delta: -2.51200008392334

Goal finished with status: CANCELED
```

**Qué devuelve el resultado al cancelar:** turtlesim rellena `delta` con el ángulo girado hasta el momento de la cancelación. En la ejecución de referencia, la tortuga había recorrido unos 2,51 rad de los 3 pedidos (quedaban 0,49); el signo de `delta` es el convenio que usa turtlesim. El estado final es `CANCELED`, no `SUCCEEDED`.

Para cancelar **un solo** objetivo habría que poner su UUID en `goal_info.goal_id.uuid`. Con un único cliente, la petición vacía es lo más práctico.

## Ejercicio 3

**Acción `GoTo(x, y)` para turtlesim.**

La interfaz ya existe en el paquete del curso, [`curso_interfaces/action/GoTo.action`](../../../ros2_ws/src/curso_interfaces/action/GoTo.action):

```text
float32 x                      # coordenada x destino (turtlesim: 0..11)
float32 y                      # coordenada y destino (turtlesim: 0..11)
---
bool success                   # true si llegó dentro de la tolerancia
float32 final_distance         # distancia final al objetivo
---
float32 distance_remaining     # distancia que queda hasta el objetivo
```

Código:

| | Python | C++ |
|---|---|---|
| Paquete | [`m1_6_ej3_goto_py`](../../../ros2_ws/src/soluciones/m1_6_ej3_goto_py/) | [`m1_6_ej3_goto_cpp`](../../../ros2_ws/src/soluciones/m1_6_ej3_goto_cpp/) |
| Servidor | [`goto_server.py`](../../../ros2_ws/src/soluciones/m1_6_ej3_goto_py/m1_6_ej3_goto_py/goto_server.py) | [`goto_server.cpp`](../../../ros2_ws/src/soluciones/m1_6_ej3_goto_cpp/src/goto_server.cpp) |

No hay cliente propio: se prueba con `ros2 action send_goal`, que ya muestra el feedback y el resultado.

```mermaid
flowchart LR
    CLI["ros2 action send_goal"] -->|"goal (x, y) / cancel"| A[["/goto"]]
    A --> G[goto_server]
    G -->|feedback: distance_remaining| CLI
    T[turtlesim] -->|"/turtle1/pose"| G
    G -->|"/turtle1/cmd_vel"| T
    class G,T,CLI rosnode
    class A action
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef action fill:#6a1b9a,stroke:#4a148c,color:#ffffff
```

### El controlador

En cada iteración (cada 0,1 s):

```python
dx, dy = gx - pose.x, gy - pose.y
dist = math.hypot(dx, dy)
...
angle_error = math.atan2(dy, dx) - pose.theta
angle_error = math.atan2(math.sin(angle_error), math.cos(angle_error))  # a [-π, π]
cmd = Twist()
cmd.angular.z = clamp(K_ANG * angle_error, MAX_ANG)
if abs(angle_error) < ANGLE_GATE:                 # solo avanza si ya mira hacia el objetivo
    cmd.linear.x = clamp(K_LIN * dist, MAX_LIN)
self.cmd_pub_.publish(cmd)
feedback.distance_remaining = dist
goal_handle.publish_feedback(feedback)
```

| Constante | Valor | Significado |
|---|---|---|
| `K_LIN` | 1,5 | Ganancia lineal (m/s por m de distancia) |
| `K_ANG` | 6,0 | Ganancia angular (rad/s por rad de error) |
| `MAX_LIN` / `MAX_ANG` | 2,0 / 3,0 | Límites de velocidad |
| `ANGLE_GATE` | 0,5 rad | Error angular máximo para avanzar |
| `TOLERANCE` | 0,1 | Distancia a la que se da por llegado |
| `TIMEOUT` | 60 s | Aborta si no llega |

Otras decisiones:

- **Rechazo:** `goal_callback` rechaza puntos fuera de `[0, 11.08]` (el tamaño de la ventana de turtlesim).
- **Cancelación:** el bucle comprueba `is_cancel_requested` / `is_canceling()` en cada iteración; al cancelar publica un `Twist` a cero (`stop()`) para que la tortuga no siga moviéndose con la última orden.
- **Sin pose:** si en 2 s no llega ningún mensaje de `/turtle1/pose` (turtlesim no está lanzado), aborta con un error.
- **Python:** la suscripción a `/turtle1/pose` debe ejecutarse **mientras** `execute_callback` está en su bucle. Por eso el nodo usa `MultiThreadedExecutor` y un `ReentrantCallbackGroup`, y protege la última pose con un `threading.Lock`. Con `rclpy.spin` (un hilo) el callback de la pose no se ejecutaría durante el bucle: la pose se quedaría congelada en el último valor y el controlador nunca llegaría (o abortaría por falta de pose si aún no había llegado ninguna).
- **C++:** `execute` va en su propio `std::thread`; la suscripción se sigue atendiendo en el executor normal y la pose se protege con un `std::mutex`.

### Prueba

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to m1_6_ej3_goto_py m1_6_ej3_goto_cpp
source install/setup.bash
ros2 run turtlesim turtlesim_node                 # terminal 1
ros2 run m1_6_ej3_goto_cpp goto_server            # terminal 2 (o m1_6_ej3_goto_py)
ros2 action send_goal --feedback /goto curso_interfaces/action/GoTo "{x: 2.0, y: 8.0}"   # terminal 3
```

```text
Waiting for an action server to become available...
Sending goal:
     x: 2.0
y: 8.0

Goal accepted with ID: 7b506374ffd34ad5912fedfe7e157d1e

Feedback:
    distance_remaining: 4.311941623687744
...

Feedback:
    distance_remaining: 0.11321225762367249

Result:
    success: true
final_distance: 0.09690967202186584

Goal finished with status: SUCCEEDED
```

En el servidor:

```text
[INFO] [1797711646.223211859] [goto_server]: Acción /goto lista.
[INFO] [1797711648.336072544] [goto_server]: Yendo a (2.00, 8.00)
[INFO] [1797711652.149151866] [goto_server]: Llegada a (2.08, 7.95)
```

Un punto fuera de la ventana:

```bash
ros2 action send_goal /goto curso_interfaces/action/GoTo "{x: 20.0, y: 1.0}"
```

```text
Goal was rejected.
```

```text
[WARN] [1797711652.765699246] [goto_server]: Objetivo (20.00, 1.00) rechazado: fuera de [0, 11.08]
```

Cancelación: envía un objetivo lejano (por ejemplo `{x: 9.0, y: 2.0}`) y cancélalo con Ctrl+C o con `ros2 service call /goto/_action/cancel_goal action_msgs/srv/CancelGoal "{}"`. La tortuga se detiene y el servidor escribe `Cancelado a <distancia> del objetivo` (en la ejecución de referencia, `Cancelado a 7.92 del objetivo`, con estado final CANCELED).

### Reto abierto: movimiento más suave

Algunas ideas, de menor a mayor esfuerzo:

- **Velocidad lineal ponderada por el error angular**, en lugar de la «puerta» de `ANGLE_GATE`: `v = K_LIN * dist * max(0, cos(angle_error))`. La tortuga empieza a avanzar mientras termina de girar y describe curvas en vez de «girar y luego avanzar».
- **Limitar la aceleración**: no cambiar la velocidad más de un Δ por iteración, para evitar arranques bruscos.
- **Término integral o derivativo** (PI/PD) si aparecen errores permanentes u oscilaciones.
- **Controladores de seguimiento de trayectorias** como *pure pursuit*, en el que se basa uno de los controladores de Nav2 ([fase 3](../../fase3_avanzado/README.md)).

## Para saber más

- [Referencias del módulo «1.6 Acciones»](../1_6_acciones.md#8-para-saber-más)
- [Acciones (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/About-Actions.html)
- [Entender las acciones con la CLI (turtlesim)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Understanding-ROS2-Actions/Understanding-ROS2-Actions.html)

[⬅ Volver al módulo 1.6](../1_6_acciones.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)
