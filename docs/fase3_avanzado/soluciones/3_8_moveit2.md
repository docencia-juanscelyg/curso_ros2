# Soluciones · 3.8 MoveIt 2

[⬅ Volver al módulo 3.8](../3_8_moveit2.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Planificar con distintos planificadores.** No hace falta código nuevo: las dos demos leen el pipeline y el planificador de los argumentos del launch (en C++, parámetros `pipeline` y `planner_id` del nodo; en Python, `demo.plan_request_params.*` de MoveItPy).

```bash
ros2 launch m3_8_moveit_cpp demo.launch.py pipeline:=pilz planner_id:=PTP
ros2 launch m3_8_moveit_cpp demo.launch.py pipeline:=pilz planner_id:=LIN
ros2 launch m3_8_moveit_py demo.launch.py pipeline:=pilz planner_id:=PTP
ros2 launch m3_8_moveit_py demo.launch.py pipeline:=pilz planner_id:=LIN
```

Resultado (las dos versiones se comportan igual):

| Paso | OMPL (RRTConnect) | Pilz PTP | Pilz LIN |
|---|---|---|---|
| 1. Objetivo articular desde el reposo | ✅ 25 puntos, 2,36 s, 2,24 rad | ✅ 25 puntos, 2,36 s, 2,24 rad | ❌ `PLANNING_FAILED` |
| 2. Objetivo cartesiano | ✅ 31 puntos, 2,99 s, 2,00 rad | ✅ 31 puntos, 2,99 s, 2,00 rad | (no se llega) |
| 3. Vuelta sin caja (solo plan) | ✅ 31 puntos, 2,99 s, 2,00 rad | ✅ igual | (no se llega) |
| 4. Vuelta con caja | ✅ rodea la caja (3,1–4,7 rad) | ❌ `INVALID_MOTION_PLAN` | (no se llega) |

**Pilz PTP, paso 4.** Salida real de la versión C++ (`move_group`):

```text
[moveit_demo-6] [INFO] [moveit_demo]: Brazo listo: grupo manipulator, marco de planificación world, planificador pilz/PTP
...
[moveit_demo-6] [INFO] [moveit_demo]: [4/4] Caja añadida en (-0.40, 0.00, 0.45) m; se replanifica
[move_group-5] [ERROR] [move_group.moveit.moveit.ros.validate_solution]: Computed path is not valid. Invalid states at index locations: [ 11 12 13 14 15 16 17 18 19 20 21 22 23 ] out of 31. ...
[move_group-5] [INFO] [move_group.moveit.moveit.core.moveit_collision_detection_fcl]: Found a contact between 'caja' (type 'Object') and 'prbt_link_5' (type 'Robot link'), ...
[move_group-5] [INFO] [move_group.moveit.moveit.core.moveit_collision_detection_fcl]: Found a contact between 'caja' (type 'Object') and 'prbt_link_4' (type 'Robot link'), ...
[moveit_demo-6] [WARN] [moveit_demo]: Intento 1 de 3 sin plan válido
...
[moveit_demo-6] [WARN] [moveit_demo]: Intento 3 de 3 sin plan válido
[moveit_demo-6] [ERROR] [moveit_demo]: No se encontró un plan
[moveit_demo-6] [INFO] [moveit_demo]: Demo interrumpida por un error
```

PTP genera **siempre la misma trayectoria** (la recta en el espacio articular, con un perfil de velocidad trapezoidal sincronizado para todas las juntas) y **no busca alternativas**: los tres intentos fallan en los mismos puntos (11 a 23 de 31), los del medio del giro, donde los enlaces 4 y 5 atraviesan la caja. El adaptador `ValidateSolution` es quien detecta la colisión.

> Sin `ValidateSolution` en el pipeline de Pilz, este plan **se acepta y se ejecuta** atravesando la caja. Pasó durante el desarrollo del módulo, y por eso `prbt_params.py` añade ese adaptador a Pilz (ver la tabla de errores frecuentes del módulo).

**Pilz LIN, paso 1.** Salida real de la versión Python:

```text
[moveit_demo-5] [INFO] [moveit_demo]: Brazo listo: grupo manipulator, marco de planificación world, planificador pilz/LIN
[moveit_demo-5] [INFO] [moveit_demo]: [1/4] Objetivo articular: [1.00, -0.30, 1.50, 0.00, 1.30, 0.00] rad
[moveit_demo-5] [ERROR] [moveit_3574325335.pilz_trajectory_functions]: Joint velocity limit of prbt_joint_1 violated. Set the velocity scaling factor lower! Actual joint velocity is -15.2662, while the limit is 1.57.
[moveit_demo-5] [ERROR] [moveit_3574325335.pilz_trajectory_functions]: Inverse kinematics solution at 0.1s violates the joint velocity/acceleration/deceleration limits.
[moveit_demo-5] [ERROR] [moveit_3574325335.moveit.planners.pilz.trajectory_generator]: Failed to generate valid joint trajectory from the Cartesian path
[moveit_demo-5] [ERROR] [moveit_demo]: Planner 'Pilz Industrial Motion Planner' failed with error code PLANNING_FAILED
```

LIN mueve la herramienta **en línea recta en el espacio cartesiano**: convierte el objetivo articular en una pose (cinemática directa) y resuelve la IK en cada punto de la recta. El brazo empieza con todas las juntas a cero, **estirado hacia arriba**: la herramienta está sobre el eje de la junta 1 (en x = y = 0). Es una **singularidad**: un desplazamiento lateral mínimo de la herramienta exige un giro enorme de la junta 1 (15,3 rad/s, cuando el límite es 1,57). Pilz lo detecta y rechaza el plan. Reducir la velocidad no lo arregla; hay que salir de la singularidad con un movimiento articular (PTP u OMPL) y usar LIN después, para los tramos rectos de aproximación y retirada.

**OMPL frente a PTP en los pasos 1–3.** Los planes salen **idénticos** (mismo número de puntos, duración y longitud): sin obstáculos, el camino que encuentra OMPL, una vez simplificado, es la misma recta articular que traza PTP, y los dos se parametrizan en tiempo con los mismos límites y escalados. La diferencia aparece con obstáculos: OMPL busca otro camino; PTP no.

**Conclusión:** OMPL cuando hay obstáculos o el entorno cambia; Pilz cuando el movimiento tiene que ser predecible y repetible (PTP) o recto (LIN), en una célula sin obstáculos en medio.

## Ejercicio 2

**Añadir obstáculos.** Soluciones:

- Python: [soluciones/m3_8_ej2_scene_py](../../../ros2_ws/src/soluciones/m3_8_ej2_scene_py/), nodo [scene_builder.py](../../../ros2_ws/src/soluciones/m3_8_ej2_scene_py/m3_8_ej2_scene_py/scene_builder.py).
- C++: [soluciones/m3_8_ej2_scene_cpp](../../../ros2_ws/src/soluciones/m3_8_ej2_scene_cpp/), nodo [scene_builder.cpp](../../../ros2_ws/src/soluciones/m3_8_ej2_scene_cpp/src/scene_builder.cpp).

Ninguno de los dos enlaza con MoveIt: solo usan `moveit_msgs`. La escena es estado de `move_group` y se modifica con un **servicio normal** de ROS 2 (`PlanningSceneInterface` hace lo mismo por dentro).

```mermaid
sequenceDiagram
    participant S as scene_builder
    participant M as move_group
    participant D as moveit_demo
    S->>M: /apply_planning_scene (is_diff true, mesa, pared, bloqueo)
    M-->>S: success true
    D->>M: /move_action (pose de prbt_tcp)
    M->>M: IK, todas las soluciones en colisión con el bloqueo
    M-->>D: GOAL_STATE_INVALID
```

Lo esencial (Python):

```python
scene = PlanningScene()
scene.is_diff = True          # AÑADIR a la escena, no sustituirla
scene.world.collision_objects = [
    make_box('mesa', (1.2, 1.2, 0.04), (0.0, 0.0, -0.03)),   # cara superior en z = -0.01
    make_box('pared', (1.2, 0.04, 1.0), (0.0, -0.65, 0.5)),
]
if self.block_goal:
    scene.world.collision_objects.append(
        make_box('bloqueo', (0.12, 0.12, 0.12), (-0.22, 0.34, 0.45)))
request = ApplyPlanningScene.Request()
request.scene = scene
future = self.client.call_async(request)
rclpy.spin_until_future_complete(self, future, timeout_sec=5.0)
```

Dos detalles que hacen fallar a la mayoría de los intentos:

- **`is_diff = True`**. Con `False`, el mensaje sustituye la escena entera, incluido el estado del robot, por la que se envía.
- **La mesa no puede tocar la base.** La base del PRBT empieza en z = 0; si la cara superior de la mesa está justo ahí, el estado inicial queda en colisión y **todos** los planes fallan (`CheckStartStateCollision`). Se deja 1 cm de margen.

**Prueba completa** (tres terminales). Se probaron los dos nodos, cada uno con su `move_group` recién arrancado, y los dos escriben la misma línea:

```bash
# Terminal 1: brazo y move_group
ros2 launch m3_8_moveit_cpp prbt_moveit.launch.py rviz:=true
# Terminal 2: obstáculos y comprobación
ros2 run m3_8_ej2_scene_cpp scene_builder --ros-args -p block_goal:=true
ros2 service call /get_planning_scene moveit_msgs/srv/GetPlanningScene "{components: {components: 8}}"
# Terminal 3: la demo contra ese move_group
ros2 run m3_8_moveit_cpp moveit_demo
```

```text
[INFO] [scene_builder]: Escena aplicada: mesa, pared, bloqueo
```

`get_planning_scene` con `components: 8` (`WORLD_OBJECT_NAMES`) devuelve los tres objetos: `id='bloqueo'`, `id='mesa'` e `id='pared'` (comprobado tras el nodo de Python). La salida de la demo que sigue es la de la prueba con el nodo de C++.

La demo, lanzada con `ros2 run` y **sin parámetros**, carga el modelo de los topics `/robot_description` (lo publica `robot_state_publisher`) y `/robot_description_semantic` (lo publica `move_group` gracias a `publish_robot_description_semantic`). Salida real:

```text
[INFO] [moveit_demo]: Brazo listo: grupo manipulator, marco de planificación world, planificador ompl/RRTConnectkConfigDefault
[INFO] [moveit_demo]: [1/4] Objetivo articular: [1.00, -0.30, 1.50, 0.00, 1.30, 0.00] rad
[INFO] [moveit_demo]: Plan OK: 25 puntos, 2.36 s, longitud articular 2.24 rad
[INFO] [moveit_demo]: Ejecutado
[INFO] [moveit_demo]: [2/4] Objetivo cartesiano: prbt_tcp en (-0.22, 0.34, 0.45) m apuntando hacia abajo
[ERROR] [moveit_1773296035.moveit.ros.move_group_interface]: MoveGroupInterface::plan() failed or timeout reached
[WARN] [moveit_demo]: Intento 1 de 3 sin plan válido
...
[ERROR] [moveit_demo]: No se encontró un plan
[INFO] [moveit_demo]: Demo interrumpida por un error
```

Y en `move_group`:

```text
[move_group-5] [ERROR] [move_group.moveit.moveit.planners.ompl.planner_manager]: ./src/ompl/geometric/planners/rrt/src/RRTConnect.cpp:265 - manipulator/manipulator[RRTConnectkConfigDefault]: Unable to sample any valid st...
[move_group-5] [ERROR] [move_group.moveit.moveit.planners.ompl.model_based_planning_context]: Unable to solve the planning problem
[move_group-5] [ERROR] [move_group]: Planner 'OMPL' failed with error code GOAL_STATE_INVALID
```

- El **paso 1** funciona: la mesa y la pared no estorban.
- El **paso 2** falla con `GOAL_STATE_INVALID`: OMPL convierte la pose en una región de estados objetivo usando la IK, pero todas las configuraciones que ponen la herramienta dentro del bloqueo están en colisión, así que no puede muestrear ningún estado objetivo válido. No es un problema de camino, sino de objetivo: reintentar no sirve.

Sin `publish_robot_description_semantic`, la demo lanzada con `ros2 run` falla al arrancar con `Could not find parameter robot_description_semantic and did not receive robot_description_semantic via std_msgs::msg::String subscription within 10.000000 seconds` (lo comprobamos antes de añadir ese parámetro al launch).

![RViz con la mesa, la pared y el bloqueo en la escena del PRBT](../assets/3_8_ej2_escena.png)

## Ejercicio 3

**Coger y dejar (reto abierto).** Esta solución es un **esquema razonado**, no un paquete probado del curso: el reto admite muchas variantes y la herramienta adecuada para hacerlo bien es [MoveIt Task Constructor](https://moveit.picknik.ai/main/doc/tutorials/pick_and_place_with_moveit_task_constructor/pick_and_place_with_moveit_task_constructor.html). Partiendo de `moveit_demo.cpp`:

```mermaid
stateDiagram-v2
    [*] --> Aproximar: PTP u OMPL encima de la pieza
    Aproximar --> Bajar: LIN, 10 cm en z
    Bajar --> Adjuntar: attachObject
    Adjuntar --> Subir: LIN, 10 cm en z
    Subir --> Transportar: OMPL, esquiva obstáculos con la pieza
    Transportar --> Soltar: LIN hasta la mesa y detachObject
    Soltar --> [*]
```

1. Añade la pieza (una caja de 4 cm) y un obstáculo entre la posición de recogida y la de entrega.
2. **Aproximación** con OMPL a una pose 10 cm por encima de la pieza, con la herramienta hacia abajo.
3. **Bajada en línea recta** con Pilz LIN (`setPlanningPipelineId("pilz")`, `setPlannerId("LIN")`). LIN funciona aquí porque el brazo ya no está en la singularidad del reposo (ejercicio 1).
4. **Adjuntar**:

   ```cpp
   // touch_links: enlaces que pueden tocar la pieza sin que cuente como colisión
   move_group.attachObject("pieza", "prbt_tcp", {"prbt_flange", "prbt_link_5"});
   ```

   La pieza pasa de `world.collision_objects` a los objetos adjuntos del robot: desde ese momento se mueve con la herramienta y **se comprueba su colisión** con el entorno.
5. **Subida** con LIN y **transporte** con OMPL: el plan esquiva el obstáculo teniendo en cuenta también la pieza. Para comprobarlo, coloca el obstáculo de forma que el brazo solo pase sin pieza y verás que OMPL elige otro camino (o falla) con la pieza adjunta.
6. **Soltar**: bajada con LIN, `move_group.detachObject("pieza")` y retirada.

En Python (`moveit_py`), el paso 4 se hace dentro de `read_write()` con un `moveit_msgs/msg/AttachedCollisionObject` (`link_name = 'prbt_tcp'`, `object.operation = ADD`, `touch_links`) y `scene.process_attached_collision_object(...)`.

**Cómo saber que funciona:** `ros2 service call /get_planning_scene moveit_msgs/srv/GetPlanningScene "{components: {components: 4}}"` (`ROBOT_STATE_ATTACHED_OBJECTS`) debe listar la pieza adjunta mientras se transporta, y ninguna después de soltarla. En RViz, la pieza adjunta se dibuja de otro color y se mueve con la herramienta.

## Para saber más

- [Referencias del módulo «3.8 MoveIt 2 (opcional)»](../3_8_moveit2.md#8-para-saber-más)
- [Documentación de MoveIt 2 (rama main)](https://moveit.picknik.ai/main/index.html)
- [Conceptos de MoveIt](https://moveit.picknik.ai/main/doc/concepts/concepts.html) y [move_group](https://moveit.picknik.ai/main/doc/concepts/move_group.html)

[⬅ Volver al módulo 3.8](../3_8_moveit2.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
