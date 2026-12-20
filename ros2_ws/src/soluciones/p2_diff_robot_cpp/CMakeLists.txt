# CMakeLists.txt del proyecto P2 (versión C++).
cmake_minimum_required(VERSION 3.20)
project(p2_diff_robot_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(visualization_msgs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(tf2_geometry_msgs REQUIRED)

# Lógica pura en su propia biblioteca: la usan el nodo y los tests (gtest)
# sin arrastrar ROS. Es lo que permite probarla en milisegundos.
add_library(guard_logic src/guard_logic.cpp)
target_include_directories(guard_logic PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include/${PROJECT_NAME}>)
target_compile_features(guard_logic PUBLIC c_std_17 cxx_std_20)

add_executable(collision_guard src/collision_guard.cpp)
# target_link_libraries con los targets exportados (${pkg_TARGETS});
# ament_target_dependencies está obsoleto en Rolling.
target_link_libraries(collision_guard
  guard_logic
  rclcpp::rclcpp
  rclcpp_lifecycle::rclcpp_lifecycle
  ${geometry_msgs_TARGETS}
  ${sensor_msgs_TARGETS})

add_executable(obstacle_tracker src/obstacle_tracker.cpp)
target_compile_features(obstacle_tracker PUBLIC c_std_17 cxx_std_20)
target_link_libraries(obstacle_tracker
  rclcpp::rclcpp
  tf2::tf2
  tf2_ros::tf2_ros
  tf2_geometry_msgs::tf2_geometry_msgs
  ${geometry_msgs_TARGETS}
  ${sensor_msgs_TARGETS}
  ${visualization_msgs_TARGETS})

install(TARGETS guard_logic collision_guard obstacle_tracker
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY include/ DESTINATION include/${PROJECT_NAME})
install(DIRECTORY launch config rviz DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  # Tests unitarios de la lógica (gtest).
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_guard_logic test/test_guard_logic.cpp)
  target_link_libraries(test_guard_logic guard_logic)

  # Test de integración: lanza collision_guard y comprueba sus topics.
  find_package(launch_testing_ament_cmake REQUIRED)
  add_launch_test(test/test_guard_launch.py TIMEOUT 60)
endif()

ament_package()
