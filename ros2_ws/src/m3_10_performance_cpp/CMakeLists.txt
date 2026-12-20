# CMakeLists.txt de un paquete ament_cmake (C++). colcon invoca CMake por nosotros.
cmake_minimum_required(VERSION 3.20)
project(m3_10_performance_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# Sin tipo de compilación, CMake compila SIN optimizar (-O0). Para medir
# rendimiento eso falsea los resultados: por defecto usamos Release.
# ERROR TÍPICO: comparar Python con un C++ compilado sin optimizaciones.
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

# --- Dependencias -----------------------------------------------------------
# Cada find_package debe tener su <depend> en package.xml (rosdep lo instala).
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)

# --- Ejecutables ------------------------------------------------------------
# latency_ping y latency_pong comparten src/latency_stats.hpp (solo cabecera).
# Enlazamos con los targets exportados (${paquete}_TARGETS):
# ament_target_dependencies está obsoleto en Rolling.
foreach(node latency_ping latency_pong)
  add_executable(${node} src/${node}.cpp)
  target_compile_features(${node} PUBLIC c_std_17 cxx_std_20)
  target_link_libraries(${node} ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})
endforeach()

install(TARGETS latency_ping latency_pong
  DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Sin cabeceras de copyright y fuera de un repositorio git: se omiten esos linters.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  # Test unitario de las estadísticas (no arranca ROS).
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_latency_stats test/test_latency_stats.cpp)
  target_include_directories(test_latency_stats PRIVATE src)
  target_compile_features(test_latency_stats PUBLIC cxx_std_20)
  target_link_libraries(test_latency_stats ${rclcpp_TARGETS})
endif()

ament_package()
