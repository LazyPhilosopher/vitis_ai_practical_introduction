#include "led.h"

#include <cerrno>
#include <system_error>

static std::system_error problem(const char *what)
{
    return std::system_error(errno, std::generic_category(), what);
}

Led::Led(const char *chip, unsigned int line)
{
    chip_ = gpiod_chip_open_by_label(chip);
    if (!chip_)
        throw problem("no GPIO block with this name");

    line_ = gpiod_chip_get_line(chip_, line);
    if (!line_ || gpiod_line_request_output(line_, "ball-balancer", 0) < 0) {
        const std::system_error e = problem("the GPIO line is not free");
        gpiod_chip_close(chip_);
        throw e;
    }
}

Led::~Led()
{
    gpiod_chip_close(chip_);   // gives the line back to Linux
}

void Led::set(bool on)
{
    if (gpiod_line_set_value(line_, on ? 1 : 0) < 0)
        throw problem("cannot switch the LED");
    on_ = on;
}

