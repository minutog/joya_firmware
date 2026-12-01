cmake_minimum_required(VERSION 3.20.0)

list(APPEND BOARD_ROOT ${CMAKE_CURRENT_SOURCE_DIR})

# Inicialize Zephyr build system
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})

# VERSION is consumed by Zephyr for APPVERSION and MCUboot signing.
project(
    joya_phone_connection_fw
    DESCRIPTION "Firmware for Joya controller with modular architecture"
)

# Source files for the application
target_sources(app PRIVATE 
    src/main.c
    src/app_comm.c
    src/app_state.c
    src/ble_driver.c
    src/ota_access.c
    src/test_image_guard.c
    src/button.c
    src/haptics.c
    src/flash_memory.c
    src/emergency_phase.c
    src/diagnostics.c
    src/battery.c
    src/wdt_guard.c
    src/fatal_recovery.c
)

target_sources_ifdef(CONFIG_JOYA_HAPTICS_TEST_INDICATOR app PRIVATE
    src/haptics_test_indicator.c
)
target_sources_ifdef(CONFIG_JOYA_DIAG_HISTORY app PRIVATE src/diag_history.c)
target_sources_ifdef(CONFIG_JOYA_DIAG_HISTORY app PRIVATE src/diag_report.c)
target_sources_ifdef(CONFIG_JOYA_DIAG_BLE app PRIVATE src/diag_ble.c)

# Include directories for the application
target_include_directories(app PRIVATE include)
