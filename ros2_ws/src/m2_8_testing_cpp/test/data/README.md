# Datos de test

`safety_regression/` es una copia exacta del bag de `m2_8_testing_py/test/data/safety_regression`.
Se genera con el script `m2_8_testing_py/scripts/generate_regression_bag.py`:

```bash
cd curso_ros2/ros2_ws && source install/setup.bash
python3 src/m2_8_testing_py/scripts/generate_regression_bag.py src/m2_8_testing_py/test/data/safety_regression
rm -rf src/m2_8_testing_cpp/test/data/safety_regression
cp -r src/m2_8_testing_py/test/data/safety_regression src/m2_8_testing_cpp/test/data/
```

Las salidas de referencia (`/cmd_vel_expected`) las calcula la lógica Python, así que
`test_regression_bag` comprueba también que la lógica C++ se comporta igual.
