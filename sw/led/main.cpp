// Blinks the yellow radio LED a few times.
#include "led.h"

#include <chrono>
#include <cstdlib>
#include <exception>
#include <iostream>
#include <thread>

int main(int argc, char *argv[])
{
    const int times = argc > 1 ? std::atoi(argv[1]) : 5;

    try {
        Led led("a0010000.gpio", 0);

        for (int i = 1; i <= times; ++i) {
            const bool on = !led.isOn();
            led.set(on);
            std::cout << "step " << i << ": LED is " << (on ? "on" : "off") << std::endl;
            std::this_thread::sleep_for(std::chrono::milliseconds(500));
        }
    } catch (const std::exception &e) {
        std::cerr << "Error: " << e.what() << std::endl;
        return 1;
    }
    return 0;
}

