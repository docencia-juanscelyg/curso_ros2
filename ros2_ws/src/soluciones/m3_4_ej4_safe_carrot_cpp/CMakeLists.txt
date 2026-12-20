# CMakeLists.txt de m3_4_ej4_safe_carrot_cpp: un plugin de controlador que
# HEREDA del CarrotController de m3_4_easynav_plugins_cpp.
cmake_minimum_required(VERSION 3.20)
project(m3_4_ej4_safe_carrot_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(easynav_common REQUIRED)
find_package(easynav_core REQUIRED)
# PointPerception y PointPerceptionsOpsView.
find_package(easynav_sensors REQUIRED)
# La clase base, exportada por el paquete del módulo 3.4.
find_package(m3_4_easynav_plugins_cpp REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)

add_library(safe_carrot_controller SHARED src/safe_carrot_controller.cpp)
target_compile_features(safe_carrot_controller PUBLIC c_std_17 cxx_std_20)
target_include_directories(safe_carrot_controller PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include/${PROJECT_NAME}>)
# m3_4_easynav_plugins_cpp::carrot_controller: target exportado con
# ament_export_targets en el otro paquete. Enlazar con él da la implementación
# de la clase base y sus include.
target_link_libraries(safe_carrot_controller PUBLIC
  m3_4_easynav_plugins_cpp::carrot_controller
  easynav_common::easynav_common
  easynav_core::easynav_core
  easynav_sensors::easynav_sensors
  pluginlib::pluginlib
  rclcpp::rclcpp
  ${geometry_msgs_TARGETS})

pluginlib_export_plugin_description_file(easynav_core safe_carrot_plugins.xml)

install(DIRECTORY include/ DESTINATION include/${PROJECT_NAME})
install(TARGETS safe_carrot_controller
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
  ament_add_gtest(test_safe_carrot test/test_safe_carrot.cpp)
  target_link_libraries(test_safe_carrot safe_carrot_controller
    rclcpp_lifecycle::rclcpp_lifecycle)
endif()

ament_export_include_directories("include/${PROJECT_NAME}")
ament_export_targets(export_${PROJECT_NAME})
ament_export_dependencies(
  easynav_common easynav_core easynav_sensors m3_4_easynav_plugins_cpp pluginlib rclcpp
  geometry_msgs)
ament_package()
