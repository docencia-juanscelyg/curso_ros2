#!/bin/bash
# Regenera las capturas de pantalla del curso a partir de ejemplos reales.
#
# Uso:  tools/capturas/run_caps.sh <escenario> [<escenario> ...]
#       tools/capturas/run_caps.sh --list
# Requisitos: sesión gráfica con X11 o Xwayland (DISPLAY), workspace compilado
# (ros2_ws/install) e ImageMagick (`import`, `convert`).
# Cada escenario arranca los nodos, prepara la herramienta (rqt, RViz, turtlesim),
# captura la ventana, para todo y deja el PNG en <salida>/<escenario>.png
# (por defecto, $CAPTURAS_TMP/out). Revisa las imágenes y cópialas a docs/*/assets/.
# Usa ROS_DOMAIN_ID=46 (o $CAPTURAS_DOMAIN_ID) para no interferir con otros nodos.
# Los escenarios de VS Code (0_vscode_*, 1_1_install_tree) necesitan VS Code
# instalado (/usr/share/code) y red para descargar del Marketplace las extensiones
# de Python y C/C++. Arrancan una instancia aparte (--user-data-dir y
# --extensions-dir dentro de $CAPTURAS_TMP), que maneja la extensión
# tools/capturas/vscode_driver: la configuración de VS Code del usuario no se toca.
# 0_vscode_debug_cpp recompila m0_0_hello_cpp en Debug y lo deja como estaba.
source "$(dirname "${BASH_SOURCE[0]}")/caplib.sh"
O=${CAPTURAS_OUT:-$CAPS/out}; mkdir -p $O
trap stop_all EXIT

turtle_shot() { sleep ${2:-0}; shot $(wid_by_name TurtleSim ${3:-1}) $O/$1.png; }
cmd_vel() { timeout ${3:-3} ros2 topic pub -r 10 $1 geometry_msgs/msg/Twist "$2" > /dev/null 2>&1; }

