# CMakeLists.txt de m3_3_ej4_patrol_cpp: patrulla con pausa sobre EasyNav.
cmake_minimum_required(VERSION 3.20)
project(m3_3_ej4_patrol_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(easynav_system REQUIRED)

add_executable(easynav_patrol src/easynav_patrol.cpp)
target_compile_features(easynav_patrol PUBLIC c_std_17 cxx_std_20)
target_link_libraries(easynav_patrol
  ${rclcpp_TARGETS}
  ${geometry_msgs_TARGETS}
  ${std_srvs_TARGETS}
  easynav_system::easynav_system)

install(TARGETS easynav_patrol
  DESTINATION lib/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
