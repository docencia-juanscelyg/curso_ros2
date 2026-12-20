"""
Detector de objetos por color con OpenCV (módulo 3.7, Python).

Qué hace
--------
Recibe la imagen de la cámara del robot, la convierte a OpenCV con
``cv_bridge``, segmenta los píxeles cuyo color está entre ``hsv_low`` y
``hsv_high`` (por defecto, el cilindro verde del mundo del curso) y publica:

- ``/detections`` (``vision_msgs/msg/Detection2DArray``): la caja del objeto
  más grande, en píxeles, con la etiqueta ``label``.
- ``/image_processor/debug_image`` (``sensor_msgs/msg/Image``): la imagen con
  la caja dibujada, para verla en RViz o en rqt_image_view.

    /camera/image_raw --> image_processor --> /detections
                                          +-> /image_processor/debug_image

Conceptos de ROS 2 que demuestra
--------------------------------
- ``cv_bridge``: de ``sensor_msgs/Image`` a matriz de OpenCV (numpy) y vuelta.
- Mensajes estándar de percepción (``vision_msgs``): cualquier otro nodo
  (un seguidor, un planificador) entiende la detección sin conocer el detector.
- QoS de sensores para imágenes y copia del ``header`` (stamp y frame) de la
  imagen a la detección, para poder asociarlas después.

En Python no usamos ``image_transport``: se publica y se suscribe al topic
``raw`` con rclpy (ver la ficha del módulo para la versión C++, que sí lo usa).

Cómo compilarlo y ejecutarlo
----------------------------
    colcon build --symlink-install --packages-select m3_7_perception_py
    source install/setup.bash
    ros2 launch m3_7_perception_py perception_sim.launch.py

Documentación oficial
---------------------
- cv_bridge (vision_opencv):
  https://github.com/ros-perception/vision_opencv/tree/rolling/cv_bridge
- vision_msgs:
  https://github.com/ros-perception/vision_msgs
- Umbral de color en OpenCV (fuente del tutorial oficial):
  https://github.com/opencv/opencv/blob/4.x/doc/tutorials/imgproc/threshold_inRange/threshold_inRange.markdown
"""  # noqa: E501

import cv2
from cv_bridge import CvBridge, CvBridgeError
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from vision_msgs.msg import Detection2D, Detection2DArray, ObjectHypothesisWithPose


def largest_blob(
        bgr: np.ndarray, hsv_low: np.ndarray, hsv_high: np.ndarray,
        min_area: float) -> tuple[int, int, int, int, float] | None:
    """
    Devuelve la caja (x, y, ancho, alto, área) de la mancha de color más grande.

    Función pura, sin ROS: se puede probar con una imagen sintética. Devuelve
    None si no hay ninguna mancha de al menos ``min_area`` píxeles.
    """
    # HSV separa el tono (H) de la iluminación (V): un objeto verde sigue
    # siendo verde con más o menos luz. En BGR el umbral cambiaría con la luz.
    # ERROR TÍPICO: en OpenCV H va de 0 a 179 (grados / 2), no de 0 a 360.
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, hsv_low, hsv_high)
    # Apertura morfológica: borra los píxeles sueltos (ruido) antes de buscar contornos.
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    biggest = max(contours, key=cv2.contourArea)
    area = float(cv2.contourArea(biggest))
    if area < min_area:
        return None
    x, y, w, h = cv2.boundingRect(biggest)
    return x, y, w, h, area


