// IMU de un microcontrolador, simulada en el PC (módulo 3.9, ejercicio 3, C++).
//
// Qué hace
//   Hace lo mismo que haría el firmware micro-ROS de una placa con una IMU,
//   pero como nodo normal de ROS 2, para seguir el ejercicio sin hardware:
//     - Publica sensor_msgs/msg/Imu en /mcu/imu a "rate" Hz (20 por defecto),
//       con QoS best effort, como suelen hacer los nodos de micro-ROS.
//     - Simula una placa que gira sobre su eje Z a "yaw_rate" rad/s: velocidad
//       angular constante, orientación integrada (cuaternión) y gravedad en Z.
//
//   [placa simulada] --> /mcu/imu  (best effort, 20 Hz)
//
//   El firmware real se escribe en C con rclc (la API de micro-ROS), y su
//   estructura es la misma: un publicador, un timer y un callback que rellena
//   el mensaje. Este nodo usa rclcpp porque corre en el PC.
//
// Conceptos de ROS 2 que demuestra
//   - QoS best effort para datos de sensor de alta frecuencia.
//   - sensor_msgs/Imu: orientación + velocidad angular + aceleración lineal.
//
// Cómo compilarlo y ejecutarlo
//   colcon build --symlink-install --packages-select m3_9_ej3_mcu_imu_cpp
//   source install/setup.bash
//   ros2 run m3_9_ej3_mcu_imu_cpp mcu_imu
//   ros2 topic echo /mcu/imu --qos-reliability best_effort
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/p/sensor_msgs/msg/Imu.html
//   https://micro.ros.org/

#include <chrono>
#include <cmath>
#include <memory>
#include <numbers>
#include <string>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/imu.hpp"

constexpr double kGravity = 9.80665;  // m/s²

class McuImu : public rclcpp::Node
{
public:
  McuImu()
  : Node("mcu_imu")
  {
    rate_ = declare_parameter<double>("rate", 20.0);
    yaw_rate_ = declare_parameter<double>("yaw_rate", 0.2);
    frame_id_ = declare_parameter<std::string>("frame_id", "imu_link");

    // SensorDataQoS = best effort + volatile + profundidad 5.
    // ERROR TÍPICO: un suscriptor propio con QoS reliable no recibe NADA de un
    // publicador best effort (módulo 2.4). ros2 topic echo sí, porque se adapta.
    pub_ = create_publisher<sensor_msgs::msg::Imu>("/mcu/imu", rclcpp::SensorDataQoS());
    // Periodo como std::chrono::duration<double>: rate_ puede no ser entero.
    // Lambda en lugar de std::bind: más corta y el compilador comprueba la firma.
    timer_ = create_timer(
      std::chrono::duration<double>(1.0 / rate_), [this]() {publish_imu();});

    RCLCPP_INFO(
      get_logger(), "mcu_imu listo: /mcu/imu a %.0f Hz (best effort), giro de %.2f rad/s",
      rate_, yaw_rate_);
  }

private:
  void publish_imu()
  {
    const double dt = 1.0 / rate_;
    yaw_ = std::remainder(yaw_ + yaw_rate_ * dt, 2.0 * std::numbers::pi);

    sensor_msgs::msg::Imu msg;
    msg.header.stamp = now();
    msg.header.frame_id = frame_id_;
    // Cuaternión de un giro de yaw sobre Z: (0, 0, sin(yaw/2), cos(yaw/2)).
    msg.orientation.z = std::sin(yaw_ / 2.0);
    msg.orientation.w = std::cos(yaw_ / 2.0);
    msg.angular_velocity.z = yaw_rate_;
    // Un acelerómetro en reposo mide +g hacia arriba (la reacción del suelo).
    msg.linear_acceleration.z = kGravity;
    // Covarianzas: diagonal pequeña = «confío en esta medida».
    for (auto * cov : {&msg.orientation_covariance, &msg.angular_velocity_covariance,
        &msg.linear_acceleration_covariance})
    {
      (*cov)[0] = (*cov)[4] = (*cov)[8] = 0.01;
    }
    pub_->publish(msg);

    ++count_;
    if (count_ % static_cast<int>(rate_ * 2) == 0) {
      RCLCPP_INFO(get_logger(), "%d muestras publicadas, yaw = %.2f rad", count_, yaw_);
    }
  }

  double rate_;
  double yaw_rate_;
  std::string frame_id_;
  double yaw_{0.0};
  int count_{0};
  rclcpp::Publisher<sensor_msgs::msg::Imu>::SharedPtr pub_;
  rclcpp::TimerBase::SharedPtr timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<McuImu>());
  rclcpp::shutdown();
  return 0;
}
