cmake_minimum_required(VERSION 3.16)
project(ball_balancer CXX)

set(CMAKE_CXX_STANDARD 17)

# For the debugger: keep names and line numbers (-g), and don't optimize (-O0).
# The SDK switches on -O2 and an extra check that needs it, so we undo both.
set(CMAKE_BUILD_TYPE Debug)
set(CMAKE_CXX_FLAGS_DEBUG "-g -O0 -U_FORTIFY_SOURCE")
set(CMAKE_EXECUTABLE_SUFFIX ".elf")    # Vitis only accepts this ending

# The LED code, used by both programs
add_library(led STATIC led/led.cpp)
target_include_directories(led PUBLIC led)
target_link_libraries(led PUBLIC gpiod)

# Program 1: without a window
add_executable(blink led/main.cpp)
target_link_libraries(blink led)

# Program 2: with a window
if(EXISTS ${CMAKE_SOURCE_DIR}/window/main.cpp)
    find_package(Qt5 REQUIRED COMPONENTS Widgets)
    add_executable(led_window window/main.cpp)
    target_link_libraries(led_window led Qt5::Widgets)
endif()

