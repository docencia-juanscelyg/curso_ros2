// Test unitario de flip_vertical (solución 2.7, ejercicio 3).
//
// Comprueba el volteo con imágenes pequeñas de alto par e impar, y que un
// mensaje mal formado no provoca accesos fuera del vector.
// Documentación: https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html

#include <gtest/gtest.h>

#include <cstdint>
#include <vector>

#include "m2_7_ej3_image_flipper_cpp/flip.hpp"

using m2_7_ej3_image_flipper_cpp::flip_vertical;

TEST(Flip, EvenHeight)
{
  // 4 filas de 2 bytes: 11 22 33 44 → 44 33 22 11.
  std::vector<uint8_t> data{1, 1, 2, 2, 3, 3, 4, 4};
  flip_vertical(data, 4, 2);
  EXPECT_EQ(data, (std::vector<uint8_t>{4, 4, 3, 3, 2, 2, 1, 1}));
}

TEST(Flip, OddHeightKeepsMiddleRow)
{
  std::vector<uint8_t> data{1, 2, 3};
  flip_vertical(data, 3, 1);
  EXPECT_EQ(data, (std::vector<uint8_t>{3, 2, 1}));
}

TEST(Flip, TwiceIsIdentity)
{
  std::vector<uint8_t> data{1, 2, 3, 4, 5, 6, 7, 8, 9};
  const auto original = data;
  flip_vertical(data, 3, 3);
  flip_vertical(data, 3, 3);
  EXPECT_EQ(data, original);
}

TEST(Flip, MalformedMessageIsIgnored)
{
  std::vector<uint8_t> data{1, 2, 3};
  flip_vertical(data, 10, 10);   // dice 100 bytes, trae 3
  EXPECT_EQ(data, (std::vector<uint8_t>{1, 2, 3}));
}
