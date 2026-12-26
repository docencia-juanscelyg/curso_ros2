#!/bin/bash
# Integración continua del curso: comprueba que las dependencias se resuelven
# con rosdep, que el curso sigue al día respecto a los paquetes de Lyrical, que
# todo compila sin avisos y que los tests pasan.
#
# Se ejecuta como root dentro de la imagen oficial ros:lyrical (Ubuntu 26.04),
# desde la raíz del repositorio. Es lo que hace .github/workflows/ci.yml; para
# repetirlo en tu equipo sin tocar tu ros2_ws (el contenedor trabaja sobre una
# copia):
#
#   docker run --rm -v "$PWD":/src:ro ros:lyrical \
#     bash -c 'cp -a /src /curso && cd /curso && bash tools/ci.sh'
#
# Variable opcional:
#   COLCON_WORKERS  paquetes que colcon compila a la vez (por defecto, nproc)
#
# Pasos (cada uno es un grupo plegable en el registro de GitHub Actions):
#   1. rosdep install y rosdep check: ninguna dependencia sin resolver (lista
#      los paquetes que apt no encuentra en el repositorio de ROS).
#   2. ¿Sigue el curso al día? Compara las versiones instaladas de Nav2,
#      slam_toolbox, EasyNav, NavMap, ros2_control y MoveIt con las que indica
#      docs/fase3_avanzado/README.md, y avisa si el agente de micro-ROS ya
#      tiene binario.
#   3. colcon build, sin parar en el primer paquete que falle.
#   4. Ningún aviso al compilar (stderr vacío).
#   5. colcon test y colcon test-result de los paquetes que compilan.
#
# Ningún paso para el script: los problemas se acumulan, se resumen al final y
# hacen fallar el CI. Así un solo registro dice todo lo que hay que arreglar.

set -eo pipefail
export DEBIAN_FRONTEND=noninteractive

ROOT=$(pwd)
WS=$ROOT/ros2_ws
WORKERS=${COLCON_WORKERS:-$(nproc)}
PROBLEMAS=()

# Formato de GitHub Actions: grupos plegables y anotaciones. En una terminal
# normal se ven como líneas de texto.
grupo() { echo "::group::$*"; }
fin_grupo() { echo "::endgroup::"; }
aviso() { echo "::warning::$*"; }
problema() { echo "::error::$*"; PROBLEMAS+=("$*"); }

