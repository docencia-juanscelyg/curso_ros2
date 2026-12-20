# CMakeLists.txt de m3_4_ej3_navmap (paquete de solo datos): instala la
# configuración de EasyNav sobre NavMap, su launch y su vista de RViz.
cmake_minimum_required(VERSION 3.20)
project(m3_4_ej3_navmap)

find_package(ament_cmake REQUIRED)

install(DIRECTORY config launch rviz
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
