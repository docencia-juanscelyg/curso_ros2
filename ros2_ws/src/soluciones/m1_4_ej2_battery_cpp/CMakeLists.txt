# CMakeLists.txt de un paquete ament_cmake (C++). colcon invoca CMake por nosotros.
cmake_minimum_required(VERSION 3.20)
project(m1_4_ej2_battery_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias -----------------------------------------------------------
# Cada find_package debe tener su <depend> en package.xml (rosdep lo instala).
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(soluciones_interfaces REQUIRED)

# --- Ejecutables ------------------------------------------------------------
# Se enlaza con los targets exportados (${paquete}_TARGETS): es la forma
# moderna; ament_target_dependencies está obsoleto en Rolling.
add_executable(battery_monitor src/battery_monitor.cpp)
target_compile_features(battery_monitor PUBLIC c_std_17 cxx_std_20)
target_link_libraries(battery_monitor ${rclcpp_TARGETS} ${soluciones_interfaces_TARGETS})

# Instalación en lib/<paquete>, donde los busca `ros2 run`.
# ERROR TÍPICO: olvidar install() -> "No executable found".
install(TARGETS battery_monitor
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Sin cabeceras de copyright y fuera de un repositorio git: se omiten esos linters.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
