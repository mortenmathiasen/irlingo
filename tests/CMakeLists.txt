set(FIXTURE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/fixtures)

function(irlingo_test_executable name)
  add_executable(${name} ${name}.c)
  target_link_libraries(${name} PRIVATE irlingo_linux)
  target_compile_definitions(${name} PRIVATE
    FIXTURE_DIR="${FIXTURE_DIR}"
    PROJECT_DIR="${PROJECT_SOURCE_DIR}")
  if(IRLINGO_STATIC)
    target_link_options(${name} PRIVATE -static)
  endif()
endfunction()

function(irlingo_unit_test name)
  irlingo_test_executable(${name})
  add_test(NAME unit.${name} COMMAND ${name})
endfunction()

# Backend independent units
irlingo_unit_test(test_log)
irlingo_unit_test(test_config)
irlingo_unit_test(test_checksum)
irlingo_unit_test(test_pulses)
irlingo_unit_test(test_remote_lookup)
irlingo_unit_test(test_state)

# Every key of every remote, and the test vectors of remotes that have them
irlingo_test_executable(test_remotes)
add_test(NAME remotes.all
  COMMAND test_remotes --known-failures ${CMAKE_CURRENT_SOURCE_DIR}/known_failures.txt
          ${PROJECT_SOURCE_DIR}/conf/remotes)

# The kernel IR driver
irlingo_unit_test(test_lirc)
irlingo_unit_test(test_lirc_device)
target_link_options(test_lirc_device PRIVATE
  -Wl,--wrap=ioctl -Wl,--wrap=__ioctl_time64 -Wl,--wrap=write)
irlingo_unit_test(test_receiver)
target_link_libraries(test_receiver PRIVATE m)
target_link_options(test_receiver PRIVATE -Wl,--wrap=ioctl -Wl,--wrap=__ioctl_time64)

# Command line tests of the irlingo executable
string(REPLACE ";" "~~" IRLINGO_EMULATOR "${CMAKE_CROSSCOMPILING_EMULATOR}")
set(HVAC ${PROJECT_SOURCE_DIR}/conf/remotes/panasonic/hvac_panasonic.json)

# irlingo_cli_test(name [EXIT 0|nonzero|any] [WORKDIR dir] [PROG program]
#               [TARGET target] [STATE dir] [ARGS ...] [MATCH regex...]
#               [NOMATCH regex...] [FIXTURES ...] [ENV NAME=VALUE...])
# PROG is a script run on the build machine, TARGET an executable built here
# (irlingo by default), run with the cross compiling emulator if there is one.
# Each test keeps toggle states in its own directory (STATE) instead of the
# user's. ENV sets more environment variables.
function(irlingo_cli_test name)
  cmake_parse_arguments(T "" "EXIT;WORKDIR;PROG;TARGET;STATE" "ARGS;MATCH;NOMATCH;FIXTURES;ENV" ${ARGN})
  if(NOT T_STATE)
    set(T_STATE ${CMAKE_CURRENT_BINARY_DIR}/state/${name})
  endif()
  if(NOT T_WORKDIR)
    set(T_WORKDIR ${CMAKE_CURRENT_BINARY_DIR})
  endif()
  set(emulator ${IRLINGO_EMULATOR})
  if(T_PROG)
    set(emulator "")   # scripts run on the build machine
  elseif(T_TARGET)
    set(T_PROG $<TARGET_FILE:${T_TARGET}>)
  else()
    set(T_PROG $<TARGET_FILE:irlingo>)
  endif()
  string(REPLACE ";" "~~" args "${T_ARGS}")
  string(REPLACE ";" "~~" match "${T_MATCH}")
  string(REPLACE ";" "~~" nomatch "${T_NOMATCH}")
  add_test(NAME cli.${name}
    COMMAND ${CMAKE_COMMAND}
      -DPROG=${T_PROG}
      -DEMULATOR=${emulator}
      -DARGS=${args}
      -DWORKDIR=${T_WORKDIR}
      -DEXIT=${T_EXIT}
      -DMATCH=${match}
      -DNOMATCH=${nomatch}
      -P ${CMAKE_CURRENT_SOURCE_DIR}/run_cli.cmake)
  set_tests_properties(cli.${name} PROPERTIES ENVIRONMENT
    "IRLINGO_STATE_DIR=${T_STATE};XDG_CONFIG_HOME=${CMAKE_CURRENT_BINARY_DIR}/config/${name};${T_ENV}")
  if(T_FIXTURES)
    set_tests_properties(cli.${name} PROPERTIES FIXTURES_REQUIRED "${T_FIXTURES}")
  endif()
