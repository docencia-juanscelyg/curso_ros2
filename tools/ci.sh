#!/bin/bash
# Integración continua del curso: comprueba que las dependencias se resuelven
# con rosdep, que el curso sigue al día respecto a Rolling, que todo compila
# sin avisos y que los tests pasan.
#
# Se ejecuta como root dentro de la imagen oficial ros:rolling (Ubuntu 26.04),
# desde la raíz del repositorio. Es lo que hace .github/workflows/ci.yml; para
# repetirlo en tu equipo sin tocar tu ros2_ws (el contenedor trabaja sobre una
# copia):
#
#   docker run --rm -v "$PWD":/src:ro ros:rolling \
#     bash -c 'cp -a /src /curso && cd /curso && bash tools/ci.sh'
#
# Variables opcionales:
#   COLCON_WORKERS  paquetes que colcon compila a la vez (por defecto, nproc)
#   MAKEFLAGS       por ejemplo -j3, para limitar la memoria al compilar Nav2
#
# Pasos (cada uno es un grupo plegable en el registro de GitHub Actions):
#   1. Código de terceros: vcs import de ros2_ws/fase3.repos y sparse checkout
#      de rqt_controller_manager en el tag que indica el curso.
#   2. rosdep install y rosdep check: ninguna dependencia sin resolver (lista
#      los paquetes que apt no encuentra en el repositorio de ROS).
#   3. ¿Sigue el curso al día? Que el tag de rqt_controller_manager coincida
#      con el ros2_control de Rolling, si ya hay binarios de lo que se clona y
#      si el repositorio principal de ROS ya publica Rolling para Resolute.
#   4. colcon build, como indica docs/fase3_avanzado/README.md, sin parar en el
#      primer paquete que falle.
#   5. Ningún aviso al compilar los paquetes del curso (stderr vacío).
#   6. colcon test y colcon test-result de los paquetes del curso que compilan.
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

[ -f "$WS/fase3.repos" ] || { echo "Ejecuta tools/ci.sh desde la raíz del curso"; exit 2; }
# shellcheck disable=SC1091
source /opt/ros/rolling/setup.bash
cd "$WS"

# --- 1. Código de terceros ----------------------------------------------------
grupo "1. Código de terceros (vcstool + sparse checkout)"
apt-get update -qq
# La imagen ros:rolling se publica cada pocas semanas y Rolling cambia a diario:
# sin actualizar, rosdep instala paquetes nuevos que no enlazan con las
# bibliotecas viejas de la imagen (p. ej. image_transport con un class_loader
# anterior: «undefined reference to class_loader::...»). Es lo mismo que pide
# la guía de instalación: apt upgrade antes de instalar.
apt-get dist-upgrade -y -qq > /dev/null
# git y vcstool ya vienen en ros:rolling; se instalan por si la imagen cambia.
apt-get install -y -qq --no-install-recommends git python3-vcstool > /dev/null
mkdir -p src/externos
vcs import --shallow src/externos < fase3.repos
# El tag de rqt_controller_manager sale de la documentación, para probar
# exactamente lo que se le pide hacer a quien sigue el curso.
TAG=$(grep -oP -- '--branch \K[0-9]+\.[0-9]+\.[0-9]+' "$ROOT/docs/fase3_avanzado/README.md" | head -1 || true)
[ -n "$TAG" ] || { echo "No se encuentra el tag de ros2_control en docs/fase3_avanzado/README.md"; exit 2; }
if [ ! -d src/externos/ros2_control ]; then
  git -C src/externos clone --filter=blob:none --sparse --depth 1 --branch "$TAG" \
    https://github.com/ros-controls/ros2_control.git
  git -C src/externos/ros2_control sparse-checkout set rqt_controller_manager
fi
# Commits probados (fase3_exacto.repos) frente a los que trae hoy cada rama.
echo "Repositorio | rama | commit de hoy | commit probado en el curso"
for d in src/externos/*/; do
  n=$(basename "$d")
  hoy=$(git -C "$d" rev-parse --short=12 HEAD)
  rama=$(git -C "$d" rev-parse --abbrev-ref HEAD)
  probado=$(awk -v n="$n" '$0 ~ "^  "n":" {f=1} f && /version:/ {print substr($2, 1, 12); exit}' fase3_exacto.repos)
  echo "$n | $rama | $hoy | ${probado:--}"
done
fin_grupo

# --- 2. Dependencias con rosdep -------------------------------------------------
grupo "2. rosdep install"
rosdep update --rosdistro rolling > /dev/null
# -r: si un paquete no se puede instalar, sigue con los demás. El resultado se
# comprueba después con rosdep check.
rosdep install --from-paths src --ignore-src -r -y --rosdistro rolling 2>&1 | tee rosdep_install.log || true
if ! rosdep check --from-paths src --ignore-src --rosdistro rolling; then
  FALTAN=$(grep -oP 'Unable to locate package \K\S+' rosdep_install.log | sort -u | tr '\n' ' ' || true)
  problema "rosdep no puede instalar todas las dependencias. Paquetes que apt no encuentra hoy en el repositorio de ROS: ${FALTAN:-ver el paso 2}. Si rosdistro los sigue publicando, el buildfarm los está regenerando: http://repo.ros2.org/status_page/ros_rolling_default.html"
fi
rm -f rosdep_install.log
fin_grupo

# --- 3. ¿Sigue el curso al día? -------------------------------------------------
grupo "3. Comprobaciones de actualidad"
# rqt_controller_manager se clona en el tag del ros2_control instalado (3.6):
# si Rolling publica una versión nueva, hay que actualizar el tag del curso.
V=$(dpkg-query -W -f='${Version}' ros-rolling-controller-manager 2>/dev/null | sed -E 's/-.*//' || true)
echo "ros2_control instalado: ${V:-ninguno}; tag del curso: $TAG"
if [ -n "$V" ] && [ "$V" != "$TAG" ]; then
  problema "ros2_control de Rolling va por la $V, pero el curso clona rqt_controller_manager en la $TAG: actualiza el tag en docs/fase3_avanzado/README.md, docs/fase3_avanzado/3_6_ros2_control.md y docs/chuleta_comandos.md"
