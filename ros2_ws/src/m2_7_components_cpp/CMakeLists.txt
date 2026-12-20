# CMakeLists.txt de m2_7_components_cpp (módulo 2.7).
#
# Un componente es una BIBLIOTECA compartida (no un ejecutable) que contiene una
# clase derivada de rclcpp::Node registrada con RCLCPP_COMPONENTS_REGISTER_NODE.
# El contenedor (component_container) la carga en tiempo de ejecución con
# class_loader, igual que un plugin.
cmake_minimum_required(VERSION 3.20)
project(m2_7_components_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_components REQUIRED)
find_package(sensor_msgs REQUIRED)

# --- Componentes: una biblioteca SHARED por nodo -----------------------------
# ERROR TÍPICO: declarar la biblioteca como STATIC; el contenedor no puede
# cargarla con dlopen y `ros2 component load` falla con "Failed to load library".
add_library(camera_sim_component SHARED src/camera_sim.cpp)
target_compile_features(camera_sim_component PUBLIC c_std_17 cxx_std_20)
target_link_libraries(camera_sim_component
  ${rclcpp_TARGETS} ${rclcpp_components_TARGETS} ${sensor_msgs_TARGETS})

add_library(image_processor_component SHARED src/image_processor.cpp)
target_compile_features(image_processor_component PUBLIC c_std_17 cxx_std_20)
target_link_libraries(image_processor_component
  ${rclcpp_TARGETS} ${rclcpp_components_TARGETS} ${sensor_msgs_TARGETS})

# rclcpp_components_register_node hace dos cosas:
#  1. Añade la clase al índice de recursos de ament (así `ros2 component types`
#     la lista y el contenedor sabe en qué biblioteca está).
#  2. Genera un ejecutable (EXECUTABLE) que crea el nodo y hace spin: el mismo
#     código sirve como componente y como programa independiente.
rclcpp_components_register_node(camera_sim_component
  PLUGIN "m2_7_components_cpp::CameraSim"
  EXECUTABLE camera_sim)
rclcpp_components_register_node(image_processor_component
  PLUGIN "m2_7_components_cpp::ImageProcessor"
  EXECUTABLE image_processor)

# Las bibliotecas van a lib/ (donde las busca class_loader); los ejecutables
# generados ya los instala rclcpp_components_register_node.
install(TARGETS camera_sim_component image_processor_component
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)

install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
