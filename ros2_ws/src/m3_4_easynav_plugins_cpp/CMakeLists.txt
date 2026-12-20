# CMakeLists.txt de m3_4_easynav_plugins_cpp: un plugin de controlador para EasyNav.
# Un plugin es una BIBLIOTECA compartida (no un ejecutable) que EasyNav carga en
# tiempo de ejecución con pluginlib.
cmake_minimum_required(VERSION 3.20)
project(m3_4_easynav_plugins_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias ------------------------------------------------------------
find_package(ament_cmake REQUIRED)
find_package(easynav_common REQUIRED)
find_package(easynav_core REQUIRED)
find_package(pluginlib REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(nav_msgs REQUIRED)

# --- Biblioteca del plugin ---------------------------------------------------
# SHARED: pluginlib abre la biblioteca con dlopen().
# ERROR TÍPICO: crear una biblioteca estática (o un ejecutable); pluginlib no la
# puede cargar.
add_library(carrot_controller SHARED src/carrot_controller.cpp)
target_compile_features(carrot_controller PUBLIC c_std_17 cxx_std_20)
target_include_directories(carrot_controller PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include/${PROJECT_NAME}>)
# Targets exportados (forma moderna, sin ament_target_dependencies, obsoleto).
target_link_libraries(carrot_controller PUBLIC
  easynav_common::easynav_common
  easynav_core::easynav_core
  pluginlib::pluginlib
  rclcpp::rclcpp
  ${geometry_msgs_TARGETS}
  ${nav_msgs_TARGETS})

# Registro del plugin: el XML se asocia al paquete de la CLASE BASE
# (easynav_core), que es donde pluginlib busca los plugins de controlador.
# ERROR TÍPICO: poner aquí el nombre de este paquete; EasyNav no ve el plugin.
pluginlib_export_plugin_description_file(easynav_core carrot_controller_plugins.xml)

install(DIRECTORY include/ DESTINATION include/${PROJECT_NAME})
install(TARGETS carrot_controller
  EXPORT export_${PROJECT_NAME}
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)
install(DIRECTORY config launch DESTINATION share/${PROJECT_NAME})

# --- Tests -------------------------------------------------------------------
if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  # Test unitario: carga el plugin con pluginlib (como hace EasyNav) y comprueba
  # el mando que calcula con un NavState preparado a mano.
  find_package(ament_cmake_gtest REQUIRED)
  find_package(rclcpp_lifecycle REQUIRED)
  ament_add_gtest(test_carrot_controller test/test_carrot_controller.cpp)
  target_link_libraries(test_carrot_controller carrot_controller
    rclcpp_lifecycle::rclcpp_lifecycle)
endif()

ament_export_include_directories("include/${PROJECT_NAME}")
ament_export_targets(export_${PROJECT_NAME})
ament_export_dependencies(easynav_common easynav_core pluginlib rclcpp geometry_msgs nav_msgs)
ament_package()
