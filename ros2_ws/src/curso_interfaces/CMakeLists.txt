# Paquete de interfaces comunes del curso.
# Las interfaces (.msg/.srv/.action) SIEMPRE se generan con ament_cmake, aunque
# luego se usen desde Python: rosidl genera código C, C++ y Python a la vez.
cmake_minimum_required(VERSION 3.20)
project(curso_interfaces)

find_package(ament_cmake REQUIRED)
# Generador de interfaces: convierte cada archivo en clases C++ y Python.
find_package(rosidl_default_generators REQUIRED)
# Paquetes de los que dependen nuestros campos (Header, Point, Time).
find_package(builtin_interfaces REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(std_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/Obstacle.msg"
  "msg/PatrolStatus.msg"
  "srv/GetWaypoint.srv"
  "action/ChargeBattery.action"
  "action/GoTo.action"
  # ERROR TÍPICO: usar std_msgs/Header en un .msg y olvidar declararlo aquí
  # (y en package.xml). La generación falla con "Unknown type".
  DEPENDENCIES builtin_interfaces geometry_msgs std_msgs
)

# Exporta la dependencia en tiempo de ejecución para quien use este paquete.
ament_export_dependencies(rosidl_default_runtime)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
