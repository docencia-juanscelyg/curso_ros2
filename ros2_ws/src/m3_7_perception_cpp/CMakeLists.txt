# CMakeLists.txt de m3_7_perception_cpp: dos nodos de percepción (OpenCV y PCL).
cmake_minimum_required(VERSION 3.20)
project(m3_7_perception_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# --- Dependencias -----------------------------------------------------------
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(vision_msgs REQUIRED)
find_package(cv_bridge REQUIRED)
find_package(image_transport REQUIRED)
find_package(pcl_conversions REQUIRED)
# OpenCV y PCL no son paquetes de ROS: los instala rosdep (claves libopencv-dev
# y libpcl-all-dev) y exportan sus propias variables de CMake.
find_package(OpenCV REQUIRED COMPONENTS core imgproc)
# ERROR TÍPICO (Ubuntu 26.04): PCL arrastra VTK, y la configuración de VTK
# necesita el target JsonCpp::JsonCpp. Si no se carga antes jsoncpp, CMake
# falla con 'The link interface of target "VTK::jsoncpp" contains:
# JsonCpp::JsonCpp but the target was not found'.
find_package(jsoncpp CONFIG REQUIRED)
find_package(PCL REQUIRED COMPONENTS common filters)

# --- Detector por color (OpenCV + cv_bridge + image_transport) --------------
add_executable(image_processor src/image_processor.cpp)
target_compile_features(image_processor PUBLIC cxx_std_20)
target_link_libraries(image_processor
  ${rclcpp_TARGETS} ${sensor_msgs_TARGETS} ${vision_msgs_TARGETS}
  cv_bridge::cv_bridge image_transport::image_transport ${OpenCV_LIBS})

# --- Filtro de nubes (PCL + pcl_conversions) --------------------------------
add_executable(cloud_filter src/cloud_filter.cpp)
target_compile_features(cloud_filter PUBLIC cxx_std_20)
target_include_directories(cloud_filter SYSTEM PRIVATE ${PCL_INCLUDE_DIRS})
target_link_libraries(cloud_filter
  ${rclcpp_TARGETS} ${sensor_msgs_TARGETS} ${pcl_conversions_TARGETS} ${PCL_LIBRARIES})

install(TARGETS image_processor cloud_filter DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY launch rviz DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()
