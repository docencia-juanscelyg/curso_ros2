# CMakeLists.txt de m2_8_ej2_launch_test_cpp (solución 2.8, ejercicio 2).
#
# El paquete solo tiene un test de integración. Aunque prueba un nodo C++, el
# test es Python: launch_testing solo existe en Python.
cmake_minimum_required(VERSION 3.20)
project(m2_8_ej2_launch_test_cpp)

find_package(ament_cmake REQUIRED)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  # No existe una versión "aislada" de add_launch_test(): se le pasa como
  # RUNNER el ejecutor de ament_cmake_ros, que da al test su propio entorno
  # de descubrimiento (igual que EnableRmwIsolation en el propio test).
  find_package(ament_cmake_ros REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)
  add_launch_test(test/test_safety_params_launch.py
    RUNNER "${ament_cmake_ros_DIR}/run_test_isolated.py"
    TIMEOUT 60)
endif()

ament_package()
