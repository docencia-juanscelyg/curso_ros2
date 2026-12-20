# CMakeLists.txt de un paquete ament_cmake (C++).
# colcon invoca CMake por nosotros: no hace falta ejecutar cmake/make a mano.
cmake_minimum_required(VERSION 3.20)
project(m0_0_hello_cpp)

# Activamos todos los avisos del compilador: así detectamos errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias ------------------------------------------------------------
# Cada find_package debe tener su <depend> correspondiente en package.xml;
# si no, rosdep no la instalará y la compilación fallará en otra máquina.
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)

# --- Ejecutable --------------------------------------------------------------
add_executable(hello_node src/hello_node.cpp)
# Rolling compila con C++20 (lo que genera `ros2 pkg create`).
target_compile_features(hello_node PUBLIC c_std_17 cxx_std_20)
# Enlazamos contra los targets exportados por rclcpp (forma moderna, sin
# ament_target_dependencies, que está obsoleto en Rolling).
target_link_libraries(hello_node ${rclcpp_TARGETS})

# Instalamos el ejecutable en lib/<paquete>, que es donde lo busca `ros2 run`.
# ERROR TÍPICO: olvidar install(); el paquete compila pero `ros2 run`
# responde "No executable found".
install(TARGETS hello_node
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
