# Soluciones · P3 Proyecto final: navegación autónoma

[⬅ Volver al proyecto final](../proyecto_final.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

Todas las salidas son reales, del equipo de referencia del curso (Ubuntu 26.04, Lyrical, con Nav2 1.5.4 y EasyNav 0.5.2 instalados desde apt). Las misiones de los ejercicios 1 y 2 se repitieron con Lyrical; las salidas de los ejercicios 3 y 4 se obtuvieron con ROS 2 Rolling antes de la migración. Las misiones se lanzaron sin ventanas (`gui:=false rviz:=false`); los tiempos de los bags son de reloj simulado.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Tiempos de la misión desde el bag.** Primero, una misión grabada con cada stack:

```bash
ros2 launch p3_autonomous_nav_py  p3.launch.py stack:=nav2    gui:=false rviz:=false record:=true   # bag p3_nav2
ros2 launch p3_autonomous_nav_cpp p3.launch.py stack:=easynav gui:=false rviz:=false record:=true   # bag p3_easynav
```

Las dos misiones de esta solución no son «limpias»: la de Nav2 tiene una pausa de 11 s (la del apartado 3.1) y la de EasyNav una desactivación de 17 s (la del ejercicio 2). Así el script tiene que hacer algo más que restar instantes: debe **contar solo el tiempo en movimiento**.

`lap_times.py` (fuera del workspace; solo usa `rclpy`, `rosbag2_py` y `curso_interfaces`):

```python
"""
Tiempos de cada tramo y de cada vuelta de una patrulla, leídos de /patrol_status (P3, ejercicio 1).

Uso:
    python3 lap_times.py p3_nav2 p3_easynav

Solo cuenta el tiempo en movimiento (state == MOVING) desde que el stack
manda el primer feedback: la espera inicial al stack, las pausas y el tiempo
con el nodo inactivo quedan fuera y se informan aparte. El estado se publica a
2 Hz, así que la precisión es de ±0.5 s.
"""
import sys

from curso_interfaces.msg import PatrolStatus
from rclpy.serialization import deserialize_message
import rosbag2_py


def read_status(bag: str) -> list[PatrolStatus]:
    """Devuelve los PatrolStatus de un bag, en orden."""
    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=bag, storage_id=''),
                rosbag2_py.ConverterOptions('', ''))
    # Solo nos interesa un topic: el filtro evita deserializar /clock, /scan...
    reader.set_filter(rosbag2_py.StorageFilter(topics=['/patrol_status']))
    out = []
    while reader.has_next():
        # read_next() está obsoleto en Lyrical; read_next_ext() devuelve también
        # las marcas de recepción y de envío.
        _topic, data, _recv_ns, _send_ns = reader.read_next_ext()
        out.append(deserialize_message(data, PatrolStatus))
    return out


def stamp_s(msg: PatrolStatus) -> float:
    """Marca de tiempo del mensaje (tiempo simulado) en segundos."""
    return msg.stamp.sec + msg.stamp.nanosec * 1e-9


def analyze(msgs: list[PatrolStatus]) -> tuple[list[tuple[int, float]], list[float], float]:
    """Devuelve (tramos [(waypoint, s)], vueltas [s], tiempo detenido [s])."""
    # Empezamos con el primer feedback (distance_to_waypoint > 0): antes, el
    # gestor está esperando al stack y el robot no se mueve.
    # ERROR TÍPICO: empezar a contar en el primer MOVING; el primer tramo
    # incluiría la espera al stack y los rechazos del arranque.
    start = next(i for i, m in enumerate(msgs)
                 if m.state == PatrolStatus.STATE_MOVING and m.distance_to_waypoint > 0.0)
    legs: list[tuple[int, float]] = []
    laps: list[float] = []
    leg = lap = stopped = 0.0
    prev = msgs[start]
    for m in msgs[start + 1:]:
        dt = stamp_s(m) - stamp_s(prev)
        # Solo suma el intervalo si el robot iba hacia un waypoint. Mientras el
        # nodo está inactivo no se publica nada: ese hueco empieza con un IDLE
        # y por eso también queda fuera.
        if prev.state == PatrolStatus.STATE_MOVING:
            leg += dt
            lap += dt
        else:
            stopped += dt
        if m.current_waypoint != prev.current_waypoint or m.state == PatrolStatus.STATE_FINISHED:
            legs.append((prev.current_waypoint, leg))
            leg = 0.0
        if m.laps_completed != prev.laps_completed:
            laps.append(lap)
            lap = 0.0
        prev = m
        if m.state == PatrolStatus.STATE_FINISHED:
            break
    return legs, laps, stopped


def main() -> None:
    for bag in sys.argv[1:]:
        legs, laps, stopped = analyze(read_status(bag))
        print(f'{bag}: vueltas ' + ', '.join(f'{x:.1f} s' for x in laps) +
              f' (total {sum(laps):.1f} s) | detenido (pausa o inactivo) {stopped:.1f} s')
        print('  tramos (waypoint destino: s): ' +
              ', '.join(f'{w}: {d:.1f}' for w, d in legs))


if __name__ == '__main__':
    main()
```

```bash
source install/setup.bash
python3 lap_times.py p3_nav2 p3_easynav
```

```text
p3_nav2: vueltas 78.5 s, 79.0 s (total 157.5 s) | detenido (pausa o inactivo) 11.0 s
  tramos (waypoint destino: s): 0: 10.0, 1: 20.0, 2: 13.0, 3: 6.0, 4: 18.0, 5: 11.5, 0: 10.5, 1: 19.5, 2: 13.0, 3: 6.5, 4: 18.0, 5: 11.5
p3_easynav: vueltas 85.0 s, 85.0 s (total 170.0 s) | detenido (pausa o inactivo) 18.0 s
  tramos (waypoint destino: s): 0: 12.0, 1: 21.0, 2: 14.5, 3: 7.5, 4: 17.5, 5: 12.5, 0: 12.0, 1: 21.0, 2: 14.5, 3: 7.5, 4: 17.5, 5: 12.5
```

| Tramo (destino) | Nav2, vuelta 1 / 2 [s] | EasyNav, vuelta 1 / 2 [s] |
|---|---|---|
| 0 `puerta_oeste` | 10.0 / 10.5 | 12.0 / 12.0 |
| 1 `sala_este_sur` | 20.0 / 19.5 | 21.0 / 21.0 |
| 2 `sala_este_norte` | 13.0 / 13.0 | 14.5 / 14.5 |
| 3 `puerta_este` | 6.0 / 6.5 | 7.5 / 7.5 |
| 4 `esquina_noroeste` | 18.0 / 18.0 | 17.5 / 17.5 |
| 5 `inicio` | 11.5 / 11.5 | 12.5 / 12.5 |
| **Vuelta** | **78.5 / 79.0** | **85.0 / 85.0** |

**Conclusiones.**

- Con esta configuración, **Nav2 completa la misión antes**: unos 6 s por vuelta (un 8 %). La diferencia se reparte casi por igual en todos los tramos (alrededor de 1 s cada uno), que es lo que se vio en el [módulo 3.5](../3_5_comparativa_nav2_easynav.md#34-resultados-del-experimento): allí, con tres objetivos, EasyNav tardaba un 11 % más, y el [ejercicio 3 de 3.5](3_5_comparativa_nav2_easynav.md#ejercicio-3) atribuía la diferencia sobre todo a la velocidad media y a la longitud del camino, no a los giros.
- Las dos vueltas de cada stack se diferencian en 0.5 s como mucho: la misión es **repetible**. Incluso el tramo 4 de EasyNav en la primera vuelta, que quedó partido por la desactivación del ejercicio 2, mide lo mismo que en la segunda (17.5 s): el script descuenta los 17 s inactivos, y la frenada y la arrancada quedan por debajo de la precisión de la medida.
- La precisión de 2 Hz (±0.5 s) es suficiente para comparar vueltas, no para comparar tramos de 6 s. Para medir mejor, usa el feedback de la acción o `/odom`, como en el benchmark de 3.5.

## Ejercicio 2

**El ciclo de vida en marcha.** Con la misión de EasyNav en curso (gestor en C++), a los 75 s:

```bash
ros2 lifecycle get /patrol_manager
ros2 lifecycle set /patrol_manager deactivate
ros2 lifecycle get /patrol_manager
timeout 5 ros2 topic echo --once /patrol_status; echo "rc=$?"
timeout 5 ros2 topic echo --once /odom --field twist.twist.linear
ros2 service call /patrol_manager/pause std_srvs/srv/SetBool "{data: true}"
ros2 lifecycle set /patrol_manager activate
```

```text
active [3]
Transitioning successful
inactive [2]
!rclpy.ok()
rc=124
x: 0.0
y: 0.0
z: 0.0
---
requester: making request: std_srvs.srv.SetBool_Request(data=True)

response:
std_srvs.srv.SetBool_Response(success=False, message='nada que hacer en este estado')

Transitioning successful
```

(`!rclpy.ok()` y `rc=124` son la salida de `ros2 topic echo` cuando `timeout` lo interrumpe: en 5 s no llegó ningún mensaje).

Y en el log del gestor:

```text
[patrol_manager-6] [INFO] [1797730399.343380134] [patrol_manager]: Hacia esquina_noroeste (-3.80, 3.00)
[patrol_manager-6] [INFO] [1797730414.010876227] [patrol_manager]: Inactivo: patrulla detenida
[patrol_manager-6] [INFO] [1797730428.130597402] [patrol_manager]: ~/pause(True): nada que hacer en este estado
[patrol_manager-6] [INFO] [1797730429.596218806] [patrol_manager]: Activo: patrullando
[patrol_manager-6] [INFO] [1797730429.696179116] [patrol_manager]: Hacia esquina_noroeste (-3.80, 3.00)
[patrol_manager-6] [INFO] [1797730432.760888179] [patrol_manager]: esquina_noroeste alcanzado
```

Las respuestas a las preguntas:

- **¿Qué le pasa al robot?** Se detiene: `on_deactivate` cancela el objetivo en curso y el stack para el robot (la odometría marca 0). El `CANCELED` que llega después lleva un número de secuencia viejo y se ignora, así que no cuenta como fallo.
- **¿Publica `/patrol_status`?** No. El publicador es un `LifecyclePublisher`: tras `deactivate` descarta los mensajes. Antes de desactivarse, el gestor publica un último estado `IDLE`, y por eso el script del ejercicio 1 sabe que el hueco siguiente no es tiempo en movimiento.
- **¿Responde `~/pause`?** Sí, porque el servicio se crea en `configure`, no en `activate`; pero responde `success=False`, porque en `IDLE` no hay nada que pausar. Un servicio no tiene versión gestionada en ROS 2: si quieres que no responda, hay que comprobar el estado en el callback (como aquí) o crearlo en `on_activate` y destruirlo en `on_deactivate`.
- **¿Por dónde sigue?** Por el **mismo waypoint**: `PatrolPlan` vive desde `configure` hasta `cleanup`, y `on_activate` solo marca el objetivo actual como pendiente. Como el robot se paró cerca de `esquina_noroeste`, el tramo se completa en 3 s. Si quisieras empezar la ruta desde el principio, harías `deactivate` → `cleanup` → `configure` → `activate`.

| Transición | Qué crea o destruye `patrol_manager` |
|---|---|
| `configure` | Lee y valida la ruta (`PatrolPlan`), crea el cliente de acción, el servicio y el publicador gestionado |
| `activate` | Activa el publicador, arranca los timers de control y de estado; objetivo actual pendiente |
| `deactivate` | Cancela el objetivo, publica `IDLE`, destruye los timers, desactiva el publicador |
| `cleanup` | Destruye todo lo de `configure` (la ruta incluida) |

## Ejercicio 3

**Un punto inalcanzable.** Una ruta con dos waypoints problemáticos, `ruta_imposible.yaml`:

```yaml
# Dos waypoints problemáticos:
# - dentro_de_la_caja: el centro de box_a (-2.5, 2.0), una caja de 0.6 x 0.6 m.
# - fuera_del_mapa: (7.0, 0.0), más allá de la pared este (x = 5): no hay camino.
patrol_manager:
  ros__parameters:
    use_sim_time: true
    waypoint_names: [dentro_de_la_caja, fuera_del_mapa, inicio]
    waypoints:
      dentro_de_la_caja: [-2.5, 2.0, 0.0]
      fuera_del_mapa: [7.0, 0.0, 0.0]
      inicio: [-3.0, 0.0, 0.0]
    laps: 1
    max_retries: 1
    goal_timeout: 60.0
```

```bash
ros2 launch p3_autonomous_nav_py  p3.launch.py stack:=nav2    gui:=false rviz:=false patrol_file:=$PWD/ruta_imposible.yaml
ros2 launch p3_autonomous_nav_cpp p3.launch.py stack:=easynav gui:=false rviz:=false patrol_file:=$PWD/ruta_imposible.yaml
```

**Con Nav2** (líneas de `patrol_manager`, `bt_navigator` y `planner_server`; los mensajes largos están recortados):

```text
[patrol_manager-20] [INFO] [1797730677.738216833] [patrol_manager]: Stack listo (acción y TF map -> base_footprint); primer objetivo en 2 s
[patrol_manager-20] [INFO] [1797730679.763479272] [patrol_manager]: Hacia dentro_de_la_caja (-2.50, 2.00)
[patrol_manager-20] [INFO] [1797730679.765063928] [patrol_manager]: Objetivo rechazado: el stack aún no está activo; reintento en 2 s
[patrol_manager-20] [INFO] [1797730681.863728244] [patrol_manager]: Hacia dentro_de_la_caja (-2.50, 2.00)
[bt_navigator-13] [INFO] [1797730681.864378928] [bt_navigator]: Begin navigating from current location (-3.00, 0.00) to (-2.50, 2.00)
[bt_navigator-13] [INFO] [1797730691.455388563] [bt_navigator]: Goal succeeded
[patrol_manager-20] [INFO] [1797730691.456315455] [patrol_manager]: dentro_de_la_caja alcanzado
[patrol_manager-20] [INFO] [1797730691.463059322] [patrol_manager]: Hacia fuera_del_mapa (7.00, 0.00)
[bt_navigator-13] [INFO] [1797730691.463528441] [bt_navigator]: Begin navigating from current location (-2.98, 1.46) to (7.00, 0.00)
[bt_navigator-13] [ERROR] [1797730691.465298855] [bt_navigator]: Goal failed error_code:204 error_msg:'GridBasedplugin failed to plan from (-2.98, 1.46) [q: 0.00, 0.00, 0.13, 0.99] (yaw: ...
[patrol_manager-20] [WARN] [1797730691.465879756] [patrol_manager]: fuera_del_mapa ha fallado (estado 6)
[patrol_manager-20] [INFO] [1797730691.563092538] [patrol_manager]: Hacia fuera_del_mapa (7.00, 0.00)
[bt_navigator-13] [INFO] [1797730691.563490472] [bt_navigator]: Begin navigating from current location (-2.98, 1.46) to (7.00, 0.00)
[bt_navigator-13] [ERROR] [1797730691.573998284] [bt_navigator]: Goal failed error_code:204 error_msg:'GridBasedplugin failed to plan from (-2.98, 1.46) [q: 0.00, 0.00, 0.11, 0.99] (yaw: ...
[patrol_manager-20] [WARN] [1797730691.575278899] [patrol_manager]: fuera_del_mapa ha fallado (estado 6)
[patrol_manager-20] [WARN] [1797730691.575845604] [patrol_manager]: Se abandona fuera_del_mapa; siguiente: inicio
[patrol_manager-20] [INFO] [1797730691.663031714] [patrol_manager]: Hacia inicio (-3.00, 0.00)
[bt_navigator-13] [INFO] [1797730691.663485287] [bt_navigator]: Begin navigating from current location (-2.98, 1.46) to (-3.00, 0.00)
[bt_navigator-13] [INFO] [1797730699.604226134] [bt_navigator]: Goal succeeded
[patrol_manager-20] [INFO] [1797730699.605996379] [patrol_manager]: inicio alcanzado
[patrol_manager-20] [INFO] [1797730699.606606636] [patrol_manager]: Patrulla terminada: 1 vueltas, 1 objetivos abandonados
```

**Con EasyNav** (líneas de `patrol_manager` y de `system_main`):

```text
[patrol_manager-5] [INFO] [1797730679.163101537] [patrol_manager]: Stack listo (acción y TF map -> base_footprint); primer objetivo en 2 s
[patrol_manager-5] [INFO] [1797730681.162992231] [patrol_manager]: Hacia dentro_de_la_caja (-2.50, 2.00)
[system_main-6] [ERROR] [1797730682.198856623] [system_node]: Mission aborted by recovery: diagnostics.recovery_manager.no_path (planner produced an empty path)
[patrol_manager-5] [WARN] [1797730682.290401234] [patrol_manager]: dentro_de_la_caja ha fallado (estado 6)
[patrol_manager-5] [INFO] [1797730682.363653803] [patrol_manager]: Hacia dentro_de_la_caja (-2.50, 2.00)
[system_main-6] [ERROR] [1797730683.407918511] [system_node]: Mission aborted by recovery: diagnostics.recovery_manager.no_path (planner produced an empty path)
[patrol_manager-5] [WARN] [1797730683.490202244] [patrol_manager]: dentro_de_la_caja ha fallado (estado 6)
[patrol_manager-5] [WARN] [1797730683.490260134] [patrol_manager]: Se abandona dentro_de_la_caja; siguiente: fuera_del_mapa
[patrol_manager-5] [INFO] [1797730683.563339801] [patrol_manager]: Hacia fuera_del_mapa (7.00, 0.00)
[system_main-6] [WARN] [1797730683.573347111] [planner_node]: Goal (7.00, 0.00) is outside the map
[system_main-6] [WARN] [1797730684.576104185] [planner_node]: Goal (7.00, 0.00) is outside the map
[system_main-6] [ERROR] [1797730684.587205299] [system_node]: Mission aborted by recovery: diagnostics.recovery_manager.no_path (planner produced an empty path)
[patrol_manager-5] [WARN] [1797730684.590130952] [patrol_manager]: fuera_del_mapa ha fallado (estado 6)
[patrol_manager-5] [INFO] [1797730684.663074586] [patrol_manager]: Hacia fuera_del_mapa (7.00, 0.00)
[system_main-6] [WARN] [1797730684.670614191] [planner_node]: Goal (7.00, 0.00) is outside the map
... (59 avisos iguales más, uno por segundo) ...
[system_main-6] [WARN] [1797730744.704537657] [planner_node]: Goal (7.00, 0.00) is outside the map
[patrol_manager-5] [WARN] [1797730744.796087849] [patrol_manager]: fuera_del_mapa: timeout, se cancela
[patrol_manager-5] [WARN] [1797730744.923748013] [patrol_manager]: fuera_del_mapa ha fallado (estado 5)
[patrol_manager-5] [WARN] [1797730744.923825694] [patrol_manager]: Se abandona fuera_del_mapa; siguiente: inicio
[patrol_manager-5] [INFO] [1797730744.996877809] [patrol_manager]: Hacia inicio (-3.00, 0.00)
[patrol_manager-5] [INFO] [1797730745.023855085] [patrol_manager]: inicio alcanzado
[patrol_manager-5] [INFO] [1797730745.023958398] [patrol_manager]: Patrulla terminada: 1 vueltas, 2 objetivos abandonados
```

| Waypoint | Nav2 | EasyNav |
|---|---|---|
| `dentro_de_la_caja` | `SUCCEEDED` a los 9.6 s, con el robot en (-2.98, 1.46): **a 0.73 m** del punto pedido | `ABORTED` en 1 s (`no_path`); reintento: `ABORTED` en 1 s; **abandonado** |
| `fuera_del_mapa` | `ABORTED` al instante (error 204), dos veces; **abandonado** | 1.er intento: `ABORTED` en 1 s. 2.º intento: el planificador avisa cada segundo pero la misión **no termina**; a los 60 s salta `goal_timeout`, el gestor cancela (`CANCELED`, estado 5) y lo **abandona** |
| Resultado | `1 objetivos abandonados` | `2 objetivos abandonados` |

**Por qué Nav2 «alcanza» un punto dentro de una caja.** El planificador NavFn de `nav2_params.yaml` tiene `tolerance: 0.5`. Si el objetivo está en una celda ocupada, NavFn busca la celda libre más cercana dentro de un **cuadrado** de ±0.5 m alrededor del objetivo y planifica hasta ella. El controlador da por terminado el objetivo cuando llega al **final del camino** (no al objetivo pedido), y `bt_navigator` responde `SUCCEEDED`. Es una decisión de diseño útil (un objetivo marcado con poca precisión en RViz, pegado a una pared, sigue funcionando), pero un gestor de misión no puede fiarse solo del estado: si importa dónde termina el robot, tiene que comprobar la pose final (por ejemplo, con TF, como el benchmark de 3.5). Con `tolerance: 0.0`, NavFn rechaza el objetivo y Nav2 aborta como EasyNav. El [módulo 3.2](../3_2_nav2.md) muestra el mismo efecto con un objetivo desde RViz.

**Por qué EasyNav se rinde tan rápido.** El planificador de costmap de EasyNav no busca un punto cercano: devuelve un camino vacío, el evaluador de recuperación `no_path` lo detecta y, como ninguna mitigación lo resuelve, `cancel_mission` aborta la misión. El puente traduce eso en `ABORTED`.

**Fuera del mapa** Nav2 falla al momento con el código de error 204 del planificador (`Goal Coordinates ... was outside bounds`). EasyNav avisa con `Goal (7.00, 0.00) is outside the map`, pero no siempre aborta: en esta ejecución el primer intento terminó en 1 s y el segundo se quedó «navegando» sin camino hasta que el gestor lo canceló. En otra ejecución anterior, con la misma ruta, los dos intentos abortaron en 1 s. Ese es justo el caso para el que existe **`goal_timeout`**: un stack que ni avanza ni falla. Sin él, la patrulla se habría quedado ahí para siempre. Ajusta el timeout a tu ruta: el tramo más largo de `patrol.yaml` dura unos 20 s, así que 60 s deja margen para las recuperaciones sin esperar demasiado.

**Moraleja para un gestor de misión:** no basta con el estado de la acción. `SUCCEEDED` puede significar «llegué cerca» (Nav2 con `tolerance`) y la ausencia de respuesta puede durar indefinidamente (EasyNav sin camino). Comprueba la pose final cuando importe y pon siempre un timeout.

## Ejercicio 4

**Reto abierto: hacia el robot real.** No hay una única solución; estas son las piezas para cada dirección, con lo que se ha comprobado en el equipo de referencia y lo que no.

**(a) Con un robot real.** Sigue la tabla y el diagrama del [apartado 3.5](../proyecto_final.md#35-del-simulador-al-robot-real). En la práctica, los puntos que más tiempo cuestan son: el tipo de `/cmd_vel` (`Twist` o `TwistStamped`), los frames del driver (`odom → base_footprint` y el frame del láser), un mapa limpio y unas velocidades bajas hasta confiar en la configuración. Graba cada misión (`record:=true`) y compara sus tramos con los de simulación usando el script del ejercicio 1. No se ha probado en un robot real.

**(b) Misión empaquetada en Docker.** Parte del `Dockerfile` del [ejercicio 2 de 3.10](3_10_rendimiento_reproducibilidad.md#ejercicio-2) (imagen base fijada por digest, rosdep, compilación en Release, volumen `/results`) y cambia tres cosas:

```dockerfile
# Código del curso; Nav2 y EasyNav llegan como binarios con rosdep
COPY . /curso/ros2_ws
RUN apt-get update \
    && rosdep update --rosdistro "$ROS_DISTRO" \
    && rosdep install --from-paths src --ignore-src -r -y \
    && rm -rf /var/lib/apt/lists/*
# ...compilación igual que en 3.10...
CMD ["ros2", "launch", "p3_autonomous_nav_py", "p3.launch.py", \
     "gui:=false", "rviz:=false", "record:=true", "bag:=/results/p3_nav2"]
```

Nav2, EasyNav y el resto llegan como binarios con rosdep, así que la imagen solo compila el código del curso. Guarda también `dpkg-query -W 'ros-lyrical-*'` en `/results`, para saber con qué versiones se obtuvo cada resultado. Al terminar, ejecuta `lap_times.py` sobre `/results/p3_nav2` en dos máquinas distintas: con el mismo commit y la misma configuración, los tiempos de tramo deberían coincidir dentro de ±1 s; si no coinciden, la diferencia está en la carga del equipo (Gazebo no garantiza tiempo real) y se ve en `/clock`. Este `Dockerfile` no se ha construido en el equipo de referencia; la imagen pesa varios GB por Gazebo y Nav2.

**(c) Dos robots patrullando.** Casi todo el gestor está preparado: con un namespace, su acción relativa `navigate_to_pose` se convierte en `/<robot>/navigate_to_pose`, igual que el topic `patrol_status` y el servicio `~/pause`. Lo que falta está en los launch y en TF:

1. Dos robots en el mismo mundo con namespaces: `curso_robot_gazebo/multi_robot.launch.py` del [módulo 3.9](../3_9_distribuido_microros.md) ya lo hace, con **un árbol TF por robot** (`/robotN/tf`, con los nombres de frame de siempre).
2. Un stack por robot en su namespace. El `bringup_launch.py` de Nav2 tiene un argumento `namespace`, que encierra todos sus nodos y usa el namespace como clave raíz del YAML de parámetros, y sus nodos ya remapean `/tf` → `tf`. `curso_navigation/nav2.launch.py` y `easynav.launch.py` **no** exponen un namespace: hay que añadirlo.
3. Dos `patrol_manager`, con `namespace=robot1` y `robot2` y con el **mismo remapeo** `('/tf', 'tf'), ('/tf_static', 'tf_static')`: el `TransformListener` del gestor se suscribe al topic absoluto `/tf`, que en este esquema no existe, así que sin el remapeo el gestor no vería nunca el stack listo. Elige rutas que no se crucen, o que sí, para ver cómo reacciona cada stack al otro robot como obstáculo dinámico.

No se ha probado en el equipo de referencia.

## Para saber más

- [Referencias del módulo «P3 Proyecto final: navegación autónoma»](../proyecto_final.md#8-para-saber-más)
- [Nodos gestionados (artículo de diseño)](https://design.ros2.org/articles/node_lifecycle.html)
- [Configuración de `bt_navigator` y `NavigateToPose` (Nav2)](https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/)

[⬅ Volver al proyecto final](../proyecto_final.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
