# Utilidades para las capturas del curso (se carga con `source` desde run_caps.sh).
#
# Las aplicaciones Qt se lanzan con QT_QPA_PLATFORM=xcb para que sean ventanas X11
# (también bajo Wayland, vía Xwayland) y se capturan con `import` (ImageMagick).
# Cada proceso va en su propio grupo (setsid) y con SIGINT restaurado
# (env --default-signal): en una shell no interactiva, lo lanzado con & hereda
# SIGINT ignorado y los nodos no se cerrarían limpiamente (un bag quedaría vacío).
TOOLS=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
CURSO=$(cd "$TOOLS/../.." && pwd)
CAPS=${CAPTURAS_TMP:-${XDG_RUNTIME_DIR:-/tmp}/curso_capturas}
WS=$CURSO/ros2_ws
set +u +m
source /opt/ros/rolling/setup.bash
source $WS/install/setup.bash
export GZ_PARTITION=curso_capturas ROS_DOMAIN_ID=${CAPTURAS_DOMAIN_ID:-46} QT_QPA_PLATFORM=xcb XDG_CONFIG_HOME=$CAPS/config RCUTILS_COLORIZED_OUTPUT=0
mkdir -p $CAPS/config $CAPS/logs $CAPS/raw
PIDS=()

# bg <log> <comando...>: arranca en su propio grupo de procesos.
bg() { local log=$1; shift; setsid env --default-signal=INT "$@" > $CAPS/logs/$log.log 2>&1 & PIDS+=($!); }

# stop_all: SIGINT a cada grupo, y SIGKILL a lo que quede.
stop_all() {
  for p in "${PIDS[@]}"; do kill -INT -- -$p 2>/dev/null; done
  sleep 3
  for p in "${PIDS[@]}"; do kill -KILL -- -$p 2>/dev/null; done
  PIDS=(); sleep 1
}

# frame_of <id>: sube por los padres hasta el hijo directo de la raíz (marco del WM).
frame_of() {
  local id=$1 root parent n=0
  [ -n "$id" ] || { echo "SIN-VENTANA" >&2; return 1; }
  root=$(xwininfo -root | awk '/Window id:/{print $4}')
  while [ $((n++)) -lt 10 ]; do
    parent=$(xwininfo -id $id -children | awk '/Parent window id:/{print $4}')
    [ "$parent" = "$root" ] && { echo $id; return; }
    [ -n "$parent" ] || return 1
    id=$parent
  done
  return 1
}

# wid_by_name <título>: id de la ventana cliente (no el marco) con ese título exacto.
wid_by_name() {
  xwininfo -root -tree | grep -v mutter-x11-frames | grep -F "\"$1\": (" | awk '{print $1}' | head -${2:-1} | tail -1
}

# wid_by_match <regex>: como wid_by_name, pero el título solo tiene que contener
# la expresión (RViz pone en el título la ruta completa del .rviz).
wid_by_match() {
  xwininfo -root -tree | grep -v mutter-x11-frames | awk -v re="$1" \
    'match($0, /"[^"]*": \(/) { t = substr($0, RSTART + 1, RLENGTH - 5); if (t ~ re) { print $1; exit } }'
}

# wait_wid <regex> [segundos]: espera a que aparezca una ventana con ese título.
wait_wid() {
  local w n=0
  while [ $((n++)) -lt ${2:-60} ]; do
    w=$(wid_by_match "$1"); [ -n "$w" ] && { echo $w; return; }
    sleep 1
  done
  return 1
}

# shot <id cliente> <destino.png>: captura el marco, recorta la sombra y reduce a escala 1.
shot() {
  [ $# -eq 2 ] || { echo "FALLO captura (no se encontró la ventana): $*"; return 1; }
  local f; f=$(frame_of $1) || { echo "FALLO captura $2"; return 1; }
  import -window $f $CAPS/raw/$(basename $2)
  convert $CAPS/raw/$(basename $2) -fuzz 4% -trim +repage -resize 50% -strip $2
  echo "OK $(identify -format '%wx%h' $2) $2"
}

# rqt_shot <escenario> <destino.png> [k=v ...] [-- args del plugin]
rqt_shot() {
  local sc=$1 out=$2; shift 2
  local idf=$CAPS/logs/$sc.id; rm -f $idf
  ros2 daemon stop > /dev/null 2>&1
  bg rqt_$sc python3 $TOOLS/rqt_driver.py $sc $idf "$@"
  local pid=${PIDS[-1]}
  for _ in $(seq 120); do [ -s $idf ] && break; sleep 0.5; done
  [ -s $idf ] || { echo "FALLO $sc: sin ventana"; tail -5 $CAPS/logs/rqt_$sc.log; return 1; }
  sleep 0.5; shot $(cat $idf) $out
  kill -INT -- -$pid 2>/dev/null
}