c_0_talker_listener() {
  bg talker ros2 run demo_nodes_cpp talker
  bg listener ros2 run demo_nodes_py listener
  local idf=$CAPS/logs/term.id; rm -f $idf
  bg term python3 $TOOLS/term_view.py $idf 5.5 \
    "ros2 run demo_nodes_cpp talker" $CAPS/logs/talker.log \
    "ros2 run demo_nodes_py listener" $CAPS/logs/listener.log
  for _ in $(seq 40); do [ -s $idf ] && break; sleep 0.5; done
  shot $(cat $idf) $O/0_talker_listener.png
}
c_0_rqt_graph_hello() {
  bg hello ros2 run m0_0_hello_py hello_node; sleep 2
  rqt_shot graph $O/0_rqt_graph_hello.png type=2 hide_debug=0
}
c_1_2_rqt_graph() {
  bg ts ros2 run turtlesim turtlesim_node
  bg teleop script -qfc "ros2 run turtlesim turtle_teleop_key" /dev/null
  bg ge ros2 run m1_2_nodes_py graph_explorer; sleep 3
  rqt_shot graph $O/1_2_rqt_graph.png type=2
}
c_1_3_rqt_graph() {
  bg rs ros2 run m1_3_topics_py range_sensor
  bg ow ros2 run m1_3_topics_py obstacle_warner
  bg st ros2 run m1_3_topics_py range_stats; sleep 3
  rqt_shot graph $O/1_3_rqt_graph.png type=2
}
c_1_3_rqt_plot_range() {
  bg rs ros2 run m1_3_topics_py range_sensor; sleep 2
  rqt_shot plot $O/1_3_rqt_plot_range.png wait=0 settle=22 xwidth=25 -- /range/range
}
c_1_4_rqt_graph() {
  bg rs ros2 run m1_3_topics_py range_sensor
  bg od ros2 run m1_4_interfaces_py obstacle_detector
  bg ol ros2 run m1_4_interfaces_py obstacle_logger; sleep 3
  rqt_shot graph $O/1_4_rqt_graph.png type=2
}
c_1_5_rqt_service_caller() {
  bg ws ros2 run m1_5_services_py waypoint_server; sleep 3
  rqt_shot service $O/1_5_rqt_service_caller.png service=/get_waypoint "fields=name:'kitchen'" size=1000x520
}
c_1_6_rqt_graph_action() {
  bg bc ros2 run m1_6_actions_py battery_charger; sleep 3
  bg cc ros2 run m1_6_actions_py charge_client 100
  rqt_shot graph $O/1_6_rqt_graph_action.png type=2 group_actions=0 wait=4 settle=2
}
c_1_6_turtlesim_goto() {
  bg ts ros2 run turtlesim turtlesim_node
  bg gs ros2 run m1_6_ej3_goto_py goto_server; sleep 3
  timeout 30 ros2 action send_goal /goto curso_interfaces/action/GoTo "{x: 2.0, y: 8.0}" > $CAPS/logs/goal.log 2>&1
  turtle_shot 1_6_turtlesim_goto 1
}
c_1_7_rqt_graph_launch() {
  bg sl ros2 launch m1_7_params_launch_py sensors.launch.py; sleep 4
  rqt_shot graph $O/1_7_rqt_graph_launch.png type=2
}
c_1_7_rqt_reconfigure() {
  bg sl ros2 launch m1_7_params_launch_py sensors.launch.py; sleep 4
  rqt_shot reconfigure $O/1_7_rqt_reconfigure.png node=/robot1/range_sensor size=1000x600
}
c_1_8_rqt_plot_range() {
  bg rs ros2 run m1_7_params_launch_py range_sensor; sleep 2
  rqt_shot plot $O/1_8_rqt_plot_range.png wait=0 settle=22 xwidth=25 -- /range/range
}
c_1_8_rviz_range() {
  bg rs ros2 run m1_7_params_launch_py range_sensor; sleep 2
  mkdir -p $CAPS/rvizhome/.rviz2 && cp $TOOLS/range.rviz $CAPS/rvizhome/.rviz2/default.rviz
  bg rviz env HOME=$CAPS/rvizhome rviz2; sleep 12
  xwininfo -root -tree | grep -i 'rviz' | grep -v mutter | head -3
  shot $(wid_by_name RViz) $O/1_8_rviz_range.png
}
c_1_8_rqt_console() {
  bg sl ros2 launch m1_7_params_launch_py sensors.launch.py; sleep 1
  rqt_shot console $O/1_8_rqt_console.png wait=0 settle=15 size=1100x600
}
c_p1_turtlesim_patrol() {
  bg pl ros2 launch p1_turtle_patrol_py patrol.launch.py num_sides:=4
  for _ in $(seq 120); do grep -q "Vuelta 2 completada\|vuelta 2\|Vueltas completadas: 2" $CAPS/logs/pl.log && break; sleep 1; done
  turtle_shot p1_turtlesim_patrol 0
}
c_p1_rqt_graph() {
  bg pl ros2 launch p1_turtle_patrol_py patrol.launch.py num_sides:=4; sleep 5
  rqt_shot graph $O/p1_rqt_graph.png type=2 size=1200x760
}
c_1_2_rqt_graph_turtlesim() {
  bg ts ros2 run turtlesim turtlesim_node
  bg teleop script -qfc "ros2 run turtlesim turtle_teleop_key" /dev/null; sleep 3
  rqt_shot graph $O/1_2_rqt_graph_turtlesim.png type=2
}
c_1_3_turtle_circle() {
  bg ts ros2 run turtlesim turtlesim_node; sleep 2
  bg tc ros2 run m1_3_ej2_turtle_circle_py turtle_circle
  turtle_shot 1_3_turtle_circle 10
}
c_1_5_turtlesim_spawn() {
  bg ts ros2 run turtlesim turtlesim_node; sleep 3
  ros2 service call /spawn turtlesim_msgs/srv/Spawn "{x: 2.0, y: 2.0, theta: 0.0, name: 'turtle2'}" > $CAPS/logs/spawn.log 2>&1
  turtle_shot 1_5_turtlesim_spawn 1
}
c_1_7_ej2_turtlesim_yaml() {
  bg tl ros2 launch m1_7_ej2_launch_yaml turtle_and_sensor.launch.py
  turtle_shot 1_7_ej2_turtlesim_yaml 6
}
c_1_7_two_turtles_mimic() {
  bg tt ros2 launch m1_7_ej2_launch_yaml two_turtles.launch.py; sleep 5
  cmd_vel /turtlesim1/turtle1/cmd_vel "{linear: {x: 2.0}, angular: {z: 1.8}}" 3.6
  cmd_vel /turtlesim1/turtle1/cmd_vel "{linear: {x: 2.0}}" 1.5
  cmd_vel /turtlesim1/turtle1/cmd_vel "{linear: {x: 2.0}, angular: {z: -1.8}}" 3.6
  sleep 1
  local a b
  a=$(wid_by_name TurtleSim 1); b=$(wid_by_name TurtleSim 2)
  shot $a $CAPS/raw/mimic_a.png; shot $b $CAPS/raw/mimic_b.png
  convert $CAPS/raw/mimic_a.png $CAPS/raw/mimic_b.png -background none -splice 20x0 +append -trim +repage $O/1_7_two_turtles_mimic.png
  echo "OK $(identify -format '%wx%h' $O/1_7_two_turtles_mimic.png) montaje"
}
c_1_8_rqt_plot_pose() {
  local bag=$CAPS/turtle_bag; rm -rf $bag
  bg ts ros2 run turtlesim turtlesim_node; sleep 3
  bg rec ros2 bag record -o $bag --topics /turtle1/pose /turtle1/cmd_vel; sleep 2
  cmd_vel /turtle1/cmd_vel "{linear: {x: 2.0}}" 2
  cmd_vel /turtle1/cmd_vel "{angular: {z: 1.5}}" 1.5
  cmd_vel /turtle1/cmd_vel "{linear: {x: 2.0}, angular: {z: 1.2}}" 4
  cmd_vel /turtle1/cmd_vel "{linear: {x: 1.5}}" 2
  local rec=${PIDS[1]}; kill -INT -- -$rec
  for _ in $(seq 30); do kill -0 $rec 2>/dev/null || break; sleep 0.5; done
  stop_all
  ros2 bag info $bag > $CAPS/logs/bag_info.log 2>&1
  bg play ros2 bag play -l $bag --topics /turtle1/pose; sleep 1
  rqt_shot plot $O/1_8_rqt_plot_pose.png wait=0 settle=16 xwidth=20 -- /turtle1/pose/x /turtle1/pose/y /turtle1/pose/theta
}

