# Soluciones · P2 Proyecto: robot diferencial simulado

[⬅ Volver al proyecto P2](../proyecto_fase2.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Reconfigurar un nodo gestionado.** `ros2 param set` cambia el valor del parámetro, pero `collision_guard` solo lee sus parámetros en `on_configure`. Mientras no vuelva a pasar por esa transición, sigue usando los límites que copió al configurarse. Para aplicarlos sin reiniciar el launch, se recorre el ciclo de vida hasta `unconfigured` y de vuelta:

```mermaid
sequenceDiagram
    participant OP as operador
    participant CG as collision_guard
    OP->>CG: param set stop_distance 0.8
    Note over CG: el valor cambia,<br/>pero limits_ sigue a 0.45
    OP->>CG: deactivate
    Note over CG: publica 0 y para el timer → inactive
    OP->>CG: cleanup
    Note over CG: destruye publicador y suscripciones → unconfigured
    OP->>CG: configure
    Note over CG: lee stop_distance = 0.8 → inactive
    OP->>CG: activate
    Note over CG: vuelve a publicar → active
```

Prueba real con la versión Python (la de C++ lee los parámetros en el mismo `on_configure`). En cada tramo se avanzó 30 s a 0.5 m/s hacia el muro interior con `ros2 topic pub -r 10 /cmd_vel_in ...` y luego se leyó `odom`:

```bash
ros2 param set /collision_guard stop_distance 0.8
# ... avanzar hacia el muro ...
ros2 topic echo /odom --once --field pose.pose.position.x
# ... retroceder ...
ros2 lifecycle set /collision_guard deactivate
ros2 lifecycle set /collision_guard cleanup
ros2 lifecycle set /collision_guard configure
ros2 lifecycle set /collision_guard activate
# ... avanzar de nuevo hacia el muro ...
ros2 topic echo /odom --once --field pose.pose.position.x
```

```text
Set parameter successful
x tras avanzar: 3.845112588794108          ← se para igual que antes (0.45 m)
x tras retroceder: 1.6095125888125474
Transitioning successful                   (deactivate)
Transitioning successful                   (cleanup)
Transitioning successful                   (configure)
Transitioning successful                   (activate)
x tras avanzar: 3.4994762671472017         ← ahora se para 0.35 m antes (0.80 m)
```

Y en el log del nodo:

```text
[INFO] [collision_guard]: Configurado: parada a 0.45 m, frenado desde 1.00 m, sector ±30°
[INFO] [collision_guard]: Activo: filtrando /cmd_vel_in -> /cmd_vel
[WARN] [collision_guard]: Obstáculo a 0.97 m: velocidad limitada a 0.47 m/s
[INFO] [collision_guard]: Camino libre: velocidad sin limitar
[INFO] [collision_guard]: Inactivo: robot detenido
[INFO] [collision_guard]: Configurado: parada a 0.80 m, frenado desde 1.00 m, sector ±30°
[INFO] [collision_guard]: Activo: filtrando /cmd_vel_in -> /cmd_vel
[WARN] [collision_guard]: Obstáculo a 0.99 m: velocidad limitada a 0.46 m/s
```

La cara del muro está en `odom` x = 4.43 y el láser va 0.12 m por delante del centro del robot: 4.43 − (3.50 + 0.12) ≈ 0.81 m, el nuevo `stop_distance`.

Es un comportamiento **deliberado** del patrón lifecycle: la configuración solo cambia en `configure`, cuando el nodo no actúa sobre el robot. Si quisieras cambios en caliente, tendrías que registrar un callback con `add_on_set_parameters_callback` que valide el valor y actualice `limits_` (módulo [1.7](../../fase1_basico/1_7_parametros_launch.md)), y decidir qué pasa si llega a mitad de una frenada. Ojo: `configure` falla (`FAILURE`) si `slow_distance` no es mayor que `stop_distance`. Prueba `stop_distance 1.2` y verás que el nodo se queda en `unconfigured`.

## Ejercicio 2

**El remapeo olvidado.** Prueba real con la versión C++: se publicó directamente en `/cmd_vel` a 10 Hz, como haría el teleop sin `-r cmd_vel:=cmd_vel_in`, durante 25 s:

```bash
ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
# en otra terminal
ros2 topic info /cmd_vel
ros2 topic info /cmd_vel_in
ros2 topic echo /odom --once --field pose.pose.position.x
```

```text
Type: geometry_msgs/msg/TwistStamped
Publisher count: 2
Subscription count: 1
---
Type: geometry_msgs/msg/TwistStamped
Publisher count: 0
Subscription count: 1
---
x: 0.24870899999796153
```

El diagnóstico está en los contadores: `/cmd_vel` tiene **dos** publicadores (el de la prueba y `collision_guard`) y `/cmd_vel_in` **ninguno**. Como `collision_guard` no recibe órdenes, el hombre muerto le hace publicar **ceros a 20 Hz**. El plugin DiffDrive de Gazebo obedece al último mensaje que llega, así que el 0.5 m/s queda pisado casi siempre: en 25 s el robot avanzó solo 0.25 m, a tirones. Con otra frecuencia de teleop el resultado sería distinto, pero nunca correcto. Si `collision_guard` no estuviera en marcha, pasaría lo contrario: el robot avanzaría **sin filtro** y chocaría contra el muro.

```mermaid
flowchart LR
    TELE[teleop sin remapeo] -->|0.5 m/s a 10 Hz| CMD(["/cmd_vel"])
    CG[collision_guard] -->|0 m/s a 20 Hz<br/>hombre muerto| CMD
    IN(["/cmd_vel_in"]) -.->|sin publicadores| CG
    CMD --> BR[ros_gz_bridge] --> DD[DiffDrive:<br/>gana el último mensaje]
    class TELE tool
    class CG,BR rosnode
    class CMD,IN topic
    class DD bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

**Regla práctica:** un topic de mando (`cmd_vel`) debe tener **un único publicador**. Si hay varias fuentes (teleop, navegación, parada de emergencia), se usa un multiplexor con prioridades delante del robot; es lo que hace, por ejemplo, el paquete [`twist_mux`](https://index.ros.org/p/twist_mux/). `ros2 topic info -v /cmd_vel` muestra los nombres de los nodos que publican.

## Ejercicio 3

**Test del hombre muerto.** Ya está incluido en las dos soluciones como `test_5_deadman`, en [`p2_diff_robot_py/test/test_guard_launch.py`](../../../ros2_ws/src/soluciones/p2_diff_robot_py/test/test_guard_launch.py) y en su copia de [`p2_diff_robot_cpp`](../../../ros2_ws/src/soluciones/p2_diff_robot_cpp/test/test_guard_launch.py):

```python
def test_5_deadman(self) -> None:
    """Ejercicio 3: si dejan de llegar órdenes, publica 0 tras cmd_timeout."""
    self.assertAlmostEqual(self.drive_towards(math.inf), 0.4, places=3)
    self.received.clear()
    end = time.monotonic() + 1.0  # el doble de cmd_timeout (0.5 s)
    while time.monotonic() < end:
        rclpy.spin_once(self.node, timeout_sec=0.05)
    self.assertTrue(self.received)
    self.assertAlmostEqual(self.received[-1].twist.linear.x, 0.0, places=3)
```

Claves del test:

- Primero comprueba que el robot **avanza** (0.4 m/s con camino libre). Si no, un nodo que publicara siempre cero pasaría el test sin aplicar el hombre muerto.
- Espera el **doble** de `cmd_timeout`, para que el resultado no dependa de un margen de milisegundos.
- `self.assertTrue(self.received)` evita un falso positivo: sin mensajes, `received[-1]` daría error, pero un test mal escrito podría no comprobar nada.

Ejecución:

```bash
colcon test --packages-select p2_diff_robot_py p2_diff_robot_cpp
colcon test-result --verbose
```

```text
Summary: 20 tests, 0 errors, 0 failures, 1 skipped      (p2_diff_robot_py)
Summary: 34 tests, 0 errors, 0 failures, 5 skipped      (p2_diff_robot_cpp)
```

Los dos paquetes tienen un test de integración que usa los mismos topics, y `colcon test` los ejecuta **a la vez**. Sin aislamiento se pisan: en las pruebas, el test de Python falló (3 de sus 5 casos) al ejecutarse junto al de C++, y pasaba ejecutado solo. La solución es la primera acción del `LaunchDescription` del test:

```python
from launch_testing_ros.actions import EnableRmwIsolation
...
return launch.LaunchDescription([
    EnableRmwIsolation(), guard, launch_testing.actions.ReadyToTest()])
```

`EnableRmwIsolation` asigna al test un `ROS_DOMAIN_ID` libre (coordinado entre procesos) que heredan los nodos que lanza (módulo [2.8](../2_8_testing.md)). Necesita `<test_depend>rmw_test_fixture_implementation</test_depend>`. En paquetes `ament_cmake` hay una alternativa en el `CMakeLists.txt`: `add_launch_test(... RUNNER ${ament_cmake_ros_DIR}/run_test_isolated.py)`.

## Ejercicio 4

**Marcha atrás segura (reto abierto).** Una solución mínima, empezando por la lógica pura. El sector trasero es el frontal girado π, así que se reutiliza `min_range_in_sector` girando el ángulo inicial del scan:

```python
def min_range_around(ranges, angle_min, angle_increment, range_min, range_max,
                     center, half_angle):
    """Distancia mínima válida en el sector [center - half_angle, center + half_angle]."""
    # Girar el ángulo inicial equivale a girar el sector: se reutiliza la función.
    return min_range_in_sector(ranges, angle_min - center, angle_increment,
                               range_min, range_max, half_angle)


def limit_command_2way(linear, angular, front_distance, rear_distance, limits):
    """Aplica la misma regla hacia delante (sector frontal) y hacia atrás (trasero)."""
    if linear >= 0.0:
        return limit_command(linear, angular, front_distance, limits)
    v, w = limit_command(-linear, angular, rear_distance, limits)   # simetría
    return -v, w
```

Comprobación con un scan de 360 lecturas (`angle_min` = −π), con un obstáculo a 0.725 m justo detrás (índice 0) y una orden de −0.4 m/s:

```text
rear 0.725 -> (-0.2, 0.0)
```

Es la misma rampa que hacia delante: a mitad de camino entre `stop_distance` y `slow_distance`, la mitad de velocidad.

Qué más cambia:

- **Nodo.** `on_scan` calcula también `rear_distance_`, y `on_timer` llama a `limit_command_2way`.
- **Parámetros.** Probablemente un `rear_stop_distance` propio: el láser no está en el centro del robot (va 0.12 m adelantado), así que la distancia real de la trasera al obstáculo es menor que la que mide el láser. Una solución más general mide distancias desde el **contorno** del robot, transformando los puntos del láser a `base_link`.
- **Tests.** Casos unitarios para el sector trasero (obstáculo detrás frena el retroceso, obstáculo delante no lo frena) y un caso más en el test de integración.
- **Si el láser no ve hacia atrás** (muchos láseres cubren 180–270°), `min_range_in_sector` devuelve `inf` y la marcha atrás quedaría sin protección. Harían falta otros sensores (sonares o un segundo láser) o prohibir el retroceso por encima de una velocidad mínima. Por eso las pilas de navegación de la fase 3 combinan varios sensores en un **costmap**.

## Para saber más

- [Referencias del módulo «P2 Proyecto: robot diferencial simulado»](../proyecto_fase2.md#8-para-saber-más)
- [Nodos gestionados (lifecycle)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html)
- [Artículo de diseño: ciclo de vida de los nodos](https://design.ros2.org/articles/node_lifecycle.html)

[⬅ Volver al proyecto P2](../proyecto_fase2.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)
