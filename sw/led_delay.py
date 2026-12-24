#!/usr/bin/env python3
"""How long does it take until a change in the world arrives in a program?
Switches the blue radio LED and waits until the camera sees it."""
import ctypes, mmap, os, random, statistics, sys, time
import cv2
import numpy as np

GPIO = 0xA0010000      # our AXI GPIO block for the radio LEDs
BLUE = 0x8             # data register of channel 2
SWITCHES = 60

# The LED: the same register as with devmem
memory = os.open("/dev/mem", os.O_RDWR | os.O_SYNC)
page = mmap.mmap(memory, 4096, offset=GPIO)
led = ctypes.c_uint32.from_buffer(page, BLUE)

# The camera: read directly, without GStreamer
camera = cv2.VideoCapture(0, cv2.CAP_V4L2)
camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"YUYV"))
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

def picture():
    ok, image = camera.read()
    if not ok:
        sys.exit("No picture. Is the camera plugged in, and is no other program using it?")
    return image

def average(count):
    return sum(picture().astype(np.float32) for _ in range(count)) / count

def pictures_for(seconds):
    count, start = 0, time.monotonic()
    while time.monotonic() - start < seconds:
        picture()
        count += 1
    return count / (time.monotonic() - start)

try:
    # 1. Let the camera settle, then count pictures
    pictures_for(3)
    print(f"speed: {pictures_for(3):.1f} pictures per second")

    # 2. Find the LED: which pixels change most between on and off?
    change = 0
    for _ in range(3):
        led.value = 1
        average(10)
        bright = average(5)
        led.value = 0
        average(10)
        change = change + np.abs(bright - average(5)).sum(axis=2) / 3
    spot = change >= np.sort(change, axis=None)[-50]
    y, x = np.argwhere(spot).mean(axis=0)
    strength = change[spot].mean()
    print(f"LED found near x={x:.0f}, y={y:.0f}, strength {strength:.0f}")
    if strength < 60:
        sys.exit("Too weak. Move the camera closer to the blue LED.")

    # 3. How bright is the spot with the LED off and on?
    def level():
        return picture()[spot].mean()
    led.value = 0
    average(10)
    dark = statistics.mean(level() for _ in range(5))
    led.value = 1
    average(10)
    light = statistics.mean(level() for _ in range(5))
    middle = (dark + light) / 2

    # 4. Switch, and stop the time until the picture shows it
    delays = []
    state = 1
    for _ in range(SWITCHES):
        pictures_for(random.uniform(0.3, 0.6))
        time.sleep(random.uniform(0, 0.033))   # not always at the same point of a picture
        state = 1 - state
        start = time.monotonic()
        led.value = state
        while (level() > middle) != ((state == 1) == (light > dark)):
            if time.monotonic() - start > 2:
                sys.exit("Lost the LED. Did something move?")
        delays.append((time.monotonic() - start) * 1000)

    print(f"delay LED -> program: median {statistics.median(delays):.0f} ms, "
          f"fastest {min(delays):.0f} ms, slowest {max(delays):.0f} ms "
          f"({SWITCHES} switches)")
finally:
    led.value = 1
    camera.release()
