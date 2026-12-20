# Estado de la batería (solución del ejercicio 1 del módulo 1.4).

uint8 HEALTH_GOOD=0
uint8 HEALTH_LOW=1          # por debajo del 20 %
uint8 HEALTH_CRITICAL=2     # por debajo del 5 %

std_msgs/Header header
float32 voltage             # tensión [V]
float32 percentage          # carga restante (0-100)
bool is_charging            # true si está conectada al cargador
uint8 health                # una de las constantes HEALTH_*
