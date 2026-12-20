# CMakeLists.txt de m3_7_ej2_nearest_obstacle_cpp (módulo 3.7, ejercicio 2).
cmake_minimum_required(VERSION 3.20)
project(m3_7_ej2_nearest_obstacle_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)

# Sin PCL: para leer x, y, z basta el iterador de sensor_msgs
# (sensor_msgs/point_cloud2_iterator.hpp), que viene con sensor_msgs.
add_executable(nearest_obstacle src/nearest_obstacle.cpp)
target_compile_features(nearest_obstacle PUBLIC cxx_std_20)
# Rolling: target_link_libraries con ${pkg_TARGETS} (ament_target_dependencies
# está obsoleto).
target_link_libraries(nearest_obstacle
  ${rclcpp_TARGETS} ${sensor_msgs_TARGETS} ${geometry_msgs_TARGETS})

install(TARGETS nearest_obstacle DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
