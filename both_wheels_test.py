"""
Both-wheels spin test.
Waits 5 seconds after starting, then spins both hoverboard wheels at 10% speed
for 5 seconds, then stops.

Wiring:
  Wheel 1 ESC "0-5V" (speed) -> Pi GPIO 18 (physical pin 12)
  Wheel 1 ESC "DIR"          -> Pi GPIO 23 (physical pin 16)
  Wheel 1 ESC "GND"          -> Pi GND     (physical pin 6)

  Wheel 2 ESC "0-5V" (speed) -> Pi GPIO 19 (physical pin 35)
  Wheel 2 ESC "DIR"          -> Pi GPIO 24 (physical pin 18)
  Wheel 2 ESC "GND"          -> Pi GND     (physical pin 14)
"""

import RPi.GPIO as GPIO
import time

# ---- Variables you can adjust ----
SPEED_PERCENT = 10       # PWM duty cycle for both wheels
SPIN_DURATION_SECONDS = 5
STARTUP_DELAY_SECONDS = 5

# ---- Pins ----
WHEEL1_PWM_PIN = 18
WHEEL1_DIR_PIN = 23

WHEEL2_PWM_PIN = 19
WHEEL2_DIR_PIN = 24

PWM_FREQ_HZ = 1000

GPIO.setmode(GPIO.BCM)

GPIO.setup(WHEEL1_PWM_PIN, GPIO.OUT)
GPIO.setup(WHEEL1_DIR_PIN, GPIO.OUT)
GPIO.setup(WHEEL2_PWM_PIN, GPIO.OUT)
GPIO.setup(WHEEL2_DIR_PIN, GPIO.OUT)

wheel1_pwm = GPIO.PWM(WHEEL1_PWM_PIN, PWM_FREQ_HZ)
wheel2_pwm = GPIO.PWM(WHEEL2_PWM_PIN, PWM_FREQ_HZ)
wheel1_pwm.start(0)
wheel2_pwm.start(0)

# Set a defined direction on both before applying any speed.
GPIO.output(WHEEL1_DIR_PIN, GPIO.LOW)
GPIO.output(WHEEL2_DIR_PIN, GPIO.LOW)

try:
    print(f"Waiting {STARTUP_DELAY_SECONDS} seconds before starting...")
    time.sleep(STARTUP_DELAY_SECONDS)

    print(f"Spinning both wheels at {SPEED_PERCENT}% for {SPIN_DURATION_SECONDS} seconds...")
    wheel1_pwm.ChangeDutyCycle(SPEED_PERCENT)
    wheel2_pwm.ChangeDutyCycle(SPEED_PERCENT)
    time.sleep(SPIN_DURATION_SECONDS)

except KeyboardInterrupt:
    print("\nStopped by user.")

finally:
    wheel1_pwm.ChangeDutyCycle(0)
    wheel2_pwm.ChangeDutyCycle(0)
    wheel1_pwm.stop()
    wheel2_pwm.stop()
    GPIO.cleanup()
    print("GPIO cleaned up. Both wheels should be stopped.")
