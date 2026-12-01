#include <zephyr/kernel.h>
#include <zephyr/dfu/mcuboot.h>
#include <zephyr/sys/reboot.h>
#include "button.h"
#include "app_state.h"
#include "battery.h"
#include "test_image_guard.h"
#include "diagnostics.h"
#include "diag_history.h"
#include "diag_report.h"
#include <hal/nrf_power.h>
#include <zephyr/app_version.h>
#include "wdt_guard.h"

int main(void) {
#ifdef CONFIG_JOYA_DIAG_HISTORY
    uint32_t resetreas = NRF_POWER->RESETREAS;
    diag_history_init(resetreas, APPVERSION);
#endif
    bool watchdog_active = wdt_guard_init();
    bool ota_test_boot = !boot_is_img_confirmed();
    if (ota_test_boot) diag_record(DIAG_EV_OTA, 1, 0);

    int ret ;
    ret = storage_init();
    diag_report_start();
    diagnostics_record_init(DIAG_INIT_SETTINGS, ret);
    if (ret) diag_record(DIAG_EV_INIT_FAIL, DIAG_INIT_SETTINGS, (uint32_t)ret);
    if (ret != 0) {
        // Storage initialization failed - continuing with RAM defaults
    }
    
    if (ota_test_boot) {
        /* A Test image must prove the recovery button and BLE setup path work. */
        test_image_guard_init();
        ret = button_init();
        diagnostics_record_init(DIAG_INIT_BUTTON, ret);
        if (ret) diag_record(DIAG_EV_INIT_FAIL, DIAG_INIT_BUTTON, (uint32_t)ret);
        if (ret != 0) {
            diag_record(DIAG_EV_REBOOT, 1, (uint32_t)ret);
            (void)diag_report_save_before_reboot(DIAG_REPORT_SOFTWARE);
            sys_reboot(SYS_REBOOT_COLD);
        }
        ret = ble_driver_init();
        diagnostics_record_init(DIAG_INIT_BLE, ret);
        if (ret) diag_record(DIAG_EV_INIT_FAIL, DIAG_INIT_BLE, (uint32_t)ret);
        if (ret != 0) {
            diag_record(DIAG_EV_REBOOT, 1, (uint32_t)ret);
            (void)diag_report_save_before_reboot(DIAG_REPORT_SOFTWARE);
            sys_reboot(SYS_REBOOT_COLD);
        }
        ret = app_start_test_setup();
        if (ret != 0) {
            diag_record(DIAG_EV_REBOOT, 1, (uint32_t)ret);
            (void)diag_report_save_before_reboot(DIAG_REPORT_SOFTWARE);
            sys_reboot(SYS_REBOOT_COLD);
        }
        test_image_guard_start();
    } else {
        ret = ble_driver_init();
        diagnostics_record_init(DIAG_INIT_BLE, ret);
        if (ret) diag_record(DIAG_EV_INIT_FAIL, DIAG_INIT_BLE, (uint32_t)ret);
        if (ret != 0) {
            /* The guard never feeds before main_ready. With WDT running,
             * sleep until its hardware reset; otherwise retry after a delay.
             */
            if (!watchdog_active) {
                k_sleep(K_SECONDS(30));
                diag_record(DIAG_EV_REBOOT, 1, (uint32_t)ret);
                (void)diag_report_save_before_reboot(DIAG_REPORT_SOFTWARE);
                sys_reboot(SYS_REBOOT_COLD);
            }
            k_sleep(K_FOREVER);
        }
        ret = button_init();
        diagnostics_record_init(DIAG_INIT_BUTTON, ret);
        if (ret != 0) {
            /* BLE is initialized; continue without button gestures. */
        }
    }


    ret = haptics_init();
    diagnostics_record_init(DIAG_INIT_HAPTIC, ret);
    if (ret) diag_record(DIAG_EV_INIT_FAIL, DIAG_INIT_HAPTIC, (uint32_t)ret);
    if (ret < 0) {
        // LOG: Haptics initialization failed - continuing without haptics
        // (improvement): decide what to do if haptics initialization fails (e.g., retry, log error, etc.)
    } 
    
    /*else {
         * Non-blocking startup check. If the haptic controller was detected,
         * schedule one short existing pattern without delaying BLE or OTA.
         
        haptics_play(HAPTICS_PATTERN_ACK_CONNECTION);
    }
    */

    ret = battery_init();
    if (ret == 0) {
        ret = battery_monitor_start();
    }
    diagnostics_record_init(DIAG_INIT_BATTERY, ret);
    if (ret) diag_record(DIAG_EV_INIT_FAIL, DIAG_INIT_BATTERY, (uint32_t)ret);
    diagnostics_finish_init();
    wdt_guard_main_ready();
    
    // LOG: Initialization complete


    // Keep the main thread alive
    k_sleep(K_FOREVER);
}
