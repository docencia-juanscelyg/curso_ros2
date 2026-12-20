# CMakeLists.txt de p3_autonomous_nav_cpp (proyecto final P3): nodo gestionado
# patrol_manager, configuración y launch, y test unitario de la lógica de patrulla.
cmake_minimum_required(VERSION 3.20)
project(p3_autonomous_nav_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_action REQUIRED)
find_package(rclcpp_lifecycle REQUIRED)
find_package(action_msgs REQUIRED)
find_package(nav2_msgs REQUIRED)
find_package(std_srvs REQUIRED)
find_package(curso_interfaces REQUIRED)
find_package(tf2_ros REQUIRED)

add_executable(patrol_manager src/patrol_manager.cpp)
target_compile_features(patrol_manager PUBLIC c_std_17 cxx_std_20)
target_include_directories(patrol_manager PRIVATE
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>)
# target_link_libraries con los targets exportados: ament_target_dependencies
# está obsoleto en Rolling.
target_link_libraries(patrol_manager
  ${rclcpp_TARGETS} ${rclcpp_action_TARGETS} ${rclcpp_lifecycle_TARGETS}
  ${action_msgs_TARGETS} ${nav2_msgs_TARGETS} ${std_srvs_TARGETS} ${curso_interfaces_TARGETS}
  ${tf2_ros_TARGETS})

install(TARGETS patrol_manager DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch config DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_patrol_logic test/test_patrol_logic.cpp)
  target_compile_features(test_patrol_logic PUBLIC cxx_std_20)
  target_include_directories(test_patrol_logic PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/include)
endif()

ament_package()
