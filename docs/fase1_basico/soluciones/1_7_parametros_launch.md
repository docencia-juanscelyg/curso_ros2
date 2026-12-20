# Soluciones · 1.7 Parámetros y launch

[⬅ Volver al módulo 1.7](../1_7_parametros_launch.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Parámetros en caliente.** Con `ros2 launch m1_7_params_launch_py sensors.launch.py` en marcha:

```bash
ros2 param list /robot1/range_sensor
ros2 param describe /robot1/range_sensor noise_stddev
ros2 param set /robot1/range_sensor noise_stddev 0.05
ros2 param dump /robot1/range_sensor > mis_params.yaml
sed -i 's/rate_hz: 5.0/rate_hz: 1.0/' mis_params.yaml     # o edítalo a mano
ros2 param load /robot1/range_sensor mis_params.yaml
ros2 param get /robot1/range_sensor rate_hz
```

Salida real de `ros2 param describe`:

```text
Parameter name: noise_stddev
  Type: double
  Description: Desviación típica del ruido [m]
  Constraints:
    Min value: 0.0
    Max value: 0.5
```

El volcado (`mis_params.yaml`) recoge los valores **actuales**, los del YAML del launch más el cambio hecho con `set`:

```yaml
/robot1/range_sensor:
  ros__parameters:
    frame_id: front_range_link
    max_distance: 1.5
    min_distance: 0.3
    noise_stddev: 0.05
    rate_hz: 5.0
    start_type_description_service: true
    use_sim_time: false
```

Y la carga, tras cambiar `rate_hz` a `1.0`:

```text
Set parameter frame_id failed: Trying to set a read-only parameter: frame_id.
Set parameter max_distance successful
Set parameter min_distance successful
Set parameter noise_stddev successful
Set parameter rate_hz successful
Set parameter start_type_description_service failed: Trying to set a read-only parameter: start_type_description_service.
Set parameter use_sim_time successful
Double value is: 1.0
```

**No se pueden cargar `frame_id` ni `start_type_description_service`** porque son de **solo lectura**: `frame_id` porque lo declaramos así, y `start_type_description_service` porque lo declara ROS 2. Solo se fijan al arrancar el nodo. `ros2 param load` aplica los parámetros **uno a uno**, así que los demás sí cambian. El nodo lo confirma en su log; fíjate en que el callback *post-set* se ejecuta para cada parámetro cargado, aunque su valor no cambie:

```text
[range_sensor-1] [INFO] [...] [robot1.range_sensor]: max_distance cambiado a 1.5
[range_sensor-1] [INFO] [...] [robot1.range_sensor]: min_distance cambiado a 0.3
[range_sensor-1] [INFO] [...] [robot1.range_sensor]: noise_stddev cambiado a 0.05
[range_sensor-1] [INFO] [...] [robot1.range_sensor]: rate_hz cambiado: 5.0 -> 1.0 Hz
[range_sensor-1] [INFO] [...] [robot1.range_sensor]: use_sim_time cambiado a False
```

> ⚠️ Redirige **solo la salida estándar** al archivo (`> mis_params.yaml`, nunca `&> mis_params.yaml` ni `> f 2>&1`). Si el middleware escribe algún aviso en stderr, como el de `rmem_max` de Cyclone DDS, acaba dentro del YAML y `ros2 param load` falla con `yaml.parser.ParserError: while parsing a block mapping`.

Como `dump` vuelca también los parámetros de solo lectura, el archivo sirve tal cual para **arrancar** un nodo con esa configuración: `ros2 run m1_7_params_launch_py range_sensor --ros-args --params-file mis_params.yaml`. Observa que la clave del volcado es el nombre exacto del nodo (`/range_sensor` o `/robot1/range_sensor`): para reutilizarlo en otro namespace, cámbiala por `/**/range_sensor`.

## Ejercicio 2

**Launch con YAML.** Paquete de solución: [`soluciones/m1_7_ej2_launch_yaml`](../../../ros2_ws/src/soluciones/m1_7_ej2_launch_yaml/).

```text
m1_7_ej2_launch_yaml/
├── package.xml        ← exec_depend: launch, launch_ros, turtlesim, m1_7_params_launch_py/_cpp
├── setup.py           ← packages=[]: no hay código Python, solo launch y YAML
├── config/
│   ├── turtle_and_sensor.yaml
│   └── two_turtles.yaml
└── launch/
    ├── turtle_and_sensor.launch.py
    └── two_turtles.launch.py
```

[`config/turtle_and_sensor.yaml`](../../../ros2_ws/src/soluciones/m1_7_ej2_launch_yaml/config/turtle_and_sensor.yaml): un único archivo para dos nodos distintos.

```yaml
/**/sim:
  ros__parameters:
    background_r: 20
    background_g: 90
    background_b: 60

/**/range_sensor:
  ros__parameters:
    rate_hz: 2.0
    frame_id: sonar_link
    min_distance: 0.5
    max_distance: 3.0
    noise_stddev: 0.0
```

[`launch/turtle_and_sensor.launch.py`](../../../ros2_ws/src/soluciones/m1_7_ej2_launch_yaml/launch/turtle_and_sensor.launch.py) (fragmento):

```python
language = LaunchConfiguration('language')
declare_language = DeclareLaunchArgument(
    'language', default_value='py', choices=['py', 'cpp'],
    description='Versión del range_sensor: py o cpp')
params_file = PathJoinSubstitution(
    [FindPackageShare('m1_7_ej2_launch_yaml'), 'config', 'turtle_and_sensor.yaml'])

turtlesim = Node(package='turtlesim', executable='turtlesim_node', name='sim',
                 parameters=[params_file], output='screen')
# Una lista de sustituciones se concatena: 'm1_7_params_launch_' + 'py'
sensor = Node(package=['m1_7_params_launch_', language], executable='range_sensor',
              name='range_sensor', parameters=[params_file], output='screen')
```

Claves de la solución:

- `name='sim'` en el launch y `/**/sim:` en el YAML deben coincidir. El nombre por defecto del nodo de turtlesim es `turtlesim`.
- El mismo bloque `range_sensor` sirve para las dos versiones porque **declaran los mismos parámetros**: la paridad entre Python y C++ tiene esta ventaja práctica.
- `choices` hace que `ros2 launch` rechace un valor no válido al arrancar, con un mensaje claro, en vez de fallar más tarde buscando un paquete que no existe.

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-up-to m1_7_ej2_launch_yaml
source install/setup.bash
ros2 launch m1_7_ej2_launch_yaml turtle_and_sensor.launch.py
ros2 launch m1_7_ej2_launch_yaml turtle_and_sensor.launch.py language:=cpp
ros2 param get /sim background_g        # Integer value is: 90
```

Salida real (`language:=py`):

```text
[INFO] [turtlesim_node-1]: process started with pid [149605]
[INFO] [range_sensor-2]: process started with pid [149606]
[turtlesim_node-1] [INFO] [1797711189.101039138] [sim]: Starting turtlesim with node name /sim
[turtlesim_node-1] [INFO] [1797711189.103928706] [sim]: Spawning turtle [turtle1] at x=[5,544445], y=[5,544445], theta=[0,000000]
[range_sensor-2] [INFO] [1797711189.354598226] [range_sensor]: range_sensor publicando en /range a 2.0 Hz (frame sonar_link)
```

(La coma decimal en `x=[5,544445]` la pone turtlesim según la configuración regional del sistema; no es un error.)

Con un valor no permitido:

```text
$ ros2 launch m1_7_ej2_launch_yaml turtle_and_sensor.launch.py language:=java
[ERROR] [launch.actions.declare_launch_argument]: Argument "language" provided value "java" is not valid. Valid options are: ['py', 'cpp']
[ERROR] [launch]: Caught exception in launch (see debug for traceback): Argument "language" provided value "java" is not valid. Valid options are: ['py', 'cpp']
```

![turtlesim con el fondo verde del YAML](../assets/1_7_ej2_turtlesim_yaml.png)

## Ejercicio 3

**Dos tortugas con namespaces.** Mismo paquete, [`launch/two_turtles.launch.py`](../../../ros2_ws/src/soluciones/m1_7_ej2_launch_yaml/launch/two_turtles.launch.py) y [`config/two_turtles.yaml`](../../../ros2_ws/src/soluciones/m1_7_ej2_launch_yaml/config/two_turtles.yaml).

```mermaid
flowchart LR
    S1["/turtlesim1/sim"] -->|publica| P(["/turtlesim1/turtle1/pose"])
    P -->|"input/pose (remapeado)"| M[mimic]
    M -->|"output/cmd_vel (remapeado)"| V(["/turtlesim2/turtle1/cmd_vel"])
    V --> S2["/turtlesim2/sim"]
    K["turtle_teleop_key<br/>__ns:=/turtlesim1"] -->|publica| C(["/turtlesim1/turtle1/cmd_vel"])
    C --> S1
    class S1,S2,M,K rosnode
    class P,V,C topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

YAML con un color **distinto por namespace** (aquí no se usa el comodín):

```yaml
/turtlesim1/sim:
  ros__parameters:
    background_r: 40
    background_g: 40
    background_b: 140

/turtlesim2/sim:
  ros__parameters:
    background_r: 140
    background_g: 40
    background_b: 40
```

Launch (fragmento):

```python
sims = [
    Node(package='turtlesim', executable='turtlesim_node', namespace=ns, name='sim',
         parameters=[params_file], output='screen')
    for ns in ('turtlesim1', 'turtlesim2')
]
mimic = Node(
    package='turtlesim', executable='mimic', name='mimic',
    remappings=[
        ('/input/pose', '/turtlesim1/turtle1/pose'),
        ('/output/cmd_vel', '/turtlesim2/turtle1/cmd_vel'),
    ],
    output='screen',
)
return LaunchDescription(sims + [mimic])
```

Un launch es Python: una *list comprehension* crea los dos simuladores sin repetir código.

```bash
ros2 launch m1_7_ej2_launch_yaml two_turtles.launch.py
# En otra terminal:
ros2 run turtlesim turtle_teleop_key --ros-args -r __ns:=/turtlesim1
```

Comprobación real (en vez del teclado, publicando una velocidad durante 1,5 s con `ros2 topic pub -r 10 -t 15 /turtlesim1/turtle1/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 2.0}, angular: {z: 1.6}}"`):

```text
$ ros2 node info /mimic
/mimic
  Subscribers:
    /turtlesim1/turtle1/pose: turtlesim_msgs/msg/Pose
  Publishers:
    ...
    /turtlesim2/turtle1/cmd_vel: geometry_msgs/msg/Twist
$ ros2 param get /turtlesim2/sim background_r
Integer value is: 140
$ ros2 topic echo --once /turtlesim1/turtle1/pose
x: 4.712486267089844
y: 7.74137020111084
theta: -2.443185329437256
linear_velocity: 0.0
angular_velocity: 0.0
---
$ ros2 topic echo --once /turtlesim2/turtle1/pose
x: 4.712486267089844
y: 7.74137020111084
theta: -2.443185329437256
linear_velocity: 0.0
angular_velocity: 0.0
---
```

Las dos tortugas acaban exactamente en la misma pose: la segunda imita a la primera.

Notas:

- El nombre por defecto del nodo `mimic` es `turtle_mimic`; en el launch lo renombramos con `name='mimic'`.
- El remapeo funciona igual escrito con `/` inicial (`'/input/pose'`) que sin ella (`'input/pose'`), porque el nodo está en el namespace raíz. Lo importante es el **orden de la tupla**: `(original, nuevo)`.
- **Ideas para ampliar el reto:** un argumento `leader:=1|2` que invierta los remapeos; una tercera tortuga que imite a la segunda (una cadena); o un `IncludeLaunchDescription` que reutilice `turtle_and_sensor.launch.py` dentro de un `GroupAction` con `PushROSNamespace`.

![Dos turtlesim, la segunda imitando a la primera](../assets/1_7_two_turtles_mimic.png)

## Para saber más

- [Referencias del módulo «1.7 Parámetros y launch»](../1_7_parametros_launch.md#8-para-saber-más)
- [Parámetros (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html)
- [Trabajar con parámetros: callbacks pre-set, on-set y post-set](https://docs.ros.org/en/rolling/ROS-Framework/parameters/Working-with-parameters.html)

[⬅ Volver al módulo 1.7](../1_7_parametros_launch.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)
