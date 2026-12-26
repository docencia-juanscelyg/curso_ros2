# Soluciones · 3.10 Rendimiento y reproducibilidad

[⬅ Volver al módulo 3.10](../3_10_rendimiento_reproducibilidad.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

Todas las medidas se tomaron en el equipo de referencia del curso (Intel i9-14900HX, Ubuntu 26.04, Cyclone DDS), con ROS 2 Rolling antes de migrar el curso a Lyrical, salvo la imagen de Docker del ejercicio 2, que se ha vuelto a construir y medir con Lyrical con otras simulaciones en marcha (carga media ≈ 4,5). Tus números serán distintos; lo que debe repetirse son las **tendencias**.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Medir latencias con distintos QoS y lenguajes.**

No hace falta código nuevo: todo sale de los parámetros de los nodos del ejemplo. Cada experimento escribe su CSV:

```bash
# Las tres configuraciones de QoS con 4 MB (4194304 bytes)
ros2 launch m3_10_performance_cpp latency.launch.py payload_bytes:=4194304 \
  reliability:=reliable depth:=10 csv_path:=$PWD/cpp_4m_rel.csv
ros2 launch m3_10_performance_cpp latency.launch.py payload_bytes:=4194304 \
  reliability:=best_effort depth:=10 csv_path:=$PWD/cpp_4m_be.csv
ros2 launch m3_10_performance_cpp latency.launch.py payload_bytes:=4194304 \
  reliability:=reliable depth:=1 csv_path:=$PWD/cpp_4m_rel_d1.csv

# Ping en C++ contra pong en Python (1 KB): dos terminales, el pong primero
ros2 run m3_10_performance_py latency_pong
ros2 run m3_10_performance_cpp latency_ping --ros-args -p csv_path:=$PWD/mix_cpp_ping_py_pong.csv

# Tabla resumen
ros2 run m3_10_performance_py latency_report cpp_4m_rel.csv cpp_4m_be.csv \
  cpp_4m_rel_d1.csv cpp_1024.csv mix_cpp_ping_py_pong.csv
```

Salida real de `latency_report` (RTT en ms; `cpp_1024` es la referencia C++ ↔ C++ del ejemplo guiado):

| Experimento | n | media | p50 | p95 | p99 | máx |
|---|---|---|---|---|---|---|
| cpp_4m_rel | 990 | 11.098 | 5.875 | 52.147 | 103.755 | 174.390 |
| cpp_4m_be | 952 | 6.707 | 6.444 | 8.478 | 12.237 | 17.446 |
| cpp_4m_rel_d1 | 973 | 7.909 | 7.235 | 15.013 | 17.766 | 29.919 |
| cpp_1024 | 1000 | 0.333 | 0.317 | 0.664 | 0.799 | 3.003 |
| mix_cpp_ping_py_pong | 1000 | 0.515 | 0.489 | 0.901 | 1.036 | 2.464 |

Las pérdidas (línea `RESULTADO ... perdidos=`) fueron 10, 48 y 27 respectivamente para las tres configuraciones de 4 MB, y 0 en las de 1 KB.

**Interpretación**

- **Pierde más `best_effort`** (48 de 1000): un mensaje de 4 MB se fragmenta en cientos de paquetes UDP; si se pierde uno solo, DDS descarta el mensaje entero y no lo reenvía.
- **La peor cola es la de `reliable` con `depth` 10**: p99 de 104 ms y máximo de 174 ms. Las retransmisiones de un mensaje retrasan a los siguientes, que esperan en la cola; la mediana (5,9 ms) es la mejor de las tres, pero los picos son diez veces mayores. Es exactamente el caso en el que la media (11 ms) engaña.
- **`reliable` con `depth` 1** es un compromiso: cuando llega un mensaje nuevo, el viejo pendiente se descarta, así que nunca se acumula retraso (p99 de 18 ms), a costa de perder 27.
- Las 10 pérdidas de `reliable` d10 no son del transporte: son mensajes que seguían en camino cuando el ping cerró la medida (1 s después del último envío).
- **Pong en Python:** el RTT mediano pasa de 0,317 ms (C++ ↔ C++) a 0,489 ms. La diferencia, unos **0,17 ms por mensaje**, es lo que añade el pong en Python (despertar el executor de rclpy, deserializar a objetos Python y volver a serializar). El propio pong informó de un tiempo de ida con p50 de 0,326 ms (`Ida n=200 media=0.353 p50=0.326`), que incluye un trayecto del middleware.

> Para sensores de mucho caudal (imágenes, nubes de puntos) suele convenir `best_effort` con `depth` pequeño: un dato viejo no sirve y es mejor perderlo que retrasar los siguientes. Para órdenes o mapas, `reliable`.

## Ejercicio 2

**Contenedor y CI.** Solución en [soluciones/m3_10_ej2_docker_ci/](../../../ros2_ws/src/soluciones/m3_10_ej2_docker_ci/):

| Archivo | Qué contiene |
|---|---|
| [Dockerfile](../../../ros2_ws/src/soluciones/m3_10_ej2_docker_ci/Dockerfile) | Imagen `ros:lyrical` fijada por digest, rosdep, compilación en Release y experimento por defecto |
| [ci.yml](../../../ros2_ws/src/soluciones/m3_10_ej2_docker_ci/ci.yml) | Workflow de GitHub Actions: compila, prueba y guarda un CSV como artefacto |
| [README.md](../../../ros2_ws/src/soluciones/m3_10_ej2_docker_ci/README.md) | Cómo construir, ejecutar y activar el CI |

La carpeta lleva un `COLCON_IGNORE` porque no es un paquete: colcon no debe intentar compilarla.

### Dockerfile

Puntos clave:

- `ARG BASE_IMAGE=ros@sha256:2c189b...` y `FROM ${BASE_IMAGE}`. Con la etiqueta `ros:lyrical` a secas, la imagen cambia cada vez que se republica Lyrical y el experimento deja de ser repetible. El digest se obtiene con `docker image inspect ros:lyrical --format '{{index .RepoDigests 0}}'`.
- Se copia **solo** la carpeta del paquete, no todo `src/`: la imagen contiene exactamente lo que el experimento necesita y otros cambios del workspace no invalidan la caché de Docker.
- `apt-get update`, `rosdep update`, `rosdep install` y la limpieza de `/var/lib/apt/lists` van en **una sola capa** `RUN`: si se separan, la lista de paquetes de una capa antigua puede quedar desfasada y la imagen crece con archivos que luego se borran.
- Compilación con `-DCMAKE_BUILD_TYPE=Release`. Un binario de depuración da latencias peores y no comparables.
- `VOLUME /results` y `CMD ros2 launch m3_10_performance_cpp latency.launch.py csv_path:=/results/rtt.csv`.

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws/src
docker build -f soluciones/m3_10_ej2_docker_ci/Dockerfile -t curso/latency:1.0 .
mkdir -p ~/results
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v ~/results:/results curso/latency:1.0
```

Resultados reales:

- Construcción: **60,2 s** con la imagen base ya descargada; imagen final de unos 1,5 GB, casi todo de la imagen base `ros:lyrical` (las capas del experimento añaden unos 10 MB). Docker 29.1.3 usa aquí el constructor clásico porque BuildKit (`buildx`) no está instalado; avisa de ello pero funciona igual.
- Dentro del contenedor (`--network none`, ping y pong en el mismo contenedor, 1 KB):
  `RESULTADO RTT n=1000 media=0.375 p50=0.369 p95=0.572 p99=0.644 max=0.822 ms perdidos=0`
- Fuera, en el sistema (con el mismo middleware por defecto, Fast DDS), la misma prueba dio p50 = 0,357 ms. **Dentro y fuera coinciden**: el contenedor no añade latencia porque los dos procesos comparten el núcleo; con `--network none` DDS usa solo la interfaz de loopback, lo que además aísla el experimento del resto de la red (y de otros nodos del mismo `ROS_DOMAIN_ID`).

> ERROR TÍPICO: ejecutar el contenedor sin `--user`. El CSV de `~/results` queda a nombre de `root` y no puedes borrarlo sin sudo. Con `--user "$(id -u):$(id -g)" -e HOME=/tmp` el archivo es tuyo (`HOME=/tmp` hace falta porque ese usuario no existe dentro de la imagen y ROS necesita escribir sus logs en algún sitio).

### Workflow de CI

- Se ejecuta en `ubuntu-latest` pero dentro de un contenedor `ubuntu:resolute` (Ubuntu 26.04), la plataforma de Lyrical.
- `ros-tooling/setup-ros@0.7.22` instala Lyrical; `ros-tooling/action-ros-ci@0.4.8` clona el repositorio, ejecuta rosdep, compila y lanza `colcon test` sobre `m3_10_performance_cpp` y `m3_10_performance_py`.
- Un último paso hace `source` del workspace que deja `action-ros-ci` (salida `ros-workspace-directory-name`), lanza un experimento corto y sube el CSV con `actions/upload-artifact@v7`.
- Las acciones van fijadas por versión: con `@master` un cambio ajeno podría romper tu CI sin que tú hayas tocado nada.

Para activarlo, copia `ci.yml` a `.github/workflows/` en la raíz de tu repositorio. **Este workflow no se ha podido ejecutar en el entorno del curso** (hace falta un repositorio en GitHub); se comprobó que el YAML es válido y que las versiones de las tres acciones existen.

> Una latencia medida en un runner compartido de GitHub no sirve para comparar con tu equipo: el CI sirve para comprobar que el experimento **se ejecuta** y produce un CSV válido, no para fijar sus números.

## Ejercicio 3

**Publicar un dataset.** Solución en [soluciones/m3_10_ej3_dataset/](../../../ros2_ws/src/soluciones/m3_10_ej3_dataset/):

| Archivo | Qué hace |
|---|---|
| [make_dataset.sh](../../../ros2_ws/src/soluciones/m3_10_ej3_dataset/make_dataset.sh) | Recorta, comprime, añade metadatos, calcula SHA-256 y copia la ficha |
| [step1_tf_static.yaml](../../../ros2_ws/src/soluciones/m3_10_ej3_dataset/step1_tf_static.yaml) | Opciones de salida del paso 1: extrae solo `/tf_static` |
| [publish_output.yaml](../../../ros2_ws/src/soluciones/m3_10_ej3_dataset/publish_output.yaml) | Opciones de salida finales: MCAP, `zstd_small`, `custom_data` |
| [DATASET_CARD.md](../../../ros2_ws/src/soluciones/m3_10_ej3_dataset/DATASET_CARD.md) | Plantilla de la ficha del dataset |

### Grabación

Con la simulación de la fase 2 en marcha y el robot moviéndose:

```bash
ros2 bag record -o dataset_raw --topics /scan /odom /tf /tf_static /imu /joint_states /clock
```

Resultado: 33,6 s, 41 519 mensajes, 5,4 MiB. **El 81 % de los mensajes son de `/clock`** (33 602): Gazebo lo publica a 1 kHz.

### Lo que falla si solo recortas

Recortar con `start_time_ns` en un solo `ros2 bag convert` parece suficiente, pero `ros2 bag info` del resultado muestra `/tf_static | Count: 0`. `/tf_static` se publica **una vez** al arrancar (QoS *transient local*); al quitar los 5 primeros segundos, desaparece. Sin él, `tf2_echo odom laser_link` falla al reproducir porque no existe la transformación `base_link → laser_link`.

Por eso el script lo hace en dos pasos:

```mermaid
flowchart LR
    raw[("dataset_raw (33,6 s)")]:::tool
    s1["Paso 1: convert, solo /tf_static"]:::rosnode
    tfs[("tf_static_only")]:::tool
    s2["Paso 2: convert con dos entradas"]:::rosnode
    out[("curso_world_drive_v1 (MCAP + zstd + custom_data)")]:::tool
    sha["sha256sum + ficha"]:::rosnode
    raw --> s1 --> tfs --> s2
    raw -- "start_time_ns = inicio + 5 s" --> s2
    s2 --> out --> sha
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#fff
    classDef tool fill:#00838f,stroke:#006064,color:#fff
```

1. Extrae `/tf_static` del bag original a un bag temporal.
2. Hace un `convert` con **dos** `input_bags`: el temporal completo y el original con `start_time_ns`. La salida usa `storage_preset_profile: zstd_small` y añade `custom_data` (dataset, versión, robot y licencia CC-BY-4.0).
3. Calcula `SHA256SUMS` y copia la ficha como `README.md`.

```bash
cd ~/ws/ros_ws/src/curso_ros2/ros2_ws/src/soluciones/m3_10_ej3_dataset
./make_dataset.sh ~/datos/dataset_raw 5 curso_world_drive_v1
```

Salida real (final de `ros2 bag info`):

```text
Bag size:          1.5 MiB
Storage id:        mcap
ROS Distro:        lyrical
Duration:          33.621675899s
Messages:          35360
Topic information: Topic: /clock | Type: rosgraph_msgs/msg/Clock | Count: 28619 | Serialization Format: cdr
                   Topic: /imu | Type: sensor_msgs/msg/Imu | Count: 2862 | Serialization Format: cdr
                   Topic: /joint_states | Type: sensor_msgs/msg/JointState | Count: 1431 | Serialization Format: cdr
                   Topic: /odom | Type: nav_msgs/msg/Odometry | Count: 842 | Serialization Format: cdr
                   Topic: /scan | Type: sensor_msgs/msg/LaserScan | Count: 286 | Serialization Format: cdr
                   Topic: /tf | Type: tf2_msgs/msg/TFMessage | Count: 1319 | Serialization Format: cdr
                   Topic: /tf_static | Type: tf2_msgs/msg/TFMessage | Count: 1 | Serialization Format: cdr
Dataset listo en curso_world_drive_v1 (completa curso_world_drive_v1/README.md antes de publicarlo)
```

`/tf_static` tiene `Count: 1` y el tamaño baja de 5,4 MiB a 1,5 MiB. La duración sigue siendo de 33,6 s porque incluye el mensaje de `/tf_static` del instante inicial; los demás topics empiezan 5 s más tarde. Los metadatos quedan dentro del bag, en `metadata.yaml`:

```yaml
  custom_data:
    license: CC-BY-4.0
    robot: curso_robot
    version: 1.0
```

Y el destinatario comprueba la integridad con:

```bash
cd curso_world_drive_v1 && sha256sum -c SHA256SUMS
```

### Qué hacer con `/clock`

La tentación es quitar `/clock` (el 81 % de los mensajes) y reproducir con `ros2 bag play --clock`. **No funciona con datos de simulación**: las cabeceras de los mensajes llevan **tiempo simulado** (unos 5,6 s al empezar), mientras que `--clock` publica la hora de *grabación*, que es la hora del sistema (1 797 723 253 s). TF2 vería transformaciones con 50 años de diferencia y no podría interpolar. Por eso el dataset **conserva `/clock`** y se reproduce **sin** `--clock`:

```bash
ros2 bag play curso_world_drive_v1
ros2 run tf2_ros tf2_echo odom laser_link --ros-args -p use_sim_time:=true
```

Salida real durante la reproducción:

```text
At time 6.392000000
- Translation: [0.498, 0.168, 0.185]
- Rotation: in Quaternion (xyzw) [0.000, 0.000, 0.260, 0.966]
```

Con datos de un robot real (cabeceras en hora del sistema) sí puedes quitar `/clock` y usar `--clock`.

## Ejercicio 4

**¿Dónde se va el tiempo?** Este reto es abierto; aquí tienes una forma de abordarlo y una mejora medida.

### Parte 1: repartir el RTT con la traza

```bash
ros2 launch m3_10_performance_cpp trace_latency.launch.py payload_bytes:=1048576 \
  samples:=2000 session_name:=latency_1mb
ros2 run m3_10_performance_py trace_callbacks ~/.ros/tracing/latency_1mb
```

El razonamiento: RTT = callback del timer del ping (marca de tiempo y publicación) + transporte de ida + callback del pong (recibir y volver a publicar) + transporte de vuelta + callback de suscripción del ping. La traza da la duración de los tres callbacks; lo que falta hasta el RTT es el middleware.

Salida real:

```text
[latency_ping-2] [INFO] [latency_ping]: RESULTADO RTT n=2000 media=2.605 p50=2.158 p95=5.027 p99=7.236 max=16.863 ms perdidos=0
```

| Callback (propietario) | n | media | p50 | p99 | máx |
|---|---|---|---|---|---|
| Subscription, node: latency_pong, tid: 593930, topic: /ping | 2050 | 0.9402 | 0.7870 | 3.1240 | 9.5470 |
| Timer, node: latency_ping, tid: 593931, period: 10 ms | 2051 | 0.8635 | 0.7130 | 2.9130 | 7.7160 |
| Timer, node: latency_ping, tid: 593931, period: 2000 ms | 10 | 0.0550 | 0.0500 | 0.0770 | 0.0770 |
| Timer, node: latency_pong, tid: 593930, period: 2000 ms | 10 | 0.0622 | 0.0480 | 0.1070 | 0.1070 |
| Timer, node: latency_ping, tid: 593931, period: 1000 ms | 1 | 0.4100 | 0.4100 | 0.4100 | 0.4100 |
| Subscription, node: latency_ping, tid: 593931, topic: /pong | 2050 | 0.0025 | 0.0020 | 0.0080 | 0.0310 |

Reparto de la mediana del RTT (2,158 ms):

| Tramo | p50 (ms) | Qué incluye |
|---|---|---|
| Timer del ping (10 ms) | 0,713 | Marca de tiempo y `publish()` de 1 MB: serializar y entregar a DDS ocurre **dentro** del callback |
| Suscripción del pong a `/ping` | 0,787 | Recibir el mensaje y volver a publicarlo (otra serialización de 1 MB) |
| Suscripción del ping a `/pong` | 0,002 | Solo calcular el RTT y guardarlo |
| Resto (middleware) | ≈ 0,66 | Transporte por loopback, fragmentación y reensamblado, deserializar y despertar a cada executor, dos veces |

Con 1 KB (sección 4 del módulo: 0,073 + 0,077 + 0,004 ms de callbacks para 0,49 ms de RTT) los callbacks son un 30 % del RTT; con 1 MB, un 70 %. Lo caro es **copiar y serializar** el megabyte, y en C++ eso ocurre dentro de `publish()`, es decir, dentro del callback que publica. Los picos van juntos: el p99 de esos dos callbacks (≈3 ms cada uno) explica buena parte del p99 del RTT (7,2 ms). Conclusión: para bajar el RTT de mensajes grandes hay que **evitar copias**, no tocar el QoS. Es lo que hace la parte 2.

> La traza de este experimento ocupó **1,2 GB** (y 0,9 GB más al convertirla) porque la sesión de usuario grabó también otras simulaciones que había en marcha; `trace_callbacks` se queda solo con los procesos `latency_*`. Borra `~/.ros/tracing/latency_1mb` al terminar.

### Parte 2: bajar el RTT de 1 MB con comunicación intra-proceso

Solución en [soluciones/m3_10_ej4_intra_process_cpp/](../../../ros2_ws/src/soluciones/m3_10_ej4_intra_process_cpp/). El ejecutable `latency_intra` crea el mismo ping y el mismo pong (mismos topics, parámetros y formato de salida), pero **en un solo proceso** y con un solo executor. Lo esencial:

```cpp
// Los dos nodos con las mismas opciones: intra-proceso activado salvo --no-intra
const auto options = rclcpp::NodeOptions().use_intra_process_comms(intra);
auto ping = std::make_shared<LatencyPing>(options);
auto pong = std::make_shared<LatencyPong>(options);

// En el ping: un unique_ptr nuevo por envío y publish(std::move(msg))
auto msg = std::make_unique<sensor_msgs::msg::Image>();
msg->data.resize(payload_);
msg->header.stamp = now();
publisher_->publish(std::move(msg));

// En el pong: recibe UniquePtr y devuelve EL MISMO objeto
[this](sensor_msgs::msg::Image::UniquePtr msg) {publisher_->publish(std::move(msg));}
```

```bash
colcon build --symlink-install --packages-select m3_10_ej4_intra_process_cpp
source install/setup.bash
ros2 run m3_10_ej4_intra_process_cpp latency_intra \
  --ros-args -p payload_bytes:=1048576 -p csv_path:=$PWD/intra_1048576.csv
ros2 run m3_10_ej4_intra_process_cpp latency_intra --no-intra \
  --ros-args -p payload_bytes:=1048576 -p csv_path:=$PWD/intra_no_1048576.csv
```

Salida real:

```text
[INFO] [latency_ping]: Ping a 100 Hz, carga 1048576 B, 1000 muestras, intra-proceso: sí
[INFO] [latency_ping]: RESULTADO RTT n=1000 media=0.031 p50=0.026 p95=0.061 p99=0.083 max=0.114 ms perdidos=0
[INFO] [latency_ping]: Ping a 100 Hz, carga 1048576 B, 1000 muestras, intra-proceso: no
[INFO] [latency_ping]: RESULTADO RTT n=1000 media=1.874 p50=1.674 p95=3.915 p99=4.548 max=8.174 ms perdidos=0
```

Comparación con el ejemplo del módulo (dos procesos) usando `latency_report ... --plot`:

| Experimento | n | media | p50 | p95 | p99 | máx |
|---|---|---|---|---|---|---|
| cpp_1048576 (dos procesos) | 1000 | 2.706 | 2.592 | 5.054 | 6.942 | 8.589 |
| intra_no_1048576 (un proceso, por DDS) | 1000 | 1.874 | 1.674 | 3.915 | 4.548 | 8.174 |
| intra_1048576 (un proceso, intra-proceso) | 1000 | 0.031 | 0.026 | 0.061 | 0.083 | 0.114 |

![CDF del RTT con 1 MB: dos procesos, un proceso por DDS y un proceso con intra-proceso](../assets/3_10_intra_cdf.png)

**Conclusiones**

- Con intra-proceso, el RTT de 1 MB baja **100 veces** (p50 de 2,592 ms a 0,026 ms) y deja de depender del tamaño: con 1 KB se obtuvo p50 = 0,033 ms, prácticamente lo mismo. Ya no se copia ni se serializa nada: el `unique_ptr` creado por el ping va al pong y vuelve al ping.
- Meter los dos nodos en un proceso **sin** activar intra-proceso solo mejora un 35 % (p50 1,674 ms): los mensajes siguen pasando por DDS, aunque sea dentro del mismo proceso.
- La cola también desaparece: p99 de 0,083 ms frente a 6,942 ms.
- El precio: los nodos tienen que estar en el mismo proceso (componentes, [módulo 2.7](../../fase2_intermedio/2_7_componentes.md)), escritos en C++, y el historial del QoS tiene que ser `KeepLast` (intra-proceso no admite `KeepAll`). Si el suscriptor está en otro proceso, ese suscriptor recibe el mensaje por DDS como siempre.

> ERROR TÍPICO: activar `use_intra_process_comms(true)` y publicar con `publish(*msg)` o con un mensaje reutilizado. rclcpp tiene que copiarlo y la ganancia desaparece casi entera. Hay que crear un `unique_ptr` nuevo por envío y moverlo.

Otras vías que puedes medir con el mismo método: Fast DDS o Zenoh como RMW (`RMW_IMPLEMENTATION=rmw_fastrtps_cpp` / `rmw_zenoh_cpp`), mensajes prestados con tipos de tamaño fijo, o un `MultiThreadedExecutor`. Mide cada cambio con al menos 1000 muestras y compara las CDF.

## Para saber más

- [Referencias del módulo «3.10 Rendimiento y reproducibilidad»](../3_10_rendimiento_reproducibilidad.md#8-para-saber-más)
- [Tracing: trazar y analizar una aplicación con ros2_tracing](https://docs.ros.org/en/lyrical/Developer-Tools/Introspection-and-analysis/Tracing/ROS2-Tracing-Trace-and-Analyze.html)
- [ros2_tracing (código y documentación)](https://github.com/ros2/ros2_tracing)

[⬅ Volver al módulo 3.10](../3_10_rendimiento_reproducibilidad.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
