#ifndef HAPTICS_H
#define HAPTICS_H

#include <zephyr/device.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/kernel.h>
#include <errno.h>

#define DRV2605_I2C_ADDR_LOW			0x5A
#define DRV2605_I2C_ADDR_HIGH			0x5B

#define DRV2605_REG_STATUS				0x00
#define DRV2605_REG_MODE				0x01
#define DRV2605_REG_RTP_INPUT			0x02
#define DRV2605_REG_LIBRARY				0x03
#define DRV2605_REG_WAVESEQ1			0x04
#define DRV2605_REG_WAVESEQ2			0x05
#define DRV2605_REG_GO					0x0C

#define DRV2605_MODE_INTERNAL_TRIGGER	0x00
#define DRV2605_MODE_RTP				0x05
#define DRV2605_MODE_STANDBY			0x40
#define DRV2605_MODE_DIAGNOSTIC  0x06

#define HAPTIC_RTP_OFF					0
#define HAPTIC_RTP_MAX					127

// Adaptación nuevo motor
#define DRV2605_REG_OD_CLAMP    		0x17
#define DRV2605_OD_CLAMP_2V5   			0x72
// OD_CLAMP = V_RATED/0.02196 = 2.5/0.02196 = 113.8 approx 0x72

#define HAPTIC_RTP_INTENSITY   			127
#define DRV2605_REG_FEEDBACK_CONTROL   0x1A
#define DRV2605_REG_CONTROL3           0x1D

#define DRV2605_N_ERM_LRA             BIT(7)
#define DRV2605_ERM_OPEN_LOOP         BIT(5)
#define DRV2605_DATA_FORMAT_RTP       BIT(3)

enum haptics_pattern {
	HAPTICS_PATTERN_NONE = 0,
	HAPTICS_PATTERN_SETUP_MODE,
	HAPTICS_PATTERN_ROUTINE,
	HAPTICS_PATTERN_EMERGENCY,
	HAPTICS_PATTERN_FRIEND_MSG,
    HAPTICS_PATTERN_FRIEND_EMERGENCY,
	HAPTICS_PATTERN_SUSPEND,
	HAPTICS_PATTERN_FACTORY_RESET,
	HAPTICS_PATTERN_ACK_CONNECTION,
};

enum haptics_effect {
    HAPTICS_EFFECT_AUTH = 0x01,
    HAPTICS_EFFECT_RESET = 0x2F,
};

/**
 * @brief Initialize the haptic driver.
 * @return 0 on success, or a negative error code on failure.
 */
int haptics_init(void);

/**
 * @brief Stop the active haptic pattern or effect.
 */
void haptics_stop(void);
/* Stop playback and prevent or allow all future patterns and effects. */
void haptics_set_allowed(bool allowed);

/**
 * @brief Check whether the haptic driver is ready.
 * @return true if the haptic driver is ready, false otherwise.
 */
bool haptics_is_ready(void);

/* One-shot actuator test. Completion runs from the system workqueue. */
typedef void (*haptics_diagnostic_callback_t)(uint32_t session, uint8_t result,
                                               uint8_t status);
enum {
    HAPTICS_DIAG_OK = 0,
    HAPTICS_DIAG_ACTUATOR = 1,
    HAPTICS_DIAG_I2C = 2,
    HAPTICS_DIAG_TIMEOUT = 3,
    HAPTICS_DIAG_BUSY = 4,
    HAPTICS_DIAG_OVER_TEMP = 5,
};
int haptics_diagnostic_start(uint32_t session,
                             haptics_diagnostic_callback_t callback);
void haptics_diagnostic_cancel(void);

/**
 * @brief Play a haptic pattern.
 * @param pattern The haptic pattern to play.
 */
void haptics_play(enum haptics_pattern pattern);

/** Start a pattern and notify from the haptics work item when its final step ends. */
int haptics_play_with_completion(enum haptics_pattern pattern,
				 void (*completion)(void));

/**
 * @brief Play one haptic effect.
 * @param effect The haptic effect to play.
 */
void haptics_play_effect(enum haptics_effect effect);

#endif /* HAPTICS_H */
