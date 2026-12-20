# CMakeLists.txt de un paquete ament_cmake (C++). colcon invoca CMake por nosotros.
cmake_minimum_required(VERSION 3.20)
project(m2_3_gazebo_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias -----------------------------------------------------------
# Cada find_package debe tener su <depend> en package.xml (rosdep lo instala).
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)

# --- Ejecutable -------------------------------------------------------------
# Enlazamos con los targets exportados (${paquete}_TARGETS): ament_target_dependencies
# está obsoleto en Rolling.
add_executable(safety_stop src/safety_stop.cpp)
target_compile_features(safety_stop PUBLIC c_std_17 cxx_std_20)
target_link_libraries(safety_stop
  ${rclcpp_TARGETS} ${sensor_msgs_TARGETS} ${geometry_msgs_TARGETS})

install(TARGETS safety_stop
  DESTINATION lib/${PROJECT_NAME})

# El launch se instala en share/<paquete>/launch, donde lo busca `ros2 launch`.
# ERROR TÍPICO: olvidar este install(DIRECTORY ...) en un paquete C++.
install(DIRECTORY launch
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Sin cabeceras de copyright y fuera de un repositorio git: se omiten esos linters.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
