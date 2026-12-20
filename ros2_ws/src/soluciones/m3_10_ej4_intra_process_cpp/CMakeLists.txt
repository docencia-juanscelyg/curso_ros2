# CMakeLists.txt de la solución del ejercicio 4 del módulo 3.10 (C++).
cmake_minimum_required(VERSION 3.20)
project(m3_10_ej4_intra_process_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# Release por defecto: para medir rendimiento hay que compilar optimizado.
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)

add_executable(latency_intra src/latency_intra.cpp)
target_compile_features(latency_intra PUBLIC c_std_17 cxx_std_20)
target_link_libraries(latency_intra ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})

install(TARGETS latency_intra
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