endfunction()

irlingo_cli_test(no_arguments EXIT nonzero
  MATCH "Missing configfile setting" "usage:")
irlingo_cli_test(help_lists_local_remotes EXIT nonzero
  WORKDIR ${FIXTURE_DIR}
  ARGS --help
  MATCH "Available remotes in .*/fixtures/conf/remotes/|remotes available in .*/fixtures/conf/remotes/")
irlingo_cli_test(help_counts_many_remotes EXIT nonzero
  WORKDIR ${PROJECT_SOURCE_DIR}
  ARGS --help
  MATCH "[0-9]+ remotes available in .*/conf/remotes/, .*/irlingo/remotes/ and .*--list")
irlingo_cli_test(list_remotes EXIT 0
  WORKDIR ${PROJECT_SOURCE_DIR}
  ARGS --list
  MATCH "\npanasonic/hvac_panasonic\n" "\nsony/RM-ED011\n")
irlingo_cli_test(list_fixture_remotes EXIT 0
  WORKDIR ${FIXTURE_DIR}
  ARGS -l
  MATCH "brand1/dup\nbrand1/only\nbrand2/dup\n")
irlingo_cli_test(ambiguous_remote EXIT nonzero
  WORKDIR ${FIXTURE_DIR}
  ARGS --remote dup --help
  MATCH "Remote 'dup' is ambiguous, use one of:" "    brand1/dup" "    brand2/dup")
irlingo_cli_test(remote_by_full_name EXIT nonzero
  WORKDIR ${FIXTURE_DIR}
  ARGS --remote brand2/dup --help
  MATCH "Features in config file .*/fixtures/conf/remotes/brand2/dup.json")
irlingo_cli_test(invalid_checksum EXIT nonzero
  ARGS --remote ${FIXTURE_DIR}/bad_checksum.json --feature power=ON
  MATCH "Invalid checksum in .*/bad_checksum.json")
irlingo_cli_test(converted_remote_help EXIT nonzero
  WORKDIR ${PROJECT_SOURCE_DIR}
  ARGS --remote sony/RM-ED011 --help
  MATCH "key:" "KEY_POWER")
irlingo_cli_test(remote_help EXIT nonzero
  ARGS --remote ${HVAC} --help
  MATCH "Features in config file" "temperature:" "leftright:" "VERYRIGHT")
irlingo_cli_test(remote_by_name EXIT nonzero
  WORKDIR ${PROJECT_SOURCE_DIR}
  ARGS -r hvac_panasonic -h
  MATCH "Features in config file .*/conf/remotes/panasonic/hvac_panasonic.json")
irlingo_cli_test(second_remote_ignored EXIT nonzero
  ARGS --remote ${HVAC} --remote ${FIXTURE_DIR}/simple.json --help
  MATCH "Features in config file .*/hvac_panasonic.json" "temperature:")
irlingo_cli_test(invalid_remote_file EXIT nonzero
  ARGS --remote ${FIXTURE_DIR}/invalid.json
  MATCH "Cannot load remote '.*/invalid.json'")
irlingo_cli_test(unknown_remote EXIT nonzero
  ARGS --remote no_such_remote
  MATCH "Cannot find remote 'no_such_remote'")
irlingo_cli_test(feature_before_remote EXIT nonzero
  ARGS --feature temperature=21
  MATCH "Missing configfile before feature parameter")
irlingo_cli_test(unknown_feature_value EXIT nonzero
  ARGS --remote ${HVAC} --feature temperature=99
  MATCH "Feature 'temperature'='99' does not match configuration file")
irlingo_cli_test(malformed_feature EXIT nonzero
  ARGS --remote ${HVAC} --feature temperature
  MATCH "Feature must be given as NAME=VALUE")
irlingo_cli_test(unknown_option EXIT nonzero
  ARGS --bogus
  MATCH "Unknown argument")

