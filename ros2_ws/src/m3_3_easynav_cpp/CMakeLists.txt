# CMakeLists.txt de m3_3_easynav_cpp: cliente C++ del protocolo /easynav_control.
cmake_minimum_required(VERSION 3.20)
project(m3_3_easynav_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias ------------------------------------------------------------
# easynav_system (GoalManagerClient) viene de EasyNav, compilado desde
# src/externos en Rolling: find_package lo encuentra en el underlay (install/).
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(easynav_system REQUIRED)

# --- Ejecutable --------------------------------------------------------------
add_executable(easynav_goal_client src/easynav_goal_client.cpp)
target_compile_features(easynav_goal_client PUBLIC c_std_17 cxx_std_20)
# Targets exportados (forma moderna, sin ament_target_dependencies, obsoleto).
# easynav_system::easynav_system arrastra easynav_interfaces y nav_msgs.
target_link_libraries(easynav_goal_client
  ${rclcpp_TARGETS}
  ${geometry_msgs_TARGETS}
  easynav_system::easynav_system)

install(TARGETS easynav_goal_client
  DESTINATION lib/${PROJECT_NAME})

# --- Tests -------------------------------------------------------------------
if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
