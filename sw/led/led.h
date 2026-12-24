// One LED of our board, found by the name of its GPIO block.
#pragma once
#include <gpiod.h>

class Led {
public:
    // chip: the label of the block, for example "a0010000.gpio"
    // line: which wire of that block (0 = yellow D9, 1 = blue D10)
    Led(const char *chip, unsigned int line);
    ~Led();
    Led(const Led &) = delete;
    Led &operator=(const Led &) = delete;

    void set(bool on);
    bool isOn() const { return on_; }

private:
    gpiod_chip *chip_ = nullptr;
    gpiod_line *line_ = nullptr;
    bool on_ = false;
};

