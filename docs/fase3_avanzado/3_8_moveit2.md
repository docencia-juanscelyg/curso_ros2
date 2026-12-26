# 3.8 MoveIt 2 (opcional)

[⬅ Anterior](3_7_percepcion.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_9_distribuido_microros.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Arquitectura: move_group y sus piezas](#21-arquitectura-move_group-y-sus-piezas)
  - [2.2 La planning scene](#22-la-planning-scene)
  - [2.3 Planificadores e IK](#23-planificadores-e-ik)
  - [2.4 Dos formas de programar: MoveGroupInterface y MoveItPy](#24-dos-formas-de-programar-movegroupinterface-y-moveitpy)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.0 El brazo de ejemplo y la instalación](#30-el-brazo-de-ejemplo-y-la-instalación)
  - [3.1 Python](#31-python)
  - [3.2 C++](#32-c)
  - [3.3 Comparativa Python vs C++](#33-comparativa-python-vs-c)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

Este módulo es **opcional**: no lo necesitan los demás módulos ni el proyecto final. Merece la pena si tu robot tiene un brazo o vas a trabajar con manipuladores.

## Objetivos de aprendizaje

Al terminar este módulo serás capaz de:

- Explicar qué hace cada pieza de [MoveIt 2](https://moveit.picknik.ai/main/index.html): `move_group`, la planning scene, los planificadores, el plugin de cinemática inversa y la ejecución con ros2_control.
- Arrancar un brazo simulado con MoveIt y comprobar con la CLI de ROS 2 que sus controladores, acciones y servicios están activos.
- Planificar y ejecutar un objetivo articular y un objetivo cartesiano desde Python (`moveit_py`) y desde C++ (`MoveGroupInterface`).
- Añadir obstáculos a la planning scene y comprobar que el planificador los esquiva.
- Elegir entre un planificador por muestreo (OMPL) y uno industrial determinista (Pilz) según la tarea.

## 1. El problema

Una célula de trabajo tiene un brazo de 6 articulaciones y una caja en la mesa. Queremos que la herramienta vaya a un punto concreto, apuntando hacia abajo. Para eso hay que resolver la **cinemática inversa** (qué ángulos de las 6 juntas ponen la herramienta ahí; puede haber varias soluciones o ninguna), encontrar un camino que **no choque** con la caja ni consigo mismo, generar una **trayectoria** que respete los límites de velocidad y aceleración de cada motor y, por último, mandarla al controlador y comprobar que se cumple. Escribir todo eso a mano para cada brazo es un proyecto entero.

```mermaid
flowchart LR
    G["objetivo:<br/>herramienta en (x, y, z)<br/>apuntando hacia abajo"] --> A["mi nodo<br/>(todo a mano)"]
    A -.->|"¿qué ángulos?<br/>IK con 8 soluciones"| Q1["cinemática<br/>inversa"]
    A -.->|"¿choca con la caja?<br/>¿y consigo mismo?"| Q2["colisiones"]
    A -.->|"¿respeta límites<br/>de velocidad?"| Q3["trayectoria"]
    A -->|"/joint_trajectory"| C[controlador]
    C --> H["brazo"]
    class A,C rosnode
    class Q1,Q2,Q3 bad
    class H hw
    class G param
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#4e342e,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
```

## 2. La solución

[MoveIt 2](https://moveit.picknik.ai/main/doc/concepts/concepts.html) es el marco de manipulación de ROS 2. Tú das el **objetivo** (unos ángulos, una pose de la herramienta o un estado con nombre) y MoveIt se encarga de la IK, de las colisiones, de generar una trayectoria válida y de ejecutarla con [ros2_control](https://control.ros.org/lyrical/) (módulo 3.6).

**Cuándo usarlo:** brazos y manipuladores móviles con varias articulaciones, cuando hay obstáculos o la pose de la herramienta importa. **Cuándo no:** un robot móvil que navega (para eso está Nav2 o EasyNav, módulos 3.2–3.4), un mecanismo de 1–2 juntas que se controla directamente, o un bucle de control reactivo a alta frecuencia (para eso existe [MoveIt Servo](https://moveit.picknik.ai/main/doc/examples/realtime_servo/realtime_servo_tutorial.html), que no planifica: sigue consignas de velocidad).

### 2.1 Arquitectura: move_group y sus piezas

El corazón de MoveIt es el nodo [`move_group`](https://moveit.picknik.ai/main/doc/concepts/move_group.html). No sabe nada del brazo hasta que recibe sus parámetros: el **URDF** (geometría y juntas), el **SRDF** (grupos de planificación, pares de enlaces que nunca chocan), la configuración de **cinemática** y los **límites**. Ofrece acciones y servicios a los clientes (tu programa, RViz) y ejecuta las trayectorias a través de ros2_control.

```mermaid
flowchart LR
    subgraph clientes [Clientes]
        CPP[moveit_demo C++<br/>MoveGroupInterface]
        RV[RViz<br/>plugin MotionPlanning]
    end
    subgraph mg [move_group]
        PSM[(planning scene<br/>monitor)]
        PP[pipeline de planificación<br/>OMPL / Pilz + adaptadores]
        IK[(plugin de IK<br/>IKFast)]
        TEM[gestor de ejecución<br/>de trayectorias]
    end
    CPP -->|"acción"| MA[["/move_action"]]
    RV --> MA
    CPP -->|"servicio"| APS{{"/apply_planning_scene"}}
    MA --> PP
    APS --> PSM
    PP --> IK
    PP --> PSM
    PP --> TEM
    TEM --> FJT[["/prbt_arm_controller/<br/>follow_joint_trajectory"]]
    FJT --> RC[ros2_control_node]
    RC --> HW["hardware simulado<br/>mock_components"]
    RC --> JS(["/joint_states"])
    JS --> PSM
    PSM --> MPS(["/monitored_planning_scene"])
    MPS --> RV
    class CPP,RV,PP,TEM,RC rosnode
    class MA,FJT action
    class APS service
    class JS,MPS topic
    class PSM,IK param
    class HW hw
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef service fill:#ef6c00,stroke:#e65100,color:#ffffff
    classDef action fill:#6a1b9a,stroke:#4a148c,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#4e342e,color:#ffffff
```

El ciclo completo de una orden «planifica y ejecuta»:

```mermaid
sequenceDiagram
    participant D as moveit_demo
    participant M as move_group
    participant C as prbt_arm_controller
    D->>M: /move_action (objetivo, solo planificar)
    M->>M: IK si el objetivo es una pose
    M->>M: OMPL busca un camino libre en la planning scene
    M->>M: adaptadores: parametrizar en tiempo y validar
    M-->>D: resultado con la trayectoria
    D->>M: /execute_trajectory (trayectoria)
    M->>C: follow_joint_trajectory
    C-->>M: feedback y resultado
    M-->>D: resultado SUCCESS
```

### 2.2 La planning scene

La [planning scene](https://moveit.picknik.ai/main/doc/concepts/planning_scene_monitor.html) es la imagen del mundo que tiene MoveIt: el **estado actual del robot** (lo actualiza con `/joint_states`), los **objetos de colisión** (cajas, mallas, octomaps de sensores), los **objetos agarrados** y la **matriz de colisiones permitidas** (ACM, del SRDF). Todo plan se comprueba contra ella. Se modifica con mensajes normales de ROS 2: `moveit_msgs/msg/CollisionObject` dentro de un `PlanningScene`, enviado al servicio `/apply_planning_scene` (o, desde Python con `moveit_py`, directamente sobre el monitor de la escena).

### 2.3 Planificadores e IK

MoveIt carga **pipelines de planificación**: un planificador más una cadena de **adaptadores** que preparan la petición (por ejemplo, comprobar que el estado inicial no está en colisión) y procesan la respuesta (parametrizar la trayectoria en tiempo, validarla contra la escena).

| | [OMPL](https://moveit.picknik.ai/main/doc/examples/ompl_interface/ompl_interface_tutorial.html) | [Pilz](https://moveit.picknik.ai/main/doc/how_to_guides/pilz_industrial_motion_planner/pilz_industrial_motion_planner.html) |
|---|---|---|
| Tipo | Muestreo aleatorio (RRTConnect, PRM...) | Trayectorias analíticas: PTP, LIN, CIRC |
| ¿Esquiva obstáculos? | Sí, busca un camino libre | **No**: genera la trayectoria y, como mucho, se valida después |
| Repetibilidad | Cada plan puede ser distinto | Siempre el mismo plan |
| Uso típico | Entornos con obstáculos | Células industriales: rectas, arcos, movimientos «de catálogo» |

La [cinemática inversa](https://moveit.picknik.ai/main/doc/concepts/kinematics.html) la resuelve un **plugin**. El genérico es KDL (numérico); el PRBT trae uno [IKFast](https://moveit.picknik.ai/main/doc/examples/ikfast/ikfast_tutorial.html), generado de forma analítica para ese brazo: más rápido y devuelve todas las soluciones.

### 2.4 Dos formas de programar: MoveGroupInterface y MoveItPy

```mermaid
flowchart TB
    subgraph c [C++: cliente de move_group]
        N1[moveit_demo<br/>MoveGroupInterface] -->|"acciones y servicios"| MG[move_group<br/>escena + planificadores]
    end
    subgraph p [Python: MoveItPy, sin move_group]
        N2["moveit_demo<br/>MoveItPy = MoveItCpp<br/>escena + planificadores<br/>en el mismo proceso"]
    end
    MG --> RC1[ros2_control]
    N2 --> RC2[ros2_control]
    class N1,MG,N2,RC1,RC2 rosnode
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
```

- **C++, [`MoveGroupInterface`](https://moveit.picknik.ai/main/doc/examples/move_group_interface/move_group_interface_tutorial.html):** cliente ligero de `move_group`. Varios clientes (tu programa, RViz) comparten la misma escena.
- **Python, [`moveit_py`](https://moveit.picknik.ai/main/doc/examples/motion_planning_python_api/motion_planning_python_api_tutorial.html):** enlaces de Python de [`MoveItCpp`](https://moveit.picknik.ai/main/doc/examples/moveit_cpp/moveitcpp_tutorial.html). El proceso contiene su propia escena y sus planificadores: no hace falta `move_group`, pero el nodo necesita **todos** sus parámetros.

`MoveItCpp` también existe en C++, y `MoveGroupInterface` no existe en Python (`moveit_commander` era de ROS 1). Por eso el curso usa una API distinta en cada lenguaje, con el mismo comportamiento.

## 3. Ejemplo guiado

### 3.0 El brazo de ejemplo y la instalación

> **Por qué el PRBT y no el Panda.** Los tutoriales de MoveIt usan el brazo Panda. El curso usa el brazo industrial **Pilz PRBT**, que trae configurado el planificador industrial de Pilz además de OMPL y se instala con apt: `moveit_resources_prbt_support` (URDF), `moveit_resources_prbt_moveit_config` (SRDF y configuración) y `moveit_resources_prbt_ikfast_manipulator_plugin` (IK). Todo el módulo (configuración, salidas y capturas) está hecho con él. La configuración del Panda también está en apt para Lyrical (`ros-lyrical-moveit-resources-panda-moveit-config`); si la prefieres, tendrás que cambiar el nombre del grupo, los enlaces y las posiciones de los objetivos (no se ha probado en el curso).

Todas las dependencias están en los `package.xml` de los dos paquetes, así que basta con rosdep. Si ya tienes MoveIt, lo nuevo será `moveit_py` y los paquetes del PRBT (`ros-lyrical-moveit-py`, `ros-lyrical-moveit-resources-prbt-*`):

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-select m3_8_moveit_py m3_8_moveit_cpp
source install/setup.bash
```

Versión usada: MoveIt **2.15.2** (Lyrical, diciembre de 2026).

Los dos ejemplos hacen exactamente lo mismo, en cuatro pasos:

1. **Objetivo articular:** las 6 juntas a `[1.00, -0.30, 1.50, 0.00, 1.30, 0.00]` rad.
2. **Objetivo cartesiano:** la herramienta (`prbt_tcp`) en (-0.22, 0.34, 0.45) m apuntando hacia abajo. MoveIt resuelve la IK.
3. **Plan de vuelta** al objetivo articular, sin ejecutarlo: es la referencia.
4. **Obstáculo:** una caja de 15 × 15 × 30 cm justo en el camino de vuelta; se **replanifica** y se ejecuta. El plan nuevo rodea la caja y es más largo.

Por cada plan se escribe el número de puntos, la duración y la **longitud articular** (la suma de lo que se mueven las juntas), que permite comparar el plan con y sin caja.

![RViz con el PRBT rodeando la caja durante el paso 4](assets/3_8_prbt_rviz.png)

### 3.1 Python

Paquete [`m3_8_moveit_py`](../../ros2_ws/src/m3_8_moveit_py):

```text
m3_8_moveit_py/
├── package.xml                 # moveit_py, PRBT, ros2_control... (todo con rosdep)
├── setup.py / setup.cfg
├── config/
│   ├── moveit_py.yaml          # opciones de MoveItPy: escena, pipelines, petición
│   └── prbt_demo.rviz          # RViz: escena y plan, con la cámara sobre el brazo
├── launch/
│   ├── demo.launch.py          # ros2_control + moveit_demo (+ RViz)
│   └── prbt_params.py          # prbt_parameters(): URDF, SRDF, IK, límites, planificadores
└── m3_8_moveit_py/
    └── moveit_demo.py
```

**Los parámetros del brazo** ([prbt_params.py](../../ros2_ws/src/m3_8_moveit_py/launch/prbt_params.py)). Se construyen a mano, sin `MoveItConfigsBuilder`, para que se vea qué necesita MoveIt. Lo más importante:

```python
urdf = xacro.process_file(os.path.join(support, 'urdf', 'prbt.xacro')).toxml()
srdf = xacro.process_file(os.path.join(config, 'config', 'prbt.srdf.xacro')).toxml()
# ERROR TÍPICO: cargar solo el ompl_planning.yaml del PRBT. Ese archivo no
# trae 'planning_plugins' ni los adaptadores, así que move_group arranca
# sin planificador. Hay que completarlo, como se hace aquí.
ompl: dict[str, Any] = {
    'planning_plugins': ['ompl_interface/OMPLPlanner'],
    'request_adapters': [...],
    'response_adapters': [
        'default_planning_response_adapters/AddTimeOptimalParameterization',
        'default_planning_response_adapters/ValidateSolution',
        # Publica cada plan en /display_planned_path para que RViz lo dibuje.
        'default_planning_response_adapters/DisplayMotionPath',
    ],
}
ompl.update(load_yaml(CONFIG_PKG, 'config/ompl_planning.yaml'))
ompl['manipulator']['longest_valid_segment_fraction'] = 0.001
```

`DisplayMotionPath` es el adaptador que publica el plan para RViz: en MoveIt 2 ya no lo hace `move_group` por su cuenta, y sin él RViz no dibuja ningún plan. El último ajuste hace que OMPL compruebe las colisiones en tramos más cortos. Con el valor por defecto, en las primeras pruebas OMPL devolvía caminos que rozaban la caja y el adaptador `ValidateSolution` los rechazaba (`Found a contact between 'caja' ... and 'prbt_link_2'`).

**La configuración de MoveItPy** ([config/moveit_py.yaml](../../ros2_ws/src/m3_8_moveit_py/config/moveit_py.yaml)) indica qué pipelines cargar, de qué topics lee el estado y la petición de planificación de la demo:

```yaml
planning_pipelines:
  pipeline_names: ["ompl", "pilz"]
demo:
  plan_request_params:
    planning_pipeline: ompl
    planner_id: "RRTConnectkConfigDefault"
    planning_time: 5.0
    max_velocity_scaling_factor: 0.5
    max_acceleration_scaling_factor: 0.5
```

**El launch** ([demo.launch.py](../../ros2_ws/src/m3_8_moveit_py/launch/demo.launch.py)) arranca `robot_state_publisher`, `ros2_control_node` con los dos controladores y el nodo de la demo. **No hay `move_group`**: el nodo recibe todos los parámetros.

```python
# ERROR TÍPICO: poner aquí un name distinto del node_name de MoveItPy:
# el nodo arranca sin parámetros y falla con «robot_description not found».
demo = Node(
    package='m3_8_moveit_py', executable='moveit_demo', name='moveit_demo',
    output='screen', parameters=[params, moveit_py_params])
```

**El nodo** ([moveit_demo.py](../../ros2_ws/src/m3_8_moveit_py/m3_8_moveit_py/moveit_demo.py)):

```python
rclpy.init(args=args)                       # antes de crear MoveItPy
robot = MoveItPy(node_name='moveit_demo')   # = name del Node en el launch
arm = robot.get_planning_component('manipulator')
request = PlanRequestParameters(robot, 'demo')   # lee demo.plan_request_params.*

# 1) Objetivo articular: un RobotState con los 6 ángulos
joint_goal = RobotState(robot.get_robot_model())
joint_goal.set_joint_group_positions('manipulator', np.array(JOINT_GOAL))
arm.set_start_state_to_current_state()
arm.set_goal_state(robot_state=joint_goal)
result = arm.plan(single_plan_parameters=request)
robot.execute(result.trajectory, controllers=[])

# 2) Objetivo cartesiano: pose de prbt_tcp en world
arm.set_goal_state(pose_stamped_msg=target, pose_link='prbt_tcp')

# 4) Obstáculo: se modifica la escena con un bloqueo de escritura
with robot.get_planning_scene_monitor().read_write() as scene:
    scene.apply_collision_object(make_box())
    scene.current_state.update()
```

`plan()` se reintenta hasta 3 veces: OMPL es aleatorio y un intento fallido no significa que no haya solución. Al terminar, el nodo llama a `robot.shutdown()` y `rclpy.try_shutdown()`; `MoveItPy` no es un nodo de rclpy, así que no hay `destroy_node()`.

**Ejecución y salida real** (filtrada a los mensajes de la demo):

```bash
ros2 launch m3_8_moveit_py demo.launch.py          # rviz:=true para verlo
```

```text
[moveit_demo-5] [INFO] [moveit_demo]: Brazo listo: grupo manipulator, marco de planificación world, planificador ompl/RRTConnectkConfigDefault
[moveit_demo-5] [INFO] [moveit_demo]: [1/4] Objetivo articular: [1.00, -0.30, 1.50, 0.00, 1.30, 0.00] rad
[moveit_demo-5] [INFO] [moveit_demo]: Plan OK: 25 puntos, 2.36 s, longitud articular 2.24 rad
[moveit_demo-5] [INFO] [moveit_demo]: Ejecutado
[moveit_demo-5] [INFO] [moveit_demo]: [2/4] Objetivo cartesiano: prbt_tcp en (-0.22, 0.34, 0.45) m apuntando hacia abajo
[moveit_demo-5] [INFO] [moveit_demo]: Plan OK: 31 puntos, 2.99 s, longitud articular 2.00 rad
[moveit_demo-5] [INFO] [moveit_demo]: Ejecutado
[moveit_demo-5] [INFO] [moveit_demo]: [3/4] Plan de vuelta al objetivo articular, sin obstáculos
[moveit_demo-5] [INFO] [moveit_demo]: Plan OK: 31 puntos, 2.99 s, longitud articular 2.00 rad
[moveit_demo-5] [INFO] [moveit_demo]: [4/4] Caja añadida en (-0.40, 0.00, 0.45) m; se replanifica
[moveit_demo-5] [INFO] [moveit_demo]: Plan OK: 56 puntos, 5.50 s, longitud articular 4.66 rad
[moveit_demo-5] [INFO] [moveit_demo]: Ejecutado
[moveit_demo-5] [INFO] [moveit_demo]: Demo terminada
[ERROR] [moveit_demo-5]: process has died [pid 555704, exit code -11, ...]
```

Los pasos 1–3 dan siempre lo mismo: sin obstáculos, el camino simplificado es la recta en el espacio articular. El paso 4 cambia en cada ejecución porque OMPL es aleatorio; en las pruebas, la longitud con caja estuvo entre 3,06 y 4,86 rad, siempre bastante más que los 2,00 rad sin caja.

> **Nota de Lyrical: fallo al cerrar.** La última línea no es un error de la demo. Con MoveIt 2.15.2 en Lyrical, al destruirse `MoveItCpp` el proceso termina con un fallo de segmentación (código −11). `gdb` lo sitúa en el destructor del gestor de ejecución de trayectorias (`TrajectoryExecutionManager::~TrajectoryExecutionManager` → `rclcpp::CallbackGroup::~CallbackGroup`). Ocurre **después** de «Demo terminada», también sin llamar a `robot.shutdown()`, y le pasa igual a `move_group` en la versión C++. No afecta a los resultados; si en tu instalación ya no aparece, se ha corregido en MoveIt.

### 3.2 C++

Paquete [`m3_8_moveit_cpp`](../../ros2_ws/src/m3_8_moveit_cpp):

```text
m3_8_moveit_cpp/
├── package.xml
├── CMakeLists.txt
├── config/
│   ├── prbt_demo.rviz            # RViz de la demo: escena y plan
│   └── prbt_motion_planning.rviz # RViz con el plugin MotionPlanning
├── launch/
│   ├── prbt_moveit.launch.py   # ros2_control + move_group (+ RViz)
│   ├── demo.launch.py          # prbt_moveit.launch.py + moveit_demo
│   └── prbt_params.py          # la misma función que en Python
└── src/moveit_demo.cpp
```

**El launch del brazo** ([prbt_moveit.launch.py](../../ros2_ws/src/m3_8_moveit_cpp/launch/prbt_moveit.launch.py)) arranca lo mismo que el de Python más `move_group`, que es quien tiene la escena y los planificadores. `publish_robot_description_semantic` hace que publique el SRDF en un topic, para que un cliente sin parámetros (ejercicio 2) pueda cargar el modelo. Se puede usar solo, para planificar desde RViz arrastrando el marcador de la herramienta:

```bash
ros2 launch m3_8_moveit_cpp prbt_moveit.launch.py rviz:=true
```

El launch abre RViz con [config/prbt_motion_planning.rviz](../../ros2_ws/src/m3_8_moveit_cpp/config/prbt_motion_planning.rviz), no con el `moveit.rviz` del PRBT: ese archivo no trae el plugin MotionPlanning (solo PlanningScene y Trajectory) y su cámara apenas enseña la base del brazo. Además, al nodo de RViz se le pasa el pipeline por defecto, porque el panel MotionPlanning no se lo pregunta a `move_group`:

```python
# ERROR TÍPICO: no decirle a RViz qué pipeline usar. Sin estos parámetros el
# panel elige «pilz» sin planificador y al pulsar Plan falla con
# «planner ID '' does not exist».
{'default_planning_pipeline': params['default_planning_pipeline'],
 'move_group.default_planning_pipeline': params['default_planning_pipeline']}
```

Las dos demos abren `config/prbt_demo.rviz`, que muestra la escena y el plan con su rastro, sin el marcador de MotionPlanning (la demo no lo usa y confundiría).

**CMakeLists.txt.** MoveIt exporta un *target* por biblioteca; se enlaza con ellos (no con `ament_target_dependencies`, obsoleto en Lyrical):

```cmake
find_package(moveit_ros_planning_interface REQUIRED)
target_link_libraries(moveit_demo
  rclcpp::rclcpp
  ${geometry_msgs_TARGETS} ${moveit_msgs_TARGETS} ${shape_msgs_TARGETS}
  moveit_ros_planning_interface::moveit_move_group_interface
  moveit_ros_planning_interface::moveit_planning_scene_interface)
install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})
```

**El nodo** ([moveit_demo.cpp](../../ros2_ws/src/m3_8_moveit_cpp/src/moveit_demo.cpp)):

```cpp
// El nodo recibe URDF, SRDF y cinemática como parámetros del launch.
auto node = std::make_shared<rclcpp::Node>(
  "moveit_demo",
  rclcpp::NodeOptions().automatically_declare_parameters_from_overrides(true));
// spin en otro hilo: plan() y execute() bloquean y el nodo tiene que seguir
// recibiendo /joint_states y las respuestas de las acciones.
rclcpp::executors::SingleThreadedExecutor executor;
executor.add_node(node);
std::thread spinner([&executor]() {executor.spin();});

MoveGroupInterface move_group(node, "manipulator");
move_group.setPlanningPipelineId("ompl");
move_group.setPlannerId("RRTConnectkConfigDefault");

// 1) Objetivo articular
move_group.setStartStateToCurrentState();
move_group.setJointValueTarget(kJointGoal);
MoveGroupInterface::Plan plan;
if (static_cast<bool>(move_group.plan(plan))) {
  move_group.execute(plan);
}

// 2) Objetivo cartesiano: el segundo argumento dice QUÉ enlace va a la pose
move_group.setPoseTarget(target, "prbt_tcp");

// 4) Obstáculo: applyCollisionObject espera la confirmación de move_group
moveit::planning_interface::PlanningSceneInterface scene;
scene.applyCollisionObject(box);
```

**Ejecución y salida real** (filtrada):

```bash
ros2 launch m3_8_moveit_cpp demo.launch.py          # rviz:=true para verlo
```

```text
[move_group-5] You can start planning now!
[moveit_demo-6] [INFO] [moveit_demo]: Brazo listo: grupo manipulator, marco de planificación world, planificador ompl/RRTConnectkConfigDefault
[moveit_demo-6] [INFO] [moveit_demo]: [1/4] Objetivo articular: [1.00, -0.30, 1.50, 0.00, 1.30, 0.00] rad
[moveit_demo-6] [INFO] [moveit_demo]: Plan OK: 25 puntos, 2.36 s, longitud articular 2.24 rad
[moveit_demo-6] [INFO] [moveit_demo]: Ejecutado
[moveit_demo-6] [INFO] [moveit_demo]: [2/4] Objetivo cartesiano: prbt_tcp en (-0.22, 0.34, 0.45) m apuntando hacia abajo
[moveit_demo-6] [INFO] [moveit_demo]: Plan OK: 31 puntos, 2.99 s, longitud articular 2.00 rad
[moveit_demo-6] [INFO] [moveit_demo]: Ejecutado
[moveit_demo-6] [INFO] [moveit_demo]: [3/4] Plan de vuelta al objetivo articular, sin obstáculos
[moveit_demo-6] [INFO] [moveit_demo]: Plan OK: 31 puntos, 2.99 s, longitud articular 2.00 rad
[moveit_demo-6] [INFO] [moveit_demo]: [4/4] Caja añadida en (-0.40, 0.00, 0.45) m; se replanifica
[moveit_demo-6] [INFO] [moveit_demo]: Plan OK: 50 puntos, 4.87 s, longitud articular 3.99 rad
[moveit_demo-6] [INFO] [moveit_demo]: Ejecutado
[moveit_demo-6] [INFO] [moveit_demo]: Demo terminada
[ERROR] [move_group-5]: process has died [pid 559450, exit code -15, ...]
```

Al cerrar, `move_group` sufre el mismo fallo que `MoveItPy` (nota de la sección 3.1): imprime un `Stack trace` y termina con un fallo de segmentación (código −11) o, si se queda bloqueado más de 5 s, launch lo mata con SIGTERM (código −15). En las pruebas salieron los dos códigos.

Otros mensajes que verás y que **no** son problemas:

- `No 3D sensor plugin(s) defined for octomap updates` (ERROR): no hemos configurado cámaras de profundidad para el octomap.
- `Publisher already registered for node name: 'moveit_demo'` (WARN, solo C++): dentro del proceso hay otro nodo con el mismo nombre, creado por `MoveGroupInterface`; los dos comparten el publicador de `/rosout`.
- `Could not enable FIFO RT scheduling policy` (WARN): ros2_control no tiene permisos de tiempo real; en simulación no importa (módulo 3.6).

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`moveit_py`) | C++ (`MoveGroupInterface`) |
|---|---|---|
| Dónde se planifica | En el propio proceso (`MoveItCpp`) | En `move_group`, a través de acciones |
| Nodos en marcha | `robot_state_publisher`, `ros2_control_node`, `moveit_demo` | Los mismos más `move_group` |
| Parámetros del nodo de la demo | Todos: modelo, pipelines, controladores y `moveit_py.yaml` | Solo el modelo (URDF, SRDF, cinemática, límites) |
| Elegir planificador | `PlanRequestParameters(robot, 'demo')` desde parámetros | `setPlanningPipelineId()` / `setPlannerId()` |
| Objetivo cartesiano | `set_goal_state(pose_stamped_msg=..., pose_link=...)` | `setPoseTarget(pose, "prbt_tcp")` |
| Añadir la caja | `read_write()` + `apply_collision_object()` sobre su escena | `PlanningSceneInterface::applyCollisionObject()` → servicio de `move_group` |
| Spin | `MoveItPy` lanza su propio hilo | Hay que hacer `spin` en un hilo aparte |
| ¿Otros clientes ven la caja? | Solo si se publica la escena (`/monitored_planning_scene`) | Sí: la escena es la de `move_group` |
| Resultados (pasos 1–3) | Idénticos | Idénticos |

## 4. Inspección y depuración

Con `prbt_moveit.launch.py` en marcha (salida real):

```text
$ ros2 control list_controllers
joint_state_broadcaster joint_state_broadcaster/JointStateBroadcaster          active
prbt_arm_controller     joint_trajectory_controller/JointTrajectoryController  active
$ ros2 action list
/execute_trajectory
/move_action
/prbt_arm_controller/follow_joint_trajectory
$ ros2 service list | grep -E "plan|scene|ik"
/apply_planning_scene
/compute_ik
/get_planner_params
/get_planning_scene
/plan_kinematic_path
/query_planner_interface
/set_planner_params
$ ros2 topic list | grep -E "display|monitored|joint_states|robot_description"
/display_contacts
/display_planned_path
/joint_states
/monitored_planning_scene
/robot_description
/robot_description_semantic
$ ros2 param get /move_group planning_pipelines
String values are: ['ompl', 'pilz']
$ ros2 param get /move_group robot_description_kinematics.manipulator.kinematics_solver
String value is: prbt_manipulator/IKFastKinematicsPlugin
$ ros2 topic echo --once --field position /joint_states
array('d', [0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
```

- Si `list_controllers` no muestra los dos controladores `active`, MoveIt podrá planificar pero no ejecutar.
- `/move_action` y `/execute_trajectory` son las acciones que usa `MoveGroupInterface`; `/compute_ik` resuelve la IK sin planificar.
- Para ver qué objetos hay en la escena: `ros2 service call /get_planning_scene moveit_msgs/srv/GetPlanningScene "{components: {components: 8}}"` (8 = `WORLD_OBJECT_NAMES`).
- En RViz, el plugin **MotionPlanning** muestra la escena, el plan (`/display_planned_path`) y permite planificar arrastrando el marcador interactivo. Los contactos de un plan rechazado se publican en `/display_contacts`.
- La configuración del curso activa la casilla **External Comm.** del panel: así el panel también obedece a los topics `/rviz/moveit/*`. Por ejemplo, `ros2 topic pub --once /rviz/moveit/update_custom_goal_state moveit_msgs/msg/RobotState "{joint_state: {name: [...], position: [...]}}"` coloca el objetivo y `ros2 topic pub --once /rviz/moveit/plan std_msgs/msg/Empty "{}"` equivale a pulsar **Plan**. Es lo que usa el script de capturas del curso.
- Cuando un plan falla, el motivo está en la salida de `move_group` (C++) o del propio nodo (Python): `GOAL_STATE_INVALID`, `INVALID_MOTION_PLAN`, `Found a contact between ...`.

![Plugin MotionPlanning de RViz: el brazo actual en gris, el plan en morado y el objetivo naranja con su marcador interactivo](assets/3_8_rviz_motionplanning.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| Al pulsar **Plan** en RViz: `Cannot service planning request because planner ID '' does not exist` | El panel MotionPlanning eligió el pipeline `pilz` sin planificador | Pasa `default_planning_pipeline` y `move_group.default_planning_pipeline` al nodo de RViz, o elige `ompl` en la pestaña Context |
| RViz no dibuja ningún plan aunque se planifique bien | Falta el adaptador `DisplayMotionPath`: nadie publica en `/display_planned_path` | Añádelo a los `response_adapters` de cada pipeline |
| RViz no muestra el panel MotionPlanning | Se abrió el `moveit.rviz` del PRBT, que no trae ese plugin | Usa `config/prbt_motion_planning.rviz` (lo hace `prbt_moveit.launch.py`) |
| `rosdep install` falla con `moveit_fake_controller_manager` | Se ha clonado `moveit_resources` (rama `ros2`) para usar el Panda | No lo clones: instala `ros-lyrical-moveit-resources-panda-moveit-config` con apt, o usa el PRBT (sección 3.0) |
| `move_group` arranca sin planificador OMPL | El `ompl_planning.yaml` del brazo no trae `planning_plugins` | Complétalo con plugin y adaptadores (`prbt_params.py`) |
| El launch falla con `Expected 'value' to be one of [...] but got '()'` | Una lista vacía (`'request_adapters': []`) en un diccionario de parámetros | No declares la clave si no hay elementos |
| Pilz «planifica» atravesando la caja | Pipeline de Pilz sin el adaptador `ValidateSolution`: Pilz no comprueba colisiones | Añade `ValidateSolution` como adaptador de respuesta |
| `Unable to parse SRDF` / `Could not find parameter robot_description_semantic` | El nodo cliente no tiene el SRDF | Pásale los parámetros del modelo o activa `publish_robot_description_semantic` en `move_group` |
| `Failed to fetch current robot state` | El nodo C++ no hace `spin`, o no llega `/joint_states` | Executor en un hilo aparte; comprueba `joint_state_broadcaster` |
| Python: `Parameter 'X.plan_request_params.plan_request_params...' not found` | Se pasó `'plan_request_params'` como espacio de nombres a `PlanRequestParameters` | Pasa el prefijo (`'demo'`); MoveItPy añade `.plan_request_params` |
| `ValidateSolution failed ... INVALID_MOTION_PLAN` con OMPL | OMPL validó el camino con tramos demasiado largos | Baja `longest_valid_segment_fraction` y reintenta el plan |
| `GOAL_STATE_INVALID` en un objetivo cartesiano | La pose está en colisión o fuera de alcance: ninguna solución de IK es válida | Cambia la pose o quita el obstáculo; prueba con `/compute_ik` |
| La herramienta acaba desplazada respecto a la pose pedida | `setPoseTarget` sin enlace: MoveIt usa el último del grupo (`prbt_flange`) | Indica el enlace: `setPoseTarget(pose, "prbt_tcp")` / `pose_link=` |
| Todos los planes fallan tras añadir una mesa | La mesa toca la base del robot: el estado inicial está en colisión | Deja un margen (1 cm) o permite esa colisión en la ACM |
| El cliente arranca antes que `move_group` y falla | Carrera en el arranque | `TimerAction` o esperar a las acciones antes de planificar |

## 6. Ejercicios

Las soluciones están en [soluciones/3_8_moveit2.md](soluciones/3_8_moveit2.md).

**Ejercicio 1: planificar con distintos planificadores.** Las dos demos aceptan los argumentos `pipeline` y `planner_id`. Ejecútalas con Pilz PTP (`pipeline:=pilz planner_id:=PTP`) y Pilz LIN (`planner_id:=LIN`) y compara con OMPL. ¿Qué pasos funcionan con cada planificador y por qué? ¿Qué diferencia ves entre los planes de OMPL y PTP en los pasos 1–3?

<details><summary>Pista</summary>

Lee los mensajes de error de `move_group` (C++) o del propio nodo (Python), no solo los de la demo. Piensa en qué hace cada planificador cuando hay un obstáculo, y en dónde empieza el brazo en el paso 1: todas las juntas a cero, con el brazo estirado hacia arriba.

</details>

[Ver solución](soluciones/3_8_moveit2.md#ejercicio-1)

**Ejercicio 2: añadir obstáculos.** Escribe un nodo `scene_builder` (en Python y en C++) que añada a la escena de `move_group` una **mesa** bajo el brazo y una **pared** detrás, usando directamente el servicio `/apply_planning_scene` (sin `PlanningSceneInterface`). Con el parámetro `block_goal:=true`, que añada además un bloque justo en el objetivo cartesiano de la demo. Comprueba la escena con `ros2 service call` y ejecuta la demo de C++ contra ese `move_group`: ¿qué paso falla y con qué error?

<details><summary>Pista</summary>

Arranca `prbt_moveit.launch.py`, luego tu nodo y luego `ros2 run m3_8_moveit_cpp moveit_demo`. El mensaje es `moveit_msgs/msg/PlanningScene` con `is_diff: true`; los objetos van en `world.collision_objects`. Cuidado con la altura de la mesa: la base del robot está en z = 0.

</details>

[Ver solución](soluciones/3_8_moveit2.md#ejercicio-2)

**Ejercicio 3 (reto abierto): coger y dejar.** Convierte la caja en una pieza que el brazo «coge»: llévalo encima de la pieza, **adjúntala** a la herramienta (`AttachedCollisionObject`), muévete a otra posición esquivando un obstáculo y suéltala. Comprueba que, mientras está adjunta, el planificador evita que la pieza choque. Opcional: haz los tramos de aproximación y retirada en línea recta con Pilz LIN.

<details><summary>Pista</summary>

`MoveGroupInterface::attachObject()` / `detachObject()` en C++; en Python, `scene.process_attached_collision_object()` dentro de `read_write()`. Para que la pieza adjunta no «choque» con la herramienta que la sujeta, indica los enlaces que pueden tocarla (`touch_links`). Para el problema completo existe [MoveIt Task Constructor](https://moveit.picknik.ai/main/doc/tutorials/pick_and_place_with_moveit_task_constructor/pick_and_place_with_moveit_task_constructor.html).

</details>

[Ver solución](soluciones/3_8_moveit2.md#ejercicio-3)

## 7. Resumen

- MoveIt 2 resuelve el problema completo de mover un brazo: IK, colisiones, trayectoria y ejecución con ros2_control.
- `move_group` necesita URDF, SRDF, cinemática, límites, pipelines de planificación y controladores; sin ellos no sabe nada del brazo.
- La planning scene contiene el estado del robot y los objetos de colisión; se modifica con mensajes de ROS 2 (`/apply_planning_scene`).
- OMPL busca caminos libres de forma aleatoria; Pilz genera trayectorias deterministas (PTP, LIN, CIRC) pero no esquiva obstáculos.
- En C++, `MoveGroupInterface` es un cliente de `move_group`; en Python, `moveit_py` lleva `MoveItCpp` dentro del proceso.
- El curso usa el brazo PRBT, instalado con rosdep desde apt; la configuración del Panda de los tutoriales oficiales también está en apt para Lyrical.
- Un plan se valida siempre contra la escena (`ValidateSolution`): sin esa comprobación, un plan puede atravesar obstáculos.

## 8. Para saber más

- [Documentación de MoveIt 2 (rama main)](https://moveit.picknik.ai/main/index.html)
- [Conceptos de MoveIt](https://moveit.picknik.ai/main/doc/concepts/concepts.html) y [move_group](https://moveit.picknik.ai/main/doc/concepts/move_group.html)
- [Planning scene monitor](https://moveit.picknik.ai/main/doc/concepts/planning_scene_monitor.html)
- [Planificación de movimientos](https://moveit.picknik.ai/main/doc/concepts/motion_planning.html) y [procesado de trayectorias](https://moveit.picknik.ai/main/doc/concepts/trajectory_processing.html)
- [Cinemática](https://moveit.picknik.ai/main/doc/concepts/kinematics.html) e [IKFast](https://moveit.picknik.ai/main/doc/examples/ikfast/ikfast_tutorial.html)
- [Tutorial de MoveGroupInterface (C++)](https://moveit.picknik.ai/main/doc/examples/move_group_interface/move_group_interface_tutorial.html)
- [Tutorial de la API de Python (moveit_py)](https://moveit.picknik.ai/main/doc/examples/motion_planning_python_api/motion_planning_python_api_tutorial.html)
- [MoveItCpp](https://moveit.picknik.ai/main/doc/examples/moveit_cpp/moveitcpp_tutorial.html)
- [Planning scene a través de la API de ROS](https://moveit.picknik.ai/main/doc/examples/planning_scene_ros_api/planning_scene_ros_api_tutorial.html)
- [URDF y SRDF en MoveIt](https://moveit.picknik.ai/main/doc/examples/urdf_srdf/urdf_srdf_tutorial.html) y [MoveIt Setup Assistant](https://moveit.picknik.ai/main/doc/examples/setup_assistant/setup_assistant_tutorial.html)
- [OMPL en MoveIt](https://moveit.picknik.ai/main/doc/examples/ompl_interface/ompl_interface_tutorial.html) y [Pilz Industrial Motion Planner](https://moveit.picknik.ai/main/doc/how_to_guides/pilz_industrial_motion_planner/pilz_industrial_motion_planner.html)
- [Inicio rápido en RViz](https://moveit.picknik.ai/main/doc/tutorials/quickstart_in_rviz/quickstart_in_rviz_tutorial.html)
- [Componentes simulados de ros2_control (mock_components)](https://control.ros.org/lyrical/doc/ros2_control/hardware_interface/doc/mock_components_userdoc.html)
- [Código de MoveIt 2](https://github.com/moveit/moveit2) y [moveit_resources (brazos de ejemplo)](https://github.com/moveit/moveit_resources)

[⬅ Anterior](3_7_percepcion.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_9_distribuido_microros.md)
