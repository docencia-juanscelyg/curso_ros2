# CMakeLists.txt del módulo 2.2 (URDF y xacro, C++).
cmake_minimum_required(VERSION 3.20)
project(m2_2_urdf_xacro_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)

add_executable(wheel_spinner src/wheel_spinner.cpp)
target_compile_features(wheel_spinner PUBLIC c_std_17 cxx_std_20)
target_link_libraries(wheel_spinner ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})

install(TARGETS wheel_spinner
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
