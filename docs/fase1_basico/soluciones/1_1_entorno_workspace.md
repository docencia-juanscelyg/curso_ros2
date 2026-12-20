# Soluciones · 1.1 Entorno y workspace

[⬅ Volver al módulo 1.1](../1_1_entorno_workspace.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)

> Intenta resolver cada ejercicio antes de leer su solución.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**talker y listener desde la terminal.**

```bash
# Terminal 1
source /opt/ros/rolling/setup.bash
ros2 run demo_nodes_cpp talker
# Terminal 2
source /opt/ros/rolling/setup.bash
ros2 run demo_nodes_py listener
```

Para saber en qué capa está cada paquete:

```bash
ros2 pkg prefix demo_nodes_cpp
ros2 pkg prefix demo_nodes_py
```

```text
/opt/ros/rolling
/opt/ros/rolling
```

Los dos están en el **underlay**: vienen con `ros-rolling-desktop` y no los has compilado tú. Sus ejecutables (salida real, recortada):

```bash
ros2 pkg executables demo_nodes_py
```

```text
demo_nodes_py add_two_ints_client
demo_nodes_py add_two_ints_client_async
demo_nodes_py add_two_ints_server
demo_nodes_py async_param_client
demo_nodes_py introspection
demo_nodes_py listener
demo_nodes_py listener_qos
demo_nodes_py listener_serialized
demo_nodes_py matched_event_detect
demo_nodes_py set_parameters_callback
demo_nodes_py talker
demo_nodes_py talker_qos
demo_nodes_py use_logger_service
```

`demo_nodes_cpp` tiene bastantes más (`talker`, `listener`, `add_two_ints_server`, `parameter_blackboard`, `one_off_timer`…). Muchos de ellos aparecerán en próximos módulos.

## Ejercicio 2

**Tu primer paquete Python y C++.** Solución completa en [`soluciones/m1_1_ej2_my_first_py`](../../../ros2_ws/src/soluciones/m1_1_ej2_my_first_py/) y [`soluciones/m1_1_ej2_my_first_cpp`](../../../ros2_ws/src/soluciones/m1_1_ej2_my_first_cpp/).

1. Crear los paquetes (desde `ros2_ws/src`):

   ```bash
   ros2 pkg create --build-type ament_python --license Apache-2.0 \
     --dependencies rclpy --node-name my_first_node m1_1_ej2_my_first_py
   ros2 pkg create --build-type ament_cmake --license Apache-2.0 \
     --dependencies rclcpp --node-name my_first_node m1_1_ej2_my_first_cpp
   ```

2. La plantilla genera un `main()` que solo hace `print(...)` (Python) o `printf(...)` (C++), **sin ROS**. Hay que convertirlo en un nodo. Python ([`my_first_node.py`](../../../ros2_ws/src/soluciones/m1_1_ej2_my_first_py/m1_1_ej2_my_first_py/my_first_node.py)):

   ```python
   def main(args: list[str] | None = None) -> None:
       try:
           with rclpy.init(args=args):
               node = Node('my_first_node')
               try:
                   node.get_logger().info('¡Hola desde mi primer paquete Python!')
               finally:
                   node.destroy_node()
       except (KeyboardInterrupt, ExternalShutdownException):
           pass
   ```

   C++ ([`my_first_node.cpp`](../../../ros2_ws/src/soluciones/m1_1_ej2_my_first_cpp/src/my_first_node.cpp)):

   ```cpp
   int main(int argc, char ** argv)
   {
     rclcpp::init(argc, argv);
     auto node = std::make_shared<rclcpp::Node>("my_first_node");
     RCLCPP_INFO(node->get_logger(), "¡Hola desde mi primer paquete C++!");
     rclcpp::shutdown();
     return 0;
   }
   ```

   Si creaste el paquete C++ sin `--dependencies rclcpp`, añade a mano `find_package(rclcpp REQUIRED)`, `target_link_libraries(my_first_node ${rclcpp_TARGETS})` en `CMakeLists.txt` y `<depend>rclcpp</depend>` en `package.xml`.

3. Compilar solo esos dos paquetes y ejecutarlos:

   ```bash
   cd curso_ros2/ros2_ws
   colcon build --symlink-install --packages-select m1_1_ej2_my_first_py m1_1_ej2_my_first_cpp
   source install/setup.bash
   ros2 run m1_1_ej2_my_first_py my_first_node
   ros2 run m1_1_ej2_my_first_cpp my_first_node
   ```

   Salida real:

   ```text
   [INFO] [1797710270.132573811] [my_first_node]: ¡Hola desde mi primer paquete Python!
   [INFO] [1797710270.420878660] [my_first_node]: ¡Hola desde mi primer paquete C++!
   ```

## Ejercicio 3

**El entorno en un Dockerfile (una solución posible).** Archivos en [`soluciones/m1_1_ej3_docker`](../../../ros2_ws/src/soluciones/m1_1_ej3_docker/):

- [`Dockerfile`](../../../ros2_ws/src/soluciones/m1_1_ej3_docker/Dockerfile): la imagen.
- `COLCON_IGNORE`: archivo vacío para que colcon no trate la carpeta como un paquete.
- [`README.md`](../../../ros2_ws/src/soluciones/m1_1_ej3_docker/README.md): instrucciones.

