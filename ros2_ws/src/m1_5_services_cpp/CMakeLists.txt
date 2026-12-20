# CMakeLists.txt de un paquete ament_cmake (C++). colcon invoca CMake por nosotros.
cmake_minimum_required(VERSION 3.20)
project(m1_5_services_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias: cada find_package tiene su <depend> en package.xml ---------
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(curso_interfaces REQUIRED)

# --- Ejecutables -------------------------------------------------------------
# Enlazamos con los targets exportados (${paquete}_TARGETS): es la forma moderna;
# ament_target_dependencies está obsoleto en Rolling.
add_executable(waypoint_server src/waypoint_server.cpp)
target_compile_features(waypoint_server PUBLIC c_std_17 cxx_std_20)
target_link_libraries(waypoint_server ${rclcpp_TARGETS} ${curso_interfaces_TARGETS})

add_executable(waypoint_client src/waypoint_client.cpp)
target_compile_features(waypoint_client PUBLIC c_std_17 cxx_std_20)
target_link_libraries(waypoint_client ${rclcpp_TARGETS} ${curso_interfaces_TARGETS})

# Instalación en lib/<paquete>, que es donde los busca `ros2 run`.
# ERROR TÍPICO: olvidar install(); compila pero "No executable found".
install(TARGETS waypoint_server waypoint_client
  DESTINATION lib/${PROJECT_NAME})

# --- Tests (linters) -----------------------------------------------------------
if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Sin cabecera de copyright en los archivos y fuera de un repositorio git:
  # desactivamos copyright y cpplint, igual que la plantilla de `ros2 pkg create`.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
