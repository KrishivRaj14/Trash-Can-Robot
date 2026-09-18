"""
Linear actuator test script.
Extends the actuator a set distance at a set speed, then stops.

NOTE: This actuator has no position feedback (no built-in potentiometer/encoder
we're reading), so distance is purely TIME-ESTIMATED based on the actuator's
rated speed. ACTUATOR_MAX_SPEED_IN_PER_SEC below is a placeholder based on the
actuator's spec sheet -- adjust it to match your actual actuator's rated speed
at 100% (12V) for the estimate to be accurate.

Wiring (BTS7960 / IBT-2 driver):
  BTS7960 RPWM  -> Pi GPIO 17 (physical pin 11)   [extend]
  BTS7960 LPWM  -> Pi GPIO 27 (physical pin 13)   [retract]
  BTS7960 R_EN, L_EN -> Pi 3.3V (tied high, always enabled)
  BTS7960 GND   -> Pi GND (shared ground)
  BTS7960 VCC   -> Pi 5V pin (logic power)
  BTS7960 B+/B- -> actuator's 12V battery
  BTS7960 M+/M- -> actuator motor leads
"""

import RPi.GPIO as GPIO
import time

# ---- Variables you can adjust ----
TARGET_DISTANCE_INCHES = 1.0    # how far to extend, in inches
SPEED_PERCENT = 50              # PWM duty cycle (0-100)

# Placeholder -- replace with your actuator's actual rated speed at 100% (12V),
# usually listed on the product page (e.g. "2 in/sec" or "50 mm/sec").
ACTUATOR_MAX_SPEED_IN_PER_SEC = 0.5

# ---- Pins ----
RPWM_PIN = 17   # extend
LPWM_PIN = 27   # retract

PWM_FREQ_HZ = 1000

GPIO.setmode(GPIO.BCM)
GPIO.setup(RPWM_PIN, GPIO.OUT)
GPIO.setup(LPWM_PIN, GPIO.OUT)

rpwm = GPIO.PWM(RPWM_PIN, PWM_FREQ_HZ)
lpwm = GPIO.PWM(LPWM_PIN, PWM_FREQ_HZ)
rpwm.start(0)
lpwm.start(0)

try:
    # Estimate run time from target distance and effective speed at this duty cycle.
    effective_speed_in_per_sec = ACTUATOR_MAX_SPEED_IN_PER_SEC * (SPEED_PERCENT / 100.0)
    run_time_seconds = TARGET_DISTANCE_INCHES / effective_speed_in_per_sec

    print(f"Extending actuator {TARGET_DISTANCE_INCHES} in at {SPEED_PERCENT}% speed...")
    print(f"Estimated run time: {run_time_seconds:.2f} seconds")

    # Extending: drive RPWM, keep LPWM at 0
    lpwm.ChangeDutyCycle(0)
    rpwm.ChangeDutyCycle(SPEED_PERCENT)
    time.sleep(run_time_seconds)

except KeyboardInterrupt:
    print("\nStopped by user.")

finally:
    rpwm.ChangeDutyCycle(0)
    lpwm.ChangeDutyCycle(0)
    rpwm.stop()
    lpwm.stop()
    GPIO.cleanup()
    print("GPIO cleaned up. Actuator stopped.")
