# CMakeLists.txt de m3_6_ros2_control_cpp: un plugin de hardware para ros2_control
# (biblioteca compartida + pluginlib) y un nodo cliente del controller_manager.
cmake_minimum_required(VERSION 3.20)
project(m3_6_ros2_control_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias -----------------------------------------------------------
find_package(ament_cmake REQUIRED)
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(controller_manager_msgs REQUIRED)

# --- Plugin de hardware -----------------------------------------------------
# Un plugin es una biblioteca COMPARTIDA (SHARED): el controller_manager la
# abre en tiempo de ejecución con pluginlib, no se enlaza con ningún ejecutable.
add_library(${PROJECT_NAME} SHARED src/diffbot_sim_hardware.cpp)
target_compile_features(${PROJECT_NAME} PUBLIC cxx_std_20)
target_include_directories(${PROJECT_NAME} PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include/${PROJECT_NAME}>)
# ament_target_dependencies está obsoleto en Rolling: enlazamos con los targets.
target_link_libraries(${PROJECT_NAME} PUBLIC
  ${hardware_interface_TARGETS} ${rclcpp_TARGETS} ${rclcpp_lifecycle_TARGETS}
  pluginlib::pluginlib)

# Registra m3_6_ros2_control_cpp.xml en el índice de ament para que pluginlib
# encuentre la clase al buscar plugins de hardware_interface.
# ERROR TÍPICO: olvidar esta línea: "class ... does not exist".
pluginlib_export_plugin_description_file(hardware_interface m3_6_ros2_control_cpp.xml)

install(TARGETS ${PROJECT_NAME}
  EXPORT export_${PROJECT_NAME}
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)
install(DIRECTORY include/ DESTINATION include/${PROJECT_NAME})

# --- Cliente del controller_manager -----------------------------------------
add_executable(controller_client src/controller_client.cpp)
target_compile_features(controller_client PUBLIC cxx_std_20)
target_link_libraries(controller_client ${rclcpp_TARGETS} ${controller_manager_msgs_TARGETS})
install(TARGETS controller_client DESTINATION lib/${PROJECT_NAME})

install(DIRECTORY launch urdf rviz DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_export_targets(export_${PROJECT_NAME} HAS_LIBRARY_TARGET)
ament_export_dependencies(hardware_interface pluginlib rclcpp rclcpp_lifecycle)
ament_package()
