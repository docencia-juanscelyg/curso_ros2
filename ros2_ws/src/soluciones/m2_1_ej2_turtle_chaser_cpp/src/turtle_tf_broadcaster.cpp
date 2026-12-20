// Difunde la pose de una tortuga de turtlesim como TF (solución 2.1, ejercicio 2, C++).
//
// Qué hace
//   Crea el nodo "turtle_tf_broadcaster". Se suscribe a /<turtlename>/pose
//   (turtlesim_msgs/msg/Pose) y publica en /tf la transformación
//   world -> <turtlename> por cada pose recibida. Se lanza una instancia por
//   tortuga, cada una con su parámetro turtlename y un nombre de nodo distinto.
//
// Parámetros: turtlename (string, turtle1).
//
// Cómo ejecutarlo
//   ros2 launch m2_1_ej2_turtle_chaser_cpp turtle_chase.launch.py
//
// Documentación oficial
//   https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Tf2/Writing-A-Tf2-Broadcaster-Cpp.html

#include <memory>
#include <string>

#include "geometry_msgs/msg/transform_stamped.hpp"
#include "rclcpp/rclcpp.hpp"
#include "tf2/LinearMath/Quaternion.hpp"
#include "tf2_ros/transform_broadcaster.hpp"
#include "turtlesim_msgs/msg/pose.hpp"

class TurtleTfBroadcaster : public rclcpp::Node
{
public:
  TurtleTfBroadcaster()
  : Node("turtle_tf_broadcaster")
  {
    turtlename_ = this->declare_parameter<std::string>("turtlename", "turtle1");
    broadcaster_ = std::make_unique<tf2_ros::TransformBroadcaster>(*this);

    // Callback con `const Pose &`: la firma recomendada en Rolling (la de
    // std::shared_ptr<Pose> a secas está obsoleta). Lambda en vez de std::bind
    // por legibilidad.
    subscription_ = this->create_subscription<turtlesim_msgs::msg::Pose>(
      "/" + turtlename_ + "/pose", 10,
      [this](const turtlesim_msgs::msg::Pose & msg) {this->on_pose(msg);});
    RCLCPP_INFO(this->get_logger(), "Difundiendo world -> %s", turtlename_.c_str());
  }

private:
  void on_pose(const turtlesim_msgs::msg::Pose & msg)
  {
    geometry_msgs::msg::TransformStamped t;
    t.header.stamp = this->now();
    t.header.frame_id = "world";
    t.child_frame_id = turtlename_;
    t.transform.translation.x = msg.x;
    t.transform.translation.y = msg.y;
    // Giro solo en Z: el mundo de turtlesim es plano.
    tf2::Quaternion q;
    q.setRPY(0.0, 0.0, msg.theta);
    t.transform.rotation.x = q.x();
    t.transform.rotation.y = q.y();
    t.transform.rotation.z = q.z();
    t.transform.rotation.w = q.w();
    broadcaster_->sendTransform(t);
  }

  std::string turtlename_;
  std::unique_ptr<tf2_ros::TransformBroadcaster> broadcaster_;
  rclcpp::Subscription<turtlesim_msgs::msg::Pose>::SharedPtr subscription_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<TurtleTfBroadcaster>());
  rclcpp::shutdown();
  return 0;
}