# Full run up to the transmitter, pointing the lirc backend at a device that
# does not exist, so nothing is sent even on a Pi.
set(NO_DEVICE /nonexistent/irlingo-test/lirc0)
if(NOT CMAKE_VERSION VERSION_LESS 3.19)
  file(READ ${HVAC} hvac_json)
  string(JSON outcome GET "${hvac_json}" tests 0 outcome)

  irlingo_cli_test(transmit_hvac_panasonic EXIT nonzero
    ARGS --remote ${HVAC} --transmitter ${NO_DEVICE}
         --feature temperature=21 --feature mode=AUTO --feature option=AUTO
         --feature fan=AUTO --feature updown=AUTO --feature leftright=AUTO
         --verbose DEBUG
    MATCH "Transmitting: ${outcome}" "Cannot open ${NO_DEVICE}"
    NOMATCH "deprecated")

  # Options override the fan speed even when the fan is given later, and
  # repeating features more often than there are features is fine
  string(JSON outcome GET "${hvac_json}" tests 17 outcome)
  irlingo_cli_test(transmit_option_overrides_fan EXIT nonzero
    ARGS --remote ${HVAC} -t ${NO_DEVICE}
         --feature temperature=30 --feature temperature=21 --feature mode=COOL
         --feature mode=AUTO --feature option=QUIET --feature fan=FAST
         --feature fan=AUTO --feature updown=AUTO --feature leftright=AUTO
         --verbose DEBUG
    MATCH "Transmitting: ${outcome}")

  # A remote converted from LIRC
  set(SONY ${PROJECT_SOURCE_DIR}/conf/remotes/sony/RM-ED011.json)
  file(READ ${SONY} sony_json)
  string(JSON code GET "${sony_json}" features key KEY_POWER)
  irlingo_cli_test(transmit_converted_remote EXIT nonzero
    ARGS --remote ${SONY} --transmitter ${NO_DEVICE}
         --feature key=KEY_POWER --verbose DEBUG
    MATCH "Transmitting: ${code}" "Cannot open ${NO_DEVICE}")

  # IRLINGO_TRANSMITTER sets the transmitter for the installation, and
  # --transmitter wins over it
  irlingo_cli_test(transmitter_from_environment EXIT nonzero
    ENV IRLINGO_TRANSMITTER=/nonexistent/irlingo-env/lirc3
    ARGS --remote ${SONY} --feature key=KEY_POWER
    MATCH "Cannot open /nonexistent/irlingo-env/lirc3")
  irlingo_cli_test(transmitter_option_wins EXIT nonzero
    ENV IRLINGO_TRANSMITTER=/nonexistent/irlingo-env/lirc3
    ARGS --remote ${SONY} --transmitter ${NO_DEVICE} --feature key=KEY_POWER
    MATCH "Cannot open ${NO_DEVICE}")

  # A pin is no transmitter for the lirc backend
  irlingo_cli_test(transmitter_pin_for_lirc EXIT nonzero
    ARGS --remote ${SONY} --transmitter 17 --feature key=KEY_POWER
    MATCH "--transmitter takes a LIRC device" "gpio-ir-tx overlay")

  # A remote file with "transmitter" is ignored since 4.0, with a warning
  string(JSON sony_json SET "${sony_json}" transmitter "{\"device\": \"/nonexistent/irlingo-old/lirc0\"}")
  file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/remotes/old-transmitter.json "${sony_json}")
  irlingo_cli_test(transmitter_in_remote_ignored EXIT nonzero
    ENV IRLINGO_TRANSMITTER=${NO_DEVICE}
    ARGS --remote ${CMAKE_CURRENT_BINARY_DIR}/remotes/old-transmitter.json --feature key=KEY_POWER
    MATCH "\"transmitter\" in .*old-transmitter.json is ignored since irlingo 4.0" "Cannot open ${NO_DEVICE}"
    NOMATCH "irlingo-old")
endif()

# Toggle bits: the state file decides which code is sent, and a failed
# transmission (the device does not exist) leaves the state unchanged
get_filename_component(toggle_remote ${FIXTURE_DIR}/toggle.json REALPATH)
set(toggled_state ${CMAKE_CURRENT_BINARY_DIR}/state/toggled)
file(WRITE ${toggled_state}/toggle-state "1 /other/remote.json\n1 ${toggle_remote}\n")
irlingo_cli_test(toggle_first_press EXIT nonzero
  ARGS --remote ${toggle_remote} --transmitter ${NO_DEVICE} --feature key=KEY_POWER --verbose DEBUG
  MATCH "Toggle state 0" "Transmitting: AAAA")
irlingo_cli_test(toggle_second_press EXIT nonzero STATE ${toggled_state}
  ARGS --remote ${toggle_remote} --transmitter ${NO_DEVICE} --feature key=KEY_POWER --verbose DEBUG
  MATCH "Toggle state 1 from .*/state/toggled/toggle-state" "Transmitting: BAAA")
irlingo_cli_test(toggle_state_kept_after_failure EXIT nonzero STATE ${toggled_state}
  ARGS --remote ${toggle_remote} --transmitter ${NO_DEVICE} --feature key=KEY_POWER --verbose DEBUG
  MATCH "Toggle state 1" "Transmitting: BAAA")
