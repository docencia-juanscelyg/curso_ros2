# 2.7 Componentes y comunicación intra-proceso

[⬅ Anterior](2_6_lifecycle.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_8_testing.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Qué es un componente](#21-qué-es-un-componente)
  - [2.2 El contenedor y cómo carga componentes](#22-el-contenedor-y-cómo-carga-componentes)
  - [2.3 Comunicación intra-proceso: cero copias](#23-comunicación-intra-proceso-cero-copias)
  - [2.4 Cuándo componer y cuándo no](#24-cuándo-componer-y-cuándo-no)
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

- Explicar qué es un [componente](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html) de ROS 2 y en qué se diferencia de un nodo con su propio `main`.
- Convertir un nodo C++ en componente: constructor con `NodeOptions`, biblioteca compartida, `RCLCPP_COMPONENTS_REGISTER_NODE` y `rclcpp_components_register_node` en CMake.
- Cargar componentes en un contenedor de tres formas: desde un launch (`ComposableNodeContainer`), en tiempo de ejecución con `ros2 component load` y como ejecutable independiente.
- Activar la [comunicación intra-proceso](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/intra-process/Intra-Process-Communication.html) y demostrar, con direcciones de memoria y medidas de latencia, que las imágenes viajan sin copiarse.
- Saber qué ofrece Python en este terreno (varios nodos en un proceso con un executor) y qué no (ni componentes cargables ni intra-proceso).

## 1. El problema

La cámara de un robot publica imágenes RGB de 640×480 a 30 Hz: 27 MB por segundo. Un nodo de procesado las recibe para detectar obstáculos. Si cada nodo es un proceso, **cada imagen** se serializa en la cámara, viaja por el middleware (DDS), se deserializa en el procesado y se copia varias veces por el camino. Con una cámara Full HD son 187 MB/s, y si hay tres etapas (cámara → rectificado → detector) el coste se multiplica. La CPU se va en copiar bytes y la latencia crece justo en los datos que más prisa tienen.

```mermaid
flowchart LR
    subgraph P1["Proceso 1"]
        C[camera_sim]
    end
    subgraph P2["Proceso 2"]
        I[image_processor]
    end
    C -->|"serializar + copiar 921 KB"| D[("DDS<br/>(red local / memoria del SO)")]
    D -->|"recibir + deserializar + copiar"| I
    C -.-> T(["/image_raw"])
    T -.-> I
    D --> X["Varias copias por imagen<br/>y latencia de milisegundos"]
    class C,I rosnode
    class T topic
    class X bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 permite **componer** varios nodos en **un solo proceso**. Si además activas la **comunicación intra-proceso**, un mensaje publicado como `std::unique_ptr` llega al suscriptor **como el mismo objeto en memoria**: sin serializar, sin DDS y sin copias.

```mermaid
flowchart LR
    subgraph P["Un proceso: component_container"]
        direction LR
        C[camera_sim] -->|"unique_ptr<br/>(mismo objeto, 0 copias)"| I[image_processor]
        E["executor del contenedor"]
    end
    C -.-> T(["/image_raw"])
    T -.-> I
    T -.->|"otros procesos siguen<br/>pudiendo suscribirse"| O[rqt / ros2 topic]
    class C,I rosnode
    class T topic
    class E,O tool
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

El topic sigue existiendo: `ros2 topic echo /image_raw` o un nodo de otro proceso lo reciben por DDS como siempre. Solo el tramo entre nodos **del mismo proceso** se salta el middleware.

### 2.1 Qué es un componente

Un componente es un nodo C++ empaquetado como **biblioteca compartida** (`.so`) en lugar de como ejecutable. No tiene `main`: tiene una clase derivada de `rclcpp::Node` con un constructor que recibe `rclcpp::NodeOptions`, y una macro que la registra para que se pueda crear por su nombre. La guía oficial es [Writing a composable node](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Writing-a-Composable-Node.html).

```mermaid
classDiagram
    class Node["rclcpp::Node"] {
        +Node(name, NodeOptions)
    }
    class CameraSim {
        +CameraSim(const NodeOptions &)
        -publish_frame()
    }
    class ImageProcessor {
        +ImageProcessor(const NodeOptions &)
        -on_image(Image::UniquePtr)
    }
    class NodeFactory["rclcpp_components::NodeFactory"] {
        +create_node_instance(NodeOptions)
    }
    class ComponentManager["rclcpp_components::ComponentManager"] {
        +load_node()
        +unload_node()
        +list_nodes()
    }
    Node <|-- CameraSim
    Node <|-- ImageProcessor
    NodeFactory <.. CameraSim : RCLCPP_COMPONENTS_REGISTER_NODE
    NodeFactory <.. ImageProcessor : RCLCPP_COMPONENTS_REGISTER_NODE
    ComponentManager o-- NodeFactory : class_loader (dlopen)
```

Tres piezas lo convierten en componente:

| Pieza | Dónde | Para qué |
|---|---|---|
| `explicit CameraSim(const rclcpp::NodeOptions & options)` | Clase | El contenedor pasa por aquí el nombre, los parámetros, los remapeos y la opción intra-proceso |
| `RCLCPP_COMPONENTS_REGISTER_NODE(m2_7_components_cpp::CameraSim)` | Final del `.cpp` | Registra una fábrica de la clase para [class_loader](https://github.com/ros/class_loader) |
| `rclcpp_components_register_node(... PLUGIN ... EXECUTABLE ...)` | `CMakeLists.txt` | Añade la clase al índice de ament (`ros2 component types`) y genera un ejecutable independiente |

### 2.2 El contenedor y cómo carga componentes

Un **contenedor** (`component_container`, del paquete `rclcpp_components`) es un proceso vacío con un executor y un nodo `ComponentManager` que ofrece servicios para cargar y descargar componentes. Cargar un componente es una llamada a un servicio:

```mermaid
sequenceDiagram
    participant U as ros2 component load
    participant M as ComponentManager
    participant A as Índice de ament
    participant L as class_loader
    participant N as CameraSim
    U->>M: servicio _container/load_node (paquete, clase, parámetros, opciones)
    M->>A: buscar la biblioteca que contiene la clase
    A-->>M: lib/libcamera_sim_component.so
    M->>L: dlopen + fábrica de la clase
    L->>N: new CameraSim(NodeOptions)
    M->>M: executor.add_node(N)
    M-->>U: Loaded component 1 as /camera_sim
```

Hay tres formas de llegar al mismo resultado:

| Forma | Cuándo usarla |
|---|---|
| Launch con `ComposableNodeContainer` ([guía](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Launching-composable-nodes.html)) | Lo normal en un robot: el sistema completo se arranca con un launch |
| `ros2 component load` contra un contenedor en marcha ([tutorial](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Composition.html)) | Pruebas y depuración: añadir o quitar nodos sin reiniciar nada |
| Ejecutable generado (`ros2 run m2_7_components_cpp camera_sim`) | Depurar un componente solo, o usarlo en un proceso aparte |

`component_container` usa un executor de un hilo. `component_container_mt` usa uno multihilo, útil si algún componente tiene callbacks lentos (recuerda el [módulo 2.5](2_5_executors.md)).

### 2.3 Comunicación intra-proceso: cero copias

Compartir proceso no basta: si no activas la opción `use_intra_process_comms`, los mensajes siguen pasando por el middleware (más rápido que entre procesos, pero con serialización y copias). Para que no haya **ninguna** copia hacen falta tres cosas:

1. **La opción activada** en los dos nodos: `rclcpp::NodeOptions().use_intra_process_comms(true)`, o `extra_arguments=[{'use_intra_process_comms': True}]` en el launch, o `-e use_intra_process_comms:=true` en `ros2 component load`.
2. **Publicar un `std::unique_ptr`** con `publisher->publish(std::move(msg))`. Al ceder la propiedad, rclcpp sabe que nadie más va a tocar el mensaje y puede entregarlo tal cual.
3. **Suscribirse con `Image::UniquePtr`** (o `const Image &`). Si hay **un** suscriptor que pide la propiedad, recibe el mismo objeto. Si hay varios, rclcpp hace las copias imprescindibles.

La prueba de que funciona: la dirección de memoria que imprime la cámara al publicar es **la misma** que imprime el procesador al recibir.

### 2.4 Cuándo componer y cuándo no

| Componer | No componer |
|---|---|
| Flujos de datos grandes y frecuentes: imágenes, nubes de puntos, mapas | Nodos que pueden fallar a menudo: si un componente se cae, se cae todo el contenedor |
| Cadenas de procesado con latencia crítica | Nodos en máquinas distintas: la composición solo une nodos del mismo proceso |
| Muchos nodos pequeños en un sistema embebido: un proceso consume menos memoria que diez | Código Python: rclpy no tiene componentes ni intra-proceso |
| Nodos que ya son componentes (casi todos los drivers de cámara y de Nav2 lo son) | Cuando necesitas aislar la memoria de un nodo (por seguridad o depuración) |

## 3. Ejemplo guiado

Los dos paquetes tienen los mismos nodos, con los mismos nombres y topics:

| Nodo | Qué hace | Parámetros |
|---|---|---|
| `camera_sim` | Publica en `/image_raw` una imagen `rgb8` gris (el gris cambia en cada imagen) con el sello de tiempo actual. Cada 30 imágenes imprime la dirección de memoria del mensaje | `width` (640), `height` (480), `rate_hz` (30.0) |
| `image_processor` | Se suscribe a `/image_raw`, calcula el brillo medio y la latencia (hora actual menos el sello). Cada 30 imágenes imprime la dirección, el brillo y la latencia media y máxima | — |

### 3.1 Python

Código completo en [`ros2_ws/src/m2_7_components_py`](../../ros2_ws/src/m2_7_components_py/).

```text
m2_7_components_py/
├── package.xml               ← rclpy, sensor_msgs, python3-numpy (exec), launch, launch_ros
├── setup.py                  ← entry_points: camera_sim, image_processor, camera_pipeline
├── setup.cfg
├── resource/m2_7_components_py
├── launch/separate.launch.py ← un proceso por nodo
├── m2_7_components_py/
│   ├── __init__.py
│   ├── py.typed
│   ├── camera_sim.py
│   ├── image_processor.py
│   └── camera_pipeline.py    ← los dos nodos en un proceso
└── test/                     ← linters (flake8, pep257, mypy, xmllint, copyright)
```

**rclpy no tiene componentes.** No existe un contenedor que cargue nodos Python en tiempo de ejecución ni comunicación intra-proceso. Lo más parecido es crear varios nodos en el mismo proceso y atenderlos con un [executor](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html) ([`camera_pipeline.py`](../../ros2_ws/src/m2_7_components_py/m2_7_components_py/camera_pipeline.py)):

```python
with rclpy.init(args=args):
    camera = CameraSim()
    processor = ImageProcessor()
    # ERROR TÍPICO: llamar a rclpy.spin(camera) y después a
    # rclpy.spin(processor); el primer spin no vuelve nunca y el
    # segundo nodo no se atiende.
    executor = SingleThreadedExecutor()
    executor.add_node(camera)
    executor.add_node(processor)
    try:
        executor.spin()
    finally:
        executor.shutdown()
        camera.destroy_node()
        processor.destroy_node()
```

Así se ahorra un proceso y un participante DDS, pero **cada imagen se sigue serializando y copiando** por el middleware.

**La imagen se construye con NumPy** ([`camera_sim.py`](../../ros2_ws/src/m2_7_components_py/m2_7_components_py/camera_sim.py)). Rellenar 921 600 bytes con un bucle de Python tardaría decenas de milisegundos; `np.full(...).tobytes()` lo hace en C:

```python
msg.data = np.full(msg.step * msg.height, gray, dtype=np.uint8).tobytes()
...
self.publisher_.publish(msg)
self.last_msg_ = msg      # conservar la referencia (ver abajo)
```

`self.last_msg_` no es decorativo. En Python, `hex(id(msg))` es la dirección del objeto, y CPython **reutiliza la memoria** de los objetos liberados: sin esa referencia, el mensaje recibido podía ocupar el hueco del publicado y las dos direcciones coincidían por casualidad, como si hubiera cero copias. Por eso el código lo marca como `ERROR TÍPICO`.

`numpy` es una dependencia de sistema: en `package.xml` se declara `<exec_depend>python3-numpy</exec_depend>` y `rosdep` la instala con apt.

Compilar y ejecutar:

```bash
cd ros2_ws
colcon build --symlink-install --packages-select m2_7_components_py
source install/setup.bash
ros2 launch m2_7_components_py separate.launch.py      # dos procesos
ros2 run m2_7_components_py camera_pipeline            # un proceso, un executor
```

Salida real de `camera_pipeline` (las direcciones son distintas: hay copia):

```text
[INFO] [camera_sim]: camera_sim: 640x480 a 30.0 Hz en /image_raw (intra-proceso: no disponible en rclpy)
[INFO] [image_processor]: image_processor escuchando /image_raw (intra-proceso: no disponible en rclpy)
[INFO] [camera_sim]: Imagen #120 publicada desde la dirección 0x743bfc45fb80
[INFO] [image_processor]: Imagen #120 en 0x743bfc45fc40 | brillo 119.0 | latencia media 0.943 ms, máx 1.655 ms
[INFO] [camera_sim]: Imagen #150 publicada desde la dirección 0x743bfc45fb80
[INFO] [image_processor]: Imagen #150 en 0x743bfc45fc40 | brillo 149.0 | latencia media 0.858 ms, máx 1.403 ms
```

### 3.2 C++

Código completo en [`ros2_ws/src/m2_7_components_cpp`](../../ros2_ws/src/m2_7_components_cpp/).

```text
m2_7_components_cpp/
├── package.xml               ← rclcpp, rclcpp_components, sensor_msgs, launch, launch_ros
├── CMakeLists.txt            ← dos bibliotecas SHARED registradas como componentes
├── launch/
│   ├── composed.launch.py    ← un contenedor (intra_process:=true|false)
│   └── separate.launch.py    ← un proceso por nodo
└── src/
    ├── camera_sim.cpp
    └── image_processor.cpp
```

**El constructor con `NodeOptions` y el registro** ([`camera_sim.cpp`](../../ros2_ws/src/m2_7_components_cpp/src/camera_sim.cpp)):

```cpp
class CameraSim : public rclcpp::Node
{
public:
  // ERROR TÍPICO: escribir CameraSim() sin NodeOptions, como en un nodo
  // normal; compila, pero RCLCPP_COMPONENTS_REGISTER_NODE da un error de
  // plantilla larguísimo porque no encuentra ese constructor.
  explicit CameraSim(const rclcpp::NodeOptions & options)
  : Node("camera_sim", options)
  { ... }
};
}  // namespace m2_7_components_cpp

RCLCPP_COMPONENTS_REGISTER_NODE(m2_7_components_cpp::CameraSim)
```

**Publicar sin copias**: el mensaje se crea con `std::make_unique` y se **cede** con `std::move`. Después de `publish`, `msg` queda vacío; la imagen ya es del suscriptor.

```cpp
void publish_frame()
{
  // ERROR TÍPICO: publicar un mensaje por valor (publish(msg)); rclcpp tiene
  // que copiarlo dentro de un unique_ptr y se pierde la ventaja.
  auto msg = std::make_unique<sensor_msgs::msg::Image>();
  msg->header.stamp = this->now();
  ...
  msg->data.assign(static_cast<size_t>(msg->step) * height_, gray);
  RCLCPP_INFO(..., "Imagen #%lu publicada desde la dirección %p", ..., msg.get());
  publisher_->publish(std::move(msg));
}
```

**Recibir sin copias** ([`image_processor.cpp`](../../ros2_ws/src/m2_7_components_cpp/src/image_processor.cpp)): la lambda recibe un `Image::UniquePtr`. Se usa lambda y no `std::bind` porque es más legible y el compilador comprueba la firma directamente.

```cpp
subscription_ = this->create_subscription<sensor_msgs::msg::Image>(
  "image_raw", 5,
  [this](sensor_msgs::msg::Image::UniquePtr msg) {this->on_image(std::move(msg));});
```

En Rolling, un callback que recibe `std::shared_ptr<Image>` a secas está **obsoleto** (da un aviso al compilar). Usa `UniquePtr`, `const Image &` o `std::shared_ptr<const Image>`.

**`CMakeLists.txt`**: cada componente es una biblioteca `SHARED` que se registra con `rclcpp_components_register_node`:

```cmake
find_package(rclcpp_components REQUIRED)

# ERROR TÍPICO: STATIC en lugar de SHARED; el contenedor no puede cargarla.
add_library(camera_sim_component SHARED src/camera_sim.cpp)
target_link_libraries(camera_sim_component
  ${rclcpp_TARGETS} ${rclcpp_components_TARGETS} ${sensor_msgs_TARGETS})

rclcpp_components_register_node(camera_sim_component
  PLUGIN "m2_7_components_cpp::CameraSim"
  EXECUTABLE camera_sim)

install(TARGETS camera_sim_component
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)
```

En `package.xml` basta con `<depend>rclcpp_components</depend>` además de `rclcpp` y `sensor_msgs`.

**El launch con contenedor** ([`composed.launch.py`](../../ros2_ws/src/m2_7_components_cpp/launch/composed.launch.py)):

```python
intra = ParameterValue(LaunchConfiguration('intra_process'), value_type=bool)

container = ComposableNodeContainer(
    name='camera_container',
    namespace='',
    package='rclcpp_components',
    executable='component_container',
    composable_node_descriptions=[
        ComposableNode(
            package='m2_7_components_cpp',
            plugin='m2_7_components_cpp::CameraSim',
            name='camera_sim',
            extra_arguments=[{'use_intra_process_comms': intra}]),
        ComposableNode(
            package='m2_7_components_cpp',
            plugin='m2_7_components_cpp::ImageProcessor',
            name='image_processor',
            extra_arguments=[{'use_intra_process_comms': intra}]),
    ],
    output='screen',
)
```

`use_intra_process_comms` va en `extra_arguments`, **no** en `parameters`: no es un parámetro del nodo sino una opción de `NodeOptions`.

Compilar y ejecutar:

```bash
cd ros2_ws
colcon build --symlink-install --packages-select m2_7_components_cpp
source install/setup.bash
ros2 component types | grep -A2 m2_7                                  # componentes registrados
ros2 launch m2_7_components_cpp separate.launch.py                    # dos procesos
ros2 launch m2_7_components_cpp composed.launch.py intra_process:=false   # un proceso, con copias
ros2 launch m2_7_components_cpp composed.launch.py                    # un proceso, cero copias
```

Salida real de `composed.launch.py` (intra-proceso activado): la cámara publica y el procesador recibe **en la misma dirección**.

```text
[component_container-1] [INFO] [camera_sim]: camera_sim: 640x480 a 30.0 Hz en /image_raw (intra-proceso: sí)
[component_container-1] [INFO] [image_processor]: image_processor escuchando /image_raw (intra-proceso: sí)
[component_container-1] [INFO] [camera_sim]: Imagen #120 publicada desde la dirección 0x647a0cf04940
[component_container-1] [INFO] [image_processor]: Imagen #120 en 0x647a0cf04940 | brillo 119.0 | latencia media 0.176 ms, máx 0.281 ms
[component_container-1] [INFO] [camera_sim]: Imagen #150 publicada desde la dirección 0x647a0cf04940
[component_container-1] [INFO] [image_processor]: Imagen #150 en 0x647a0cf04940 | brillo 149.0 | latencia media 0.187 ms, máx 0.272 ms
```

Con `intra_process:=false` las direcciones ya no coinciden:

```text
[component_container-1] [INFO] [camera_sim]: Imagen #150 publicada desde la dirección 0x59fb0728b610
[component_container-1] [INFO] [image_processor]: Imagen #150 en 0x59fb0728b680 | brillo 149.0 | latencia media 0.281 ms, máx 0.457 ms
```

**Medidas reales** (640×480 a 30 Hz, tres ejecuciones de 20 s en el mismo PC; media de las latencias medias y peor máximo; compilación por defecto de `colcon`, sin optimizar; Cyclone DDS):

| Modo | Latencia media | Peor máximo | Direcciones iguales |
|---|---|---|---|
| C++, dos procesos | 0.96–1.19 ms | 4.8–5.4 ms | 0 |
| C++, un contenedor sin intra-proceso | 0.26–0.46 ms | 1.8–3.7 ms | 0 |
| C++, un contenedor con intra-proceso | **0.08–0.13 ms** | **0.26–0.41 ms** | 21/21 |
| Python, dos procesos | 2.5–5.2 ms | 7.8–9.9 ms | 0 |
| Python, un proceso (`camera_pipeline`) | 1.0–2.1 ms | 4.0–5.6 ms | 0 |

Las cifras dependen del equipo y de la carga, pero el orden se repite siempre: intra-proceso es unas 10 veces más rápido que dos procesos, y su peor caso es más estable. En el [ejercicio 2](#6-ejercicios) repites la medida con imágenes Full HD, donde la diferencia es mucho mayor.

### 3.3 Comparativa Python vs C++

| Aspecto | Python (`rclpy`) | C++ (`rclcpp`) |
|---|---|---|
| Componentes cargables | No existen | Biblioteca `SHARED` + `RCLCPP_COMPONENTS_REGISTER_NODE` |
| Varios nodos en un proceso | Sí: un executor con `add_node()` para cada uno | Sí: contenedor, o un executor en un `main` propio |
| Comunicación intra-proceso | No | `use_intra_process_comms(true)` + `unique_ptr` |
| Cargar o descargar en caliente | No | `ros2 component load` / `unload` |
| Launch | `Node(...)` para cada proceso | `ComposableNodeContainer` + `ComposableNode` |
| Mensaje recibido | Siempre una copia nueva (deserializada) | El mismo objeto (`UniquePtr`) con intra-proceso |
| Dirección de memoria del mensaje | `hex(id(msg))`, poco fiable: CPython reutiliza memoria | `msg.get()`, fiable mientras el mensaje vive |
| Rellenar la imagen | NumPy (`np.full(...).tobytes()`) | `std::vector::assign` |

## 4. Inspección y depuración

Con `composed.launch.py` en marcha, en otra terminal:

```bash
ros2 component list            # contenedores y componentes cargados (con su id)
ros2 node list                 # los componentes son nodos normales
ros2 node info /camera_sim     # publicadores, suscriptores, servicios
ros2 topic hz /image_raw       # ~30 Hz
ros2 run rqt_graph rqt_graph   # los dos nodos y el topic, como si fueran procesos separados
```

Salida real de `ros2 component list`:

```text
/camera_container
  1  /camera_sim
  2  /image_processor
```

![rqt_graph con camera_sim e image_processor dentro del contenedor](assets/2_7_rqt_graph_container.png)

Para saber si un nodo es un contenedor, mira sus servicios. Son servicios **ocultos** (empiezan por `_`), así que hay que pedirlos:

```bash
ros2 service list --include-hidden-services | grep _container
```

```text
/camera_container/_container/list_nodes
/camera_container/_container/load_node
/camera_container/_container/unload_node
```

Cosas que **no** verás: `rqt_graph` y `ros2 topic info` no distinguen el tráfico intra-proceso del normal. La única prueba directa es la dirección de memoria de los logs (o medir la latencia).

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `ros2 component load` responde `Failed to find class with the requested plugin name` | Falta `rclcpp_components_register_node` en CMake, o no has hecho `source install/setup.bash` tras compilar | Registra el componente y vuelve a cargar el entorno; comprueba con `ros2 component types` |
| `Failed to load library` al cargar | La biblioteca es `STATIC`, o no se instaló en `lib/` | `add_library(... SHARED ...)` e `install(TARGETS ... LIBRARY DESTINATION lib)` |
| Error de compilación en la fábrica del componente | El constructor no acepta `const rclcpp::NodeOptions &` | Añade ese constructor (`explicit`) y pásalo a `Node(nombre, options)` |
| Con intra-proceso activado, las direcciones siguen siendo distintas | Publicas por valor (`publish(*msg)`), o solo uno de los dos nodos tiene la opción | `publish(std::move(msg))` y `use_intra_process_comms` en **ambos** |
| `use_intra_process_comms` no tiene efecto desde el launch | Se pasó en `parameters=[...]` | Va en `extra_arguments=[{...}]` |
| Aviso de obsolescencia en la suscripción | Callback con `std::shared_ptr<Image>` a secas | `Image::UniquePtr`, `const Image &` o `shared_ptr<const Image>` |
| Un componente se cae y se lleva por delante a los demás | Comparten proceso | Separa los nodos poco fiables en otro contenedor o proceso |
| Un callback lento de un componente retrasa a los demás | `component_container` tiene un solo hilo | `component_container_mt` y callback groups ([2.5](2_5_executors.md)) |
| En Python las direcciones coinciden "por casualidad" | CPython reutiliza la memoria de objetos ya liberados | Mantén viva la referencia al mensaje publicado; recuerda que en rclpy siempre hay copia |
| Latencias peores de lo esperado | `colcon build` compila sin optimizar por defecto | Para medir rendimiento, `--cmake-args -DCMAKE_BUILD_TYPE=Release` |

## 6. Ejercicios

Las soluciones están en [soluciones/2_7_componentes.md](soluciones/2_7_componentes.md).

**Ejercicio 1: componer en tiempo de ejecución.** Sin escribir ningún launch, arranca un contenedor vacío con `ros2 run rclcpp_components component_container`. Desde otra terminal, carga en él `CameraSim` e `ImageProcessor` **con** intra-proceso, comprueba en los logs que las direcciones coinciden, lista los componentes y descarga la cámara. ¿Qué le pasa al procesador cuando la cámara desaparece?

<details><summary>Pista</summary>

`ros2 component load /ComponentManager <paquete> <clase> -e use_intra_process_comms:=true`. El contenedor arrancado con `ros2 run` se llama `/ComponentManager`. Para descargar: `ros2 component unload /ComponentManager <id>`, con el id que da `ros2 component list`.

</details>

[Ver solución](soluciones/2_7_componentes.md#ejercicio-1)

**Ejercicio 2: comparar latencias con imágenes grandes.** Repite las medidas de la [sección 3.2](#32-c) con imágenes de **1920×1080** (parámetros `width` y `height`) en los cinco modos: C++ en dos procesos, C++ en un contenedor sin y con intra-proceso, Python en dos procesos y Python en un proceso. Haz una tabla con la latencia media y la peor. ¿Qué modo empeora más al crecer la imagen? ¿Por qué?

<details><summary>Pista</summary>

Los launch del módulo no tienen argumentos para el tamaño: usa `ros2 run ... --ros-args -p width:=1920 -p height:=1080` para los procesos separados y `ros2 component load ... -p width:=1920 -p height:=1080 -e use_intra_process_comms:=true` para el contenedor. Deja cada modo unos 15 s y descarta el primer informe (incluye el arranque).

</details>

[Ver solución](soluciones/2_7_componentes.md#ejercicio-2)

**Ejercicio 3 (reto abierto): una cadena de tres etapas sin copias.** Escribe un tercer componente, `image_flipper`, que se suscriba a `image_raw`, voltee la imagen verticalmente y la publique en `image_flipped`, y un launch que cargue cámara → volteo → procesado en el mismo contenedor (el procesador, remapeado a `image_flipped`). Consigue que la **misma** imagen recorra las tres etapas sin copiarse. Haz también la versión Python (tres nodos en un proceso). Ideas para ir más allá: medir el coste del volteo, probar `component_container_mt`, o publicar a la vez a dos suscriptores y ver qué pasa con las direcciones.

<details><summary>Pista</summary>

El volteador recibe un `UniquePtr`, puede modificar `msg->data` **en el sitio** (intercambiando filas) y reenviarlo con `publish(std::move(msg))`. No toques el sello de tiempo: así el procesador mide la latencia de toda la cadena. En Python, para remapear solo un nodo de un proceso, el remapeo admite prefijo de nodo: `image_processor:image_raw:=image_flipped`.

</details>

[Ver solución](soluciones/2_7_componentes.md#ejercicio-3)

## 7. Resumen

- Un **componente** es un nodo C++ compilado como biblioteca compartida: constructor con `NodeOptions`, `RCLCPP_COMPONENTS_REGISTER_NODE` y `rclcpp_components_register_node` en CMake.
- Un **contenedor** (`component_container`) carga componentes desde un launch (`ComposableNodeContainer`) o en caliente (`ros2 component load`).
- Compartir proceso ya ahorra latencia, pero las **cero copias** exigen `use_intra_process_comms`, publicar un `unique_ptr` con `std::move` y suscribirse con `UniquePtr`.
- La prueba: la misma dirección de memoria al publicar y al recibir, y latencias unas 10 veces menores.
- El topic sigue siendo visible para otros procesos: la composición no cambia la arquitectura del grafo.
- Si un componente se cae, se cae todo el contenedor: compón solo lo que tiene sentido que viva junto.
- rclpy no tiene componentes ni intra-proceso; varios nodos en un executor es lo más parecido.

## 8. Para saber más

- [Composición (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html)
- [Escribir un nodo componible](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Writing-a-Composable-Node.html)
- [Componer nodos en un proceso](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Composition.html)
- [Comunicación intra-proceso](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/intra-process/Intra-Process-Communication.html)
- [Lanzar nodos componibles](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Launching-composable-nodes.html)
- [Executors](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/About-Executors/About-Executors.html)
- [rclcpp_components (código fuente, rama rolling)](https://github.com/ros2/rclcpp/tree/rolling/rclcpp_components)

[⬅ Anterior](2_6_lifecycle.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](2_8_testing.md)