Las piezas clave del Dockerfile:

```dockerfile
FROM ros:rolling                       # imagen oficial: ROS 2 Rolling + rosdep + colcon
ARG DEBIAN_FRONTEND=noninteractive
ARG COLCON_ARGS=""
SHELL ["/bin/bash", "-c"]
WORKDIR /curso/ros2_ws

COPY . ./src                           # contexto = ros2_ws/src (sin build/ ni install/)

RUN apt-get update \
    && rosdep update --rosdistro "$ROS_DISTRO" \
    && rosdep install --from-paths src --ignore-src -r -y \
    && rm -rf /var/lib/apt/lists/*     # todo en UNA capa

RUN source /opt/ros/$ROS_DISTRO/setup.bash \
    && colcon build $COLCON_ARGS \
    && rm -rf build log

# Entrypoint que activa underlay + overlay y ejecuta el comando recibido
ENTRYPOINT ["/curso_entrypoint.sh"]
CMD ["bash"]
```

Construir y probar:

```bash
cd curso_ros2/ros2_ws
docker build -f src/soluciones/m1_1_ej3_docker/Dockerfile -t curso_ros2:rolling src
docker run --rm -it curso_ros2:rolling ros2 run m1_2_nodes_cpp graph_explorer
```

Decisiones de diseño:

- **Contexto `ros2_ws/src`**: Docker solo recibe el código fuente, no los `build/` ni `install/` de tu equipo, que son grandes y no sirven dentro del contenedor.
- **`apt-get update` y `rosdep install` en la misma capa**: si van en capas distintas, Docker cachea la lista de paquetes antigua y las instalaciones futuras fallan.
- **Sin `--symlink-install`** dentro de la imagen: el código no va a cambiar.
- **Sin pip, conda ni pixi**: todas las dependencias salen de los `package.xml` a través de rosdep.

**Ideas para seguir mejorándolo** (reto abierto):

- **Caché de dependencias:** copia primero solo los `package.xml` y ejecuta rosdep, y después el código. Así cambiar una línea no repite la instalación de dependencias. Con BuildKit (`docker buildx`) se hace con `COPY --parents src/**/package.xml ...`. Con el constructor clásico de Docker, `--parents` no está disponible.
- **Multi-stage:** una etapa `build` con las herramientas de compilación y una etapa final solo con `install/` y las dependencias de ejecución (`rosdep install --dependency-types exec`).
- **Usuario no root** y montar `src/` como volumen para desarrollar dentro del contenedor (ver [ROS 2 con VS Code y Docker](https://docs.ros.org/en/rolling/Developer-Tools/Build/Setup-ROS-2-with-VSCode-and-Docker-Container.html)).
- Para ver ventanas gráficas (turtlesim, RViz) desde el contenedor hay que compartir el servidor gráfico del anfitrión.

**Comprobación real.** La solución se construyó en el equipo de referencia (Docker 29 con el constructor clásico) limitando la compilación a dos paquetes para acortar la prueba (`--build-arg COLCON_ARGS="--packages-up-to m1_2_nodes_cpp m1_2_nodes_py"`):

```text
Step 7/11 : RUN apt-get update     && rosdep update --rosdistro "$ROS_DISTRO" ...
#All required rosdeps installed successfully
Step 8/11 : RUN source /opt/ros/$ROS_DISTRO/setup.bash     && colcon build $COLCON_ARGS ...
Summary: 2 packages finished [2.44s]
...
Successfully built d3fc0a7e28f5
```

```bash
docker run --rm curso_ros2:rolling bash -c 'grep PRETTY /etc/os-release; ros2 run m1_2_nodes_cpp graph_explorer'
```

```text
PRETTY_NAME="Ubuntu 26.04.1 LTS"
[INFO] [1797710529.796532637] [graph_explorer]: Soy /graph_explorer (nombre: graph_explorer, namespace: /)
[INFO] [1797710531.796902681] [graph_explorer]: + aparece    /graph_explorer
[INFO] [1797710531.797033987] [graph_explorer]: Nodos en el grafo (1): ['/graph_explorer']
```

La imagen `ros:rolling` también usa Ubuntu 26.04, la misma plataforma que el curso. Durante el build, rosdep avisa de `Warning: running 'rosdep update' as root is not recommended`. Dentro de un contenedor de construcción es aceptable; en tu equipo, nunca ejecutes `rosdep update` con `sudo`.

## Para saber más

- [Referencias del módulo «1.1 Entorno y workspace»](../1_1_entorno_workspace.md#8-para-saber-más)
- [Crear un workspace](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Creating-A-Workspace/Creating-A-Workspace.html)
- [Usar colcon para compilar paquetes](https://docs.ros.org/en/rolling/ROS-Framework/client-libraries/Working-with-Client-Libraries/Colcon-Tutorial.html)

[⬅ Volver al módulo 1.1](../1_1_entorno_workspace.md) | [🏠 Índice](../../../README.md) | [📂 Fase 1](../README.md)
