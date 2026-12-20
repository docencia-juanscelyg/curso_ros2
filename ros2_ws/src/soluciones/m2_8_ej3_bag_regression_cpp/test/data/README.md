# Datos de test

`sim_braking/` son 8 s de `/scan` y `/cmd_vel` grabados en la simulación del curso con
`safety_filter_node` (Python) en marcha, mientras se pedía 0.5 m/s hacia la pared.
La grabación completa (17.6 s, 545 KiB) se recortó y comprimió con `ros2 bag convert`
(116 KiB). Los pasos exactos están en la solución del ejercicio 3 del módulo 2.8:
`docs/fase2_intermedio/soluciones/2_8_testing.md`.

Es una copia exacta de `m2_8_ej3_bag_regression_py/test/data/sim_braking`.
