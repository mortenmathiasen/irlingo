#!/bin/sh
# Builds irlingo's ready-made firmware (firmware/*.yaml) with ESPHome and
# copies the images, named with the version, to DIR:
#   irlingo-tuya-ir-blaster-<version>.uf2      Kickstart's web page, ltchiptool
#   irlingo-tuya-ir-blaster-<version>.ug.bin   tuya-cloudcutter's custom firmware
#   irlingo-esp32-ir-<version>.factory.bin     a first install over USB
#   irlingo-esp32-ir-<version>.ota.bin         updates over Wi-Fi
# With --release, fails when a configuration's project version or package URL
# is not this version (CMakeLists.txt): the release commit sets them.
# usage: tools/build_firmware.sh [--release] DIR   (ESPHome must be installed)
set -eu

release=false
if [ "${1:-}" = "--release" ]; then
  release=true
  shift
fi
out=$(mkdir -p "${1:?usage: tools/build_firmware.sh [--release] DIR}" && cd "$1" && pwd)
root=$(cd "$(dirname "$0")/.." && pwd)
version=$(sed -n '/^project(/,/)/s/^ *VERSION \([0-9.]*\).*/\1/p' "$root/CMakeLists.txt")

for config in "$root"/firmware/*.yaml; do
  name=$(basename "$config" .yaml)
  if $release && { ! grep -q "^    version: \"$version\"$" "$config" ||
    ! grep -q "^  package_import_url: github://mortenmathiasen/irlingo/firmware/$name.yaml@v$version$" "$config"; }; then
    echo "error: $config must have version \"$version\" and its package URL at v$version" >&2
    exit 1
  fi
  esphome compile "$config"
done

build="$root/firmware/.esphome/build"
cp "$build/ir-blaster/.pioenvs/ir-blaster/firmware.uf2" "$out/irlingo-tuya-ir-blaster-$version.uf2"
cp "$build/ir-blaster/.pioenvs/ir-blaster/image_bk7231n_app.ota.ug.bin" "$out/irlingo-tuya-ir-blaster-$version.ug.bin"
cp "$build/ir-esp32/build/firmware.factory.bin" "$out/irlingo-esp32-ir-$version.factory.bin"
cp "$build/ir-esp32/build/firmware.ota.bin" "$out/irlingo-esp32-ir-$version.ota.bin"
ls -l "$out"
