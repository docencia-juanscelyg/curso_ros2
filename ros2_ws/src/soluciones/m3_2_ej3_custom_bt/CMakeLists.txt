# CMakeLists.txt de m3_2_ej3_custom_bt (paquete de solo datos): instala el BT y el launch.
cmake_minimum_required(VERSION 3.20)
project(m3_2_ej3_custom_bt)

find_package(ament_cmake REQUIRED)

install(DIRECTORY behavior_trees launch
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
