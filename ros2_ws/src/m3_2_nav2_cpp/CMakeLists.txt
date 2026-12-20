# CMakeLists.txt de un paquete ament_cmake (C++). colcon invoca CMake por nosotros.
cmake_minimum_required(VERSION 3.20)
project(m3_2_nav2_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias -----------------------------------------------------------
# Cada find_package debe tener su <depend> en package.xml (rosdep lo instala).
# nav2_msgs viene de src/externos (Nav2 no tiene binarios de Rolling en Ubuntu 26.04).
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_action REQUIRED)
find_package(action_msgs REQUIRED)
find_package(lifecycle_msgs REQUIRED)
find_package(nav2_msgs REQUIRED)

# --- Ejecutable -------------------------------------------------------------
# Enlazamos con los targets exportados (${paquete}_TARGETS):
# ament_target_dependencies está obsoleto en Rolling.
add_executable(nav_goal_sender src/nav_goal_sender.cpp)
target_include_directories(nav_goal_sender PRIVATE include)
target_compile_features(nav_goal_sender PUBLIC c_std_17 cxx_std_20)
target_link_libraries(nav_goal_sender
  ${rclcpp_TARGETS} ${rclcpp_action_TARGETS} ${action_msgs_TARGETS} ${lifecycle_msgs_TARGETS}
  ${nav2_msgs_TARGETS})

install(TARGETS nav_goal_sender
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Sin cabeceras de copyright y fuera de un repositorio git: se omiten esos linters.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  # Prueba unitaria de parse_waypoints (no necesita ROS).
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_waypoints test/test_waypoints.cpp)
  target_include_directories(test_waypoints PRIVATE include)
  target_compile_features(test_waypoints PUBLIC cxx_std_20)
endif()

ament_package()
