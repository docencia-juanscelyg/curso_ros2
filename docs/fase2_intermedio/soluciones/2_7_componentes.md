# Soluciones · 2.7 Componentes y comunicación intra-proceso

[⬅ Volver al módulo 2.7](../2_7_componentes.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución. Las salidas son las del equipo de referencia.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Componer en tiempo de ejecución.** No hace falta código nuevo: solo el paquete `m2_7_components_cpp` compilado.

Terminal 1, el contenedor vacío:

```bash
cd ros2_ws && source install/setup.bash
ros2 run rclcpp_components component_container
```

Terminal 2, los componentes:

```bash
cd ros2_ws && source install/setup.bash
ros2 component types | grep -A2 "^m2_7"
ros2 component load /ComponentManager m2_7_components_cpp m2_7_components_cpp::CameraSim -e use_intra_process_comms:=true
ros2 component load /ComponentManager m2_7_components_cpp m2_7_components_cpp::ImageProcessor -e use_intra_process_comms:=true
ros2 component list
ros2 component unload /ComponentManager 1
ros2 component list
```

Salida real de la terminal 2:

```text
m2_7_components_cpp
  m2_7_components_cpp::CameraSim
  m2_7_components_cpp::ImageProcessor
Loaded component 1 into '/ComponentManager' container node as '/camera_sim'
Loaded component 2 into '/ComponentManager' container node as '/image_processor'
/ComponentManager
  1  /camera_sim
  2  /image_processor
Unloaded component 1 from '/ComponentManager' container node
/ComponentManager
  2  /image_processor
```

Salida real de la terminal 1 (resumida). El contenedor carga cada biblioteca con `class_loader` y crea la clase; desde la imagen #60, la dirección de publicación y la de recepción coinciden:

```text
[INFO] [ComponentManager]: Load Library: .../install/m2_7_components_cpp/lib/libcamera_sim_component.so
[INFO] [ComponentManager]: Found class: rclcpp_components::NodeFactoryTemplate<m2_7_components_cpp::CameraSim>
[INFO] [ComponentManager]: Instantiate class: rclcpp_components::NodeFactoryTemplate<m2_7_components_cpp::CameraSim>
[INFO] [camera_sim]: camera_sim: 640x480 a 30.0 Hz en /image_raw (intra-proceso: sí)
[INFO] [camera_sim]: Imagen #30 publicada desde la dirección 0x621ed9e16260
[INFO] [ComponentManager]: Load Library: .../install/m2_7_components_cpp/lib/libimage_processor_component.so
[INFO] [image_processor]: image_processor escuchando /image_raw (intra-proceso: sí)
[INFO] [camera_sim]: Imagen #60 publicada desde la dirección 0x621ed9d6f020
[INFO] [image_processor]: Imagen #30 en 0x621ed9d6f020 | brillo 61.0 | latencia media 0.185 ms, máx 0.914 ms
[INFO] [camera_sim]: Imagen #90 publicada desde la dirección 0x621ed9d6f020
[INFO] [image_processor]: Imagen #60 en 0x621ed9d6f020 | brillo 91.0 | latencia media 0.173 ms, máx 0.262 ms
```

Observaciones:

- Los contadores no coinciden (`#60` de la cámara frente a `#30` del procesador) porque el procesador se cargó un segundo después: cuenta solo lo que ha recibido.
- La dirección `0x621ed9d6f020` se repite en cada informe. Con intra-proceso y un único suscriptor, el procesador libera la imagen al terminar su callback, y la siguiente imagen de la cámara suele reutilizar ese mismo hueco de memoria.
- **Al descargar la cámara**, el procesador sigue vivo pero deja de imprimir: no le llegan imágenes. Nadie le avisa de que el publicador ha desaparecido; si eso importa, hay que vigilarlo (por ejemplo, con un *timeout* como el del filtro de seguridad del [módulo 2.8](../2_8_testing.md)).
- `-e use_intra_process_comms:=true` es una **opción** (`extra_arguments`), no un parámetro: con `-p` no tendría efecto.

## Ejercicio 2

**Latencias con imágenes de 1920×1080.** Tampoco hace falta código nuevo. Cada modo se deja 15 s; el primer informe se descarta. Comandos de cada modo:

```bash
# C++, dos procesos
ros2 run m2_7_components_cpp camera_sim --ros-args -p width:=1920 -p height:=1080
ros2 run m2_7_components_cpp image_processor

# C++, un contenedor (ipc=false o true)
ros2 run rclcpp_components component_container
ros2 component load /ComponentManager m2_7_components_cpp m2_7_components_cpp::ImageProcessor -e use_intra_process_comms:=true
ros2 component load /ComponentManager m2_7_components_cpp m2_7_components_cpp::CameraSim -p width:=1920 -p height:=1080 -e use_intra_process_comms:=true

# Python, dos procesos
ros2 run m2_7_components_py camera_sim --ros-args -p width:=1920 -p height:=1080
ros2 run m2_7_components_py image_processor

# Python, un proceso (el parámetro llega a los dos nodos; el procesador lo ignora)
ros2 run m2_7_components_py camera_pipeline --ros-args -p width:=1920 -p height:=1080
```

Medidas reales (dos tandas; media de las latencias medias y peor máximo; compilación por defecto de `colcon`; no se perdió ninguna imagen en ningún modo):

| Modo | 640×480: media | 640×480: peor | 1920×1080: media | 1920×1080: peor | Direcciones iguales (HD) |
|---|---|---|---|---|---|
| C++, dos procesos | 0.96–1.19 ms | 4.8–5.4 ms | 5.8–9.4 ms | 62–146 ms | 0/14 |
| C++, contenedor sin intra-proceso | 0.26–0.46 ms | 1.8–3.7 ms | 2.2–2.5 ms | 6.0–8.4 ms | 0/15 y 1/15 |
| C++, contenedor con intra-proceso | 0.08–0.13 ms | 0.26–0.41 ms | **0.37–0.40 ms** | **1.0–1.3 ms** | 15/15 |
| Python, dos procesos | 2.5–5.2 ms | 7.8–9.9 ms | 13.5–14.9 ms | 62–149 ms | 0/14 |
| Python, un proceso | 1.0–2.1 ms | 4.0–5.6 ms | 4.2–4.8 ms | 9.5–11.4 ms | 0/14 |

Conclusiones:

- **Lo que más empeora son los dos procesos**, sobre todo en el peor caso: de unos 5 ms a más de 60 ms. Cada imagen Full HD son 6.2 MB que DDS trocea en fragmentos, envía por la interfaz de red local y vuelve a juntar. Un fragmento que se retrasa retrasa la imagen entera. En este equipo, además, Cyclone DDS avisa al arrancar de que el búfer de recepción del sistema (`net.core.rmem_max`) está por debajo del recomendado, lo que favorece esas esperas.
- **Intra-proceso escala casi gratis**: de 0.1 a 0.4 ms con 6.75 veces más datos. Lo poco que sube no es transporte: la cámara pone el sello de tiempo **antes** de rellenar la imagen, así que la "latencia" incluye rellenar 6.2 MB.
- **Contenedor sin intra-proceso** queda en medio: no hay red, pero sí serialización y copias.
- **Python en un proceso** mejora mucho a Python en dos procesos, pero sigue copiando cada imagen. No hay forma de llegar a las cifras de intra-proceso desde rclpy.
- Una vez, sin intra-proceso, dos direcciones coincidieron (1/15): el asignador de memoria reutilizó un hueco por casualidad. Una dirección igual es un **indicio**; 15 de 15 es la prueba.

## Ejercicio 3

**Cadena de tres etapas sin copias.** Paquetes de la solución:

- C++: [`ros2_ws/src/soluciones/m2_7_ej3_image_flipper_cpp`](../../../ros2_ws/src/soluciones/m2_7_ej3_image_flipper_cpp/)
- Python: [`ros2_ws/src/soluciones/m2_7_ej3_image_flipper_py`](../../../ros2_ws/src/soluciones/m2_7_ej3_image_flipper_py/)

```text
m2_7_ej3_image_flipper_cpp/
├── package.xml                         ← rclcpp, rclcpp_components, sensor_msgs; exec m2_7_components_cpp
├── CMakeLists.txt                      ← componente image_flipper + gtest test_flip
├── include/m2_7_ej3_image_flipper_cpp/flip.hpp   ← volteo en el sitio (sin ROS)
├── src/image_flipper.cpp               ← el componente
├── launch/flip_chain.launch.py         ← cámara → volteo → procesado en un contenedor
└── test/test_flip.cpp

m2_7_ej3_image_flipper_py/
├── package.xml                         ← rclpy, sensor_msgs, m2_7_components_py, python3-numpy
├── setup.py                            ← entry_points: image_flipper, flip_pipeline
├── m2_7_ej3_image_flipper_py/
│   ├── image_flipper.py                ← nodo + función flip_vertical
│   └── flip_pipeline.py                ← los tres nodos en un proceso
└── test/test_flip.py                   ← test de flip_vertical + linters
```

**C++: modificar y reenviar el mismo objeto.** El volteador recibe la propiedad del mensaje, lo modifica en el sitio y la cede al publicar:

```cpp
void on_image(sensor_msgs::msg::Image::UniquePtr msg)
{
  flip_vertical(msg->data, msg->height, msg->step);   // intercambia filas, sin reservar memoria
  ...
  // ERROR TÍPICO: publicar *msg (por valor) o crear un mensaje nuevo y
  // copiar los datos. Funciona, pero rompe la cadena sin copias.
  publisher_->publish(std::move(msg));
}
```

`flip_vertical` está en una cabecera sin dependencias de ROS para poder probarla con un gtest rápido (`test/test_flip.cpp`: alto par, alto impar, doble volteo = identidad y mensaje mal formado). En el launch, el procesador del módulo se reutiliza tal cual, solo con un remapeo:

```python
ComposableNode(
    package='m2_7_components_cpp',
    plugin='m2_7_components_cpp::ImageProcessor',
    name='image_processor',
    remappings=[('image_raw', 'image_flipped')],
    extra_arguments=intra),
```

```bash
colcon build --symlink-install --packages-up-to m2_7_ej3_image_flipper_cpp
source install/setup.bash
ros2 launch m2_7_ej3_image_flipper_cpp flip_chain.launch.py
ros2 launch m2_7_ej3_image_flipper_cpp flip_chain.launch.py intra_process:=false
```

Salida real con intra-proceso: **la misma dirección en las tres etapas**.

```text
[component_container-1] [INFO] [camera_sim]: camera_sim: 640x480 a 30.0 Hz en /image_raw (intra-proceso: sí)
[component_container-1] [INFO] [image_flipper]: image_flipper: /image_raw -> /image_flipped (intra-proceso: sí)
[component_container-1] [INFO] [image_processor]: image_processor escuchando /image_flipped (intra-proceso: sí)
[component_container-1] [INFO] [camera_sim]: Imagen #60 publicada desde la dirección 0x799ad8004510
[component_container-1] [INFO] [image_flipper]: Imagen #60 volteada en 0x799ad8004510
[component_container-1] [INFO] [image_processor]: Imagen #60 en 0x799ad8004510 | brillo 59.0 | latencia media 2.843 ms, máx 6.695 ms
```

Y con `intra_process:=false`, tres direcciones distintas:

```text
[component_container-1] [INFO] [camera_sim]: Imagen #90 publicada desde la dirección 0x60b3a3df6420
[component_container-1] [INFO] [image_flipper]: Imagen #90 volteada en 0x60b3a3f2a520
[component_container-1] [INFO] [image_processor]: Imagen #90 en 0x60b3a400b5a0 | brillo 89.0 | latencia media 5.926 ms, máx 9.361 ms
```

**¿Por qué 2.8 ms si no hay copias?** Es el coste del propio volteo: `colcon build` compila sin optimizar y `std::swap_ranges` sobre 921 600 bytes es lento sin optimización. Compilando en modo *Release* la latencia de toda la cadena baja a lo mismo que sin volteo:

```bash
colcon build --packages-select m2_7_components_cpp m2_7_ej3_image_flipper_cpp \
  --cmake-args -DCMAKE_BUILD_TYPE=Release
```

```text
[component_container-1] [INFO] [image_processor]: Imagen #150 en 0x70121c005260 | brillo 149.0 | latencia media 0.123 ms, máx 0.297 ms
[component_container-1] [INFO] [image_processor]: Imagen #180 en 0x70121c005260 | brillo 179.0 | latencia media 0.162 ms, máx 0.436 ms
```

Lección: **mide el rendimiento siempre en Release**. Las medidas del módulo se hicieron con la compilación por defecto para que puedas reproducirlas sin cambiar nada, pero las cifras absolutas son peores de lo que serían en un robot.

**Python: tres nodos en un proceso y un remapeo dirigido.** rclpy no puede modificar y reenviar el mismo objeto (no hay intra-proceso), así que el volteador crea un mensaje nuevo:

```python
def flip_vertical(data: bytes, height: int, step: int) -> bytes:
    if len(data) < height * step:
        return bytes(data)
    rows = np.frombuffer(data, dtype=np.uint8, count=height * step).reshape(height, step)
    # rows[::-1] es una vista (no copia); tobytes() hace la única copia.
    return rows[::-1].tobytes()
```

Los nodos `CameraSim` e `ImageProcessor` del módulo no aceptan argumentos para remapear. En lugar de cambiarlos, `flip_pipeline` añade a la línea de órdenes un remapeo **con prefijo de nodo**, que solo afecta al nodo llamado `image_processor` ([argumentos de nodo](https://docs.ros.org/en/rolling/Developer-Tools/Launch/Node-arguments.html)):

```python
# ERROR TÍPICO: escribir '-r image_raw:=image_flipped' sin el prefijo del
# nodo; se aplicaría a TODOS los nodos del proceso y el volteador acabaría
# escuchando su propia salida.
PROCESSOR_REMAP = ['--ros-args', '-r', 'image_processor:image_raw:=image_flipped']

def main(args: list[str] | None = None) -> None:
    argv = list(sys.argv if args is None else args) + PROCESSOR_REMAP
    with rclpy.init(args=argv):
        nodes = [CameraSim(), ImageFlipper(), ImageProcessor()]
        executor = SingleThreadedExecutor()
        ...
```

```bash
colcon build --symlink-install --packages-up-to m2_7_ej3_image_flipper_py
source install/setup.bash
ros2 run m2_7_ej3_image_flipper_py flip_pipeline
```

Salida real:

```text
[INFO] [camera_sim]: camera_sim: 640x480 a 30.0 Hz en /image_raw (intra-proceso: no disponible en rclpy)
[INFO] [image_flipper]: image_flipper: /image_raw -> /image_flipped
[INFO] [image_processor]: image_processor escuchando /image_flipped (intra-proceso: no disponible en rclpy)
[INFO] [camera_sim]: Imagen #90 publicada desde la dirección 0x74564d31a740
[INFO] [image_flipper]: Imagen #90 volteada: entra en 0x745642758760, sale en 0x745642758ac0
[INFO] [image_processor]: Imagen #90 en 0x745642758760 | brillo 89.0 | latencia media 6.366 ms, máx 10.395 ms
```

Fíjate en que el procesador recibe en `0x...8760`, **la misma dirección por la que entró la imagen al volteador**. No es cero-copia: el volteador ya terminó, su mensaje de entrada se liberó y CPython reutilizó ese hueco para el siguiente objeto. Es el mismo engaño que se explica en el módulo: en Python, que coincidan las direcciones no demuestra nada.

**Ideas para seguir** (abiertas):

- Con dos suscriptores a `image_raw` (por ejemplo, el volteador y otro procesador), rclcpp tiene que copiar al menos una vez: uno recibe el original y el otro una copia. Compruébalo con las direcciones.
- `component_container_mt` permite que el volteo y el procesado de imágenes consecutivas se solapen. Con un volteo lento (sin optimizar), ¿mejora la latencia máxima?

## Para saber más

- [Referencias del módulo «2.7 Componentes y comunicación intra-proceso»](../2_7_componentes.md#8-para-saber-más)
- [Composición (conceptos)](https://docs.ros.org/en/rolling/ROS-Framework/nodes/About-Composition.html)
- [Escribir un nodo componible](https://docs.ros.org/en/rolling/ROS-Framework/nodes/Working-with-nodes/Writing-a-Composable-Node.html)

[⬅ Volver al módulo 2.7](../2_7_componentes.md) | [🏠 Índice](../../../README.md) | [📂 Fase 2](../README.md)
