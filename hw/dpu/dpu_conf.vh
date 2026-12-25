// Our DPU: size and options. AMD's product guide PG338 explains each one.

// Size: 1152 operations per clock cycle
`define B1152

// Memory: our chip has no UltraRAM, so everything goes into block RAM
`define URAM_DISABLE
`define def_UBANK_IMG_N 0
`define def_UBANK_WGT_N 0
`define def_UBANK_BIAS  0
`define DRAM_DISABLE
`define def_DBANK_IMG_N 0
`define def_DBANK_WGT_N 0
`define def_DBANK_BIAS  0
`define RAM_USAGE_HIGH

// Which layers of a network it can calculate
`define CHANNEL_AUGMENTATION_ENABLE
`define DWCV_ENABLE
`define ALU_PARALLEL_DEFAULT
`define CONV_RELU_LEAKYRELU_RELU6
`define ALU_RELU_RELU6

// Multipliers: use many DSP slices, that saves LUTs
`define DSP48_USAGE_HIGH

`define LOWPOWER_DISABLE
`define MPSOC
