# Fan
set_property PACKAGE_PIN F4 [get_ports {fan_pwm_tri_o[0]}]
set_property IOSTANDARD LVCMOS12 [get_ports {fan_pwm_tri_o[0]}]

# Radio LEDs
set_property PACKAGE_PIN A9 [get_ports {wifi_en_led_tri_o[0]}]
set_property PACKAGE_PIN B9 [get_ports {bt_en_led_tri_o[0]}]
set_property IOSTANDARD LVCMOS18 [get_ports {wifi_en_led_tri_o[0]}]
set_property IOSTANDARD LVCMOS18 [get_ports {bt_en_led_tri_o[0]}]

# Bluetooth flow control
set_property PACKAGE_PIN B7 [get_ports bt_ctsn]
set_property PACKAGE_PIN B5 [get_ports bt_rtsn]
set_property IOSTANDARD LVCMOS18 [get_ports bt_ctsn]
set_property IOSTANDARD LVCMOS18 [get_ports bt_rtsn]