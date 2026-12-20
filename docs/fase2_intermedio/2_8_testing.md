# 2.8 Testing: unitarios, integración y regresión con bags

[⬅ Anterior](2_7_componentes.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](proyecto_fase2.md)

## Contenido

- [Objetivos de aprendizaje](#objetivos-de-aprendizaje)
- [1. El problema](#1-el-problema)
- [2. La solución](#2-la-solución)
  - [2.1 La pirámide de tests](#21-la-pirámide-de-tests)
  - [2.2 Qué ejecuta colcon test](#22-qué-ejecuta-colcon-test)
  - [2.3 Tests de integración con launch_testing](#23-tests-de-integración-con-launch_testing)
  - [2.4 Aislar los tests: EnableRmwIsolation y run_test_isolated](#24-aislar-los-tests-enablermwisolation-y-run_test_isolated)
  - [2.5 Regresión con bags](#25-regresión-con-bags)
- [3. Ejemplo guiado](#3-ejemplo-guiado)
  - [3.1 Python](#31-python)
  - [3.2 C++](#32-c)
  - [3.3 Comparativa Python vs C++](#33-comparativa-python-vs-c)
- [4. Inspección y depuración](#4-inspección-y-depuración)
- [5. Errores frecuentes](#5-errores-frecuentes)
- [6. Ejercicios](#6-ejercicios)
- [7. Resumen](#7-resumen)
- [8. Para saber más](#8-para-saber-más)

## Objetivos de aprendizaje

Al terminar este módulo serás capaz de:

- Separar la lógica de un nodo en funciones sin ROS y probarla con tests unitarios en [Python (pytest)](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Python.html) y en [C++ (gtest)](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html).
- Escribir un test de integración con [launch_testing](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Integration.html) que arranca el nodo real, le envía mensajes y comprueba lo que publica.
- Aislar los tests de integración para que no se interfieran al ejecutarse en paralelo ([tests aislados](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Isolated-Tests.html)).
- Construir un test de regresión con un bag: entradas grabadas, salida de referencia y comparación automática.
- Ejecutar todo con `colcon test` e interpretar `colcon test-result` ([tests desde la línea de órdenes](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/CLI.html)).

## 1. El problema

El robot tiene un **filtro de seguridad**: un nodo entre la teleoperación y las ruedas que frena si el lidar ve un obstáculo delante. Alguien cambia una línea para "mejorar" el frenado, lo prueba un minuto en la simulación, parece que va bien y lo sube. Una semana después el robot real choca contra una pared: el cambio rompió el caso en que el lidar devuelve `inf`. Nadie lo vio porque **probar a mano es lento, no se repite igual y no cubre los casos raros**.

```mermaid
flowchart LR
    A["Cambio en el código"] --> B["Prueba manual<br/>un minuto en simulación"]
    B -->|"parece que va"| C["Se sube el cambio"]
    C --> D["Robot real"]
    D --> E["Choque: el caso inf<br/>nunca se probó"]
    B -.->|"no repetible<br/>no cubre casos raros<br/>nadie lo vuelve a hacer"| E
    class A,B,C tool
    class D hw
    class E bad
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#4e342e,color:#ffffff
    classDef bad fill:#c62828,stroke:#b71c1c,color:#ffffff
```

## 2. La solución

**Tests automáticos** que se ejecutan con una orden (`colcon test`), siempre igual, en segundos, en tu equipo y en integración continua (CI). ROS 2 integra las herramientas estándar de cada lenguaje (pytest y gtest) y añade dos propias: **launch_testing** para probar nodos en marcha y **rosbag2** para repetir datos reales.

### 2.1 La pirámide de tests

```mermaid
flowchart TB
    R["Regresión con bags<br/>pocos · datos reales · detectan cambios de comportamiento"]
    I["Integración con launch_testing<br/>algunos · nodo real + topics · segundos"]
    U["Unitarios con pytest / gtest<br/>muchos · solo la lógica · milisegundos"]
    L["Linters de ament<br/>todos los archivos · estilo y errores evidentes"]
    R --> I --> U --> L
    class R,I,U,L tool
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
```

| Nivel | Qué prueba | Velocidad | Cuántos |
|---|---|---|---|
| Linters | Estilo, tipos (`mypy`), errores evidentes (`cppcheck`) | Segundos | Automáticos |
| Unitarios | Funciones de la lógica, sin ROS | Milisegundos | Muchos: todos los casos límite |
| Integración | El nodo de verdad: parámetros, topics, QoS, temporizadores | Segundos | Pocos: los flujos importantes |
| Regresión con bag | Que el comportamiento con datos grabados no cambia | Segundos | Unos pocos escenarios |

La clave de la base de la pirámide: **separar la lógica del nodo**. Si el cálculo vive en una función que recibe números y devuelve números, se puede probar con cien casos en milisegundos. El nodo queda como una capa fina que lee topics, llama a la función y publica.

### 2.2 Qué ejecuta colcon test

```mermaid
flowchart LR
    B["colcon build"] --> T["colcon test"]
    T --> PY["ament_python:<br/>pytest sobre test/"]
    T --> CM["ament_cmake:<br/>ctest"]
    PY --> P1["test_flake8 / pep257 / mypy / xmllint"]
    PY --> P2["test_safety_filter.py (unitarios)"]
    PY --> P3["test_safety_filter_launch.py (launch_testing)"]
    PY --> P4["test_regression_bag.py (bag)"]
    CM --> C1["ament_lint_auto: cppcheck, uncrustify, ..."]
    CM --> C2["ament_add_gtest: test_safety_filter"]
    CM --> C3["add_launch_test (aislado)"]
    CM --> C4["ament_add_gtest: test_regression_bag"]
    P1 & P2 & P3 & P4 & C1 & C2 & C3 & C4 --> X[("build/PAQUETE/test_results/*.xml")]
    X --> R["colcon test-result --verbose"]
    class B,T,R tool
    class P1,P2,P3,P4,C1,C2,C3,C4 rosnode
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
```

- En un paquete **ament_python**, `colcon test` ejecuta `pytest` sobre la carpeta `test/`. Cada archivo `test_*.py` es un test; los linters son también tests (`test_flake8.py`, etc.).
- En un paquete **ament_cmake**, `colcon test` ejecuta `ctest`, y cada test se registra en `CMakeLists.txt` dentro de `if(BUILD_TESTING)`.
- Los resultados quedan en archivos XML (formato JUnit). `colcon test` **no falla** aunque fallen los tests: hay que mirar `colcon test-result`.

### 2.3 Tests de integración con launch_testing

Un test de `launch_testing` es un archivo Python con tres partes: un launch que arranca lo que se va a probar, **tests activos** que se ejecutan mientras está en marcha, y **tests post-shutdown** que se ejecutan cuando ha terminado (por ejemplo, para comprobar los códigos de salida).

```mermaid
sequenceDiagram
    participant LT as launch_testing
    participant N as safety_filter_node
    participant T as Tests activos (nodo tester)
    participant P as Tests post-shutdown
    LT->>LT: generate_test_description()
    LT->>LT: EnableRmwIsolation() (entorno ROS propio)
    LT->>N: arrancar el proceso
    LT->>T: ReadyToTest(): empezar
    T->>N: /cmd_vel_in 0.5 m/s (sin /scan)
    N-->>T: /cmd_vel 0.0 (parada de seguridad)
    T->>N: /scan obstáculo a 0.3 m + /cmd_vel_in 0.5
    N-->>T: /cmd_vel 0.0
    T->>N: /scan libre + /cmd_vel_in 0.5
    N-->>T: /cmd_vel 0.5
    T-->>LT: 3 tests OK
    LT->>N: SIGINT
    N-->>LT: código de salida
    LT->>P: assertExitCodes(proc_info)
```

### 2.4 Aislar los tests: EnableRmwIsolation y run_test_isolated

Dos tests de integración que se ejecutan a la vez (por ejemplo, el de `m2_8_testing_py` y el de `m2_8_testing_cpp`, que `colcon test` lanza en paralelo) arrancan **dos nodos con el mismo nombre y los mismos topics** en la misma red. Cada tester recibe las respuestas de los dos nodos y los tests fallan "a veces". Es el clásico **test inestable** (*flaky*).

La solución es dar a cada test su propio entorno de descubrimiento ([guía oficial](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Isolated-Tests.html)):

| Tipo de paquete | Cómo aislar | Dependencia en `package.xml` |
|---|---|---|
| ament_python (pytest) | `EnableRmwIsolation()` como **primera** acción del `LaunchDescription` del test (de `launch_testing_ros.actions`) | `launch_testing_ros`, `rmw_test_fixture_implementation` |
| ament_cmake, test de launch | `add_launch_test(test/x.py RUNNER ${ament_cmake_ros_DIR}/run_test_isolated.py)`: no hay una versión "aislada" de `add_launch_test` | `ament_cmake_ros` |
| ament_cmake, gtest / pytest con ROS | `ament_add_ros_isolated_gtest(...)` / `ament_add_ros_isolated_pytest_test(...)` de `ament_cmake_ros` | `ament_cmake_ros` |

Ambos mecanismos usan [`rmw_test_fixture`](https://github.com/ros2/ament_cmake_ros/tree/rolling/rmw_test_fixture), que reserva un dominio ROS libre para el test y limita el descubrimiento a la propia máquina.

### 2.5 Regresión con bags

Un test de regresión responde a "¿se comporta igual que antes?". Con [rosbag2](https://docs.ros.org/en/rolling/ROS-Framework/interfaces/Working-with-interfaces/Recording-And-Playing-Back-Data/Recording-And-Playing-Back-Data.html) se guardan **entradas** y **salida de referencia** en un archivo; el test lee las entradas, las pasa por la lógica y compara con la referencia.

```mermaid
flowchart LR
    G["scripts/generate_regression_bag.py<br/>(escenarios fijos, reproducible)"] --> BAG[("test/data/safety_regression<br/>/scan · /cmd_vel_in · /cmd_vel_expected")]
    BAG --> TP["test_regression_bag.py<br/>(rosbag2_py)"]
    BAG --> TC["test_regression_bag.cpp<br/>(rosbag2_cpp)"]
    TP --> L1["lógica Python"]
    TC --> L2["lógica C++"]
    L1 & L2 --> CMP{{"¿igual a /cmd_vel_expected?"}}
    class G tool
    class TP,TC,L1,L2 rosnode
    classDef tool fill:#00838f,stroke:#006064,color:#ffffff
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
```

Dos decisiones de diseño importantes:

- **El bag se genera con un script**, no grabando a mano. Así cualquiera puede regenerarlo, se sabe exactamente qué contiene (80 pasos: acercamiento, marcha atrás, giro, obstáculo lateral, lecturas inválidas) y ocupa poco (77 KiB).
- **El mismo bag sirve a Python y a C++.** La referencia la calcula la versión Python; si la versión C++ la reproduce, las dos implementaciones se comportan igual.

Para datos reales (con ruido) no existe una salida "exacta". Ahí se comprueban **propiedades**: "nunca acelera", "si hay un obstáculo a menos de 0.4 m, la velocidad es 0". Lo practicas en el [ejercicio 3](#6-ejercicios).

## 3. Ejemplo guiado

Los dos paquetes implementan el mismo filtro de seguridad y los mismos tests:

| Elemento | Detalle |
|---|---|
| Lógica (sin ROS) | `min_range_in_sector()`: distancia mínima válida en el sector frontal (±30°), ignorando NaN, `inf` y lecturas fuera de `[range_min, range_max]`. `safe_linear_velocity()`: 0 por debajo de `stop_distance` (0.4 m), libre por encima de `slow_distance` (1.0 m), reducción lineal entre medias; marcha atrás sin límite |
| Nodo `safety_filter_node` | Suscribe `/scan` (QoS de sensor, *best effort*) y `/cmd_vel_in` (`TwistStamped`); publica `/cmd_vel`. Si no llega `/scan` en `scan_timeout` (0.5 s), publica velocidad 0 |
| Parámetros | `stop_distance`, `slow_distance`, `sector_half_angle_deg`, `scan_timeout` |
| Tests | Linters, unitarios de la lógica, integración con `launch_testing` y regresión con bag |
| Launch | `safety_sim.launch.py`: el robot simulado del curso + el filtro |

### 3.1 Python

Código completo en [`ros2_ws/src/m2_8_testing_py`](../../ros2_ws/src/m2_8_testing_py/).

```text
m2_8_testing_py/
├── package.xml                     ← test_depend: launch_testing, launch_testing_ros,
│                                     rmw_test_fixture_implementation, rosbag2_py, ...
├── setup.py                        ← entry_point: safety_filter_node
├── setup.cfg                       ← [tool:pytest]: carpeta test/ y marca launch_test
├── launch/safety_sim.launch.py
├── scripts/generate_regression_bag.py
├── m2_8_testing_py/
│   ├── safety_filter.py            ← lógica pura (sin ROS)
│   └── safety_filter_node.py       ← el nodo, una capa fina
└── test/
    ├── test_safety_filter.py       ← unitarios (pytest)
    ├── test_safety_filter_launch.py← integración (launch_testing)
    ├── test_regression_bag.py      ← regresión (rosbag2_py)
    ├── data/safety_regression/     ← el bag (MCAP, 77 KiB)
    └── test_flake8.py, test_pep257.py, test_mypy.py, test_xmllint.py, test_copyright.py
```

**La lógica, sin ROS** ([`safety_filter.py`](../../ros2_ws/src/m2_8_testing_py/m2_8_testing_py/safety_filter.py)):

```python
def safe_linear_velocity(
        requested: float, obstacle_distance: float, config: SafetyConfig) -> float:
    if requested <= 0.0:
        return requested                       # marcha atrás: no se limita
    if obstacle_distance <= config.stop_distance:
        return 0.0
    if obstacle_distance >= config.slow_distance:
        return requested
    scale = (obstacle_distance - config.stop_distance) / (
        config.slow_distance - config.stop_distance)
    return requested * scale
```

**El nodo** ([`safety_filter_node.py`](../../ros2_ws/src/m2_8_testing_py/m2_8_testing_py/safety_filter_node.py)) solo guarda el último dato del lidar y llama a la lógica. Lo importante para los tests es el caso de fallo:

```python
def on_cmd(self, msg: TwistStamped) -> None:
    out = TwistStamped()
    out.header = msg.header
    now = self.get_clock().now()
    # ERROR TÍPICO: dejar pasar la orden si no hay datos del lidar. Ante la
    # duda, un filtro de seguridad debe parar el robot.
    if (self.last_scan_time_ is None or
            (now - self.last_scan_time_).nanoseconds / 1e9 > self.scan_timeout_):
        self.get_logger().warning(
            'Sin datos recientes de scan: parada de seguridad', throttle_duration_sec=2.0)
        self.cmd_pub_.publish(out)
        return
    ...
```

**Tests unitarios** ([`test_safety_filter.py`](../../ros2_ws/src/m2_8_testing_py/test/test_safety_filter.py)): funciones `test_*` con `assert`. `@pytest.mark.parametrize` convierte un test en cinco casos:

```python
@pytest.mark.parametrize('distance, expected', [
    (0.2, 0.0),     # dentro de la zona de parada
    (0.4, 0.0),     # justo en el límite: parada
    (0.7, 0.25),    # a mitad del frenado: la mitad de 0.5
    (1.0, 0.5),     # en el límite de frenado: libre
    (3.0, 0.5),     # lejos: libre
])
def test_safe_velocity_profile(distance: float, expected: float) -> None:
    assert safe_linear_velocity(0.5, distance, CONFIG) == pytest.approx(expected)
```

**Test de integración** ([`test_safety_filter_launch.py`](../../ros2_ws/src/m2_8_testing_py/test/test_safety_filter_launch.py)). La descripción de launch arranca el nodo; los tests crean su propio nodo `rclpy` para publicar y escuchar:

```python
@pytest.mark.launch_test
def generate_test_description() -> launch.LaunchDescription:
    return launch.LaunchDescription([
        EnableRmwIsolation(),                       # SIEMPRE la primera acción
        launch_ros.actions.Node(
            package='m2_8_testing_py', executable='safety_filter_node', output='screen'),
        launch_testing.actions.ReadyToTest(),
    ])


class TestSafetyFilterNode(unittest.TestCase):
    def setUp(self) -> None:
        self.node = Node('safety_filter_tester')
        ...
        # ERROR TÍPICO: publicar nada más crear el publicador; el
        # descubrimiento tarda y los primeros mensajes se pierden.
        self.wait_for(lambda: self.cmd_pub.get_subscription_count() > 0 and
                      self.node.count_publishers('cmd_vel') > 0)

    def test_2_stops_with_close_obstacle(self) -> None:
        self.assertEqual(self.command(0.5, make_scan(front=0.3)), 0.0)


@launch_testing.post_shutdown_test()
class TestSafetyFilterShutdown(unittest.TestCase):
    def test_exit_code(self, proc_info) -> None:
        launch_testing.asserts.assertExitCodes(proc_info)
```

Para que `pytest` reconozca la marca `launch_test`, `setup.cfg` la declara:

```ini
[tool:pytest]
testpaths = test
python_files = test_*.py
markers =
    launch_test: tests de integración con launch_testing
```

**Test de regresión** ([`test_regression_bag.py`](../../ros2_ws/src/m2_8_testing_py/test/test_regression_bag.py)), con `rosbag2_py`. En Rolling, `read_next()` está obsoleto: se usa `read_next_ext()`.

```python
reader = rosbag2_py.SequentialReader()
reader.open(rosbag2_py.StorageOptions(uri=str(BAG), storage_id='mcap'),
            rosbag2_py.ConverterOptions('', ''))
while reader.has_next():
    topic, data, _recv_ns, _send_ns = reader.read_next_ext()
    if topic == '/scan':
        scan = deserialize_message(data, LaserScan)
        distance = min_range_in_sector(...)
    elif topic == '/cmd_vel_in':
        ...
    elif topic == '/cmd_vel_expected':
        # ERROR TÍPICO: comparar floats con ==; usa una tolerancia.
        assert computed.twist.linear.x == pytest.approx(expected.twist.linear.x, abs=1e-9)
```

El bag se regenera con el script (solo si cambias los escenarios a propósito):

```bash
python3 src/m2_8_testing_py/scripts/generate_regression_bag.py src/m2_8_testing_py/test/data/safety_regression
```

Compilar, probar y ver los resultados:

```bash
cd ros2_ws
colcon build --symlink-install --packages-up-to m2_8_testing_py
source install/setup.bash
colcon test --packages-select m2_8_testing_py
colcon test-result --verbose
```

Salida real:

```text
Summary: 16 tests, 0 errors, 0 failures, 1 skipped
```

El test omitido es `test_copyright`: los archivos del curso no llevan cabecera de licencia. Para ver qué pasa dentro del test de integración, ejecútalo solo:

```bash
launch_test src/m2_8_testing_py/test/test_safety_filter_launch.py
```

```text
[INFO] [safety_filter_node-1]: process started with pid [306504]
[safety_filter_node-1] [INFO] [safety_filter_node]: safety_filter_node: parada a 0.40 m, frenado desde 1.00 m
[safety_filter_node-1] [WARN] [safety_filter_node]: Sin datos recientes de scan: parada de seguridad
ok
test_2_stops_with_close_obstacle (...) ... [safety_filter_node-1] [INFO] [safety_filter_node]: Obstáculo a 0.30 m: velocidad lineal 0.50 -> 0.00 m/s
ok
test_3_passes_without_obstacle (...) ... ok
----------------------------------------------------------------------
Ran 3 tests in 1.296s

OK
[INFO] [safety_filter_node-1]: sending signal 'SIGINT' to process[safety_filter_node-1]
[INFO] [safety_filter_node-1]: process has finished cleanly [pid 306504]
test_exit_code (...) ... ok
```

**Y con el robot simulado.** El launch incluye la simulación del curso; la teleoperación publica en `/cmd_vel_in` y el filtro decide qué llega a `/cmd_vel`:

```bash
ros2 launch m2_8_testing_py safety_sim.launch.py
# otra terminal:
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=cmd_vel_in -p stamped:=true
```

El launch envuelve el `IncludeLaunchDescription` de la simulación en un `GroupAction`. **`IncludeLaunchDescription` no crea un ámbito propio**: sin el grupo, los argumentos que declara o recibe el launch incluido (`gui`, `rviz`, `x`...) sobrescriben los del launch padre que se llamen igual.

Salida real con el robot avanzando a 0.5 m/s hacia la pared: frena progresivamente y se detiene a 0.40 m.

```text
[safety_filter_node-5] [INFO] [safety_filter_node]: Obstáculo a 0.95 m: velocidad lineal 0.50 -> 0.46 m/s
[safety_filter_node-5] [INFO] [safety_filter_node]: Obstáculo a 0.59 m: velocidad lineal 0.50 -> 0.16 m/s
[safety_filter_node-5] [INFO] [safety_filter_node]: Obstáculo a 0.48 m: velocidad lineal 0.50 -> 0.07 m/s
[safety_filter_node-5] [INFO] [safety_filter_node]: Obstáculo a 0.42 m: velocidad lineal 0.50 -> 0.02 m/s
[safety_filter_node-5] [INFO] [safety_filter_node]: Obstáculo a 0.40 m: velocidad lineal 0.50 -> 0.00 m/s
```

![Robot simulado detenido delante de la pared por el filtro de seguridad](assets/2_8_gazebo_safety_stop.png)

### 3.2 C++

Código completo en [`ros2_ws/src/m2_8_testing_cpp`](../../ros2_ws/src/m2_8_testing_cpp/).

```text
m2_8_testing_cpp/
├── package.xml                         ← test_depend: ament_cmake_gtest, ament_cmake_ros,
│                                         launch_testing_ament_cmake, rosbag2_cpp, ...
├── CMakeLists.txt                      ← biblioteca safety_filter exportada + tests
├── include/m2_8_testing_cpp/safety_filter.hpp
├── src/
│   ├── safety_filter.cpp               ← lógica pura (solo la biblioteca estándar)
│   └── safety_filter_node.cpp          ← el nodo
├── launch/safety_sim.launch.py
└── test/
    ├── test_safety_filter.cpp          ← unitarios (gtest)
    ├── test_safety_filter_launch.py    ← integración (el mismo test, apuntando al nodo C++)
    ├── test_regression_bag.cpp         ← regresión (rosbag2_cpp)
    └── data/safety_regression/         ← copia exacta del bag de Python
```

**La lógica como biblioteca.** `safety_filter` es una biblioteca sin dependencias de ROS que enlazan el nodo y los tests, y que se **exporta** para que otros paquetes (las soluciones de los ejercicios) puedan probarla:

```cmake
add_library(safety_filter src/safety_filter.cpp)
target_compile_features(safety_filter PUBLIC c_std_17 cxx_std_20)
target_include_directories(safety_filter PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include/${PROJECT_NAME}>)
...
install(TARGETS safety_filter EXPORT export_${PROJECT_NAME} ...)
ament_export_targets(export_${PROJECT_NAME} HAS_LIBRARY_TARGET)
```

**Los tests en CMake**: todo dentro de `if(BUILD_TESTING)`, para que un `colcon build` normal no compile los tests si se desactivan.

```cmake
if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  ament_lint_auto_find_test_dependencies()

  # Unitarios
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_safety_filter test/test_safety_filter.cpp)
  target_link_libraries(test_safety_filter safety_filter)

  # Regresión: la ruta del bag llega al código como una macro
  find_package(rosbag2_cpp REQUIRED)
  ament_add_gtest(test_regression_bag test/test_regression_bag.cpp)
  target_link_libraries(test_regression_bag
    safety_filter ${rclcpp_TARGETS} ${rosbag2_cpp_TARGETS}
    ${geometry_msgs_TARGETS} ${sensor_msgs_TARGETS})
  target_compile_definitions(test_regression_bag PRIVATE
    REGRESSION_BAG_DIR="${CMAKE_CURRENT_SOURCE_DIR}/test/data/safety_regression")

  # Integración, con el ejecutor aislado de ament_cmake_ros
  find_package(ament_cmake_ros REQUIRED)
  find_package(launch_testing_ament_cmake REQUIRED)
  function(add_ros_isolated_launch_test path)
    set(RUNNER "${ament_cmake_ros_DIR}/run_test_isolated.py")
    add_launch_test("${path}" RUNNER "${RUNNER}" ${ARGN})
  endfunction()
  add_ros_isolated_launch_test(test/test_safety_filter_launch.py)
endif()
```

**Tests unitarios con gtest** ([`test_safety_filter.cpp`](../../ros2_ws/src/m2_8_testing_cpp/test/test_safety_filter.cpp)). `TEST_P` + `INSTANTIATE_TEST_SUITE_P` es el equivalente de `parametrize`:

```cpp
class SafeVelocityProfile
  : public ::testing::TestWithParam<std::pair<double, double>> {};

TEST_P(SafeVelocityProfile, MatchesExpected)
{
  const auto [distance, expected] = GetParam();
  EXPECT_NEAR(safe_linear_velocity(0.5, distance, kConfig), expected, 1e-9);
}

INSTANTIATE_TEST_SUITE_P(
  Profile, SafeVelocityProfile,
  ::testing::Values(
    std::pair{0.2, 0.0}, std::pair{0.4, 0.0}, std::pair{0.7, 0.25},
    std::pair{1.0, 0.5}, std::pair{3.0, 0.5}));
```

**Regresión con `rosbag2_cpp`** ([`test_regression_bag.cpp`](../../ros2_ws/src/m2_8_testing_cpp/test/test_regression_bag.cpp)): `rosbag2_cpp::Reader` lee mensajes serializados y `rclcpp::Serialization<T>` los convierte en mensajes:

```cpp
rosbag2_cpp::Reader reader;
reader.open(std::string(REGRESSION_BAG_DIR));
rclcpp::Serialization<sensor_msgs::msg::LaserScan> scan_serialization;
while (reader.has_next()) {
  auto bag_msg = reader.read_next();
  rclcpp::SerializedMessage serialized(*bag_msg->serialized_data);
  if (bag_msg->topic_name == "/scan") {
    sensor_msgs::msg::LaserScan scan;
    scan_serialization.deserialize_message(&serialized, &scan);
    ...
  }
}
```

**El test de integración es Python** también en el paquete C++: `launch_testing` solo existe en Python. Es el mismo archivo con `package='m2_8_testing_cpp'`.

```bash
cd ros2_ws
colcon build --symlink-install --packages-up-to m2_8_testing_cpp
source install/setup.bash
colcon test --packages-select m2_8_testing_cpp
colcon test-result --verbose
```

Salida real:

```text
Summary: 38 tests, 0 errors, 0 failures, 5 skipped
```

Los 5 omitidos son de `cppcheck`: `ament_cppcheck` se niega a usar la versión instalada (`cppcheck 2.19.0 has known performance issues and therefore will not be used`) salvo que definas `AMENT_CPPCHECK_ALLOW_SLOW_VERSIONS`. No es un fallo de tu código. Salida real del gtest ejecutado directamente (`build/m2_8_testing_cpp/test_safety_filter`):

```text
[       OK ] MinRangeInSector.DetectsFrontObstacle (0 ms)
[       OK ] MinRangeInSector.IgnoresObstaclesOutsideSector (0 ms)
[       OK ] MinRangeInSector.WithoutValidReadingsIsInfinite (0 ms)
[       OK ] SafeVelocity.NoObstacle (0 ms)
[       OK ] Profile/SafeVelocityProfile.MatchesExpected/0 (0 ms)
...
[  PASSED  ] 9 tests.
```

En simulación (`ros2 launch m2_8_testing_cpp safety_sim.launch.py`) el nodo C++ frena igual: de 0.50 a 0.49 m/s a 0.99 m, a 0.17 m/s a 0.60 m y a 0.00 m/s a 0.40 m.

### 3.3 Comparativa Python vs C++

| Aspecto | Python | C++ |
|---|---|---|
| Framework unitario | `pytest`: funciones `test_*` y `assert` | `gtest`: `TEST()`, `EXPECT_*` / `ASSERT_*` |
| Casos parametrizados | `@pytest.mark.parametrize` | `TEST_P` + `INSTANTIATE_TEST_SUITE_P` |
| Comparar decimales | `pytest.approx(x, abs=...)` | `EXPECT_NEAR(a, b, tol)` / `EXPECT_DOUBLE_EQ` |
| Dónde se registran | Automático: `test/test_*.py` | `ament_add_gtest(...)` en `CMakeLists.txt` |
| Test de integración | `launch_testing` + `EnableRmwIsolation()` | El mismo test Python, con `add_launch_test(... RUNNER run_test_isolated.py)` |
| Leer un bag | `rosbag2_py.SequentialReader` + `read_next_ext()` | `rosbag2_cpp::Reader` + `rclcpp::Serialization<T>` |
| Linters | `test_flake8.py`, `test_pep257.py`, `test_mypy.py`... | `ament_lint_auto` (`cppcheck`, `uncrustify`, `lint_cmake`...) |
| Compartir la lógica con otros paquetes | Importar el módulo (`from m2_8_testing_py.safety_filter import ...`) | Exportar la biblioteca (`ament_export_targets`) |

## 4. Inspección y depuración

```bash
colcon test --packages-select m2_8_testing_py --event-handlers console_direct+   # ver la salida en vivo
colcon test-result --all                     # todos los archivos de resultados, también los que pasan
colcon test-result --verbose                 # detalle de los que fallan
cd src/m2_8_testing_py && python3 -m pytest -v test/test_safety_filter.py   # un solo archivo
python3 -m pytest -v -k profile test/test_safety_filter.py                  # solo los tests que contienen "profile"
launch_test src/m2_8_testing_py/test/test_safety_filter_launch.py          # un test de integración
./build/m2_8_testing_cpp/test_safety_filter --gtest_filter='*Profile*'     # un gtest filtrado
ros2 bag info src/m2_8_testing_py/test/data/safety_regression               # contenido del bag
```

- Un test fallido de pytest muestra la línea del `assert` y los valores comparados; uno de gtest, el archivo, la línea y los dos valores.
- Si un test de integración se queda colgado, es casi siempre una espera sin plazo: todas las esperas deben tener *timeout*.
- Si un test de integración falla a veces y a veces no, sospecha de interferencias con otros nodos: ¿está la primera acción `EnableRmwIsolation()`?

![rqt_graph con teleoperación, filtro de seguridad y robot simulado](assets/2_8_rqt_graph_safety.png)

## 5. Errores frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `colcon test` termina sin errores pero hay tests fallidos | `colcon test` no devuelve error por tests fallidos | Mira siempre `colcon test-result --verbose` |
| Los tests de integración fallan "a veces", sobre todo con varios paquetes | Dos tests en paralelo comparten topics y nombres de nodo | `EnableRmwIsolation()` como primera acción (Python) o `RUNNER run_test_isolated.py` (CMake), con `rmw_test_fixture_implementation` / `ament_cmake_ros` en `package.xml` |
| `PytestUnknownMarkWarning: Unknown pytest.mark.launch_test` | La marca no está declarada | Añade `markers = launch_test: ...` en `[tool:pytest]` de `setup.cfg` |
| El test publica y el nodo nunca responde | Se publicó antes de que el descubrimiento conectara los dos nodos | Espera a `get_subscription_count() > 0` y a `count_publishers(...) > 0` antes de publicar |
| El test de integración se queda colgado | Espera sin *timeout* | Todas las esperas con plazo (`spin_until(..., timeout=10.0)`) |
| `assert 0.30000000000000004 == 0.3` falla | Comparación exacta de decimales | `pytest.approx` / `EXPECT_NEAR` |
| El test de regresión no encuentra el bag | Ruta relativa al directorio de trabajo, que cambia según quién ejecute el test | Python: `pathlib.Path(__file__).parent / 'data'`; C++: macro con `${CMAKE_CURRENT_SOURCE_DIR}` |
| Tras un test caído quedan nodos huérfanos | El proceso del test murió sin parar el launch | Búscalos con `ps` y páralos por PID (con `kill -INT`) |
| Un test de propiedades pasa "siempre" | El caso que se quería comprobar no aparece en los datos | Comprueba también que el caso existe (`assert inside`) |
| `D213` o `D301` de `pep257` en los tests | Docstring con el resumen en la primera línea, o con barras invertidas | Resumen en la segunda línea; `r"""` si hay `\` |
| En un launch con otro launch incluido, un argumento del padre cambia de valor solo | `IncludeLaunchDescription` no crea ámbito propio | Envuelve el include en `GroupAction([...])` |

## 6. Ejercicios

Las soluciones están en [soluciones/2_8_testing.md](soluciones/2_8_testing.md).

**Ejercicio 1: más tests unitarios.** En un paquete nuevo (Python y C++) que dependa de `m2_8_testing_py` / `m2_8_testing_cpp`, escribe tests para estos casos: lecturas NaN, `inf` y por debajo de `range_min` mezcladas con una válida; todas las lecturas inválidas; un lidar que mide de 0 a 2π en lugar de -π a π; marcha atrás con un obstáculo pegado; el borde del sector (±30°); y la propiedad "la velocidad nunca crece al acercarse el obstáculo".

<details><summary>Pista</summary>

En Python basta con `from m2_8_testing_py.safety_filter import ...` y `<depend>m2_8_testing_py</depend>`. En C++, `find_package(m2_8_testing_cpp REQUIRED)` y `target_link_libraries(test m2_8_testing_cpp::safety_filter)`. No pruebes exactamente en 30.0°: con coma flotante es frágil; prueba a 29.5° y 30.5°.

</details>

[Ver solución](soluciones/2_8_testing.md#ejercicio-1)

**Ejercicio 2: un test de launch_testing con parámetros.** Escribe un test de integración que lance **dos** instancias del nodo en namespaces distintos: `/default` con los parámetros por defecto y `/strict` con `stop_distance:=1.0` y `slow_distance:=2.0`. Comprueba que (a) si el lidar deja de publicar más de `scan_timeout`, la siguiente orden sale a 0; (b) con un obstáculo a 0.8 m, `/strict` para y `/default` solo reduce; (c) con un obstáculo a 1.5 m, `/strict` reduce a la mitad.

<details><summary>Pista</summary>

`launch_ros.actions.Node(..., namespace='strict', parameters=[{...}])`. El tester publica en `/strict/scan` y `/strict/cmd_vel_in` y escucha `/strict/cmd_vel`. Para esperar sin bloquear los callbacks, haz `spin_once` en un bucle con plazo en lugar de `time.sleep`.

</details>

[Ver solución](soluciones/2_8_testing.md#ejercicio-2)

**Ejercicio 3: regresión con un bag real.** Graba un bag de `/scan` y `/cmd_vel` con el robot simulado avanzando a 0.5 m/s hacia la pared con el filtro en marcha. Recórtalo a la parte interesante (el frenado) y escribe un test que compruebe propiedades: la velocidad está en [0, 0.5]; si el último scan ve un obstáculo a menos de `stop_distance`, la velocidad es 0; el robot nunca se acerca a menos de 0.35 m; y al final está casi parado.

<details><summary>Pista</summary>

`ros2 bag record -o sim_run --topics /scan /cmd_vel`. Para recortar sin escribir código: `ros2 bag convert` con un YAML de salida que tenga `start_time_ns` y `end_time_ns` (y `storage_preset_profile: zstd_small` para comprimir). Empareja cada `/cmd_vel` con el **último** `/scan` anterior del bag.

</details>

[Ver solución](soluciones/2_8_testing.md#ejercicio-3)

**Ejercicio 4 (reto abierto): integración continua.** Diseña un flujo de GitHub Actions que, en cada *push*, compile el workspace del curso dentro de la imagen oficial `ros:rolling`, instale las dependencias con `rosdep` y ejecute `colcon test`, haciendo fallar el flujo si falla algún test. ¿Qué tests dejarías fuera de la CI y por qué? ¿Cómo evitarías descargar todo cada vez?

<details><summary>Pista</summary>

`colcon test-result --verbose` devuelve un código distinto de 0 si algún test falló: úsalo como último paso. La simulación con Gazebo no es buena candidata para CI (lenta y con GPU). Mira también `ros-tooling/action-ros-ci`.

</details>

[Ver solución](soluciones/2_8_testing.md#ejercicio-4)

## 7. Resumen

- **Separa la lógica del nodo**: funciones sin ROS que se prueban con muchos tests unitarios en milisegundos.
- **pytest** (Python) y **gtest** (C++) para los unitarios; los linters de ament también son tests.
- **launch_testing** arranca el nodo real y lo prueba desde fuera: tests activos mientras corre y post-shutdown al terminar.
- **Aísla los tests de integración** (`EnableRmwIsolation()` o `run_test_isolated.py`): si no, se interfieren al ejecutarse en paralelo.
- **Regresión con bags**: entradas + salida de referencia generadas por un script reproducible; con datos reales, comprueba propiedades.
- `colcon test` ejecuta, `colcon test-result --verbose` informa: `colcon test` por sí solo no falla cuando fallan los tests.
- Un filtro de seguridad, ante la duda, **para**: y eso también se prueba.

## 8. Para saber más

- [Testing (tutorial general)](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/About-testing.html)
- [Tests en Python con pytest](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Python.html)
- [Tests en C++ con gtest](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Cpp.html)
- [Tests de integración con launch_testing](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Integration.html)
- [Tests aislados en su propio dominio ROS](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/Isolated-Tests.html)
- [Ejecutar tests desde la línea de órdenes](https://docs.ros.org/en/rolling/Developer-Tools/Debugging/Testing/CLI.html)
- [Linters de ament](https://docs.ros.org/en/rolling/Developer-Tools/Build/Ament-Lint-For-Clean-Code.html)
- [Grabar un bag desde un nodo (Python)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Recording-A-Bag-From-Your-Own-Node-Py.html)
- [Grabar un bag desde un nodo (C++)](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Recording-A-Bag-From-Your-Own-Node-CPP.html)
- [launch_testing (código fuente, rama rolling)](https://github.com/ros2/launch/tree/rolling/launch_testing)
- [launch_testing_ros (código fuente, rama rolling)](https://github.com/ros2/launch_ros/tree/rolling/launch_testing_ros)
- [Documentación de pytest](https://docs.pytest.org/en/stable/)
- [Documentación de GoogleTest](https://google.github.io/googletest/)

[⬅ Anterior](2_7_componentes.md) | [🏠 Índice](../../README.md) | [📂 Fase 2](README.md) | [Siguiente ➡](proyecto_fase2.md)
