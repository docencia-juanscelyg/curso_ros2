# CMakeLists.txt de un paquete ament_cmake (C++). colcon invoca CMake por nosotros.
cmake_minimum_required(VERSION 3.20)
project(m1_3_topics_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias -----------------------------------------------------------
# Cada find_package debe tener su <depend> en package.xml (rosdep lo instala).
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)

# --- Ejecutables ------------------------------------------------------------
# Se enlaza con los targets exportados (${paquete}_TARGETS): es la forma
# moderna; ament_target_dependencies está obsoleto en Rolling.
add_executable(range_sensor src/range_sensor.cpp)
target_compile_features(range_sensor PUBLIC c_std_17 cxx_std_20)
target_link_libraries(range_sensor ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})
add_executable(obstacle_warner src/obstacle_warner.cpp)
target_compile_features(obstacle_warner PUBLIC c_std_17 cxx_std_20)
target_link_libraries(obstacle_warner ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})
add_executable(range_stats src/range_stats.cpp)
target_compile_features(range_stats PUBLIC c_std_17 cxx_std_20)
target_link_libraries(range_stats ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})

# Instalación en lib/<paquete>, donde los busca `ros2 run`.
# ERROR TÍPICO: olvidar install() -> "No executable found".
install(TARGETS range_sensor obstacle_warner range_stats
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Sin cabeceras de copyright y fuera de un repositorio git: se omiten esos linters.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
