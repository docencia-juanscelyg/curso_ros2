# CMakeLists.txt de la solución del ejercicio 2 del módulo 3.8 (C++).
cmake_minimum_required(VERSION 3.20)
project(m3_8_ej2_scene_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(moveit_msgs REQUIRED)
find_package(shape_msgs REQUIRED)

add_executable(scene_builder src/scene_builder.cpp)
target_compile_features(scene_builder PUBLIC c_std_17 cxx_std_20)
# Solo mensajes y servicios: no hace falta enlazar con ninguna biblioteca de MoveIt.
target_link_libraries(scene_builder
  ${rclcpp_TARGETS} ${geometry_msgs_TARGETS} ${moveit_msgs_TARGETS} ${shape_msgs_TARGETS})

install(TARGETS scene_builder
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
