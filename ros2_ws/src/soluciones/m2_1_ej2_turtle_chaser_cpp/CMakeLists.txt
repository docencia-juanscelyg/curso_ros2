# CMakeLists.txt de la solución del ejercicio 2 del módulo 2.1 (C++).
cmake_minimum_required(VERSION 3.20)
project(m2_1_ej2_turtle_chaser_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(turtlesim_msgs REQUIRED)

add_executable(turtle_tf_broadcaster src/turtle_tf_broadcaster.cpp)
target_compile_features(turtle_tf_broadcaster PUBLIC c_std_17 cxx_std_20)
target_link_libraries(turtle_tf_broadcaster
  ${rclcpp_TARGETS} ${tf2_TARGETS} ${tf2_ros_TARGETS}
  ${geometry_msgs_TARGETS} ${turtlesim_msgs_TARGETS})

add_executable(turtle_chaser src/turtle_chaser.cpp)
target_compile_features(turtle_chaser PUBLIC c_std_17 cxx_std_20)
target_link_libraries(turtle_chaser
  ${rclcpp_TARGETS} ${tf2_TARGETS} ${tf2_ros_TARGETS}
  ${geometry_msgs_TARGETS} ${turtlesim_msgs_TARGETS})

install(TARGETS turtle_tf_broadcaster turtle_chaser
  DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
