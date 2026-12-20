# Proyecto P1: tortuga patrullera (solución de referencia en C++).
cmake_minimum_required(VERSION 3.20)
project(p1_turtle_patrol_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(curso_interfaces REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_action REQUIRED)
find_package(std_srvs REQUIRED)
find_package(turtlesim_msgs REQUIRED)

add_executable(goto_server src/goto_server.cpp)
target_compile_features(goto_server PUBLIC c_std_17 cxx_std_20)
target_link_libraries(goto_server
  ${curso_interfaces_TARGETS}
  ${geometry_msgs_TARGETS}
  ${turtlesim_msgs_TARGETS}
  rclcpp::rclcpp
  rclcpp_action::rclcpp_action)

add_executable(patrol_controller src/patrol_controller.cpp)
target_compile_features(patrol_controller PUBLIC c_std_17 cxx_std_20)
target_link_libraries(patrol_controller
  ${curso_interfaces_TARGETS}
  ${std_srvs_TARGETS}
  rclcpp::rclcpp
  rclcpp_action::rclcpp_action)

install(TARGETS goto_server patrol_controller
  DESTINATION lib/${PROJECT_NAME})

# Launch y configuración en share/<paquete>/, donde los busca `ros2 launch`.
# ERROR TÍPICO: olvidar este install(); el launch no encuentra el YAML.
install(DIRECTORY launch config
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
