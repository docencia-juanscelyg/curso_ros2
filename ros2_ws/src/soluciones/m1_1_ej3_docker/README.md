# Solución del reto 1.1: el entorno del curso en Docker

Imagen con ROS 2 Rolling (Ubuntu 26.04) y el workspace del curso compilado.
Las dependencias se instalan solo con rosdep: no se usa pip, conda ni pixi.

```bash
cd curso_ros2/ros2_ws
# Construir (contexto = src/: no se envían build/ ni install/)
docker build -f src/soluciones/m1_1_ej3_docker/Dockerfile -t curso_ros2:rolling src
# Compilar solo una parte del workspace
docker build -f src/soluciones/m1_1_ej3_docker/Dockerfile \
  --build-arg COLCON_ARGS="--packages-up-to m1_2_nodes_cpp" -t curso_ros2:rolling src
# Ejecutar un nodo del curso
docker run --rm -it curso_ros2:rolling ros2 run m1_2_nodes_cpp graph_explorer
# Shell interactiva con el entorno ya activado
docker run --rm -it curso_ros2:rolling
```

El archivo `COLCON_IGNORE` hace que colcon no trate esta carpeta como un paquete.

Explicación completa: [docs/fase1_basico/soluciones/1_1_entorno_workspace.md](../../../../docs/fase1_basico/soluciones/1_1_entorno_workspace.md#ejercicio-3).
