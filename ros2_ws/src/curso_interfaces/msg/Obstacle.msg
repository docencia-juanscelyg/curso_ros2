# Obstáculo detectado por un sensor de distancia (ejemplo del módulo 1.4).
# Un .msg es una lista de campos "tipo nombre". Los tipos pueden ser primitivos
# (float32, string, uint8...) u otros mensajes (std_msgs/Header).

# Constantes: "tipo NOMBRE=valor". No ocupan sitio en el mensaje; sirven para
# no repetir números mágicos en el código (Obstacle.LEVEL_DANGER).
uint8 LEVEL_INFO=0
uint8 LEVEL_WARNING=1
uint8 LEVEL_DANGER=2

std_msgs/Header header   # instante de la medida y frame del sensor
string sensor_id         # identificador del sensor que lo detectó
float32 distance         # distancia al obstáculo [m]
float32 angle            # ángulo [rad]: 0 = de frente, positivo hacia la izquierda (REP 103)
uint8 level              # gravedad: una de las constantes LEVEL_*