class ImageProcessor(Node):
    """Segmenta un color en la imagen y publica la detección."""

    def __init__(self) -> None:
        super().__init__('image_processor')

        # --- Parámetros ------------------------------------------------------
        # Rango HSV (OpenCV: H 0-179, S y V 0-255). Por defecto, el verde del
        # cylinder_a del mundo del curso.
        self.declare_parameter('hsv_low', [45, 80, 40])
        self.declare_parameter('hsv_high', [85, 255, 255])
        self.declare_parameter('min_area', 200.0)
        self.declare_parameter('label', 'green_cylinder')
        self.hsv_low_ = np.array(self.get_parameter('hsv_low').value, dtype=np.uint8)
        self.hsv_high_ = np.array(self.get_parameter('hsv_high').value, dtype=np.uint8)
        self.min_area_: float = self.get_parameter('min_area').value
        self.label_: str = self.get_parameter('label').value

        # Un único CvBridge para todo el nodo: no guarda estado entre imágenes.
        self.bridge_ = CvBridge()

        # --- Comunicación ----------------------------------------------------
        # Imágenes: perfil de sensores (best effort). Si una imagen se pierde,
        # llega otra en 1/15 s; reenviarla solo añadiría retraso.
        self.image_sub_ = self.create_subscription(
            Image, '/camera/image_raw', self.image_callback, qos_profile_sensor_data)
        self.detections_pub_ = self.create_publisher(Detection2DArray, '/detections', 10)
        self.debug_pub_ = self.create_publisher(Image, '~/debug_image', qos_profile_sensor_data)

        self.get_logger().info(
            f'image_processor listo: busca {self.label_} '
            f'(HSV {self.hsv_low_.tolist()} - {self.hsv_high_.tolist()})')

    def image_callback(self, msg: Image) -> None:
        """Procesa una imagen y publica la detección y la imagen de depuración."""
        try:
            # desired_encoding='bgr8': OpenCV trabaja en BGR. Gazebo publica rgb8;
            # cv_bridge hace la conversión.
            # ERROR TÍPICO: usar 'passthrough' con una imagen rgb8 y tratarla como
            # BGR: rojo y azul se intercambian y el umbral de color falla.
            frame = self.bridge_.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except CvBridgeError as e:
            self.get_logger().error(f'cv_bridge: {e}')
            return

        blob = largest_blob(frame, self.hsv_low_, self.hsv_high_, self.min_area_)

        detections = Detection2DArray()
        # Mismo header que la imagen: stamp y frame (camera_optical_link). Así se
        # sabe a qué imagen corresponde la detección y en qué frame está.
        detections.header = msg.header
        if blob is not None:
            x, y, w, h, area = blob
            det = Detection2D()
            det.header = msg.header
            det.bbox.center.position.x = x + w / 2.0
            det.bbox.center.position.y = y + h / 2.0
            det.bbox.size_x = float(w)
            det.bbox.size_y = float(h)
            hyp = ObjectHypothesisWithPose()
            hyp.hypothesis.class_id = self.label_
            # Un umbral de color no da una probabilidad: ponemos 1.0. Un detector
            # de deep learning pondría aquí su confianza (ejercicio 3).
            hyp.hypothesis.score = 1.0
            det.results.append(hyp)
            detections.detections.append(det)
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 0, 255), 2)
            cv2.putText(frame, self.label_, (x, max(0, y - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
            self.get_logger().info(
                f'{self.label_} en ({x + w / 2.0:.0f}, {y + h / 2.0:.0f}) px, '
                f'caja {w}x{h}, área {area:.0f} px²', throttle_duration_sec=2.0)
        else:
            self.get_logger().info('Sin detección', throttle_duration_sec=2.0)

        self.detections_pub_.publish(detections)
        # Solo convertimos la imagen de depuración si alguien la mira: ahorra CPU.
        if self.debug_pub_.get_subscription_count() > 0:
            debug = self.bridge_.cv2_to_imgmsg(frame, encoding='bgr8')
            debug.header = msg.header
            self.debug_pub_.publish(debug)


def main(args: list[str] | None = None) -> None:
    """Punto de entrada: inicializa ROS 2, hace spin del nodo y limpia al salir."""
    try:
        with rclpy.init(args=args):
            node = ImageProcessor()
            try:
                rclpy.spin(node)
            finally:
                node.destroy_node()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
