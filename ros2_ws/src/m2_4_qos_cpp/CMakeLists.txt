# CMakeLists.txt de un paquete ament_cmake (C++). colcon invoca CMake por nosotros.
cmake_minimum_required(VERSION 3.20)
project(m2_4_qos_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias -----------------------------------------------------------
# Cada find_package debe tener su <depend> en package.xml (rosdep lo instala).
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(nav_msgs REQUIRED)

# --- Ejecutables ------------------------------------------------------------
# qos_talker y qos_listener comparten src/qos_utils.hpp (solo cabecera), así que
# no hace falta una biblioteca. Enlazamos con los targets exportados
# (${paquete}_TARGETS): ament_target_dependencies está obsoleto en Rolling.
foreach(node qos_talker qos_listener)
  add_executable(${node} src/${node}.cpp)
  target_compile_features(${node} PUBLIC c_std_17 cxx_std_20)
  target_link_libraries(${node} ${rclcpp_TARGETS} ${std_msgs_TARGETS})
endforeach()

add_executable(map_publisher src/map_publisher.cpp)
target_compile_features(map_publisher PUBLIC c_std_17 cxx_std_20)
target_link_libraries(map_publisher ${rclcpp_TARGETS} ${nav_msgs_TARGETS})

install(TARGETS qos_talker qos_listener map_publisher
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Sin cabeceras de copyright y fuera de un repositorio git: se omiten esos linters.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
