# CMakeLists.txt de m2_7_ej3_image_flipper_cpp (solución 2.7, ejercicio 3).
#
# - image_flipper_component: componente (biblioteca SHARED) que voltea la
#   imagen en el sitio y la reenvía como unique_ptr.
# - test_flip: gtest de la función de volteo (sin ROS).
cmake_minimum_required(VERSION 3.20)
project(m2_7_ej3_image_flipper_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(rclcpp_components REQUIRED)
find_package(sensor_msgs REQUIRED)

add_library(image_flipper_component SHARED src/image_flipper.cpp)
target_compile_features(image_flipper_component PUBLIC c_std_17 cxx_std_20)
target_include_directories(image_flipper_component PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>)
target_link_libraries(image_flipper_component
  ${rclcpp_TARGETS} ${rclcpp_components_TARGETS} ${sensor_msgs_TARGETS})

# Registro en el índice de ament + ejecutable independiente image_flipper.
rclcpp_components_register_node(image_flipper_component
  PLUGIN "m2_7_ej3_image_flipper_cpp::ImageFlipper"
  EXECUTABLE image_flipper)

install(TARGETS image_flipper_component
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin)
install(DIRECTORY launch DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()

  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_flip test/test_flip.cpp)
  target_include_directories(test_flip PRIVATE include)
  target_compile_features(test_flip PRIVATE cxx_std_20)
endif()

ament_package()
