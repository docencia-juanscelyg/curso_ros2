// Sensor de distancia simulado y configurable con parámetros (módulo 1.7, C++).
//
// Qué hace
//   Simula un sensor de ultrasonidos que ve un objeto acercarse y alejarse.
//   Publica sensor_msgs/msg/Range en el topic relativo "range" (/robot1/range si
//   el nodo se lanza en el namespace robot1). Todo su comportamiento se configura
//   con parámetros, que se pueden cambiar en caliente con `ros2 param set`.
//
// Parámetros (idénticos a la versión Python)
//   rate_hz (double, 5.0)          frecuencia [Hz], rango 0-50; el 0 lo rechaza el callback
//   frame_id (string, range_link)  frame del sensor; SOLO LECTURA
//   min_distance / max_distance    extremos del objeto simulado [m] (0.2 / 2.0)
//   noise_stddev (double, 0.01)    ruido gaussiano [m], rango 0-0.5
//
// Conceptos de ROS 2 que demuestra
//   - declare_parameter con ParameterDescriptor (descripción, rangos, solo lectura).
//   - add_on_set_parameters_callback para VALIDAR (sin efectos secundarios).
//   - add_post_set_parameters_callback para APLICAR (recrear el timer).
//   - Guardar los handles de los callbacks (si se destruyen, el callback se elimina).
//   - Nombres relativos de topics (namespaces y remapeos).
//
// Cómo compilarlo y ejecutarlo
//   cd curso_ros2/ros2_ws
//   colcon build --symlink-install --packages-select m1_7_params_launch_cpp
//   source install/setup.bash
//   ros2 run m1_7_params_launch_cpp range_sensor --ros-args -p rate_hz:=2.0
//   ros2 launch m1_7_params_launch_cpp sensors.launch.py
//
// Documentación oficial
//   - Parámetros: https://docs.ros.org/en/rolling/ROS-Framework/About-Parameters.html
//   - Callbacks de parámetros:
//     https://docs.ros.org/en/rolling/ROS-Framework/parameters/Working-with-parameters.html
//   - Parámetros en una clase:
//     https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Using-Parameters-In-A-Class-CPP.html

#include <algorithm>
#include <chrono>
#include <cmath>
#include <memory>
#include <random>
#include <string>
#include <vector>

#include "rcl_interfaces/msg/floating_point_range.hpp"
#include "rcl_interfaces/msg/parameter_descriptor.hpp"
#include "rcl_interfaces/msg/set_parameters_result.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/range.hpp"

// Límites físicos del sensor simulado (como un HC-SR04): dependen del hardware,
// no de la configuración, por eso no son parámetros.
constexpr float kSensorMinRange = 0.02f;   // [m]
constexpr float kSensorMaxRange = 4.0f;    // [m]
constexpr double kObjectPeriodS = 10.0;    // periodo del objeto simulado [s]

// Crea un descriptor de parámetro double con descripción y rango [from, to].
// Una función auxiliar evita repetir las mismas cuatro líneas en cada parámetro.
static rcl_interfaces::msg::ParameterDescriptor make_range_descriptor(
  const std::string & description, double from, double to)
{
  rcl_interfaces::msg::ParameterDescriptor desc;
  desc.description = description;
  rcl_interfaces::msg::FloatingPointRange range;
  range.from_value = from;
  range.to_value = to;
  range.step = 0.0;  // 0 = cualquier valor dentro del rango
  desc.floating_point_range.push_back(range);
  return desc;
}

class RangeSensor : public rclcpp::Node
{
public:
  RangeSensor()
  : Node("range_sensor"), generator_(std::random_device{}())
  {
    // --- Declaración de parámetros ---------------------------------------
    // declare_parameter devuelve el valor efectivo: el del YAML/launch/línea
    // de comandos si se dio, o el valor por defecto.
    // ERROR TÍPICO: usar get_parameter() sin declarar antes; lanza
    // rclcpp::exceptions::ParameterNotDeclaredException.
    rate_hz_ = this->declare_parameter(
      "rate_hz", 5.0, make_range_descriptor("Frecuencia de publicación [Hz]", 0.0, 50.0));

    rcl_interfaces::msg::ParameterDescriptor frame_desc;
    frame_desc.description = "Frame del sensor (solo lectura)";
    frame_desc.read_only = true;  // solo se puede fijar al arrancar
    frame_id_ = this->declare_parameter("frame_id", std::string("range_link"), frame_desc);

    rcl_interfaces::msg::ParameterDescriptor min_desc;
    min_desc.description = "Distancia mínima del objeto simulado [m]";
    min_distance_ = this->declare_parameter("min_distance", 0.2, min_desc);

    rcl_interfaces::msg::ParameterDescriptor max_desc;
    max_desc.description = "Distancia máxima del objeto simulado [m]";
    max_distance_ = this->declare_parameter("max_distance", 2.0, max_desc);

    noise_stddev_ = this->declare_parameter(
      "noise_stddev", 0.01, make_range_descriptor("Desviación típica del ruido [m]", 0.0, 0.5));

    // --- Callbacks de parámetros ---------------------------------------------
    // on_set VALIDA y post_set APLICA (ver la versión Python para el porqué).
    // En C++ las funciones devuelven un "handle" (shared_ptr) que hay que
    // GUARDAR como miembro.
    // ERROR TÍPICO: no guardar el handle. Al destruirse el shared_ptr el
    // callback se da de baja y los cambios dejan de validarse/aplicarse.
    // Usamos lambdas que capturan [this] en vez de std::bind con
    // placeholders: se leen mejor y el compilador da errores más claros.
    on_set_handle_ = this->add_on_set_parameters_callback(
      [this](const std::vector<rclcpp::Parameter> & params) {
        return this->validate_parameters(params);
      });
    post_set_handle_ = this->add_post_set_parameters_callback(
      [this](const std::vector<rclcpp::Parameter> & params) {
        this->apply_parameters(params);
      });

    // --- Publicador -------------------------------------------------------------
    // Nombre RELATIVO "range": el namespace y los remapeos lo transforman.
    // ERROR TÍPICO: "/range" (absoluto) ignora el namespace.
    publisher_ = this->create_publisher<sensor_msgs::msg::Range>("range", 10);

    start_time_ = this->now();
    restart_timer();

    RCLCPP_INFO(
      this->get_logger(), "range_sensor publicando en %s a %.1f Hz (frame %s)",
      publisher_->get_topic_name(), rate_hz_, frame_id_.c_str());
  }

private:
  // (Re)crea el timer con el periodo correspondiente a rate_hz_.
  void restart_timer()
  {
    // create_timer usa el reloj del nodo (igual que create_timer en rclpy), a
    // diferencia de create_wall_timer, que usa siempre el reloj de pared.
    // El periodo se pasa como std::chrono::duration<double> en segundos.
    const auto period = std::chrono::duration<double>(1.0 / rate_hz_);
    timer_ = this->create_timer(period, [this]() {this->publish_range();});
  }

