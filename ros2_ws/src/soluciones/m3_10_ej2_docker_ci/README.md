# Solución del ejercicio 2 del módulo 3.10: contenedor + CI

Explicación completa en
[docs/fase3_avanzado/soluciones/3_10_rendimiento_reproducibilidad.md](../../../../docs/fase3_avanzado/soluciones/3_10_rendimiento_reproducibilidad.md#ejercicio-2).

- `Dockerfile`: imagen del experimento de latencia, con la base fijada por digest,
  dependencias solo con rosdep y el experimento como comando por defecto.
- `ci.yml`: workflow de GitHub Actions (cópialo como `.github/workflows/ci.yml`
  en la raíz de tu repositorio).
- `COLCON_IGNORE`: colcon no trata esta carpeta como un paquete.

```bash
cd curso_ros2/ros2_ws
docker build -f src/soluciones/m3_10_ej2_docker_ci/Dockerfile -t curso-latency:rolling src
mkdir -p results
docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/results:/results" curso-latency:rolling
```
