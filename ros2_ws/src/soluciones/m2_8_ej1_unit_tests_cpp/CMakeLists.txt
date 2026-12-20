# CMakeLists.txt de m2_8_ej1_unit_tests_cpp (solución 2.8, ejercicio 1).
#
# El paquete solo tiene tests: enlaza la biblioteca safety_filter que
# m2_8_testing_cpp exporta con ament_export_targets().
cmake_minimum_required(VERSION 3.20)
project(m2_8_ej1_unit_tests_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
# ERROR TÍPICO: hacer find_package() solo dentro de if(BUILD_TESTING) y
# olvidarlo fuera. Aquí no importa (todo es de test), pero si el paquete
# tuviera ejecutables que enlazan la biblioteca, debería estar arriba.
find_package(m2_8_testing_cpp REQUIRED)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_more_safety_filter test/test_more_safety_filter.cpp)
  # El objetivo importado lleva consigo la ruta de las cabeceras y el
  # estándar C++20: no hace falta repetirlos aquí.
  target_link_libraries(test_more_safety_filter m2_8_testing_cpp::safety_filter)
endif()

ament_package()
