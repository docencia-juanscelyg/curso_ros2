#!/usr/bin/env bash
# make_dataset.sh — Prepara un bag para publicarlo como dataset (solución del
# ejercicio 3 del módulo 3.10).
#
# Uso:
#   ./make_dataset.sh <bag_original> <segundos_a_recortar> <nombre_salida>
#   ./make_dataset.sh dataset_raw 5 curso_world_drive_v1
#
# Qué hace (solo con ros2 bag convert, sin programar nada):
#   1. Extrae /tf_static del bag original a un bag auxiliar.
#   2. Fusiona ese /tf_static con el bag original recortado (sin los primeros
#      <segundos> s), comprime con zstd (perfil zstd_small de MCAP) y añade
#      metadatos propios (custom_data) a metadata.yaml.
#   3. Calcula las sumas SHA-256 de los archivos, para que quien lo descargue
#      compruebe que está íntegro.
#
# ERROR TÍPICO (por eso existe el paso 1): recortar por tiempo con start_time_ns
# descarta /tf_static, que se publica UNA sola vez al principio. El dataset
# recortado no tendría las transformaciones fijas del robot y nadie podría
# pasar el láser al frame base_link.
set -euo pipefail

if [ $# -ne 3 ]; then
  echo "Uso: $0 <bag_original> <segundos_a_recortar> <nombre_salida>" >&2
  exit 1
fi
RAW=$1
TRIM_S=$2
OUT=$3
HERE=$(cd "$(dirname "$0")" && pwd)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# Inicio del bag (ns desde epoch) leído de su metadata.yaml, más el recorte.
START_NS=$(python3 -I -c "
import sys, yaml
info = yaml.safe_load(open(sys.argv[1]))['rosbag2_bagfile_information']
print(info['starting_time']['nanoseconds_since_epoch'] + int(float(sys.argv[2]) * 1e9))
" "$RAW/metadata.yaml" "$TRIM_S")

# 1) Solo /tf_static, sin recortar.
sed "s|uri: tf_static_only|uri: $TMP/tf_static_only|" "$HERE/step1_tf_static.yaml" > "$TMP/step1.yaml"
ros2 bag convert -i "$RAW" -o "$TMP/step1.yaml"

# 2) /tf_static + bag recortado -> dataset comprimido con metadatos.
cat > "$TMP/step2_input.yaml" <<YAML
input_bags:
- uri: $TMP/tf_static_only
  storage_id: mcap
- uri: $RAW
  storage_id: mcap
  start_time_ns: $START_NS
YAML
sed "s|uri: curso_world_drive_v1|uri: $OUT|" "$HERE/publish_output.yaml" > "$TMP/step2_output.yaml"
ros2 bag convert --input-options "$TMP/step2_input.yaml" -o "$TMP/step2_output.yaml"

# 3) Integridad y ficha del dataset.
(cd "$OUT" && sha256sum ./*.mcap metadata.yaml > SHA256SUMS)
cp "$HERE/DATASET_CARD.md" "$OUT/README.md"
ros2 bag info "$OUT"
echo "Dataset listo en $OUT (completa $OUT/README.md antes de publicarlo)"