set_tests_properties(cli.toggle_state_kept_after_failure PROPERTIES
  DEPENDS cli.toggle_second_press)

# Complete runs with a simulated kernel driver: every successful press
# flips the toggle state
add_executable(irlingo_fake_lirc ${PROJECT_SOURCE_DIR}/src/irlingo.c fake_lirc_driver.c)
target_link_libraries(irlingo_fake_lirc PRIVATE irlingo_linux)
target_link_options(irlingo_fake_lirc PRIVATE -Wl,--wrap=ioctl -Wl,--wrap=__ioctl_time64)
if(IRLINGO_STATIC)
  target_link_options(irlingo_fake_lirc PRIVATE -static)
endif()
configure_file(${FIXTURE_DIR}/toggle.json ${CMAKE_CURRENT_BINARY_DIR}/remotes/fake/toggle.json COPYONLY)
set(fake_remote ${CMAKE_CURRENT_BINARY_DIR}/remotes/fake/toggle.json)
set(fake_device ${CMAKE_CURRENT_BINARY_DIR}/fake-lirc0)
set(fake_state ${CMAKE_CURRENT_BINARY_DIR}/state/fake)
add_test(NAME toggle.clean COMMAND ${CMAKE_COMMAND} -E rm -rf ${fake_state})
add_test(NAME toggle.device COMMAND ${CMAKE_COMMAND} -E touch ${CMAKE_CURRENT_BINARY_DIR}/fake-lirc0)
set_tests_properties(toggle.clean toggle.device PROPERTIES FIXTURES_SETUP toggle_presses)
set(previous "")
foreach(press 1 2 3)
  if(press EQUAL 2)
    set(code "BAAA")
  else()
    set(code "AAAA")
  endif()
  irlingo_cli_test(toggle_press_${press} EXIT 0 TARGET irlingo_fake_lirc STATE ${fake_state}
    FIXTURES toggle_presses
    ARGS --remote ${fake_remote} --transmitter ${fake_device} --feature key=KEY_POWER --verbose DEBUG
    MATCH "Transmitting: ${code}")
  if(previous)
    set_tests_properties(cli.toggle_press_${press} PROPERTIES DEPENDS ${previous})
  endif()
  set(previous cli.toggle_press_${press})
endforeach()
# The state belongs to the remote, not the key
irlingo_cli_test(toggle_press_other_key EXIT 0 TARGET irlingo_fake_lirc STATE ${fake_state}
  FIXTURES toggle_presses
  ARGS --remote ${fake_remote} --transmitter ${fake_device} --feature key=KEY_MUTE --verbose DEBUG
  MATCH "Toggle state 1" "Transmitting: ABBB")
set_tests_properties(cli.toggle_press_other_key PROPERTIES DEPENDS ${previous})

# --send-raw sends any code, without a remote
set(raw_device ${CMAKE_CURRENT_BINARY_DIR}/fake-raw-lirc0)
add_test(NAME send_raw.device COMMAND ${CMAKE_COMMAND} -E touch ${raw_device})
set_tests_properties(send_raw.device PROPERTIES FIXTURES_SETUP send_raw)
irlingo_cli_test(send_raw EXIT 0 TARGET irlingo_fake_lirc FIXTURES send_raw
  ARGS --send-raw 38000 9000,-4500,560,-560,560,-1690 --transmitter ${raw_device} --verbose DEBUG
  MATCH "Transmitting 5 durations at 38000 Hz" "Transmit pulses on .*fake-raw-lirc0")
irlingo_cli_test(send_raw_from_environment EXIT nonzero
  ENV IRLINGO_TRANSMITTER=/nonexistent/irlingo-env/lirc3
  ARGS --send-raw 38000 9000,4500,560
  MATCH "Cannot open /nonexistent/irlingo-env/lirc3")
irlingo_cli_test(send_raw_bad_frequency EXIT nonzero
  ARGS --send-raw 38k 9000,-4500,560
  MATCH "--send-raw takes the carrier frequency in Hz, 1000 to 1000000, not '38k'")
irlingo_cli_test(send_raw_no_durations EXIT nonzero
  ARGS --send-raw 38000
  MATCH "--send-raw needs the durations after the frequency")
irlingo_cli_test(send_raw_bad_durations EXIT nonzero
  ARGS --send-raw 38000 9000,x,560
  MATCH "--send-raw takes durations in microseconds separated by commas")
irlingo_cli_test(send_raw_empty_durations EXIT nonzero
  ARGS --send-raw 38000 ,
  MATCH "--send-raw needs at least one duration")

