// localization_monitor.cpp — Vigila el mapa y la calidad de la localización
// (módulo 3.1, C++).
//
// Qué hace:
//   - Se suscribe a /map (nav_msgs/msg/OccupancyGrid) y calcula qué porcentaje
//     del mapa es conocido (libre u ocupado) y cuánto es desconocido. Sirve con
//     slam_toolbox (el mapa crece) y con map_server (mapa fijo).
//   - Se suscribe a /amcl_pose (geometry_msgs/msg/PoseWithCovarianceStamped),
//     extrae σx, σy y σyaw de la covarianza y decide si el robot está
//     «localizado» (todas por debajo de sus umbrales).
//   - Cada report_period segundos escribe un informe y publica /localized
//     (std_msgs/msg/Bool).
//   - Opcional (publish_initial_pose:=true): publica una vez la pose inicial en
//     /initialpose, como el botón «2D Pose Estimate» de RViz.
//
// Conceptos de ROS 2 que demuestra:
//   - Mapas de ocupación: -1 desconocido, 0 libre, 100 ocupado.
//   - QoS TRANSIENT_LOCAL para recibir el último mapa y la última pose aunque el
//     nodo arranque tarde (módulo 2.4).
//   - Covarianza de una pose estimada (filtro de partículas de AMCL).
//   - Comprobar que hay suscriptores antes de publicar un mensaje único.
//
// Cómo compilarlo y ejecutarlo:
//   colcon build --symlink-install --packages-select m3_1_slam_cpp
//   source install/setup.bash
//   ros2 launch curso_navigation localization.launch.py   # en otra terminal
//   ros2 run m3_1_slam_cpp localization_monitor --ros-args -p use_sim_time:=true
//
// Documentación oficial:
//   https://docs.nav2.org/rolling/configuration_and_development/configuration_guide/others/configuring_amcl/
//   https://github.com/SteveMacenski/slam_toolbox
//   https://docs.ros.org/en/rolling/ROS-Framework/interfaces/topics/About-Quality-of-Service-Settings.html

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "geometry_msgs/msg/pose_with_covariance_stamped.hpp"
#include "nav_msgs/msg/occupancy_grid.hpp"
#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/bool.hpp"

using geometry_msgs::msg::PoseWithCovarianceStamped;
using nav_msgs::msg::OccupancyGrid;

// Por debajo de 1 mm, una σ de AMCL significa «sin estimar» (ver report()).
constexpr double kMinSigma = 1e-3;

// Porcentajes de un mapa: conocido, libre y ocupado.
struct MapPercentages
{
  double known;
  double free;
  double occupied;
};

// Una celda es «ocupada» si vale >= 65 (occupied_thresh del mapa), libre si
// está entre 0 y 64 y desconocida si vale -1.
MapPercentages map_stats(const std::vector<int8_t> & cells)
{
  if (cells.empty()) {
    return {0.0, 0.0, 0.0};
  }
  const auto total = static_cast<double>(cells.size());
  const auto unknown = std::count(cells.begin(), cells.end(), static_cast<int8_t>(-1));
  const auto occupied = std::count_if(
    cells.begin(), cells.end(), [](int8_t c) {return c >= 65;});
  const auto free = static_cast<double>(cells.size()) - unknown - occupied;
  return {100.0 * (total - unknown) / total, 100.0 * free / total, 100.0 * occupied / total};
}

// La covarianza 6x6 (x, y, z, rot x, rot y, rot z) se guarda por filas en un
// std::array<double, 36>: varianza de x en [0], de y en [7] y de yaw en [35].
std::array<double, 3> sigmas_from_covariance(const std::array<double, 36> & cov)
{
  return {std::sqrt(std::max(cov[0], 0.0)), std::sqrt(std::max(cov[7], 0.0)),
    std::sqrt(std::max(cov[35], 0.0))};
}

