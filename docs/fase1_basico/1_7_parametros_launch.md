# 1.7 Parámetros y launch

[⬅ Anterior](1_6_acciones.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_8_herramientas.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Parámetros](#21-parámetros)
  - [2.2 Archivos de parámetros (YAML)](#22-archivos-de-parámetros-yaml)
  - [2.3 Namespaces y remapeo](#23-namespaces-y-remapeo)
  - [2.4 Launch files en Python](#24-launch-files-en-python)
  - [2.5 Cuándo usar cada cosa](#25-cuándo-usar-cada-cosa)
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

- Declarar parámetros con descriptores (descripción, rango, solo lectura), leerlos y cambiarlos en caliente con `ros2 param`.
- Validar y aplicar cambios de parámetros con los callbacks *on-set* y *post-set*, sin mezclar ambas responsabilidades.
- Escribir archivos de parámetros YAML válidos para nodos con y sin namespace.
- Escribir un launch file en Python con argumentos, condiciones, namespaces, remapeos y parámetros desde YAML.
- Predecir el nombre final de un topic a partir de su nombre relativo, el namespace y los remapeos.

## 1. El problema

Tu robot ya tiene un sensor de distancia y un nodo que avisa de obstáculos. Mañana tendrá dos sensores (delante y detrás) y, el mes que viene, habrá dos robots iguales en el mismo laboratorio. Cada nodo necesita su configuración (frecuencia, frame, umbral…). Escribir esos valores en el código obliga a recompilar para cada cambio. Arrancarlos a mano exige abrir 10 terminales y teclear sin errores líneas de `ros2 run` kilométricas. Y si los dos robots publican en `/range`, sus datos se mezclan.

```mermaid
flowchart LR
    subgraph manual [Arranque manual]
        T1["Terminal 1:<br/>ros2 run ... range_sensor --ros-args -p rate_hz:=5.0 -p frame_id:=... -r range:=..."]
        T2["Terminal 2:<br/>ros2 run ... obstacle_warner --ros-args -p threshold:=0.5 -r ..."]
        T3["Terminal 3..10:<br/>lo mismo para el robot 2, el sensor trasero..."]
    end
    T1 --> E1[Un error tipográfico =<br/>nodo mal configurado]
    T2 --> E2[Valores fijos en el código =<br/>recompilar para cada ajuste]
    T3 --> E3["Dos robots publicando en /range:<br/>datos mezclados"]
    class T1,T2,T3 tool
    class E1,E2,E3 bad
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 separa **qué hace** un nodo (el código) de **cómo se configura** y **dónde se conecta**. Para ello ofrece tres herramientas:

- **Parámetros**: valores de configuración que el nodo declara y que se pueden fijar al arrancar o cambiar en marcha.
- **Namespaces y remapeo**: reglas que cambian los nombres de nodos y topics sin tocar el código.
- **Launch files**: scripts en Python que describen todo un sistema (qué nodos, con qué parámetros, en qué namespace) y lo arrancan con un único comando.

```mermaid
graph TD
    L["sensors.launch.py<br/>ros2 launch m1_7_params_launch_py sensors.launch.py"] --> A1[(argumento robot = robot1)]
    L --> A2[(argumento use_warner = true)]
    L --> G["GroupAction<br/>PushROSNamespace(robot)"]
    Y[(config/params.yaml)] --> N1
    Y --> N2
    G --> N1["Node range_sensor<br/>remap range → front_range"]
    G --> N2["Node obstacle_warner<br/>IfCondition(use_warner)"]
    N1 -->|publica| T(["/robot1/front_range"])
    T -->|suscrito| N2
    class L tool
    class A1,A2,Y param
    class G tool
    class N1,N2 rosnode
    class T topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

### 2.1 Parámetros

Un [parámetro](https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html) pertenece a un nodo concreto y tiene nombre, tipo y valor (`bool`, `int`, `double`, `string`, `bytes` o listas de esos tipos). Ideas clave:

- **Se declaran.** El nodo solo acepta los parámetros que declara, con un valor por defecto. Al declararlos se puede añadir un **descriptor**: descripción, rango permitido (`FloatingPointRange` o `IntegerRange`) o `read_only` (solo se puede fijar al arrancar). `ros2 param describe` muestra esa información.
- **El tipo es fijo.** Si `rate_hz` se declaró como `double`, intentar ponerle una cadena falla.
- **Se pueden cambiar en caliente.** Cada nodo ofrece servicios (`~/set_parameters`, `~/get_parameters`, `~/list_parameters`…) que usan `ros2 param`, rqt y otros nodos. Cada cambio se anuncia en el topic `/parameter_events`.
- **Hay tres tipos de callbacks** para reaccionar a los cambios ([documentación](https://docs.ros.org/en/rolling/ROS-Framework/parameters/Working-with-parameters.html)):

| Callback | Se registra con | Para qué |
|---|---|---|
| *pre-set* | `add_pre_set_parameters_callback` | Modificar la lista de cambios antes de validarla (p. ej., cambiar B cuando cambia A) |
| *on-set* | `add_on_set_parameters_callback` | **Validar**: aceptar o rechazar, devolviendo `SetParametersResult`. **Sin efectos secundarios** |
| *post-set* | `add_post_set_parameters_callback` | **Aplicar** los cambios ya aceptados (p. ej., recrear un timer) |

¿Por qué separar la validación de la aplicación? Un nodo puede tener varios callbacks *on-set* encadenados. Si uno de ellos modificara el estado del nodo y otro rechazara después el cambio, el nodo quedaría desincronizado con el valor real del parámetro. La documentación oficial lo advierte expresamente.

```mermaid
sequenceDiagram
    actor U as Usuario
    participant C as ros2 param set
    participant N as range_sensor
    participant E as /parameter_events
    U->>C: ros2 param set /robot1/range_sensor rate_hz 10.0
    C->>N: servicio ~/set_parameters
    N->>N: ¿tipo correcto? ¿dentro del rango del descriptor? ¿no es read_only?
    N->>N: callback on-set validate_parameters()
    alt cambio aceptado
        N->>N: guarda el nuevo valor
        N->>N: callback post-set apply_parameters(): recrea el timer a 10 Hz
        N-->>E: evento "rate_hz cambiado"
        N-->>C: successful = true
        C-->>U: Set parameter successful
    else cambio rechazado
        N-->>C: successful = false, reason
        C-->>U: Setting parameter failed: ...
    end
```

### 2.2 Archivos de parámetros (YAML)

Para no pasar los parámetros uno a uno, se agrupan en un archivo YAML con esta estructura:

```yaml
/**/range_sensor:            # nombre del nodo; /** = en cualquier namespace
  ros__parameters:           # palabra clave obligatoria (dos guiones bajos)
    rate_hz: 5.0
    frame_id: front_range_link
```

La clave de primer nivel es el **nombre completo del nodo**. Admite comodines: `/**` (cualquier namespace) y `*` (un segmento). Con `/**:` a secas, los parámetros se aplican a todos los nodos. Si escribes `/robot1/range_sensor:`, solo los recibe ese nodo exacto: es lo que se usa para dar valores distintos a cada robot (lo verás en el [ejercicio 3](#6-ejercicios)).

El archivo se carga con `ros2 run ... --ros-args --params-file archivo.yaml`, con `parameters=[archivo]` en un launch o con `ros2 param load` sobre un nodo que ya está en marcha.

### 2.3 Namespaces y remapeo

Cuando un nodo crea un publicador con un nombre **relativo** (`range`, sin `/` inicial), ROS 2 lo resuelve así ([artículo de diseño sobre nombres](https://design.ros2.org/articles/topic_and_service_names.html)):

```mermaid
flowchart LR
    A["Nombre en el código:<br/>range"] --> B["1. Remapeo<br/>range → front_range"]
    B --> C["2. Namespace del nodo<br/>/robot1"]
    C --> D(["/robot1/front_range"])
    X["Nombre absoluto en el código:<br/>/range"] --> Y(["/range<br/>el namespace se ignora"])
    class A,B,C,X param
    class D topic
    class Y bad
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

- **Namespace** (`-r __ns:=/robot1` o `namespace=`/`PushROSNamespace` en un launch): antepone un prefijo al nombre del nodo y a sus nombres relativos. Así, dos robots con el mismo código no chocan.
- **Remapeo** (`-r range:=front_range` o `remappings=[('range', 'front_range')]`): sustituye un nombre por otro. Sirve para conectar nodos escritos por personas distintas que no usaron los mismos nombres.
- **Nombre privado** (`~/algo`): se resuelve como `/<namespace>/<nodo>/algo`. Lo usan, por ejemplo, los servicios de parámetros.

**Por eso los nodos del curso usan nombres relativos**: es lo que permite reutilizarlos.

### 2.4 Launch files en Python

Un [launch file](https://docs.ros.org/en/rolling/Developer-Tools/About-Launch.html) es un archivo `*.launch.py` con una función `generate_launch_description()` que devuelve una `LaunchDescription`: la lista de acciones que ejecutará `ros2 launch`. Las piezas más usadas son:

| Pieza | Módulo | Para qué |
|---|---|---|
| `Node` | `launch_ros.actions` | Arrancar un ejecutable con `name`, `namespace`, `parameters`, `remappings`, `arguments`, `output` |
| `DeclareLaunchArgument` | `launch.actions` | Declarar un argumento (`robot:=robot2`), con valor por defecto, descripción y `choices` |
| `LaunchConfiguration` | `launch.substitutions` | Leer el valor de un argumento **cuando se ejecuta** el launch |
| `PathJoinSubstitution` + `FindPackageShare` | `launch.substitutions`, `launch_ros.substitutions` | Construir rutas a `install/<pkg>/share/<pkg>/...` sin escribirlas a mano |
| `GroupAction` + `PushROSNamespace` | `launch.actions`, `launch_ros.actions` | Aplicar un namespace a un grupo de acciones |
| `IfCondition` / `UnlessCondition` | `launch.conditions` | Ejecutar una acción solo si un argumento es `true`/`false` |
| `IncludeLaunchDescription` | `launch.actions` | Reutilizar otro launch file pasándole argumentos |

> **Sustituciones.** `LaunchConfiguration('robot')` no es la cadena `'robot1'`: es una *promesa* que se evalúa al ejecutar el launch. Por eso no se puede usar con `if` de Python. Para lógica condicional se usan `IfCondition`, `PythonExpression` o listas de sustituciones (`['m1_7_params_launch_', language]` se concatena al evaluarse). Más detalles en [Using Substitutions](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-Substitutions.html).

Los launch files también se pueden escribir en XML y YAML ([formatos](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Launch-file-different-formats.html)). El curso usa Python porque es el formato más flexible y el más común en los paquetes de la comunidad.

### 2.5 Cuándo usar cada cosa

| Necesidad | Usa | No uses |
|---|---|---|
| Un valor que cambia entre robots o experimentos (frecuencia, umbral, frame) | Parámetro | Una constante en el código |
| Una propiedad física fija del hardware (rango máximo del sensor) | Constante en el código | Un parámetro que nadie debería tocar |
| Un dato que cambia continuamente (la distancia medida) | Topic | Un parámetro (no están pensados para datos de alta frecuencia) |
| Varios robots con el mismo software | Namespaces | Copiar el código con nombres distintos |
| Conectar nodos con nombres distintos | Remapeo | Modificar el código de un paquete de terceros |
| Arrancar más de 2 nodos o repetir un experimento | Launch file | Terminales manuales |

## 3. Ejemplo guiado

Dos nodos (`range_sensor` y `obstacle_warner`), configurables por completo con parámetros, y un launch file que los arranca en el namespace de un robot. El código completo está en [`m1_7_params_launch_py`](../../ros2_ws/src/m1_7_params_launch_py/) y [`m1_7_params_launch_cpp`](../../ros2_ws/src/m1_7_params_launch_cpp/).

| Nodo | Parámetros | Publica | Se suscribe |
|---|---|---|---|
| `range_sensor` | `rate_hz` (0-50 Hz), `frame_id` (solo lectura), `min_distance`, `max_distance`, `noise_stddev` (0-0.5) | `range` (`sensor_msgs/msg/Range`) | — |
| `obstacle_warner` | `threshold` (0-10 m) | — | `range` |

### 3.1 Python

```text
m1_7_params_launch_py/
├── package.xml                     ← depend: rclpy, rcl_interfaces, sensor_msgs; exec_depend: launch, launch_ros
├── setup.py                        ← instala launch/ y config/ en share/ (data_files)
├── setup.cfg
├── config/
│   └── params.yaml                 ← parámetros de los dos nodos (con comodín /**)
├── launch/
│   └── sensors.launch.py           ← argumentos robot y use_warner, namespace, remapeo
├── m1_7_params_launch_py/
│   ├── range_sensor.py
│   └── obstacle_warner.py
├── resource/m1_7_params_launch_py
└── test/
```

**Declarar parámetros con descriptor** ([`range_sensor.py`](../../ros2_ws/src/m1_7_params_launch_py/m1_7_params_launch_py/range_sensor.py)):

```python
self.declare_parameter(
    'rate_hz', 5.0,
    ParameterDescriptor(
        description='Frecuencia de publicación [Hz]',
        floating_point_range=[FloatingPointRange(
            from_value=0.0, to_value=50.0, step=0.0)]))
self.declare_parameter(
    'frame_id', 'range_link',
    ParameterDescriptor(description='Frame del sensor (solo lectura)', read_only=True))
...
self.rate_hz_: float = self.get_parameter('rate_hz').value
```

El rango [0, 50] lo comprueba ROS 2 **antes** de llamar a nuestros callbacks. El valor 0 sí está dentro del rango, pero no tiene sentido como frecuencia: lo rechaza nuestro callback *on-set*.

**Validar y aplicar por separado:**

```python
self.add_on_set_parameters_callback(self.validate_parameters)
self.add_post_set_parameters_callback(self.apply_parameters)

def validate_parameters(self, params: list[Parameter]) -> SetParametersResult:
    """Valida los cambios propuestos (callback on_set, sin efectos secundarios)."""
    new_min = self.min_distance_
    new_max = self.max_distance_
    for param in params:
        if param.name == 'rate_hz' and param.value <= 0.0:
            return SetParametersResult(successful=False, reason='rate_hz debe ser mayor que 0')
        ...
    if new_min >= new_max:
        return SetParametersResult(
            successful=False, reason='min_distance debe ser menor que max_distance')
    return SetParametersResult(successful=True)

def apply_parameters(self, params: list[Parameter]) -> None:
    """Aplica los cambios ya aceptados (callback post_set)."""
    for param in params:
        if param.name == 'rate_hz':
            self.rate_hz_ = param.value
            self.destroy_timer(self.timer_)                     # el periodo de un timer no se cambia:
            self.timer_ = self.create_timer(1.0 / self.rate_hz_, self.publish_range)  # se sustituye
        ...
```

En `obstacle_warner.py` se usa la alternativa más sencilla: leer el parámetro **cada vez que se necesita** (`self.get_parameter('threshold').value`). Es una lectura local, barata, y los cambios tienen efecto inmediato sin callbacks. Conviene cuando el valor se consulta en el momento de usarlo y cambiarlo no exige rehacer nada.

**El archivo de parámetros** ([`config/params.yaml`](../../ros2_ws/src/m1_7_params_launch_py/config/params.yaml)):

```yaml
/**/range_sensor:
  ros__parameters:
    rate_hz: 5.0
    frame_id: front_range_link
    min_distance: 0.3
    max_distance: 1.5
    noise_stddev: 0.02

/**/obstacle_warner:
  ros__parameters:
    threshold: 0.5
```

**El launch file** ([`launch/sensors.launch.py`](../../ros2_ws/src/m1_7_params_launch_py/launch/sensors.launch.py)):

```python
def generate_launch_description() -> LaunchDescription:
    robot = LaunchConfiguration('robot')
    use_warner = LaunchConfiguration('use_warner')
    declare_robot = DeclareLaunchArgument('robot', default_value='robot1', description='...')
    declare_use_warner = DeclareLaunchArgument('use_warner', default_value='true', description='...')

    params_file = PathJoinSubstitution(
        [FindPackageShare('m1_7_params_launch_py'), 'config', 'params.yaml'])
    remappings = [('range', 'front_range')]

    sensors = GroupAction([
        PushROSNamespace(robot),
        Node(package='m1_7_params_launch_py', executable='range_sensor', name='range_sensor',
             parameters=[params_file], remappings=remappings, output='screen'),
        Node(package='m1_7_params_launch_py', executable='obstacle_warner', name='obstacle_warner',
             parameters=[params_file], remappings=remappings, output='screen',
             condition=IfCondition(use_warner)),
    ])
    return LaunchDescription([declare_robot, declare_use_warner, sensors])
```

**Instalar launch y config.** Un `ament_python` solo instala lo que se indica en `data_files` de [`setup.py`](../../ros2_ws/src/m1_7_params_launch_py/setup.py):

```python
(os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
(os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
```

y el [`package.xml`](../../ros2_ws/src/m1_7_params_launch_py/package.xml) declara `<depend>rcl_interfaces</depend>` (para los descriptores) y `<exec_depend>launch</exec_depend>` y `<exec_depend>launch_ros</exec_depend>`, que el launch necesita solo al ejecutarse.

**Compilar y ejecutar:**

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-select m1_7_params_launch_py
source install/setup.bash

# Un nodo suelto, con parámetros en la línea de comandos
ros2 run m1_7_params_launch_py range_sensor --ros-args -p rate_hz:=2.0 -p frame_id:=sonar

# El sistema completo con el launch
ros2 launch m1_7_params_launch_py sensors.launch.py
ros2 launch m1_7_params_launch_py sensors.launch.py robot:=robot2 use_warner:=false
ros2 launch m1_7_params_launch_py sensors.launch.py --show-args
```

Salida esperada de `ros2 run` con parámetros:

```text
[INFO] [1797710859.382046630] [range_sensor]: range_sensor publicando en /range a 2.0 Hz (frame sonar)
```

Salida esperada de `ros2 launch` (el logger ya muestra el namespace: `robot1.range_sensor`):

```text
[INFO] [launch]: Default logging verbosity is set to INFO
[INFO] [range_sensor-1]: process started with pid [103952]
[INFO] [obstacle_warner-2]: process started with pid [103953]
[range_sensor-1] [INFO] [1797710243.591885140] [robot1.range_sensor]: range_sensor publicando en /robot1/front_range a 5.0 Hz (frame front_range_link)
[obstacle_warner-2] [INFO] [1797710243.615400477] [robot1.obstacle_warner]: obstacle_warner escuchando /robot1/front_range, umbral 0.50 m
[obstacle_warner-2] [WARN] [1797710249.791005152] [robot1.obstacle_warner]: ¡Obstáculo a 0.47 m! (umbral 0.50 m)
[obstacle_warner-2] [WARN] [1797710250.989066556] [robot1.obstacle_warner]: ¡Obstáculo a 0.30 m! (umbral 0.50 m)
```

Fíjate en que el frame es `front_range_link` (del YAML) y no `range_link` (el valor por defecto del código), y en que el topic es `/robot1/front_range`: namespace + remapeo.

`--show-args` lista los argumentos del launch:

```text
Arguments (pass arguments as '<name>:=<value>'):

    'robot':
        Namespace del robot (todos los nodos y topics cuelgan de él)
        (default: 'robot1')

    'use_warner':
        Si es true, arranca también obstacle_warner
        (default: 'true')
```

### 3.2 C++

```text
m1_7_params_launch_cpp/
├── package.xml            ← depend: rclcpp, rcl_interfaces, sensor_msgs; exec_depend: launch, launch_ros
├── CMakeLists.txt         ← dos ejecutables + install(DIRECTORY launch config ...)
├── config/params.yaml     ← idéntico al de Python
├── launch/sensors.launch.py  ← idéntico, salvo package='m1_7_params_launch_cpp'
└── src/
    ├── range_sensor.cpp
    └── obstacle_warner.cpp
```

**Declarar con descriptor** ([`range_sensor.cpp`](../../ros2_ws/src/m1_7_params_launch_cpp/src/range_sensor.cpp)). `declare_parameter` devuelve directamente el valor efectivo:

```cpp
rate_hz_ = this->declare_parameter(
  "rate_hz", 5.0, make_range_descriptor("Frecuencia de publicación [Hz]", 0.0, 50.0));

rcl_interfaces::msg::ParameterDescriptor frame_desc;
frame_desc.description = "Frame del sensor (solo lectura)";
frame_desc.read_only = true;
frame_id_ = this->declare_parameter("frame_id", std::string("range_link"), frame_desc);
```

**Callbacks: en C++ hay que guardar los handles.**

```cpp
on_set_handle_ = this->add_on_set_parameters_callback(
  [this](const std::vector<rclcpp::Parameter> & params) {
    return this->validate_parameters(params);
  });
post_set_handle_ = this->add_post_set_parameters_callback(
  [this](const std::vector<rclcpp::Parameter> & params) {
    this->apply_parameters(params);
  });
...
rclcpp::node_interfaces::OnSetParametersCallbackHandle::SharedPtr on_set_handle_;
rclcpp::node_interfaces::PostSetParametersCallbackHandle::SharedPtr post_set_handle_;
```

`add_on_set_parameters_callback` devuelve un `shared_ptr` al handle. Si no lo guardas como miembro, se destruye al salir del constructor y el callback se da de baja sin avisar. En rclpy, en cambio, el nodo guarda los callbacks y esas funciones no devuelven nada.

**Recrear el timer.** Se usa `create_timer`, que funciona con el reloj del nodo igual que en rclpy, y se le pasa un periodo de tipo `std::chrono::duration<double>`:

```cpp
void restart_timer()
{
  const auto period = std::chrono::duration<double>(1.0 / rate_hz_);
  timer_ = this->create_timer(period, [this]() {this->publish_range();});
}
```

Al reasignar `timer_`, el timer anterior pierde a su único dueño, se destruye y deja de disparar.

**Firma del callback de suscripción** ([`obstacle_warner.cpp`](../../ros2_ws/src/m1_7_params_launch_cpp/src/obstacle_warner.cpp)):

```cpp
subscription_ = this->create_subscription<sensor_msgs::msg::Range>(
  "range", 10,
  [this](const sensor_msgs::msg::Range & msg) {this->range_callback(msg);});
```

> **Nota de API (Rolling).** La firma `void(std::shared_ptr<MessageT>)` (puntero compartido a un mensaje **no constante**), muy habitual en tutoriales antiguos, está **marcada como obsoleta** en `rclcpp`. Usa `const MessageT &` o `std::shared_ptr<const MessageT>` (`MessageT::ConstSharedPtr`).

**Instalar launch y config** en [`CMakeLists.txt`](../../ros2_ws/src/m1_7_params_launch_cpp/CMakeLists.txt):

```cmake
install(DIRECTORY launch config
  DESTINATION share/${PROJECT_NAME})
```

**Compilar y ejecutar:**

```bash
cd curso_ros2/ros2_ws
colcon build --symlink-install --packages-select m1_7_params_launch_cpp
source install/setup.bash
ros2 run m1_7_params_launch_cpp range_sensor --ros-args -r __ns:=/robot3 \
  --params-file install/m1_7_params_launch_cpp/share/m1_7_params_launch_cpp/config/params.yaml
ros2 launch m1_7_params_launch_cpp sensors.launch.py robot:=robot2
```

Salida esperada del `ros2 run` con `--params-file` y namespace:

```text
[INFO] [1797710859.100904711] [robot3.range_sensor]: range_sensor publicando en /robot3/range a 5.0 Hz (frame front_range_link)
```

Salida esperada del launch con `robot:=robot2`:

```text
[range_sensor-1] [INFO] [1797710375.391173636] [robot2.range_sensor]: range_sensor publicando en /robot2/front_range a 5.0 Hz (frame front_range_link)
[obstacle_warner-2] [INFO] [1797710375.398698479] [robot2.obstacle_warner]: obstacle_warner escuchando /robot2/front_range, umbral 0.50 m
[obstacle_warner-2] [WARN] [1797710381.791875082] [robot2.obstacle_warner]: ¡Obstáculo a 0.47 m! (umbral 0.50 m)
[range_sensor-1] [INFO] [1797710382.238658438] [robot2.range_sensor]: rate_hz cambiado: 5.0 -> 10.0 Hz
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`rclpy`) | C++ (`rclcpp`) |
|---|---|---|
| Declarar | `declare_parameter(nombre, defecto, descriptor)` devuelve un objeto `Parameter` | `declare_parameter(nombre, defecto, descriptor)` devuelve el **valor** |
| Leer | `get_parameter('x').value` | `get_parameter("x").as_double()` (método tipado) |
| Callback on-set | `add_on_set_parameters_callback(f)`, no devuelve nada | Devuelve un handle que **hay que guardar** |
| Callback post-set | `add_post_set_parameters_callback(f)` | Ídem, con handle |
| Cambiar el periodo del timer | `destroy_timer` + `create_timer` | Reasignar el `SharedPtr` del timer |
| Aviso limitado en frecuencia | `logger.warning(msg, throttle_duration_sec=1.0)` | `RCLCPP_WARN_THROTTLE(logger, *clock, 1000, ...)` |
| Instalar launch/config | `data_files` en `setup.py` | `install(DIRECTORY ...)` en `CMakeLists.txt` |
| Mensajes de rechazo de la propia biblioteca | `Parameter rate_hz out of range ...` / `Trying to set a read-only parameter` | `Parameter {rate_hz} doesn't comply with floating point range.` / `parameter 'frame_id' cannot be set because it is read-only` |
| Launch file | Python en ambos casos: el lenguaje del nodo no influye | ← |

Los mensajes de rechazo de **nuestro** callback son idénticos en los dos lenguajes; los del rango y del modo de solo lectura los generan rclpy y rclcpp, y su texto difiere.

## 4. Inspección y depuración

Con `ros2 launch m1_7_params_launch_py sensors.launch.py` en marcha:

```bash
ros2 node list                                   # /robot1/obstacle_warner, /robot1/range_sensor
ros2 topic list                                  # /robot1/front_range, /parameter_events, /rosout
ros2 param list /robot1/range_sensor
ros2 param get /robot1/range_sensor rate_hz
ros2 param describe /robot1/range_sensor rate_hz
ros2 param set /robot1/range_sensor rate_hz 10.0
ros2 topic hz /robot1/front_range                # comprueba que ahora va a 10 Hz
ros2 param dump /robot1/range_sensor             # vuelca TODOS sus parámetros en formato YAML
```

Salida real de los intentos de cambio (los cuatro primeros, rechazados por motivos distintos):

```text
$ ros2 param set /robot1/range_sensor rate_hz 0.0
Setting parameter failed: rate_hz debe ser mayor que 0                       ← nuestro callback on-set
$ ros2 param set /robot1/range_sensor rate_hz 80.0
Setting parameter failed: Parameter rate_hz out of range Min: 0.0, Max: 50.0, value: 80.0   ← descriptor
$ ros2 param set /robot1/range_sensor frame_id otro
Setting parameter failed: Trying to set a read-only parameter: frame_id.    ← read_only
$ ros2 param set /robot1/range_sensor min_distance 3.0
Setting parameter failed: min_distance debe ser menor que max_distance      ← validación cruzada
$ ros2 param set /robot1/range_sensor rate_hz 10.0
Set parameter successful
$ ros2 topic hz /robot1/front_range
average rate: 10.001
```

`ros2 param list` muestra, además de los nuestros, `use_sim_time` (lo tienen todos los nodos; se verá con la simulación) y `start_type_description_service` (solo lectura, lo añade ROS 2 para publicar la descripción de los tipos).

**rqt.** `ros2 run rqt_graph rqt_graph` muestra los nodos dentro del namespace `/robot1`. `rqt` → *Plugins → Configuration → Parameter Reconfigure* permite cambiar parámetros con controles gráficos. Para los parámetros con rango, muestra un deslizador.

![rqt_graph con los nodos del launch en /robot1](assets/1_7_rqt_graph_launch.png)

![Parameter Reconfigure con range_sensor](assets/1_7_rqt_reconfigure.png)

**Depurar un launch.** `ros2 launch ... --print` muestra la descripción sin ejecutarla. `--show-args` lista los argumentos. Con `--debug` verás el detalle de cada acción. Los logs completos quedan en `~/.ros/log/<fecha>/`.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| Python: `ParameterNotDeclaredException: Invalid access to undeclared parameter(s): rate_hz`; C++: `rclcpp::exceptions::ParameterNotDeclaredException` | Se lee un parámetro sin declararlo | Llama a `declare_parameter` en el constructor, antes de usarlo |
| El nodo ignora el YAML (sigue con los valores por defecto) | La clave del YAML no coincide con el nombre completo del nodo (namespace incluido) o falta `ros__parameters` | Usa `/**/nombre_nodo:` o el nombre exacto con namespace; revisa los dos guiones bajos |
| `Setting parameter failed: ... read-only` | El parámetro se declaró con `read_only=True` | Fíjalo al arrancar (YAML, `-p` o launch) |
| `Setting parameter failed` con tu propio mensaje | Tu callback on-set lo rechazó | Es el comportamiento esperado; revisa el valor |
| Un cambio de parámetro se acepta pero no tiene efecto | Se copió el valor a un atributo y nadie lo actualiza | Usa un callback post-set o lee el parámetro cuando lo necesites |
| (C++) El callback de parámetros deja de llamarse | No se guardó el handle devuelto por `add_on_set_parameters_callback` | Guárdalo como miembro de la clase |
| `file 'sensors.launch.py' was not found in the share directory` | El launch no se instaló | `data_files` en `setup.py` o `install(DIRECTORY launch ...)` en CMake, y vuelve a compilar |
| El namespace no se aplica a un topic | El código usa un nombre absoluto (`/range`) | Usa nombres relativos (`range`) |
| El remapeo no hace nada | Los nombres de la tupla no coinciden con los del nodo, o están al revés | `(original, nuevo)`; comprueba con `ros2 node info` |
| `Argument "language" provided value "java" is not valid` | Valor fuera de `choices` | Usa uno de los valores listados |
| `if LaunchConfiguration('x') == 'true':` no funciona | Las sustituciones se evalúan al ejecutar, no al construir la descripción | Usa `IfCondition`, `PythonExpression` o `OpaqueFunction` |

## 6. Ejercicios

**Ejercicio 1: parámetros en caliente.** Con el launch del ejemplo en marcha, y usando solo la CLI: lista los parámetros de `/robot1/range_sensor`, consulta el rango permitido de `noise_stddev`, sube el ruido a 0.05, guarda todos los parámetros en `mis_params.yaml`, cambia en ese archivo `rate_hz` a 1.0 y vuelve a cargarlo en el nodo en marcha. ¿Qué parámetros no se pueden cargar? ¿Por qué?

<details><summary>Pista</summary>

`ros2 param` tiene los subcomandos `list`, `get`, `describe`, `set`, `dump` y `load`. `dump` escribe en la salida estándar: redirígela con `>`.

</details>

[Ver solución](soluciones/1_7_parametros_launch.md#ejercicio-1)

**Ejercicio 2: launch con YAML.** Crea un paquete `ament_python` con un launch que arranque `turtlesim_node` con un color de fondo leído de un YAML (parámetros `background_r`, `background_g` y `background_b`) y, a la vez, el `range_sensor` de este módulo con su propia configuración en el mismo YAML. Añade un argumento `language` que solo admita `py` o `cpp` y elija la versión del sensor.

<details><summary>Pista</summary>

La clave del YAML debe coincidir con el `name=` que le des al nodo de turtlesim. El argumento `package` de `Node` admite una lista de sustituciones que se concatenan. `DeclareLaunchArgument` tiene el parámetro `choices`.

</details>

[Ver solución](soluciones/1_7_parametros_launch.md#ejercicio-2)

**Ejercicio 3 (reto abierto): dos tortugas con namespaces.** Lanza dos simuladores de turtlesim en los namespaces `turtlesim1` y `turtlesim2`, cada uno con un color de fondo distinto, y el nodo `mimic` de turtlesim configurado para que la segunda tortuga imite a la primera. Mueve la primera con el teclado. Amplíalo a tu gusto: una tercera tortuga, un argumento para elegir quién imita a quién, o la reutilización del launch con `IncludeLaunchDescription`.

<details><summary>Pista</summary>

`mimic` se suscribe a `input/pose` y publica en `output/cmd_vel`: remapéalos. Para dar valores distintos a cada simulador, usa en el YAML claves con el namespace completo (`/turtlesim1/sim:`). `turtle_teleop_key` también acepta `--ros-args -r __ns:=/turtlesim1`.

</details>

[Ver solución](soluciones/1_7_parametros_launch.md#ejercicio-3)

## 7. Resumen

- Los **parámetros** configuran un nodo sin recompilar. Se declaran con valor por defecto y, opcionalmente, con un descriptor (descripción, rango, solo lectura).
- Validación y aplicación van por separado: callback **on-set** para aceptar o rechazar (sin efectos secundarios) y callback **post-set** para aplicar. En C++ hay que guardar sus handles.
- Los **YAML de parámetros** usan `nombre_nodo: ros__parameters:` y admiten comodines (`/**/nodo`).
- Un nombre **relativo** se transforma con el remapeo y el namespace (`range` → `/robot1/front_range`). Un nombre absoluto ignora el namespace.
- Un **launch file** en Python describe el sistema: `Node`, `DeclareLaunchArgument`, `LaunchConfiguration`, `GroupAction` + `PushROSNamespace`, `IfCondition`, `FindPackageShare`.
- Los launch y los YAML deben **instalarse** (`data_files` o `install(DIRECTORY ...)`) para que `ros2 launch` los encuentre.
- `ros2 param list/get/describe/set/dump/load` y `ros2 launch --show-args` son las herramientas básicas de inspección.

## 8. Para saber más

- [Parámetros (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html)
- [Trabajar con parámetros: callbacks pre-set, on-set y post-set](https://docs.ros.org/en/rolling/ROS-Framework/parameters/Working-with-parameters.html)
- [Entender los parámetros (tutorial de CLI)](https://docs.ros.org/en/rolling/ROS-Framework/parameters/Working-with-parameters/Understanding-ROS2-Parameters/Understanding-ROS2-Parameters.html)
- [Usar ros2 param](https://docs.ros.org/en/rolling/ROS-Framework/parameters/Working-with-parameters/Using-ros2-param.html)
- [Parámetros en una clase (Python)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Using-Parameters-In-A-Class-Python.html) · [(C++)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Using-Parameters-In-A-Class-CPP.html)
- [Launch (conceptos)](https://docs.ros.org/en/rolling/Developer-Tools/About-Launch.html) · [Índice de tutoriales de launch](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Launch-Main.html)
- [Crear un launch file](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Creating-Launch-Files.html)
- [Sustituciones en launch](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-Substitutions.html)
- [Launch para proyectos grandes](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Using-ROS2-Launch-For-Large-Projects.html)
- [Argumentos de nodo (`--ros-args`, remapeo, parámetros)](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Node-arguments.html)
- [Artículo de diseño: nombres de topics y servicios](https://design.ros2.org/articles/topic_and_service_names.html)
- [Artículo de diseño: parámetros en ROS 2](https://design.ros2.org/articles/ros_parameters.html)

[⬅ Anterior](1_6_acciones.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](1_8_herramientas.md)
