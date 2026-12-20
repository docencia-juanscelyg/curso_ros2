# CMakeLists.txt del módulo 3.8 (MoveIt 2, C++). colcon invoca CMake por nosotros.
cmake_minimum_required(VERSION 3.20)
project(m3_8_moveit_cpp)

# Todos los avisos del compilador activados: detectan errores pronto.
if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias -----------------------------------------------------------
# Cada find_package debe tener su <depend> en package.xml (rosdep lo instala).
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(moveit_msgs REQUIRED)
find_package(shape_msgs REQUIRED)
# moveit_ros_planning_interface trae MoveGroupInterface y PlanningSceneInterface.
find_package(moveit_ros_planning_interface REQUIRED)

# --- Ejecutable ---------------------------------------------------------------
add_executable(moveit_demo src/moveit_demo.cpp)
target_compile_features(moveit_demo PUBLIC c_std_17 cxx_std_20)
# Enlazamos con los targets exportados. ament_target_dependencies está
# obsoleto en Rolling. MoveIt exporta un target por biblioteca:
# moveit_ros_planning_interface::moveit_move_group_interface, etc.
target_link_libraries(moveit_demo
  rclcpp::rclcpp
  ${geometry_msgs_TARGETS}
  ${moveit_msgs_TARGETS}
  ${shape_msgs_TARGETS}
  moveit_ros_planning_interface::moveit_move_group_interface
  moveit_ros_planning_interface::moveit_planning_scene_interface)

install(TARGETS moveit_demo
  DESTINATION lib/${PROJECT_NAME})

# Los launch (y prbt_params.py, que importan) y las configuraciones de RViz
# se instalan en share/.
install(DIRECTORY launch config
  DESTINATION share/${PROJECT_NAME})

# --- Tests ------------------------------------------------------------------
# Linters estándar de ament (cpplint, uncrustify, flake8, pep257, xmllint...).
if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  # Sin repositorio git ni cabecera de licencia por archivo: desactivamos
  # copyright; cpplint choca con el estilo de comentarios largos del curso.
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
