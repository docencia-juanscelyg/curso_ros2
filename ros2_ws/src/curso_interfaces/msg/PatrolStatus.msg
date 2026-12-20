# Estado de la tortuga patrullera (proyecto P1).

uint8 STATE_IDLE=0       # aún no ha empezado
uint8 STATE_MOVING=1     # yendo hacia un vértice
uint8 STATE_PAUSED=2     # pausada con el servicio ~/pause
uint8 STATE_FINISHED=3   # ha completado todas las vueltas pedidas

builtin_interfaces/Time stamp
uint8 state                   # una de las constantes STATE_*
uint32 current_waypoint       # índice del vértice objetivo (0..total_waypoints-1)
uint32 total_waypoints        # número de vértices del polígono
uint32 laps_completed         # vueltas completas
float32 distance_to_waypoint  # distancia restante al vértice objetivo [unidades de turtlesim]
