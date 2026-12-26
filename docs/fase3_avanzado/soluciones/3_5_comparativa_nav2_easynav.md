# Soluciones · 3.5 Comparativa Nav2 vs EasyNav

[⬅ Volver al módulo 3.5](../3_5_comparativa_nav2_easynav.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

Todas las salidas son reales, del equipo de referencia del curso (Ubuntu 26.04). Las de los ejercicios se obtuvieron en diciembre de 2026 con ROS 2 Rolling (Nav2 de la rama `main` y EasyNav de la rama `rolling`), antes de migrar el curso a Lyrical. El experimento principal del módulo se repitió con Lyrical (Nav2 1.5.4 y EasyNav 0.5.2) y dio los mismos tiempos con diferencias de décimas de segundo (apartado 3.4 del módulo), así que las conclusiones de los ejercicios se mantienen. Los tiempos se miden con el reloj de la simulación.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Tu propia comparativa.**

```bash
cd ~/experimentos          # cualquier carpeta: los bags se crean aquí
source ~/curso_ros2/ros2_ws/install/setup.bash
ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=nav2 language:=py runs:=3
ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=easynav language:=py runs:=3
ros2 run m3_5_benchmark_py analyze_benchmark bench_nav2_py bench_easynav_py \
  --plot comparativa.png --csv intentos.csv
```

Cada `ros2 launch` termina solo, en unos 4 minutos. La tabla del analizador es la del [apartado 3.4 del módulo](../3_5_comparativa_nav2_easynav.md#34-resultados-del-experimento) (con las columnas de `py`). Repitiendo el experimento, los resultados de una ejecución a otra cambian en décimas de segundo y en milímetros: la simulación es casi determinista, porque la ruta, la pose inicial y el reloj son los mismos.

El CSV tiene una fila por intento. Las tres primeras de EasyNav con el cliente Python:

```text
stack,language,run,goal_index,goal_x,goal_y,goal_yaw,success,status,duration,reaction_latency,path_length,final_error,final_yaw_error,mean_abs_linear_acc,mean_abs_angular_acc,cmd_period_mean,cmd_period_max,cmd_count
easynav,py,0,0,3.5,-0.5,0.0,True,SUCCEEDED,23.482,0.027000000000001023,7.924223116731481,0.06764802109728715,0.29265585992178234,0.12925349223348145,0.4241788609960613,0.014486102532427426,0.028999999999999915,1622
easynav,py,0,1,-3.5,2.8,3.1416,True,SUCCEEDED,26.582,0.010000000000005116,8.35637297085259,0.041115181369852885,0.27473109679312224,0.1192641014629058,0.5516633367312499,0.0137815256875973,0.027000000000001023,1930
easynav,py,0,2,-3.0,0.0,0.0,True,SUCCEEDED,12.081000000000003,0.01099999999999568,2.8519913934784107,0.06834286099235334,0.2304654444621092,0.12731003907268612,0.6384733784337764,0.013057359307359306,0.027000000000001023,927
```

**Qué métricas cambian más entre repeticiones del mismo stack.** Para que la comparación sea justa hay que mirarlo **por objetivo**: la desviación típica de la tabla general mezcla objetivos de 2.9 y de 8.4 m.

- Tiempo y distancia de un mismo objetivo: casi nada (±0.1–0.4 s, ±0.1 m).
- Latencia de reacción: con EasyNav varía de 10 a 41 ms, porque depende de en qué punto de su ciclo de tiempo real llega el objetivo; con Nav2, de 28 a 34 ms.
- Suavidad: es la métrica más dispersa (0.08–0.13 m/s² con EasyNav, 0.03–0.08 con Nav2), porque depende de cuántas veces el controlador corrige la velocidad en cada intento.

[⬅ Volver al ejercicio](../3_5_comparativa_nav2_easynav.md#6-ejercicios)

## Ejercicio 2

**Recalcular la suavidad desde los datos en bruto.** Un script que no necesita ningún nodo: solo `rosbag2_py` y la deserialización de `rclpy`, como `analyze_bags.py`.

```python
"""Recalcula la regularidad y la suavidad de /cmd_vel desde un bag (ejercicio 3.5.2)."""
import sys

from geometry_msgs.msg import TwistStamped
from rclpy.serialization import deserialize_message
import rosbag2_py


def read_cmd_vel(bag: str) -> list[tuple[float, float, float]]:
    """Devuelve [(t, v, w)] de /cmd_vel, con t = marca de tiempo del mensaje [s]."""
    reader = rosbag2_py.SequentialReader()
    # storage_id vacío: rosbag2 lo deduce de metadata.yaml (MCAP por defecto).
    reader.open(rosbag2_py.StorageOptions(uri=bag, storage_id=''),
                rosbag2_py.ConverterOptions('', ''))
    reader.set_filter(rosbag2_py.StorageFilter(topics=['/cmd_vel']))
    cmds = []
    while reader.has_next():
        # read_next_ext() sustituye a read_next(), obsoleto en Lyrical: devuelve
        # (topic, datos serializados, instante de recepción, instante de envío).
        _topic, data, _recv_ns, _send_ns = reader.read_next_ext()
        twist = deserialize_message(data, TwistStamped)
        t = twist.header.stamp.sec + twist.header.stamp.nanosec * 1e-9
        cmds.append((t, twist.twist.linear.x, twist.twist.angular.z))
    return cmds


def main() -> None:
    for bag in sys.argv[1:]:
        cmds = read_cmd_vel(bag)
        periods, lin_acc = [], []
        for (t0, v0, _), (t1, v1, _) in zip(cmds, cmds[1:]):
            dt = t1 - t0
            if dt > 1e-6:
                periods.append(dt)
                lin_acc.append(abs(v1 - v0) / dt)
        print(f'{bag}: {len(cmds)} órdenes, periodo medio {1000 * sum(periods) / len(periods):.1f} ms, '
              f'máximo {1000 * max(periods):.0f} ms, |Δv/Δt| medio {sum(lin_acc) / len(lin_acc):.3f} m/s²')


if __name__ == '__main__':
    main()
```

Guárdalo como `cmd_vel_stats.py` fuera del workspace y ejecútalo con el entorno del curso cargado:

```bash
source ~/curso_ros2/ros2_ws/install/setup.bash
python3 cmd_vel_stats.py bench_nav2_py bench_easynav_py
```

```text
bench_nav2_py: 3548 órdenes, periodo medio 50.2 ms, máximo 150 ms, |Δv/Δt| medio 0.044 m/s²
bench_easynav_py: 14020 órdenes, periodo medio 14.7 ms, máximo 10014 ms, |Δv/Δt| medio 0.105 m/s²
```

Comparado con el benchmark (periodo medio 50.0 y 13.8 ms; máximo por intento 50–51 y 26–36 ms; \|Δv/Δt\| 0.05 y 0.11 m/s²):

- **Las medias coinciden casi del todo.** Las diferencias pequeñas se deben a que el benchmark promedia por intento y después entre intentos (cada intento pesa lo mismo), y el script promedia todas las órdenes juntas (los intentos largos pesan más).
- **El periodo máximo, no.** El script ve también lo que pasa **entre objetivos**, cuando el benchmark no mide: con Nav2, la pausa de 1 s entre objetivos deja un hueco de 150 ms; con EasyNav, un hueco de 10 s. EasyNav **no publica nada** cuando no navega (los 10 s de espera antes del primer objetivo), mientras que Nav2 sigue enviando órdenes hasta que el robot se para. Si un controlador de bajo nivel exige recibir órdenes continuamente (un *watchdog*), esto importa.
- **El script no sabe qué es un intento.** Para separar intentos tendría que leer también `/benchmark/trials` (la marca de tiempo del final de cada uno y su duración).

Por eso el bag guarda los datos en bruto además de los resultados: permite comprobar las métricas, o calcular otras nuevas, sin repetir el experimento.

[⬅ Volver al ejercicio](../3_5_comparativa_nav2_easynav.md#6-ejercicios)

## Ejercicio 3

**Igualar los límites de giro.** El archivo de anulaciones solo contiene lo que cambia:

```yaml
# giro_nav2.yaml - Ejercicio 3.5.3: los mismos límites de giro que Nav2.
# Se carga DESPUÉS de easynav_costmap.params.yaml: solo cambia estos valores.
controller_node:
  ros__parameters:
    robot_limits:
      max_angular_vel: 1.5             # Nav2: velocity_smoother.max_velocity[2]
    rpp:
      rotate_to_heading_angular_vel: 1.2   # Nav2: RPP rotate_to_heading_angular_vel
```

```bash
ros2 launch m3_5_benchmark_py benchmark.launch.py stack:=easynav language:=py runs:=3 \
  overrides_file:=$PWD/giro_nav2.yaml label:=easynav_giro bag:=bench_easynav_giro
```

La ruta tiene que ser absoluta (`$PWD/...`): el launch no sabe desde qué carpeta lo lanzas. Mientras corre, se puede comprobar que EasyNav ha cargado los valores nuevos:

```text
$ ros2 param get /controller_node robot_limits.max_angular_vel
Double value is: 1.5
$ ros2 param get /controller_node rpp.rotate_to_heading_angular_vel
Double value is: 1.2
```

Resultado (9 de 9 objetivos alcanzados), comparado con el experimento original y con Nav2:

```bash
ros2 run m3_5_benchmark_py analyze_benchmark bench_easynav_py bench_easynav_giro bench_nav2_py
```

```text
| Métrica | easynav (py) | easynav_giro (py) | nav2 (py) |
|---|---|---|---|
| Éxito | 9/9 (100 %) | 9/9 (100 %) | 9/9 (100 %) |
| Tiempo hasta el objetivo [s] | 20.75 ± 6.69 | 20.28 ± 6.54 | 18.82 ± 6.06 |
| Distancia recorrida [m] | 6.41 ± 2.67 | 6.41 ± 2.69 | 6.27 ± 2.55 |
| Latencia de reacción [ms] | 20.44 ± 11.30 | 23.11 ± 8.92 | 31.22 ± 1.30 |
| Error final de posición [cm] | 5.83 ± 1.48 | 5.71 ± 1.51 | 18.18 ± 1.11 |
| Suavidad: \|Δv/Δt\| medio [m/s²] | 0.11 ± 0.02 | 0.11 ± 0.01 | 0.05 ± 0.02 |
| Suavidad: \|Δω/Δt\| medio [rad/s²] | 0.53 ± 0.12 | 0.69 ± 0.23 | 0.27 ± 0.04 |
| Periodo medio de /cmd_vel [ms] | 13.84 ± 0.71 | 13.05 ± 1.16 | 50.00 ± 0.00 |
| Periodo máximo de /cmd_vel [ms] | 27.67 ± 1.12 | 29.00 ± 1.94 | 50.22 ± 0.44 |
```

Por objetivo (media de 3 intentos; la velocidad media es distancia / tiempo):

| Objetivo | Nav2 | EasyNav | EasyNav con giro de Nav2 |
|---|---|---|---|
| 1 | 21.4 s · 7.74 m · 0.362 m/s | 23.7 s · 8.02 m · 0.339 m/s | 23.4 s · 8.03 m · 0.343 m/s |
| 2 | 24.2 s · 8.19 m · 0.338 m/s | 26.6 s · 8.36 m · 0.314 m/s | 25.7 s · 8.37 m · 0.325 m/s |
| 3 | 10.9 s · 2.89 m · 0.265 m/s | 12.0 s · 2.85 m · 0.238 m/s | 11.7 s · 2.83 m · 0.243 m/s |

**Conclusión: la hipótesis explica poco.** Girar más deprisa ahorra 0.3–0.9 s por objetivo (sobre todo en el 2, que empieza con un giro de casi 180°), pero EasyNav sigue tardando un 8 % más que Nav2. De la diferencia que queda:

- Una parte es el camino: en los objetivos 1 y 2, EasyNav recorre 0.2–0.3 m más (su inflación es mayor: 0.6 m y `cost_scaling_factor` 5, frente a 0.55 y 3), lo que a 0.35 m/s son menos de 1 s.
- El resto es la velocidad media en línea recta: 0.34 frente a 0.36 m/s en el objetivo 1, con la misma velocidad máxima. Los candidatos están en la regulación de velocidad del controlador de EasyNav, que en la configuración del curso frena más: `regulated_linear_scaling_min_speed` 0.15 (Nav2: 0.25), `use_obstacle_regulated_linear_velocity_scaling` (frena cerca de obstáculos) y una aceleración máxima de 0.8 m/s² (Nav2: 1.0).

Y un efecto secundario: \|Δω/Δt\| sube de 0.53 a 0.69 rad/s², porque con límites de giro más altos las correcciones angulares son mayores. Ganar rapidez cuesta suavidad.

Así se trabaja con un benchmark: se formula una hipótesis, se cambia **una** variable, se mide y se acepta o se descarta. El siguiente paso sería igualar la regulación de velocidad lineal y repetir.

[⬅ Volver al ejercicio](../3_5_comparativa_nav2_easynav.md#6-ejercicios)

## Ejercicio 4

**Un escenario que discrimine (reto abierto).** No hay una única solución; esta es una forma de plantearlo.

1. **Escenario.** Obstáculos que no están en el mapa, para que solo se vean con el láser. Tras el arranque, en mitad del camino del objetivo 1 (por ejemplo, una caja en x = 2.5, y = -0.5):

   ```bash
   ros2 run ros_gz_sim create -name caja_sorpresa -x 2.5 -y -0.5 -z 0.25 -string \
     '<sdf version="1.12"><model name="caja_sorpresa"><static>true</static><link name="l">
      <collision name="c"><geometry><box><size>0.5 0.5 0.5</size></box></geometry></collision>
      <visual name="v"><geometry><box><size>0.5 0.5 0.5</size></box></geometry></visual>
      </link></model></sdf>'
   ```

   ```text
   [INFO] [ros_gz_sim]: Requesting list of world names.
   [WARN] [ros_gz_sim]: World name was not provided. Using [curso_world] as the default world.
   [INFO] [ros_gz_sim]: Entity creation successful.
   ```

   Para que sea reproducible, la caja debe aparecer siempre en el mismo momento: un `TimerAction` en un launch propio que incluya `benchmark.launch.py` es más fiable que lanzarla a mano.

2. **Métrica de seguridad.** La distancia mínima a un obstáculo durante cada intento: el mínimo de `/scan` (los valores válidos de `ranges`) mientras hay un objetivo activo. Se puede añadir al nodo (un campo nuevo en `NavTrial`) o calcular después desde el bag, grabando también `/scan`. Restando el radio del robot (unos 0.29 m), se obtiene el margen real.

3. **Repeticiones y estadística.** Con 10–20 intentos por stack, compara las distribuciones con una prueba que no suponga normalidad:

   ```python
   from scipy.stats import mannwhitneyu       # rosdep: python3-scipy
   res = mannwhitneyu(tiempos_nav2, tiempos_easynav)
   print(res.pvalue)   # < 0.05: es poco probable que la diferencia se deba al azar
   ```

   Para la tasa de éxito (éxito o fallo), la prueba exacta de Fisher (`scipy.stats.fisher_exact`) con la tabla 2×2 de éxitos y fallos.

4. **Cuidado con lo que se compara.** Antes de concluir, revisa que las diferencias no vengan de la configuración (tolerancias, límites, inflación; ver el apartado 2.4 del módulo) y no del stack. Una tabla «qué es igual y qué no», como la del módulo, debe acompañar siempre a los resultados.

[⬅ Volver al ejercicio](../3_5_comparativa_nav2_easynav.md#6-ejercicios)

## Para saber más

- [Referencias del módulo «3.5 Comparativa Nav2 vs EasyNav»](../3_5_comparativa_nav2_easynav.md#8-para-saber-más)
- [Configuración de `bt_navigator` y la acción `NavigateToPose` (Nav2)](https://docs.nav2.org/lyrical/configuration_and_development/configuration_guide/core_servers/configuring_bt_navigator/)
- [Guía de ajuste de Nav2](https://docs.nav2.org/lyrical/configuration_and_development/tuning_guide/)

[⬅ Volver al módulo 3.5](../3_5_comparativa_nav2_easynav.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