# --receive prints the codes received as JSON lines, with the carrier of a
# TSMP learning receiver
irlingo_test_executable(make_mode2)
set(ordinary_receiver ${CMAKE_CURRENT_BINARY_DIR}/fake-receiver-ordinary)
set(learning_receiver ${CMAKE_CURRENT_BINARY_DIR}/fake-receiver-learning)
add_test(NAME receive.devices COMMAND make_mode2 ${ordinary_receiver} ${learning_receiver})
set_tests_properties(receive.devices PROPERTIES FIXTURES_SETUP receive)
set(nec_timings "9000, -4500, 560, -560, 560, -1690, 560, -560, 560, -1690, 560, -560, 560")
irlingo_cli_test(receive EXIT 0 TARGET irlingo_fake_lirc FIXTURES receive
  ARGS --receive --receiver ${ordinary_receiver}
  MATCH "Receiving from .*fake-receiver-ordinary;" "{\"timings\": \\[${nec_timings}\\]}\n"
  NOMATCH "measured")
irlingo_cli_test(receive_with_carrier EXIT 0 TARGET irlingo_fake_lirc FIXTURES receive
  ARGS --receive --receiver ${ordinary_receiver} --carrier ${learning_receiver}
  MATCH "fake-receiver-learning \\(carrier\\)"
        "{\"timings\": \\[${nec_timings}\\], \"measured_frequency\": 3[78][0-9][0-9][0-9], \"measured_dutycycle\": 0.3[0-9]}")
irlingo_cli_test(receive_learning_only EXIT 0 TARGET irlingo_fake_lirc FIXTURES receive
  ARGS --receive --receiver ${learning_receiver}
  MATCH "{\"timings\": \\[[89][0-9][0-9][0-9], -4[0-9]+, 5[0-9][0-9], .*\"measured_frequency\": 3[78][0-9][0-9][0-9]")
irlingo_cli_test(receive_same_device_twice EXIT 0 TARGET irlingo_fake_lirc FIXTURES receive
  ARGS --receive --receiver ${learning_receiver} --carrier ${learning_receiver}
  MATCH "Receiving from .*fake-receiver-learning \\(carrier\\);" "measured_frequency")
irlingo_cli_test(receive_no_device EXIT nonzero
  ARGS --receive --receiver /nonexistent/irlingo-test/lirc1
  MATCH "Cannot open /nonexistent/irlingo-test/lirc1" "dtoverlay=gpio-ir,gpio_pin=18")

irlingo_cli_test(no_toggle_state_without_toggle EXIT nonzero
  ARGS --remote ${HVAC} --feature temperature=21 --verbose DEBUG
  NOMATCH "Toggle state")

# Remotes recorded with irlingo --record are found in ~/.config/irlingo/remotes/
configure_file(${FIXTURE_DIR}/simple.json ${CMAKE_CURRENT_BINARY_DIR}/config/recorded_remote_found/irlingo/remotes/acme/recorded.json
  COPYONLY)
irlingo_cli_test(recorded_remote_found EXIT nonzero
  ARGS --remote acme/recorded --help
  MATCH "Features in config file .*/config/recorded_remote_found/irlingo/remotes/acme/recorded.json")

irlingo_cli_test(version EXIT 0 ARGS --version MATCH "^irlingo ${PROJECT_VERSION}\n$")

# --ssh, the forced command of Home Assistant's SSH key, runs only irlingo's
# own --version, --send-raw and --receive
if(NOT CMAKE_CROSSCOMPILING)
  irlingo_cli_test(ssh_version EXIT 0
    ENV "SSH_ORIGINAL_COMMAND=irlingo --version" ARGS --ssh MATCH "^irlingo ${PROJECT_VERSION}\n$")
  irlingo_cli_test(ssh_send_raw EXIT nonzero
    ENV "SSH_ORIGINAL_COMMAND=irlingo --send-raw 38000 9000,-4500,560 --transmitter /dev/lirc97"
    ARGS --ssh MATCH "Cannot open /dev/lirc97")
  irlingo_cli_test(ssh_receive EXIT nonzero
    ENV "SSH_ORIGINAL_COMMAND=irlingo --receive --receiver /dev/lirc98 --carrier /dev/lirc99"
    ARGS --ssh MATCH "Cannot open /dev/lirc98")
  foreach(refused "rm -rf /" "irlingo --remote sony/RM-ED011" "irlingo --receive --receiver /etc/passwd"
                  "irlingo --send-raw 38000 9000&ls" "irlingo --send-raw 38000 1 --transmitter /tmp/x"
                  "irlingo --version --version" "irlingo --receive --receiver" "irlingo" "irlingo --receive --carrier /dev/lirc1x"
                  "irlingo 1 2 3 4 5 6 7 8 9")
    string(MAKE_C_IDENTIFIER "${refused}" id)
    irlingo_cli_test(ssh_refuses_${id} EXIT nonzero
      ENV "SSH_ORIGINAL_COMMAND=${refused}" ARGS --ssh MATCH "irlingo --ssh: not allowed")
  endforeach()
  irlingo_cli_test(ssh_without_command EXIT nonzero ARGS --ssh MATCH "from SSH_ORIGINAL_COMMAND")
