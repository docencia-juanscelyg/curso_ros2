# Soluciones · 3.9 Sistemas distribuidos y micro-ROS

[⬅ Volver al módulo 3.9](../3_9_distribuido_microros.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)
- [Ejercicio 4](#ejercicio-4)

## Ejercicio 1

**Dos robots y dos dominios.**

**(a) Teleoperar `robot2`.** `teleop_twist_keyboard` publica en `cmd_vel`, un nombre relativo; basta con lanzarlo en el namespace del robot (`__ns`) y pedirle mensajes `TwistStamped`, que es lo que espera el puente del curso:

```bash
ros2 launch m3_9_distributed_py fleet_sim.launch.py                                   # terminal 1
ros2 run teleop_twist_keyboard teleop_twist_keyboard \
  --ros-args -r __ns:=/robot2 -p stamped:=true                                         # terminal 2
```

Conduce `robot2` hacia `robot1` (tecla `i` para avanzar, `k` para parar). Cuando la distancia baja de 1.5 m, `fleet_monitor` pasa de `INFO` a `WARN`. `teleop_twist_keyboard` necesita una terminal interactiva; la salida siguiente se obtuvo enviando órdenes equivalentes con un *script* (robot1 a 0.5 m/s durante 8 s y robot2 a 0.25 m/s durante 4 s):

```text
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (-0.02, 0.00) | robot2 (2.00, -1.00) | mínima 2.25 m (robot1-robot2)
[fleet_monitor-9] [INFO] [fleet_monitor]: robot1 (0.47, 0.00) | robot2 (2.00, -1.00) | mínima 1.83 m (robot1-robot2)
[fleet_monitor-9] [WARN] [fleet_monitor]: robot1 (0.96, 0.00) | robot2 (2.00, -1.00) | mínima 1.44 m (robot1-robot2): ¡demasiado cerca!
```

```text
$ ros2 topic echo --once /fleet/min_distance
data: 1.4162773801757134
---
```

Errores típicos: sin `-r __ns:=/robot2`, el teleop publica en `/cmd_vel`, que nadie escucha en la simulación de dos robots; sin `-p stamped:=true`, publica `Twist` y el puente (que espera `TwistStamped`) no lo traduce.

**(b) Dominios y alcance del descubrimiento.** Un `talker` en el dominio de siempre y varios `listener` con distintas variables (el `talker` del equipo de referencia está en el dominio 53):

```bash
ros2 run demo_nodes_cpp talker                                                    # terminal 1
ros2 run demo_nodes_cpp listener                                                  # mismo dominio
ROS_DOMAIN_ID=99 ros2 run demo_nodes_cpp listener                                 # otro dominio
ROS_AUTOMATIC_DISCOVERY_RANGE=OFF ros2 run demo_nodes_cpp listener                # sin descubrimiento
ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ros2 run demo_nodes_cpp listener          # solo esta máquina
ROS_DOMAIN_ID=99 ros2 topic list --no-daemon                                      # ¿qué hay en el dominio 99?
```

Resultados reales (5 s por prueba):

```text
== mismo dominio (53)
[INFO] [listener]: I heard: [Hello World: 3]
[INFO] [listener]: I heard: [Hello World: 4]
== dominio 99
(ningún mensaje)
== dominio 53, ROS_AUTOMATIC_DISCOVERY_RANGE=OFF
(ningún mensaje)
== dominio 53, ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
[INFO] [listener]: I heard: [Hello World: 17]
[INFO] [listener]: I heard: [Hello World: 18]
== topic list en dominio 99
/parameter_events
/rosout
```

| Configuración del `listener` | ¿Recibe? | Por qué |
|---|---|---|
| Mismo dominio | Sí | Mismo grafo |
| `ROS_DOMAIN_ID=99` | No | Otro grafo: ni siquiera ve el topic `/chatter` |
| `ROS_AUTOMATIC_DISCOVERY_RANGE=OFF` | No | No descubre a nadie, ni en la misma máquina |
| `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` | Sí | El `talker` está en la misma máquina |

Con `LOCALHOST`, un `talker` de **otra** máquina no se vería; para un robot concreto se añadiría su IP en `ROS_STATIC_PEERS`. En la tabla completa de combinaciones de la [guía de descubrimiento](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Improved-Dynamic-Discovery.html) se ve que las dos partes deben estar de acuerdo.

## Ejercicio 2

**Cambiar a Zenoh.**

En el equipo propio, tras `rosdep install --from-paths src --ignore-src -r -y` (que instala `ros-rolling-rmw-zenoh-cpp`, declarado en `m3_9_distributed_py` y `m3_9_distributed_cpp`):

```bash
# Terminal 1: el router
ros2 run rmw_zenoh_cpp rmw_zenohd
# Terminales 2 y 3: los nodos, con el mismo RMW
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
ros2 daemon stop                 # el demonio se arrancó con el RMW anterior
ros2 run demo_nodes_cpp talker
ros2 run demo_nodes_cpp listener
```

La prueba se hizo primero en un contenedor de la imagen oficial `ros:rolling` (Ubuntu 26.04.1), actualizada con `apt-get dist-upgrade` e instalando `ros-rolling-rmw-zenoh-cpp` (versión 0.14.2) y `ros-rolling-demo-nodes-cpp`, y se repitió en el equipo de referencia con el paquete instalado por rosdep: mismos avisos sin router y los mismos mensajes con él. Lo único que cambia es la dirección que anuncia el router (la IP del contenedor o la de tu red). Salida real del contenedor:

**Sin router** (talker y listener arrancados, ningún mensaje recibido):

```text
WARN ThreadId(06) zenoh::net::runtime::orchestrator: Scouting delay elapsed before start conditions are met.
[WARN] [rmw_zenoh_cpp]: Unable to connect to a Zenoh router. Have you started a router with `ros2 run rmw_zenoh_cpp rmw_zenohd`?
[WARN] [rmw_zenoh_cpp]: Unable to connect to a Zenoh router after 1 attempt(s). Please ensure that a Zenoh router is running and can be reached. You may increase the number of attempts to check for a router by setting the ZENOH_ROUTER_CHECK_ATTEMPTS environment variable. Proceeding with initialization but other peers will not discover or receive data from peers in this session until a router is started.
[INFO] [talker]: Publishing: 'Hello World: 1'
```

El `talker` publica, pero el `listener` no recibe nada: sin router, los nodos no se descubren.

**Con router:**

```text
INFO ThreadId(02) zenoh::net::runtime: Using ZID: c1e6d8e53a24decb4ceb4642ef1f3cba
INFO ThreadId(02) zenoh::net::runtime::orchestrator: Zenoh can be reached at: tcp/172.17.0.2:7447
Started Zenoh router with id c1e6d8e53a24decb4ceb4642ef1f3cba
[INFO] [listener]: I heard: [Hello World: 2]
[INFO] [listener]: I heard: [Hello World: 3]
[INFO] [listener]: I heard: [Hello World: 4]
```

Conclusiones:

- Zenoh no usa *multicast* para descubrir nodos: el router (puerto TCP 7447) hace de punto de encuentro. Por eso funciona mejor que DDS en redes que filtran *multicast* (muchas WiFi) y a través de Internet.
- Todos los procesos del sistema deben usar Zenoh: un nodo con Cyclone DDS no ve a uno con Zenoh. Para la simulación de dos robots, eso incluye los puentes `ros_gz_bridge` y `robot_state_publisher` (exporta `RMW_IMPLEMENTATION` antes del `ros2 launch`).
- `ROS_AUTOMATIC_DISCOVERY_RANGE` y `ROS_STATIC_PEERS` no se aplican a Zenoh; para conectar varias máquinas se configura el router ([rmw_zenoh](https://github.com/ros2/rmw_zenoh)).

> **Imagen Docker antigua:** sin `apt-get dist-upgrade`, instalar solo `ros-rolling-rmw-zenoh-cpp` y `ros-rolling-demo-nodes-cpp` en la imagen `ros:rolling` falló con `symbol lookup error: ... undefined symbol: _ZN12class_loader4impl18closeLibraryHandle...`: los paquetes nuevos necesitaban un `class_loader` más reciente que el de la imagen. En Rolling, actualiza siempre todo el sistema antes de instalar paquetes sueltos.

## Ejercicio 3

**Una IMU en un microcontrolador.**

**El agente.** Con la imagen Docker oficial (el agente no está en apt para Rolling):

```bash
docker run -it --rm --net=host microros/micro-ros-agent:rolling udp4 --port 8888 -v6
```

`--net=host` es necesario por dos motivos: la placa envía UDP al puerto 8888 **del PC**, y el lado ROS 2 del agente debe descubrir por DDS a los nodos del PC. Salida real al arrancar (sin placa conectada, el agente queda a la espera):

```text
[1797725354.099786] info     | UDPv4AgentLinux.cpp | init                     | running...             | port: 8888
[1797725354.099997] info     | Root.cpp           | set_verbose_level        | logger setup           | verbose_level: 6
```

Con una placa (por ejemplo, una ESP32 con WiFi y el ejemplo de publicador de [micro_ros_platformio](https://github.com/micro-ROS/micro_ros_platformio)), al conectarse aparecen en el log la sesión y las entidades creadas, y el topic de la placa en `ros2 topic list`. Para conexión por cable se usa `serial --dev /dev/ttyUSB0` en lugar de `udp4 --port 8888` (y `-v /dev:/dev --privileged` en `docker run` para que el contenedor vea el puerto).

> **No comprobado sin hardware:** la imagen del agente usa Fast DDS para su lado ROS 2 y el equipo de referencia, Cyclone DDS. Los dos implementan el estándar DDS y deberían comunicarse si comparten `ROS_DOMAIN_ID` (pasa la variable al contenedor con `-e ROS_DOMAIN_ID=...`), pero sin una placa no se ha podido verificar. Si no ves los topics de la placa, prueba con `RMW_IMPLEMENTATION=rmw_fastrtps_cpp` en tus terminales.

**La alternativa simulada.** El nodo `mcu_imu` hace lo que haría el firmware: publicar la IMU con QoS *best effort* a 20 Hz. Código: [`soluciones/m3_9_ej3_mcu_imu_py`](../../../ros2_ws/src/soluciones/m3_9_ej3_mcu_imu_py/) y [`soluciones/m3_9_ej3_mcu_imu_cpp`](../../../ros2_ws/src/soluciones/m3_9_ej3_mcu_imu_cpp/).

```mermaid
flowchart LR
    subgraph REAL["Con hardware"]
        P[("Placa + IMU<br/>firmware rclc")] -->|"UDP 8888"| AG[micro_ros_agent]
        AG --> T1(["/mcu/imu"])
    end
    subgraph SIMU["Sin hardware (este ejercicio)"]
        M[mcu_imu] --> T2(["/mcu/imu"])
    end
    T1 --> C["consumidor<br/>(no nota la diferencia)"]
    T2 --> C
    class P hw
    class AG,M,C rosnode
    class T1,T2 topic
    classDef rosnode fill:#1565c0,stroke:#0d47a1,color:#ffffff
    classDef topic fill:#2e7d32,stroke:#1b5e20,color:#ffffff
    classDef hw fill:#6d4c41,stroke:#3e2723,color:#ffffff
```

El núcleo, en Python ([`mcu_imu.py`](../../../ros2_ws/src/soluciones/m3_9_ej3_mcu_imu_py/m3_9_ej3_mcu_imu_py/mcu_imu.py)):

```python
self.pub_ = self.create_publisher(Imu, '/mcu/imu', qos_profile_sensor_data)   # best effort
self.timer_ = self.create_timer(1.0 / self.rate_, self.publish_imu)
...
self.yaw_ = math.remainder(self.yaw_ + self.yaw_rate_ * dt, 2.0 * math.pi)
msg.orientation.z = math.sin(self.yaw_ / 2.0)    # cuaternión de un giro sobre Z
msg.orientation.w = math.cos(self.yaw_ / 2.0)
msg.angular_velocity.z = self.yaw_rate_
msg.linear_acceleration.z = GRAVITY              # +g: la reacción del suelo
```

En C++ ([`mcu_imu.cpp`](../../../ros2_ws/src/soluciones/m3_9_ej3_mcu_imu_cpp/src/mcu_imu.cpp)) es igual, con `rclcpp::SensorDataQoS()` y un timer con periodo `std::chrono::duration<double>(1.0 / rate_)`. El firmware real tendría la misma estructura —publicador *best effort*, timer y callback que rellena el mensaje—, escrita en C con la API rclc.

**Ejecutar e inspeccionar:**

```bash
ros2 run m3_9_ej3_mcu_imu_py mcu_imu          # o m3_9_ej3_mcu_imu_cpp
ros2 topic hz /mcu/imu
ros2 topic echo --once /mcu/imu --qos-reliability best_effort --field angular_velocity
ros2 topic info -v /mcu/imu
```

Salida real (Python y C++ idénticas):

```text
[INFO] [mcu_imu]: mcu_imu listo: /mcu/imu a 20 Hz (best effort), giro de 0.20 rad/s
[INFO] [mcu_imu]: 40 muestras publicadas, yaw = 0.40 rad
[INFO] [mcu_imu]: 80 muestras publicadas, yaw = 0.80 rad
[INFO] [mcu_imu]: 120 muestras publicadas, yaw = 1.20 rad
```

```text
average rate: 20.006
x: 0.0
y: 0.0
z: 0.2
---
Node name: mcu_imu
Node namespace: /
  Reliability: BEST_EFFORT
  Durability: VOLATILE
```

Para ver la orientación girar: `ros2 topic echo /mcu/imu --qos-reliability best_effort --field orientation`.

**Limpieza.** La imagen del agente ocupa unos 900 MB. Si no la vas a usar, bórrala con `docker rmi microros/micro-ros-agent:rolling`.

## Ejercicio 4

**Reto abierto: una flota de verdad.**

No hay una solución única. Un plan de trabajo:

1. **Reparto.** PC 1: Gazebo y el puente de `/clock` (`multi_robot.launch.py` dividido en dos: la parte común y la de cada robot). PC 2 y PC 3: el `GroupAction` de un robot cada uno. Todas las máquinas con el mismo `ROS_DOMAIN_ID`, el mismo RMW y la hora sincronizada (NTP o chrony): los `stamp` de los mensajes se comparan entre máquinas.
2. **Medir con DDS.** `ros2 topic hz` y `ros2 topic bw` de `/robotN/scan`, `/robotN/camera/image_raw` y `/robotN/odom` en una máquina distinta de la que publica. Compara con los valores en la misma máquina.
3. **Medir con Zenoh.** Repite con `RMW_IMPLEMENTATION=rmw_zenoh_cpp` y un router en el PC 1 (los demás routers o nodos se conectan a él según la configuración de [rmw_zenoh](https://github.com/ros2/rmw_zenoh)).
4. **Decidir qué no viaja.** Las imágenes de 640x480 en `rgb8` a 15 Hz son unos 13.8 MB/s por robot: con WiFi conviene no exportarlas, comprimirlas con image_transport (módulo 3.7) o procesarlas en el propio robot y enviar solo las detecciones.
5. **Documentar** con las herramientas del módulo 3.10 (bags y medidas de latencia) para que el experimento sea repetible.

## Para saber más

- [Referencias del módulo «3.9 Sistemas distribuidos y micro-ROS»](../3_9_distribuido_microros.md#8-para-saber-más)
- [About Domain ID](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Domain-ID.html)
- [Improved Dynamic Discovery: `ROS_AUTOMATIC_DISCOVERY_RANGE` y `ROS_STATIC_PEERS`](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Improved-Dynamic-Discovery.html)

[⬅ Volver al módulo 3.9](../3_9_distribuido_microros.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
