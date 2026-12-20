# Dockerfile del entorno del curso (solución del reto del módulo 1.1).
#
# Construye una imagen con ROS 2 Rolling y el workspace del curso compilado.
# El contexto de construcción es la carpeta ros2_ws/src (solo código fuente:
# así no se envían a Docker los directorios build/ e install/):
#
#   cd curso_ros2/ros2_ws
#   docker build -f src/soluciones/m1_1_ej3_docker/Dockerfile -t curso_ros2:rolling src
#   docker run --rm -it curso_ros2:rolling ros2 run m1_2_nodes_cpp graph_explorer
#
# Reglas del curso que respeta: dependencias SOLO con rosdep (que usa apt por
# debajo), nada de pip, conda ni pixi.

# --- Imagen base ---------------------------------------------------------------
# Imagen oficial de ROS en Docker Hub (https://hub.docker.com/_/ros), etiqueta
# "rolling": trae ROS 2 Rolling (ros-base), rosdep y colcon ya configurados.
FROM ros:rolling

# Evita que apt haga preguntas interactivas durante el build.
ARG DEBIAN_FRONTEND=noninteractive
# Argumentos extra para colcon. Por defecto se compila todo el workspace; p. ej.
#   --build-arg COLCON_ARGS="--packages-up-to m1_2_nodes_cpp"
ARG COLCON_ARGS=""

# bash en lugar de sh, para poder usar `source` en los RUN.
SHELL ["/bin/bash", "-c"]

WORKDIR /curso/ros2_ws

# --- 1) Código fuente ------------------------------------------------------------
COPY . ./src

# --- 2) Dependencias con rosdep -------------------------------------------------
# Todo en una sola capa: update + install + limpieza de las listas de apt.
# ERROR TÍPICO: hacer `RUN apt-get update` en una capa y la instalación en otra.
# Docker cachea la primera y, semanas después, la segunda falla con paquetes que
# ya no existen en esa lista antigua.
RUN apt-get update \
    && rosdep update --rosdistro "$ROS_DISTRO" \
    && rosdep install --from-paths src --ignore-src -r -y \
    && rm -rf /var/lib/apt/lists/*

# --- 3) Compilación ---------------------------------------------------------------
# Dentro de una imagen no hace falta --symlink-install: el código no cambia.
RUN source /opt/ros/$ROS_DISTRO/setup.bash \
    && colcon build $COLCON_ARGS \
    && rm -rf build log

# --- 4) Entorno al arrancar ---------------------------------------------------------
# Cada contenedor nuevo activa underlay + overlay antes de ejecutar el comando.
RUN printf '#!/bin/bash\nset -e\nsource /opt/ros/%s/setup.bash\nsource /curso/ros2_ws/install/setup.bash\nexec "$@"\n' "$ROS_DISTRO" > /curso_entrypoint.sh \
    && chmod +x /curso_entrypoint.sh
ENTRYPOINT ["/curso_entrypoint.sh"]
CMD ["bash"]