fi
# Si aparece el binario de algo que hoy se clona, el curso podría pasar a
# instalarlo con rosdep (aviso, no error: lo clonado sigue funcionando).
for p in nav2-bringup slam-toolbox easynav navmap-core rqt-controller-manager; do
  c=$(apt-cache policy "ros-rolling-$p" 2>/dev/null | awk '/Candidate:/ {print $2}')
  if [ -n "$c" ] && [ "$c" != "(none)" ]; then
    aviso "Ya hay paquete binario ros-rolling-$p ($c): el curso podría instalarlo con rosdep en vez de clonarlo"
  else
    echo "ros-rolling-$p: sin binario (se sigue clonando)"
  fi
done
# El curso usa el repositorio ros2-testing porque el principal aún no publica
# Rolling para Resolute (aviso de la guía oficial, módulo 0). Cuando lo haga,
# se puede volver a ros2-apt-source.
N=$(python3 - <<'PY'
import gzip, urllib.request
url = 'http://packages.ros.org/ros2/ubuntu/dists/resolute/main/binary-amd64/Packages.gz'
try:
    data = gzip.decompress(urllib.request.urlopen(url, timeout=60).read()).decode()
    print(sum(1 for l in data.splitlines() if l.startswith('Package: ros-rolling-')))
except Exception:
    print(-1)
PY
)
echo "Paquetes ros-rolling-* para Resolute en el repositorio principal: $N"
if [ "$N" -gt 0 ]; then
  aviso "El repositorio principal de ROS ya publica $N paquetes de Rolling para Resolute: revisa si la guía oficial ha retirado el aviso de ros2-testing (docs/00_preparacion/README.md, 3.0.1)"
fi
fin_grupo

# --- 4. Compilación -----------------------------------------------------------
# --continue-on-error: si un paquete falla, se compila todo lo que no depende
# de él, para ver todos los fallos de una vez.
grupo "4a. colcon build de los stacks externos"
colcon build --symlink-install --parallel-workers "$WORKERS" --continue-on-error \
  --packages-up-to nav2_bringup nav2_simple_commander nav2_rviz_plugins slam_toolbox \
  easynav easynav_playground_kobuki easynav_nav2_bridge \
  --cmake-args -DBUILD_TESTING=OFF || true
fin_grupo
grupo "4b. colcon build del curso"
colcon build --symlink-install --parallel-workers "$WORKERS" --continue-on-error || true
fin_grupo
EXTERNOS=$(colcon list --base-paths src/externos --names-only)
mapfile -t CURSO < <(colcon list --names-only | grep -vxF -f <(echo "$EXTERNOS"))
# Paquetes que han compilado: los que terminan con rc 0 en events.log.
mapfile -t COMPILADOS < <(grep -oP "JobEnded: \{'identifier': '\K[^']+(?=', 'rc': 0\})" log/latest_build/events.log | sort -u)
mapfile -t CURSO_OK < <(printf '%s\n' "${CURSO[@]}" | grep -xF -f <(printf '%s\n' "${COMPILADOS[@]}"))
mapfile -t NO_COMPILAN < <(colcon list --names-only | grep -vxF -f <(printf '%s\n' "${COMPILADOS[@]}"))
if [ ${#NO_COMPILAN[@]} -gt 0 ]; then
  problema "No compilan ${#NO_COMPILAN[@]} paquetes (fallan o dependen de uno que falla): ${NO_COMPILAN[*]}"
fi

# --- 5. Sin avisos en los paquetes del curso ------------------------------------
grupo "5. Avisos de compilación en los paquetes del curso"
CON_AVISOS=()
for p in "${CURSO_OK[@]}"; do
  f=log/latest_build/$p/stderr.log
  if [ -s "$f" ]; then
    echo "--- $p"; cat "$f"; CON_AVISOS+=("$p")
  fi
done
echo "${#CURSO_OK[@]} paquetes del curso compilados y revisados; con avisos: ${#CON_AVISOS[@]}"
fin_grupo
if [ ${#CON_AVISOS[@]} -gt 0 ]; then
  problema "Avisos al compilar (posibles APIs obsoletas en Rolling): ${CON_AVISOS[*]}"
fi

# --- 6. Tests -------------------------------------------------------------------
grupo "6. colcon test"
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
