# CMakeLists.txt de m3_9_distributed_cpp: monitor de una flota de robots.
cmake_minimum_required(VERSION 3.20)
project(m3_9_distributed_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(std_msgs REQUIRED)

add_executable(fleet_monitor src/fleet_monitor.cpp)
target_compile_features(fleet_monitor PUBLIC cxx_std_20)
# Rolling: target_link_libraries con ${pkg_TARGETS} (ament_target_dependencies
# está obsoleto).
target_link_libraries(fleet_monitor ${rclcpp_TARGETS} ${nav_msgs_TARGETS} ${std_msgs_TARGETS})

install(TARGETS fleet_monitor DESTINATION lib/${PROJECT_NAME})
# Los launch se instalan en share/<paquete>/launch, donde los busca ros2 launch.
install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
