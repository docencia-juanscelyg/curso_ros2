# Soluciones · 3.7 Percepción

[⬅ Volver al módulo 3.7](../3_7_percepcion.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Detectar la caja naranja cambiando solo parámetros.**

**1. El color en HSV de OpenCV.** La caja es RGB (0.80, 0.30, 0.10). El tono se calcula con el máximo (R = 0.80) y el mínimo (B = 0.10): `H = 60° · (G − B) / (max − min) = 60° · 0.20 / 0.70 ≈ 17°`, que en la escala de OpenCV (grados / 2) es **≈ 9**. La saturación es alta (`(max − min) / max ≈ 0.88`, unos 224 de 255). El cilindro amarillo `cylinder_b` (0.85, 0.70, 0.10) tiene H ≈ 48° → 24, así que un rango de tono de 0 a 15 separa los dos. Con sombras, S y V bajan: se dejan márgenes amplios.

| Parámetro | Valor |
|---|---|
| `hsv_low` | `[0, 120, 50]` |
| `hsv_high` | `[15, 255, 255]` |
| `label` | `orange_box` |

**2. Colocar el robot.** Desde (-3, 0), la caja (-2.5, 2.0) está en la dirección `atan2(2.0, 0.5) ≈ 1.326` rad.

**3. Ejecutar** (la simulación con la cámara RGB-D en una terminal y el detector, con sus parámetros, en otra):

```bash
ros2 launch curso_robot_gazebo sim.launch.py use_depth_camera:=true x:=-3.0 y:=0.0 yaw:=1.326
ros2 run m3_7_perception_py image_processor --ros-args -p use_sim_time:=true \
  -p "hsv_low:=[0, 120, 50]" -p "hsv_high:=[15, 255, 255]" -p label:=orange_box
# o la versión C++:
ros2 run m3_7_perception_cpp image_processor --ros-args -p use_sim_time:=true \
  -p "hsv_low:=[0, 120, 50]" -p "hsv_high:=[15, 255, 255]" -p label:=orange_box
```

Salida real (idéntica en Python y en C++):

```text
[INFO] [image_processor]: image_processor listo: busca orange_box (HSV [0, 120, 50] - [15, 255, 255])
[INFO] [image_processor]: orange_box en (333, 195) px, caja 222x188, área 39061 px²
[INFO] [image_processor]: orange_box en (333, 195) px, caja 222x188, área 39061 px²
```

Las comillas en `"hsv_low:=[0, 120, 50]"` son necesarias: sin ellas, la *shell* separa la lista en varios argumentos. Para no escribir los parámetros cada vez, ponlos en un YAML y pásalo con `--params-file` (módulo 1.7).

## Ejercicio 2

**Obstáculo más cercano a partir de la nube filtrada.**

Código: [`soluciones/m3_7_ej2_nearest_obstacle_py`](../../../ros2_ws/src/soluciones/m3_7_ej2_nearest_obstacle_py/) y [`soluciones/m3_7_ej2_nearest_obstacle_cpp`](../../../ros2_ws/src/soluciones/m3_7_ej2_nearest_obstacle_cpp/).

```mermaid
flowchart LR
    CF[cloud_filter] --> PF(["/depth_camera/points_filtered"])
    PF --> NO["nearest_obstacle<br/>warning_distance = 0.5 m"]
    NO --> OBS(["/nearest_obstacle<br/>PointStamped en depth_camera_link"])
    class CF,NO rosnode
    class PF,OBS topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
```

**Python** ([`nearest_obstacle.py`](../../../ros2_ws/src/soluciones/m3_7_ej2_nearest_obstacle_py/m3_7_ej2_nearest_obstacle_py/nearest_obstacle.py)). El cálculo, en una función pura:

```python
def nearest_point(points: np.ndarray) -> tuple[int, float] | None:
    if points.shape[0] == 0:
        return None
    # Distancia en el plano XY: la altura (z) no importa para chocar o no.
    dist = np.hypot(points[:, 0], points[:, 1])
    idx = int(np.argmin(dist))
    return idx, float(dist[idx])
```

En el callback, el punto se publica con el `header` de la nube y el log avisa si está demasiado cerca:

```python
out = PointStamped()
out.header = msg.header          # mismo frame (depth_camera_link) y mismo instante
out.point.x, out.point.y, out.point.z = x, y, z
self.pub_.publish(out)
if dist < self.warning_distance_:
    self.get_logger().warning(f'{text}: ¡demasiado cerca!', throttle_duration_sec=2.0)
```

**C++** ([`nearest_obstacle.cpp`](../../../ros2_ws/src/soluciones/m3_7_ej2_nearest_obstacle_cpp/src/nearest_obstacle.cpp)). Sin PCL: tres iteradores que recorren el *buffer* del mensaje sin copiarlo:

```cpp
sensor_msgs::PointCloud2ConstIterator<float> it_x(msg, "x");
sensor_msgs::PointCloud2ConstIterator<float> it_y(msg, "y");
sensor_msgs::PointCloud2ConstIterator<float> it_z(msg, "z");
for (; it_x != it_x.end(); ++it_x, ++it_y, ++it_z) {
  const double dist = std::hypot(*it_x, *it_y);
  if (dist < best) { best = dist; out.point.x = *it_x; ... }
}
```

El `CMakeLists.txt` solo necesita `rclcpp`, `sensor_msgs` y `geometry_msgs` (el iterador viene en `sensor_msgs/point_cloud2_iterator.hpp`).

**Ejecutar:**

```bash
colcon build --symlink-install --packages-select m3_7_ej2_nearest_obstacle_py m3_7_ej2_nearest_obstacle_cpp
source install/setup.bash
ros2 launch m3_7_perception_py perception_sim.launch.py gui:=false        # terminal 1
ros2 run m3_7_ej2_nearest_obstacle_py nearest_obstacle --ros-args -p use_sim_time:=true   # terminal 2
# Terminal 3: acercar el robot al cilindro a 0.25 m/s durante unos 6 s
ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.25}}}"
```

Salida real con el robot parado (Python y C++ dan lo mismo):

```text
[INFO] [nearest_obstacle]: nearest_obstacle listo: aviso por debajo de 0.50 m
[INFO] [nearest_obstacle]: Obstáculo más cercano a 1.71 m en (1.71, 0.02, 0.27)
```

```text
$ ros2 topic echo --once /nearest_obstacle
header:
  stamp:
    sec: 15
    nanosec: 200000000
  frame_id: depth_camera_link
point:
  x: 1.7132712602615356
  y: 0.024204300716519356
  z: 0.2743394374847412
```

`ros2 topic hz /nearest_obstacle` da 9.8 Hz: un punto por nube. Salida real acercando el robot (versión C++):

```text
[INFO] [nearest_obstacle]: Obstáculo más cercano a 1.71 m en (1.71, 0.02, 0.27)
[INFO] [nearest_obstacle]: Obstáculo más cercano a 1.42 m en (1.42, -0.03, -0.11)
[INFO] [nearest_obstacle]: Obstáculo más cercano a 0.92 m en (0.92, 0.02, 0.22)
[WARN] [nearest_obstacle]: Obstáculo más cercano a 0.49 m en (0.49, 0.02, -0.11): ¡demasiado cerca!
[INFO] [nearest_obstacle]: Nube vacía: sin obstáculos en el rango
```

La última línea es una lección importante: cuando el robot llega **más cerca que `min_range`** de `cloud_filter` (0.2 m), el filtro descarta el cilindro y el nodo informa de que no hay obstáculos justo cuando más cerca está. Un nodo de seguridad real debe tratar «nube vacía» como «no sé» y no como «libre», o usar un `min_range` igual al alcance mínimo de la cámara (0.1 m en el curso).

## Ejercicio 3

**Reto abierto: un detector de *deep learning* con OpenCV DNN.**

No hay una solución única. Esto es lo que se ha **comprobado** en el equipo de referencia (Ubuntu 26.04, con Rolling, antes de migrar el curso a Lyrical):

- `python3-opencv` (4.10.0) incluye el módulo DNN (`cv2.dnn.readNetFromONNX`) y `libopencv-dev` incluye `opencv2/dnn.hpp`: no hay que instalar nada con pip.
- El modelo YOLOX-S del *model zoo* de OpenCV ([página del modelo](https://github.com/opencv/opencv_zoo/tree/main/models/object_detection_yolox)) se descarga desde Hugging Face como un archivo ONNX de unos 36 MB y se carga sin errores:

```bash
mkdir -p ~/modelos && cd ~/modelos
curl -L -o yolox.onnx \
  https://huggingface.co/opencv/object_detection_yolox/resolve/main/object_detection_yolox_2022nov.onnx
```

```python
import cv2
import numpy as np

net = cv2.dnn.readNetFromONNX('/home/<usuario>/modelos/yolox.onnx')
img = np.zeros((480, 640, 3), np.uint8)                 # o un frame de cv_bridge
blob = cv2.dnn.blobFromImage(cv2.resize(img, (640, 640)), 1.0, (640, 640), swapRB=False)
net.setInput(blob)
out = net.forward()
print(blob.shape, out.shape)
```

Salida real: entrada `(1, 3, 640, 640)`, salida `(1, 8400, 85)`; la primera inferencia tardó 0.17 s y la segunda 0.096 s en CPU, es decir, unas 10 imágenes por segundo.

Lo que **no** se ha comprobado: la calidad de las detecciones. El modelo reconoce las 80 clases de COCO (personas, sillas, botellas…) y en el mundo del curso no hay ninguna, así que en la simulación no detectará nada útil.

**Guía para completar el reto:**

1. Copia `image_processor` a un paquete nuevo (`dnn_detector`) y añade los parámetros `model_path` y `score_threshold`. El modelo **no** va en el repositorio: su ruta es un parámetro.
2. Las 8 400 filas de salida son predicciones sobre tres rejillas (*strides* 8, 16 y 32). Cada fila trae (cx, cy, w, h), la confianza del objeto y 80 puntuaciones de clase; las coordenadas hay que decodificarlas con la rejilla y el *stride*, como hace la función de posprocesado del [ejemplo `yolox.py` del *model zoo*](https://github.com/opencv/opencv_zoo/blob/main/models/object_detection_yolox/yolox.py). Después aplica `cv2.dnn.NMSBoxes` para quitar cajas repetidas y deshaz el redimensionado a 640x640.
3. Publica cada caja como un `Detection2D` con `class_id` (el nombre de la clase de COCO) y `score` (la confianza): el resto del sistema no cambia.
4. A 10 Hz en CPU, el detector no va al ritmo de la cámara (15 Hz). Con QoS *best effort* y profundidad 1 se procesará siempre la imagen más reciente y se descartarán las antiguas, en lugar de acumular retraso.
5. Para probarlo con objetos reales, alimenta el detector con una cámara USB (paquete `v4l2_camera`) o con una foto (paquete `image_publisher`). Los dos existen en apt para Lyrical: decláralos en el `package.xml` y resuélvelos con rosdep.

Medida para el informe: `ros2 topic hz /detections` y la diferencia entre `header.stamp` de la detección y la hora de publicación (latencia del detector), comparadas con el detector por color.

## Para saber más

- [Referencias del módulo «3.7 Percepción»](../3_7_percepcion.md#8-para-saber-más)
- [cv_bridge (código y tutoriales)](https://github.com/ros-perception/vision_opencv/tree/lyrical/cv_bridge)
- [image_common: image_transport y camera_info_manager](https://github.com/ros-perception/image_common)

[⬅ Volver al módulo 3.7](../3_7_percepcion.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
