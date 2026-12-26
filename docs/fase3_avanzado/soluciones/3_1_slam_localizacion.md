# Soluciones · 3.1 SLAM y localización

[⬅ Volver al módulo 3.1](../3_1_slam_localizacion.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)

Todas las salidas son reales, de la simulación de `curso_world` en el equipo de referencia del curso (Ubuntu 26.04). Se obtuvieron en diciembre de 2026 con ROS 2 Rolling, antes de migrar el curso a Lyrical; con Lyrical (Nav2 1.5.4 y slam_toolbox 2.10.0 desde apt) se ha comprobado que los ejemplos funcionan igual, pero los números concretos pueden variar ligeramente. Para que los recorridos fueran repetibles, el robot se condujo con un pequeño script auxiliar que sigue waypoints usando la odometría. Con `teleop_twist_keyboard` el resultado es equivalente, aunque los números cambian de una vez a otra.

## Contenido

- [Ejercicio 1](#ejercicio-1)
- [Ejercicio 2](#ejercicio-2)
- [Ejercicio 3](#ejercicio-3)

## Ejercicio 1

**Mapear el mundo y guardar el mapa de tres formas.**

No hace falta código nuevo:

```bash
# Terminal 1: simulación + slam_toolbox + RViz
ros2 launch curso_navigation slam.launch.py
# Terminal 2: progreso del mapa cada 10 s
ros2 run m3_1_slam_py localization_monitor --ros-args -p use_sim_time:=true -p report_period:=10.0
# Terminal 3: conducir por las dos salas y volver al punto de partida
ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p stamped:=true
```

El mapa crece rápido al principio (el láser ve toda la primera sala desde el punto de partida) y más despacio al final, cuando solo quedan rincones. En el recorrido de referencia (unos 3 minutos):

```text
[INFO] [localization_monitor]: Mapa 199x159 celdas de 0.05 m (10.0 x 8.0 m): 5.0 % conocido (libre 4.9 %, ocupado 0.1 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 199x159 celdas de 0.05 m (10.0 x 8.0 m): 57.9 % conocido (libre 55.5 %, ocupado 2.4 %) | AMCL: esperando /amcl_pose
...
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 76.4 % conocido (libre 73.3 %, ocupado 3.0 %) | AMCL: esperando /amcl_pose
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 91.0 % conocido (libre 87.1 %, ocupado 3.9 %) | AMCL: esperando /amcl_pose
...
[INFO] [localization_monitor]: Mapa 200x160 celdas de 0.05 m (10.0 x 8.0 m): 96.5 % conocido (libre 91.8 %, ocupado 4.7 %) | AMCL: esperando /amcl_pose
```

Con el mapa por encima del 95 %, se guarda de las tres formas. Las rutas son **absolutas**: los servicios de `slam_toolbox` resuelven las relativas en el directorio de trabajo de `slam_toolbox`, no en el tuyo.

```bash
mkdir -p ~/mapas && cd ~/mapas

# 1) Grafo serializado (para seguir mapeando o localizarse con slam_toolbox)
ros2 service call /slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph \
  "{filename: '$HOME/mapas/curso_world_posegraph'}"

# 2) Imagen + yaml desde slam_toolbox
ros2 service call /slam_toolbox/save_map slam_toolbox/srv/SaveMap \
  "{name: {data: '$HOME/mapas/curso_world_slam'}}"

# 3) Imagen + yaml con la herramienta de Nav2 (necesita use_sim_time en simulación)
ros2 run nav2_map_server map_saver_cli -f $HOME/mapas/curso_world_cli --ros-args -p use_sim_time:=true
```

Salida real de los dos servicios (`result=0` significa éxito):

```text
requester: making request: slam_toolbox.srv.SerializePoseGraph_Request(filename='/…/curso_world_posegraph')

response:
slam_toolbox.srv.SerializePoseGraph_Response(result=0)

requester: making request: slam_toolbox.srv.SaveMap_Request(name=std_msgs.msg.String(data='/…/curso_world_slam'))

response:
slam_toolbox.srv.SaveMap_Response(result=0)
```

Y de `map_saver_cli`, que es un nodo gestionado que se configura, guarda y termina:

```text
[INFO] [map_saver]: Saving map from 'map' topic to '/…/curso_world_cli' file
[WARN] [map_saver]: Free threshold unspecified. Setting it to default value: 0.250000
[WARN] [map_saver]: Occupied threshold unspecified. Setting it to default value: 0.650000
[WARN] [map_io]: Image format unspecified. Setting it to: pgm
[INFO] [map_io]: Received a 200 X 160 map @ 0.05 m/pix
[INFO] [map_io]: Writing map occupancy data to /…/curso_world_cli.pgm
[INFO] [map_io]: Writing map metadata to /…/curso_world_cli.yaml
[INFO] [map_io]: Map saved
[INFO] [map_saver]: Map saved successfully
[INFO] [map_saver]: Destroying
[WARN] [rclcpp_lifecycle]: LifecycleNode is not shut down: Node still in state(1) in destructor
```

Los avisos de umbrales y formato son informativos (usa los valores por defecto). El último aviso es común a todos los nodos gestionados de Lyrical que se destruyen sin pasar por `shutdown`; no afecta al mapa.

**Comparación de archivos:**

| Archivo | Tamaño | Contenido |
|---|---|---|
| `curso_world_cli.pgm` / `curso_world_slam.pgm` | 32 015 B cada uno | Imagen 200 × 160 en escala de grises (los dos archivos son idénticos byte a byte) |
| `curso_world_cli.yaml` / `curso_world_slam.yaml` | 138 / 139 B | Metadatos (solo cambia el nombre de la imagen) |
| `curso_world_posegraph.posegraph` | 10,6 MB | Grafo de poses serializado (nodos, aristas, configuración del mapeador) |
| `curso_world_posegraph.data` | 1,2 MB | Escaneos asociados a cada nodo del grafo |

El grafo ocupa 300 veces más que la imagen porque guarda **todos los escaneos y restricciones**, no solo el resultado. Con él, `slam_toolbox` puede seguir ampliando el mapa otro día (servicio `deserialize_map`) o localizarse en modo *localization*; con la imagen solo se puede usar el mapa tal cual.

El `.yaml` guardado:

```yaml
image: curso_world_slam.pgm
mode: trinary
resolution: 0.0500
origin: [-1.967, -3.969, 0]
negate: 0
occupied_thresh: 0.65
free_thresh: 0.196
```

**¿Por qué el `origin` es distinto?** El que guardó `slam_toolbox` para el mapa del curso era `[-1.978, -3.970, 0]` (hoy `curso_world.yaml` tiene `[-4.95, -3.95, 0]`: desplazado 3 m y redondeado, ver abajo); el nuevo, `[-1.967, -3.969, 0]`. La diferencia en x es de unos 3 m, exactamente donde arranca el robot en Gazebo (-3, 0): `slam_toolbox` crea el frame `map` en la pose inicial del robot, así que el mundo de Gazebo y `map` quedan desplazados 3 m. Al mapa del curso se le restaron esos 3 m a mano para que `map` coincida con el mundo y una posición leída en Gazebo valga directamente como objetivo. La pequeña diferencia restante (1 cm) se debe a que el borde del mapa depende de hasta dónde llegó el láser en cada recorrido.

> **Origen alineado con la resolución:** tras restar los 3 m, el origen quedaba en `-4.978`, que no es múltiplo de la resolución (0.05), y la `StaticLayer` de Nav2 avisaba al arrancar (*Costmap origin coordinates are not perfectly aligned with the resolution*). Por eso el mapa del curso usa `[-4.95, -3.95, 0]`: el mapa se desplaza menos de 3 cm y el aviso desaparece. Si guardas tu propio mapa, haz lo mismo.

[⬅ Volver al ejercicio](../3_1_slam_localizacion.md#6-ejercicios)

## Ejercicio 2

**Localizarse con AMCL desde una pose inicial errónea.**

El robot aparece en Gazebo en (-3, 0) (`sim_x`, `sim_y` por defecto), pero a AMCL se le dice que está en (-2, 1):

```bash
# Terminal 1
ros2 launch curso_navigation localization.launch.py x:=-2.0 y:=1.0
# Terminal 2
ros2 run m3_1_slam_cpp localization_monitor --ros-args -p use_sim_time:=true -p report_period:=4.0
# Terminal 3: girar en el sitio para que AMCL procese escaneos desde todas las orientaciones
ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped '{twist: {angular: {z: 0.8}}}'
```

En el log de AMCL se ve la pose que recibe al arrancar:

```text
[amcl]: initialPoseReceived
[amcl]: Setting pose (0.000000): -2.000 1.000 0.000
```

Salida real del monitor (se ha quitado la parte del mapa, igual en todas las líneas):

```text
[INFO] [localization_monitor]: Vigilando /map y /amcl_pose (umbrales: σxy < 0.30 m, σyaw < 0.30 rad)
[INFO] [localization_monitor]: AMCL en (-2.00, 1.00): σx=0.000 m σy=0.000 m σyaw=0.000 rad -> sin estimar (covarianza nula)
[INFO] [localization_monitor]: AMCL en (-2.00, 1.00): σx=0.000 m σy=0.000 m σyaw=0.000 rad -> sin estimar (covarianza nula)
[INFO] [localization_monitor]: AMCL en (-1.97, 1.00): σx=0.145 m σy=0.030 m σyaw=0.164 rad -> LOCALIZADO
[INFO] [localization_monitor]: AMCL en (-2.06, 0.93): σx=0.251 m σy=0.254 m σyaw=0.365 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-2.17, 0.87): σx=0.425 m σy=0.313 m σyaw=0.425 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-2.80, 0.51): σx=0.364 m σy=0.338 m σyaw=0.307 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-2.94, 0.21): σx=0.233 m σy=0.277 m σyaw=0.181 rad -> LOCALIZADO
[INFO] [localization_monitor]: AMCL en (-2.94, 0.05): σx=0.154 m σy=0.179 m σyaw=0.152 rad -> LOCALIZADO
[INFO] [localization_monitor]: AMCL en (-2.95, 0.01): σx=0.094 m σy=0.197 m σyaw=0.134 rad -> LOCALIZADO
[INFO] [localization_monitor]: AMCL en (-2.93, -0.01): σx=0.162 m σy=0.128 m σyaw=0.145 rad -> LOCALIZADO
[INFO] [localization_monitor]: AMCL en (-2.94, -0.03): σx=0.111 m σy=0.212 m σyaw=0.152 rad -> LOCALIZADO
```

Cómo leerla:

1. **«sin estimar»**: AMCL aún no ha procesado ningún escaneo y su covarianza es casi nula.
2. **Falso «LOCALIZADO»** en (-1.97, 1.00) con σ = 0.145 m: las partículas están juntas, pero **en el sitio equivocado** (el robot está a 1,4 m). σ mide la dispersión de las partículas, no el error. Es la lección más importante del ejercicio.
3. Al girar, los escaneos no encajan con el mapa desde (-2, 1): los pesos de las partículas bajan, AMCL las dispersa (σ hasta 0.425) y las que caen cerca de la pose real ganan peso.
4. **Convergencia** a (-2.94, 0.05)…(-2.94, -0.03), a unos 7 cm de la pose real, con σ entre 0.09 y 0.21.

Aquí AMCL ha convergido solo porque el error inicial (1,4 m) era menor que la dispersión de partículas que puede recuperar. Con errores mayores, o en zonas simétricas, puede quedarse en la pose falsa. La solución robusta es **dar la pose correcta**. Con el propio monitor:

```bash
ros2 run m3_1_slam_py localization_monitor --ros-args -p use_sim_time:=true -p report_period:=4.0 \
  -p publish_initial_pose:=true -p initial_x:=-3.0 -p initial_y:=0.0 -p initial_yaw:=0.0
```

```text
[INFO] [localization_monitor]: Vigilando /map y /amcl_pose (umbrales: σxy < 0.30 m, σyaw < 0.30 rad)
[INFO] [localization_monitor]: AMCL en (-2.00, 1.00): σx=0.000 m σy=0.000 m σyaw=0.000 rad -> sin estimar (covarianza nula)
[INFO] [localization_monitor]: Pose inicial publicada en /initialpose: (-3.00, 0.00, 0.00 rad)
[INFO] [localization_monitor]: AMCL en (-3.03, 0.01): σx=0.397 m σy=0.467 m σyaw=0.229 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-3.03, 0.01): σx=0.397 m σy=0.467 m σyaw=0.229 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-3.03, 0.01): σx=0.397 m σy=0.467 m σyaw=0.229 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-2.97, 0.05): σx=0.214 m σy=0.325 m σyaw=0.199 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-2.97, 0.01): σx=0.141 m σy=0.305 m σyaw=0.162 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-2.96, -0.00): σx=0.123 m σy=0.158 m σyaw=0.127 rad -> LOCALIZADO
```

En el log de AMCL:

```text
[amcl]: initialPoseReceived
[amcl]: Setting pose (16.952000): -3.000 0.000 0.000
```

Tras la nueva pose, σ es grande (0.4-0.47 m) porque el monitor la publica con la incertidumbre por defecto de RViz (σ = 0.5 m): AMCL reparte las partículas alrededor de (-3, 0). Las tres líneas iguales corresponden al robot quieto (AMCL no actualiza); al girar, las partículas se concentran y el robot queda localizado.

[⬅ Volver al ejercicio](../3_1_slam_localizacion.md#6-ejercicios)

## Ejercicio 3

**Reto: el robot secuestrado (localización global).**

Una forma de abordarlo, con medidas reales. Con el robot localizado en (-3, 0):

```bash
# Terminal 1
ros2 launch curso_navigation localization.launch.py
# Terminal 2
ros2 run m3_1_slam_cpp localization_monitor --ros-args -p use_sim_time:=true -p report_period:=4.0
# Terminal 3: repartir las partículas por todo el mapa
ros2 service call /reinitialize_global_localization std_srvs/srv/Empty
# Y conducir el robot (teleop o un script de waypoints)
```

AMCL lo confirma con `Initializing with uniform distribution`. Salida real del monitor desde la reinicialización. El robot empezó a moverse unos 2 s después, hacia (-1, 0) y luego hacia (-1, -2.65):

```text
[INFO] [localization_monitor]: AMCL en (1.20, 1.65): σx=2.688 m σy=2.127 m σyaw=2.196 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-2.14, -0.16): σx=2.394 m σy=1.766 m σyaw=1.859 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-0.89, -0.22): σx=1.747 m σy=1.481 m σyaw=1.550 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-0.97, -0.72): σx=0.260 m σy=0.473 m σyaw=0.381 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-0.99, -2.07): σx=0.209 m σy=0.301 m σyaw=0.256 rad -> NO localizado
[INFO] [localization_monitor]: AMCL en (-1.01, -2.62): σx=0.141 m σy=0.173 m σyaw=0.160 rad -> LOCALIZADO
[INFO] [localization_monitor]: AMCL en (-2.29, -2.77): σx=0.242 m σy=0.191 m σyaw=0.266 rad -> LOCALIZADO
[INFO] [localization_monitor]: AMCL en (-3.36, -2.87): σx=0.257 m σy=0.241 m σyaw=0.273 rad -> LOCALIZADO
...
[INFO] [localization_monitor]: AMCL en (3.65, 3.21): σx=0.232 m σy=0.209 m σyaw=0.298 rad -> LOCALIZADO
```

- Justo después de la reinicialización, σ ≈ 2-2.7 m: las partículas cubren todo el mapa, y la «pose» (1.20, 1.65) es solo la media de partículas repartidas por todas partes.
- Tras unos **11 s de movimiento (≈ 2,5 m)**, la estimación ya está en el pasillo correcto, (-0.97, -0.72), aunque con σy = 0.47 (el pasillo es largo y estrecho: a lo largo de él hay ambigüedad).
- A los **≈ 19 s (≈ 4,5 m)**, el robot está localizado: (-1.01, -2.62), con la pose real en (-1.00, -2.65).
- Desde ahí mantiene la localización durante todo el recorrido por las dos salas.

**¿Qué influye?** (Propuestas para explorar; estas variaciones no se han medido en el curso.)

- Más partículas (`max_particles`) cubren mejor el mapa tras la reinicialización: más probabilidad de que alguna caiga cerca de la pose real, a cambio de más CPU.
- `alpha` más bajos dan una nube más concentrada al moverse: converge antes si la odometría es buena, pero se recupera peor de un error.
- `recovery_alpha_fast` y `recovery_alpha_slow` (0.0 en `amcl.yaml`, desactivados) hacen que AMCL **inyecte partículas aleatorias** cuando la verosimilitud media de las medidas cae de golpe. Es el mecanismo de AMCL para recuperarse **solo** de un secuestro. La documentación de Nav2 sugiere valores como 0.1 y 0.001.

**Detectar que el robot se ha perdido.** Ideas, de menos a más robusta:

1. Vigilar σ (lo que hace `localization_monitor` con `/localized`). Es necesario pero no suficiente: el ejercicio 2 mostró una σ pequeña en una pose falsa.
2. Comparar el escaneo con el mapa: proyectar los puntos del láser con la pose de AMCL y contar cuántos caen sobre celdas ocupadas (o a menos de X cm de una). Si el porcentaje baja de un umbral durante varios ciclos, el robot está perdido aunque σ sea pequeña.
3. Combinar las dos y, al detectar la pérdida, parar la navegación, llamar a `/reinitialize_global_localization` y girar en el sitio. Un BT de Nav2 puede hacerlo con un nodo de condición propio ([módulo 3.2](../3_2_nav2.md)).

[⬅ Volver al ejercicio](../3_1_slam_localizacion.md#6-ejercicios)

## Para saber más

- [Referencias del módulo «3.1 SLAM y localización»](../3_1_slam_localizacion.md#8-para-saber-más)
- [Nav2: navegar mientras se cartografía (SLAM)](https://docs.nav2.org/lyrical/tutorials/general_tutorials/navigation2_with_slam/navigation2_with_slam/)
- [slam_toolbox (código, parámetros y servicios)](https://github.com/SteveMacenski/slam_toolbox)

[⬅ Volver al módulo 3.1](../3_1_slam_localizacion.md) | [🏠 Índice](../../../README.md) | [📂 Fase 3](../README.md)
