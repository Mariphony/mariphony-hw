cmake_minimum_required(VERSION 3.16)
project(mariphony_firmware VERSION 0.1.0 LANGUAGES C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

add_library(mariphony_fw STATIC
    src/ring_buffer.c
    src/telemetry_packet.c
    src/edge_runner.c
    hal/stm32u5_esp32s3_hal.c
)

target_include_directories(mariphony_fw PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/src
    ${CMAKE_CURRENT_SOURCE_DIR}/hal
)

if(MSVC)
    target_compile_options(mariphony_fw PRIVATE /W4 /WX)
else()
    target_compile_options(mariphony_fw PRIVATE -Wall -Wextra -Werror -pedantic)
endif()

if(UNIX)
    target_link_libraries(mariphony_fw PUBLIC m)
endif()

# CLI helper for cross-language Python <-> C telemetry parity verification
add_executable(telemetry_cli tests/telemetry_cli.c)
target_link_libraries(telemetry_cli PRIVATE mariphony_fw)

enable_testing()

add_executable(test_ring_buffer tests/test_ring_buffer.c)
target_link_libraries(test_ring_buffer PRIVATE mariphony_fw)
add_test(NAME ring_buffer_tests COMMAND test_ring_buffer)

add_executable(test_telemetry_packet tests/test_telemetry_packet.c)
target_link_libraries(test_telemetry_packet PRIVATE mariphony_fw)
add_test(NAME telemetry_packet_tests COMMAND test_telemetry_packet)

add_executable(test_edge_runner tests/test_edge_runner.c)
if(UNIX)
    target_link_libraries(test_edge_runner PRIVATE mariphony_fw m)
else()
    target_link_libraries(test_edge_runner PRIVATE mariphony_fw)
endif()
add_test(NAME edge_runner_tests COMMAND test_edge_runner)

add_executable(test_hal_bridge tests/test_hal_bridge.c)
if(UNIX)
    target_link_libraries(test_hal_bridge PRIVATE mariphony_fw m)
else()
    target_link_libraries(test_hal_bridge PRIVATE mariphony_fw)
endif()
add_test(NAME hal_bridge_tests COMMAND test_hal_bridge)