# --- Fase 2 -------------------------------------------------------------------
# twist_in <v> <w> <s>: órdenes TwistStamped a /cmd_vel_in (entrada de collision_guard).
twist_in() {
  timeout $3 ros2 topic pub -r 10 /cmd_vel_in geometry_msgs/msg/TwistStamped \
    "{twist: {linear: {x: $1}, angular: {z: $2}}}" > /dev/null 2>&1
}
# gz_camera x y z roll pitch yaw: coloca la cámara de la interfaz de Gazebo.
gz_camera() {
  local q; q=$(python3 -c "import math,sys;r,p,y=map(float,sys.argv[1:]);c=math.cos;s=math.sin;\
cr,sr,cp,sp,cy,sy=c(r/2),s(r/2),c(p/2),s(p/2),c(y/2),s(y/2);\
print(f'x: {sr*cp*cy-cr*sp*sy} y: {cr*sp*cy+sr*cp*sy} z: {cr*cp*sy-sr*sp*cy} w: {cr*cp*cy+sr*sp*sy}')" $4 $5 $6)
  # La primera orden tras abrir la interfaz a veces no tiene efecto: se envía dos
  # veces. La interfaz anima el movimiento: hay que esperar a que termine.
  for _ in 1 2; do
    gz service -s /gui/move_to/pose --reqtype gz.msgs.GUICamera --reptype gz.msgs.Boolean \
      --timeout 3000 --req "pose: {position: {x: $1, y: $2, z: $3}, orientation: {$q}}" > /dev/null 2>&1
    sleep 4
  done
}
# P2: Gazebo y RViz con el robot detenido por collision_guard frente al muro interior.
c_p2_sim() {
  bg p2 ros2 launch p2_diff_robot_py p2.launch.py gui:=true rviz:=true
  wait_wid '^Gazebo Sim$' 90 > /dev/null; wait_wid ' - RViz$' 60 > /dev/null; sleep 8
  twist_in 0.5 0.0 18
  twist_in 0.0 0.0 1
  # Cámara detrás y a la izquierda del robot, mirando al muro interior.
  gz_camera -1.5 -2.2 2.2 0 0.565 0.806
  shot $(wid_by_match '^Gazebo Sim$') $O/p2_gazebo.png
  shot $(wid_by_match ' - RViz$') $O/p2_rviz.png
}

# rviz_shot <destino.png> [segundos]: espera la ventana de RViz abierta por un launch
# (su título lleva la ruta del .rviz) y la captura.
rviz_shot() {
  wait_wid ' - RViz$' 60 > /dev/null || { echo "FALLO sin RViz $1"; return 1; }
  sleep ${2:-8}
  # En Xwayland, la zona OpenGL de RViz a veces sale negra (entera o en parte) o
  # vacía (solo el fondo gris, sin rejilla) en la captura. Dos comprobaciones: si
  # más del 14 % de la imagen es negro puro (el fondo de RViz es 48,48,48), o si
  # el centro de la vista casi no varía (desviación < 0.018; la escena más pobre
  # del curso da 0.025), se repite la captura.
  local i black dev out raw
  for i in 1 2 3 4; do
    out=$(shot $(wid_by_match ' - RViz$') $1) || { echo "$out"; return 1; }
    raw=$CAPS/raw/$(basename $1)
    black=$(convert $raw -fill white +opaque black -fill black -opaque black -format "%[fx:1-mean]" info:)
    dev=$(convert $raw -gravity center -crop 30%x30%+0+0 +repage -colorspace gray \
      -format "%[fx:standard_deviation]" info:)
    awk -v b=$black -v d=$dev 'BEGIN { exit !(b <= 0.14 && d >= 0.018) }' && { echo "$out"; return; }
    sleep 5
  done
  echo "FALLO $1: la vista 3D de RViz sale negra o vacía (negro: $black, desviación: $dev); repetir el escenario"
  return 1
}
c_2_1_rviz_tf2_demo() {
  bg tf2 ros2 launch m2_1_tf2_py tf2_demo.launch.py rviz:=true
  rviz_shot $O/2_1_rviz_tf2_demo.png 12
}
c_2_1_turtle_chase() {
  bg chase ros2 launch m2_1_ej2_turtle_chaser_py turtle_chase.launch.py; sleep 5
  cmd_vel /turtle1/cmd_vel "{linear: {x: 1.5}, angular: {z: 0.8}}" 6
  turtle_shot 2_1_turtle_chase 0
}
c_2_2_rviz_curso_robot() {
  bg spin ros2 launch m2_2_urdf_xacro_py spin_wheels.launch.py
  rviz_shot $O/2_2_rviz_curso_robot.png 8
}
c_2_5_rqt_plot_heartbeat() {
  bg demo ros2 run m2_5_executors_py blocking_demo; sleep 2
  rqt_shot plot $O/2_5_rqt_plot_heartbeat.png wait=0 settle=14 xwidth=12 -- /heartbeat/data
}
c_2_6_rviz_scan() {
  bg driver ros2 launch m2_6_lifecycle_py lidar_driver.launch.py; sleep 3
  mkdir -p $CAPS/rvizhome/.rviz2 && cp $TOOLS/scan.rviz $CAPS/rvizhome/.rviz2/default.rviz
  bg rviz env HOME=$CAPS/rvizhome rviz2
  wait_wid '^RViz$' 60 > /dev/null; sleep 6
  shot $(wid_by_name RViz) $O/2_6_rviz_scan.png
}

