# CMakeLists.txt de m3_9_ej3_mcu_imu_cpp (módulo 3.9, ejercicio 3).
cmake_minimum_required(VERSION 3.20)
project(m3_9_ej3_mcu_imu_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)

add_executable(mcu_imu src/mcu_imu.cpp)
target_compile_features(mcu_imu PUBLIC cxx_std_20)
# Rolling: target_link_libraries con ${pkg_TARGETS} (ament_target_dependencies
# está obsoleto).
target_link_libraries(mcu_imu
  ${rclcpp_TARGETS} ${sensor_msgs_TARGETS})

install(TARGETS mcu_imu DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
