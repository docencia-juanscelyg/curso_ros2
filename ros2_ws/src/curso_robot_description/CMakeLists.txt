# CMakeLists.txt de curso_robot_description (paquete de solo datos).
# No hay ejecutables: solo instalamos los directorios con el modelo, los launch
# y la configuración de RViz en share/curso_robot_description/, que es donde los
# buscan get_package_share_directory() y la sintaxis package:// del URDF.
cmake_minimum_required(VERSION 3.20)
project(curso_robot_description)

find_package(ament_cmake REQUIRED)

install(DIRECTORY urdf launch rviz config
  DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Igual que en el resto del curso: sin cabecera de copyright ni cpplint
  # (no hay C++), pero sí flake8, pep257 y xmllint para los launch y los .xacro.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  # Test propio: el xacro se procesa sin errores y check_urdf acepta el resultado.
  find_package(ament_cmake_pytest REQUIRED)
  ament_add_pytest_test(test_xacro test/test_xacro.py
    ENV CURSO_ROBOT_URDF_DIR=${CMAKE_CURRENT_SOURCE_DIR}/urdf)
endif()

ament_package()