c_2_7_rqt_graph_container() {
  bg comp ros2 launch m2_7_components_cpp composed.launch.py; sleep 4
  rqt_shot graph $O/2_7_rqt_graph_container.png type=2
}

c_2_8_rqt_graph_safety() {
  bg safety ros2 launch m2_8_testing_py safety_sim.launch.py gui:=false; sleep 10
  bg teleop script -qfc "ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=cmd_vel_in -p stamped:=true" /dev/null
  sleep 4
  rqt_shot graph $O/2_8_rqt_graph_safety.png type=1
}

# Robot detenido ante el muro interior por un filtro de seguridad (2.3 y 2.8).
safety_gazebo() {
  bg safety ros2 launch $1 safety_sim.launch.py
  wait_wid '^Gazebo Sim$' 90 > /dev/null; sleep 8
  twist_in $2 0.0 18
  gz_camera -1.5 -2.2 2.2 0 0.565 0.806
  shot $(wid_by_match '^Gazebo Sim$') $O/$3.png
}
c_2_3_gazebo_safety_stop() { safety_gazebo m2_3_gazebo_py 0.4 2_3_gazebo_safety_stop; }
c_2_8_gazebo_safety_stop() { safety_gazebo m2_8_testing_py 0.5 2_8_gazebo_safety_stop; }
c_2_3_rviz_sim() {
  bg sim ros2 launch curso_robot_gazebo sim.launch.py gui:=false rviz:=true
  rviz_shot $O/2_3_rviz_sim.png 15
}
c_2_3_rqt_image_view() {
  bg sim ros2 launch curso_robot_gazebo sim.launch.py gui:=false; sleep 15
  rqt_shot image $O/2_3_rqt_image_view.png wait=0 settle=6 size=800x660 -- /camera/image_raw
}
c_2_3_ej1_red_barrel() {
  bg world ros2 launch m2_3_ej1_world extra_obstacle.launch.py
  wait_wid '^Gazebo Sim$' 90 > /dev/null; sleep 12
  gz_camera -5.6 -4.6 2.4 0 0.62 0.5
  shot $(wid_by_match '^Gazebo Sim$') $O/2_3_ej1_red_barrel.png
}
c_2_3_ej2_rviz_scan_camera() {
  bg sim ros2 launch curso_robot_gazebo sim.launch.py gui:=false; sleep 12
  # Copia de sim.rviz con puntos más grandes y vista casi cenital.
  sed -e 's/      Size (m): 0.04/      Size (m): 0.05/' -e 's/      Distance: 9.0/      Distance: 11.0/' \
      -e 's/      Pitch: 0.9/      Pitch: 1.45/' \
      $WS/install/curso_robot_gazebo/share/curso_robot_gazebo/rviz/sim.rviz > $CAPS/sim_topdown.rviz
  bg rviz rviz2 -d $CAPS/sim_topdown.rviz --ros-args -p use_sim_time:=true
  rviz_shot $O/2_3_ej2_rviz_scan_camera.png 10
}
c_2_3_ej3_rqt_graph() {
  bg safety ros2 launch m2_3_gazebo_py safety_sim.launch.py gui:=false; sleep 10
  bg teleop script -qfc "ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -p stamped:=true -r cmd_vel:=cmd_vel_in" /dev/null
  sleep 4
  rqt_shot graph $O/2_3_ej3_rqt_graph.png type=1
}
c_2_4_rviz_map_transient_local() {
  bg map ros2 run m2_4_qos_py map_publisher; sleep 5
  mkdir -p $CAPS/rvizhome/.rviz2 && cp $TOOLS/map.rviz $CAPS/rvizhome/.rviz2/default.rviz
  bg rviz env HOME=$CAPS/rvizhome rviz2
  wait_wid '^RViz$' 60 > /dev/null; sleep 6
  shot $(wid_by_name RViz) $O/2_4_rviz_map_transient_local.png
}

# Solución 2.2: simple_robot en RViz + joint_state_publisher_gui con la rueda
# izquierda a 1.5 rad (parámetro zeros), montadas lado a lado.
c_2_2_simple_robot_rviz() {
  bg disp ros2 launch m2_2_ej1_simple_robot display.launch.py model:=xacro joint_states:=none
  bg jspg ros2 run joint_state_publisher_gui joint_state_publisher_gui \
    --ros-args -p zeros.left_wheel_joint:=1.5
  local g; g=$(wait_wid '^Joint State Publisher$' 40) || { echo "FALLO sin jsp_gui"; return 1; }
  rviz_shot $CAPS/raw/ssr_rviz.png 8
  shot $g $CAPS/raw/ssr_jsp.png
  convert $CAPS/raw/ssr_rviz.png $CAPS/raw/ssr_jsp.png -background '#303030' -gravity north \
    -splice 0x0 +append $O/2_2_simple_robot_rviz.png
  echo "OK montaje $O/2_2_simple_robot_rviz.png"
}