class LocalizationMonitor : public rclcpp::Node
{
public:
  LocalizationMonitor()
  : Node("localization_monitor")
  {
    // --- Parámetros --------------------------------------------------------
    // Umbrales de «localizado». Medido en curso_world con amcl.yaml (alphas 0.2,
    // los de Nav2): tras converger, σ oscila entre 0.1 y 0.3 m y entre 0.1 y
    // 0.3 rad mientras el robot navega. Son orientativos: mide σ en tu robot
    // antes de fijarlos.
    sigma_xy_threshold_ = declare_parameter("sigma_xy_threshold", 0.3);
    sigma_yaw_threshold_ = declare_parameter("sigma_yaw_threshold", 0.3);
    const double report_period = declare_parameter("report_period", 2.0);
    const bool publish_initial_pose = declare_parameter("publish_initial_pose", false);
    declare_parameter("initial_x", -3.0);
    declare_parameter("initial_y", 0.0);
    declare_parameter("initial_yaw", 0.0);

    // --- QoS ---------------------------------------------------------------
    // /map (map_server y slam_toolbox) y /amcl_pose (AMCL) se publican con
    // RELIABLE + TRANSIENT_LOCAL: el último mensaje queda «guardado». Pidiendo
    // lo mismo los recibimos aunque este nodo arranque más tarde, o aunque el
    // robot esté quieto (AMCL solo publica cuando el robot se mueve).
    // ERROR TÍPICO: suscribirse a /map con la QoS por defecto (VOLATILE): el
    // mapa ya publicado no llega nunca y el nodo parece «colgado».
    const auto latched = rclcpp::QoS(1).reliable().transient_local();

    // Callbacks con lambdas que capturan this: más cortas y legibles que
    // std::bind(&LocalizationMonitor::on_map, this, std::placeholders::_1),
    // y el compilador comprueba el tipo del mensaje directamente.
    map_sub_ = create_subscription<OccupancyGrid>(
      "/map", latched, [this](const OccupancyGrid & msg) {on_map(msg);});
    pose_sub_ = create_subscription<PoseWithCovarianceStamped>(
      "/amcl_pose", latched, [this](const PoseWithCovarianceStamped & msg) {
        sigmas_ = sigmas_from_covariance(msg.pose.covariance);
        pose_x_ = msg.pose.pose.position.x;
        pose_y_ = msg.pose.pose.position.y;
      });

    localized_pub_ = create_publisher<std_msgs::msg::Bool>("/localized", 10);
    // create_timer usa el reloj del nodo: con use_sim_time:=true avanza con
    // /clock, igual que create_timer de rclpy. create_wall_timer usaría el reloj
    // del sistema aunque la simulación vaya más lenta o esté en pausa.
    report_timer_ = create_timer(
      std::chrono::duration<double>(report_period), [this]() {report();});

    // --- Pose inicial opcional -------------------------------------------------
    // AMCL se suscribe a /initialpose con QoS VOLATILE: si publicamos antes de
    // que exista esa suscripción, el mensaje se pierde. Comprobamos cada 0.5 s.
    initial_pose_pub_ = create_publisher<PoseWithCovarianceStamped>("/initialpose", 10);
    if (publish_initial_pose) {
      initial_pose_timer_ = create_timer(
        std::chrono::milliseconds(500), [this]() {try_publish_initial_pose();});
    }

    RCLCPP_INFO(
      get_logger(), "Vigilando /map y /amcl_pose (umbrales: σxy < %.2f m, σyaw < %.2f rad)",
      sigma_xy_threshold_, sigma_yaw_threshold_);
  }

private:
  // Recalcula las estadísticas cada vez que llega un mapa nuevo.
  void on_map(const OccupancyGrid & msg)
  {
    map_percentages_ = map_stats(msg.data);
    const auto & info = msg.info;
    char text[128];
    std::snprintf(
      text, sizeof(text), "%ux%u celdas de %.2f m (%.1f x %.1f m)", info.width, info.height,
      info.resolution, info.width * info.resolution, info.height * info.resolution);
    map_size_ = text;
  }

