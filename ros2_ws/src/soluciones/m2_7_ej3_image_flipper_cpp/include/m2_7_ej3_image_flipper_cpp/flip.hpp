// Volteo vertical de una imagen en el sitio (solución 2.7, ejercicio 3).
//
// Función sin dependencias de ROS: así se prueba con un gtest rápido
// (test/test_flip.cpp) y el componente solo la llama.
// Documentación (formato de sensor_msgs/msg/Image, campos height y step):
//   https://github.com/ros2/common_interfaces/blob/rolling/sensor_msgs/msg/Image.msg

#ifndef M2_7_EJ3_IMAGE_FLIPPER_CPP__FLIP_HPP_
#define M2_7_EJ3_IMAGE_FLIPPER_CPP__FLIP_HPP_

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace m2_7_ej3_image_flipper_cpp
{

// Intercambia la fila i con la fila (height - 1 - i). `step` es el número de
// bytes de una fila (ancho × bytes por píxel), tal como lo trae el mensaje.
// Trabaja sobre el mismo vector: no reserva memoria ni copia la imagen.
inline void flip_vertical(std::vector<uint8_t> & data, std::size_t height, std::size_t step)
{
  // ERROR TÍPICO: suponer que data.size() == height * step sin comprobarlo.
  // Un mensaje mal formado haría que leyéramos fuera del vector.
  if (data.size() < height * step) {
    return;
  }
  for (std::size_t top = 0, bottom = height; top + 1 < bottom; ++top) {
    --bottom;
    std::swap_ranges(
      data.begin() + static_cast<std::ptrdiff_t>(top * step),
      data.begin() + static_cast<std::ptrdiff_t>((top + 1) * step),
      data.begin() + static_cast<std::ptrdiff_t>(bottom * step));
  }
}

}  // namespace m2_7_ej3_image_flipper_cpp

#endif  // M2_7_EJ3_IMAGE_FLIPPER_CPP__FLIP_HPP_