# --- Fase 3 -------------------------------------------------------------------
# goal_pose x y: lo mismo que publica la herramienta «2D Goal Pose» / «Nav2 Goal»
# de RViz (bt_navigator y EasyNav escuchan /goal_pose).
goal_pose() {
  ros2 topic pub --once -w 1 /goal_pose geometry_msgs/msg/PoseStamped \
    "{header: {frame_id: map}, pose: {position: {x: $1, y: $2}, orientation: {w: 1.0}}}" > /dev/null 2>&1
}
# drive vx wz segundos: como twist_in, pero en /cmd_vel (los launch de navegación
# no llevan el filtro de seguridad de la fase 2).
drive() {
  timeout $3 ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped \
    "{twist: {linear: {x: $1}, angular: {z: $2}}}" > /dev/null 2>&1
}
# zoom_rviz <config.rviz> <escala>: copia la configuración con más zoom (vista
# TopDownOrtho centrada en el origen) y abre RViz con ella. La escala de los .rviz
# del curso es conservadora para que el mapa quepa en pantallas sin HiDPI.
zoom_rviz() {
  local cfg=$CAPS/$(basename ${1%.rviz})_zoom.rviz
  sed -E "s/^(      Scale: ).*/\1$2/; /^    Current:/,/^    Saved:/ s/^(      [XY]: ).*/\10/" $1 > $cfg
  bg rviz rviz2 -d $cfg --ros-args -p use_sim_time:=true
}
NAVRVIZ=$WS/install/curso_navigation/share/curso_navigation/rviz
# wait_x <umbral> [segundos]: espera a que la x del robot en map supere el umbral
# (o a que baje de él si el umbral lleva el prefijo «<»).
wait_x() {
  local thr=$1 op='>'
  [ "${thr:0:1}" = "<" ] && { op='<'; thr=${thr:1}; }
  timeout ${2:-90} stdbuf -oL ros2 run tf2_ros tf2_echo map base_footprint 2>/dev/null | \
    awk -v t=$thr -v op=$op '/Translation/ {gsub(/[\[\],]/, ""); x = $3 + 0;
      if ((op == ">" && x > t) || (op == "<" && x < t)) exit }'
}
c_3_1_rviz_slam() {
  bg slam ros2 launch curso_navigation slam.launch.py gui:=false rviz:=false
  zoom_rviz $NAVRVIZ/slam.rviz 120
  wait_wid ' - RViz$' 60 > /dev/null; sleep 12
  # Recorrido por la sala oeste y la puerta: la sala este queda sin cartografiar.
  drive 0.3 0.0 8; drive 0.0 0.6 5; drive 0.3 0.0 6; drive 0.0 -0.6 6
  drive 0.3 0.0 6; drive 0.0 0.0 1
  rviz_shot $O/3_1_rviz_slam.png 6
}
c_3_1_rviz_amcl_particulas() {
  bg loc ros2 launch curso_navigation localization.launch.py gui:=false x:=-2.0 y:=1.0 rviz:=false
  zoom_rviz $NAVRVIZ/localization.rviz 150
  wait_wid ' - RViz$' 60 > /dev/null; sleep 14
  # «2D Pose Estimate» publica en /initialpose: una pose cerca de (-2, 1) con
  # incertidumbre grande, para que la nube se reparta. El cuaternión tiene que estar
  # normalizado (Nav2 1.5.4 rechaza el mensaje si la norma se aparta más de 1e-4).
  ros2 topic pub --once -w 1 /initialpose geometry_msgs/msg/PoseWithCovarianceStamped \
    "{header: {frame_id: map}, pose: {pose: {position: {x: -1.6, y: 1.3}, orientation: {z: 0.19866933, w: 0.98006658}},
      covariance: [0.5,0,0,0,0,0, 0,0.5,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0, 0,0,0,0,0,0.3]}}" > /dev/null 2>&1
  drive 0.0 0.4 3; drive 0.0 0.0 1
  rviz_shot $O/3_1_rviz_amcl_particulas.png 4
}
c_3_1_rqt_graph_localizacion() {
  bg loc ros2 launch curso_navigation localization.launch.py gui:=false rviz:=false; sleep 15
  bg mon ros2 run m3_1_slam_py localization_monitor --ros-args -p use_sim_time:=true; sleep 4
  rqt_shot graph $O/3_1_rqt_graph_localizacion.png type=1 hide_tf=0 size=1300x760
}
c_3_2_rviz_nav2_costmaps() {
  bg nav ros2 launch curso_navigation nav2.launch.py gui:=false rviz:=false
  zoom_rviz $NAVRVIZ/nav2.rviz 150
  wait_wid ' - RViz$' 60 > /dev/null; sleep 20
  goal_pose 3.5 -0.5
  wait_x 0.0 90
  rviz_shot $O/3_2_rviz_nav2_costmaps.png 1
}
c_3_2_rviz_nav2_goal() {
  bg nav ros2 launch curso_navigation nav2.launch.py gui:=false rviz:=false
  zoom_rviz $NAVRVIZ/nav2.rviz 150
  wait_wid ' - RViz$' 60 > /dev/null; sleep 20
  goal_pose 3.5 -0.5
  rviz_shot $O/3_2_rviz_nav2_goal.png 3
}
c_3_2_rqt_graph_nav2() {
  bg nav ros2 launch curso_navigation nav2.launch.py gui:=false rviz:=false; sleep 22
  rqt_shot graph $O/3_2_rqt_graph_nav2.png type=1 dead_sinks=1 leaf_topics=1 \
    "node_filter=/controller_server,/behavior_server,/velocity_smoother,/collision_monitor,/docking_server,/following_server,/ros_gz_bridge" \
    "topic_filter=/cmd_vel_nav,/cmd_vel_smoothed,/cmd_vel" size=1300x520
}
c_3_3_rviz_easynav() {
  bg en ros2 launch curso_navigation easynav.launch.py gui:=false rviz:=true
  wait_wid ' - RViz$' 60 > /dev/null; sleep 15
  bg gc ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[3.5, -0.5, 0.0]"
  wait_x 1.3 90
  rviz_shot $O/3_3_rviz_easynav.png 0
}
c_3_3_kobuki_playground() {
  # easynav_playground_kobuki_worlds 0.5.1 busca la GUI de Gazebo en la ruta de
  # Rotary (libexec/gz/sim/); en Lyrical (Jetty) está en libexec/gz/sim10/. Por eso
  # se arranca sin GUI y la ventana se abre aparte con «gz sim -g».
  bg kob ros2 launch easynav_playground_kobuki easynav_costmap_rpp.launch.yaml rviz:=false gui:=false
  sleep 10; bg kobgui gz sim -g
  wait_wid '^Gazebo Sim$' 120 > /dev/null; sleep 25
  goal_pose 4.0 2.0; sleep 8
  # Vista cenital de la casa: el Kobuki se ve en cualquier habitación.
  gz_camera 0 0 16 0 1.5707 0
  shot $(wid_by_match '^Gazebo Sim$') $O/3_3_kobuki_playground.png
}
c_3_4_rviz_carrot() {
  bg car ros2 launch m3_4_easynav_plugins_cpp carrot.launch.py gui:=false rviz:=true
  wait_wid ' - RViz$' 60 > /dev/null; sleep 15
  bg gc ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[3.5, -0.5, 0.0]"
  wait_x 2.3 90
  rviz_shot $O/3_4_rviz_carrot.png 0
}
c_3_4_rviz_navmap() {
  bg nm ros2 launch m3_4_ej3_navmap navmap.launch.py gui:=false rviz:=true
  wait_wid ' - RViz$' 60 > /dev/null; sleep 15
  bg gc ros2 run m3_3_easynav_py easynav_goal_client --ros-args -p goals:="[3.5, -0.5, 0.0]"
  wait_x -1.0 90
  rviz_shot $O/3_4_rviz_navmap.png 0
}
c_3_6_diffbot_rviz() {
  bg db ros2 launch m3_6_ros2_control_cpp diffbot_sim.launch.py rviz:=true
  wait_wid ' - RViz$' 60 > /dev/null; sleep 8
  timeout 6 ros2 topic pub -r 10 /cmd_vel geometry_msgs/msg/TwistStamped \
    "{twist: {linear: {x: 0.2}, angular: {z: 0.5}}}" > /dev/null 2>&1
  rviz_shot $O/3_6_diffbot_rviz.png 0
}
c_3_6_rqt_controller_manager() {
  bg db ros2 launch m3_6_ros2_control_cpp diffbot_sim.launch.py; sleep 8
  # El desplegable «namespace» arranca vacío: rqt_driver elige /controller_manager.
  rqt_shot controller $O/3_6_rqt_controller_manager.png wait=2 settle=8 size=1000x560
}
c_3_7_perception_rviz() {
  bg per ros2 launch m3_7_perception_py perception_sim.launch.py gui:=false rviz:=true
  rviz_shot $O/3_7_perception_rviz.png 18
}
c_3_7_rqt_image_view() {
  bg per ros2 launch m3_7_perception_cpp perception_sim.launch.py gui:=false; sleep 15
  rqt_shot image $O/3_7_rqt_image_view.png wait=0 settle=6 size=800x660 -- /image_processor/debug_image
}
# wait_log <log> <texto> [segundos]: espera a que aparezca el texto en el log de bg.
wait_log() {
  local n=0
  while [ $((n++)) -lt ${3:-120} ]; do grep -qF "$2" $CAPS/logs/$1.log && return; sleep 1; done
  echo "FALLO: no apareció «$2» en $1.log"; return 1
}
c_3_8_prbt_rviz() {
  bg demo ros2 launch m3_8_moveit_cpp demo.launch.py rviz:=true
  wait_log demo '[4/4]' 150 || return 1
  rviz_shot $O/3_8_prbt_rviz.png 2
}
# El panel MotionPlanning atiende los topics /rviz/moveit/* porque la
# configuración del curso activa «Allow External Comm.»: equivale a arrastrar
# el marcador hasta una postura y pulsar Plan.
c_3_8_rviz_motionplanning() {
  bg pm ros2 launch m3_8_moveit_cpp prbt_moveit.launch.py rviz:=true
  wait_wid ' - RViz$' 60 > /dev/null; wait_log pm 'You can start planning now' 60; sleep 10
  ros2 topic pub --once -w 1 /rviz/moveit/update_custom_goal_state moveit_msgs/msg/RobotState \
    "{joint_state: {name: [prbt_joint_1, prbt_joint_2, prbt_joint_3, prbt_joint_4, prbt_joint_5, prbt_joint_6],
      position: [1.2, 0.9, -0.6, 0.0, 0.9, 0.0]}}" > /dev/null 2>&1
  sleep 2
  ros2 topic pub --once -w 1 /rviz/moveit/plan std_msgs/msg/Empty "{}" > /dev/null 2>&1
  rviz_shot $O/3_8_rviz_motionplanning.png 3
}
c_3_8_ej2_escena() {
  bg pm ros2 launch m3_8_moveit_cpp prbt_moveit.launch.py rviz:=true
  wait_wid ' - RViz$' 60 > /dev/null; wait_log pm 'You can start planning now' 60; sleep 8
  ros2 run m3_8_ej2_scene_py scene_builder --ros-args -p block_goal:=true > $CAPS/logs/scene.log 2>&1
  rviz_shot $O/3_8_ej2_escena.png 4
}
c_3_9_multi_robot_gazebo() {
  bg fleet ros2 launch m3_9_distributed_py fleet_sim.launch.py
  wait_wid '^Gazebo Sim$' 90 > /dev/null; sleep 12
  gz_camera -0.5 -6.5 4.0 0 0.6 1.5708
  shot $(wid_by_match '^Gazebo Sim$') $O/3_9_multi_robot_gazebo.png
}
c_p3_patrulla_rviz() {
  bg p3 ros2 launch p3_autonomous_nav_py p3.launch.py gui:=false rviz:=false
  zoom_rviz $NAVRVIZ/nav2.rviz 150
  wait_wid ' - RViz$' 60 > /dev/null
  # Tramo hacia sala_este_sur: el robot ya ha pasado la puerta oeste (x > 0.3).
  wait_x 0.3 120; sleep 1; wait_x 2.0 60
  rviz_shot $O/p3_patrulla_rviz.png 0
}
c_p3_rqt_graph() {
  bg p3 ros2 launch p3_autonomous_nav_py p3.launch.py gui:=false rviz:=false; sleep 30
  rqt_shot graph $O/p3_rqt_graph.png type=1 dead_sinks=0 leaf_topics=0 \
    "node_filter=/patrol_manager,/bt_navigator,/ros2_bag" size=1300x600
}

