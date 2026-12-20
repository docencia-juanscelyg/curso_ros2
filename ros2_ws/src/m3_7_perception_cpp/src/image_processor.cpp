// Detector de objetos por color con OpenCV (módulo 3.7, C++).
//
// Qué hace
//   Recibe la imagen de la cámara del robot, la convierte a OpenCV con
//   cv_bridge, segmenta los píxeles cuyo color está entre hsv_low y hsv_high
//   (por defecto, el cilindro verde del mundo del curso) y publica:
//     /detections                   vision_msgs/msg/Detection2DArray (caja en píxeles)
//     /image_processor/debug_image  la imagen con la caja dibujada
//
//     /camera/image_raw --> image_processor --> /detections
//                                           \-> /image_processor/debug_image
//
// Conceptos de ROS 2 que demuestra
//   - image_transport: publicar y suscribirse a imágenes por un «transporte»
//     (raw, compressed, theora...) elegido en tiempo de ejecución, sin cambiar
//     el código. Aquí nos suscribimos con "raw".
//   - cv_bridge: de sensor_msgs/Image a cv::Mat y vuelta.
//   - Mensajes estándar de percepción (vision_msgs).
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m3_7_perception_cpp
//   source install/setup.bash
//   ros2 launch m3_7_perception_cpp perception_sim.launch.py
//
// Documentación oficial
//   https://github.com/ros-perception/image_common/tree/rolling/image_transport
//   https://github.com/ros-perception/vision_opencv/tree/rolling/cv_bridge
//   Umbral de color en OpenCV (fuente del tutorial oficial):
//   https://github.com/opencv/opencv/blob/4.x/doc/tutorials/imgproc/threshold_inRange/threshold_inRange.markdown

#include <algorithm>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "cv_bridge/cv_bridge.hpp"
#include "image_transport/image_transport.hpp"
#include "opencv2/imgproc.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/image.hpp"
#include "vision_msgs/msg/detection2_d_array.hpp"

// Caja y área de la mancha de color más grande (o nada si no la hay).
struct Blob
{
  cv::Rect box;
  double area;
};

// Función libre, sin ROS: se puede probar con una imagen sintética.
std::optional<Blob> largest_blob(
  const cv::Mat & bgr, const cv::Scalar & hsv_low, const cv::Scalar & hsv_high, double min_area)
{
  // HSV separa el tono de la iluminación. ERROR TÍPICO: en OpenCV H va de 0 a 179.
  cv::Mat hsv, mask;
  cv::cvtColor(bgr, hsv, cv::COLOR_BGR2HSV);
  cv::inRange(hsv, hsv_low, hsv_high, mask);
  // Apertura morfológica: borra los píxeles sueltos antes de buscar contornos.
  cv::morphologyEx(mask, mask, cv::MORPH_OPEN, cv::Mat::ones(3, 3, CV_8U));
  std::vector<std::vector<cv::Point>> contours;
  cv::findContours(mask, contours, cv::RETR_EXTERNAL, cv::CHAIN_APPROX_SIMPLE);
  if (contours.empty()) {
    return std::nullopt;
  }
  const auto biggest = std::max_element(
    contours.begin(), contours.end(),
    [](const auto & a, const auto & b) {return cv::contourArea(a) < cv::contourArea(b);});
  const double area = cv::contourArea(*biggest);
  if (area < min_area) {
    return std::nullopt;
  }
  return Blob{cv::boundingRect(*biggest), area};
}

