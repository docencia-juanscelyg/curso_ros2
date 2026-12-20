# CMakeLists.txt de m1_8_ej3_distance_cpp (C++).
cmake_minimum_required(VERSION 3.20)
project(m1_8_ej3_distance_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
# rclcpp aporta rclcpp::Serialization; rosbag2_cpp, el lector de bags.
find_package(rclcpp REQUIRED)
find_package(rosbag2_cpp REQUIRED)
find_package(rosbag2_storage REQUIRED)
find_package(turtlesim_msgs REQUIRED)

add_executable(bag_distance src/bag_distance.cpp)
target_compile_features(bag_distance PUBLIC c_std_17 cxx_std_20)
target_link_libraries(bag_distance
  ${rclcpp_TARGETS} ${rosbag2_cpp_TARGETS} ${rosbag2_storage_TARGETS} ${turtlesim_msgs_TARGETS})

install(TARGETS bag_distance
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
