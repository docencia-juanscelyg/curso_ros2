# CMakeLists.txt del módulo 2.1 (TF2, C++). Ver m0_0_hello_cpp para el detalle
# de cada instrucción.
cmake_minimum_required(VERSION 3.20)
project(m2_1_tf2_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(tf2_geometry_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)

# Cada paquete exporta sus objetivos en <paquete>_TARGETS. Enlazar con ellos
# aporta cabeceras, bibliotecas y flags. (ament_target_dependencies está
# obsoleto en Rolling: no lo uses.)
add_executable(frame_broadcaster src/frame_broadcaster.cpp)
target_compile_features(frame_broadcaster PUBLIC c_std_17 cxx_std_20)
target_link_libraries(frame_broadcaster
  ${rclcpp_TARGETS} ${tf2_TARGETS} ${tf2_ros_TARGETS} ${geometry_msgs_TARGETS})

add_executable(point_transformer src/point_transformer.cpp)
target_compile_features(point_transformer PUBLIC c_std_17 cxx_std_20)
target_link_libraries(point_transformer
  ${rclcpp_TARGETS} ${tf2_TARGETS} ${tf2_ros_TARGETS}
  ${tf2_geometry_msgs_TARGETS} ${geometry_msgs_TARGETS})

install(TARGETS frame_broadcaster point_transformer
  DESTINATION lib/${PROJECT_NAME})
# ERROR TÍPICO: olvidar instalar launch/ y rviz/; `ros2 launch` no los encuentra.
install(DIRECTORY launch rviz
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
