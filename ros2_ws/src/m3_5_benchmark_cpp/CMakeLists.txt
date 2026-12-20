# CMakeLists.txt de m3_5_benchmark_cpp (módulo 3.5): nodo nav_benchmark y test
# unitario de las métricas (cabecera sin ROS, include/m3_5_benchmark_cpp/metrics.hpp).
cmake_minimum_required(VERSION 3.20)
project(m3_5_benchmark_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias -----------------------------------------------------------
# Cada find_package debe tener su <depend> en package.xml (rosdep lo instala).
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_action REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(nav2_msgs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(m3_5_benchmark_interfaces REQUIRED)

# --- Nodo -------------------------------------------------------------------
add_executable(nav_benchmark src/nav_benchmark.cpp)
target_compile_features(nav_benchmark PUBLIC c_std_17 cxx_std_20)
target_include_directories(nav_benchmark PRIVATE
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>)
# Enlazamos con los targets exportados (${paquete}_TARGETS): ament_target_dependencies
# está obsoleto en Rolling.
target_link_libraries(nav_benchmark
  ${rclcpp_TARGETS} ${rclcpp_action_TARGETS} ${geometry_msgs_TARGETS} ${nav_msgs_TARGETS}
  ${nav2_msgs_TARGETS} ${tf2_TARGETS} ${tf2_ros_TARGETS} ${m3_5_benchmark_interfaces_TARGETS})

install(TARGETS nav_benchmark
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  # Test unitario de las métricas: no necesita ROS.
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_metrics test/test_metrics.cpp)
  target_compile_features(test_metrics PUBLIC cxx_std_20)
  target_include_directories(test_metrics PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/include)
endif()

ament_package()
