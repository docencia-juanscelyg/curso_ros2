# 3.7 Percepción

[⬅ Anterior](3_6_ros2_control.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_8_moveit2.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 Imágenes: `sensor_msgs/Image`, cv_bridge e image_transport](#21-imágenes-sensor_msgsimage-cv_bridge-e-image_transport)
  - [2.2 Nubes de puntos: `sensor_msgs/PointCloud2` y PCL](#22-nubes-de-puntos-sensor_msgspointcloud2-y-pcl)
  - [2.3 Resultados: `vision_msgs`](#23-resultados-vision_msgs)
  - [2.4 La cámara RGB-D del robot del curso](#24-la-cámara-rgb-d-del-robot-del-curso)
  - [2.5 Cuándo usar cada herramienta](#25-cuándo-usar-cada-herramienta)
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

- Convertir imágenes de ROS 2 a OpenCV y de vuelta con [cv_bridge](https://index.ros.org/p/cv_bridge/), y explicar para qué sirve [image_transport](https://index.ros.org/p/image_transport/).
- Leer, filtrar y publicar nubes de puntos (`sensor_msgs/PointCloud2`) con numpy en Python y con [PCL](https://pointclouds.org/) en C++.
- Publicar los resultados de un detector con los mensajes estándar de [`vision_msgs`](https://index.ros.org/p/vision_msgs/), conservando el `header` del sensor.
- Añadir una cámara RGB-D al robot simulado y montar una cadena de percepción (imagen → detección, nube → nube filtrada → obstáculo más cercano).
- Integrar un detector de *deep learning* con el módulo DNN de OpenCV sin cambiar la interfaz del resto del sistema.

## 1. El problema

El robot del curso ya tiene una cámara y quieres que reconozca objetos y que no choque con lo que el láser no ve (una mesa, un escalón). Los datos llegan como mensajes de ROS 2 —una matriz de bytes con un `encoding`, una nube binaria con campos—, pero todas las herramientas de visión (OpenCV, PCL, redes neuronales) trabajan con sus propios tipos. Si cada nodo hace la conversión a su manera, publica sus resultados en un mensaje inventado y pierde la marca de tiempo y el *frame* del sensor, el resto del sistema no puede usar esos resultados: no sabe de qué imagen vienen, en qué sistema de referencia están ni cómo leerlos.

```mermaid
flowchart LR
    CAM[("Cámara")] --> IMG(["/camera/image_raw<br/>bytes + encoding"])
    IMG --> D1["detector A<br/>conversión propia (¿RGB o BGR?)"]
    IMG --> D2["detector B<br/>otra conversión"]
    D1 --> M1(["/objetos_a<br/>std_msgs/String"])
    D2 --> M2(["/caja_b<br/>mensaje inventado, sin header"])
    M1 --> NAV["navegación<br/>¿de qué imagen? ¿en qué frame?"]
    M2 --> NAV
    class CAM hw
    class IMG topic
    class D1,D2 rosnode
    class M1,M2,NAV bad
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

ROS 2 resuelve la percepción con un conjunto de piezas estándar: **mensajes comunes** para los datos del sensor (`sensor_msgs/Image`, `sensor_msgs/PointCloud2`, `sensor_msgs/CameraInfo`) y para los resultados ([`vision_msgs`](https://index.ros.org/p/vision_msgs/)), **puentes** a las bibliotecas de visión (cv_bridge para OpenCV, `pcl_conversions` para PCL, `sensor_msgs_py` para numpy) y **transportes** para mover imágenes de forma eficiente (image_transport). Cada nodo hace una sola cosa y copia el `header` del sensor a su salida.

```mermaid
flowchart LR
    subgraph SIM["Gazebo: cámaras del robot"]
        C1[("camera<br/>640x480, 15 Hz")]
        C2[("depth_camera<br/>RGB-D 320x240, 10 Hz")]
    end
    C1 --> IMG(["/camera/image_raw"])
    C2 --> PTS(["/depth_camera/points"])
    IMG --> IP["image_processor<br/>cv_bridge + OpenCV"]
    IP --> DET(["/detections<br/>vision_msgs/Detection2DArray"])
    IP --> DBG(["/image_processor/debug_image"])
    PTS --> CF["cloud_filter<br/>numpy / PCL"]
    CF --> PF(["/depth_camera/points_filtered"])
    PF --> NO["nearest_obstacle<br/>(ejercicio 2)"]
    NO --> OBS(["/nearest_obstacle<br/>PointStamped"])
    class C1,C2 hw
    class IMG,PTS,DET,DBG,PF,OBS topic
    class IP,CF,NO rosnode
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

### 2.1 Imágenes: `sensor_msgs/Image`, cv_bridge e image_transport

Un [`sensor_msgs/Image`](https://docs.ros.org/en/rolling/p/sensor_msgs/msg/Image.html) es un `header` (instante y *frame* óptico de la cámara), el tamaño, un `encoding` (`rgb8`, `bgr8`, `mono8`, `32FC1` para profundidad…) y los bytes. **cv_bridge** lo convierte en una matriz de OpenCV (un `numpy.ndarray` en Python, un `cv::Mat` en C++) y al revés, haciendo la conversión de color si se le pide:

```python
frame = bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')   # Image -> numpy (BGR)
out = bridge.cv2_to_imgmsg(frame, encoding='bgr8')           # numpy -> Image
```

**image_transport** es una capa sobre los topics de imagen: un publicador de image_transport publica la imagen en el topic base (*raw*) y, además, en un subtopic por cada *plugin* de transporte instalado (`.../compressed` con JPEG o PNG, `.../theora`, `.../zstd`…). Un suscriptor elige el transporte y recibe siempre un `sensor_msgs/Image` ya descomprimido. Así, una imagen que viaja por WiFi puede ir comprimida sin cambiar el código del nodo. En este módulo se usa desde C++; los *plugins* adicionales los instala el paquete [`image_transport_plugins`](https://github.com/ros-perception/image_transport_plugins).

```mermaid
flowchart LR
    P["image_transport::Publisher<br/>~/debug_image"] --> R(["/image_processor/debug_image<br/>(raw)"])
    P --> C(["/image_processor/debug_image/compressed<br/>(plugin compressed)"])
    R --> S1["suscriptor 'raw'<br/>mismo equipo"]
    C --> S2["suscriptor 'compressed'<br/>por WiFi: recibe un Image ya descomprimido"]
    class P,S1,S2 rosnode
    class R,C topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

### 2.2 Nubes de puntos: `sensor_msgs/PointCloud2` y PCL

Un [`sensor_msgs/PointCloud2`](https://docs.ros.org/en/rolling/p/sensor_msgs/msg/PointCloud2.html) es un bloque binario con una lista de **campos** (`x`, `y`, `z`, `rgb`, `intensity`…), cada uno con su tipo y su desplazamiento dentro de cada punto (`point_step` bytes). Una nube «organizada» conserva la forma de la imagen (`width` x `height`) y marca con NaN los píxeles sin profundidad.

- En **Python**, [`sensor_msgs_py.point_cloud2`](https://index.ros.org/p/sensor_msgs_py/) convierte la nube en un `numpy.ndarray` (`read_points_numpy`) y crea nubes nuevas (`create_cloud_xyz32`). Con numpy se filtra sin bucles de Python.
- En **C++**, [`pcl_conversions`](https://index.ros.org/p/pcl_conversions/) pasa la nube a `pcl::PointCloud<pcl::PointXYZ>` (`pcl::fromROSMsg`) y de vuelta (`pcl::toROSMsg`), y PCL aporta los filtros (rejilla de vóxeles, recorte, eliminación de *outliers*, segmentación de planos…). Para solo leer campos, `sensor_msgs::PointCloud2ConstIterator` basta y no necesita PCL.

Dos operaciones básicas reducen una nube de decenas de miles de puntos a unos cientos, útiles para decidir:

1. **Recorte** (*crop*): quitar los puntos inválidos, los demasiado lejanos o cercanos y el suelo.
2. **Rejilla de vóxeles** (*voxel grid*): dividir el espacio en cubos de lado fijo y sustituir los puntos de cada cubo por su centroide ([tutorial de PCL](https://pointclouds.org/documentation/tutorials/voxel_grid.html)).

### 2.3 Resultados: `vision_msgs`

`vision_msgs` define los mensajes de salida de un detector: `Detection2D`/`Detection2DArray` (cajas en píxeles), `Detection3D`/`Detection3DArray` (cajas en el espacio) y `Classification`. Cada detección lleva su `header`, una caja (`bbox.center.position.x/y`, `bbox.size_x/y`) y una lista de hipótesis (`results[].hypothesis.class_id` y `score`). Si dos detectores distintos —un umbral de color y una red neuronal— publican el mismo mensaje en el mismo topic, el nodo que los consume no cambia.

### 2.4 La cámara RGB-D del robot del curso

Para este módulo el robot del curso tiene una **cámara RGB-D opcional**: el argumento `use_depth_camera:=true` de `curso_robot_gazebo/sim.launch.py` añade al URDF el link `depth_camera_link` (y su *frame* óptico `depth_camera_optical_link`), el sensor `rgbd_camera` de Gazebo y su puente (`config/bridge_depth_camera.yaml`):

| Topic | Tipo | Contenido |
|---|---|---|
| `/depth_camera/image` | `sensor_msgs/Image` (`rgb8`) | Imagen en color, 320x240, 10 Hz |
| `/depth_camera/depth_image` | `sensor_msgs/Image` (`32FC1`) | Profundidad en metros por píxel |
| `/depth_camera/points` | `sensor_msgs/PointCloud2` | 76 800 puntos (x, y, z, rgb) en `depth_camera_link` |
| `/depth_camera/camera_info` | `sensor_msgs/CameraInfo` | Parámetros intrínsecos |

La cámara está a 0.165 m del suelo, mirando al frente (TF `base_footprint → depth_camera_link` = [0.225, 0.000, 0.165]).

> **Nota de Rolling (Gazebo Rotary):** el sistema de sensores de Gazebo calcula la nube de `rgbd_camera` en la convención del **link** (X hacia delante, Z hacia arriba), no en la convención óptica de ROS (Z hacia delante), aunque al sensor se le indique el *frame* óptico. Si se publicara con `frame_id` = `depth_camera_optical_link`, RViz y TF2 colocarían la nube girada 90°. Por eso el xacro declara `<frame_id>depth_camera_link</frame_id>`: se comprobó midiendo la nube (el suelo aparece en z = -0.16 m, a la altura de la cámara). Las **imágenes** sí siguen la convención óptica. Si necesitas una nube en el *frame* óptico, genera la nube a partir de `depth_image` y `camera_info` con [`depth_image_proc`](https://index.ros.org/p/depth_image_proc/) (disponible en apt para Rolling; resuélvelo con rosdep).

### 2.5 Cuándo usar cada herramienta

| Necesidad | Herramienta |
|---|---|
| Procesar imágenes con OpenCV | cv_bridge |
| Mover imágenes por una red lenta o grabarlas comprimidas | image_transport + `image_transport_plugins` |
| Filtros sencillos de nubes (recorte, vóxeles) en Python | numpy + `sensor_msgs_py` |
| Filtros, segmentación o registro de nubes en C++ | PCL + `pcl_conversions` |
| Solo leer unos campos de una nube en C++ | `sensor_msgs::PointCloud2ConstIterator` |
| Convertir profundidad a nube, rectificar imágenes | `depth_image_proc`, `image_proc` (nodos ya hechos: no los reescribas) |
| Publicar detecciones | `vision_msgs` |

No escribas un nodo de percepción si el dato que necesitas ya lo da un sensor más simple: para no chocar en un plano, el láser suele bastar; la nube de la cámara aporta lo que está fuera de su plano (mesas, escalones).

## 3. Ejemplo guiado

Dos nodos con el mismo comportamiento en los dos lenguajes:

- **`image_processor`**: se suscribe a `/camera/image_raw`, segmenta un color en HSV (por defecto, el cilindro verde del mundo), publica la caja más grande en `/detections` (`Detection2DArray`) y la imagen con la caja dibujada en `/image_processor/debug_image`. Parámetros: `hsv_low`, `hsv_high`, `min_area`, `label`.
- **`cloud_filter`**: se suscribe a `/depth_camera/points`, recorta (0.2–3.0 m y `z >= -0.12` m, es decir, sin suelo) y reduce con vóxeles de 0.05 m; publica en `/depth_camera/points_filtered`. Parámetros: `min_range`, `max_range`, `min_z`, `voxel_size`.

Un launch arranca la simulación con la cámara RGB-D (el robot en (-3, 0) mirando al cilindro verde) y los dos nodos.

### 3.1 Python

```text
m3_7_perception_py/
├── package.xml
├── setup.py  setup.cfg  resource/
├── m3_7_perception_py/
│   ├── image_processor.py       # nodo image_processor (cv_bridge + OpenCV)
│   └── cloud_filter.py          # nodo cloud_filter (sensor_msgs_py + numpy)
├── launch/perception_sim.launch.py
├── rviz/perception.rviz
└── test/
```

**De la imagen a la detección** ([`image_processor.py`](../../ros2_ws/src/m3_7_perception_py/m3_7_perception_py/image_processor.py)). El procesado está en una función pura, sin ROS, que se puede probar con una imagen sintética:

```python
def largest_blob(bgr, hsv_low, hsv_high, min_area):
    # HSV separa el tono de la iluminación: el verde sigue siendo verde con
    # más o menos luz. ERROR TÍPICO: en OpenCV, H va de 0 a 179 (grados / 2).
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, hsv_low, hsv_high)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    ...
    return x, y, w, h, area
```

El callback convierte, detecta y publica, **copiando el `header`** de la imagen:

```python
def image_callback(self, msg: Image) -> None:
    # Gazebo publica rgb8; OpenCV trabaja en BGR: cv_bridge convierte.
    frame = self.bridge_.imgmsg_to_cv2(msg, desired_encoding='bgr8')
    blob = largest_blob(frame, self.hsv_low_, self.hsv_high_, self.min_area_)
    detections = Detection2DArray()
    detections.header = msg.header              # mismo instante y mismo frame
    if blob is not None:
        x, y, w, h, area = blob
        det = Detection2D()
        det.header = msg.header
        det.bbox.center.position.x = x + w / 2.0
        det.bbox.center.position.y = y + h / 2.0
        det.bbox.size_x, det.bbox.size_y = float(w), float(h)
        hyp = ObjectHypothesisWithPose()
        hyp.hypothesis.class_id = self.label_
        hyp.hypothesis.score = 1.0               # un umbral no da probabilidad
        det.results.append(hyp)
        detections.detections.append(det)
    self.detections_pub_.publish(detections)
    # La imagen de depuración solo se convierte si alguien la mira.
    if self.debug_pub_.get_subscription_count() > 0:
        ...
```

**Filtrar la nube** ([`cloud_filter.py`](../../ros2_ws/src/m3_7_perception_py/m3_7_perception_py/cloud_filter.py)), vectorizado con numpy:

```python
def filter_points(points, min_range, max_range, min_z, voxel_size):
    points = points[np.isfinite(points).all(axis=1)]          # fuera NaN
    dist = np.linalg.norm(points, axis=1)
    keep = (dist >= min_range) & (dist <= max_range) & (points[:, 2] >= min_z)
    points = points[keep]
    keys = np.floor(points / voxel_size).astype(np.int64)    # vóxel de cada punto
    _, inverse, counts = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    sums = np.zeros((counts.shape[0], 3))
    np.add.at(sums, inverse.reshape(-1), points)
    return (sums / counts[:, None]).astype(np.float32)        # centroides

def cloud_callback(self, msg: PointCloud2) -> None:
    # ERROR TÍPICO: read_points() + bucle for: con 77 000 puntos a 10 Hz no da abasto.
    points = point_cloud2.read_points_numpy(msg, field_names=('x', 'y', 'z'))
    filtered = filter_points(points, ...)
    self.pub_.publish(point_cloud2.create_cloud_xyz32(msg.header, filtered.tolist()))
```

Las dos suscripciones usan `qos_profile_sensor_data` (*best effort*): una imagen o una nube perdida no se reenvía, llega otra enseguida.

Dependencias en `package.xml` (todas por rosdep; `python3-opencv` y `python3-numpy` son claves de rosdep que se resuelven a paquetes de apt):

```xml
<depend>rclpy</depend>
<depend>sensor_msgs</depend>
<depend>sensor_msgs_py</depend>
<depend>vision_msgs</depend>
<depend>cv_bridge</depend>
<depend>python3-opencv</depend>
<depend>python3-numpy</depend>
<exec_depend>curso_robot_gazebo</exec_depend>   <!-- la simulación del launch -->
```

> **Nota:** la versión Python publica y se suscribe a las imágenes con rclpy (transporte *raw*), sin image_transport. Existe el paquete `image_transport_py` para Rolling ([index.ros.org](https://index.ros.org/p/image_transport_py/)), pero no estaba instalado en el equipo de referencia y no se ha probado en este curso.

Compilar y ejecutar:

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-up-to m3_7_perception_py
source install/setup.bash
ros2 launch m3_7_perception_py perception_sim.launch.py            # con la ventana de Gazebo
ros2 launch m3_7_perception_py perception_sim.launch.py gui:=false rviz:=true
```

Salida real (fragmento, sin marcas de tiempo):

```text
[cloud_filter-7] [INFO] [cloud_filter]: cloud_filter listo: 0.20-3.00 m, z >= -0.12 m, vóxel 0.05 m
[image_processor-6] [INFO] [image_processor]: image_processor listo: busca green_cylinder (HSV [45, 80, 40] - [85, 255, 255])
[image_processor-6] [INFO] [image_processor]: green_cylinder en (320, 192) px, caja 166x193, área 30924 px²
[cloud_filter-7] [INFO] [cloud_filter]: Nube: 76800 puntos -> 228 tras el filtro
[image_processor-6] [INFO] [image_processor]: green_cylinder en (320, 185) px, caja 166x194, área 30952 px²
```

El cilindro aparece centrado en la imagen de 640x480, y de los 76 800 puntos de la nube quedan 228 centroides: el cilindro y la pared del fondo, sin suelo.

![RViz con la imagen de depuración, la nube completa y la nube filtrada](assets/3_7_perception_rviz.png)

### 3.2 C++

```text
m3_7_perception_cpp/
├── CMakeLists.txt
├── package.xml
├── src/
│   ├── image_processor.cpp      # cv_bridge + OpenCV + image_transport
│   └── cloud_filter.cpp         # pcl_conversions + PCL (VoxelGrid)
├── launch/perception_sim.launch.py
└── rviz/perception.rviz
```

**image_transport y cv_bridge** ([`image_processor.cpp`](../../ros2_ws/src/m3_7_perception_cpp/src/image_processor.cpp)):

```cpp
// Suscriptor de image_transport: recibe el NOMBRE BASE y el transporte. Con
// "compressed" se suscribiría a /camera/image_raw/compressed y descomprimiría.
// Lambda en lugar de std::bind: el compilador comprueba la firma del callback.
image_sub_ = image_transport::create_subscription(
  *this, "/camera/image_raw",
  [this](const sensor_msgs::msg::Image::ConstSharedPtr & msg) {on_image(msg);},
  "raw", rclcpp::SensorDataQoS());
// Publicador de image_transport: ~/debug_image y una variante por plugin.
debug_pub_ = image_transport::create_publisher(*this, "~/debug_image", rclcpp::SensorDataQoS());
...
void on_image(const sensor_msgs::msg::Image::ConstSharedPtr & msg)
{
  cv_bridge::CvImagePtr cv_ptr;
  try {
    // toCvCopy: copia propia (la vamos a dibujar); toCvShare evitaría la copia
    // si solo se leyera la imagen.
    cv_ptr = cv_bridge::toCvCopy(msg, "bgr8");
  } catch (const cv_bridge::Exception & e) { ... }
  ...
  if (debug_pub_.getNumSubscribers() > 0) {
    debug_pub_.publish(cv_ptr->toImageMsg());   // header copiado por cv_bridge
  }
}
```

**PCL** ([`cloud_filter.cpp`](../../ros2_ws/src/m3_7_perception_cpp/src/cloud_filter.cpp)):

```cpp
// pcl::PointCloud<T>::Ptr es un std::shared_ptr: los filtros de PCL lo
// reciben así para no copiar la nube.
auto input = std::make_shared<pcl::PointCloud<pcl::PointXYZ>>();
pcl::fromROSMsg(msg, *input);                       // PointCloud2 -> PCL (x, y, z)
auto cropped = std::make_shared<pcl::PointCloud<pcl::PointXYZ>>();
for (const auto & p : input->points) { /* NaN, distancia y altura */ }
pcl::VoxelGrid<pcl::PointXYZ> voxel;
voxel.setInputCloud(cropped);
voxel.setLeafSize(leaf, leaf, leaf);
voxel.filter(output);
pcl::toROSMsg(output, out_msg);
out_msg.header = msg.header;                        // mismo frame y mismo instante
```

**CMake.** OpenCV y PCL no son paquetes de ROS: exportan sus propias variables de CMake. Fragmento de [`CMakeLists.txt`](../../ros2_ws/src/m3_7_perception_cpp/CMakeLists.txt):

```cmake
find_package(cv_bridge REQUIRED)
find_package(image_transport REQUIRED)
find_package(pcl_conversions REQUIRED)
find_package(OpenCV REQUIRED COMPONENTS core imgproc)
find_package(jsoncpp CONFIG REQUIRED)                # ver la nota de abajo
find_package(PCL REQUIRED COMPONENTS common filters)

target_link_libraries(image_processor
  ${rclcpp_TARGETS} ${sensor_msgs_TARGETS} ${vision_msgs_TARGETS}
  cv_bridge::cv_bridge image_transport::image_transport ${OpenCV_LIBS})
target_include_directories(cloud_filter SYSTEM PRIVATE ${PCL_INCLUDE_DIRS})
target_link_libraries(cloud_filter
  ${rclcpp_TARGETS} ${sensor_msgs_TARGETS} ${pcl_conversions_TARGETS} ${PCL_LIBRARIES})
```

> **Nota de Rolling (Ubuntu 26.04):** PCL carga VTK, y la configuración de CMake de VTK necesita el *target* `JsonCpp::JsonCpp`. Si no se busca antes `jsoncpp`, la configuración falla con `The link interface of target "VTK::jsoncpp" contains: JsonCpp::JsonCpp but the target was not found`. La solución es `find_package(jsoncpp CONFIG REQUIRED)` antes de `find_package(PCL ...)` y la dependencia `<build_depend>libjsoncpp-dev</build_depend>`, que rosdep resuelve. `SYSTEM` en los *includes* de PCL evita que sus avisos internos aparezcan como avisos de nuestro código.

En `package.xml`, las bibliotecas del sistema también son claves de rosdep: `<depend>libopencv-dev</depend>`, `<depend>libpcl-all-dev</depend>` y `<build_depend>libjsoncpp-dev</build_depend>`.

Compilar y ejecutar:

```bash
colcon build --symlink-install --packages-up-to m3_7_perception_cpp \
  --cmake-args -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
source install/setup.bash
ros2 launch m3_7_perception_cpp perception_sim.launch.py gui:=false
```

Salida real (fragmento):

```text
[cloud_filter-7] [INFO] [cloud_filter]: cloud_filter listo: 0.20-3.00 m, z >= -0.12 m, vóxel 0.05 m
[image_processor-6] [INFO] [image_processor]: image_processor listo: busca green_cylinder (HSV [45, 80, 40] - [85, 255, 255])
[image_processor-6] [INFO] [image_processor]: green_cylinder en (320, 185) px, caja 166x194, área 30952 px²
[cloud_filter-7] [INFO] [cloud_filter]: Nube: 76800 puntos -> 228 tras el filtro
```

La detección y la nube filtrada coinciden con las de Python. En la ejecución de Python, la primera detección salió unos píxeles más abajo, (320, 192), y las 16 siguientes, en (320, 185), igual que en C++.

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Imagen ↔ OpenCV | `CvBridge().imgmsg_to_cv2(msg, 'bgr8')` → `numpy.ndarray` | `cv_bridge::toCvCopy(msg, "bgr8")` → `CvImagePtr` con `cv::Mat` |
| Transporte de imágenes | Topics de rclpy (solo *raw*) | `image_transport` (raw + `compressed` y otros *plugins*) |
| Nube ↔ biblioteca | `sensor_msgs_py.point_cloud2.read_points_numpy` | `pcl::fromROSMsg` / `pcl::toROSMsg` |
| Rejilla de vóxeles | numpy (`np.unique` + `np.add.at`) | `pcl::VoxelGrid` |
| Dependencias de sistema | `python3-opencv`, `python3-numpy` | `libopencv-dev`, `libpcl-all-dev`, `libjsoncpp-dev` |
| Cuándo elegirlo | Prototipos, redes neuronales (ecosistema Python) | Nubes grandes, algoritmos de PCL, baja latencia, composición sin copias ([módulo 2.7](../fase2_intermedio/2_7_componentes.md)) |

## 4. Inspección y depuración

Con `perception_sim.launch.py` en marcha (salida real):

```text
$ ros2 topic list | grep -E "camera|detect|image_processor"
/camera/camera_info
/camera/image_raw
/depth_camera/camera_info
/depth_camera/depth_image
/depth_camera/image
/depth_camera/points
/depth_camera/points_filtered
/detections
/image_processor/debug_image
/image_processor/debug_image/compressed
```

`/image_processor/debug_image/compressed` solo aparece con la versión C++: es el *plugin* `compressed` de image_transport. En el equipo de referencia lo aporta el paquete `compressed_image_transport`, ya instalado como dependencia de otros paquetes; el metapaquete `image_transport_plugins` (declarado en `package.xml`, lo instala rosdep) añade el resto de transportes (`theora`, `zstd`…).

Una detección completa (`ros2 topic echo --once /detections`, recortada):

```text
header:
  stamp:
    sec: 14
    nanosec: 800000000
  frame_id: camera_optical_link
detections:
- header: ...
  results:
  - hypothesis:
      class_id: green_cylinder
      score: 1.0
  bbox:
    center:
      position:
        x: 320.0
        y: 185.0
      theta: 0.0
    size_x: 166.0
    size_y: 194.0
```

Otras comprobaciones útiles:

| Orden | Qué muestra |
|---|---|
| `ros2 topic hz /camera/image_raw` y `ros2 topic hz /detections` | 15 Hz los dos: el detector va al ritmo de la cámara |
| `ros2 topic echo --once /depth_camera/points --field header` | `frame_id: depth_camera_link` |
| `ros2 topic echo --once /depth_camera/points_filtered --field width` | 228 puntos tras el filtro |
| `ros2 run rqt_image_view rqt_image_view /image_processor/debug_image` | La imagen con la caja dibujada |
| RViz: *PointCloud2* con *Reliability Policy* = *Best Effort* | Las nubes; con *Reliable* no se ve nada (módulo 2.4) |

![rqt_image_view con la imagen de depuración del detector](assets/3_7_rqt_image_view.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| Los colores salen cambiados (rojo ↔ azul) y el umbral no detecta nada | Se trató una imagen `rgb8` como BGR (`passthrough`) | Pide `desired_encoding='bgr8'` a cv_bridge |
| El umbral HSV de un tutorial no funciona | En OpenCV, H va de 0 a 179 (no 0–360) y S y V de 0 a 255 | Divide el tono en grados entre 2 |
| No llega ninguna imagen ni nube al nodo, sin errores | Suscriptor *reliable* y publicador *best effort* | `qos_profile_sensor_data` / `rclcpp::SensorDataQoS()` en el suscriptor |
| La nube aparece girada 90° en RViz | `frame_id` óptico en una nube calculada en convención de link | Usa el *frame* del link (ver la nota de la sección 2.4) |
| El nodo de nubes en Python consume el 100 % de la CPU | `read_points()` y un bucle `for` por punto | `read_points_numpy` y operaciones vectorizadas |
| PCL: `Leaf size is too small for the input dataset` y no filtra | Vóxel demasiado pequeño para el tamaño de la nube | Aumenta `voxel_size` o recorta antes |
| CMake: `JsonCpp::JsonCpp but the target was not found` | VTK (dependencia de PCL) necesita jsoncpp | `find_package(jsoncpp CONFIG REQUIRED)` antes de PCL |
| La detección no se puede asociar a su imagen | El nodo creó un `header` nuevo (con `now()`) | Copia el `header` del mensaje de entrada |
| Un obstáculo muy cercano «desaparece» de la nube filtrada | Está por debajo de `min_range` | Ajusta `min_range` a la distancia mínima de la cámara (0.1 m en el curso) |

## 6. Ejercicios

**Ejercicio 1 — Detectar otro objeto cambiando solo parámetros.** Sin tocar el código, haz que `image_processor` detecte la caja naranja `box_a` del mundo (en (-2.5, 2.0), color RGB (0.80, 0.30, 0.10)) con la etiqueta `orange_box`. Coloca el robot para que la vea.

<details><summary>Pista</summary>

Convierte el color a HSV de OpenCV: el tono del naranja está entre 0 y 20 (en la escala 0–179). Cuidado con el cilindro amarillo `cylinder_b`, cuyo tono está cerca. Para orientar el robot, `sim.launch.py` acepta `x`, `y` y `yaw`: desde (-3, 0), la caja está en la dirección `atan2(2.0, 0.5)`.

</details>

[Ver solución](soluciones/3_7_percepcion.md#ejercicio-1)

**Ejercicio 2 — Obstáculo más cercano.** Escribe un nodo `nearest_obstacle` (Python y C++) que se suscriba a `/depth_camera/points_filtered`, busque el punto con menor distancia horizontal a la cámara y lo publique en `/nearest_obstacle` (`geometry_msgs/msg/PointStamped`). Si está a menos de `warning_distance` (0.5 m), debe avisar con un `WARN`. Pruébalo acercando el robot al cilindro.

<details><summary>Pista</summary>

En Python, `read_points_numpy` + `np.hypot(x, y)` + `np.argmin`. En C++ no hace falta PCL: tres `sensor_msgs::PointCloud2ConstIterator<float>` (uno por campo) que avanzan juntos. Copia el `header` de la nube al `PointStamped`.

</details>

[Ver solución](soluciones/3_7_percepcion.md#ejercicio-2)

**Ejercicio 3 (reto abierto) — Un detector de *deep learning*.** Sustituye el umbral de color por una red neuronal ejecutada con el módulo DNN de OpenCV (sin instalar nada con pip: `python3-opencv` y `libopencv-dev` ya lo incluyen), manteniendo la salida en `/detections` con `Detection2DArray`, la clase en `class_id` y la confianza en `score`.

<details><summary>Pista</summary>

El [*model zoo* de OpenCV](https://github.com/opencv/opencv_zoo) ofrece modelos ONNX listos para `cv2.dnn.readNetFromONNX` (por ejemplo, YOLOX). El modelo es un archivo de datos: descárgalo una vez, no lo metas en el repositorio. Ojo: estos modelos reconocen las clases de COCO (personas, sillas, botellas…), que no aparecen en el mundo del curso.

</details>

[Ver solución](soluciones/3_7_percepcion.md#ejercicio-3)

## 7. Resumen

- Las imágenes viajan como `sensor_msgs/Image` y las nubes como `sensor_msgs/PointCloud2`; cv_bridge, `sensor_msgs_py` y `pcl_conversions` las convierten a OpenCV, numpy y PCL.
- image_transport publica cada imagen en varios transportes (*raw*, `compressed`…) sin cambiar el código del nodo.
- Recorte + rejilla de vóxeles reducen una nube de 76 800 puntos a unos cientos útiles para decidir.
- Los resultados se publican con `vision_msgs` y con el `header` del sensor: así se sabe de qué instante y de qué *frame* son.
- Los datos de sensor usan QoS *best effort*: los suscriptores deben ser compatibles.
- La cámara RGB-D del robot se activa con `use_depth_camera:=true`; su nube está en `depth_camera_link` por la convención del sensor de Gazebo.
- Un detector de *deep learning* encaja sin cambiar el resto del sistema si publica la misma interfaz.

## 8. Para saber más

- [cv_bridge (código y tutoriales)](https://github.com/ros-perception/vision_opencv/tree/rolling/cv_bridge)
- [image_common: image_transport y camera_info_manager](https://github.com/ros-perception/image_common)
- [image_transport_plugins](https://github.com/ros-perception/image_transport_plugins)
- [sensor_msgs: Image](https://docs.ros.org/en/rolling/p/sensor_msgs/msg/Image.html) y [PointCloud2](https://docs.ros.org/en/rolling/p/sensor_msgs/msg/PointCloud2.html)
- [sensor_msgs_py en index.ros.org](https://index.ros.org/p/sensor_msgs_py/)
- [vision_msgs](https://github.com/ros-perception/vision_msgs)
- [perception_pcl (pcl_conversions, pcl_ros)](https://github.com/ros-perception/perception_pcl)
- [PCL: tutorial de la rejilla de vóxeles](https://pointclouds.org/documentation/tutorials/voxel_grid.html)
- [Sensores en Gazebo](https://gazebosim.org/docs/latest/sensors/)
- [depth_image_proc en index.ros.org](https://index.ros.org/p/depth_image_proc/)
- [OpenCV model zoo](https://github.com/opencv/opencv_zoo)

[⬅ Anterior](3_6_ros2_control.md) | [🏠 Índice](../../README.md) | [📂 Fase 3](README.md) | [Siguiente ➡](3_8_moveit2.md)