class ImageProcessor : public rclcpp::Node
{
public:
  ImageProcessor()
  : Node("image_processor")
  {
    // Rango HSV (OpenCV: H 0-179, S y V 0-255). Por defecto, el verde del cylinder_a.
    const auto low = declare_parameter<std::vector<int64_t>>("hsv_low", {45, 80, 40});
    const auto high = declare_parameter<std::vector<int64_t>>("hsv_high", {85, 255, 255});
    min_area_ = declare_parameter<double>("min_area", 200.0);
    label_ = declare_parameter<std::string>("label", "green_cylinder");
    hsv_low_ = cv::Scalar(low.at(0), low.at(1), low.at(2));
    hsv_high_ = cv::Scalar(high.at(0), high.at(1), high.at(2));

    // image_transport::create_subscription recibe las interfaces del nodo
    // (*this) y el NOMBRE BASE del topic. Con el transporte "raw" se suscribe a
    // /camera/image_raw tal cual; con "compressed" lo haría a
    // /camera/image_raw/compressed y descomprimiría por nosotros.
    // Lambda en lugar de std::bind: el callback queda escrito donde se usa y
    // el compilador comprueba los tipos de los argumentos.
    image_sub_ = image_transport::create_subscription(
      *this, "/camera/image_raw",
      [this](const sensor_msgs::msg::Image::ConstSharedPtr & msg) {on_image(msg);},
      "raw", rclcpp::SensorDataQoS());
    // Publicador de image_transport: además de ~/debug_image publica una
    // variante por cada plugin de transporte instalado (p. ej. .../compressed
    // si está image_transport_plugins).
    debug_pub_ = image_transport::create_publisher(*this, "~/debug_image", rclcpp::SensorDataQoS());
    detections_pub_ = create_publisher<vision_msgs::msg::Detection2DArray>("/detections", 10);

    RCLCPP_INFO(
      get_logger(), "image_processor listo: busca %s (HSV [%ld, %ld, %ld] - [%ld, %ld, %ld])",
      label_.c_str(), low.at(0), low.at(1), low.at(2), high.at(0), high.at(1), high.at(2));
  }

private:
  void on_image(const sensor_msgs::msg::Image::ConstSharedPtr & msg)
  {
    // toCvCopy: copia la imagen y la convierte a bgr8 (Gazebo publica rgb8).
    // ERROR TÍPICO: toCvShare con una imagen rgb8 y dibujar sobre ella: además
    // de intercambiar rojo y azul, modificaría el mensaje compartido.
    cv_bridge::CvImagePtr cv_ptr;
    try {
      cv_ptr = cv_bridge::toCvCopy(msg, "bgr8");
    } catch (const cv_bridge::Exception & e) {
      RCLCPP_ERROR(get_logger(), "cv_bridge: %s", e.what());
      return;
    }
    cv::Mat & frame = cv_ptr->image;

    vision_msgs::msg::Detection2DArray detections;
    // Mismo header que la imagen: stamp y frame (camera_optical_link).
    detections.header = msg->header;
    const auto blob = largest_blob(frame, hsv_low_, hsv_high_, min_area_);
    if (blob) {
      const cv::Rect & b = blob->box;
      vision_msgs::msg::Detection2D det;
      det.header = msg->header;
      det.bbox.center.position.x = b.x + b.width / 2.0;
      det.bbox.center.position.y = b.y + b.height / 2.0;
      det.bbox.size_x = b.width;
      det.bbox.size_y = b.height;
      vision_msgs::msg::ObjectHypothesisWithPose hyp;
      hyp.hypothesis.class_id = label_;
      hyp.hypothesis.score = 1.0;  // Un umbral de color no da probabilidad.
      det.results.push_back(hyp);
      detections.detections.push_back(det);
      cv::rectangle(frame, b, cv::Scalar(0, 0, 255), 2);
      cv::putText(
        frame, label_, cv::Point(b.x, std::max(0, b.y - 6)),
        cv::FONT_HERSHEY_SIMPLEX, 0.5, cv::Scalar(0, 0, 255), 1);
      RCLCPP_INFO_THROTTLE(
        get_logger(), *get_clock(), 2000, "%s en (%.0f, %.0f) px, caja %dx%d, área %.0f px²",
        label_.c_str(), b.x + b.width / 2.0, b.y + b.height / 2.0, b.width, b.height, blob->area);
    } else {
      RCLCPP_INFO_THROTTLE(get_logger(), *get_clock(), 2000, "Sin detección");
    }
    detections_pub_->publish(detections);
    // Solo publicamos la imagen de depuración si alguien la mira.
    if (debug_pub_.getNumSubscribers() > 0) {
      debug_pub_.publish(cv_ptr->toImageMsg());
    }
  }

  cv::Scalar hsv_low_;
  cv::Scalar hsv_high_;
  double min_area_;
  std::string label_;
  image_transport::Subscriber image_sub_;
  image_transport::Publisher debug_pub_;
  rclcpp::Publisher<vision_msgs::msg::Detection2DArray>::SharedPtr detections_pub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<ImageProcessor>());
  rclcpp::shutdown();
  return 0;
}