# --- VS Code (instancia aislada) ----------------------------------------------
# Una instancia de VS Code con su propia configuración y extensiones en
# $CAPS/vscode: no toca el VS Code del usuario. La extensión vscode_driver/
# prepara cada escenario (breakpoints, F5, vistas) con la API de VS Code.
# Se arranca el binario de Electron con --ozone-platform=x11 para poder
# capturarlo con `import` también en una sesión Wayland.
VSC=$CAPS/vscode
VSCODE_BIN=${VSCODE_BIN:-/usr/share/code/code}
vscode_prepare() {
  # Carpeta de extensiones: la captura de extensiones usa una vacía (solo el
  # driver), para que aparezcan todas las recomendadas como las ve quien abre
  # el curso por primera vez; las de depuración, la que tiene Python y C/C++.
  if [ "$1" = extensiones ]; then VSCX=$VSC/ext_limpio; rm -rf $VSCX; else VSCX=$VSC/ext; fi
  # Configuración limpia en cada escenario (sin pestañas de la vez anterior);
  # las extensiones instaladas se conservan en $VSCX.
  rm -rf $VSC/data
  mkdir -p $VSC/data/User $VSCX
  cat > $VSC/data/User/settings.json <<'JSON'
{
  "security.workspace.trust.enabled": false,
  "workbench.startupEditor": "none",
  "workbench.tips.enabled": false,
  "workbench.welcomePage.walkthroughs.openOnInstall": false,
  "workbench.secondarySideBar.defaultVisibility": "hidden",
  "chat.disableAIFeatures": true,
  "telemetry.telemetryLevel": "off",
  "update.mode": "none",
  "extensions.autoUpdate": false,
  "extensions.autoCheckUpdates": false,
  "window.restoreWindows": "none",
  "window.newWindowDimensions": "maximized",
  "git.openRepositoryInParentFolders": "never",
  "terminal.integrated.profiles.linux": {"bash-curso": {"path": "bash", "args": ["--noprofile", "--norc"]}},
  "terminal.integrated.defaultProfile.linux": "bash-curso",
  "terminal.integrated.automationProfile.linux": {"path": "bash", "args": ["--noprofile", "--norc"]}
}
JSON
  # El aviso de extensiones recomendadas solo se deja en la captura de extensiones.
  if [ "$1" != extensiones ]; then
    sed -i 's/^{$/{\n  "extensions.ignoreRecommendations": true,/' $VSC/data/User/settings.json
  fi
  # $2: configuración de depuración que aparece elegida en Run and Debug. VS Code
  # la guarda en el almacenamiento del workspace (state.vscdb), cuyo nombre es el
  # md5 de la ruta de la carpeta seguida de su número de inodo (en Linux).
  if [ -n "$2" ]; then
    local h=$(printf '%s%s' "$CURSO" "$(stat -c %i $CURSO)" | md5sum | cut -d' ' -f1)
    mkdir -p $VSC/data/User/workspaceStorage/$h
    python3 -I - $VSC/data/User/workspaceStorage/$h/state.vscdb "$2" "file://$CURSO" <<'PY'
import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute('CREATE TABLE IF NOT EXISTS ItemTable (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB)')
db.executemany('INSERT INTO ItemTable VALUES (?, ?)', [
    ('debug.selectedconfigname', sys.argv[2]), ('debug.selectedroot', sys.argv[3])])
db.commit()
PY
  fi
  rm -rf $VSCX/curso-ros2.curso-capturas-driver-1.0.0
  cp -r $TOOLS/vscode_driver $VSCX/curso-ros2.curso-capturas-driver-1.0.0
}
# vscode_install <extensión...>: instala extensiones del Marketplace en la instancia aislada.
vscode_install() {
  local a=(); for e in "$@"; do a+=(--install-extension $e); done
  code --user-data-dir $VSC/data --extensions-dir $VSCX "${a[@]}" 2>&1 | tail -n 3
}
# vscode_shot <escenario> <destino.png>
# El entorno de ROS es el de la terminal que lanza run_caps.sh: la instancia no
# debe cargar el de la shell del usuario (~/.bashrc puede activar otra
# distribución). Por eso --force-disable-user-env (VS Code no ejecuta la shell
# para leer su entorno) y, en settings.json, una terminal con bash --norc (la
# depuración de Python se lanza en la terminal integrada).
# Las opciones --disable-* evitan que Chromium deje de pintar la ventana cuando
# no está a la vista (tapada o en otro escritorio): sin ellas la captura puede
# salir con un fotograma antiguo.
vscode_shot() {
  local listo=$CAPS/logs/vscode_$1.listo; rm -f $listo
  bg vscode_$1 env -u ELECTRON_RUN_AS_NODE CAPTURA_VSCODE=$1 CAPTURA_LISTO=$listo \
    $VSCODE_BIN --ozone-platform=x11 --user-data-dir $VSC/data --extensions-dir $VSCX \
    --disable-backgrounding-occluded-windows --disable-renderer-backgrounding \
    --disable-background-timer-throttling --disable-gpu --disable-gpu-vsync --disable-frame-rate-limit \
    --disable-workspace-trust --skip-release-notes --force-disable-user-env --new-window $CURSO
  for _ in $(seq 240); do [ -s $listo ] && break; sleep 0.5; done
  [ "$(cat $listo 2>/dev/null)" = ok ] || { echo "FALLO $1: $(cat $listo 2>/dev/null || echo 'sin respuesta')"; return 1; }
  shot $(wid_by_match ' - Visual Studio Code$') $2 || return 1
  # La interfaz de VS Code cabe en 256 colores sin pérdida visible: ~3,5 veces menos.
  convert $2 -colors 256 -define png:compression-level=9 $2
}
c_0_vscode_extensiones() {
  vscode_prepare extensiones
  vscode_shot extensiones $O/0_vscode_extensiones.png
}
c_0_vscode_debug_python() {
  vscode_prepare debug_python 'Python: nodo ROS 2 (archivo actual)'
  [ -d $VSCX/ms-python.debugpy-* ] 2>/dev/null || vscode_install ms-python.python ms-python.debugpy
  vscode_shot debug_python $O/0_vscode_debug_python.png
  pkill -INT -f "m0_0_hello_py/hello_node" 2>/dev/null; true
}
c_0_vscode_debug_cpp() {
  vscode_prepare debug_cpp 'C++: lanzar nodo con gdb'
  ls -d $VSCX/ms-vscode.cpptools-* > /dev/null 2>&1 || vscode_install ms-vscode.cpptools
  # Lo que hace la tarea «colcon: build (Debug)», solo para este paquete.
  (cd $WS && colcon build --symlink-install --packages-select m0_0_hello_cpp \
     --cmake-args -DCMAKE_BUILD_TYPE=Debug -DCMAKE_EXPORT_COMPILE_COMMANDS=ON > $CAPS/logs/debug_build.log 2>&1)
  vscode_shot debug_cpp $O/0_vscode_debug_cpp.png
  pkill -KILL -f "install/m0_0_hello_cpp/lib/m0_0_hello_cpp/hello_node" 2>/dev/null
  # Se deja el paquete compilado como estaba (sin tipo de compilación).
  (cd $WS && colcon build --symlink-install --packages-select m0_0_hello_cpp \
     --cmake-args -DCMAKE_BUILD_TYPE= -DCMAKE_EXPORT_COMPILE_COMMANDS=ON > $CAPS/logs/debug_build2.log 2>&1)
}
c_1_1_install_tree() {
  vscode_prepare install_tree
  vscode_shot install_tree $O/1_1_install_tree.png
}

if [ "$1" = "--list" ]; then declare -F | awk '$3 ~ /^c_/ {print substr($3, 3)}'; exit 0; fi
for s in "$@"; do
  echo "== $s"
  c_$s
  stop_all
done
