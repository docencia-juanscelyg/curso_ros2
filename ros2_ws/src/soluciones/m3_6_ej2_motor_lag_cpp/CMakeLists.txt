# CMakeLists.txt de m3_6_ej2_motor_lag_cpp: plugin de hardware con inercia de motor.
cmake_minimum_required(VERSION 3.20)
project(m3_6_ej2_motor_lag_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)

# Plugin: biblioteca compartida que el controller_manager carga con pluginlib.
add_library(${PROJECT_NAME} SHARED src/motor_lag_hardware.cpp)
target_compile_features(${PROJECT_NAME} PUBLIC cxx_std_20)
target_link_libraries(${PROJECT_NAME} PUBLIC
  ${hardware_interface_TARGETS} ${rclcpp_TARGETS} ${rclcpp_lifecycle_TARGETS}
  pluginlib::pluginlib)
pluginlib_export_plugin_description_file(hardware_interface m3_6_ej2_motor_lag_cpp.xml)

install(TARGETS ${PROJECT_NAME}
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)
install(DIRECTORY launch urdf DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
