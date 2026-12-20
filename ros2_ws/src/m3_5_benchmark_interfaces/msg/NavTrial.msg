# Resultado de un intento de navegación (un objetivo de la ruta) del benchmark
# del módulo 3.5. Lo publica nav_benchmark (Python o C++) en /benchmark/trials al
# terminar cada objetivo, y se graba en un bag junto con /cmd_vel y /odom.
# Todas las magnitudes en unidades SI (REP 103); los tiempos, en el reloj del
# nodo (con use_sim_time, el de Gazebo).

std_msgs/Header header       # cuándo terminó el intento; frame_id = frame de los objetivos (map)
string stack                 # etiqueta del experimento: "nav2", "easynav"...
string language              # implementación del cliente: "py" o "cpp"
uint32 run                   # repetición de la ruta (0..runs-1)
uint32 goal_index            # índice del objetivo dentro de la ruta
float64 goal_x               # objetivo [m]
float64 goal_y
float64 goal_yaw             # [rad]

bool success                 # true si la acción terminó en SUCCEEDED
string status                # SUCCEEDED, ABORTED, CANCELED, REJECTED o TIMEOUT
float64 duration             # [s] desde que el servidor acepta el objetivo hasta el resultado
float64 reaction_latency     # [s] desde la aceptación hasta la primera orden de velocidad no nula (-1 si no hubo)
float64 path_length          # [m] distancia recorrida según /odom
float64 final_error          # [m] distancia entre el objetivo y la pose final en map (TF map -> base_footprint; -1 si no hay TF)
float64 final_yaw_error      # [rad] error de orientación final (valor absoluto; -1 si no hay TF)

# Suavidad y regularidad de las órdenes de velocidad (/cmd_vel) durante el intento.
float64 mean_abs_linear_acc  # [m/s²] media de |Δv/Δt| entre órdenes consecutivas
float64 mean_abs_angular_acc # [rad/s²] media de |Δω/Δt|
float64 cmd_period_mean      # [s] periodo medio entre órdenes
float64 cmd_period_max       # [s] periodo máximo (un hueco largo = el robot va «a ciegas»)
uint32 cmd_count             # número de órdenes recibidas
