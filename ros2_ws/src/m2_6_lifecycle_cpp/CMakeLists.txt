# CMakeLists.txt de un paquete ament_cmake (C++). colcon invoca CMake por nosotros.
cmake_minimum_required(VERSION 3.20)
project(m2_6_lifecycle_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias: cada find_package tiene su <depend> en package.xml ---------
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(lifecycle_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)

# --- Ejecutables -------------------------------------------------------------
# Enlazamos con los targets exportados (${paquete}_TARGETS): es la forma moderna;
# ament_target_dependencies está obsoleto en Rolling.
add_executable(lidar_driver src/lidar_driver.cpp)
target_compile_features(lidar_driver PUBLIC c_std_17 cxx_std_20)
target_link_libraries(lidar_driver ${rclcpp_TARGETS} ${rclcpp_lifecycle_TARGETS} ${lifecycle_msgs_TARGETS} ${sensor_msgs_TARGETS})

# Instalación en lib/<paquete>, que es donde los busca `ros2 run`.
# ERROR TÍPICO: olvidar install(); compila pero "No executable found".
install(TARGETS lidar_driver
  DESTINATION lib/${PROJECT_NAME})

# Archivos de launch: se instalan en share/<paquete>/, donde los busca `ros2 launch`.
install(DIRECTORY launch
  DESTINATION share/${PROJECT_NAME})

# --- Tests (linters) -----------------------------------------------------------
if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Sin cabecera de copyright y fuera de un repositorio git: desactivamos
  # copyright y cpplint, igual que la plantilla de `ros2 pkg create`.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
