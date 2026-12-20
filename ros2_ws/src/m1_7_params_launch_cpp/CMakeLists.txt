# CMakeLists.txt del ejemplo del módulo 1.7 (C++).
cmake_minimum_required(VERSION 3.20)
project(m1_7_params_launch_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# Cada find_package tiene su <depend> en package.xml (rosdep los instala).
find_package(ament_cmake REQUIRED)
find_package(rcl_interfaces REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)

# --- Ejecutables -------------------------------------------------------------
add_executable(range_sensor src/range_sensor.cpp)
target_compile_features(range_sensor PUBLIC c_std_17 cxx_std_20)
target_link_libraries(range_sensor
  ${rclcpp_TARGETS} ${rcl_interfaces_TARGETS} ${sensor_msgs_TARGETS})

add_executable(obstacle_warner src/obstacle_warner.cpp)
target_compile_features(obstacle_warner PUBLIC c_std_17 cxx_std_20)
target_link_libraries(obstacle_warner
  ${rclcpp_TARGETS} ${rcl_interfaces_TARGETS} ${sensor_msgs_TARGETS})

install(TARGETS range_sensor obstacle_warner
  DESTINATION lib/${PROJECT_NAME})

# --- Launch y configuración ------------------------------------------------
# Se instalan en share/<paquete>/launch y share/<paquete>/config, donde los
# buscan `ros2 launch` y FindPackageShare.
# ERROR TÍPICO: olvidar esta línea; `ros2 launch` no encuentra el archivo.
install(DIRECTORY launch config
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
