# Builds irremoteesp8266_capture, which records the codes of IRremoteESP8266's
# air conditioners (https://github.com/crankyoldgit/IRremoteESP8266,
# LGPL-2.1) for ir2irlingo.py. The library is not part of irlingo; point
# IRREMOTEESP8266_DIR at a checkout of a release:
#   git clone --depth 1 --branch v2.9.0 https://github.com/crankyoldgit/IRremoteESP8266.git
#   cmake -S tools/irremoteesp8266 -B build/irremoteesp8266 -DIRREMOTEESP8266_DIR=$PWD/IRremoteESP8266
#   cmake --build build/irremoteesp8266
#
# The library's sources are compiled unchanged, with UNIT_TEST as its own
# tests are: its classes then send through IRsendTest, which irlingo's
# IRsend_test.h here records instead of its test/IRsend_test.h.
cmake_minimum_required(VERSION 3.13)
project(irremoteesp8266_capture LANGUAGES CXX)

set(IRREMOTEESP8266_DIR "" CACHE PATH "IRremoteESP8266 checkout")
if(NOT EXISTS "${IRREMOTEESP8266_DIR}/src/IRac.cpp")
  message(FATAL_ERROR "Set IRREMOTEESP8266_DIR to an IRremoteESP8266 checkout")
endif()

file(GLOB sources ${IRREMOTEESP8266_DIR}/src/*.cpp)
add_executable(irremoteesp8266_capture capture.cpp ${sources})
set_target_properties(irremoteesp8266_capture PROPERTIES CXX_STANDARD 17)
target_compile_definitions(irremoteesp8266_capture PRIVATE UNIT_TEST _IR_LOCALE_=en-AU)
# irlingo's IRsend_test.h, then the library
target_include_directories(irremoteesp8266_capture PRIVATE ${CMAKE_CURRENT_SOURCE_DIR} ${IRREMOTEESP8266_DIR}/src)
target_compile_options(irremoteesp8266_capture PRIVATE -w)
