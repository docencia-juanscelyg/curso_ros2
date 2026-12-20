# 1.8 Herramientas: CLI, rqt, RViz y rosbag2

[⬅ Anterior](1_7_parametros_launch.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](proyecto_fase1.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 La CLI `ros2`](#21-la-cli-ros2)
  - [2.2 rqt](#22-rqt)
  - [2.3 RViz](#23-rviz)
  - [2.4 rosbag2](#24-rosbag2)
  - [2.5 Qué herramienta usar](#25-qué-herramienta-usar)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.0 Grabar, inspeccionar y reproducir el bag](#30-grabar-inspeccionar-y-reproducir-el-bag)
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

- Inspeccionar un sistema en marcha con la CLI `ros2`: nodos, topics, frecuencias, ancho de banda y QoS.
- Usar `rqt_graph`, `rqt_console` y `rqt_plot` para ver el grafo, los logs y la evolución de un valor numérico.
- Visualizar un mensaje de sensor en RViz eligiendo bien el *Fixed Frame*.
- Grabar, inspeccionar y reproducir un bag con `ros2 bag record/info/play`.
- Leer un bag desde un programa propio, en Python con `rosbag2_py` y en C++ con `rosbag2_cpp`, y calcular estadísticas sobre sus datos.

## 1. El problema

El sensor de distancia del módulo 1.7 funciona, pero el nodo de avisos a veces salta cuando no debería. ¿Qué valores está publicando de verdad? ¿A qué frecuencia? ¿Hay alguien suscrito? Añadir `print` por todo el código es lento y cambia lo que se quiere medir. Peor aún: el fallo ocurrió ayer, durante una prueba que no se puede repetir exactamente igual. Sin datos guardados, no hay forma de reproducirlo ni de comparar una versión del algoritmo con otra.

```mermaid
flowchart LR
    S[range_sensor] -->|"¿qué publica?"| T(["/range"])
    T -->|"¿le llega?"| W[obstacle_warner]
    W -.->|"¿por qué avisó?"| Q{{"Sin visibilidad"}}
    X["Prueba de ayer"] -.->|"no se puede repetir"| Q
    class S,W rosnode
    class T topic
    class Q,X bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 incluye una caja de herramientas que se conectan al grafo **como un nodo más**: se suscriben a topics, llaman a servicios y leen parámetros sin que tengas que tocar tu código. Además, `rosbag2` guarda los mensajes en disco para reproducirlos después tantas veces como quieras.

```mermaid
flowchart LR
    subgraph SIS["Tu sistema en marcha"]
        S[range_sensor] --> T(["/range"]) --> W[obstacle_warner]
    end
    CLI["CLI ros2<br/>texto, scripts"] -.-> SIS
    RQT["rqt<br/>grafo, logs, gráficas"] -.-> SIS
    RV["RViz<br/>datos en 3D"] -.-> SIS
    BAG["rosbag2<br/>grabar y reproducir"] -.-> SIS
    class S,W rosnode
    class T topic
    class CLI,RQT,RV,BAG tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

### 2.1 La CLI `ros2`

La [herramienta de línea de comandos `ros2`](https://docs.ros.org/en/rolling/Developer-Tools/Introspection-and-analysis/About-Command-Line-Tools.html) agrupa todo en subcomandos. `ros2 -h` los lista; en Rolling, con la instalación de escritorio, son estos:

| Comando | Para qué sirve | Módulo del curso |
|---|---|---|
| `ros2 run` / `ros2 launch` | Ejecutar un nodo / un launch file | 1.1, 1.7 |
| `ros2 pkg` | Listar paquetes, ver su ruta o sus ejecutables, crear paquetes | 1.1 |
| `ros2 node` | `list`, `info`: nodos y sus conexiones | 1.2 |
| `ros2 topic` | `list`, `echo`, `info`, `hz`, `bw`, `delay`, `pub`, `type`, `find` | 1.3 |
| `ros2 interface` | Ver la definición de mensajes, servicios y acciones | 1.4 |
| `ros2 service` | Listar y llamar servicios | 1.5 |
| `ros2 action` | Listar acciones y enviar objetivos | 1.6 |
| `ros2 param` | Leer, cambiar, volcar y cargar parámetros | 1.7 |
| `ros2 bag` | Grabar, reproducir e inspeccionar bags | 1.8 |
| `ros2 doctor` (`ros2 wtf`) | Diagnóstico de la instalación y de la red | 1.8 |
| `ros2 daemon` | Arrancar o parar el *daemon* que acelera el descubrimiento de la CLI | 1.8 |
| `ros2 multicast` | Probar si el multicast funciona entre dos equipos | 3.9 |
| `ros2 lifecycle` | Gestionar las transiciones de los nodos lifecycle | 2.6 |
| `ros2 component` | Cargar componentes en un contenedor | 2.7 |
| `ros2 log` | Ver y cambiar el nivel de log de un nodo en marcha, y seguir los logs (`watch`) | 1.8 |
| `ros2 control` | Gestionar controladores de `ros2_control` (lo añade ese paquete) | 3.6 |
| `ros2 plugin` | Listar plugins de pluginlib | 3.4 |
| `ros2 security` | Crear claves y permisos para SROS2 | 3.9 |

Los que más se usan para depurar son los de `topic`. `hz`, `bw` y `delay` miden la frecuencia, el ancho de banda y el retraso respecto al sello de tiempo de la cabecera. `echo --field` muestra solo un campo del mensaje.

> 💡 La CLI usa un proceso en segundo plano, el *daemon* de `ros2`, que recuerda el grafo para responder rápido. Si `ros2 node list` muestra nodos que ya no existen, o no muestra uno nuevo, reinícialo con `ros2 daemon stop` y repite el comando.

### 2.2 rqt

[rqt](https://docs.ros.org/en/rolling/Developer-Tools/Visualization/About-RQt.html) es un marco de interfaces gráficas hechas de *plugins*. Cada plugin se puede abrir dentro de la ventana `rqt` (menú *Plugins*) o por separado con su propio ejecutable:

| Plugin | Ejecutable | Qué muestra |
|---|---|---|
| Node Graph | `ros2 run rqt_graph rqt_graph` | El grafo de nodos y topics (módulo 1.2) |
| Console | `ros2 run rqt_console rqt_console` | Los mensajes de log de todos los nodos, con filtros por nivel y por nodo |
| Plot | `ros2 run rqt_plot rqt_plot /range/range` | La evolución temporal de **campos numéricos** de un topic |
| Dynamic Reconfigure | `ros2 run rqt_reconfigure rqt_reconfigure` | Formularios para cambiar parámetros en caliente (módulo 1.7) |

En `rqt_plot`, cada serie se escribe como **topic + ruta del campo**: `/range/range` es el campo `range` del topic `/range`, y `/turtle1/pose/x` el campo `x` de la pose de turtlesim.

### 2.3 RViz

[RViz](https://docs.ros.org/en/rolling/Developer-Tools/Visualization/RViz/RViz-User-Guide/RViz-User-Guide.html) dibuja en 3D los datos de los sensores, el modelo del robot y sus transformaciones. Cada tipo de dato se muestra con un *display*. Para `sensor_msgs/msg/Range` existe el display **Range**, que dibuja el cono de detección del sensor con la longitud medida.

RViz dibuja todo respecto a un ***Fixed Frame***. El mensaje del sensor dice en qué frame se midió (`header.frame_id`, aquí `range_link`). Si el *Fixed Frame* es otro, RViz necesita una transformación entre ambos (módulo 2.1). Mientras no tengamos TF, la solución es poner como *Fixed Frame* el propio `range_link`.

### 2.4 rosbag2

[rosbag2](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html) graba en un **bag** los mensajes de los topics que elijas, con su instante de recepción. Al reproducirlo, vuelve a publicarlos con el mismo ritmo, y el resto del sistema no distingue si los datos vienen del sensor o del bag. Así un experimento se convierte en un **dataset** que se puede repetir, compartir y analizar.

```mermaid
flowchart LR
    S[range_sensor] --> T1(["/range"])
    T1 --> REC["ros2 bag record"]
    REC --> B["range_bag/<br/>metadata.yaml + .mcap"]
    B --> PLAY["ros2 bag play"]
    PLAY --> T2(["/range"])
    T2 --> W[obstacle_warner]
    T2 --> V["rqt_plot, RViz"]
    B --> AN["bag_stats<br/>análisis offline"]
    class S,W rosnode
    class T1,T2 topic
    class REC,PLAY,V tool
    class B param
    class AN rosnode
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
```

Hay **tres formas de usar un bag**:

1. **Reproducirlo** (`ros2 bag play`) para alimentar a nodos, RViz o `rqt_plot` como si el robot estuviera funcionando.
2. **Inspeccionarlo** (`ros2 bag info`) para ver qué topics, cuántos mensajes y qué duración contiene.
3. **Leerlo desde un programa** (`rosbag2_py`, `rosbag2_cpp`) para analizar los datos sin publicar nada. Es lo que hace el ejemplo de este módulo.

Un bag es una **carpeta** con un `metadata.yaml`, que describe su contenido, y uno o varios archivos de datos. En Rolling, el formato de almacenamiento por defecto es **MCAP** (`.mcap`); también existe **sqlite3** (`.db3`), que se elige con `ros2 bag record -s sqlite3`. Los mensajes se guardan **serializados** (formato CDR), igual que viajan por la red: para usarlos hay que deserializarlos con su tipo.

```mermaid
graph TD
    D["range_bag/ (carpeta)"] --> M["metadata.yaml<br/>topics, tipos, nº de mensajes, duración"]
    D --> F["0_range_bag_...mcap<br/>mensajes serializados en CDR"]
    F --> E1["/range · t1 · bytes"]
    F --> E2["/range · t2 · bytes"]
    F --> E3["..."]
    class D,M,F param
    class E1,E2,E3 topic
    classDef param fill:#546e7a,stroke:#37474f,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

### 2.5 Qué herramienta usar

| Pregunta | Herramienta |
|---|---|
| ¿Qué nodos hay y cómo se conectan? | `ros2 node list/info`, `rqt_graph` |
| ¿Qué valor tiene ahora este mensaje? | `ros2 topic echo` (con `--field` o `--once`) |
| ¿Llega a la frecuencia esperada? ¿Pesa mucho? | `ros2 topic hz`, `ros2 topic bw` |
| ¿Por qué no se conectan un publicador y un suscriptor? | `ros2 topic info -v` (tipos y QoS) |
| ¿Cómo evoluciona un valor con el tiempo? | `rqt_plot` |
| ¿Qué avisos o errores dan los nodos? | `rqt_console`, `ros2 run ... --ros-args --log-level debug` |
| ¿Dónde están los datos en el espacio? | RViz |
| ¿Puedo repetir este experimento mañana? | `ros2 bag record` + `ros2 bag play` |
| ¿Quiero calcular métricas sobre los datos? | Un programa con `rosbag2_py` / `rosbag2_cpp` |
| ¿Funciona bien mi instalación o mi red? | `ros2 doctor --report` |

## 3. Ejemplo guiado

Vamos a grabar los datos del `range_sensor` del [módulo 1.7](1_7_parametros_launch.md), inspeccionar y reproducir el bag, y calcular sus estadísticas con un programa propio: `bag_stats`. El programa lee el topic `/range`, cuenta los mensajes y calcula la duración y los rangos mínimo, máximo y medio.

`bag_stats` **no es un nodo**: no llama a `rclpy.init`/`rclcpp::init` ni a `spin`, y no publica ni se suscribe a nada. Abre el archivo y lo lee de principio a fin. Por eso se ejecuta sin que haya ningún sistema en marcha y termina en cuanto acaba.

### 3.0 Grabar, inspeccionar y reproducir el bag

Compila los paquetes del módulo 1.7 (para el sensor) y los del 1.8:

```bash
cd curso_ros2/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-select m1_7_params_launch_py m1_8_tools_py m1_8_tools_cpp
source install/setup.bash
```

**Grabar.** En una terminal, arranca el sensor con sus valores por defecto (5 Hz, distancia que oscila entre 0,2 y 2,0 m con un periodo de 10 s):

```bash
ros2 run m1_7_params_launch_py range_sensor
```

En otra, graba unos 10 s y para con `Ctrl+C`:

```bash
ros2 bag record -o range_bag --topics /range
```

```text
[INFO] [...] [rosbag2_recorder]: Press SPACE for pausing/resuming
[INFO] [...] [rosbag2_recorder]: Event publisher thread: Started
[INFO] [...] [rosbag2_recorder]: Starting recording to 'range_bag'
[WARN] [...] [rosbag2_recorder]: No input serialization format specified, using default rmw serialization format: 'cdr'.
[INFO] [...] [rosbag2_recorder]: Subscribed to topic '/range'
[INFO] [...] [rosbag2_recorder]: Listening for topics...
[INFO] [...] [rosbag2_recorder]: Recording...
[INFO] [...] [rosbag2_recorder]: Topics discovery started.
[INFO] [...] [rosbag2_recorder]: All requested topics are subscribed. Stopping discovery...
[INFO] [...] [rosbag2_recorder]: Topics discovery stopped.
^C
[INFO] [...] [rosbag2_cpp]: Writing remaining messages from cache to the bag. It may take a while
[INFO] [...] [rosbag2_recorder]: Recording stopped
```

El aviso `No input serialization format specified` es normal: indica que se usa el formato CDR del middleware.

> ⚠️ **Cambio en Rolling:** los topics se indican con `--topics`. La forma antigua, `ros2 bag record -o range_bag /range`, que aparece en muchos tutoriales, ahora da `ros2: error: unrecognized arguments: /range`. Para grabarlo todo, usa `-a` (`--all`).

**Inspeccionar:**

```bash
ros2 bag info range_bag
```

```text
Files:             0_range_bag_2026_12_19-21_03_45.mcap
Bag size:          15.0 KiB
Storage id:        mcap
ROS Distro:        rolling
Duration:          9.400066057s
Start:             Dec 19 2026 21:03:45.248304389 (1797710625.248304389)
End:               Dec 19 2026 21:03:54.648370446 (1797710634.648370446)
Messages:          48
Topic information: Topic: /range | Type: sensor_msgs/msg/Range | Count: 48 | Serialization Format: cdr
Services:          0
Service information:
Actions:           0
Action information:
```

48 mensajes en 9,4 s: 5 Hz, la frecuencia del sensor.

**Reproducir.** Para el `range_sensor` (`Ctrl+C`) para que no haya dos fuentes de datos, y reproduce:

```bash
ros2 bag play range_bag            # a la velocidad original
ros2 bag play -r 2 range_bag       # al doble de velocidad
ros2 bag play -l range_bag         # en bucle, útil para RViz y rqt_plot
```

Mientras se reproduce, `ros2 bag play` muestra una barra de progreso (`Duration 4.40/9.40 [R]`). Las teclas `Espacio` (pausa) y `→` (siguiente mensaje) controlan la reproducción. En otra terminal se comprueba que el ritmo es el original:

```text
$ ros2 topic hz /range           # con ros2 bag play range_bag
average rate: 5.000
	min: 0.200s max: 0.201s std dev: 0.00021s window: 20
$ ros2 topic hz /range           # con ros2 bag play -r 2 range_bag
average rate: 9.999
	min: 0.100s max: 0.101s std dev: 0.00025s window: 20
```

### 3.1 Python

Código completo: [`ros2_ws/src/m1_8_tools_py`](../../ros2_ws/src/m1_8_tools_py/).

```text
m1_8_tools_py/
├── package.xml            ← rclpy, rosbag2_py, sensor_msgs + plugin de almacenamiento
├── setup.py               ← entry point bag_stats
├── setup.cfg
├── resource/m1_8_tools_py
├── m1_8_tools_py/
│   ├── __init__.py
│   └── bag_stats.py       ← el programa
└── test/                  ← tests de estilo (flake8, pep257, mypy...)
```

**Abrir el bag.** Con `storage_id=''`, rosbag2 deduce el formato (mcap o sqlite3) de `metadata.yaml`. `ConverterOptions('', '')` significa "lee en el mismo formato de serialización en que se grabó":

```python
reader = rosbag2_py.SequentialReader()
# Si la ruta no existe, open() lanza RuntimeError: lo capturamos para dar
# un mensaje claro en vez de una traza.
try:
    reader.open(rosbag2_py.StorageOptions(uri=opts.bag, storage_id=''),
                rosbag2_py.ConverterOptions('', ''))
except RuntimeError as error:
    print(f"No se pudo abrir el bag '{opts.bag}': {error}")
    return 1
```

**Comprobar el tipo** antes de deserializar. Los bytes no dicen de qué tipo son: si los deserializas con otro tipo, puede que no falle y que obtengas valores sin sentido.

```python
types = {t.name: t.type for t in reader.get_all_topics_and_types()}
if opts.topic not in types:
    print(f'El topic {opts.topic} no está en el bag. Topics: {sorted(types)}')
    return 1
if types[opts.topic] != EXPECTED_TYPE:
    print(f'{opts.topic} es de tipo {types[opts.topic]}, no {EXPECTED_TYPE}')
    return 1
```

**Leer solo nuestro topic** con un filtro, y deserializar cada mensaje:

```python
reader.set_filter(rosbag2_py.StorageFilter(topics=[opts.topic]))

while reader.has_next():
    # read_next_ext() -> (topic, datos_serializados, t_recepción, t_publicación),
    # con los tiempos en nanosegundos.
    # ERROR TÍPICO: usar read_next(), de tutoriales antiguos. En Rolling
    # está obsoleto y avisa con un DeprecationWarning.
    _topic, data, recv_ns, _send_ns = reader.read_next_ext()
    msg = deserialize_message(data, Range)
    ranges.append(msg.range)
```

**`package.xml`.** Además de `rclpy`, que aporta `deserialize_message`, `rosbag2_py` y `sensor_msgs`, declara el plugin de almacenamiento. Sin él, el lector no sabría abrir archivos `.mcap`:

```xml
<depend>rclpy</depend>
<depend>rosbag2_py</depend>
<!-- Plugin de almacenamiento por defecto (mcap): lo necesita el lector al abrir el bag. -->
<exec_depend>rosbag2_storage_default_plugins</exec_depend>
<depend>sensor_msgs</depend>
```

**`setup.py`.** Un programa que no es un nodo también se instala como `console_scripts`, y así se ejecuta con `ros2 run` igual que los demás:

```python
entry_points={
    'console_scripts': [
        'bag_stats = m1_8_tools_py.bag_stats:main',
    ],
},
```

**Ejecutar:**

```bash
ros2 run m1_8_tools_py bag_stats range_bag
```

```text
Bag: range_bag
Topic: /range (sensor_msgs/msg/Range)
Mensajes: 48
Duración: 9.40 s
Rango mínimo: 0.215 m
Rango máximo: 2.009 m
Rango medio: 1.070 m
```

El mínimo y el máximo se salen un poco del intervalo [0,2, 2,0] por el ruido gaussiano del sensor (`noise_stddev` = 0,01). La media queda cerca de 1,1, el centro de la oscilación.

Con el topic del launch del módulo 1.7 (`/robot1/front_range`) se usa `--topic`. Los errores se explican sin trazas:

```text
$ ros2 run m1_8_tools_py bag_stats range_bag --topic /scan
El topic /scan no está en el bag. Topics: ['/range']
[ros2run]: Process exited with failure 1
$ ros2 run m1_8_tools_py bag_stats no_existe
[ERROR] [...] [rosbag2_storage]: No storage id specified, and no plugin found that could open URI: 'no_existe'
[INFO] [...] [rosbag2_storage]: Available storage plugins: 'sqlite3', 'mcap',
No se pudo abrir el bag 'no_existe': No storage could be initialized for the input URI: no_existe
[ros2run]: Process exited with failure 1
```

### 3.2 C++

Código completo: [`ros2_ws/src/m1_8_tools_cpp`](../../ros2_ws/src/m1_8_tools_cpp/).

```text
m1_8_tools_cpp/
├── package.xml            ← rclcpp, rosbag2_cpp, rosbag2_storage, sensor_msgs + plugin
├── CMakeLists.txt
└── src/
    └── bag_stats.cpp      ← el programa
```

**Abrir el bag.** `rosbag2_cpp::Reader::open(uri)` también deduce el formato. Si falla, lanza una excepción; sin el `try`, el programa terminaría con un `terminate called after throwing...`:

```cpp
rosbag2_cpp::Reader reader;
try {
  reader.open(bag);
} catch (const std::exception & e) {
  std::printf("No se pudo abrir el bag '%s': %s\n", bag.c_str(), e.what());
  return 1;
}
```

**Filtrar y deserializar.** `rclcpp::Serialization<T>` convierte bytes CDR en un mensaje de tipo `T`. `read_next()` devuelve un `std::shared_ptr<SerializedBagMessage>` con los bytes (`serialized_data`), el topic y los tiempos (`recv_timestamp`, `send_timestamp`). En C++ `read_next()` no está obsoleto:

```cpp
rosbag2_storage::StorageFilter filter;
filter.topics = {topic};
reader.set_filter(filter);

rclcpp::Serialization<sensor_msgs::msg::Range> serialization;
while (reader.has_next()) {
  auto bag_msg = reader.read_next();
  // SerializedMessage envuelve los bytes para poder deserializarlos.
  rclcpp::SerializedMessage serialized(*bag_msg->serialized_data);
  sensor_msgs::msg::Range msg;
  serialization.deserialize_message(&serialized, &msg);
  // ... acumular estadísticas con msg.range y bag_msg->recv_timestamp
}
```

**`CMakeLists.txt`.** Igual que en el resto del curso, se enlazan los *targets* de cada dependencia con `target_link_libraries`. Los nombres de los *targets* los da la variable `${paquete_TARGETS}`. `ament_target_dependencies` está obsoleto en Rolling.

```cmake
find_package(rclcpp REQUIRED)
find_package(rosbag2_cpp REQUIRED)
find_package(rosbag2_storage REQUIRED)
find_package(sensor_msgs REQUIRED)

add_executable(bag_stats src/bag_stats.cpp)
target_compile_features(bag_stats PUBLIC c_std_17 cxx_std_20)
target_link_libraries(bag_stats
  ${rclcpp_TARGETS} ${rosbag2_cpp_TARGETS} ${rosbag2_storage_TARGETS} ${sensor_msgs_TARGETS})
install(TARGETS bag_stats DESTINATION lib/${PROJECT_NAME})
```

`rosbag2_storage` se declara aparte porque de él viene `StorageFilter`. El `package.xml` lleva las mismas dependencias, más `<exec_depend>rosbag2_storage_default_plugins</exec_depend>`.

**Ejecutar.** La salida es idéntica a la de Python:

```bash
ros2 run m1_8_tools_cpp bag_stats range_bag
```

```text
Bag: range_bag
Topic: /range (sensor_msgs/msg/Range)
Mensajes: 48
Duración: 9.40 s
Rango mínimo: 0.215 m
Rango máximo: 2.009 m
Rango medio: 1.070 m
```

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`rosbag2_py`) | C++ (`rosbag2_cpp`) |
|---|---|---|
| Lector | `SequentialReader` + `StorageOptions(uri, storage_id='')` + `ConverterOptions` | `rosbag2_cpp::Reader` + `open(uri)` |
| Leer un mensaje | `read_next_ext()` → tupla `(topic, bytes, recv_ns, send_ns)` | `read_next()` → `shared_ptr<SerializedBagMessage>` |
| API obsoleta | `read_next()` (DeprecationWarning) | — |
| Deserializar | `deserialize_message(data, Range)` | `rclcpp::Serialization<Range>` + `SerializedMessage` |
| Filtro | `rosbag2_py.StorageFilter(topics=[...])` | `rosbag2_storage::StorageFilter` (paquete aparte) |
| Error al abrir | `RuntimeError` | `std::exception` (`std::runtime_error`) |
| Argumentos | `argparse` | `argv` a mano (o una librería de argumentos) |
| ¿Es un nodo? | No: no hay `rclpy.init` ni `spin` | No: no hay `rclcpp::init` ni `spin` |

## 4. Inspección y depuración

Arranca el sensor (`ros2 run m1_7_params_launch_py range_sensor`), o reproduce el bag en bucle (`ros2 bag play -l range_bag`), y explora.

**CLI.** Información detallada del topic, incluido el QoS de cada extremo (útil en el módulo 2.4):

```text
$ ros2 topic info -v /range
Type: sensor_msgs/msg/Range

Publisher count: 1

Node name: range_sensor
Node namespace: /
Topic type: sensor_msgs/msg/Range
Topic type hash: RIHS01_b42b62562e93cbfe9d42b82fe5994dfa3d63d7d5c90a317981703f7388adff3a
Endpoint type: PUBLISHER
GID: 01.10.01.61.dd.82.90.b2.3e.7a.1f.1d.00.00.28.03
QoS profile:
  Reliability: RELIABLE
  History (Depth): KEEP_LAST (10)
  Durability: VOLATILE
  Lifespan: Infinite
  Deadline: Infinite
  Liveliness: AUTOMATIC
  Liveliness lease duration: Infinite

Subscription count: 0
```

Solo un campo del mensaje, frecuencia y ancho de banda:

```text
$ ros2 topic echo /range --field range
1.085889220237732
---
0.9874756932258606
---
$ ros2 topic hz /range
average rate: 5.000
	min: 0.200s max: 0.200s std dev: 0.00010s window: 10
$ ros2 topic bw /range
247 B/s from 20 messages
	Message size mean: 48 B min: 48 B max: 48 B
```

**rqt_plot.** `ros2 run rqt_plot rqt_plot /range/range` dibuja la oscilación del sensor, una sinusoide de periodo 10 s con un poco de ruido.

![rqt_plot del campo range](assets/1_8_rqt_plot_range.png)

**RViz.** Ejecuta `rviz2`. En *Global Options*, cambia *Fixed Frame* de `map` a `range_link` (escríbelo a mano si no aparece en la lista). Pulsa *Add* → *By topic* → `/range` → *Range*. Verás un cono que se alarga y se acorta.

![RViz con el display Range](assets/1_8_rviz_range.png)

**rqt_console.** Ejecuta `ros2 run rqt_console rqt_console` con el launch del módulo 1.7 en marcha (`ros2 launch m1_7_params_launch_py sensors.launch.py`). Los avisos `¡Obstáculo a ... m!` de `obstacle_warner` aparecen como *Warn*. Filtra por nodo o por nivel para encontrar lo importante entre cientos de mensajes.

![rqt_console con los avisos de obstacle_warner](assets/1_8_rqt_console.png)

**rqt_graph durante la reproducción.** Con `ros2 bag play -l range_bag` y `ros2 run m1_7_params_launch_py obstacle_warner`, el grafo muestra el nodo del reproductor (`/rosbag2_player`) publicando en `/range`, y `obstacle_warner` suscrito a él. Para los demás nodos, el bag es un publicador más.

**Diagnóstico general.** `ros2 doctor --report` resume la plataforma, el middleware en uso, la configuración de red, los paquetes con versiones desactualizadas y, en `TOPIC LIST`, cuántos publicadores y suscriptores tiene cada topic. Un topic con publicador y sin suscriptores, o al revés, suele delatar un nombre mal escrito. El informe avisa de que contiene datos de tu equipo: revísalo antes de compartirlo.

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `ros2: error: unrecognized arguments: /range` al grabar | Desde hace poco, `ros2 bag record` ya no admite topics posicionales | `ros2 bag record --topics /range` (o `-a` para todo) |
| `[ERROR] [ros2bag]: Output folder 'range_bag' already exists.` | El bag de salida ya existe y rosbag2 no lo sobrescribe | Usa otro nombre con `-o` o borra la carpeta |
| `No storage id specified, and no plugin found that could open URI` | La ruta no existe, o se pasó el `.mcap` de otro sitio sin su `metadata.yaml`, o falta el plugin | Pasa la **carpeta** del bag; instala las dependencias con `rosdep` (`rosbag2_storage_default_plugins`) |
| `DeprecationWarning` al leer con `rosbag2_py` | Uso de `reader.read_next()`, de tutoriales antiguos | Usa `reader.read_next_ext()`, que devuelve también los dos tiempos |
| Datos duplicados o saltos al reproducir | El nodo original sigue publicando en el mismo topic que el bag | Para el nodo original, o reproduce con `--topics` / remapeo a otro topic |
| Faltan los primeros mensajes de un topic en el bag | El grabador se suscribe cuando **descubre** el topic, que llega tarde si su publicador arranca después | Arranca los publicadores antes de grabar, o espera a ver `Subscribed to topic` |
| Valores sin sentido al leer el bag | Se deserializó con un tipo distinto del grabado | Comprueba el tipo con `get_all_topics_and_types()` antes de deserializar |
| `rqt_plot` no dibuja nada | La serie no apunta a un campo numérico (`/range` en vez de `/range/range`) | Escribe topic + campo: `/range/range`, `/turtle1/pose/x` |
| RViz muestra el display Range en rojo y no dibuja nada | El *Fixed Frame* (`map`) no existe y no hay TF hasta `range_link` | *Fixed Frame* = `range_link` (o publica la TF, módulo 2.1) |
| `rqt_graph` o `ros2 node list` no ven nodos que están funcionando | Distinto `ROS_DOMAIN_ID` en cada terminal, o *daemon* desactualizado | Mismo `ROS_DOMAIN_ID`; `ros2 daemon stop` y repetir |

## 6. Ejercicios

**Ejercicio 1: grabar un bag de turtlesim.** Arranca `turtlesim_node` y graba en `turtle_bag` los topics `/turtle1/cmd_vel` y `/turtle1/pose` mientras mueves la tortuga con `turtle_teleop_key`. Inspecciona el bag con `ros2 bag info`. Después reinicia turtlesim y reproduce **solo** `/turtle1/cmd_vel`. ¿Repite la tortuga el mismo recorrido? ¿Qué pasaría si reprodujeras también `/turtle1/pose`?

<details><summary>Pista</summary>

`ros2 bag record` y `ros2 bag play` aceptan `--topics` con varios nombres. Para que la tortuga empiece desde la misma posición, reinicia turtlesim o llama al servicio `/reset`.

</details>

[Ver solución](soluciones/1_8_herramientas.md#ejercicio-1)

**Ejercicio 2: `rqt_plot` de la pose.** Reproduce en bucle el bag del ejercicio 1 y dibuja con `rqt_plot` la `x` y la `y` de la tortuga en la misma gráfica. Añade una tercera serie con `theta`. ¿Qué forma tienen las curvas cuando la tortuga avanza en línea recta? ¿Y cuando gira sin avanzar?

<details><summary>Pista</summary>

Las series son `/turtle1/pose/x`, `/turtle1/pose/y` y `/turtle1/pose/theta`, y se pueden pasar todas en la misma línea de comandos. Recuerda que, con el bag, no hace falta turtlesim.

</details>

[Ver solución](soluciones/1_8_herramientas.md#ejercicio-2)

**Ejercicio 3 (reto abierto): distancia recorrida desde un bag.** Escribe un programa, en Python y en C++, que lea `/turtle1/pose` de un bag y calcule la **distancia total recorrida** (la suma de los tramos entre poses consecutivas), el **desplazamiento** en línea recta del inicio al final, la duración y la velocidad media. Las dos versiones deben dar el mismo resultado. Amplíalo a tu gusto: detecta los tramos en que la tortuga estaba parada, o calcula el ángulo total girado.

<details><summary>Pista</summary>

Parte de `bag_stats`: cambia el tipo esperado a `turtlesim_msgs/msg/Pose` y acumula `hypot(x - x_prev, y - y_prev)`. En C++, `std::optional` es una forma limpia de expresar "todavía no hay pose anterior".

</details>

[Ver solución](soluciones/1_8_herramientas.md#ejercicio-3)

## 7. Resumen

- Las herramientas de ROS 2 se conectan al grafo como un nodo más: inspeccionan sin modificar tu código.
- `ros2 node/topic/service/param ...` responden a casi cualquier pregunta sobre el sistema. `topic hz`, `bw`, `echo --field` e `info -v` son los más útiles para depurar.
- `rqt_graph` muestra el grafo, `rqt_console` los logs y `rqt_plot` la evolución de campos numéricos (`/topic/campo`).
- RViz dibuja los datos respecto a un *Fixed Frame*. Sin TF, usa el frame del propio sensor.
- `ros2 bag record --topics ...` graba en una carpeta (MCAP por defecto en Rolling); `info` la describe y `play` la reproduce (`-r`, `-l`, `--topics`).
- Un bag convierte un experimento en un dataset repetible: se puede reproducir para alimentar el sistema o leer desde un programa para medir.
- Para leer un bag: `rosbag2_py.SequentialReader` + `read_next_ext()` en Python, `rosbag2_cpp::Reader` + `read_next()` en C++, y deserializar con el tipo correcto tras comprobarlo.

## 8. Para saber más

- [Herramientas de línea de comandos](https://docs.ros.org/en/rolling/Developer-Tools/Introspection-and-analysis/About-Command-Line-Tools.html)
- [Introspección y análisis](https://docs.ros.org/en/rolling/Developer-Tools/About-introspection-and-analysis.html)
- [Grabar y reproducir datos](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html)
- [Leer un bag desde Python](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Reading-From-A-Bag-File-Python.html) · [desde C++](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Reading-From-A-Bag-File-CPP.html)
- [Grabar un bag desde un nodo propio (Python)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Recording-A-Bag-From-Your-Own-Node-Py.html) · [(C++)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Recording-A-Bag-From-Your-Own-Node-CPP.html)
- [Introducción a rqt](https://docs.ros.org/en/rolling/Developer-Tools/Visualization/About-RQt.html) · [Usar rqt_console](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Using-Rqt-Console/Using-Rqt-Console.html)
- [Guía de usuario de RViz](https://docs.ros.org/en/rolling/Developer-Tools/Visualization/RViz/RViz-User-Guide/RViz-User-Guide.html)
- [Primeros pasos con ros2doctor](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Getting-Started-With-Ros2doctor.html)
- Código fuente: [rosbag2](https://github.com/ros2/rosbag2) · [ros2cli](https://github.com/ros2/ros2cli) · [RViz](https://github.com/ros2/rviz) · [rqt_plot](https://github.com/ros-visualization/rqt_plot)
- [rosbag2 en el índice de paquetes](https://index.ros.org/p/rosbag2/)

[⬅ Anterior](1_7_parametros_launch.md) | [🏠 Índice](../../README.md) | [📂 Fase 1](README.md) | [Siguiente ➡](proyecto_fase1.md)
