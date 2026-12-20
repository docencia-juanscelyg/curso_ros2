# CMakeLists.txt de m3_4_ej2_straight_planner_cpp: un plugin de PLANIFICADOR
# para EasyNav (biblioteca compartida que se carga con pluginlib).
cmake_minimum_required(VERSION 3.20)
project(m3_4_ej2_straight_planner_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(easynav_common REQUIRED)
find_package(easynav_core REQUIRED)
# Costmap2D y los valores de coste (LETHAL_OBSTACLE...).
find_package(easynav_costmap_common REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)

add_library(straight_line_planner SHARED src/straight_line_planner.cpp)
target_compile_features(straight_line_planner PUBLIC c_std_17 cxx_std_20)
target_include_directories(straight_line_planner PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include/${PROJECT_NAME}>)
target_link_libraries(straight_line_planner PUBLIC
  easynav_common::easynav_common
  easynav_core::easynav_core
  easynav_costmap_common::easynav_costmap_common
  pluginlib::pluginlib
  rclcpp::rclcpp
  ${geometry_msgs_TARGETS}
  ${nav_msgs_TARGETS})

# El XML se registra para easynav_core, el paquete de la clase base.
pluginlib_export_plugin_description_file(easynav_core straight_line_planner_plugins.xml)

install(DIRECTORY include/ DESTINATION include/${PROJECT_NAME})
install(TARGETS straight_line_planner
  EXPORT export_${PROJECT_NAME}
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)
install(DIRECTORY config launch DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  find_package(ament_cmake_gtest REQUIRED)
  find_package(rclcpp_lifecycle REQUIRED)
  ament_add_gtest(test_straight_line_planner test/test_straight_line_planner.cpp)
  target_link_libraries(test_straight_line_planner straight_line_planner
    rclcpp_lifecycle::rclcpp_lifecycle)
endif()

ament_export_include_directories("include/${PROJECT_NAME}")
ament_export_targets(export_${PROJECT_NAME})
ament_export_dependencies(
  easynav_common easynav_core easynav_costmap_common pluginlib rclcpp geometry_msgs nav_msgs)
ament_package()
