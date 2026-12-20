# Soluciones · 2.3 Simulación con Gazebo

[⬅ Volver al módulo 2.3](../2_3_gazebo.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia; las marcas de tiempo y algunos valores cambiarán en el tuyo.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**El robot en un mundo: otra pose y un obstáculo propio.**

Paquete: [`ros2_ws/src/soluciones/m2_3_ej1_world`](../../../ros2_ws/src/soluciones/m2_3_ej1_world/). Es un paquete `ament_python` sin nodos: solo un launch y un modelo, así que basta con un único paquete para los dos lenguajes.

```text
m2_3_ej1_world/
├── package.xml                     ← exec_depend: launch, launch_ros, curso_robot_gazebo, ros_gz_sim
├── setup.py                        ← instala launch/*.launch.py y models/*.sdf
├── launch/extra_obstacle.launch.py
└── models/red_barrel.sdf
```

**El modelo** es un `<model>` suelto (no un `<world>`), estático para que no caiga ni se mueva si el robot lo empuja:

```xml
<sdf version="1.12">
  <model name="red_barrel">
    <static>true</static>
    <link name="link">
      <pose>0 0 0.45 0 0 0</pose>   <!-- el cilindro se centra en su origen: lo subimos media altura -->
      <collision name="collision">
        <geometry><cylinder><radius>0.25</radius><length>0.9</length></cylinder></geometry>
      </collision>
      <visual name="visual">
        <geometry><cylinder><radius>0.25</radius><length>0.9</length></cylinder></geometry>
        <material>
          <ambient>0.8 0.1 0.1 1</ambient>
          <diffuse>0.8 0.1 0.1 1</diffuse>
        </material>
      </visual>
    </link>
  </model>
</sdf>
```

**El launch** incluye la simulación común con otra pose (45° = 0.785 rad) y añade un segundo `create` para el bidón:

```python
sim = GroupAction([
    IncludeLaunchDescription(
        PathJoinSubstitution(
            [FindPackageShare('curso_robot_gazebo'), 'launch', 'sim.launch.py']),
        launch_arguments=[
            ('gui', LaunchConfiguration('gui')),
            ('x', '-4.0'), ('y', '-3.0'), ('yaw', '0.785'),
        ],
    ),
])
# ERROR TÍPICO: dos modelos con el mismo -name; Gazebo rechaza el segundo
# salvo que se pase -allow_renaming.
barrel = Node(
    package='ros_gz_sim',
    executable='create',
    arguments=[
        '-file', PathJoinSubstitution(
            [FindPackageShare('m2_3_ej1_world'), 'models', 'red_barrel.sdf']),
        '-name', 'red_barrel', '-x', '-2.5', '-y', '-1.5', '-z', '0.0',
    ],
    output='screen',
)
```

`launch_arguments` se pasa como lista de pares en lugar de `{...}.items()`: mypy (test `test_mypy`) rechaza el diccionario cuando mezcla textos y sustituciones.

**Ejecución:**

```bash
colcon build --symlink-install --packages-up-to m2_3_ej1_world
source install/setup.bash
ros2 launch m2_3_ej1_world extra_obstacle.launch.py            # gui:=false para no abrir ventanas
```

```text
[INFO] [gazebo-1]: process started with pid [370988]
[INFO] [robot_state_publisher-2]: process started with pid [370989]
[INFO] [create-3]: process started with pid [370991]
[INFO] [parameter_bridge-4]: process started with pid [370992]
[INFO] [create-5]: process started with pid [371000]
[create-5] [INFO] [1797719327.782767680] [ros_gz_sim]: Entity creation successful.
[create-3] [INFO] [1797719327.784933540] [ros_gz_sim]: Entity creation successful.
```

Hay dos `create`: `create-3` (el robot, desde `/robot_description`) y `create-5` (el bidón, desde el archivo). Gazebo confirma los modelos del mundo:

```bash
gz model --list
```

```text
    - box_a
    - box_b
    - cylinder_a
    - cylinder_b
    - curso_robot
    - red_barrel
```

**¿A qué distancia lo ve el robot?** El scan tiene 360 haces que empiezan en −π, así que el haz 180 apunta hacia delante. `ros2 topic echo --field ranges` imprime el array en una línea; un poco de Python saca ese haz:

```bash
ros2 topic echo --once /scan --field ranges | python3 -c "import sys; t = sys.stdin.read(); r = [float(x) for x in t.split('[')[1].split(']')[0].split(',')]; print(f'Delante (haz 180): {r[180]:.2f} m')"
```

```text
Delante (haz 180): 1.74 m
```

Comprobación: el robot está en (−4, −3) mirando a 45° y el bidón en (−2.5, −1.5): la distancia entre centros es √(1.5² + 1.5²) = 2.12 m. Restando el radio del bidón (0.25 m) y lo que el lidar está adelantado respecto al centro del robot (unos 0.12 m), queda ≈ 1.75 m.

![Gazebo con el robot en (-4, -3) mirando al bidón rojo](../assets/2_3_ej1_red_barrel.png)

## Ejercicio 2

**Láser y cámara.** Con `ros2 launch curso_robot_gazebo sim.launch.py gui:=false` en marcha:

**1. El scan**, sin los arrays:

```bash
ros2 topic echo --once /scan --no-arr
```

```text
header:
  stamp:
    sec: 22
    nanosec: 0
  frame_id: laser_link
angle_min: -3.141590118408203
angle_max: 3.141590118408203
angle_increment: 0.017501894384622574
time_increment: 0.0
scan_time: 0.0
range_min: 0.11999999731779099
range_max: 10.0
ranges: '<sequence type: float, length: 360>'
intensities: '<sequence type: float, length: 360>'
---
```

- **360 muestras** en una vuelta completa (de −π a π).
- Resolución: 0.0175 rad = **1°**.
- Rango válido: de **0.12 m a 10 m**. Las lecturas fuera de ese intervalo (o `inf`) significan «sin eco» y hay que descartarlas, como hace `front_min_distance`.

**2. La imagen y la cámara:**

```bash
ros2 topic echo --once /camera/image_raw --no-arr
ros2 topic echo --once /camera/camera_info --field k
```

```text
header:
  stamp:
    sec: 56
    nanosec: 334000000
  frame_id: camera_optical_link
height: 480
width: 640
encoding: rgb8
is_bigendian: 0
step: 1920
data: '<sequence type: uint8, length: 921600>'
---
[554.38270569   0.         320.           0.         554.38270569
 240.           0.           0.           1.        ]
---
```

- **640 x 480** píxeles, **`rgb8`** (3 bytes por píxel: `step` = 640 × 3 = 1920; `data` = 1920 × 480 = 921600 bytes).
- `frame_id`: **`camera_optical_link`**, el frame óptico (z hacia delante, x a la derecha, y hacia abajo; REP 103), no `camera_link`.
- La matriz `k` (intrínsecos) da una distancia focal fx = fy ≈ **554.4 píxeles** y el centro óptico en (320, 240). Con un ancho de 640 px, equivale a un campo de visión horizontal de 2·atan(320 / 554.4) ≈ 60°.

**3. Frecuencias:**

```bash
ros2 topic hz /scan
ros2 topic hz /camera/image_raw
```

```text
average rate: 10.003
	min: 0.087s max: 0.111s std dev: 0.00753s window: 30
average rate: 14.945
	min: 0.060s max: 0.075s std dev: 0.00299s window: 30
```

Lidar a **10 Hz** y cámara a **15 Hz**, como dicen los `<update_rate>` del URDF. Si tu equipo no tiene GPU, la cámara puede ir algo más lenta: el *render* sin pantalla se hace por software.

**4. En RViz y en `rqt_image_view`:**

```bash
ros2 launch curso_robot_gazebo sim.launch.py rviz:=true
ros2 run rqt_image_view rqt_image_view /camera/image_raw
```

En RViz, la configuración `sim.rviz` ya muestra el modelo del robot, el `LaserScan` de `/scan` (puntos sobre las paredes) y la imagen de la cámara. Si añades un display a mano, recuerda que el QoS del display de `LaserScan` debe ser compatible con el del puente (*reliable* o *best effort* sirven, módulo 2.4).

![RViz con el scan sobre las paredes y la imagen de la cámara](../assets/2_3_ej2_rviz_scan_camera.png)

![rqt_image_view con la imagen de la cámara frontal](../assets/2_3_rqt_image_view.png)

## Ejercicio 3

**Teleoperación segura.** `teleop_twist_keyboard` publica en `cmd_vel` y, por defecto, `Twist`. Hacen falta `stamped:=true` (para publicar `TwistStamped`) y remapear `cmd_vel` a `cmd_vel_in` (para pasar por el filtro):

```bash
ros2 launch m2_3_gazebo_py safety_sim.launch.py                    # terminal 1
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args \
  -p stamped:=true -r cmd_vel:=cmd_vel_in                          # terminal 2
```

En la terminal 2, mantén pulsada la tecla `i` (avanzar). El robot avanza hacia la pared interior y se detiene; `safety_stop` lo avisa:

```text
[safety_stop-5] [INFO] [1797718861.996366087] [safety_stop]: safety_stop listo: frenará si hay un obstáculo a menos de 0.50 m en ±20° (/cmd_vel_in -> /cmd_vel)
[parameter_bridge-4] [INFO] [1797718879.861433242] [ros_gz_bridge]: Passing message from ROS geometry_msgs/msg/TwistStamped to Gazebo gz.msgs.Twist (showing msg only once per type)
[safety_stop-5] [WARN] [1797718887.769986663] [safety_stop]: Avance bloqueado: obstáculo a 0.49 m
[safety_stop-5] [WARN] [1797718889.900827266] [safety_stop]: Avance bloqueado: obstáculo a 0.36 m
[safety_stop-5] [WARN] [1797718891.955741397] [safety_stop]: Avance bloqueado: obstáculo a 0.36 m
```

Mientras pulsas `i`, el aviso se repite cada 2 s (el *throttle*), y el robot no se mueve: cada orden de avance llega a `/cmd_vel` con `linear.x = 0`. Con `,` (retroceder) o `j`/`l` (girar) el robot sí obedece.

**Comprobar el camino de las órdenes:**

```bash
ros2 node list
ros2 topic info /cmd_vel_in
```

```text
/robot_state_publisher
/ros_gz_bridge
/safety_stop
/teleop_twist_keyboard
Type: geometry_msgs/msg/TwistStamped
Publisher count: 1
Subscription count: 1
```

`/cmd_vel_in` tiene un publicador (`teleop_twist_keyboard`) y un suscriptor (`safety_stop`). Mientras avanzas por zona libre, lo que sale del filtro es la orden de la tecla `i` (velocidad por defecto de `teleop_twist_keyboard`: 0.5 m/s):

```bash
ros2 topic echo --once /cmd_vel
```

```text
header:
  stamp:
    sec: 1797718885
    nanosec: 186760472
  frame_id: ''
twist:
  linear:
    x: 0.5
    y: 0.0
    z: 0.0
  angular:
    x: 0.0
    y: 0.0
    z: 0.0
---
```

Fíjate en `stamp`: `teleop_twist_keyboard` lo rellena con **el reloj del sistema**, porque se arrancó sin `use_sim_time`. `safety_stop` solo pone su propio stamp (de simulación) cuando el que llega es 0. Para que todo el sistema use el mismo reloj, arráncalo también con `-p use_sim_time:=true`.

En `rqt_graph` (`ros2 run rqt_graph rqt_graph`) se ve la cadena `teleop_twist_keyboard → /cmd_vel_in → safety_stop → /cmd_vel → ros_gz_bridge`.

![rqt_graph con teleop_twist_keyboard, safety_stop y ros_gz_bridge](../assets/2_3_ej3_rqt_graph.png)

**Si te olvidas de algo:**

| Olvido | Qué pasa |
|---|---|
| `-p stamped:=true` | `teleop_twist_keyboard` publica `Twist` en `/cmd_vel_in`; `safety_stop` espera `TwistStamped` y no se conectan (`ros2 topic list -t` muestra los dos tipos) |
| `-r cmd_vel:=cmd_vel_in` | Las órdenes van directas a `/cmd_vel`, saltándose el filtro: el robot choca |

## Ejercicio 4

**Reto: deambulador.** Una posible solución, en [`soluciones/m2_3_ej4_wanderer_py`](../../../ros2_ws/src/soluciones/m2_3_ej4_wanderer_py/) y [`soluciones/m2_3_ej4_wanderer_cpp`](../../../ros2_ws/src/soluciones/m2_3_ej4_wanderer_cpp/), con el mismo comportamiento y los mismos mensajes.

```mermaid
stateDiagram-v2
    [*] --> FORWARD
    FORWARD --> TURN: frente a menos de clear_distance (0.9 m)<br/>gira hacia el lado más despejado
    TURN --> FORWARD: frente libre a más de 1.3 x clear_distance (1.17 m)
    FORWARD --> FORWARD: publica avance (0.3 m/s) a 10 Hz
    TURN --> TURN: publica giro (0.8 rad/s) a 10 Hz
```

Decisiones de diseño:

- **Histéresis del 30 %**: empieza a girar a 0.9 m y deja de girar a 1.17 m. Con un solo umbral, el robot alternaría «avanzo / giro» en cada scan.
- **Lado del giro**: compara la distancia mínima en el sector izquierdo (de 29° a 90°) y en el derecho (de −90° a −29°) y gira hacia el mayor. El frente es el sector de ±29° (`sector_half_angle` = 0.5 rad). El lado se decide al **entrar** en `TURN` y no cambia mientras gira; si se recalculase en cada scan, el robot podría oscilar entre izquierda y derecha delante de una esquina.
- **Publica a 10 Hz con un timer** y no en el callback del scan: así la frecuencia de las órdenes no depende de la del sensor, y si el scan deja de llegar, `safety_stop` sigue recibiendo órdenes y bloquea el avance por `scan_timeout`.
- **Dos capas**: `wanderer` decide y `safety_stop` protege. Si el deambulador se equivoca, el filtro sigue impidiendo el choque frontal.

El launch incluye `safety_sim.launch.py` del módulo (dentro de un `GroupAction`) y añade `wanderer` con `use_sim_time`:

```bash
colcon build --symlink-install --packages-up-to m2_3_ej4_wanderer_py m2_3_ej4_wanderer_cpp
source install/setup.bash
ros2 launch m2_3_ej4_wanderer_py wander.launch.py              # o m2_3_ej4_wanderer_cpp
```

Salida (Python; la de C++ es idéntica salvo las marcas de tiempo):

```text
[INFO] [safety_stop-5]: process started with pid [...]
[INFO] [wanderer-6]: process started with pid [289465]
[wanderer-6] [INFO] [1797717372.389738130] [wanderer]: wanderer listo: avanzo a 0.30 m/s y giro si hay algo a menos de 0.90 m
[wanderer-6] [INFO] [1797717386.567832993] [wanderer]: Obstáculo a 0.89 m: giro a la izquierda
[wanderer-6] [INFO] [1797717388.297179893] [wanderer]: Camino libre (1.22 m): avanzo
[wanderer-6] [INFO] [1797717398.321474689] [wanderer]: Obstáculo a 0.88 m: giro a la izquierda
[wanderer-6] [INFO] [1797717400.196989235] [wanderer]: Camino libre (1.22 m): avanzo
[wanderer-6] [INFO] [1797717415.970207571] [wanderer]: Obstáculo a 0.88 m: giro a la izquierda
[wanderer-6] [INFO] [1797717417.769918253] [wanderer]: Camino libre (1.24 m): avanzo
```

En un minuto de prueba, el robot recorrió la sala oeste sin chocar (comprobado con la pose real de Gazebo, `gz model -m curso_robot -p`). En esa prueba no llegó a cruzar la puerta (1.2 m de ancho) hacia la otra sala: con reglas tan simples, hacerlo es cuestión de suerte. Ir a un sitio concreto exige un planificador, que es lo que harán Nav2 y EasyNav en la fase 3.

Ideas para ampliarlo: elegir el lado del giro al azar cuando ambos están igual de despejados, hacer un giro de ángulo aleatorio en lugar de girar «hasta que esté libre», o publicar en un topic cuánto tiempo pasa el robot en cada sala (leyendo `/odom`).

## Para saber más

- [Referencias del módulo «2.3 Simulación con Gazebo»](../2_3_gazebo.md#8-para-saber-más)
- [Instalación de Gazebo con ROS (tabla de versiones)](https://gazebosim.org/docs/latest/ros_installation/)
- [Gazebo en la documentación de ROS 2 Rolling](https://docs.ros.org/en/rolling/Integrations-and-related/Simulators/Gazebo/Gazebo.html)

[⬅ Volver al módulo 2.3](../2_3_gazebo.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)
