# 3.4 EasyNav: plugins y mapas

[⬅ Anterior](3_3_easynav_arquitectura.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_5_comparativa_nav2_easynav.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Plugins con pluginlib](#21-plugins-con-pluginlib)
  - [2.2 Anatomía de un plugin de EasyNav](#22-anatomía-de-un-plugin-de-easynav)
  - [2.3 Elegir plugins por YAML y cambiarlos en marcha](#23-elegir-plugins-por-yaml-y-cambiarlos-en-marcha)
  - [2.4 Dos formas de representar el mundo: costmap y NavMap](#24-dos-formas-de-representar-el-mundo-costmap-y-navmap)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.1 Python: medir una navegación](#31-python-medir-una-navegación)
  - [3.2 C++: un controlador propio](#32-c-un-controlador-propio)
  - [3.3 Comparativa: plugin de serie frente a plugin propio](#33-comparativa-plugin-de-serie-frente-a-plugin-propio)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

Al terminar este módulo serás capaz de:

- Explicar cómo carga EasyNav sus módulos con [pluginlib](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Pluginlib.html) y qué hace falta para registrar un plugin (clase, macro, XML y CMake).
- Escribir un plugin de controlador en C++ que lea la ruta y la pose del NavState y escriba el mando, probarlo con gtest sin simulador y usarlo con `curso_robot` cambiando solo el YAML.
- Cambiar el planificador o el controlador por YAML y también con EasyNav en marcha, a través de su ciclo de vida.
- Distinguir un costmap 2D de un NavMap (superficies navegables de triángulos con capas) y navegar sobre un NavMap construido desde el mapa del curso.
- Medir y comparar plugins con un nodo Python que analiza cada navegación.

## 1. El problema

El robot del curso navega en interiores sobre un suelo plano, y el [módulo 3.3](3_3_easynav_arquitectura.md) lo resuelve con un costmap 2D. Ahora imagina que el mismo software tiene que llevar un robot por un **exterior**: rampas, bordillos, una explanada con pendientes. Un costmap 2D no puede representar que una rampa es transitable y un escalón de la misma altura no lo es. O que el robot es distinto y necesita **otro controlador**. Si cada cambio obliga a modificar el código del stack, a recompilarlo y a volver a probarlo todo, adaptar la navegación cuesta demasiado.

```mermaid
flowchart LR
    T["terreno 3D:<br/>rampas, escalones, pendientes"] --> C2[("costmap 2D:<br/>libre u ocupado")]
    C2 -->|"la rampa es «obstáculo»<br/>o el escalón es «libre»"| X["ruta imposible<br/>o peligrosa"]
    R["robot nuevo"] -->|"otro controlador"| S["¿modificar y recompilar<br/>el stack?"]
    class T,R hw
    class C2 param
    class X,S bad
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

### 2.1 Plugins con pluginlib

Cada nodo de EasyNav es una carcasa: el trabajo lo hace un **plugin**, una clase C++ compilada en una biblioteca compartida que el nodo carga en tiempo de ejecución con pluginlib. Cada tipo de módulo tiene su **clase base** en el paquete `easynav_core`:

| Nodo | Clase base | Métodos que implementa el plugin | Ejemplos de plugins |
|---|---|---|---|
| `maps_manager_node` | `easynav::MapsManagerBase` | `update(NavState&)` | `CostmapMapsManager`, `NavMapMapsManager` |
| `localizer_node` | `easynav::LocalizerMethodBase` | `update_rt(NavState&)` (predicción) y `update(NavState&)` (corrección) | `AMCLLocalizer` (costmap y NavMap) |
| `planner_node` | `easynav::PlannerMethodBase` | `update(NavState&)` | `CostmapPlanner`, `AStarPlanner` (NavMap), `SimplePlanner` |
| `controller_node` | `easynav::ControllerMethodBase` | `update_rt(NavState&)` | `RegulatedPurePursuitController`, `MPPIController`, `SerestController` |
| `recovery_node` | `easynav::RecoveryManagerBase` | `update(NavState&)`, `update_rt(NavState&)` | `DiagnosticRecoveryManager` |

Todas heredan de `easynav::MethodBase`, que da el nodo (`get_node()`), el nombre del plugin (`get_plugin_name()`), la geometría del robot (`get_robot_geometry()`) y un `on_initialize()` para leer parámetros. Los gestores de mapas tienen a su vez **filtros** (también plugins: obstáculos, inflado) y el nodo de sensores, manejadores de percepciones.

```mermaid
classDiagram
    class MethodBase {
        +initialize(node, plugin_name)
        +on_initialize()
        +get_node()
        +get_plugin_name()
        +get_robot_geometry()
    }
    class ControllerMethodBase {
        +update_rt(NavState) 
        +get_robot_limits()
    }
    class PlannerMethodBase {
        #update(NavState)
    }
    class MapsManagerBase {
        +update(NavState)
    }
    class RegulatedPurePursuitController
    class CarrotController {
        +on_initialize()
        +update_rt(NavState)
    }
    class CostmapPlanner
    class AStarPlanner
    MethodBase <|-- ControllerMethodBase
    MethodBase <|-- PlannerMethodBase
    MethodBase <|-- MapsManagerBase
    ControllerMethodBase <|-- RegulatedPurePursuitController
    ControllerMethodBase <|-- CarrotController
    PlannerMethodBase <|-- CostmapPlanner
    PlannerMethodBase <|-- AStarPlanner
```

Para que pluginlib encuentre un plugin hacen falta cuatro piezas:

1. **La clase**, que hereda de la clase base.
2. **La macro** `PLUGINLIB_EXPORT_CLASS(mi_paquete::MiClase, easynav::ControllerMethodBase)` en el `.cpp`.
3. **Un XML** que dice en qué biblioteca está, con qué nombre se pide y de qué clase base hereda.
4. **El registro en CMake**: `pluginlib_export_plugin_description_file(easynav_core mi_plugin.xml)`. El primer argumento es el paquete de la **clase base**: pluginlib busca los plugins de `easynav::ControllerMethodBase` entre los registrados para `easynav_core`.

```mermaid
sequenceDiagram
    participant Y as YAML
    participant N as controller_node
    participant PL as pluginlib
    participant AI as índice de ament
    participant SO as libcarrot_controller.so
    Y->>N: controller_types [carrot] y carrot.plugin
    N->>PL: createSharedInstance(m3_4_easynav_plugins_cpp/CarrotController)
    PL->>AI: XML registrados para easynav_core
    AI-->>PL: carrot_controller_plugins.xml
    PL->>SO: dlopen + fábrica de la clase
    SO-->>N: instancia (ControllerMethodBase)
    N->>SO: initialize(node, carrot) y on_initialize()
```

### 2.2 Anatomía de un plugin de EasyNav

El contrato de un plugin es mínimo:

- **`on_initialize()`**: declarar y leer sus parámetros. Los parámetros viven en el nodo que lo carga, con el nombre del plugin como prefijo (`controller_node` → `carrot.lookahead_dist`). Se declaran con `easynav::declare_parameter_if_absent()` (de `easynav_common/Parameters.hpp`) y no con `declare_parameter()`, porque EasyNav vuelve a llamar a `on_initialize()` en cada reconfiguración y un parámetro no se puede declarar dos veces.
- **`update()` / `update_rt()`**: leer del NavState, calcular y escribir en el NavState. El `SystemNode` lo llama a la frecuencia `freq` (no RT) o `rt_freq` (RT) del plugin. Un plugin no crea timers ni hilos.
- **Los límites y la geometría son del robot**, no del plugin: se leen con `get_robot_limits()` (`controller_node.robot_limits`) y `get_robot_geometry()` (`system_node.robot_geometry`). Así, todos los plugins usan los mismos números.

### 2.3 Elegir plugins por YAML y cambiarlos en marcha

Cada nodo tiene una lista `<tipo>_types` con **alias** y, para cada alias, un bloque con el plugin y sus parámetros. Cambiar de controlador es cambiar dos líneas:

```yaml
controller_node:
  ros__parameters:
    controller_types: [carrot]                         # antes: [rpp]
    carrot:
      rt_freq: 30.0
      plugin: m3_4_easynav_plugins_cpp/CarrotController  # nombre del XML
      lookahead_dist: 0.5
```

`curso_navigation/launch/easynav.launch.py` acepta un segundo archivo, `overrides_file`, que se carga **después** de la configuración común. En él basta con escribir lo que cambia: así hacen los launch de este módulo y de sus ejercicios.

EasyNav también puede **cambiar de plugin sin reiniciarse**. El `SystemNode` es un nodo gestionado: si se desactiva (`deactivate`), se limpia (`cleanup`), se cambian los parámetros y se vuelve a configurar y activar, cada nodo carga el plugin que digan sus parámetros. La misión sobrevive: el `GoalManager` conserva el objetivo y el robot solo se para mientras EasyNav no está activo.

```mermaid
sequenceDiagram
    participant U as Usuario
    participant S as system_node
    participant C as controller_node
    U->>S: lifecycle deactivate
    Note over S,C: el robot se para, el objetivo se conserva
    U->>S: lifecycle cleanup
    U->>C: param set controller_types [carrot]
    U->>S: lifecycle configure
    S->>C: configurar: carga CarrotController
    U->>S: lifecycle activate
    Note over S,C: la navegación sigue con el nuevo controlador
```

### 2.4 Dos formas de representar el mundo: costmap y NavMap

| | Costmap (`easynav_costmap_*`) | NavMap (`easynav_navmap_*`) |
|---|---|---|
| Qué es | Rejilla 2D de celdas con un coste 0–254 (255 = desconocido) | Malla de **triángulos** que forman las superficies navegables, con **capas** de valores por triángulo |
| Altura | No existe: el mundo es un plano | Cada vértice tiene su altura: rampas, pendientes, varios niveles |
| Se construye desde | Mapa 2D en formato de `map_server` (`.yaml` + `.pgm`) | Un archivo `.navmap`, una nube de puntos (con `navmap_tools`) o un mapa 2D (`occmap_path_file`, NavMap plano) |
| Obstáculos e inflado | Filtros que escriben en el costmap | Filtros que escriben las capas `obstacles` e `inflated_obstacles` |
| Planificador | `CostmapPlanner` (A\* sobre celdas) | `AStarPlanner` (A\* sobre triángulos vecinos) |
| Clave en el NavState | `map` (`Costmap2D`) | `map.navmap` |
| Dónde brilla | Interiores, robots en suelo plano | Exteriores, terreno irregular, interiores con varias alturas |

```mermaid
graph TD
    subgraph CM["Costmap 2D"]
        C1["celda libre (0)"]
        C2["celda inflada (1-252)"]
        C3["celda letal (254)"]
    end
    subgraph NM["NavMap"]
        S1["superficie: suelo"]
        S2["superficie: rampa"]
        S1 --- T1["triángulos<br/>(x, y, z)"]
        S2 --- T2["triángulos<br/>(x, y, z)"]
        T1 --- L1[("capas: obstacles,<br/>inflated_obstacles…")]
        T2 --- L1
    end
    class C1,C2,C3,T1,T2 param
    class S1,S2 frame
    class L1 topic
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef frame fill:#f9a825,stroke:#f57f17,color:#000000
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

El NavMap se diseñó junto a EasyNav para exteriores: en el PlayGround del Summit XL, EasyNav navega por una excavación con pendientes con un NavMap generado a partir de una nube de puntos del terreno, y localiza el robot contra un mapa 3D de vóxeles (Bonxai) ([guía](https://easynavigation.github.io/latest/howtos/navmap_navigating.html)). En el mundo plano del curso, un NavMap construido desde el mapa 2D da el mismo resultado que el costmap, pero sirve para aprender a configurarlo (ejercicio 3).

## 3. Ejemplo guiado

El ejemplo tiene dos partes, como pide un módulo de plugins: el plugin, en C++ porque pluginlib lo exige, y una herramienta complementaria en Python para medir lo que hace.

1. **`CarrotController`** (C++): un controlador sencillo que persigue un punto de la ruta («la zanahoria») a una distancia fija por delante del robot.
2. **`nav_analyzer`** (Python): un nodo que observa cada navegación de EasyNav y calcula métricas de la ruta, de los mandos y del recorrido, para comparar el `CarrotController` con el `RegulatedPurePursuitController` de serie.

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws
colcon build --symlink-install --packages-select curso_navigation m3_3_easynav_py \
  m3_4_easynav_plugins_cpp m3_4_easynav_plugins_py
source install/setup.bash
```

### 3.1 Python: medir una navegación

Paquete [`m3_4_easynav_plugins_py`](../../ros2_ws/src/m3_4_easynav_plugins_py):

```text
m3_4_easynav_plugins_py/
├── package.xml               # rclpy, easynav_interfaces, geometry_msgs, nav_msgs
├── setup.py / setup.cfg      # entry point nav_analyzer
├── resource/m3_4_easynav_plugins_py
├── m3_4_easynav_plugins_py/
│   ├── __init__.py
│   ├── py.typed
│   ├── metrics.py            # funciones puras: longitud, giro acumulado, estadísticas de velocidad
│   └── nav_analyzer.py       # el nodo
└── test/                     # linters + test_metrics.py (5 pruebas)
```

`nav_analyzer` no forma parte de EasyNav: solo escucha sus topics. Abre un «episodio» con el ACCEPT de `/easynav_control`, acumula la primera ruta publicada, los mandos de `/cmd_vel` y la odometría, y lo cierra con el FINISHED (o FAILED, CANCELLED, ERROR):

| Métrica | De dónde sale | Qué compara |
|---|---|---|
| Longitud y giro acumulado del plan | Primera ruta de `path_topic` | Planificadores |
| v media / máxima, \|w\| medio, brusquedad (RMS de dw/dt) | `/cmd_vel` | Controladores |
| Distancia recorrida | `/odom` | Ambos |
| Resultado y tiempo | `/easynav_control` | Ambos |

| Parámetro | Por defecto | Qué hace |
|---|---|---|
| `path_topic` | `/planner_node/costmap/path` | Ruta del planificador: `/<nodo>/<alias del plugin>/path` |
| `label` | `easynav` | Etiqueta de la fila del CSV |
| `csv_file` | `''` | Si no está vacío, añade una fila por navegación |

Las métricas están en funciones puras, sin ROS, para probarlas con pytest. El giro acumulado remuestrea la ruta antes de medir los cambios de rumbo:

```python
# metrics.py (extracto)
def total_turning(points: Sequence[Point], min_step: float = 0.05) -> float:
    """Giro acumulado de una ruta: suma de |cambio de rumbo| entre tramos [rad]."""
    # ERROR TÍPICO: descartar los tramos cortos en lugar de acumularlos. Si todos
    # los puntos están a menos de min_step (una rejilla fina), no queda ningún
    # tramo y el giro sale 0.
    headings = []
    anchor = points[0] if points else None
    for p in points[1:]:
        if anchor is not None and math.dist(anchor, p) >= min_step:
            headings.append(math.atan2(p[1] - anchor[1], p[0] - anchor[0]))
            anchor = p
    ...
```

Ejecución con la configuración común (controlador RPP):

```bash
ros2 launch curso_navigation easynav.launch.py gui:=false                      # terminal 1
ros2 run m3_4_easynav_plugins_py nav_analyzer --ros-args -p label:=rpp \
  -p csv_file:=comparativa.csv                                                  # terminal 2
ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[3.5, -0.5, 0.0]"  # terminal 3
```

```text
[INFO] [nav_analyzer]: Navegación 1 [rpp]: FINISHED en 23.5 s
  plan:     8.14 m, giro acumulado 3.8 rad (140 puntos)
  recorrido (odometría): 7.96 m
  mandos:   v media 0.324 m/s, v máx 0.4 m/s, |w| medio 0.177 rad/s, brusquedad 0.784 rad/s² (1631 muestras)
[INFO] [nav_analyzer]: Fila añadida a comparativa.csv
```

### 3.2 C++: un controlador propio

Paquete [`m3_4_easynav_plugins_cpp`](../../ros2_ws/src/m3_4_easynav_plugins_cpp):

```text
m3_4_easynav_plugins_cpp/
├── package.xml                     # easynav_common, easynav_core, pluginlib, rclcpp, geometry_msgs, nav_msgs
├── CMakeLists.txt                  # biblioteca SHARED + pluginlib_export_plugin_description_file
├── carrot_controller_plugins.xml   # descripción del plugin
├── include/m3_4_easynav_plugins_cpp/carrot_controller.hpp
├── src/carrot_controller.cpp
├── config/carrot.params.yaml       # anulaciones: controller_types [carrot]
├── launch/carrot.launch.py         # easynav.launch.py + overrides_file
└── test/test_carrot_controller.cpp # gtest: funciones puras + plugin cargado con pluginlib
```

El algoritmo, en cada ciclo RT:

1. Lee `path` y `robot_pose` del NavState (con `get_safe()`: los escribe otro hilo).
2. Busca el punto de la ruta más cercano al robot y avanza `lookahead_dist` por la ruta: esa es la zanahoria.
3. Gira proporcionalmente al error de rumbo hacia la zanahoria (`k_angular`) y avanza con `min(v_max, k_linear · distancia_a_la_meta) · cos(error)`; si el error supera `rotate_in_place_angle`, gira sin avanzar.
4. Cerca de la meta, gira hasta la orientación pedida y se para.
5. Escribe `cmd_vel` en el NavState.

```cpp
// carrot_controller.cpp (extracto de update_rt)
if (!nav_state.has("path") || !nav_state.has("robot_pose")) {
  return;   // ERROR TÍPICO: llamar a get<T>() sin comprobar has(): lanza una excepción
}
const auto path = nav_state.get_safe<nav_msgs::msg::Path>("path");
const auto odom = nav_state.get_safe<nav_msgs::msg::Odometry>("robot_pose");
// ... (llegada a la meta: girar hasta la orientación pedida y parar)

const auto carrot = carrot_pose(path, closest_index(path, pose), lookahead_dist_);
const double target_heading = std::atan2(
  carrot.position.y - pose.position.y, carrot.position.x - pose.position.x);
const double error = normalize(target_heading - yaw_of(pose.orientation));

const double w = std::clamp(k_angular_ * error, -max_angular_vel_, max_angular_vel_);
double v = 0.0;
if (std::abs(error) < rotate_in_place_angle_) {
  v = std::min(max_linear_vel_, k_linear_ * dist_goal) * std::cos(error);
}

// El sello de tiempo debe ser NUEVO en cada ciclo: EasyNav descarta un mando
// con el mismo sello y valor que el anterior (lo considera «caducado»).
cmd_.header.stamp = get_node()->now();
cmd_.twist.linear.x = v;
cmd_.twist.angular.z = w;
nav_state.set("cmd_vel", cmd_);
nav_state.set("carrot.heading_error", error);   // clave propia, visible con ros2 easynav nav_state
```

Las piezas de pluginlib:

```xml
<!-- carrot_controller_plugins.xml -->
<class_libraries>
  <library path="carrot_controller">
    <class name="m3_4_easynav_plugins_cpp/CarrotController"
      type="m3_4_easynav_plugins_cpp::CarrotController"
      base_class_type="easynav::ControllerMethodBase">
      <description>...</description>
    </class>
  </library>
</class_libraries>
```

```cmake
# CMakeLists.txt (extracto)
add_library(carrot_controller SHARED src/carrot_controller.cpp)   # SHARED: pluginlib usa dlopen()
target_link_libraries(carrot_controller PUBLIC
  easynav_common::easynav_common easynav_core::easynav_core pluginlib::pluginlib
  rclcpp::rclcpp ${geometry_msgs_TARGETS} ${nav_msgs_TARGETS})
# El XML se registra para easynav_core, el paquete de la CLASE BASE.
pluginlib_export_plugin_description_file(easynav_core carrot_controller_plugins.xml)
```

```cpp
// al final de carrot_controller.cpp
#include "pluginlib/class_list_macros.hpp"
PLUGINLIB_EXPORT_CLASS(m3_4_easynav_plugins_cpp::CarrotController, easynav::ControllerMethodBase)
```

**Probarlo sin simulador.** El test carga el plugin con pluginlib, exactamente como EasyNav, le prepara un NavState a mano y comprueba el mando:

```cpp
// test_carrot_controller.cpp (extracto)
loader_ = std::make_unique<pluginlib::ClassLoader<easynav::ControllerMethodBase>>(
  "easynav_core", "easynav::ControllerMethodBase");
controller_ = loader_->createSharedInstance("m3_4_easynav_plugins_cpp/CarrotController");
node_ = std::make_shared<rclcpp_lifecycle::LifecycleNode>("test_carrot_node");
controller_->initialize(node_, "carrot");
```

```bash
colcon test --packages-select m3_4_easynav_plugins_cpp
colcon test-result --verbose
```

```text
Summary: 24 tests, 0 errors, 0 failures, 3 skipped
```

Los 6 casos de gtest (`ClosestAndCarrot`, `AlignedGoesStraight`, `LeftOfPathTurnsRight`, `BackwardsRotatesInPlace`, `AtGoalAlignedStops`, `AtGoalMisalignedRotates`) pasan; el resto son los linters.

**Usarlo con curso_robot.** `config/carrot.params.yaml` solo cambia el controlador, y `carrot.launch.py` incluye `easynav.launch.py` con ese archivo como `overrides_file`:

```bash
ros2 launch m3_4_easynav_plugins_cpp carrot.launch.py gui:=false    # terminal 1
ros2 run m3_3_easynav_py easynav_goal_client                          # terminal 2
```

```text
[system_main-5] [INFO]  [controller_node]: Loading easynav::ControllerMethodBase carrot [m3_4_easynav_plugins_cpp/CarrotController]
[system_main-5] [INFO]  [controller_node]: [carrot] CarrotController: lookahead 0.50 m, k_angular 1.50, k_linear 0.80, v_max 0.40 m/s, w_max 1.00 rad/s
```

```text
[INFO] [easynav_goal_client]: [1/2] REQUEST -> (3.50, -0.50, yaw 0.00)
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 22.6 s, 7.94 m recorridos, a 0.09 m del objetivo
[INFO] [easynav_goal_client]: [2/2] REQUEST -> (-3.00, 0.00, yaw 3.14)
[INFO] [easynav_goal_client]: FINISHED: "Navigation succesfully finished" en 23.3 s, 7.77 m recorridos, a 0.09 m del objetivo
[INFO] [easynav_goal_client]: Misión terminada: 2/2 objetivos alcanzados. Ctrl+C para salir.
```

La primera versión del plugin no giraba a la orientación final: se paraba al llegar a la posición, con el robot mirando a -1.16 rad, y la navegación no terminaba nunca, porque el `SystemNode` exige **a la vez** `position_tolerance` y `angle_tolerance`. Por eso el paso 4 del algoritmo y el comentario `ERROR TÍPICO` en el código.

### 3.3 Comparativa: plugin de serie frente a plugin propio

En este módulo Python y C++ no hacen lo mismo: el plugin **tiene** que ser C++ (pluginlib carga bibliotecas compartidas de C++) y el análisis es más cómodo en Python. La comparativa útil es la de los plugins, medida con `nav_analyzer` en el mismo trayecto (-3, 0) → (3.5, -0.5). La tercera fila es el ejercicio 3 (planificador A\* sobre NavMap con el controlador RPP):

```text
label,n,result,time_s,plan_length_m,plan_turning_rad,odom_distance_m,v_mean,v_max,w_abs_mean,w_accel_rms,cmd_samples
rpp,1,FINISHED,23.5,8.14,3.8,7.96,0.324,0.4,0.177,0.784,1631
carrot,1,FINISHED,22.63,8.09,3.8,7.94,0.331,0.4,0.208,1.134,1796
navmap,1,FINISHED,23.9,7.96,1.76,7.7,0.318,0.4,0.152,0.78,1410
```

| | RPP (de serie) | Carrot (propio) |
|---|---|---|
| Tiempo | 23.5 s | 22.6 s |
| Velocidad media | 0.324 m/s | 0.331 m/s |
| \|w\| medio | 0.177 rad/s | 0.208 rad/s |
| Brusquedad del giro (RMS de dw/dt) | 0.78 rad/s² | 1.13 rad/s² |
| Qué hace además | Frena en curvas cerradas y cerca de obstáculos, se acerca despacio a la meta, distancia de anticipación adaptativa | Nada: control proporcional puro |

El controlador propio llega un poco antes porque no frena en las curvas, a cambio de un giro un 45 % más brusco. Es el precio de un algoritmo más simple: el RPP regula la velocidad con la curvatura y la proximidad de obstáculos. Con el plugin propio, cada mejora (frenar ante obstáculos, por ejemplo: ejercicio 4) se puede añadir y medir sin tocar EasyNav.

## 4. Inspección y depuración

**¿Ve EasyNav mi plugin?** `ros2 easynav plugins` lista todos los plugins registrados, por categoría:

```bash
ros2 easynav plugins --controller
```

```text
controller plugins  (base: easynav::ControllerMethodBase) — 8 found
...
- m3_4_easynav_plugins_cpp/CarrotController: type='m3_4_easynav_plugins_cpp::CarrotController
...
```

Si no aparece: el paquete no está en el entorno (`source install/setup.bash`), el XML no se registró para `easynav_core` o su raíz no es `<class_libraries>` (ver la tabla de errores).

**¿Qué plugins se han cargado?** Al configurarse, cada nodo escribe `Loading ...` y `Loaded ...`, y el `SystemNode` resume la configuración completa y guarda una copia con su huella SHA-256:

```text
[system_main-5] [INFO]  [system_node]: Configuration SHA-256: 2b0f0c9f... (/home/<usuario>/.ros/log/easynav_configuration_2b0f0c9f....txt). Plugins:
[system_main-5]   controller_node: carrot [m3_4_easynav_plugins_cpp/CarrotController]
```

Ese archivo permite saber después, exactamente, con qué parámetros se hizo un experimento.

**Parámetros del plugin.** Viven en el nodo que lo carga, con el alias como prefijo:

```bash
ros2 param get /controller_node controller_types
ros2 param get /controller_node carrot.lookahead_dist
```

**Claves propias en el NavState.** `ros2 easynav nav_state` muestra la clave `carrot.heading_error` que escribe el plugin, junto a `cmd_vel.proposal.controller`, el mando que propuso el controlador antes de pasar por el suavizador.

**Ruta de cada planificador.** Cada planificador publica su ruta en `/<nodo>/<alias>/path`: `/planner_node/costmap/path` con la configuración común y `/planner_node/navmap/path` con NavMap. Los topics del NavMap son `/maps_manager_node/navmap/map` (*Transient Local*) y `/maps_manager_node/navmap/map_updates`.

**En RViz**, el controlador propio se ve igual que el de serie; la diferencia está en la trayectoria:

![RViz con el CarrotController siguiendo la ruta hacia la sala este](assets/3_4_rviz_carrot.png)

Para ver un NavMap en RViz hace falta el display `navmap_rviz_plugin/NavMapDisplay` (paquete `navmap_rviz_plugin`, de NavMap). La vista del ejercicio 3 lo incluye, con la capa `inflated_obstacles`:

![RViz con el NavMap plano de curso_world y la ruta del A* de NavMap](assets/3_4_rviz_navmap.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `Failed to load library ... / class ... does not exist` al configurar EasyNav | Nombre del plugin en el YAML distinto del `name` del XML, o paquete sin compilar o sin `source` | Copiar el nombre del XML (`paquete/Clase`); `ros2 easynav plugins --grep <nombre>` |
| El plugin no aparece en `ros2 easynav plugins` | XML registrado con el nombre de tu paquete en lugar de `easynav_core`, o XML sin `<class_libraries>` como raíz | `pluginlib_export_plugin_description_file(easynav_core ...)`; envolver `<library>` en `<class_libraries>` |
| `ParameterAlreadyDeclaredException` al reconfigurar | `declare_parameter()` en `on_initialize()` | `easynav::declare_parameter_if_absent()` |
| El plugin no se carga: `undefined symbol` | Biblioteca estática o falta enlazar alguna dependencia | `add_library(... SHARED ...)` y `target_link_libraries` con todos los targets |
| El robot llega al punto y la navegación no termina | El controlador se para sin girar a la orientación pedida | Girar hasta `angle_tolerance`; el objetivo exige posición **y** orientación |
| El robot se para a los pocos ciclos aunque el controlador calcula bien | Mando con el mismo sello de tiempo que el anterior: EasyNav lo da por caducado | Sello nuevo (`get_node()->now()`) en cada ciclo |
| Excepción en el ciclo del controlador al arrancar | `get<T>()` de una clave que aún no existe | `has()` antes de `get<T>()` |
| Con `map_types: [navmap]` el localizador no encuentra mapa | El `AMCLLocalizer` de costmap necesita el `Costmap2D` | `map_types: [costmap, navmap]`, o un localizador de NavMap |
| `[navmap] freq 1.0 Hz not kept` en el planificador | El A\* sobre triángulos de 5 cm tarda más que sobre celdas | Bajar `freq` del planificador (0.5 Hz) o usar triángulos más grandes |
| `diagnostics.recovery_manager.no_path` y la misión se cancela | El planificador dejó `path` vacío (no hay ruta) | Es lo esperado: lo decide la recuperación (`cancel_mission`); revisar objetivo y mapa |

## 6. Ejercicios

Las soluciones están en [soluciones/3_4_easynav_plugins_mapas.md](soluciones/3_4_easynav_plugins_mapas.md).

**Ejercicio 1: cambiar de controlador por YAML y en marcha.** Compara el RPP con el `CarrotController` con `nav_analyzer`, lanzando primero `easynav.launch.py` y después `carrot.launch.py`. Después, cambia de controlador **sin reiniciar EasyNav**, a mitad de una navegación, usando el ciclo de vida del `system_node`. ¿Se pierde el objetivo?

<details><summary>Pista</summary>

Para el cambio en marcha, el YAML inicial debe incluir **ya** el bloque `carrot:` (con `controller_types: [rpp]`): `ros2 param set` no puede crear de la nada los parámetros del plugin nuevo. La secuencia es `deactivate`, `cleanup`, `ros2 param set /controller_node controller_types "[carrot]"`, `configure`, `activate`.

</details>

[Ver solución](soluciones/3_4_easynav_plugins_mapas.md#ejercicio-1)

**Ejercicio 2: escribir un plugin propio.** Escribe un plugin de **planificador**, `StraightLinePlanner`, que una el robot con el objetivo en línea recta y compruebe en el costmap que la recta está libre; si no lo está, deja la ruta vacía. Úsalo con `curso_robot` para ir a (0.5, 0.0) y después a (3.5, -0.5). ¿Qué pasa en el segundo caso y quién lo decide?

<details><summary>Pista</summary>

Hereda de `easynav::PlannerMethodBase` e implementa `update(NavState&)`: lee `goals`, `robot_pose` y `map` (`easynav::Costmap2D`, del paquete `easynav_costmap_common`) y escribe `path`. `map.worldToMap()` y `map.getCost()` dan el coste de un punto. Para el segundo caso, mira los mensajes del `recovery_node`.

</details>

[Ver solución](soluciones/3_4_easynav_plugins_mapas.md#ejercicio-2)

**Ejercicio 3: navegar sobre NavMap.** Configura EasyNav para planificar sobre un **NavMap** construido desde el mapa del curso, sin cambiar el localizador ni el controlador, y llega a (3.5, -0.5). Compara la ruta con la del costmap usando `nav_analyzer`. Ve el NavMap en RViz.

<details><summary>Pista</summary>

El gestor es `easynav_navmap_maps_manager/NavMapMapsManager` con `occmap_path_file: maps/curso_world.yaml` (y `package: curso_navigation`), con sus filtros `ObstaclesFilter` e `InflationFilter`; el planificador, `easynav_navmap_planner/AStarPlanner`. El localizador AMCL del costmap sigue necesitando el costmap. La ruta se publica en `/planner_node/<alias>/path`.

</details>

[Ver solución](soluciones/3_4_easynav_plugins_mapas.md#ejercicio-3)

**Ejercicio 4 (reto abierto): un controlador prudente.** Haz que el `CarrotController` frene cuando haya un obstáculo delante, usando el láser del NavState, sin copiar su código. Comprueba el efecto acercándote a una pared. Amplíalo como quieras: zona de vigilancia que depende de la velocidad, frenar también al girar, publicar la distancia para verla en `rqt_plot`…

<details><summary>Pista</summary>

Puedes heredar del `CarrotController` desde otro paquete si enlazas con el target exportado `m3_4_easynav_plugins_cpp::carrot_controller`. Las percepciones del láser se obtienen con `nav_state.get_by_type<easynav::PointPerception>()` (paquete `easynav_sensors`); `easynav::PointPerceptionsOpsView` las fusiona en el frame del robot y filtra una caja. Así lo hace el RPP para su `obstacle_scaling`.

</details>

[Ver solución](soluciones/3_4_easynav_plugins_mapas.md#ejercicio-4)

## 7. Resumen

- Cada nodo de EasyNav carga un **plugin** con pluginlib; las clases base (`ControllerMethodBase`, `PlannerMethodBase`, `MapsManagerBase`, `LocalizerMethodBase`, `RecoveryManagerBase`) están en `easynav_core`.
- Un plugin necesita la clase, `PLUGINLIB_EXPORT_CLASS`, un XML con raíz `<class_libraries>` y `pluginlib_export_plugin_description_file(easynav_core ...)` en una biblioteca **compartida**.
- El contrato es leer y escribir claves del NavState en `update()` o `update_rt()`; los parámetros se declaran con `declare_parameter_if_absent()` y los límites y la geometría del robot son comunes a todos los plugins.
- Cambiar un plugin es cambiar el YAML (`<tipo>_types` + bloque del alias). Con el ciclo de vida del `system_node` se puede hacer en marcha sin perder la misión.
- Un plugin se prueba sin simulador: se carga con pluginlib en un gtest y se le pasa un NavState preparado a mano.
- El **costmap** es una rejilla 2D de costes; el **NavMap** es una malla de triángulos con capas que representa superficies con altura. EasyNav puede usar los dos a la vez y planificar sobre cualquiera de ellos.
- Medir (con un nodo como `nav_analyzer`) es lo que permite decidir entre plugins: el `CarrotController` es algo más rápido que el RPP, pero gira de forma más brusca.

## 8. Para saber más

- [Escribir y usar plugins con pluginlib (C++)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Pluginlib.html)
- [Diseño de EasyNav: nodos, plugins y reconfiguración en marcha](https://easynavigation.github.io/latest/developer_guide/design.html)
- [Catálogo de plugins de EasyNav](https://easynavigation.github.io/latest/plugins/index.html)
- [NavState: la pizarra compartida](https://easynavigation.github.io/latest/developer_guide/blackboard.html)
- [Percepciones en EasyNav (PointPerception y sus vistas)](https://easynavigation.github.io/latest/developer_guide/perceptions.html)
- [Navegar con NavMap y Bonxai](https://easynavigation.github.io/latest/howtos/navmap_navigating.html)
- [NavMap (código, formato y herramientas)](https://github.com/EasyNavigation/NavMap)
- [Plugins de EasyNav (código)](https://github.com/EasyNavigation/easynav_plugins)
- [Documentación de Nav2 (sus plugins siguen el mismo patrón de pluginlib)](https://docs.nav2.org/rolling/)

[⬅ Anterior](3_3_easynav_arquitectura.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_5_comparativa_nav2_easynav.md)
