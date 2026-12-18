# Builds esphome_climate_ir_capture, which records the codes of ESPHome's IR
# climate platforms (https://github.com/esphome/esphome, C++ under GPL-3.0)
# for ir2irlingo.py. ESPHome is not part of irlingo; point ESPHOME_DIR at a
# checkout of a release:
#   git clone --depth 1 --branch 2026.12.1 https://github.com/esphome/esphome.git
#   cmake -S tools/esphome_climate_ir -B build/esphome_climate_ir -DESPHOME_DIR=$PWD/esphome
#   cmake --build build/esphome_climate_ir
#
# The platforms' own sources are compiled unchanged, against the stub headers
# in stub/, which stand in for ESPHome's core, climate and remote_base: a
# transmitter there records the marks and spaces instead of sending them.
cmake_minimum_required(VERSION 3.13)
project(esphome_climate_ir_capture LANGUAGES CXX)

set(ESPHOME_DIR "" CACHE PATH "ESPHome checkout")
set(components "${ESPHOME_DIR}/esphome/components")
if(NOT EXISTS "${components}/climate_ir/climate_ir.h")
  message(FATAL_ERROR "Set ESPHOME_DIR to an ESPHome checkout")
endif()

# The protocol sources include their header from their own directory, so they
# are copied next to the stubs, where that header is the stub's.
set(protocols "${CMAKE_CURRENT_BINARY_DIR}/protocols")
configure_file("${components}/remote_base/coolix_protocol.cpp" "${protocols}/coolix_protocol.cpp" COPYONLY)

add_executable(esphome_climate_ir_capture
  capture.cpp
  "${protocols}/coolix_protocol.cpp"
  "${components}/coolix/coolix.cpp"
  "${components}/delonghi/delonghi.cpp"
  "${components}/remko_ar715/remko_ar715.cpp")
set_target_properties(esphome_climate_ir_capture PROPERTIES CXX_STANDARD 20)
target_include_directories(esphome_climate_ir_capture PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/stub"
  "${CMAKE_CURRENT_SOURCE_DIR}/stub/esphome/components/remote_base"
  "${components}")
target_compile_options(esphome_climate_ir_capture PRIVATE -w)
