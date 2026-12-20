# Dockerfile del experimento de latencia (solución del ejercicio 2 del módulo 3.10).
#
# Objetivo: que cualquiera (otra persona, el CI, tú dentro de un año) obtenga el
# MISMO entorno y pueda repetir el experimento con una sola orden. Para eso:
#   1. La imagen base va fijada por su digest (sha256), no solo por la etiqueta:
#      "ros:rolling" cambia cada pocas semanas; un digest no cambia nunca.
#   2. Solo se copia el código que hace falta (los paquetes del experimento).
#   3. Las dependencias se instalan con rosdep (apt por debajo): nada de pip,
#      conda ni pixi.
#   4. El experimento es el comando por defecto y deja sus resultados en /results,
#      que se monta desde fuera para conservarlos.
#
# Construcción (el contexto es ros2_ws/src: así no se envían build/ ni install/):
#   cd curso_ros2/ros2_ws
#   docker build -f src/soluciones/m3_10_ej2_docker_ci/Dockerfile -t curso-latency:rolling src
# Ejecución (los resultados quedan en ./results del anfitrión):
#   mkdir -p results
#   docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
#     -v "$PWD/results:/results" curso-latency:rolling
#   docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
#     -v "$PWD/results:/results" curso-latency:rolling \
#     ros2 launch m3_10_performance_cpp latency.launch.py payload_bytes:=1048576 csv_path:=/results/rtt_1m.csv
# --network none: el experimento no sale del contenedor (nadie de fuera lo perturba).
# --user + HOME=/tmp: los resultados son de tu usuario y ROS puede escribir sus logs.
# ERROR TÍPICO: ejecutar como root (por defecto) y encontrarse ./results/rtt.csv
# propiedad de root, que luego no se puede borrar ni editar sin sudo.

# --- Imagen base fijada ----------------------------------------------------------
# Digest de ros:rolling obtenido con:
#   docker image inspect ros:rolling --format '{{index .RepoDigests 0}}'
# Para actualizar el entorno A PROPÓSITO, cambia el digest y documenta el cambio.
# ERROR TÍPICO: usar FROM ros:rolling a secas y no saber por qué el experimento
# da otros números tres meses después (otra versión de rclcpp, de Cyclone...).
ARG BASE_IMAGE=ros@sha256:302c8389cf66783fd1d00e66ee0a32b69d45a04efcfe25663c6b5f2845b3a7d4
FROM ${BASE_IMAGE}

ARG DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-c"]
WORKDIR /curso/ros2_ws

# --- 1) Solo el código del experimento ------------------------------------------
COPY m3_10_performance_cpp ./src/m3_10_performance_cpp

# --- 2) Dependencias con rosdep (una sola capa) ----------------------------------
RUN apt-get update \
    && rosdep update --rosdistro "$ROS_DISTRO" \
    && rosdep install --from-paths src --ignore-src -r -y \
    && rm -rf /var/lib/apt/lists/*

# --- 3) Compilación en Release ----------------------------------------------------
RUN source /opt/ros/$ROS_DISTRO/setup.bash \
    && colcon build --cmake-args -DCMAKE_BUILD_TYPE=Release \
    && rm -rf build log

# --- 4) Entorno y experimento por defecto ------------------------------------------
# El entrypoint activa underlay + overlay antes de cualquier comando.
RUN printf '#!/bin/bash\nset -e\nsource /opt/ros/%s/setup.bash\nsource /curso/ros2_ws/install/setup.bash\nexec "$@"\n' "$ROS_DISTRO" > /curso_entrypoint.sh \
    && chmod +x /curso_entrypoint.sh
VOLUME /results
ENTRYPOINT ["/curso_entrypoint.sh"]
CMD ["ros2", "launch", "m3_10_performance_cpp", "latency.launch.py", "csv_path:=/results/rtt.csv"]
