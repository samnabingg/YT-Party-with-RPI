from gpiozero import DistanceSensor
from time import sleep

sensor = DistanceSensor(echo = 24, trigger = 23)

while True:
    cm = round(sensor.distance * 100, 1)
    print(f"Distance: {cm} cm")
    sleep(0.5)




