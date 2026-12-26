# 3.1 SLAM y localización

[⬅ Anterior](README.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_2_nav2.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Dos problemas, dos herramientas](#21-dos-problemas-dos-herramientas)
  - [2.2 SLAM con grafos de poses: slam_toolbox](#22-slam-con-grafos-de-poses-slam_toolbox)
  - [2.3 El árbol TF: map → odom → base_footprint](#23-el-árbol-tf-map--odom--base_footprint)
  - [2.4 Localización con AMCL](#24-localización-con-amcl)
  - [2.5 Guardar el mapa](#25-guardar-el-mapa)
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

- Construir el mapa del mundo de simulación con `slam_toolbox` y guardarlo como imagen (`.pgm` + `.yaml`) y como grafo serializado.
- Explicar qué son el *scan matching* y el cierre de bucles en un SLAM basado en grafos, y por qué corrigen la deriva de la odometría.
- Dibujar el árbol TF `map → odom → base_footprint` y decir qué nodo publica cada transformación y por qué el corrector publica `map → odom`.
- Localizar el robot con AMCL sobre un mapa guardado, interpretar la covarianza de `/amcl_pose` y corregir una pose inicial errónea.
- Escribir, en Python y en C++, un nodo que se suscriba a topics *latched* (`TRANSIENT_LOCAL`) y decida si el robot está localizado.

## 1. El problema

El robot de la fase 2 se mueve por `curso_world`, pero solo sabe dónde está por la **odometría**: integra el giro de las ruedas y acumula error en cada patinazo. Después de unos metros, el robot «cree» estar en un sitio y está en otro, y no hay forma de corregirlo porque **no hay mapa** con el que comparar lo que ve el láser. Sin mapa no se pueden planificar rutas, y sin una pose fiable dentro de ese mapa tampoco se pueden seguir: es lo primero que necesita la navegación del [módulo 3.2](3_2_nav2.md).

```mermaid
flowchart LR
    W[ruedas] -->|"giro integrado"| O(["/odom"])
    O --> P["pose estimada<br/>(error creciente)"]
    L[láser] -->|"/scan"| Q["¿con qué lo comparo?<br/>no hay mapa"]
    P -.->|"deriva sin corregir"| X["el robot se pierde"]
    Q -.-> X
    class W,L hw
    class O topic
    class P,Q,X bad
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

### 2.1 Dos problemas, dos herramientas

| Situación | Problema | Herramienta | Produce |
|---|---|---|---|
| Entorno nuevo, sin mapa | Construir el mapa **y** localizarse a la vez (*Simultaneous Localization And Mapping*) | [`slam_toolbox`](https://github.com/SteveMacenski/slam_toolbox) | `/map` y la TF `map → odom` |
| Entorno con mapa guardado | Localizarse dentro de un mapa conocido | `map_server` + [AMCL](https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/others/configuring_amcl/) (Nav2) | `/map`, `/amcl_pose` y la TF `map → odom` |

En la práctica se hace **una vez** SLAM para obtener el mapa y, a partir de ahí, se usa AMCL todos los días: es más ligero, no modifica el mapa y no se confunde si alguien mueve una silla. Las dos herramientas publican lo mismo hacia el resto del sistema, así que Nav2 funciona igual con cualquiera de ellas.

```mermaid
flowchart LR
    subgraph S1["Modo SLAM (slam.launch.py)"]
        SC1(["/scan"]) --> ST[slam_toolbox]
        TF1(["/tf odom→base_footprint"]) --> ST
        ST --> M1(["/map"])
        ST --> T1(["/tf map→odom"])
        ST --> F1[("mapa .pgm/.yaml<br/>grafo .posegraph")]
    end
    subgraph S2["Modo localización (localization.launch.py)"]
        F2[("curso_world.yaml")] --> MS[map_server]
        MS --> M2(["/map"])
        M2 --> AM[amcl]
        SC2(["/scan"]) --> AM
        IP(["/initialpose"]) --> AM
        AM --> AP(["/amcl_pose"])
        AM --> T2(["/tf map→odom"])
    end
    F1 -.->|"se copia a curso_navigation/maps"| F2
    class ST,MS,AM rosnode
    class SC1,TF1,M1,T1,M2,SC2,IP,AP,T2 topic
    class F1,F2 param
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
```

> **Instalación:** Nav2 y `slam_toolbox` tienen paquetes binarios para Lyrical. Los paquetes del curso los declaran en su `package.xml`, así que `rosdep install --from-paths src --ignore-src -r -y` los instala con apt (ver el [README de la fase](README.md#instalar-nav2-slam_toolbox-easynav-y-el-resto-de-la-fase)).

### 2.2 SLAM con grafos de poses: slam_toolbox

`slam_toolbox` representa el recorrido como un **grafo de poses**:

- Cada **nodo** es una pose del robot en la que se guardó un escaneo. Solo se añade un nodo nuevo cuando el robot se ha desplazado `minimum_travel_distance` metros o ha girado `minimum_travel_heading` radianes; así el grafo no crece mientras el robot está parado.
- Cada **arista** es una restricción entre dos poses. La odometría da una primera estimación del desplazamiento, y el ***scan matching*** la corrige alineando el escaneo nuevo con los anteriores (busca la traslación y el giro que mejor superponen los dos).
- Cuando el robot **vuelve a una zona ya visitada**, el escaneo actual encaja con uno antiguo: es un **cierre de bucle** (*loop closure*). Esa arista nueva une el final del recorrido con el principio, y un optimizador (Ceres) reparte el error acumulado entre todas las poses del bucle. Es lo que corrige la deriva.
- El mapa de ocupación (`/map`) se reconstruye a partir de los escaneos colocados en las poses optimizadas, cada `map_update_interval` segundos.

```mermaid
flowchart LR
    P0((x0)) -->|"odometría +<br/>scan matching"| P1((x1))
    P1 --> P2((x2))
    P2 --> P3((x3))
    P3 --> P4((x4))
    P4 --> P5((x5))
    P5 -.->|"cierre de bucle:<br/>el escaneo de x5<br/>encaja con el de x0"| P0
    P5 --> OPT[["optimizador (Ceres):<br/>reparte el error<br/>entre x1…x5"]]
    class P0,P1,P2,P3,P4,P5 frame
    class OPT tool
    classDef frame fill:#f9a825,stroke:#f57f17,color:#000000
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

El curso usa el modo **online asíncrono** (`online_async_launch.py`): procesa los escaneos en tiempo real y, si va retrasado, descarta los que no le da tiempo a procesar en lugar de acumular retraso. La configuración, [curso_navigation/config/slam_toolbox.yaml](../../ros2_ws/src/curso_navigation/config/slam_toolbox.yaml), es la de ejemplo de slam_toolbox con cuatro cambios (marcados con `CURSO:`):

| Parámetro | Original | Curso | Por qué |
|---|---|---|---|
| `max_laser_range` | 20.0 | 10.0 | El láser de `curso_robot` mide hasta 10 m: más allá solo hay lecturas inválidas |
| `minimum_travel_distance` | 0.5 | 0.3 | El mundo es pequeño (10 × 8 m): más nodos dan más oportunidades de cerrar bucles |
| `minimum_travel_heading` | 0.5 | 0.3 | Ídem al girar en pasillos estrechos |
| `map_update_interval` | 5.0 | 2.0 | Ver crecer el mapa en RViz con más fluidez |

### 2.3 El árbol TF: map → odom → base_footprint

El estándar [REP 105](https://reps.openrobotics.org/rep-0105/) define tres frames para un robot móvil (repasa el [módulo 2.1](../fase2_intermedio/2_1_tf2.md)):

- `base_footprint`: el robot, proyectado sobre el suelo.
- `odom`: origen de la odometría. La pose en `odom` es **continua** (no da saltos), pero **deriva** con el tiempo. Sirve para el control a corto plazo.
- `map`: frame fijo del mundo. La pose en `map` **no deriva**, pero puede dar **saltos** cuando el localizador corrige.

```mermaid
graph TD
    MAP["map"] -->|"slam_toolbox o amcl<br/>(corrección, puede saltar)"| ODOM["odom"]
    ODOM -->|"Gazebo DiffDrive vía ros_gz_bridge<br/>(continua, deriva)"| BF["base_footprint"]
    BF -->|"robot_state_publisher<br/>(URDF, fija)"| BL["base_link"]
    BL --> LASER["laser_link"]
    BL --> CAM["camera_link"]
    BL --> IMU["imu_link"]
    class MAP,ODOM,BF,BL,LASER,CAM,IMU frame
    classDef frame fill:#f9a825,stroke:#f57f17,color:#000000
```

Un frame solo puede tener **un padre** en TF. Si el localizador publicara `map → base_footprint`, `base_footprint` tendría dos padres (`map` y `odom`) y el árbol se rompería. Por eso el localizador calcula dónde está el robot en `map`, le resta lo que dice la odometría y publica la **diferencia** como `map → odom`. Encadenando las dos transformaciones, cualquier nodo obtiene `map → base_footprint` con `lookup_transform`.

### 2.4 Localización con AMCL

AMCL (*Adaptive Monte Carlo Localization*) representa la pose del robot con un conjunto de **partículas**: cada una es una hipótesis «el robot está aquí, orientado así». En cada ciclo:

```mermaid
stateDiagram-v2
    [*] --> Inicializar: /initialpose o set_initial_pose
    Inicializar --> Predecir
    Predecir --> Corregir: el robot avanzó update_min_d<br/>o giró update_min_a
    Corregir --> Remuestrear: cada resample_interval<br/>actualizaciones
    Remuestrear --> Publicar
    Publicar --> Predecir: /amcl_pose, /particle_cloud<br/>y TF map→odom
    note right of Predecir
        Mueve cada partícula con la odometría
        y le añade ruido (alpha1..alpha5)
    end note
    note right of Corregir
        Compara el escaneo con el mapa desde
        cada partícula y le da un peso
    end note
    note right of Remuestrear
        Duplica las partículas con más peso
        y elimina las de menos (KLD ajusta
        su número entre min y max_particles)
    end note
```

La pose publicada en `/amcl_pose` (`geometry_msgs/msg/PoseWithCovarianceStamped`) es la media de las partículas, y su **covarianza** mide cuánto están dispersas. La raíz cuadrada de los elementos de la diagonal da las **desviaciones típicas** σx, σy y σyaw: si las partículas están juntas, AMCL está seguro.

La configuración está en [curso_navigation/config/amcl.yaml](../../ros2_ws/src/curso_navigation/config/amcl.yaml) (los valores por defecto de Nav2 con cambios marcados `CURSO:`). Los parámetros que más importan:

| Parámetro | Valor | Qué controla |
|---|---|---|
| `min_particles` / `max_particles` | 200 / 1000 | Rango de partículas. Más partículas: más robusto, más CPU |
| `alpha1` … `alpha5` | 0.2 | Cuánto se desconfía de la odometría. Más alto: nube más dispersa y σ mayor |
| `laser_model_type` | `likelihood_field` | Modelo del láser: compara cada punto con la distancia al obstáculo más cercano del mapa |
| `laser_min_range` / `laser_max_range` | 0.12 / 10.0 | Alcances del láser de `curso_robot` |
| `update_min_d` / `update_min_a` | 0.25 m / 0.2 rad | AMCL solo actualiza (y publica) cuando el robot se mueve |
| `set_initial_pose` + `initial_pose.*` | `true`, (-3, 0, 0) | Pose inicial al arrancar, sin esperar a `/initialpose` |

La pose inicial también se puede dar en marcha publicando en `/initialpose` (es lo que hace la herramienta **2D Pose Estimate** de RViz). AMCL reparte entonces las partículas alrededor de esa pose con la covarianza indicada.

### 2.5 Guardar el mapa

| Forma | Comando | Archivos | Para qué |
|---|---|---|---|
| `map_saver_cli` (Nav2) | `ros2 run nav2_map_server map_saver_cli -f <nombre>` | `<nombre>.pgm` + `<nombre>.yaml` | Cargarlo con `map_server` para navegar con AMCL |
| Servicio `save_map` de slam_toolbox | `ros2 service call /slam_toolbox/save_map slam_toolbox/srv/SaveMap "{name: {data: '<nombre>'}}"` | `<nombre>.pgm` + `<nombre>.yaml` | Lo mismo, sin lanzar otro nodo |
| Servicio `serialize_map` de slam_toolbox | `ros2 service call /slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph "{filename: '<nombre>'}"` | `<nombre>.posegraph` + `<nombre>.data` | Guardar el **grafo** completo (poses y escaneos) para seguir mapeando otro día o localizarse con slam_toolbox |

El `.pgm` es una imagen en escala de grises (blanco: libre; negro: ocupado; gris: desconocido) y el `.yaml` dice cómo interpretarla:

```yaml
# curso_navigation/maps/curso_world.yaml (el mapa que usa el resto de la fase 3;
# los comentarios de la derecha se han añadido aquí para explicarlo)
image: curso_world.pgm
mode: trinary                  # tres valores: libre, ocupado, desconocido
resolution: 0.0500             # 5 cm por píxel
origin: [-4.95, -3.95, 0]      # posición (x, y, yaw) del píxel inferior izquierdo en map
negate: 0
occupied_thresh: 0.65          # probabilidad > 0.65: ocupado
free_thresh: 0.196             # probabilidad < 0.196: libre
```

El `origin` original que guardó `slam_toolbox` era `[-1.978, -3.970, 0]`: `slam_toolbox` coloca el frame `map` donde arranca el robot, que en Gazebo está en (-3, 0). Al mapa del curso se le restaron 3 m en x para que `map` coincida con el mundo de Gazebo; así una posición leída en Gazebo vale directamente como objetivo de navegación. Después se redondeó a un múltiplo de la resolución, `[-4.95, -3.95, 0]` (menos de 3 cm de diferencia), porque la `StaticLayer` de Nav2 avisa si el origen no está alineado con las celdas.

Los dos servicios de `slam_toolbox` reciben **rutas relativas al directorio desde el que se lanzó `slam_toolbox`**, no al de la terminal que llama al servicio: usa rutas absolutas.

## 3. Ejemplo guiado

El ejemplo tiene dos partes:

1. Dos launch del paquete [`curso_navigation`](../../ros2_ws/src/curso_navigation), que arrancan la simulación de la fase 2 junto a `slam_toolbox` o junto a `map_server` + AMCL.
2. Un nodo propio, `localization_monitor`, que vigila `/map` y `/amcl_pose` y resume cada `report_period` segundos qué parte del mapa se conoce y si el robot está localizado. Publica el resultado en `/localized` (`std_msgs/msg/Bool`) y, opcionalmente, envía una pose inicial a `/initialpose`.

| Launch | Argumentos (valor por defecto) |
|---|---|
| `slam.launch.py` | `sim` (true), `gui` (true), `rviz` (true), `use_sim_time` (true), `slam_params_file` (config/slam_toolbox.yaml) |
| `localization.launch.py` | `sim`, `gui`, `rviz`, `use_sim_time`, `map` (maps/curso_world.yaml), `params_file` (config/amcl.yaml), `x`/`y`/`yaw` (pose inicial de AMCL: -3, 0, 0), `sim_x`/`sim_y`/`sim_yaw` (dónde aparece el robot en Gazebo: -3, 0, 0) |

Los dos incluyen `sim.launch.py` de `curso_robot_gazebo` dentro de un `GroupAction` con la condición `sim`; con `sim:=false` se pueden usar con un robot real o con un bag. Separar `x` de `sim_x` permite el ejercicio 2: el robot aparece en un sitio y a AMCL se le dice otro.

| Parámetro de `localization_monitor` | Por defecto | Qué hace |
|---|---|---|
| `sigma_xy_threshold` / `sigma_yaw_threshold` | 0.3 m / 0.3 rad | Umbrales para considerar el robot localizado |
| `report_period` | 2.0 s | Cada cuánto escribe el resumen |
| `publish_initial_pose` | false | Si es `true`, publica una vez `initial_x`, `initial_y`, `initial_yaw` en `/initialpose` |

Los umbrales de 0.3 salen de medir: con los `alpha` de Nav2 (0.2), mientras el robot navega σ oscila entre 0.13 y 0.40 m (lo verás en la [salida de la sección 3.2 del módulo 3.2](3_2_nav2.md#32-c)). Con un umbral de 0.15 el robot no estaría «localizado» casi nunca.

### 3.1 Python

Paquete [`m3_1_slam_py`](../../ros2_ws/src/m3_1_slam_py):

```text
m3_1_slam_py/
├── package.xml               # rclpy, nav_msgs, geometry_msgs, std_msgs; exec_depend curso_navigation
├── setup.py / setup.cfg      # entry point localization_monitor
├── resource/m3_1_slam_py
├── m3_1_slam_py/
│   ├── __init__.py
│   ├── py.typed
│   └── localization_monitor.py
└── test/                     # linters + test_localization_math.py (4 pruebas unitarias)
```

La parte más importante es la **QoS**. `map_server`, `slam_toolbox` y AMCL publican `/map` y `/amcl_pose` como *latched* (`RELIABLE` + `TRANSIENT_LOCAL`): el último mensaje queda guardado para quien se suscriba más tarde (repasa el [módulo 2.4](../fase2_intermedio/2_4_qos_dds.md)). El monitor pide lo mismo:

```python
# localization_monitor.py (extracto)
# ERROR TÍPICO: suscribirse a /map con la QoS por defecto (VOLATILE):
# el mapa ya publicado no llega nunca y el nodo parece «colgado».
latched = QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE,
                     durability=DurabilityPolicy.TRANSIENT_LOCAL)
self.create_subscription(OccupancyGrid, '/map', self.on_map, latched)
self.create_subscription(
    PoseWithCovarianceStamped, '/amcl_pose', self.on_amcl_pose, latched)
```

Las cuentas están en funciones puras, fuera de la clase, para poder probarlas sin ROS (`test/test_localization_math.py`):

```python
def map_stats(cells: Sequence[int]) -> tuple[float, float, float]:
    """
    Devuelve (% conocido, % libre, % ocupado) de las celdas de un OccupancyGrid.

    Una celda es «ocupada» si su valor es >= 65 (el umbral occupied_thresh
    del mapa), libre si está entre 0 y 64 y desconocida si vale -1.
    """
    ...

def sigmas_from_covariance(cov: Sequence[float]) -> tuple[float, float, float]:
    """
    Extrae (σx, σy, σyaw) de la covarianza 6x6 de un PoseWithCovariance.

    La matriz se guarda por filas en 36 números (x, y, z, rot x, rot y, rot z):
    la varianza de x está en [0], la de y en [7] y la de yaw en [35].
    """
    return (math.sqrt(max(cov[0], 0.0)), math.sqrt(max(cov[7], 0.0)),
            math.sqrt(max(cov[35], 0.0)))
```

Y la decisión de «localizado» tiene en cuenta un detalle que se descubre al ejecutarlo: al arrancar, AMCL publica la pose inicial con una covarianza **casi nula** (en la prueba, `1.47e-13`), antes de procesar ningún escaneo:

```python
# ERROR TÍPICO: dar por buena una covarianza nula. AMCL publica la
# pose inicial con covarianza 0 (o casi: valores del orden de 1e-9)
# antes de procesar el primer escaneo: σ ≈ 0 significa «sin
# estimar», no «localización perfecta». Por eso se compara con
# MIN_SIGMA (1 mm) y no con 0: ningún filtro real baja de ese valor.
estimated = max(sx, sy, syaw) > MIN_SIGMA
localized = (estimated and max(sx, sy) < self.sigma_xy_threshold
             and syaw < self.sigma_yaw_threshold)
```

La pose inicial opcional espera a que AMCL esté suscrito: `/initialpose` es `VOLATILE`, y un mensaje publicado antes de que exista el suscriptor se pierde.

```python
def try_publish_initial_pose(self) -> None:
    """Publica la pose inicial en cuanto AMCL está suscrito a /initialpose."""
    if self.initial_pose_pub.get_subscription_count() == 0:
        return
    ...
    # Incertidumbre inicial: σ = 0.5 m en x e y, σ = 0.25 rad en yaw
    # (los mismos valores por defecto que usa RViz).
    covariance = [0.0] * 36
    covariance[0] = covariance[7] = 0.25
    covariance[35] = 0.0685
    msg.pose.covariance = covariance
    self.initial_pose_pub.publish(msg)
    ...
    # Solo una vez: cancelamos el timer.
    if self.initial_pose_timer is not None:
        self.initial_pose_timer.cancel()
```

**Compilar y ejecutar** (cada bloque en una terminal, con el workspace cargado):

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws
colcon build --symlink-install --packages-select curso_navigation m3_1_slam_py
source install/setup.bash

# Terminal 1: simulación + slam_toolbox + RViz
ros2 launch curso_navigation slam.launch.py

# Terminal 2: el monitor (use_sim_time porque el reloj lo marca Gazebo)
ros2 run m3_1_slam_py localization_monitor --ros-args -p use_sim_time:=true -p report_period:=10.0

# Terminal 3: conducir el robot por todo el mundo
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p stamped:=true
```

**Salida real** mientras se recorría el mundo (cada 10 s; el robot se condujo por todas las habitaciones). En modo SLAM no hay AMCL, así que la segunda mitad del informe espera; lo interesante es cómo crece el mapa:

```text
[INFO] [localization_monitor]: Vigilando /map y /amcl_pose (umbrales: σxy < 0.30 m, σyaw < 0.30 rad)
[INFO] [localization_monitor]: Mapa 199x159 celdas de 0.05 m (10.0 x 8.0 m): 5.0 % conocido (libre 4.9 %, ocupado 0.1 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x159 celdas de 0.05 m (10.0 x 8.0 m): 57.9 % conocido (libre 55.5 %, ocupado 2.4 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x159 celdas de 0.05 m (10.0 x 8.0 m): 64.4 % conocido (libre 61.6 %, ocupado 2.8 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x160 celdas de 0.05 m (10.0 x 8.0 m): 66.0 % conocido (libre 63.1 %, ocupado 2.9 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x160 celdas de 0.05 m (10.0 x 8.0 m): 68.3 % conocido (libre 65.1 %, ocupado 3.2 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x160 celdas de 0.05 m (10.0 x 8.0 m): 69.3 % conocido (libre 65.9 %, ocupado 3.3 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 71.9 % conocido (libre 68.9 %, ocupado 3.0 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 76.4 % conocido (libre 73.3 %, ocupado 3.0 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 91.0 % conocido (libre 87.1 %, ocupado 3.9 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 93.0 % conocido (libre 88.8 %, ocupado 4.2 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 94.5 % conocido (libre 90.1 %, ocupado 4.4 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.3 % conocido (libre 91.8 %, ocupado 4.5 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.4 % conocido (libre 91.8 %, ocupado 4.6 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.5 % conocido (libre 91.8 %, ocupado 4.7 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.5 % conocido (libre 91.8 %, ocupado 4.8 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.6 % conocido (libre 91.8 %, ocupado 4.8 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.5 % conocido (libre 91.8 %, ocupado 4.7 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.5 % conocido (libre 91.8 %, ocupado 4.7 %) | AMCL: esperando /amcl_pose
```

El mapa empieza con 199 × 159 celdas y crece hasta 200 × 160 en cuanto el láser ve las paredes de los bordes: `slam_toolbox` agranda el mapa según lo necesita. El 4 % restante desconocido corresponde al interior de los obstáculos y a rincones que el láser no ve.

Para **localizarse** sobre el mapa guardado:

```bash
# Terminal 1: simulación + map_server + AMCL + RViz
ros2 launch curso_navigation localization.launch.py
# Terminal 2
ros2 run m3_1_slam_py localization_monitor --ros-args -p use_sim_time:=true
# Terminal 3: girar el robot en el sitio durante unos 10 s (Ctrl+C para parar)
ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped '{twist: {angular: {z: 0.8}}}'
```

**Salida real.** Mientras el robot está quieto, AMCL no ha procesado ningún escaneo y la covarianza es casi nula («sin estimar»). En cuanto gira, AMCL empieza a actualizar y σ se estabiliza entre 0.11 y 0.20:

```text
[INFO] [localization_monitor]: Vigilando /map y /amcl_pose (umbrales: σxy < 0.30 m, σyaw < 0.30 rad)
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-3.00, 0.00): σx=0.000 m σy=0.000 m σyaw=0.000 rad -> sin estimar (covarianza nula)
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-3.00, 0.00): σx=0.000 m σy=0.000 m σyaw=0.000 rad -> sin estimar (covarianza nula)
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-3.00, 0.00): σx=0.000 m σy=0.000 m σyaw=0.000 rad -> sin estimar (covarianza nula)
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-3.00, 0.00): σx=0.000 m σy=0.000 m σyaw=0.000 rad -> sin estimar (covarianza nula)
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-3.00, 0.00): σx=0.000 m σy=0.000 m σyaw=0.000 rad -> sin estimar (covarianza nula)
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-2.97, 0.02): σx=0.119 m σy=0.109 m σyaw=0.135 rad -> LOCALIZADO
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-2.96, -0.04): σx=0.145 m σy=0.186 m σyaw=0.144 rad -> LOCALIZADO
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-2.94, 0.02): σx=0.146 m σy=0.162 m σyaw=0.159 rad -> LOCALIZADO
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-2.96, 0.05): σx=0.147 m σy=0.173 m σyaw=0.142 rad -> LOCALIZADO
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-2.93, 0.02): σx=0.147 m σy=0.195 m σyaw=0.148 rad -> LOCALIZADO
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-2.93, 0.04): σx=0.161 m σy=0.164 m σyaw=0.150 rad -> LOCALIZADO
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-2.94, 0.03): σx=0.112 m σy=0.188 m σyaw=0.165 rad -> LOCALIZADO
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.2 % conocido (libre 91.7 %, ocupado 4.5 %) | AMCL en (-2.93, -0.01): σx=0.164 m σy=0.149 m σyaw=0.149 rad -> LOCALIZADO
```

### 3.2 C++

Paquete [`m3_1_slam_cpp`](../../ros2_ws/src/m3_1_slam_cpp):

```text
m3_1_slam_cpp/
├── package.xml
├── CMakeLists.txt            # C++20, -Wall -Wextra -Wpedantic, target_link_libraries(${pkg_TARGETS})
└── src/localization_monitor.cpp
```

La QoS *latched* se escribe con los atajos de `rclcpp::QoS`:

```cpp
// localization_monitor.cpp (extracto)
// ERROR TÍPICO: suscribirse a /map con la QoS por defecto (VOLATILE): el
// mapa ya publicado no llega nunca y el nodo parece «colgado».
const auto latched = rclcpp::QoS(1).reliable().transient_local();

// Callbacks con lambdas que capturan this: más cortas y legibles que
// std::bind(&LocalizationMonitor::on_map, this, std::placeholders::_1),
// y el compilador comprueba el tipo del mensaje directamente.
map_sub_ = create_subscription<OccupancyGrid>(
  "/map", latched, [this](const OccupancyGrid & msg) {on_map(msg);});
```

El temporizador del informe se crea con `create_timer` y no con `create_wall_timer`:

```cpp
// create_timer usa el reloj del nodo: con use_sim_time:=true avanza con
// /clock, igual que create_timer de rclpy. create_wall_timer usaría el reloj
// del sistema aunque la simulación vaya más lenta o esté en pausa.
report_timer_ = create_timer(
  std::chrono::duration<double>(report_period), [this]() {report();});
```

La comprobación de «covarianza nula» es la misma que en Python, con `kMinSigma = 1e-3`:

```cpp
const bool estimated = std::max({sx, sy, syaw}) > kMinSigma;
localized = estimated && std::max(sx, sy) < sigma_xy_threshold_ &&
  syaw < sigma_yaw_threshold_;
```

**Compilar y ejecutar:**

```bash
colcon build --symlink-install --packages-select m3_1_slam_cpp \
  --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
source install/setup.bash
ros2 run m3_1_slam_cpp localization_monitor --ros-args -p use_sim_time:=true -p report_period:=10.0
```

**Salida real**, en la misma sesión de SLAM que la de Python (los dos monitores a la vez):

```text
[INFO] [localization_monitor]: Vigilando /map y /amcl_pose (umbrales: σxy < 0.30 m, σyaw < 0.30 rad)
[INFO] [localization_monitor]: Mapa 199x159 celdas de 0.05 m (9.9 x 8.0 m): 53.8 % conocido (libre 51.7 %, ocupado 2.1 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x159 celdas de 0.05 m (9.9 x 8.0 m): 64.1 % conocido (libre 61.4 %, ocupado 2.7 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x160 celdas de 0.05 m (9.9 x 8.0 m): 65.7 % conocido (libre 62.8 %, ocupado 2.9 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x160 celdas de 0.05 m (9.9 x 8.0 m): 68.0 % conocido (libre 64.8 %, ocupado 3.2 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x160 celdas de 0.05 m (9.9 x 8.0 m): 68.9 % conocido (libre 65.6 %, ocupado 3.3 %) | AMCL: esperando /amcl_pose
...
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.5 % conocido (libre 91.8 %, ocupado 4.7 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.5 % conocido (libre 91.8 %, ocupado 4.7 %) | AMCL: esperando /amcl_pose
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| QoS *latched* | `QoSProfile(depth=1, reliability=RELIABLE, durability=TRANSIENT_LOCAL)` | `rclcpp::QoS(1).reliable().transient_local()` |
| Temporizador con tiempo simulado | `create_timer` (siempre usa el reloj del nodo) | `create_timer`; `create_wall_timer` **no** respeta `use_sim_time` |
| Estado «aún no recibido» | `None` (`tuple[...] \| None`) | `std::optional<...>` |
| Cuentas del mapa y la covarianza | Funciones puras probadas con pytest | Funciones libres en el mismo archivo |
| Formato del informe | f-strings | `std::snprintf` a un búfer (mismo texto exacto) |
| Pose inicial | `get_subscription_count()` + `timer.cancel()` | `get_subscription_count()` + `timer->cancel()` |

## 4. Inspección y depuración

Con `slam.launch.py` o `localization.launch.py` en marcha:

```bash
# ¿Quién publica /map y con qué QoS? Debe salir Durability: TRANSIENT_LOCAL
ros2 topic info /map -v

# Árbol TF: con SLAM, map→odom lo publica slam_toolbox; con AMCL, amcl
ros2 run tf2_ros tf2_echo map odom
ros2 run tf2_tools view_frames      # genera frames_<fecha>.pdf

# AMCL es un nodo gestionado (lifecycle): debe estar «active»
ros2 lifecycle get /amcl
ros2 lifecycle get /map_server

# Pose y covarianza de AMCL (solo cambia cuando el robot se mueve)
ros2 topic echo /amcl_pose --once
```

`tf2_echo map odom` al final de la sesión de SLAM, con el robot de vuelta en el punto de partida. Es la corrección acumulada que publica `slam_toolbox`:

```text
[INFO] [tf2_echo]: Waiting for transform map ->  odom: Invalid frame ID "map" passed to canTransform argument target_frame - frame does not exist
At time 180.500000000
- Translation: [0.004, 0.004, 0.000]
- Rotation: in Quaternion (xyzw) [0.000, 0.000, -0.000, 1.000]
- Rotation: in RPY (radian) [0.000, 0.000, -0.000]
- Rotation: in RPY (degree) [0.000, 0.000, -0.000]
```

Solo 4 mm: en Gazebo la odometría del plugin `DiffDrive` no tiene ruido ni patinazos, así que `slam_toolbox` apenas tiene nada que corregir. En un robot real, después del mismo recorrido, esta transformación suele valer decímetros y unos grados. Por eso, en simulación, el cierre de bucle apenas cambia el mapa; para verlo actuar de verdad hace falta un robot real o un bag grabado con uno.

En RViz, `slam.rviz` muestra el mapa (topic `/map`, durabilidad *Transient Local*), el láser y el modelo del robot. Mientras conduces, el mapa crece y se corrige cuando se cierra un bucle:

![RViz con slam_toolbox construyendo el mapa de curso_world](assets/3_1_rviz_slam.png)

Con `localization.launch.py`, RViz usa `localization.rviz`: la configuración de Nav2 sin los paneles *Navigation 2*, *Selector* y *Docking*, que solo tienen sentido con la navegación completa (3.2). El display **Amcl Particle Swarm** (clase `nav2_rviz_plugins/ParticleCloud`, topic `/particle_cloud`) dibuja las partículas de AMCL como flechas verdes:

![RViz con la nube de partículas de AMCL dispersa tras una pose inicial errónea](assets/3_1_rviz_amcl_particulas.png)

`rqt_graph` en modo localización muestra que AMCL solo necesita tres entradas: `/map`, `/scan` y `/tf`:

![rqt_graph de localization.launch.py con map_server, amcl y el monitor](assets/3_1_rqt_graph_localizacion.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| El monitor (o RViz) no recibe nunca `/map` | Suscripción con durabilidad `VOLATILE` a un topic *latched* | `TRANSIENT_LOCAL` + `RELIABLE` en la suscripción; en RViz, *Durability Policy: Transient Local* |
| AMCL avisa sin parar de que descarta escaneos (*Message Filter dropping message*) | Falta la TF `odom → base_footprint` (simulación parada) o `use_sim_time` distinto entre nodos | Comprobar `ros2 run tf2_ros tf2_echo odom base_footprint` y que todos los nodos usan el mismo reloj |
| `/amcl_pose` no cambia | AMCL solo actualiza cuando el robot se mueve más de `update_min_d` o gira más de `update_min_a` | Mover el robot; no es un fallo |
| El monitor dice «LOCALIZADO» con σ = 0.000 | Covarianza inicial casi nula de AMCL antes del primer escaneo | Comparar σ con un mínimo (1 mm), no con 0 |
| AMCL dice estar seguro (σ pequeña) pero el robot está en otro sitio | Pose inicial errónea: las partículas convergen a un mínimo local que también encaja | Dar la pose correcta (`/initialpose` o 2D Pose Estimate); ejercicio 2 |
| El mapa de SLAM sale doblado o con paredes repetidas | Odometría mala, giros demasiado rápidos o pocos cierres de bucle | Conducir más despacio, volver a zonas ya vistas; revisar `minimum_travel_*` |
| `save_map` devuelve éxito pero no aparece el archivo | La ruta relativa se resuelve en el directorio de `slam_toolbox`, no en el tuyo | Usar rutas absolutas |
| El robot aparece desplazado respecto al mapa | El `origin` del `.yaml` no corresponde con el mundo | Fijar `origin` para que `map` coincida con el mundo (o dar la pose inicial correcta) |
| AMCL ignora la pose publicada en `/initialpose` y dice `Received initialpose message is malformed. Rejecting.` | Nav2 valida el mensaje antes de usarlo: el cuaternión tiene que estar normalizado (con una tolerancia de 1e-4), `header.frame_id` no puede estar vacío y la covarianza no puede tener valores negativos. Un cuaternión escrito a mano, como `{z: 0.2, w: 0.98}`, no pasa la comprobación | Calcular el cuaternión a partir del ángulo (`z = sin(yaw/2)`, `w = cos(yaw/2)`), como hace `localization_monitor`, o usar *2D Pose Estimate* en RViz |
| RViz abre pero la vista 3D queda vacía o negra (sin mapa ni rejilla) al lanzar solo la localización con `nav2.rviz` | En Lyrical, los paneles *Navigation 2*, *Selector* y *Docking* de `nav2_rviz_plugins` esperan a `bt_navigator`, `controller_server` y el resto de servidores de navegación, y mientras esperan RViz no dibuja | Usar `localization.rviz` (es la que abre `localization.launch.py`) o cerrar esos paneles; con la navegación completa (`nav2.launch.py`) no pasa |

## 6. Ejercicios

Las soluciones están en [soluciones/3_1_slam_localizacion.md](soluciones/3_1_slam_localizacion.md).

**Ejercicio 1: mapear el mundo.** Construye el mapa de `curso_world` con `slam.launch.py` conduciendo el robot por todas las habitaciones. Sigue con `localization_monitor` el porcentaje de mapa conocido. Cuando pase del 95 %, guárdalo de las tres formas de la sección 2.5 y compara los archivos. ¿Qué diferencia hay entre el `origin` de tu mapa y el de `curso_navigation/maps/curso_world.yaml`? ¿Por qué?

<details><summary>Pista</summary>

`teleop_twist_keyboard` necesita `-p stamped:=true` porque el robot del curso recibe `TwistStamped`. Vuelve al punto de partida al final para cerrar el bucle. Para el `origin`, piensa en dónde estaba el robot (en el mundo) cuando `slam_toolbox` creó el frame `map`.

</details>

[Ver solución](soluciones/3_1_slam_localizacion.md#ejercicio-1)

**Ejercicio 2: localizarse con AMCL desde una pose inicial errónea.** Lanza `localization.launch.py` diciéndole a AMCL que el robot está en (-2, 1) cuando en realidad está en (-3, 0) (argumentos `x`/`y` frente a `sim_x`/`sim_y`). Observa con `localization_monitor` qué estima AMCL, mueve el robot y comprueba si converge. Después corrige la pose publicando en `/initialpose` con el propio monitor (`publish_initial_pose:=true`).

<details><summary>Pista</summary>

Haz girar el robot sobre sí mismo (`ros2 topic pub` a `/cmd_vel` con `twist.angular.z`) para que el láser vea todo el entorno. Fíjate en que σ puede ser pequeña aunque la pose esté mal: AMCL solo mide la dispersión de sus partículas, no si son correctas.

</details>

[Ver solución](soluciones/3_1_slam_localizacion.md#ejercicio-2)

**Ejercicio 3 (reto abierto): el robot secuestrado.** Con AMCL localizado, pide una **localización global** (`/reinitialize_global_localization`): las partículas se reparten por todo el mapa. ¿Consigue AMCL volver a encontrar el robot? ¿Cuánto tiene que moverse? ¿Qué pasa si cambias `max_particles` o los `alpha`? Propón una forma de detectar automáticamente que el robot se ha perdido.

<details><summary>Pista</summary>

El servicio es `std_srvs/srv/Empty`. Para mover el robot de forma repetible, usa un conductor por waypoints o un bag con `/cmd_vel`. AMCL tiene parámetros `recovery_alpha_fast` y `recovery_alpha_slow` que inyectan partículas aleatorias cuando la verosimilitud media cae: búscalos en la documentación.

</details>

[Ver solución](soluciones/3_1_slam_localizacion.md#ejercicio-3)

## 7. Resumen

- SLAM construye el mapa y localiza a la vez; una vez guardado el mapa, AMCL localiza sobre él con menos coste.
- `slam_toolbox` mantiene un grafo de poses: la odometría y el *scan matching* crean aristas, y los cierres de bucle corrigen la deriva al optimizar el grafo.
- El árbol TF es `map → odom → base_footprint`: la odometría publica `odom → base_footprint` (continua, deriva) y el localizador publica `map → odom` (la corrección), para que ningún frame tenga dos padres.
- AMCL es un filtro de partículas: predice con la odometría, corrige con el láser y remuestrea. Su covarianza mide la dispersión de las partículas, **no** si son correctas.
- `/map` y `/amcl_pose` son *latched* (`TRANSIENT_LOCAL`): quien se suscriba debe pedir la misma durabilidad.
- El mapa se guarda como `.pgm` + `.yaml` (para `map_server`) o como grafo serializado `.posegraph` + `.data` (para seguir con `slam_toolbox`).
- Una pose inicial errónea puede converger a una pose falsa con σ pequeña: hay que dar la pose correcta con `/initialpose`.

## 8. Para saber más

- [Nav2: navegar mientras se cartografía (SLAM)](https://docs.nav2.org/lyrical/tutorials/general_tutorials/navigation2_with_slam/navigation2_with_slam/)
- [slam_toolbox (código, parámetros y servicios)](https://github.com/SteveMacenski/slam_toolbox)
- [slam_toolbox en el índice de paquetes](https://index.ros.org/p/slam_toolbox/)
- [Configuración de AMCL](https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/others/configuring_amcl/)
- [Configuración de map_server](https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/map_server/configuring_map_server/) y de [map_saver](https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/map_server/configuring_map_saver/)
- [Configuración del lifecycle manager de Nav2](https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/configuring_lifecycle_manager/)
- [REP 105: frames de coordenadas para robots móviles](https://reps.openrobotics.org/rep-0105/)
- [Introducción a tf2](https://docs.ros.org/en/lyrical/ROS-Framework/interfaces/Working-with-interfaces/Introduction-To-Tf2/Introduction-To-Tf2.html)
- [Configuración de calidad de servicio (QoS)](https://docs.ros.org/en/lyrical/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html)
- [Nodos gestionados (lifecycle)](https://docs.ros.org/en/lyrical/ROS-Framework/nodes/Working-with-nodes/Managed-Nodes.html)

[⬅ Anterior](README.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_2_nav2.md)