endif()

# --record, --identify, --share and --fingerprint are handed over to tools/irlingo_cli.py,
# which runs on the build machine
if(NOT CMAKE_CROSSCOMPILING)
  irlingo_cli_test(share_hands_over EXIT nonzero
    ENV IRLINGO_HELPER=${PROJECT_SOURCE_DIR}/tools/irlingo_cli.py
    ARGS --share acme/none
    MATCH "irlingo: acme/none was not recorded with irlingo --record")
  irlingo_cli_test(record_hands_over EXIT nonzero
    ENV IRLINGO_HELPER=${PROJECT_SOURCE_DIR}/tools/irlingo_cli.py
    ARGS --record acme/x
    MATCH "--record needs the keys or settings to record")
  # the fingerprint of --serve's certificate, made by openssl the first time
  irlingo_cli_test(fingerprint_hands_over EXIT 0
    ENV IRLINGO_HELPER=${PROJECT_SOURCE_DIR}/tools/irlingo_cli.py
    ARGS --fingerprint --token-file ${CMAKE_CURRENT_BINARY_DIR}/state/fingerprint_hands_over/token
    MATCH "([0-9A-F][0-9A-F]:)+[0-9A-F][0-9A-F]")
  # the emitters and receivers of other devices
  irlingo_cli_test(devices_hand_over EXIT 0
    ENV IRLINGO_HELPER=${PROJECT_SOURCE_DIR}/tools/irlingo_cli.py
    ARGS --devices
    MATCH "No devices yet")
  irlingo_cli_test(device_hands_over EXIT nonzero
    ENV IRLINGO_HELPER=${PROJECT_SOURCE_DIR}/tools/irlingo_cli.py
    ARGS -d stue --send-raw 38000 9000
    MATCH "no device named 'stue'")
  irlingo_cli_test(helper_missing EXIT nonzero
    ENV IRLINGO_HELPER=/nonexistent/irlingo_cli.py
    ARGS --identify
    MATCH "irlingo_cli.py")
endif()

# irlingo-remotes: install and remove remotes from the remotes archive
set(ARCHIVE ${PROJECT_BINARY_DIR}/irlingo-remotes-${PROJECT_VERSION}.tar.gz)
set(INSTALLED ${CMAKE_CURRENT_BINARY_DIR}/installed-remotes)
add_test(NAME remotes_archive.build
  COMMAND ${CMAKE_COMMAND} --build ${PROJECT_BINARY_DIR} --target remotes_archive)
add_test(NAME remotes_archive.clean COMMAND ${CMAKE_COMMAND} -E rm -rf ${INSTALLED})
set_tests_properties(remotes_archive.build remotes_archive.clean
  PROPERTIES FIXTURES_SETUP remotes_archive)
set(TOOL ${PROJECT_BINARY_DIR}/irlingo-remotes)
set(TOOL_OPTIONS --archive ${ARCHIVE} --dir ${INSTALLED})
irlingo_cli_test(irlingo_remotes_available EXIT 0 PROG ${TOOL} FIXTURES remotes_archive
  ARGS ${TOOL_OPTIONS} available RM-ED
  MATCH "sony/RM-ED011" NOMATCH "panasonic/hvac_panasonic")
irlingo_cli_test(irlingo_remotes_add EXIT 0 PROG ${TOOL} FIXTURES remotes_archive
  ARGS ${TOOL_OPTIONS} add panasonic/hvac_panasonic sony "lg/AKB*"
  MATCH "Installed [0-9]+ remotes in .*/installed-remotes")
irlingo_cli_test(irlingo_remotes_unknown EXIT nonzero PROG ${TOOL} FIXTURES remotes_archive
  ARGS ${TOOL_OPTIONS} add no_such_manufacturer
  MATCH "no remote matches 'no_such_manufacturer'")
