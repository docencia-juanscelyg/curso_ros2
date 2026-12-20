# curso_world_drive v1.0

Ficha del dataset (plantilla del ejercicio 3 del módulo 3.10). Rellena cada
apartado antes de publicarlo: un bag sin esta información es casi inservible
para otra persona.

## Qué contiene

- **Robot:** curso_robot (diferencial, lidar 2D 360°, IMU), simulado en Gazebo.
- **Escenario:** mundo `curso_world` (paquete `curso_robot_gazebo`).
- **Trayectoria:** círculo a 0,2 m/s y 0,25 rad/s.
- **Duración:** ~28,6 s de datos (más el mensaje de `/tf_static` inicial).
- **Topics:** `/clock`, `/scan`, `/odom`, `/imu`, `/joint_states`, `/tf`, `/tf_static`.
- **Tiempo:** las cabeceras van en tiempo simulado. Reproduce con
  `ros2 bag play curso_world_drive_v1` (SIN `--clock`: el bag ya trae `/clock`)
  y usa `use_sim_time:=true` en los nodos que lo consuman.

## Cómo se obtuvo (reproducibilidad)

- ROS 2 Rolling, Ubuntu 26.04, Gazebo (vendor packages de Rolling).
- Versión exacta del código: salida de `vcs export --exact src` (adjúntala).
- Órdenes: `ros2 launch curso_robot_gazebo sim.launch.py gui:=false`,
  `ros2 bag record --topics ... -s mcap -o dataset_raw` y
  `make_dataset.sh dataset_raw 5 curso_world_drive_v1`.

## Formato e integridad

- MCAP con compresión zstd por bloques (`storage_preset_profile: zstd_small`).
- `SHA256SUMS`: comprueba con `sha256sum -c SHA256SUMS`.

## Licencia y cita

- Licencia: CC-BY-4.0 (también en `custom_data` de `metadata.yaml`).
- Cómo citarlo: autoría, año, título, versión y URL o DOI (p. ej., de Zenodo).