  // Escribe el informe periódico y publica /localized.
  void report()
  {
    char map_text[192];
    if (!map_percentages_) {
      std::snprintf(map_text, sizeof(map_text), "Mapa: esperando /map");
    } else {
      std::snprintf(
        map_text, sizeof(map_text), "Mapa %s: %.1f %% conocido (libre %.1f %%, ocupado %.1f %%)",
        map_size_.c_str(), map_percentages_->known, map_percentages_->free,
        map_percentages_->occupied);
    }
    bool localized = false;
    char pose_text[192];
    if (!sigmas_) {
      std::snprintf(pose_text, sizeof(pose_text), "AMCL: esperando /amcl_pose");
    } else {
      const auto [sx, sy, syaw] = *sigmas_;
      // ERROR TÍPICO: dar por buena una covarianza nula. AMCL publica la pose
      // inicial con covarianza 0 (o casi: valores del orden de 1e-9) antes de
      // procesar el primer escaneo: σ ≈ 0 significa «sin estimar», no
      // «localización perfecta». Por eso se compara con kMinSigma (1 mm) y no
      // con 0: ningún filtro de partículas real baja de ese valor.
      const bool estimated = std::max({sx, sy, syaw}) > kMinSigma;
      localized = estimated && std::max(sx, sy) < sigma_xy_threshold_ &&
        syaw < sigma_yaw_threshold_;
      const char * state = localized ? "LOCALIZADO" :
        (estimated ? "NO localizado" : "sin estimar (covarianza nula)");
      std::snprintf(
        pose_text, sizeof(pose_text),
        "AMCL en (%.2f, %.2f): σx=%.3f m σy=%.3f m σyaw=%.3f rad -> %s", pose_x_, pose_y_, sx,
        sy, syaw, state);
    }
    RCLCPP_INFO(get_logger(), "%s | %s", map_text, pose_text);
    std_msgs::msg::Bool msg;
    msg.data = localized;
    localized_pub_->publish(msg);
  }

  // Publica la pose inicial en cuanto AMCL está suscrito a /initialpose.
  void try_publish_initial_pose()
  {
    if (initial_pose_pub_->get_subscription_count() == 0) {
      return;
    }
    PoseWithCovarianceStamped msg;
    msg.header.frame_id = "map";
    msg.header.stamp = now();
    msg.pose.pose.position.x = get_parameter("initial_x").as_double();
    msg.pose.pose.position.y = get_parameter("initial_y").as_double();
    const double yaw = get_parameter("initial_yaw").as_double();
    msg.pose.pose.orientation.z = std::sin(yaw / 2.0);
    msg.pose.pose.orientation.w = std::cos(yaw / 2.0);
    // Incertidumbre inicial: σ = 0.5 m en x e y, σ = 0.25 rad en yaw
    // (los mismos valores por defecto que usa RViz).
    msg.pose.covariance[0] = 0.25;
    msg.pose.covariance[7] = 0.25;
    msg.pose.covariance[35] = 0.0685;
    initial_pose_pub_->publish(msg);
    RCLCPP_INFO(
      get_logger(), "Pose inicial publicada en /initialpose: (%.2f, %.2f, %.2f rad)",
      msg.pose.pose.position.x, msg.pose.pose.position.y, yaw);
    // Solo una vez: cancelamos el timer.
    initial_pose_timer_->cancel();
  }

  double sigma_xy_threshold_;
  double sigma_yaw_threshold_;
  std::optional<MapPercentages> map_percentages_;
  std::string map_size_;
  std::optional<std::array<double, 3>> sigmas_;
  double pose_x_{0.0};
  double pose_y_{0.0};
  // Los SharedPtr mantienen vivos suscripciones, publicadores y timers: si se
  // destruyen (por ejemplo, variables locales del constructor), dejan de funcionar.
  rclcpp::Subscription<OccupancyGrid>::SharedPtr map_sub_;
  rclcpp::Subscription<PoseWithCovarianceStamped>::SharedPtr pose_sub_;
  rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr localized_pub_;
  rclcpp::Publisher<PoseWithCovarianceStamped>::SharedPtr initial_pose_pub_;
  rclcpp::TimerBase::SharedPtr report_timer_;
  rclcpp::TimerBase::SharedPtr initial_pose_timer_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  // std::make_shared crea el nodo dentro de un std::shared_ptr
  // (rclcpp::Node::SharedPtr): spin() necesita compartir su propiedad.
  rclcpp::spin(std::make_shared<LocalizationMonitor>());
  rclcpp::shutdown();
  return 0;
}
