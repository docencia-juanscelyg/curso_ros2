# CMakeLists.txt de m2_8_ej3_bag_regression_cpp (solución 2.8, ejercicio 3).
#
# Un único gtest que lee el bag de test/data y comprueba propiedades de
# seguridad con la biblioteca safety_filter de m2_8_testing_cpp.
cmake_minimum_required(VERSION 3.20)
project(m2_8_ej3_bag_regression_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(m2_8_testing_cpp REQUIRED)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  find_package(ament_cmake_gtest REQUIRED)
  find_package(rclcpp REQUIRED)
  find_package(geometry_msgs REQUIRED)
  find_package(sensor_msgs REQUIRED)
  find_package(rosbag2_cpp REQUIRED)
  ament_add_gtest(test_sim_bag_properties test/test_sim_bag_properties.cpp)
  target_link_libraries(test_sim_bag_properties
    m2_8_testing_cpp::safety_filter ${rclcpp_TARGETS} ${rosbag2_cpp_TARGETS}
    ${geometry_msgs_TARGETS} ${sensor_msgs_TARGETS})
  # La ruta del bag (en el código fuente) llega al test como una macro.
  target_compile_definitions(test_sim_bag_properties PRIVATE
    SIM_BAG_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/data/sim_braking")
endif()

ament_package()
