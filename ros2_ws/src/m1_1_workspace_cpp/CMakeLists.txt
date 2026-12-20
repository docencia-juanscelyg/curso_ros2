# CMakeLists.txt de un paquete ament_cmake (C++).
# colcon invoca CMake por nosotros: no hace falta ejecutar cmake/make a mano.
cmake_minimum_required(VERSION 3.20)
project(m1_1_workspace_cpp)

# Activamos todos los avisos del compilador: así detectamos errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias ------------------------------------------------------------
# Cada find_package debe tener su <depend> correspondiente en package.xml;
# si no, rosdep no la instalará y la compilación fallará en otra máquina.
find_package(ament_cmake REQUIRED)
find_package(ament_index_cpp REQUIRED)
find_package(rclcpp REQUIRED)

# --- Ejecutables -------------------------------------------------------------
add_executable(workspace_info src/workspace_info.cpp)
# Rolling compila con C++20 (lo que genera `ros2 pkg create`).
target_compile_features(workspace_info PUBLIC c_std_17 cxx_std_20)
# Enlazamos contra los targets exportados por cada dependencia (forma moderna;
# ament_target_dependencies está obsoleto en Rolling).
target_link_libraries(workspace_info ${ament_index_cpp_TARGETS} ${rclcpp_TARGETS})

# Instalamos los ejecutables en lib/<paquete>, que es donde los busca `ros2 run`.
# ERROR TÍPICO: olvidar install(); el paquete compila pero `ros2 run`
# responde "No executable found".
install(TARGETS workspace_info
  DESTINATION lib/${PROJECT_NAME})

# --- Tests -------------------------------------------------------------------
if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Los archivos no llevan cabecera de copyright: desactivamos ese linter.
  set(ament_cmake_copyright_FOUND TRUE)
  # cpplint solo funciona dentro de un repositorio git: lo desactivamos.
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
