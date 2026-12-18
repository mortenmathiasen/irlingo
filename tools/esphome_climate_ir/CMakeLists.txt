# Builds esphome_climate_ir_capture, which records the codes of ESPHome's IR
# climate platforms (https://github.com/esphome/esphome, C++ under GPL-3.0)
# for ir2irlingo.py. ESPHome is not part of irlingo; point ESPHOME_DIR at a
# checkout of a release:
#   git clone --depth 1 --branch 2026.12.1 https://github.com/esphome/esphome.git
#   cmake -S tools/esphome_climate_ir -B build/esphome_climate_ir -DESPHOME_DIR=$PWD/esphome
#   cmake --build build/esphome_climate_ir
#
# ESPHome's own sources are compiled unchanged for its host platform: its
# core, the climate, remote_base and climate_ir components and the platforms.
# Only defines.h, which ESPHome generates for a device, is irlingo's; the
# sources are copied so that it replaces theirs.
cmake_minimum_required(VERSION 3.16)
project(esphome_climate_ir_capture LANGUAGES C CXX)

set(ESPHOME_DIR "" CACHE PATH "ESPHome checkout")
if(NOT EXISTS "${ESPHOME_DIR}/esphome/components/climate_ir/climate_ir.h")
  message(FATAL_ERROR "Set ESPHOME_DIR to an ESPHome checkout")
endif()

set(tree "${CMAKE_CURRENT_BINARY_DIR}/esphome-src")
file(REMOVE_RECURSE "${tree}")
file(COPY "${ESPHOME_DIR}/esphome" DESTINATION "${tree}" FILES_MATCHING PATTERN "*.h" PATTERN "*.cpp")
configure_file(defines.h "${tree}/esphome/core/defines.h" COPYONLY)
set(components "${tree}/esphome/components")

# The IR climate platforms, and the components they use
set(PLATFORMS
  airton ballu coolix daikin daikin_arc daikin_brc delonghi emmeti fujitsu_general friedrich gree
  hitachi_ac344 hitachi_ac424 islandaire midea_ir mistral_ir mitsubishi noblex panasonic_ir
  pd_pioneer_ir remko_ar715 samsung siemens_ira211 toshiba whynter)
file(GLOB sources "${tree}/esphome/core/*.cpp")
foreach(component binary_sensor climate climate_ir remote_base sensor switch select ${PLATFORMS})
  file(GLOB component_sources "${components}/${component}/*.cpp")
  list(APPEND sources ${component_sources})
endforeach()
# The host platform, without its main()
list(APPEND sources "${tree}/esphome/core/wake/wake_host.cpp" "${components}/host/hal.cpp" "${components}/host/helpers.cpp" "${components}/host/preferences.cpp")

add_executable(esphome_climate_ir_capture capture.cpp ${sources})
set_target_properties(esphome_climate_ir_capture PROPERTIES CXX_STANDARD 20 CXX_EXTENSIONS ON)
target_include_directories(esphome_climate_ir_capture PRIVATE "${tree}" "${components}")
# ESPHome sets the platform on the command line
target_compile_definitions(esphome_climate_ir_capture PRIVATE USE_HOST)
target_compile_options(esphome_climate_ir_capture PRIVATE -w)
