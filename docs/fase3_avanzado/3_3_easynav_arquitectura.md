# 3.3 EasyNav: arquitectura

[⬅ Anterior](3_2_nav2.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_4_easynav_plugins_mapas.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Un proceso, un estado compartido](#21-un-proceso-un-estado-compartido)
  - [2.2 Dos ciclos: tiempo real y no tiempo real](#22-dos-ciclos-tiempo-real-y-no-tiempo-real)
  - [2.3 El NavState por dentro](#23-el-navstate-por-dentro)
  - [2.4 Cómo se le dan órdenes: /easynav_control](#24-cómo-se-le-dan-órdenes-easynav_control)
  - [2.5 EasyNav frente a Nav2](#25-easynav-frente-a-nav2)
  - [2.6 La configuración para curso_robot](#26-la-configuración-para-curso_robot)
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

- Explicar la arquitectura de [EasyNav](https://easynavigation.github.io/latest/developer_guide/design.html): un `SystemNode` que compone en un solo proceso los nodos de sensores, mapas, localización, planificación, control y recuperación, comunicados solo a través del **NavState**.
- Distinguir qué se ejecuta en el ciclo de tiempo real y qué en el de no tiempo real, y comprobar qué ocurre cuando el proceso no tiene permisos de tiempo real.
- Mandar objetivos a EasyNav de tres formas (`/goal_pose`, el protocolo `/easynav_control` y la acción `navigate_to_pose` del puente con Nav2) e interpretar sus mensajes ACCEPT, FEEDBACK y FINISHED.
- Escribir, en Python y en C++, un cliente que recorra una secuencia de objetivos con `GoalManagerClient`.
- Inspeccionar EasyNav en marcha con `ros2 easynav` (NavState, objetivos, tiempos de cada módulo, pausa y reanudación).

## 1. El problema

En el [módulo 3.2](3_2_nav2.md) el robot ya navega con Nav2, pero el sistema es una **cadena de servidores**: el `bt_navigator` ejecuta un árbol de comportamiento que llama por acciones al `planner_server`, este lee el costmap global, el `controller_server` lee el local, `velocity_smoother` y `collision_monitor` se encadenan por topics… Cada módulo es un nodo gestionado con sus propios topics, servicios y acciones. Añadir un módulo nuevo obliga a decidir **qué interfaces** expone, **quién lo llama** y **cómo encaja en el árbol**. Y analizar el sistema es difícil: el dato que usa el controlador ha pasado por varios procesos y colas de mensajes, y medir cuánto tarda cada paso o reproducir exactamente un fallo exige seguirlo a través de todos ellos.

```mermaid
flowchart LR
    BT[bt_navigator] -->|"acción"| PL[planner_server]
    BT -->|"acción"| CS[controller_server]
    BT -->|"acción"| BH[behavior_server]
    PL --> GC[("costmap global")]
    CS --> LC[("costmap local")]
    CS -->|"/cmd_vel_nav"| VS[velocity_smoother]
    VS -->|"/cmd_vel_smoothed"| CM[collision_monitor]
    CM -->|"/cmd_vel"| R[robot]
    NEW["módulo nuevo:<br/>¿qué interfaces?<br/>¿quién lo llama?"] -.-> BT
    class BT,PL,CS,BH,VS,CM rosnode
    class GC,LC param
    class R hw
    class NEW bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

### 2.1 Un proceso, un estado compartido

EasyNav (Easy Navigation, del Intelligent Robotics Lab de la URJC) parte de otra idea: **todos los módulos viven en el mismo proceso y solo se comunican a través de una estructura de datos compartida**, el `NavState`, que funciona como una pizarra (*blackboard*). Cada módulo lee de la pizarra lo que necesita y escribe en ella lo que produce. Ninguno conoce a los demás.

- **`system_main`** es el único ejecutable. Crea el **`SystemNode`** y, dentro de él, seis nodos de ROS 2 gestionados ([lifecycle](https://docs.ros.org/en/lyrical/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html)): `sensors_node`, `maps_manager_node`, `localizer_node`, `planner_node`, `controller_node` y `recovery_node`. El `SystemNode` los configura, los activa y los ejecuta en orden.
- **Cada nodo carga un plugin** con [pluginlib](https://docs.ros.org/en/lyrical/ROS-Framework/client-libraries/Working-with-Client-Libraries/Pluginlib.html), elegido por parámetro: el `CostmapMapsManager` o el `NavMapMapsManager`, el `AMCLLocalizer`, el `CostmapPlanner`, el `RegulatedPurePursuitController`… El módulo 3.4 trata los plugins en detalle.
- **El [NavState](https://easynavigation.github.io/latest/developer_guide/blackboard.html)** es un mapa clave → valor de tipos arbitrarios (`"robot_pose"` es un `nav_msgs/msg/Odometry`, `"map"` un `Costmap2D`, `"path"` un `nav_msgs/msg/Path`…). Como todo está en el mismo proceso, leerlo no copia mensajes ni atraviesa DDS.
- **Hacia fuera**, EasyNav sí usa ROS 2: se suscribe a los sensores (`/scan`), publica `/cmd_vel`, recibe órdenes por `/easynav_control` y publica para depurar el mapa, la ruta y las partículas.

```mermaid
flowchart TB
    subgraph SYS["proceso system_main (SystemNode)"]
        NS[("NavState<br/>goals · robot_pose · map<br/>path · cmd_vel · laser1 …")]
        SE[sensors_node] -->|"laser1"| NS
        MM[maps_manager_node] <-->|"map"| NS
        LO[localizer_node] <-->|"robot_pose"| NS
        PL[planner_node] <-->|"path"| NS
        CO[controller_node] <-->|"cmd_vel"| NS
        RE[recovery_node] <-->|"diagnostics.*"| NS
    end
    SCAN(["/scan"]) --> SE
    CTRL(["/easynav_control"]) <--> SYS
    CO --> CMD(["/cmd_vel"])
    class SE,MM,LO,PL,CO,RE rosnode
    class NS param
    class SCAN,CTRL,CMD topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

La consecuencia es que un módulo nuevo **solo tiene que ponerse de acuerdo en las claves** que lee y escribe. Un planificador lee `goals`, `robot_pose` y `map` y escribe `path`; si lo cambias por otro que escriba `path`, el controlador no se entera. Y como un ciclo completo ocurre en un solo hilo de un solo proceso, se puede medir y reproducir paso a paso.

> **Instalación:** EasyNav tiene paquetes binarios para Lyrical: el metapaquete `easynav` (núcleo, `easynav_system` y plugins), [NavMap](https://github.com/EasyNavigation/NavMap), el PlayGround del Kobuki (`easynav_playground_kobuki`), las herramientas de línea de comandos (`easynav_tools`) y el puente con Nav2 (`easynav_nav2_bridge`). Los paquetes de este módulo los declaran en su `package.xml`, así que `rosdep install --from-paths src --ignore-src -r -y` los instala con apt. El código de todos ellos está en la organización [EasyNavigation](https://github.com/EasyNavigation) de GitHub, rama `lyrical`.

### 2.2 Dos ciclos: tiempo real y no tiempo real

El `SystemNode` ejecuta dos bucles con prioridades distintas:

| Ciclo | Qué hace | Frecuencia típica |
|---|---|---|
| **Tiempo real (RT)** | Lee los sensores, predice la pose con la odometría, calcula el mando del controlador, lo pasa por el multiplexor y el suavizador de velocidad (que impone `robot_limits`) y comprueba el reflejo anti-colisión del sistema de recuperación | `rt_freq` de cada plugin (30–50 Hz) |
| **No tiempo real** | Actualiza los mapas (obstáculos, inflado), corrige la localización con el láser, replanifica la ruta y ejecuta el diagnóstico de recuperación | `freq` de cada plugin (1–10 Hz) |

El ciclo RT tiene que ser corto y puntual: si el controlador llega tarde, el robot sigue con el mando anterior. Por eso EasyNav intenta poner su hilo RT en la planificación `SCHED_FIFO` de Linux con prioridad 80 (parámetro `system_node.use_real_time: true`). Las tareas pesadas (A\*, inflado del mapa) van al otro ciclo y no pueden retrasar el control.

```mermaid
sequenceDiagram
    participant RT as Ciclo RT (SCHED_FIFO)
    participant NS as NavState
    participant NRT as Ciclo no RT
    loop cada pocos ms
        RT->>NS: sensores, robot_pose (odometría)
        NS-->>RT: path
        RT->>NS: cmd_vel (controlador + suavizador)
    end
    loop 1-10 Hz
        NS-->>NRT: laser1, robot_pose, goals
        NRT->>NS: map (obstáculos + inflado)
        NRT->>NS: robot_pose corregida (AMCL)
        NRT->>NS: path (planificador)
    end
```

> **Nota de Lyrical:** un usuario normal de Linux no puede usar `SCHED_FIFO`. Sin permisos, EasyNav **arranca igualmente** con prioridad normal y lo dice al empezar:
>
> ```text
> [system_main-5] [WARN]  [system_node]: Failed to set Real Time (SCHED_FIFO priority 80: Operation not permitted (check RLIMIT_RTPRIO, e.g. 'ulimit -r')). Running with normal priority.
> ```
>
> En simulación no importa. Con el equipo cargado puede aparecer de vez en cuando el aviso de que algún ciclo RT empezó tarde. Para un robot real, la [guía de tiempo real de EasyNav](https://easynavigation.github.io/latest/build_install/realtime.html) explica cómo dar el permiso: crear el grupo `realtime`, añadirse a él y declarar en `/etc/security/limits.d/99-easynav-realtime.conf` los límites `@realtime - rtprio 98` y `@realtime - memlock unlimited` (en Docker, `--ulimit rtprio=98`). Después de volver a iniciar sesión, `ulimit -r` debe dar 98 y `ps -eLo pid,tid,cls,rtprio,comm | grep system_main` debe mostrar un hilo `FF` con prioridad 80. El curso no cambia nada del sistema: todos los ejemplos funcionan sin esos permisos.

### 2.3 El NavState por dentro

Las claves principales y quién las escribe con la configuración del curso:

| Clave | Tipo | La escribe | La leen |
|---|---|---|---|
| `laser1` | `PointPerception` (360 puntos del láser) | `sensors_node` | mapas, localizador, recuperación |
| `map`, `map.base` | `Costmap2D` (dinámico y estático) | `maps_manager_node` | localizador, planificador |
| `robot_pose` | `nav_msgs/msg/Odometry` en `map` | `localizer_node` | planificador, controlador, `GoalManager` |
| `goals` | `nav_msgs/msg/Goals` | `GoalManager` (al recibir un objetivo) | planificador, controlador |
| `path` | `nav_msgs/msg/Path` | `planner_node` | controlador |
| `cmd_vel` | `TwistStamped` | `controller_node` | se publica en `/cmd_vel` |
| `navigation_state`, `navigation_paused` | estado | `GoalManager` | todos |
| `diagnostics.*` | diagnósticos | cada módulo | `recovery_node` |

Un plugin accede al NavState con cuatro operaciones: `has(clave)`, `get<T>(clave)` (referencia, sin copia), `get_safe<T>(clave)` (copia protegida con un *mutex*, para datos que escribe el otro ciclo) y `set(clave, valor)`. Con `ros2 easynav nav_state` se ve el contenido en directo (sección 4).

### 2.4 Cómo se le dan órdenes: /easynav_control

EasyNav no usa una acción de ROS 2 para recibir objetivos, sino un **protocolo sobre un solo topic**, `/easynav_control`, de tipo `easynav_interfaces/msg/NavigationControl`. Petición, aceptación, progreso y resultado son mensajes del mismo topic, distinguidos por su campo `type`. Cada cliente lleva un `user_id` y EasyNav responde a quien manda el objetivo activo. La clase [`GoalManagerClient`](https://easynavigation.github.io/latest/developer_guide/commanding.html) (C++ en `easynav_system`, Python en `easynav_support_py`) oculta los detalles:

```mermaid
sequenceDiagram
    participant C as Cliente (GoalManagerClient)
    participant T as /easynav_control
    participant G as EasyNav (GoalManager)
    C->>T: REQUEST (goals, user_id)
    T->>G: REQUEST
    G->>T: ACCEPT
    T->>C: ACCEPT
    loop mientras navega
        G->>T: FEEDBACK (pose, distancia, tiempo)
        T->>C: FEEDBACK
    end
    alt llega al objetivo
        G->>T: FINISHED
    else no hay ruta u otro fallo
        G->>T: FAILED o ERROR
    end
    T->>C: resultado
    Note over C: reset() antes del siguiente objetivo
```

El cliente es una pequeña máquina de estados: `IDLE → SENT_GOAL → ACCEPTED_AND_NAVIGATING → NAVIGATION_FINISHED` (o `NAVIGATION_FAILED`, `NAVIGATION_REJECTED`, `NAVIGATION_CANCELLED`, `ERROR`). Tras un estado final hay que llamar a `reset()`. También ofrece `cancel()`, `pause()` y `resume()`.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> SENT_GOAL: send_goal()
    SENT_GOAL --> ACCEPTED_AND_NAVIGATING: ACCEPT
    SENT_GOAL --> NAVIGATION_REJECTED: REJECT
    ACCEPTED_AND_NAVIGATING --> NAVIGATION_FINISHED: FINISHED
    ACCEPTED_AND_NAVIGATING --> NAVIGATION_FAILED: FAILED
    ACCEPTED_AND_NAVIGATING --> NAVIGATION_CANCELLED: cancel()
    ACCEPTED_AND_NAVIGATING --> ERROR: ERROR
    NAVIGATION_FINISHED --> IDLE: reset()
    NAVIGATION_FAILED --> IDLE: reset()
    NAVIGATION_CANCELLED --> IDLE: reset()
    NAVIGATION_REJECTED --> IDLE: reset()
    ERROR --> IDLE: reset()
```

Hay otras dos formas de mandar un objetivo:

- **`/goal_pose`** (`geometry_msgs/msg/PoseStamped`): lo que publica la herramienta *2D Goal Pose* de RViz. EasyNav lo trata como un objetivo de un cliente interno (`easynav_system_initpose`).
- **La acción `navigate_to_pose`** de Nav2, con el puente [`easynav_nav2_bridge`](https://github.com/EasyNavigation/easynav_nav2_bridge): un nodo que ofrece el servidor de `nav2_msgs/action/NavigateToPose` y lo traduce a `/easynav_control`. Así, cualquier herramienta escrita para Nav2 puede mandar objetivos a EasyNav. El [módulo 3.5](3_5_comparativa_nav2_easynav.md) lo usa para comparar los dos stacks con el mismo cliente.

> **Nota de Lyrical:** en EasyNav 0.5.2, el `GoalManager` todavía no rellena dos campos del FEEDBACK: `distance_covered` y `estimated_time_remaining` llegan siempre a 0 (están marcados como *ToDo* en `GoalManager.cpp`). `distance_to_goal` es la distancia en línea recta hasta el objetivo, no la que falta por la ruta. Los clientes del curso calculan la distancia recorrida sumando los desplazamientos entre dos FEEDBACK seguidos.

### 2.5 EasyNav frente a Nav2

| Aspecto | Nav2 | EasyNav |
|---|---|---|
| Procesos | Un servidor por función (planner, controller, behavior, bt_navigator, smoother…), que se pueden componer en un contenedor | Un único proceso, `system_main` |
| Comunicación interna | Topics, servicios y acciones de ROS 2 | El NavState en memoria |
| Quién decide qué se ejecuta | Un *behavior tree* (BT) en XML | El `SystemNode`, siempre en el mismo orden; la recuperación es un plugin más |
| Mapas | Dos costmaps (global y local) con capas | Uno o varios *maps managers* (costmap, NavMap, GridMap…) que escriben en el NavState |
| Recibir objetivos | Acción `navigate_to_pose` | Topic `/easynav_control` (o `/goal_pose`, o la acción vía el puente) |
| Tiempo real | No es un objetivo de diseño | Ciclo RT separado, con `SCHED_FIFO` si hay permisos |
| Extender | Plugins por servidor + nodos BT + interfaces | Plugins que leen y escriben claves del NavState |

```mermaid
flowchart LR
    subgraph N2["Nav2: cadena de servidores"]
        direction LR
        A1[bt_navigator] --> A2[planner_server] --> A3[controller_server] --> A4[velocity_smoother]
    end
    subgraph EN["EasyNav: estrella alrededor del estado"]
        direction LR
        B0[("NavState")]
        B1[maps] --- B0
        B2[localizer] --- B0
        B3[planner] --- B0
        B4[controller] --- B0
    end
    class A1,A2,A3,A4,B1,B2,B3,B4 rosnode
    class B0 param
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
```

Ninguno es mejor en todo. Nav2 es el estándar de ROS 2, con más plugins, más documentación y comportamientos muy configurables a través del BT. EasyNav es más fácil de seguir, de extender y de medir, y está pensado para el control en tiempo real y para mapas distintos del costmap 2D (NavMap, en el [módulo 3.4](3_4_easynav_plugins_mapas.md)). El [módulo 3.5](3_5_comparativa_nav2_easynav.md) los compara con números.

### 2.6 La configuración para curso_robot

El paquete [`curso_navigation`](../../ros2_ws/src/curso_navigation) tiene la configuración de EasyNav para el robot de la fase 2. Se basa en la del PlayGround del Kobuki, adaptada a la geometría y a los topics de `curso_robot`:

| Archivo | Qué contiene |
|---|---|
| [`config/easynav_costmap.params.yaml`](../../ros2_ws/src/curso_navigation/config/easynav_costmap.params.yaml) | La pila «costmap»: `CostmapMapsManager` con el mapa del [módulo 3.1](3_1_slam_localizacion.md) + filtros de obstáculos e inflado, `AMCLLocalizer` con la pose inicial (-3, 0, 0), `CostmapPlanner`, `RegulatedPurePursuitController`, `DiagnosticRecoveryManager` y la geometría del robot |
| [`config/easynav_overrides_empty.yaml`](../../ros2_ws/src/curso_navigation/config/easynav_overrides_empty.yaml) | Un archivo de anulaciones vacío: el módulo 3.4 lo sustituye por otro que solo cambia un plugin |
| [`launch/easynav.launch.py`](../../ros2_ws/src/curso_navigation/launch/easynav.launch.py) | Simulación (opcional) + `system_main` + puente con Nav2 (opcional) + RViz (opcional) |
| [`rviz/easynav.rviz`](../../ros2_ws/src/curso_navigation/rviz/easynav.rviz) | Mapa, costmap dinámico, robot, láser, partículas de AMCL, ruta y punto objetivo del controlador |

| Argumento de `easynav.launch.py` | Por defecto | Qué hace |
|---|---|---|
| `sim` | `true` | Incluir la simulación de `curso_robot_gazebo` |
| `gui` | `true` | Ventana de Gazebo (`false`: sin interfaz) |
| `rviz` | `false` | Abrir RViz con `rviz_config` |
| `use_sim_time` | `true` | Reloj de la simulación en todos los nodos de EasyNav |
| `nav2_bridge` | `false` | Lanzar también `easynav_nav2_bridge` (acción `/navigate_to_pose`) |
| `params_file` | `config/easynav_costmap.params.yaml` | Parámetros de EasyNav |
| `overrides_file` | `config/easynav_overrides_empty.yaml` | Segundo archivo de parámetros que se aplica **después** del primero |
| `rviz_config` | `rviz/easynav.rviz` | Vista de RViz |

Tres detalles de la configuración:

```yaml
# curso_navigation/config/easynav_costmap.params.yaml (extracto)
controller_node:
  ros__parameters:
    use_sim_time: true
    # curso_robot recibe geometry_msgs/TwistStamped. Con use_cmd_vel_stamped,
    # EasyNav publica TwistStamped en «cmd_vel_stamped»: el launch lo remapea a /cmd_vel.
    use_cmd_vel_stamped: true
    robot_limits:
      max_linear_vel: 0.4
      max_angular_vel: 1.0
      # ... aceleraciones: las impone el suavizador de velocidad del ciclo RT

system_node:
  ros__parameters:
    use_real_time: true          # intenta SCHED_FIFO; sin permisos, sigue con prioridad normal
    robot_geometry:              # la comparten TODOS los plugins
      footprint: [0.21, 0.20, -0.21, 0.20, -0.21, -0.20, 0.21, -0.20]
      radius: 0.29
      inscribed_radius: 0.20
      height: 0.35
    position_tolerance: 0.2      # FINISHED cuando el robot está a menos de 0.2 m
    angle_tolerance: 0.3         # y a menos de 0.3 rad de la orientación pedida
```

- **`use_cmd_vel_stamped`**: sin él, EasyNav publica `geometry_msgs/msg/Twist` en `/cmd_vel` y el puente de Gazebo, que espera `TwistStamped`, no recibe nada.
- **`robot_geometry`**: la huella se calcula con el chasis (0.42 × 0.31 m) y las ruedas (a ±0.18 m, 0.04 m de ancho), que sobresalen del chasis. El radio es el del círculo que la contiene.
- **Tolerancias**: el objetivo se da por alcanzado con las del `system_node`, no con las del controlador.

## 3. Ejemplo guiado

El ejemplo es un cliente, `easynav_goal_client`, que manda a EasyNav una secuencia de objetivos con `GoalManagerClient` e informa de cada paso del protocolo. Por defecto va a la sala este del mundo, a (3.5, -0.5), y vuelve al punto de partida, (-3, 0). Para llegar al primer objetivo el robot tiene que cruzar la puerta de la pared interior (x = 1.5 m, entre y = 1.0 y y = 2.2).

| Parámetro | Por defecto | Qué hace |
|---|---|---|
| `goals` | `[3.5, -0.5, 0.0, -3.0, 0.0, 3.14]` | Lista plana x, y, yaw (múltiplo de 3) |
| `frame_id` | `map` | Frame de los objetivos |
| `feedback_period` | `2.0` | Segundos entre dos líneas de progreso en el log |

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws
colcon build --symlink-install --packages-select curso_navigation m3_3_easynav_py m3_3_easynav_cpp
source install/setup.bash

# Terminal 1: simulación + EasyNav (+ RViz)
ros2 launch curso_navigation easynav.launch.py rviz:=true

# Terminal 2: el cliente (Python o C++)
ros2 run m3_3_easynav_py easynav_goal_client
ros2 run m3_3_easynav_cpp easynav_goal_client
```

### 3.1 Python

Paquete [`m3_3_easynav_py`](../../ros2_ws/src/m3_3_easynav_py):

```text
m3_3_easynav_py/
├── package.xml               # rclpy, geometry_msgs, easynav_interfaces, easynav_support_py
├── setup.py / setup.cfg      # entry point easynav_goal_client
├── resource/m3_3_easynav_py
├── m3_3_easynav_py/
│   ├── __init__.py
│   ├── py.typed
│   └── easynav_goal_client.py
└── test/                     # linters (flake8, pep257, mypy, xmllint)
```

`GoalManagerClient` está en el paquete `easynav_support_py` (módulo `easynav_goalmanager_py`). Crea su publicador y su suscriptor en el nodo que recibe, así que sus callbacks los atiende el mismo `spin`. El nodo avanza con un timer de 10 Hz que consulta el estado del cliente:

```python
# easynav_goal_client.py (extracto)
def step(self) -> None:
    """Avanza la misión según el estado del cliente (cada 0.1 s)."""
    if self.current_ < 0:
        # ERROR TÍPICO: publicar el objetivo nada más arrancar; si EasyNav
        # aún no está suscrito, el mensaje se pierde y nadie responde.
        if self.connected():          # count_subscribers('easynav_control') > 1
            self.send_next()
        return

    state = self.client_.get_state()
    if state == ClientState.ACCEPTED_AND_NAVIGATING:
        ...                           # ACCEPT la primera vez, FEEDBACK cada feedback_period
    elif state == ClientState.NAVIGATION_FINISHED:
        result = self.client_.get_result()
        ...                           # FINISHED: tiempo, distancia recorrida y final
        self.next_or_finish()
    elif state in (ClientState.NAVIGATION_FAILED, ClientState.NAVIGATION_REJECTED,
                   ClientState.NAVIGATION_CANCELLED, ClientState.ERROR):
        ...
        self.next_or_finish()

def next_or_finish(self) -> None:
    # ERROR TÍPICO: olvidar reset(). En un estado final, el cliente ignora
    # cualquier send_goal().
    self.client_.reset()
    ...
```

Dos detalles:

- **`connected()` exige más de un suscriptor**, porque el propio cliente ya está suscrito a `/easynav_control`. Es la misma comprobación que hace `is_connected()` en C++.
- **Un timer y no un bucle con `sleep`**: el estado lo actualizan los callbacks del suscriptor, que solo se ejecutan si el executor está libre (es el error de los servicios síncronos del [módulo 1.5](../fase1_basico/1_5_servicios.md)).

Salida con EasyNav recién arrancado (sin el prefijo de tiempo de cada línea):

```text
[INFO] [easynav_goal_client]: 2 objetivos en el frame "map". Esperando a EasyNav en /easynav_control...
[INFO] [easynav_goal_client]: Sending navigation goal
[INFO] [easynav_goal_client]: [1/2] REQUEST -> (3.50, -0.50, yaw 0.00)
[INFO] [easynav_goal_client]: ACCEPT: EasyNav acepta el objetivo y empieza a navegar
[INFO] [easynav_goal_client]: FEEDBACK: t=  0.1 s  pose=(-2.98,  0.02)  quedan 6.50 m  recorridos 0.00 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  2.2 s  pose=(-2.25,  0.02)  quedan 5.78 m  recorridos 0.72 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  4.2 s  pose=(-1.43,  0.05)  quedan 4.96 m  recorridos 1.55 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  6.4 s  pose=(-0.59,  0.19)  quedan 4.15 m  recorridos 2.41 m
[INFO] [easynav_goal_client]: FEEDBACK: t=  8.4 s  pose=( 0.16,  0.56)  quedan 3.50 m  recorridos 3.25 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 10.5 s  pose=( 0.74,  1.11)  quedan 3.20 m  recorridos 4.05 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 12.6 s  pose=( 1.41,  1.58)  quedan 2.94 m  recorridos 4.88 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 14.6 s  pose=( 2.05,  1.45)  quedan 2.43 m  recorridos 5.55 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 16.6 s  pose=( 2.64,  0.92)  quedan 1.66 m  recorridos 6.35 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 18.7 s  pose=( 3.15,  0.26)  quedan 0.84 m  recorridos 7.18 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 20.7 s  pose=( 3.41, -0.29)  quedan 0.23 m  recorridos 7.80 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 22.8 s  pose=( 3.47, -0.43)  quedan 0.08 m  recorridos 7.95 m
[INFO] [easynav_goal_client]: Navigation succesfully finished
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 23.4 s, 7.96 m recorridos, a 0.08 m del objetivo
[INFO] [easynav_goal_client]: Sending navigation goal
[INFO] [easynav_goal_client]: [2/2] REQUEST -> (-3.00, 0.00, yaw 3.14)
[INFO] [easynav_goal_client]: ACCEPT: EasyNav acepta el objetivo y empieza a navegar
...
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 25.2 s, 7.78 m recorridos, a 0.07 m del objetivo
[INFO] [easynav_goal_client]: Misión terminada: 2/2 objetivos alcanzados. Ctrl+C para salir.
```

Fíjate en el FEEDBACK de los segundos 10 a 15: la distancia «que queda» apenas baja mientras el robot sube hacia la puerta (y ≈ 1.6), porque es la distancia en línea recta al objetivo. Las líneas `Sending navigation goal` y `Navigation succesfully finished` (con esa errata) las escribe el propio `GoalManagerClient` de Python.

### 3.2 C++

Paquete [`m3_3_easynav_cpp`](../../ros2_ws/src/m3_3_easynav_cpp), con el mismo nodo, los mismos parámetros y los mismos mensajes:

```text
m3_3_easynav_cpp/
├── package.xml               # rclcpp, geometry_msgs, easynav_interfaces, easynav_system
├── CMakeLists.txt            # target_link_libraries(... easynav_system::easynav_system)
└── src/easynav_goal_client.cpp
```

La diferencia importante: el `easynav::GoalManagerClient` de C++ recibe un `rclcpp::Node::SharedPtr`, y un nodo no puede obtener su propio `shared_ptr` dentro del constructor. Por eso el cliente se crea en el primer ciclo del timer:

```cpp
// easynav_goal_client.cpp (extracto)
void step()
{
  // shared_from_this() no funciona dentro del constructor (el shared_ptr aún
  // no existe): el cliente se crea aquí, en el primer ciclo del timer.
  // ERROR TÍPICO: llamar a shared_from_this() en el constructor ->
  // excepción std::bad_weak_ptr al arrancar.
  if (!client_) {
    client_ = std::make_shared<easynav::GoalManagerClient>(shared_from_this());
    return;
  }
  if (current_ < 0) {
    // is_connected(): más de un suscriptor en /easynav_control (el nuestro + EasyNav)
    if (client_->is_connected()) {
      send_next();
    }
    return;
  }
  const State state = client_->get_state();
  // ... igual que en Python
}
```

En `CMakeLists.txt` basta con `find_package(easynav_system REQUIRED)` y enlazar con `easynav_system::easynav_system`, que ya arrastra `easynav_interfaces` y `nav_msgs`.

Salida (sin el prefijo de tiempo, sin las líneas FEEDBACK):

```text
[INFO] [easynav_goal_client]: 2 objetivos en el frame "map". Esperando a EasyNav en /easynav_control...
[INFO] [easynav_goal_client]: [1/2] REQUEST -> (3.50, -0.50, yaw 0.00)
[INFO] [easynav_goal_client]: ACCEPT: EasyNav acepta el objetivo y empieza a navegar
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 23.5 s, 7.95 m recorridos, a 0.08 m del objetivo
[INFO] [easynav_goal_client]: [2/2] REQUEST -> (-3.00, 0.00, yaw 3.14)
[INFO] [easynav_goal_client]: ACCEPT: EasyNav acepta el objetivo y empieza a navegar
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 26.0 s, 7.81 m recorridos, a 0.06 m del objetivo
[INFO] [easynav_goal_client]: Misión terminada: 2/2 objetivos alcanzados. Ctrl+C para salir.
```

El cliente de C++ no escribe `Sending navigation goal`: lo registra con `RCLCPP_DEBUG`.

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Paquete del cliente | `easynav_support_py` (`easynav_goalmanager_py.goal_manager_client`) | `easynav_system` (`easynav_system/GoalManagerClient.hpp`) |
| Crear el cliente | `GoalManagerClient(self)` en el constructor | `make_shared<GoalManagerClient>(shared_from_this())` en el primer ciclo del timer |
| ¿Está EasyNav escuchando? | `count_subscribers('easynav_control') > 1` | `client_->is_connected()` |
| Estados | `ClientState.ACCEPTED_AND_NAVIGATING`… (enum de Python) | `GoalManagerClient::State::ACCEPTED_AND_NAVIGATING`… (`enum class`) |
| Tiempo de navegación | `t.sec + t.nanosec * 1e-9` | `rclcpp::Duration(t).seconds()` |
| Log del envío | INFO (`Sending navigation goal`) | DEBUG |
| Esperar al servidor | `wait_for_server()` existe, pero bloquea (hace `spin_once`): no usarlo dentro de un callback | No existe: se consulta `is_connected()` |

## 4. Inspección y depuración

Con `easynav.launch.py` en marcha, el grafo de ROS 2 muestra los siete nodos de EasyNav, todos del mismo proceso:

```bash
ros2 node list
```

```text
/controller_node
/localizer_node
/maps_manager_node
/planner_node
/recovery_node
/robot_state_publisher
/ros_gz_bridge
/sensors_node
/system_node
/tf_node
```

`ros2 lifecycle get /system_node` devuelve `active [3]`. El `SystemNode` gestiona el ciclo de vida de los otros seis: se configuran, activan y desactivan con él.

**Las herramientas `ros2 easynav`** (paquete `easynav_tools`, [guía](https://easynavigation.github.io/latest/howtos/ros2_easynav_cli.html)) se conectan a un EasyNav en marcha. Durante la navegación hacia (3.5, -0.5):

```bash
ros2 easynav goal_info --duration 3            # objetivo activo y distancias
ros2 easynav navigation_control --duration 3   # mensajes de /easynav_control
ros2 easynav nav_state --duration 3            # contenido del NavState
ros2 easynav timestats --duration 3            # tiempos de cada módulo
ros2 easynav pause                             # pausa la navegación activa
ros2 easynav resume                            # la reanuda
```

`goal_info`:

```text
EasyNav Goal Info:

Status: ACTIVE
Position: distance=3.891 m / tol=0.200 m
Angle: distance=0.372 rad / tol=0.300 rad
Goals remaining: 1
First goal: x=3.500, y=-0.500, z=0.000, yaw=0.000 rad
```

`navigation_control` (un FEEDBACK):

```text
EasyNav Navigation Control Info:

Type: FEEDBACK
Message: 
Current pose: pos=(-0.313, 0.275, 0.000), quat=(0.000, 0.000, 0.185, 0.983)
Navigation time: 7.090s
ETA: 0.000s
Distance covered: 0.000 m
Distance to goal: 3.891 m
```

`nav_state` (extracto, al final de una navegación):

```text
EasyNav NavState:

cmd_vel = [0x7e88f801ea90] : { 98.569} Twist with (0, 0, 0) (0, 0, 0)
cmd_vel.proposal.controller = [0x7e88f80193c0] : { 98.569} taken Twist with (0, 0, 0) (0, 0, 0)
diagnostics.recovery_manager.amcl_convergence = [0x5a601d7c59f0] : OK [recovery_manager.amcl_convergence] (localizer.amcl): converged {covariance_trace=0.000528, match_score=0.956957, quality_ratio=1.204312}
diagnostics.recovery_manager.no_path = [0x5a601d81fcd0] : OK [recovery_manager.no_path] (planner): path available
diagnostics.rt_cycle = [0x7e88f800cca0] : OK [rt_cycle] (system_node): Real-time cycles on time
goal_tolerance.position = [0x5a601d7ca860] : 0.200000
goal_tolerance.yaw = [0x5a601d7ca610] : 0.300000
goals = [0x5a601d7ae6d0] : { 1.79772e+09 } Goals 1 with :
	--> (3.5, -0.5)
laser1 = [0x5a601d7d3270] : { 98.5 } PointPerception with 360 points in frame [laser_link] with ts 98.5
map = [0x5a601d853780] : Costmap2D of (200 x 160) with resolution 0.05
map.base = [0x5a601d853990] : Costmap2D of (200 x 160) with resolution 0.05
navigation_paused = [0x5a601d69f3a0] : false
navigation_state = [0x5a601d7ca800] : State ACTIVE
path = [0x5a601d87ed20] : { 98.458 } Path with 2 poses and length 0.0707107 m.
robot_pose = [0x7e88f80084e0] : {98.532 } Odometry with pose: (x: 3.46014, y: -0.41258, yaw: -1.16377)
```

Cada línea es una clave del NavState, la dirección de memoria del valor y su resumen. Se ve todo lo de la sección 2.3: el láser (`laser1`), los dos costmaps, la pose de AMCL, la ruta que queda y el mando del controlador.

`timestats` (extracto): tiempo de ejecución y periodo de cada función de EasyNav, medidos con trazas de yaets:

```text
function name                                | execution time (ms) | elapsed (ms)       | frequency (Hz)
---------------------------------------------+---------------------+--------------------+--------------------
CostmapMapsManager::update                   | 12.881 ± 4.386      | 100.503 ± 4.019    | 9.96 ± 0.34
LocalizerMethodBase::internal_update         | 10.691 ± 2.736      | 201.066 ± 6.514    | 4.98 ± 0.14
PlannerMethodBase::internal_update           | 3.903 ± 7.454       | 1022.762 ± 100.914 | 0.98 ± 0.07
ControllerMethodBase::internal_update_rt     | 0.100 ± 0.151       | 18.603 ± 5.352     | 63.87 ± 39.64
LocalizerMethodBase::internal_update_rt      | 1.746 ± 1.560       | 18.619 ± 4.928     | 63.18 ± 39.22
SystemNode::system_cycle_rt                  | 0.818 ± 1.400       | 5.072 ± 0.735      | 206.29 ± 163.72
```

Se ve el reparto de la sección 2.2: el mapa (13 ms a 10 Hz), la corrección de AMCL (11 ms a 5 Hz) y el planificador (4 ms a 1 Hz) van en el ciclo no RT; el controlador (0.1 ms) y la predicción de la pose (1.7 ms) van en el RT. El `SystemNode` revisa el ciclo RT cada 5 ms (200 Hz) y ejecuta cada plugin cuando le toca.

**Pausa.** Con `ros2 easynav pause` (respuesta `Navigation paused.`) el robot se detiene y conserva el objetivo. Con `ros2 easynav resume` (`Navigation resumed.`) sigue. En el cliente se ve el hueco:

```text
[INFO] [easynav_goal_client]: FEEDBACK: t= 16.4 s  pose=( 2.30,  1.22)  quedan 2.10 m  recorridos 5.90 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 18.5 s  pose=( 2.31,  1.23)  quedan 2.10 m  recorridos 5.92 m
...
[INFO] [easynav_goal_client]: FEEDBACK: t= 26.6 s  pose=( 2.31,  1.22)  quedan 2.09 m  recorridos 5.97 m
[INFO] [easynav_goal_client]: FEEDBACK: t= 28.7 s  pose=( 2.80,  0.75)  quedan 1.43 m  recorridos 6.65 m
```

**Las otras dos formas de mandar objetivos.** Publicar en `/goal_pose` (lo mismo que hace *2D Goal Pose* en RViz):

```bash
ros2 topic pub --once /goal_pose geometry_msgs/msg/PoseStamped \
  "{header: {frame_id: map}, pose: {position: {x: 3.5, y: -0.5}, orientation: {w: 1.0}}}"
```

El robot llega igual: unos 24 s desde el ACCEPT, con la pose final en (3.45, -0.44). En `/easynav_control` el cliente aparece como `easynav_system_initpose`. Con el puente de Nav2 (`ros2 launch curso_navigation easynav.launch.py nav2_bridge:=true`), `ros2 action list -t` muestra `/navigate_to_pose [nav2_msgs/action/NavigateToPose]` y la acción se usa como con Nav2:

```bash
ros2 action send_goal --feedback /navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: map}, pose: {position: {x: 3.5, y: -0.5}, orientation: {w: 1.0}}}}"
```

```text
Goal accepted with ID: e83f178245a84c46b35880e06f33f2ec
...
Feedback:
    current_pose:
  ...
navigation_time:
  sec: 23
  nanosec: 487000000
estimated_time_remaining:
  sec: 0
  nanosec: 0
number_of_recoveries: 0
distance_remaining: 0.06759673357009888
...
Result:
    error_code: 0
error_msg: ''

Goal finished with status: SUCCEEDED
```

**En RViz**, `easynav.rviz` muestra el costmap con los obstáculos inflados, las partículas de AMCL, la ruta del planificador y el punto que persigue el controlador:

![RViz con EasyNav navegando curso_robot hacia la sala este](assets/3_3_rviz_easynav.png)

> **Nota de Lyrical:** `ros2 easynav twist` escucha `cmd_vel` como `Twist` y `cmd_vel_stamped` como `TwistStamped`. Como el curso remapea `cmd_vel_stamped` a `/cmd_vel` (sección 2.6), la herramienta no ve nada y avisa de una QoS incompatible en `cmd_vel` (el tipo no coincide). Para ver los mandos, usa `ros2 topic echo /cmd_vel` o la clave `cmd_vel` de `ros2 easynav nav_state`.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `[WARN] [system_node]: Failed to set Real Time (SCHED_FIFO priority 80 ...)` | El usuario no tiene permiso de tiempo real | En simulación, nada; en un robot real, la configuración de la [guía de tiempo real](https://easynavigation.github.io/latest/build_install/realtime.html) |
| El cliente se queda en «Esperando a EasyNav» | EasyNav no ha arrancado (tarda 5 s tras la simulación) o está en otro `ROS_DOMAIN_ID` | `ros2 topic info /easynav_control` debe mostrar al menos 2 suscriptores |
| El objetivo se manda y no llega ningún ACCEPT | Se publicó antes de que EasyNav estuviera suscrito: el mensaje se perdió | Esperar a `is_connected()` (C++) o a `count_subscribers('easynav_control') > 1` (Python) antes de enviar |
| El segundo objetivo no hace nada | No se llamó a `reset()` tras el FINISHED del primero | `reset()` en todo estado final |
| `std::bad_weak_ptr` al arrancar el cliente C++ | `shared_from_this()` en el constructor del nodo | Crear el `GoalManagerClient` después, en el primer ciclo de un timer |
| El robot no se mueve aunque EasyNav acepta el objetivo | EasyNav publica `Twist` y el robot espera `TwistStamped` (o al revés) | `controller_node.use_cmd_vel_stamped: true` y remapear `cmd_vel_stamped` a `cmd_vel` |
| Las TF parecen «del futuro» y AMCL no arranca | Algún nodo de EasyNav sin `use_sim_time: true` | Ponerlo en **todos** los bloques del YAML (cada nodo lee sus parámetros) |
| `distance_covered` y `estimated_time_remaining` siempre a 0 | No están implementados en EasyNav 0.5.2 | Calcularlos en el cliente (como el ejemplo) |
| `Goals frame is not 'map'` en el log del planificador | El objetivo se mandó en otro frame (`odom`, `base_link`) | Mandar los objetivos en `map` |
| Con el PlayGround del Kobuki no se abre la ventana de Gazebo y el launch dice `FileNotFoundError: … libexec/gz/sim/gz-sim-gui-client` | `easynav_playground_kobuki_worlds` 0.5.1 busca la GUI de Gazebo en la ruta de Gazebo Rotary; en Lyrical, Gazebo Jetty la instala en `libexec/gz/sim10/` | Lanzar el PlayGround con `gui:=false` y abrir la ventana aparte con `gz sim -g`, que se conecta al servidor ya en marcha |

## 6. Ejercicios

Las soluciones están en [soluciones/3_3_easynav_arquitectura.md](soluciones/3_3_easynav_arquitectura.md).

**Ejercicio 1: lanzar un PlayGround.** EasyNav trae *PlayGrounds*: robots y mundos de Gazebo listos para probar. Lanza el del Kobuki con la pila costmap y Regulated Pure Pursuit, sin interfaz gráfica, y mándale un objetivo a (4.0, 2.0) con el cliente de este módulo. ¿Qué nodos hay en marcha? ¿En qué se parece su archivo de parámetros al de `curso_navigation`?

<details><summary>Pista</summary>

El launch es `easynav_costmap_rpp.launch.yaml` del paquete `easynav_playground_kobuki` y admite `gui:=false rviz:=false`. En Lyrical, la ventana de Gazebo se abre aparte con `gz sim -g` (lo explica la tabla de errores). Sus parámetros están en `params/costmap.rpp.params.yaml` del mismo paquete (`ros2 pkg prefix easynav_playground_kobuki`).

</details>

[Ver solución](soluciones/3_3_easynav_arquitectura.md#ejercicio-1)

**Ejercicio 2: seguir el flujo del estado.** Con `easynav.launch.py` y un objetivo en marcha, usa `ros2 easynav nav_state` para responder: ¿qué módulo escribe cada una de las claves `laser1`, `map`, `robot_pose`, `path` y `cmd_vel`? ¿Cuándo aparece `path` y cuándo se vacía? Después, pausa la navegación con `ros2 easynav pause` y observa qué claves cambian.

<details><summary>Pista</summary>

Mira la tabla de la sección 2.3 y compara el NavState antes de mandar el objetivo, durante la navegación y después del FINISHED. Fíjate en `navigation_state`, `navigation_paused` y `cmd_vel`.

</details>

[Ver solución](soluciones/3_3_easynav_arquitectura.md#ejercicio-2)

**Ejercicio 3: comparar con Nav2.** Lanza por separado Nav2 (módulo 3.2) y EasyNav sobre el mismo robot y cuenta, para cada uno: procesos, nodos, topics, servicios y acciones. ¿Dónde está el costmap en cada caso? ¿Cómo sabrías cuánto tarda el planificador en cada uno?

<details><summary>Pista</summary>

`ros2 node list | wc -l`, `ros2 topic list | wc -l`, `ros2 service list | wc -l` y `ros2 action list`. Para los procesos, `ps` filtrando por `system_main` o por los ejecutables de Nav2. En EasyNav, `ros2 easynav timestats`; en Nav2, piensa en el *feedback* del planificador o en `ros2_tracing` (módulo 3.10).

</details>

[Ver solución](soluciones/3_3_easynav_arquitectura.md#ejercicio-3)

**Ejercicio 4 (reto abierto): patrulla con pausa.** Escribe un nodo `easynav_patrol` (Python y C++) que recorra en bucle una lista de puntos durante `laps` vueltas (0 = sin fin) y ofrezca dos servicios `std_srvs/srv/Trigger`, `~/pause` y `~/resume`, que pausen y reanuden la navegación. Si un punto falla, debe seguir con el siguiente. Amplíalo como quieras: tiempo por vuelta, publicar el estado de la patrulla, reintentar los puntos fallidos…

<details><summary>Pista</summary>

`GoalManagerClient` tiene `pause()`, `resume()` e `is_paused()`. La confirmación de la pausa llega después, por `/easynav_control`: en el callback del servicio solo se pide, sin esperar. Comprueba el estado antes de pausar: sin navegación activa, EasyNav responde REJECT.

</details>

[Ver solución](soluciones/3_3_easynav_arquitectura.md#ejercicio-4)

## 7. Resumen

- EasyNav ejecuta toda la navegación en **un proceso** (`system_main`): el `SystemNode` compone seis nodos gestionados (sensores, mapas, localizador, planificador, controlador y recuperación), cada uno con un plugin elegido por parámetro.
- Los módulos solo se comunican a través del **NavState**, una pizarra en memoria con claves como `robot_pose`, `map`, `path` y `cmd_vel`. Para cambiar un módulo basta con respetar las claves.
- Hay un **ciclo de tiempo real** (sensores, controlador, suavizador, reflejo anti-colisión) y otro **no RT** (mapas, corrección de la localización, planificación, diagnóstico). Sin permisos de `SCHED_FIFO`, EasyNav avisa y funciona con prioridad normal.
- Los objetivos llegan por el protocolo **`/easynav_control`** (REQUEST → ACCEPT → FEEDBACK → FINISHED), por `/goal_pose` o, con `easynav_nav2_bridge`, por la acción `navigate_to_pose` de Nav2.
- `GoalManagerClient` (Python y C++) implementa el protocolo. Hay que esperar a que EasyNav esté suscrito y llamar a `reset()` tras cada estado final.
- `ros2 easynav` muestra el NavState, los objetivos, los mensajes de control y los tiempos de cada función, y permite pausar y reanudar.
- Frente a Nav2 (cadena de servidores coordinada por un BT), EasyNav cambia flexibilidad de comportamiento por un sistema más fácil de extender, medir y ejecutar en tiempo real.

## 8. Para saber más

- [Documentación de EasyNav](https://easynavigation.github.io/)
- [Diseño de EasyNav: SystemNode, ciclos y NavState](https://easynavigation.github.io/latest/developer_guide/design.html)
- [NavState: la pizarra compartida](https://easynavigation.github.io/latest/developer_guide/blackboard.html)
- [Mandar objetivos a EasyNav (/easynav_control y GoalManagerClient)](https://easynavigation.github.io/latest/developer_guide/commanding.html)
- [Sistema de recuperación de EasyNav](https://easynavigation.github.io/latest/developer_guide/recovery.html)
- [Configurar el tiempo real](https://easynavigation.github.io/latest/build_install/realtime.html)
- [Herramientas `ros2 easynav`](https://easynavigation.github.io/latest/howtos/ros2_easynav_cli.html)
- [PlayGround del Kobuki](https://easynavigation.github.io/latest/playgrounds/kobuki.html)
- [Navegar con la pila costmap](https://easynavigation.github.io/latest/howtos/costmap_navigating.html)
- [Código de EasyNav](https://github.com/EasyNavigation/EasyNavigation) y [puente con Nav2](https://github.com/EasyNavigation/easynav_nav2_bridge)
- [Nodos gestionados (lifecycle)](https://docs.ros.org/en/lyrical/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html)
- [Documentación de Nav2](https://docs.nav2.org/lyrical/)

[⬅ Anterior](3_2_nav2.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_4_easynav_plugins_mapas.md)
