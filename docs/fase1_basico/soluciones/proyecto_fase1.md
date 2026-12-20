# Soluciones · P1 Proyecto: tortuga patrullera

[⬅ Volver al proyecto P1](../proyecto_fase1.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Otras formas.** El launch declara dos argumentos:

```bash
ros2 launch p1_turtle_patrol_py patrol.launch.py --show-args
```

```text
Arguments (pass arguments as '<name>:=<value>'):

    'num_sides':
        Número de lados del polígono
        (default: '5')

    'laps':
        Vueltas a completar (0 = sin fin)
        (default: '0')
```

```bash
# Triángulo, dos vueltas y se detiene (estado FINISHED = 3)
ros2 launch p1_turtle_patrol_py patrol.launch.py num_sides:=3 laps:=2
# Hexágono sin fin
ros2 launch p1_turtle_patrol_py patrol.launch.py num_sides:=6
```

Con la versión C++, cambia solo el paquete: `ros2 launch p1_turtle_patrol_cpp patrol.launch.py ...`. Los argumentos funcionan porque el launch pasa sus valores **después** del YAML en `parameters=[params_file, {...}]`, y el último valor gana.

## Ejercicio 2

**Anatomía de una pausa.**

```bash
# Terminal 1
ros2 launch p1_turtle_patrol_py patrol.launch.py
# Terminal 2
ros2 topic echo /goto/_action/status
# Terminal 3
ros2 service call /patrol_controller/pause std_srvs/srv/SetBool "{data: true}"
ros2 service call /patrol_controller/pause std_srvs/srv/SetBool "{data: false}"
```

Cada mensaje de `/goto/_action/status` (`action_msgs/msg/GoalStatusArray`) lista los objetivos recientes con su estado. Durante un tiempo conserva también los ya terminados, por eso aparecen varios. Siguiendo el `goal_id` del objetivo que estaba en curso al pausar, se ve esta secuencia (salida real del equipo de referencia):

| Momento | Estado del objetivo | Código |
|---|---|---|
| `patrol_controller` envía el vértice | `STATUS_ACCEPTED` | 1 |
| `goto_server` empieza a moverla | `STATUS_EXECUTING` | 2 |
| `pause(true)` → `cancel_goal_async()` | `STATUS_CANCELING` | 3 |
| El servidor detecta `is_cancel_requested` y llama a `canceled()` | `STATUS_CANCELED` | 5 |
| `pause(false)` reenvía el mismo vértice (objetivo nuevo, otro `goal_id`) | 1 → 2 → `STATUS_SUCCEEDED` | 4 |

Conclusión: la cancelación es una **petición**. El servidor la acepta (`CANCELING`), pero el objetivo solo pasa a `CANCELED` cuando el propio servidor deja de trabajar. Por eso el bucle de control debe comprobar `is_cancel_requested` / `is_canceling()` en cada iteración. Los códigos completos se ven con `ros2 interface show action_msgs/msg/GoalStatus`.

## Ejercicio 3

**Ajuste en caliente.**

```bash
ros2 param list /goto_server
ros2 param set /goto_server max_linear_speed 4.0
ros2 param get /goto_server max_linear_speed
```

```text
Set parameter successful
Double value is: 4.0
```

En el equipo de referencia, cada lado del pentágono pasaba de tardar unos 3,0 s a unos 2,5 s. La ganancia lineal (1,5 × distancia) sigue limitando la velocidad al final de cada tramo, por eso la mejora no es del doble. Para notar más el cambio, sube también `linear_gain`.

El cambio solo afecta a los tramos siguientes porque `goto_server` lee los parámetros **una vez, al principio de cada objetivo** (en `_execute_callback` / `execute()`). Para aplicar el cambio en mitad de un tramo, habría que leerlos en cada iteración del bucle, o registrar un callback de cambio de parámetros que actualice unas variables miembro (módulo [1.7](../1_7_parametros_launch.md)).

## Ejercicio 4

**Dos patrullas (solución propuesta).** Está en el paquete de referencia: [`launch/two_patrols.launch.py`](../../../ros2_ws/src/soluciones/p1_turtle_patrol_py/launch/two_patrols.launch.py).

La idea:

1. Crear `turtle2` con el servicio `/spawn` de turtlesim (un `ExecuteProcess` con `ros2 service call`, retrasado 2 s con `TimerAction` para que el simulador esté listo).
2. Meter cada patrulla en su namespace con `GroupAction` + `PushROSNamespace`. Así la acción, el servicio y el topic de estado no chocan: `/robot1/goto` y `/robot2/goto`, `/robot1/patrol_controller/pause`...
3. Remapear los nombres relativos `turtle1/pose` y `turtle1/cmd_vel` del `goto_server` a los topics de cada tortuga (`/turtle2/pose`...).
4. Dar a cada `patrol_controller` su propio polígono, sobrescribiendo parámetros después del YAML.

```python
def patrol(ns: str, turtle: str, params_file: str, overrides: dict) -> GroupAction:
    remaps = [('turtle1/pose', f'/{turtle}/pose'),
              ('turtle1/cmd_vel', f'/{turtle}/cmd_vel')]
    return GroupAction([
        PushROSNamespace(ns),
        Node(package='p1_turtle_patrol_py', executable='goto_server',
             name='goto_server', parameters=[params_file], remappings=remaps),
        Node(package='p1_turtle_patrol_py', executable='patrol_controller',
             name='patrol_controller', parameters=[params_file, overrides]),
    ])
```

```bash
ros2 launch p1_turtle_patrol_py two_patrols.launch.py
ros2 action list
ros2 service call /robot2/patrol_controller/pause std_srvs/srv/SetBool "{data: true}"
```

```text
/robot1/goto
/robot2/goto
/turtle1/rotate_absolute
/turtle2/rotate_absolute
```

Extracto de la salida: las dos patrullas avanzan de forma independiente.

```text
[robot1.patrol_controller]: Vértice 0 -> (10.00, 7.50)
[robot2.patrol_controller]: Vértice 0 -> (4.50, 3.00)
[robot1.goto_server]: Objetivo alcanzado (error 0.094).
[robot1.patrol_controller]: Vértice 1 -> (7.50, 10.00)
[robot2.goto_server]: Objetivo alcanzado (error 0.095).
[robot2.patrol_controller]: Vértice 1 -> (2.25, 4.30)
...
[robot2.patrol_controller]: Vuelta 1 completada.
```

El YAML del proyecto sirve sin cambios porque sus claves empiezan por `/**/`, que coincide con cualquier namespace.

**Para N tortugas:** genera los grupos en un bucle de Python dentro de `generate_launch_description()`, con un argumento de launch `num_turtles`. Ten en cuenta que, para leer el valor de un `LaunchConfiguration` en un bucle, hace falta un `OpaqueFunction`. También tendrías que repartir los centros de los polígonos para que no se crucen. Las dos patrullas no evitan colisiones entre sí: eso exigiría que cada una conociera la pose de la otra (un problema de navegación de la fase 3).

## Para saber más

- [Referencias del módulo «P1 Proyecto: tortuga patrullera»](../proyecto_fase1.md#8-para-saber-más)
- [Escribir un servidor y un cliente de acciones (Python)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Py.html)
- [Escribir un servidor y un cliente de acciones (C++)](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/actions/Working-with-actions/Writing-an-Action-Server-Client/Cpp.html)

[⬅ Volver al proyecto P1](../proyecto_fase1.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)
