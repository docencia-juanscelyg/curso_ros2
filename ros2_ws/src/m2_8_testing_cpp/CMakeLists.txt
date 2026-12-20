# CMakeLists.txt de m2_8_testing_cpp (módulo 2.8).
#
# Estructura pensada para probar:
#  - safety_filter: biblioteca SIN dependencias de ROS con la lógica.
#  - safety_filter_node: ejecutable fino que la usa.
#  - tests: gtest de la lógica, gtest de regresión con un bag y un test de
#    integración con launch_testing.
cmake_minimum_required(VERSION 3.20)
project(m2_8_testing_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)

# --- Biblioteca con la lógica -------------------------------------------------
add_library(safety_filter src/safety_filter.cpp)
target_compile_features(safety_filter PUBLIC c_std_17 cxx_std_20)
# BUILD_INTERFACE/INSTALL_INTERFACE: la cabecera se busca en include/ al
# compilar este paquete y en include/${PROJECT_NAME} una vez instalado.
target_include_directories(safety_filter PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include/${PROJECT_NAME}>)

# --- Nodo ---------------------------------------------------------------------
add_executable(safety_filter_node src/safety_filter_node.cpp)
target_link_libraries(safety_filter_node
  safety_filter ${rclcpp_TARGETS} ${geometry_msgs_TARGETS} ${sensor_msgs_TARGETS})

install(DIRECTORY include/ DESTINATION include/${PROJECT_NAME})
# EXPORT: otros paquetes (las soluciones de los ejercicios) pueden enlazar la
# biblioteca con find_package(m2_8_testing_cpp) y m2_8_testing_cpp::safety_filter.
install(TARGETS safety_filter EXPORT export_${PROJECT_NAME}
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)
install(TARGETS safety_filter_node DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  # Tests unitarios: un ejecutable gtest que ctest (y colcon test) ejecuta.
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_safety_filter test/test_safety_filter.cpp)
  target_link_libraries(test_safety_filter safety_filter)

  # Regresión con bag: la ruta del bag llega al código como una macro.
  find_package(rosbag2_cpp REQUIRED)
  ament_add_gtest(test_regression_bag test/test_regression_bag.cpp)
  target_link_libraries(test_regression_bag
    safety_filter ${rclcpp_TARGETS} ${rosbag2_cpp_TARGETS}
    ${geometry_msgs_TARGETS} ${sensor_msgs_TARGETS})
  target_compile_definitions(test_regression_bag PRIVATE
    REGRESSION_BAG_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/data/safety_regression")

  # Integración: launch_testing con el ejecutor aislado de ament_cmake_ros,
  # que da a cada test su propio dominio ROS (como en la guía oficial).
  find_package(ament_cmake_ros REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)
  function(add_ros_isolated_launch_test path)
    set(RUNNER "${ament_cmake_ros_DIR}/run_test_isolated.py")
    add_launch_test("${path}" RUNNER "${RUNNER}" ${ARGN})
  endfunction()
  add_ros_isolated_launch_test(test/test_safety_filter_launch.py)
endif()

ament_export_targets(export_${PROJECT_NAME} HAS_LIBRARY_TARGET)
ament_package()