  // Callback on_set: acepta o rechaza el conjunto de cambios propuestos.
  rcl_interfaces::msg::SetParametersResult validate_parameters(
    const std::vector<rclcpp::Parameter> & params)
  {
    rcl_interfaces::msg::SetParametersResult result;
    result.successful = true;
    double new_min = min_distance_;
    double new_max = max_distance_;
    for (const auto & param : params) {
      if (param.get_name() == "rate_hz" && param.as_double() <= 0.0) {
        result.successful = false;
        result.reason = "rate_hz debe ser mayor que 0";
        return result;
      }
      if (param.get_name() == "min_distance") {
        new_min = param.as_double();
      }
      if (param.get_name() == "max_distance") {
        new_max = param.as_double();
      }
    }
    if (new_min >= new_max) {
      result.successful = false;
      result.reason = "min_distance debe ser menor que max_distance";
    }
    return result;
  }

  // Callback post_set: aplica los cambios que ya se han aceptado.
  void apply_parameters(const std::vector<rclcpp::Parameter> & params)
  {
    for (const auto & param : params) {
      const auto & name = param.get_name();
      if (name == "rate_hz") {
        const double old = rate_hz_;
        rate_hz_ = param.as_double();
        // Al reasignar timer_, el timer antiguo se destruye (era el único
        // dueño del shared_ptr) y deja de disparar.
        restart_timer();
        RCLCPP_INFO(this->get_logger(), "rate_hz cambiado: %.1f -> %.1f Hz", old, rate_hz_);
        continue;
      } else if (name == "min_distance") {
        min_distance_ = param.as_double();
      } else if (name == "max_distance") {
        max_distance_ = param.as_double();
      } else if (name == "noise_stddev") {
        noise_stddev_ = param.as_double();
      }
      RCLCPP_INFO(
        this->get_logger(), "%s cambiado a %s", name.c_str(), param.value_to_string().c_str());
    }
  }

  // Calcula la distancia simulada y la publica.
  void publish_range()
  {
    const rclcpp::Time now = this->now();
    const double t = (now - start_time_).seconds();
    const double mid = 0.5 * (min_distance_ + max_distance_);
    const double amp = 0.5 * (max_distance_ - min_distance_);
    double distance = mid + amp * std::sin(2.0 * M_PI * t / kObjectPeriodS);
    // std::normal_distribution exige desviación > 0: con ruido 0 no muestreamos.
    if (noise_stddev_ > 0.0) {
      std::normal_distribution<double> noise(0.0, noise_stddev_);
      distance += noise(generator_);
    }

    sensor_msgs::msg::Range msg;
    msg.header.stamp = now;
    msg.header.frame_id = frame_id_;
    msg.radiation_type = sensor_msgs::msg::Range::ULTRASOUND;
    msg.field_of_view = 0.26f;  // ~15 grados [rad]
    msg.min_range = kSensorMinRange;
    msg.max_range = kSensorMaxRange;
    msg.range = std::clamp(static_cast<float>(distance), kSensorMinRange, kSensorMaxRange);
    publisher_->publish(msg);
  }

  // --- Miembros -------------------------------------------------------------
  double rate_hz_;
  std::string frame_id_;
  double min_distance_;
  double max_distance_;
  double noise_stddev_;
  std::mt19937 generator_;  // generador de números aleatorios para el ruido
  rclcpp::Time start_time_;
  rclcpp::Publisher<sensor_msgs::msg::Range>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
  rclcpp::node_interfaces::OnSetParametersCallbackHandle::SharedPtr on_set_handle_;
  rclcpp::node_interfaces::PostSetParametersCallbackHandle::SharedPtr post_set_handle_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<RangeSensor>());
  rclcpp::shutdown();
  return 0;
}
