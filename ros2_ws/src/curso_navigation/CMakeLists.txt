# CMakeLists.txt de curso_navigation (paquete de solo datos): instala el mapa,
# los parámetros, los launch y las configuraciones de RViz.
cmake_minimum_required(VERSION 3.20)
project(curso_navigation)

find_package(ament_cmake REQUIRED)

install(DIRECTORY maps config launch rviz
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
