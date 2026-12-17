from gpiozero import LED, DistanceSensor
import subprocess
from datetime import datetime


class Hardware:
    def __init__(self, led_pin=17, trig_pin=23, echo_pin=24):
        # create the LED and store it as self.led
        self.led = LED(led_pin)
        # create the DistanceSensor (with max_distance=3) and store it as self.sensor
        self.sensor = DistanceSensor(echo=echo_pin, trigger=trig_pin, max_distance=3)

    def flash(self, times=10):
        # blink the LED `times` times IN THE BACKGROUND
        self.led.blink(on_time=0.2, off_time=0.2, n=times)

    def distance_cm(self):
        # return (not print!) the distance in cm, rounded to 1 decimal
        distance_cm = round(self.sensor.distance * 100, 1)
        return distance_cm

    def snapshot(self):
        # take a photo with a timestamped name
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"snap_{stamp}.jpg"
        result = subprocess.run(["fswebcam", "-r", "640x480", "-S", "10", "--no-banner", filename])
        # return the filename if it worked, or None if it failed
        if result.returncode == 0:
            return filename
        return None


if __name__ == "__main__":
    # This part runs only when you run `python3 hardware.py` directly,
    # not when another file does `from hardware import Hardware`.
    hardware = Hardware()
    hardware.flash(5)
    print(f"Hardware distance: {hardware.distance_cm()} cm")
    print(f"Photo: {hardware.snapshot()}")
