# Soluciones · 2.8 Testing: unitarios, integración y regresión con bags

[⬅ Volver al módulo 2.8](../2_8_testing.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Más tests unitarios.** Paquetes de la solución (solo contienen tests):

- Python: [`ros2_ws/src/soluciones/m2_8_ej1_unit_tests_py`](../../../ros2_ws/src/soluciones/m2_8_ej1_unit_tests_py/) → `test/test_more_safety_filter.py`
- C++: [`ros2_ws/src/soluciones/m2_8_ej1_unit_tests_cpp`](../../../ros2_ws/src/soluciones/m2_8_ej1_unit_tests_cpp/) → `test/test_more_safety_filter.cpp`

**Depender del paquete probado.** En Python basta con `<depend>m2_8_testing_py</depend>` y un `import`. En C++, `m2_8_testing_cpp` exporta su biblioteca con `ament_export_targets`, así que el paquete de tests la enlaza como un objetivo importado, que ya trae la ruta de las cabeceras y el estándar C++20:

```cmake
find_package(m2_8_testing_cpp REQUIRED)
if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_more_safety_filter test/test_more_safety_filter.cpp)
  target_link_libraries(test_more_safety_filter m2_8_testing_cpp::safety_filter)
endif()
```

**Los casos** (los mismos en los dos lenguajes):

```python
def test_invalid_readings_are_ignored() -> None:
    # Cinco haces frontales (-2°..2°): solo 0.8 es una lectura válida.
    ranges = [math.nan, math.inf, 0.05, 0.8, -math.inf]
    assert sector(ranges, angle_min_deg=-2.0) == pytest.approx(0.8)


def test_lidar_from_zero_to_two_pi() -> None:
    # ERROR TÍPICO: suponer que angle_min siempre vale -π.
    ranges = [5.0] * 360
    ranges[350] = 0.3            # 350° = -10°: delante
    assert sector(ranges, angle_min_deg=0.0) == pytest.approx(0.3)


@pytest.mark.parametrize('angle_deg, expected', [
    (29.5, 0.5), (-29.5, 0.5), (30.5, math.inf), (-30.5, math.inf),
])
def test_sector_edge(angle_deg: float, expected: float) -> None:
    assert sector([0.5], angle_min_deg=angle_deg) == expected


def test_velocity_never_increases_when_closer() -> None:
    config = SafetyConfig()
    previous = math.inf
    for step in range(300, -1, -1):          # de 3 m a 0 m, cada centímetro
        allowed = safe_linear_velocity(0.5, step / 100.0, config)
        assert 0.0 <= allowed <= previous
        previous = allowed
```

El último es un **test de propiedad**: en lugar de calcular a mano el resultado de 301 distancias, comprueba una regla que debe cumplirse siempre. En C++ se usa `ASSERT_LE` dentro del bucle para que el test se corte en el primer fallo, en vez de llenar la pantalla con 300 errores iguales.

```bash
colcon build --symlink-install --packages-up-to m2_8_ej1_unit_tests_py m2_8_ej1_unit_tests_cpp
colcon test --packages-select m2_8_ej1_unit_tests_py m2_8_ej1_unit_tests_cpp
colcon test-result --verbose
```

Salidas reales (`pytest -v` en el paquete Python y el gtest ejecutado directamente):

```text
test/test_more_safety_filter.py::test_invalid_readings_are_ignored PASSED
test/test_more_safety_filter.py::test_all_invalid_means_no_obstacle PASSED
test/test_more_safety_filter.py::test_lidar_from_zero_to_two_pi PASSED
test/test_more_safety_filter.py::test_reverse_is_allowed_with_obstacle_ahead PASSED
...
============================== 14 passed in 0.02s ==============================

[==========] 11 tests from 2 test suites ran. (0 ms total)
[  PASSED  ] 11 tests.
```

`colcon test-result`: 19 tests en el paquete Python (14 + 5 linters) y 20 en el de C++ (11 + linters), 0 fallos.

## Ejercicio 2

**Test de launch_testing con dos instancias y parámetros.** Paquetes de la solución:

- Python: [`ros2_ws/src/soluciones/m2_8_ej2_launch_test_py`](../../../ros2_ws/src/soluciones/m2_8_ej2_launch_test_py/) → prueba el nodo de `m2_8_testing_py`
- C++: [`ros2_ws/src/soluciones/m2_8_ej2_launch_test_cpp`](../../../ros2_ws/src/soluciones/m2_8_ej2_launch_test_cpp/) → prueba el nodo de `m2_8_testing_cpp`

El archivo de test es el mismo en los dos paquetes (`test/test_safety_params_launch.py`); solo cambia la constante `PACKAGE`. Lo que cambia es cómo se registra:

| | Python (ament_python) | C++ (ament_cmake) |
|---|---|---|
| Registro | Automático (pytest encuentra `test/test_*.py`) | `add_launch_test(test/... RUNNER "${ament_cmake_ros_DIR}/run_test_isolated.py" TIMEOUT 60)` |
| Aislamiento | `EnableRmwIsolation()` dentro del test | `EnableRmwIsolation()` y, además, el ejecutor aislado |
| `package.xml` | `launch_testing`, `launch_testing_ros`, `rmw_test_fixture_implementation` | Lo mismo + `ament_cmake_ros`, `launch_testing_ament_cmake` |

**La descripción de launch** lanza el nodo dos veces:

```python
@pytest.mark.launch_test
def generate_test_description() -> launch.LaunchDescription:
    return launch.LaunchDescription([
        EnableRmwIsolation(),
        launch_ros.actions.Node(
            package=PACKAGE, executable='safety_filter_node',
            namespace='default', output='screen'),
        launch_ros.actions.Node(
            package=PACKAGE, executable='safety_filter_node',
            namespace='strict', output='screen',
            parameters=[{'stop_distance': 1.0, 'slow_distance': 2.0}]),
        launch_testing.actions.ReadyToTest(),
    ])
```

**Esperar sin bloquear.** Para comprobar la parada por falta de datos hay que dejar pasar más de `scan_timeout` (0.5 s) sin publicar scans. Con `time.sleep(1.0)` funcionaría, pero el nodo tester dejaría de atender sus callbacks; mejor seguir girando con un plazo:

```python
def test_1_fail_safe_when_scan_stops(self) -> None:
    self.send_scan(front=5.0)
    self.assertAlmostEqual(self.command('default', 0.5), 0.5)
    self.spin_until(lambda: False, timeout=1.0)      # 1 s sin scans
    self.assertEqual(self.command('default', 0.5), 0.0)

def test_2_strict_stops_earlier(self) -> None:
    self.send_scan(front=0.8)
    self.assertEqual(self.command('strict', 0.5), 0.0)
    # default: 0.5 * (0.8 - 0.4) / (1.0 - 0.4) = 0.333...
    self.assertAlmostEqual(self.command('default', 0.5), 0.5 * 0.4 / 0.6, places=5)
```

```bash
colcon build --symlink-install --packages-up-to m2_8_ej2_launch_test_py m2_8_ej2_launch_test_cpp
colcon test --packages-select m2_8_ej2_launch_test_py m2_8_ej2_launch_test_cpp
colcon test-result --verbose
launch_test src/soluciones/m2_8_ej2_launch_test_cpp/test/test_safety_params_launch.py   # ver la salida
```

Salida real de `launch_test` (nodo C++). Los logs llevan el namespace de cada instancia:

```text
[safety_filter_node-2] [INFO] [strict.safety_filter_node]: safety_filter_node: parada a 1.00 m, frenado desde 2.00 m
[safety_filter_node-1] [INFO] [default.safety_filter_node]: safety_filter_node: parada a 0.40 m, frenado desde 1.00 m
[safety_filter_node-1] [WARN] [default.safety_filter_node]: Sin datos recientes de scan: parada de seguridad
ok
test_2_strict_stops_earlier (...) ... ok
test_3_strict_slows_down (...) ... [safety_filter_node-2] [INFO] [strict.safety_filter_node]: Obstáculo a 0.80 m: velocidad lineal 0.50 -> 0.00 m/s
[safety_filter_node-1] [INFO] [default.safety_filter_node]: Obstáculo a 0.80 m: velocidad lineal 0.50 -> 0.33 m/s
ok
----------------------------------------------------------------------
Ran 3 tests in 2.063s
OK
[INFO] [safety_filter_node-2]: process has finished cleanly [pid 342656]
[INFO] [safety_filter_node-1]: process has finished cleanly [pid 342655]
test_exit_code (...) ... ok
```

`colcon test-result`: 6 tests en el paquete Python (5 linters + el test de launch, que pytest cuenta como uno) y 13 en el de C++ (linters + 4 casos del test de launch), 0 fallos.

Observaciones:

- Los logs de `Obstáculo a 0.80 m` aparecen en `test_3` aunque se produjeron en `test_2`: el nodo limita su log a uno por segundo (`throttle_duration_sec=1.0`) y la salida de los procesos llega con retraso. **No uses los logs para decidir si un test pasa**: usa los mensajes recibidos.
- En una de las primeras ejecuciones, el proceso del test murió con un `Segmentation fault` dentro de Cyclone DDS al crear un publicador, y los dos nodos lanzados quedaron vivos (huérfanos) hasta pararlos a mano. No se reprodujo en 11 ejecuciones más. Si te pasa, busca los nodos con `ps aux | grep safety_filter_node` y páralos por PID.

## Ejercicio 3

**Regresión con un bag real.** Paquetes de la solución:

- Python: [`ros2_ws/src/soluciones/m2_8_ej3_bag_regression_py`](../../../ros2_ws/src/soluciones/m2_8_ej3_bag_regression_py/) → `test/test_sim_bag_properties.py`
- C++: [`ros2_ws/src/soluciones/m2_8_ej3_bag_regression_cpp`](../../../ros2_ws/src/soluciones/m2_8_ej3_bag_regression_cpp/) → `test/test_sim_bag_properties.cpp`

Los dos leen el mismo bag, `test/data/sim_braking` (cada paquete lleva su copia).

**1. Grabar.** Tres terminales, con el workspace cargado:

```bash
# 1: simulación + filtro (sin ventana de Gazebo)
ros2 launch m2_8_testing_py safety_sim.launch.py gui:=false
# 2: grabar
ros2 bag record -o sim_run --topics /scan /cmd_vel
# 3: pedir 0.5 m/s hacia delante durante unos 15 s y pulsar Ctrl+C en las tres
ros2 topic pub -r 10 /cmd_vel_in geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.5}}}"
```

Resultado real: 17.6 s, 545 KiB, 176 mensajes de `/scan` y 142 de `/cmd_vel`. Demasiado para guardarlo junto al código.

**2. Recortar y comprimir sin escribir código.** `ros2 bag info sim_run` da el instante de inicio en nanosegundos (`Start: ... (1797717959.739371289)`). El frenado empezaba unos 9.5 s después; se guardan 8 s alrededor (de 6.5 s a 14.5 s) con `ros2 bag convert` y un YAML de salida:

```yaml
# convert.yaml
output_bags:
  - uri: sim_braking
    storage_id: mcap
    storage_preset_profile: zstd_small   # compresión zstd por bloques
    start_time_ns: 1797717966257287098   # inicio + 6.5 s
    end_time_ns: 1797717974257287098     # inicio + 14.5 s
    all_topics: true
```

```bash
ros2 bag convert -i sim_run -o convert.yaml
ros2 bag info sim_braking
```

```text
Bag size:          115.6 KiB
Storage id:        mcap
Duration:          7.923173312s
Messages:          160
Topic information: Topic: /cmd_vel | Type: geometry_msgs/msg/TwistStamped | Count: 80 | Serialization Format: cdr
                   Topic: /scan | Type: sensor_msgs/msg/LaserScan | Count: 80 | Serialization Format: cdr
```

**3. Comprobar propiedades.** Con datos reales no hay "salida esperada" exacta, pero sí reglas. Cada `/cmd_vel` se empareja con el **último** `/scan` anterior del bag, que es el que tenía el nodo al decidir:

```python
@pytest.fixture(scope='module')
def samples() -> list[tuple[float, float]]:
    ...
    while reader.has_next():
        topic, data, _, _ = reader.read_next_ext()
        if topic == '/scan':
            scan = deserialize_message(data, LaserScan)
            distance = min_range_in_sector(...)
        elif topic == '/cmd_vel':
            twist = deserialize_message(data, TwistStamped)
            pairs.append((distance, twist.twist.linear.x))
    return pairs


def test_stops_inside_stop_distance(samples) -> None:
    stop = SafetyConfig().stop_distance
    inside = [(d, v) for d, v in samples if d <= stop]
    # ERROR TÍPICO: un test que pasa porque no comprueba nada.
    assert inside, 'El bag no llega a la distancia de parada'
    for distance, speed in inside:
        assert speed == 0.0
```

`scope='module'` hace que el bag se lea una vez para los cuatro tests; en C++ lo mismo se consigue con un *fixture* (`TEST_F`) y `SetUpTestSuite()`.

```bash
colcon build --symlink-install --packages-up-to m2_8_ej3_bag_regression_py m2_8_ej3_bag_regression_cpp
colcon test --packages-select m2_8_ej3_bag_regression_py m2_8_ej3_bag_regression_cpp
colcon test-result --verbose
```

Salidas reales:

```text
test/test_sim_bag_properties.py::test_speed_within_limits PASSED         [ 25%]
test/test_sim_bag_properties.py::test_stops_inside_stop_distance PASSED  [ 50%]
test/test_sim_bag_properties.py::test_keeps_minimum_clearance PASSED     [ 75%]
test/test_sim_bag_properties.py::test_robot_brakes PASSED                [100%]
============================== 4 passed in 0.27s ===============================

[       OK ] SimBag.HasAllMessages (0 ms)
[       OK ] SimBag.SpeedWithinLimits (0 ms)
[       OK ] SimBag.StopsInsideStopDistance (0 ms)
[       OK ] SimBag.KeepsMinimumClearance (0 ms)
[       OK ] SimBag.RobotBrakes (0 ms)
[  PASSED  ] 5 tests.
```

**¿El test detecta algo?** Un test que no puede fallar no sirve. Repitiendo la comprobación de la regla 2 con una distancia de parada más exigente (0.45 m en lugar de 0.40 m), el bag la incumple: hay 23 mensajes con el obstáculo a menos de 0.45 m y 21 de ellos con velocidad mayor que 0 (por ejemplo, 0.04 m/s a 0.448 m). Con 0.40 m hay 2 casos y los dos están a 0. El test sí distingue un filtro correcto de uno incorrecto.

Este bag lo grabó el nodo Python; el test C++ comprueba las mismas propiedades sobre él. Para probar el nodo C++ con datos reales, graba otro bag con `ros2 launch m2_8_testing_cpp safety_sim.launch.py`.

## Ejercicio 4

**Integración continua con GitHub Actions** (reto abierto: esta solución es una propuesta documentada, no se ha ejecutado en GitHub). Archivo `.github/workflows/ci.yml` en la raíz del repositorio `curso_ros2`:

```yaml
name: ci
on: [push, pull_request]

jobs:
  build-and-test:
    runs-on: ubuntu-latest
    # Imagen oficial de ROS 2 Lyrical: ya trae ROS base, colcon y rosdep.
    container: ros:lyrical
    defaults:
      run:
        shell: bash
        working-directory: ros2_ws
    steps:
      - uses: actions/checkout@v4

      - name: Dependencias con rosdep
        run: |
          apt-get update
          rosdep update
          rosdep install --from-paths src --ignore-src -r -y

      - name: Compilar
        run: |
          source /opt/ros/lyrical/setup.bash
          colcon build --symlink-install --event-handlers console_cohesion+

      - name: Tests
        run: |
          source /opt/ros/lyrical/setup.bash
          source install/setup.bash
          colcon test --event-handlers console_cohesion+
          # colcon test no falla aunque fallen tests; test-result sí (código 1).
          colcon test-result --verbose
```

Decisiones y respuestas a las preguntas:

- **Por qué `colcon test-result --verbose` al final**: `colcon test` devuelve 0 aunque fallen tests; `colcon test-result` devuelve 1 si hay algún fallo o error, y eso hace fallar el paso.
- **Aislamiento**: en la CI, `colcon test` ejecuta paquetes en paralelo igual que en tu equipo; los tests de integración del curso ya usan `EnableRmwIsolation()` o el ejecutor aislado, así que no se interfieren.
- **Qué dejar fuera**: nada de lo que hay en `test/` necesita Gazebo ni pantalla, así que todos los tests pueden ir a la CI. Lo que **no** se ejecuta en CI son los launch de simulación (`safety_sim.launch.py`): son lentos, necesitan renderizado y su resultado depende de la carga de la máquina. Para ellos está el test de regresión con un bag grabado.
- **No descargar todo cada vez**: (a) una imagen Docker propia con las dependencias ya instaladas (`FROM ros:lyrical` + `rosdep install`), publicada en un registro y usada como `container:`; (b) `actions/cache` para `~/.ros/rosdep` y para `build/` e `install/`; (c) `--packages-up-to` o `--packages-select` con los paquetes cambiados.
- **Alternativa**: las acciones mantenidas por ROS Tooling, [`setup-ros`](https://github.com/ros-tooling/setup-ros) y [`action-ros-ci`](https://github.com/ros-tooling/action-ros-ci), hacen estos pasos (y la caché) con pocas líneas.
- **Ojo**: instalar las dependencias de todos los paquetes del curso incluye Gazebo (por `curso_robot_gazebo`), que pesa mucho. Si solo quieres probar algunos paquetes, limita `rosdep install` a sus carpetas.

> **El CI del propio curso.** El repositorio tiene su CI en [`.github/workflows/ci.yml`](../../../.github/workflows/ci.yml), que lleva esta propuesta más lejos: resuelve todo con rosdep, falla si un paquete del curso compila con avisos (APIs obsoletas), avisa cuando Nav2, EasyNav, ros2_control o MoveIt publican una versión distinta de la documentada y se ejecuta también cada lunes para detectar esas actualizaciones. Los pasos están en [`tools/ci.sh`](../../../tools/ci.sh), que puedes ejecutar en tu equipo con Docker.

Documentación: [GitHub Actions](https://docs.github.com/en/actions), [imagen `ros` en Docker Hub](https://hub.docker.com/_/ros), [tests desde la línea de órdenes](https://docs.ros.org/en/lyrical/Developer-Tools/Debugging/Testing/CLI.html).

## Para saber más

- [Referencias del módulo «2.8 Testing: unitarios, integración y regresión con bags»](../2_8_testing.md#8-para-saber-más)
- [Testing (tutorial general)](https://docs.ros.org/en/lyrical/Developer-Tools/Debugging/About-testing.html)
- [Tests en Python con pytest](https://docs.ros.org/en/lyrical/Developer-Tools/Debugging/Testing/Python.html)

[⬅ Volver al módulo 2.8](../2_8_testing.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)