irlingo_cli_test(irlingo_remotes_installed EXIT 0 PROG ${TOOL} FIXTURES remotes_archive
  ARGS ${TOOL_OPTIONS} installed
  MATCH "\npanasonic/hvac_panasonic\n" "\nsony/RM-ED011\n" "\nlg/AKB[^\n]*\n"
  NOMATCH "\nsamsung/")
irlingo_cli_test(irlingo_remotes_remove EXIT 0 PROG ${TOOL} FIXTURES remotes_archive
  ARGS ${TOOL_OPTIONS} remove sony
  MATCH "Removed [0-9]+ remotes")
irlingo_cli_test(irlingo_remotes_installed_after_remove EXIT 0 PROG ${TOOL} FIXTURES remotes_archive
  ARGS ${TOOL_OPTIONS} installed
  MATCH "panasonic/hvac_panasonic" NOMATCH "sony/")
set_tests_properties(cli.irlingo_remotes_installed PROPERTIES DEPENDS cli.irlingo_remotes_add)
set_tests_properties(cli.irlingo_remotes_remove PROPERTIES DEPENDS cli.irlingo_remotes_installed)
set_tests_properties(cli.irlingo_remotes_installed_after_remove PROPERTIES DEPENDS cli.irlingo_remotes_remove)

# The LIRC converter, when Python is available
find_package(Python3 COMPONENTS Interpreter)
if(Python3_FOUND)
  set(CONVERTER ${PROJECT_SOURCE_DIR}/tools/lirc2irlingo.py)
  set(PYTHON ${Python3_EXECUTABLE})
  if(IRLINGO_COVERAGE)
    execute_process(COMMAND ${Python3_EXECUTABLE} -c "import coverage"
      RESULT_VARIABLE no_coverage OUTPUT_QUIET ERROR_QUIET)
    if(no_coverage EQUAL 0)
      set(PYTHON ${Python3_EXECUTABLE} -m coverage run --parallel-mode
        --data-file=${PROJECT_BINARY_DIR}/python.coverage
        --include=${PROJECT_SOURCE_DIR}/tools/*)
    endif()
  endif()
  string(REPLACE ";" "~~" PYTHON_ARGS "${PYTHON}")
  file(GLOB lirc_fixtures ${CMAKE_CURRENT_SOURCE_DIR}/lirc/*.simsend)
  foreach(expected IN LISTS lirc_fixtures)
    get_filename_component(name ${expected} NAME_WE)
    # The .simsend files are what LIRC 0.10.2's irsimsend -c 2 writes
    add_test(NAME converter.simsend.${name}
      COMMAND ${CMAKE_COMMAND} -DPYTHON=${PYTHON_ARGS} -DCONVERTER=${CONVERTER}
        -DCONFIG=${CMAKE_CURRENT_SOURCE_DIR}/lirc/${name}.lircd.conf -DEXPECTED=${expected}
        -P ${CMAKE_CURRENT_SOURCE_DIR}/run_simsend.cmake)
  endforeach()
  set(CONVERTED ${CMAKE_CURRENT_BINARY_DIR}/converted)
  add_test(NAME converter.convert
    COMMAND ${PYTHON} ${CONVERTER} convert -o ${CONVERTED} ${CMAKE_CURRENT_SOURCE_DIR}/lirc)
  set_tests_properties(converter.convert PROPERTIES
    FIXTURES_SETUP converted
    PASS_REGULAR_EXPRESSION "5 remotes converted, 2 skipped")
  add_test(NAME converter.remotes COMMAND test_remotes ${CONVERTED})
  set_tests_properties(converter.remotes PROPERTIES FIXTURES_REQUIRED converted)
  add_test(NAME converter.unit
    COMMAND ${PYTHON} -m unittest -v test_lirc2irlingo
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  set_tests_properties(converter.unit PROPERTIES
    ENVIRONMENT PYTHONPATH=${PROJECT_SOURCE_DIR}/tools)
  add_test(NAME ir2irlingo.unit
    COMMAND ${PYTHON} -m unittest -v test_ir2irlingo
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  set_tests_properties(ir2irlingo.unit PROPERTIES
    ENVIRONMENT PYTHONPATH=${PROJECT_SOURCE_DIR}/tools)
  add_test(NAME ircapture.unit
    COMMAND ${PYTHON} -m unittest -v test_ircapture
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  set_tests_properties(ircapture.unit PROPERTIES
    ENVIRONMENT PYTHONPATH=${PROJECT_SOURCE_DIR}/tools)
  # irlingo --record, --identify and --share
  add_test(NAME irlingo_cli.unit
    COMMAND ${PYTHON} -m unittest -v test_irlingo_cli
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  set_tests_properties(irlingo_cli.unit PROPERTIES
    ENVIRONMENT PYTHONPATH=${PROJECT_SOURCE_DIR}/tools)
  # the emitters and receivers of other devices (irlingo --device)
  add_test(NAME irlingo_net.unit
    COMMAND ${PYTHON} -m unittest -v test_irlingo_net
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  set_tests_properties(irlingo_net.unit PROPERTIES
    ENVIRONMENT PYTHONPATH=${PROJECT_SOURCE_DIR}/tools)
  add_test(NAME shared_remote.unit
    COMMAND ${PYTHON} -m unittest -v test_shared_remote
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  set_tests_properties(shared_remote.unit PROPERTIES
    ENVIRONMENT PYTHONPATH=${PROJECT_SOURCE_DIR}/tools)
  add_test(NAME remote_photos.unit
    COMMAND ${PYTHON} -m unittest -v test_remote_photos
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  # Every remote has types Home Assistant knows, air conditioners the climate
  # type, and the website builds from all remotes
  add_test(NAME remote_types.unit
    COMMAND ${PYTHON} -m unittest -v test_remote_types
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  # The avahi file announcing irlingo --serve is XML avahi can read (no "--"
  # in a comment, which made avahi ignore it)
  add_test(NAME service.avahi_xml
    COMMAND ${Python3_EXECUTABLE} -c "import sys, xml.dom.minidom as m; d = m.parse(sys.argv[1]); assert d.getElementsByTagName('type')[0].firstChild.data == '_irlingo._tcp'"
      ${PROJECT_SOURCE_DIR}/conf/service/irlingo.avahi.service)
  # SmartIR's code files, in each of its formats, converted to irlingo
  # remotes sending the same codes (tools/smartir2irlingo.py)
  add_test(NAME smartir2irlingo.unit
    COMMAND ${PYTHON} -m unittest -v test_smartir2irlingo
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  set_tests_properties(smartir2irlingo.unit PROPERTIES
    ENVIRONMENT PYTHONPATH=${PROJECT_SOURCE_DIR}/tools)
  # doc/esphome-codes.md, the remote of each of ESPHome's IR climate
  # platforms, is up to date (tools/esphome_codes.py)
  add_test(NAME esphome_codes.unit
    COMMAND ${PYTHON} -m unittest -v test_esphome_codes
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  set_tests_properties(esphome_codes.unit PROPERTIES
    ENVIRONMENT PYTHONPATH=${PROJECT_SOURCE_DIR}/tools)
  # doc/irremoteesp8266-codes.md, the remote of each of IRremoteESP8266's
  # air conditioner protocols, is up to date (tools/irremoteesp8266_codes.py)
  add_test(NAME irremoteesp8266_codes.unit
    COMMAND ${PYTHON} -m unittest -v test_irremoteesp8266_codes
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  set_tests_properties(irremoteesp8266_codes.unit PROPERTIES
    ENVIRONMENT PYTHONPATH=${PROJECT_SOURCE_DIR}/tools)
  # The Home Assistant integration finding remotes by a received code and
  # making remotes from recorded codes
  add_test(NAME identify.unit
    COMMAND ${PYTHON} -m unittest -v test_identify
    WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR})
  # The Home Assistant integration's Python encoder: every test vector, and
  # the same codes and pulses as the C core (encode_reference) for every
  # feature value. A cross-compiled reference cannot run on the build host.
  irlingo_test_executable(encode_reference)
  if(CMAKE_CROSSCOMPILING)
    add_test(NAME python_encoder
      COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/test_python_encoder.py)
  else()
    add_test(NAME python_encoder
      COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/test_python_encoder.py
        --reference $<TARGET_FILE:encode_reference>)
  endif()
  # ir2irlingo: derive the Panasonic remote again from the codes it sends
  irlingo_test_executable(encode_remote)
  add_test(NAME ir2irlingo.panasonic
    COMMAND ${PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/ir2irlingo_roundtrip.py
      --encoder $<TARGET_FILE:encode_remote>
      --test-remotes $<TARGET_FILE:test_remotes>
      --ir2irlingo ${PROJECT_SOURCE_DIR}/tools/ir2irlingo.py
      --out ${CMAKE_CURRENT_BINARY_DIR}/ir2irlingo/panasonic
      --expect-checksums [{"type":"sum","from":8,"to":25,"at":26}]
      --without-overrides
      ${HVAC})
  irlingo_cli_test(converter_rc5_help EXIT nonzero FIXTURES converted
    ARGS --remote ${CONVERTED}/rc5.json --help
    MATCH "key:" "KEY_VOLUMEUP")
endif()