resumen() {
  local rc=$?
  echo
  if [ ${#PROBLEMAS[@]} -gt 0 ]; then
    echo "=== Problemas encontrados (${#PROBLEMAS[@]}) ==="
    printf ' - %s\n' "${PROBLEMAS[@]}"
    [ $rc -eq 0 ] && rc=1
  elif [ $rc -eq 0 ]; then
    echo "=== CI correcto: dependencias al día, compilación sin avisos y tests en verde ==="
  else
    echo "=== CI interrumpido (código $rc): ver el último paso del registro ==="
  fi
  exit $rc
}
trap resumen EXIT

[ -d "$WS/src/curso_interfaces" ] || { echo "Ejecuta tools/ci.sh desde la raíz del curso"; exit 2; }
# shellcheck disable=SC1091
source /opt/ros/lyrical/setup.bash
cd "$WS"

# --- 1. Dependencias con rosdep -------------------------------------------------
grupo "1. rosdep install"
apt-get update -qq
# La imagen ros:lyrical se publica cada pocas semanas y los paquetes de Lyrical
# reciben actualizaciones entre medias: sin actualizar, rosdep instala paquetes
# nuevos que pueden no enlazar con las bibliotecas viejas de la imagen. Es lo
# mismo que pide la guía de instalación: apt upgrade antes de instalar.
apt-get dist-upgrade -y -qq > /dev/null
rosdep update --rosdistro lyrical > /dev/null
# -r: si un paquete no se puede instalar, sigue con los demás. El resultado se
# comprueba después con rosdep check.
rosdep install --from-paths src --ignore-src -r -y --rosdistro lyrical 2>&1 | tee rosdep_install.log || true
if ! rosdep check --from-paths src --ignore-src --rosdistro lyrical; then
  FALTAN=$(grep -oP 'Unable to locate package \K\S+' rosdep_install.log | sort -u | tr '\n' ' ' || true)
  problema "rosdep no puede instalar todas las dependencias. Paquetes que apt no encuentra hoy en el repositorio de ROS: ${FALTAN:-ver el paso 1}. Estado del buildfarm: http://repo.ros2.org/status_page/ros_lyrical_default.html"
fi
rm -f rosdep_install.log
fin_grupo

# --- 2. ¿Sigue el curso al día? -------------------------------------------------
grupo "2. Comprobaciones de actualidad"
# Las salidas de la fase 3 se obtuvieron con unas versiones concretas, que el
# README de la fase indica. Una versión nueva no rompe nada por sí misma (es un
# aviso, no un error), pero conviene repetir los ejemplos y actualizar el texto.
DOC=$ROOT/docs/fase3_avanzado/README.md
while read -r nombre paquete; do
  doc=$(grep -oP "${nombre} \K[0-9]+\.[0-9]+\.[0-9]+" "$DOC" | head -1 || true)
  inst=$(dpkg-query -W -f='${Version}' "ros-lyrical-$paquete" 2>/dev/null | sed -E 's/-.*//' || true)
  echo "$nombre: instalado ${inst:-ninguno}; documentado ${doc:-?}"
  if [ -n "$inst" ] && [ -n "$doc" ] && [ "$inst" != "$doc" ]; then
    aviso "$nombre pasa de la $doc a la $inst: repite los ejemplos que lo usan y actualiza las versiones de docs/fase3_avanzado/README.md"
  fi
done <<'LISTA'
Nav2 nav2-bringup
slam_toolbox slam-toolbox
EasyNav easynav-system
NavMap navmap-core
ros2_control controller-manager
ros2_controllers diff-drive-controller
MoveIt moveit-core
LISTA
# El agente de micro-ROS es lo único que el curso no instala con apt (3.9).
c=$(apt-cache policy ros-lyrical-micro-ros-agent 2>/dev/null | awk '/Candidate:/ {print $2}')
if [ -n "$c" ] && [ "$c" != "(none)" ]; then
  aviso "Ya hay paquete binario ros-lyrical-micro-ros-agent ($c): el módulo 3.9 podría instalarlo con rosdep en vez de usar Docker"
else
  echo "ros-lyrical-micro-ros-agent: sin binario (se sigue usando la imagen de Docker)"
fi
fin_grupo

# --- 3. Compilación -----------------------------------------------------------
# --continue-on-error: si un paquete falla, se compila todo lo que no depende
# de él, para ver todos los fallos de una vez.
grupo "3. colcon build"
colcon build --symlink-install --parallel-workers "$WORKERS" --continue-on-error || true
fin_grupo
mapfile -t CURSO < <(colcon list --names-only)
# Paquetes que han compilado: los que terminan con rc 0 en events.log.
mapfile -t COMPILADOS < <(grep -oP "JobEnded: \{'identifier': '\K[^']+(?=', 'rc': 0\})" log/latest_build/events.log | sort -u)
mapfile -t CURSO_OK < <(printf '%s\n' "${CURSO[@]}" | grep -xF -f <(printf '%s\n' "${COMPILADOS[@]}"))
mapfile -t NO_COMPILAN < <(printf '%s\n' "${CURSO[@]}" | grep -vxF -f <(printf '%s\n' "${COMPILADOS[@]}"))
if [ ${#NO_COMPILAN[@]} -gt 0 ]; then
  problema "No compilan ${#NO_COMPILAN[@]} paquetes (fallan o dependen de uno que falla): ${NO_COMPILAN[*]}"
fi

# --- 4. Sin avisos ---------------------------------------------------------------
grupo "4. Avisos de compilación"
CON_AVISOS=()
for p in "${CURSO_OK[@]}"; do
  f=log/latest_build/$p/stderr.log
  if [ -s "$f" ]; then
    echo "--- $p"; cat "$f"; CON_AVISOS+=("$p")
  fi
done
echo "${#CURSO_OK[@]} paquetes compilados y revisados; con avisos: ${#CON_AVISOS[@]}"
fin_grupo
if [ ${#CON_AVISOS[@]} -gt 0 ]; then
  problema "Avisos al compilar (posibles APIs obsoletas en Lyrical): ${CON_AVISOS[*]}"
fi

# --- 5. Tests -------------------------------------------------------------------
grupo "5. colcon test"
# shellcheck disable=SC1091
source install/setup.bash
[ ${#CURSO_OK[@]} -gt 0 ] && { colcon test --parallel-workers "$WORKERS" --packages-select "${CURSO_OK[@]}" || true; }
fin_grupo
# colcon test devuelve 0 aunque fallen tests; colcon test-result devuelve 1.
if ! colcon test-result --verbose | tee test_result.log; then
  # El resumen de colcon solo da el mensaje del assert (p. ej. «Found type
  # errors!»): se muestra la salida completa de los paquetes que fallan.
  mapfile -t FALLAN < <(grep -oP '^build/\K[^/]+(?=/.*[1-9][0-9]* (errors?|failures?))' test_result.log | sort -u || true)
  for p in "${FALLAN[@]}"; do
    grupo "Salida de los tests de $p"
    cat "log/latest_test/$p/stdout_stderr.log" 2>/dev/null || true
    fin_grupo
  done
  problema "Fallan tests en: ${FALLAN[*]} (su salida completa está en los grupos «Salida de los tests»)"
fi
rm -f test_result.log
