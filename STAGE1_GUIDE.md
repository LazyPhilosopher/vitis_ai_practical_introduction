# Stage 1 — Ultra96‑V2: platform → DPU overlay → firmware (Vitis‑AI 3.5, tools 2023.2)

A working guide for `vitis_ai_practical_introduction/`, used by both you and Claude.
Tick the boxes as you go and record every deviation in the **§13 Log**. Later stages build on this one.

**Scope.** Ultra96‑V2 only (+ Avnet Dual‑Camera Mezzanine: AP1302 ISP + 2× AR0144). One **platform**, one
**overlay** (B1152 DPU), one **firmware**. Avnet layers are reused unchanged. Mario Bergeron's
`tria-vitis-platforms` (branch 2023.2, U96V2 subset = `~/Avnet_2023_2/thesis_poc/u96v2`) is the reference to diff
against, not something to copy wholesale.

> No mezzanine, only a USB webcam? Skip the camera parts of §4 (4.3–4.4 and the `CLK48M` output). The platform gets smaller and a B2304
> DPU fits, because UVC cameras need no PL. Everything else stays the same.

---

## 0. Definition of done (stage exit criteria)

- [ ] **D1 GUI:** SD boot → X11/matchbox desktop on miniDP, **before and without** any `xmutil` command.
- [ ] **D2 Board I/O:** fan, radio LEDs and BT UART work from power‑on (the platform bitstream is in BOOT.BIN).
- [ ] **D3 Firmware:** `xmutil listapps` shows `u96v2-cam-dpu` active right after boot (auto‑loaded).
- [ ] **D4 Camera:** live MIPI dual‑cam preview on miniDP.
- [ ] **D5 DPU:** `xdputil query` → B1152, and its fingerprint equals the overlay's `arch.json`.
- [ ] **D6 MNIST:** a CNN compiled against that `arch.json` classifies the MNIST test set on the DPU with accuracy ≈ the quantized‑on‑host accuracy.
- [ ] **D7 GUI toolchain:** a cross‑ or on‑target‑built Qt5 "hello" window renders on miniDP. This is the base for the stage‑2 app.

---

## 1. Architecture: decide it once

Terms (Mario's usage, as in `thesis_poc`): **platform** = Vivado extensible XSA (+ Vitis `.xpfm`).
**overlay** = v++‑linked design (platform + DPU). **firmware** = PetaLinux `dfx_user_dts` package of one
overlay, loaded with `xmutil`/dfx‑mgr.

> Naming fix: your Obsidian note *"Ultra96V2 Vivado BSP image creation"* builds the **Vivado extensible hardware
> platform (XSA)**, not a BSP. A PetaLinux **BSP** is a packaged PetaLinux project (`petalinux-package --bsp`) that
> *consumes* an XSA. Chain: XSA → (xsct) `.xpfm` for v++, and XSA → (PetaLinux) Linux image → optionally a `.bsp`.

### What lives where

| Piece | Contents | Loaded by | Why |
|---|---|---|---|
| `BOOT.BIN` | FSBL, PMUFW, **platform `.bit`**, ATF, U‑Boot | FSBL at power‑on | PL is alive from t=0: fan PWM, radio LEDs, BT UART RTS/CTS (EMIO), 48 MHz camera clock |
| `image.ub` static DTB | **PS only**, with **DisplayPort enabled** | U‑Boot | miniDP is a **PS** peripheral, so the GUI comes up at boot. The bitstream doesn't bring up DP; the static DT does. With no PL nodes, nothing in the static kernel touches the PL while it is reprogrammed |
| rootfs | Avnet layers (X11, matchbox, GStreamer, OpenCV), XRT+zocl, dfx‑mgr/xmutil, VART 3.5, AP1302 module, Qt5, the firmware package | — | |
| firmware `u96v2-cam-dpu` | full `.bit` (platform+DPU), DT overlay (`axi_intc_0`, zocl, capture pipeline, AP1302, GPIOs), `.xclbin`, `shell.json` (XRT_FLAT) | dfx‑mgrd at boot (default firmware) / `xmutil loadapp` | **Every PL IP is described only by the overlay**, which is applied *after* the PL is programmed (the Kria model) |

### Why this differs from thesis_poc (lessons that are now design rules)
1. **DP is static.** The PoC disabled DP in `system-user.dtsi` and enabled it in the overlay. Result: no miniDP until
   `loadapp`, and `unloadapp` tore DP down under open framebuffers → kernel Oops.
2. **One XSA for everything.** The PoC fed PetaLinux the `dualcam` XSA and v++ the `dualcam2` XSA. The static tree
   and the overlay disagreed, so zocl's IRQ parent pointed at an intc that wasn't in the loaded bitstream → SError.
3. **A full‑PL reprogram resets every PL register.** A static driver that set up a PL IP at boot is silently broken
   after `loadapp`. Example: `irq-xilinx` writes the axi_intc master‑enable bit only once, at probe. So every PL IP
   must be (re)probed from the overlay, and the static DTB is trimmed to **zero** PL nodes (§8.3).

### Fixed design choices
- **DPU:** B1152, `aclk` 300 MHz / `ap_clk_2` 600 MHz. This is the size proven to fit next to the camera pipeline on
  the ZU3EG (PoC). B2304 needs the camera removed (benchmark track, later stage).
- **Interrupts:** Vitis kernels → `axi_intc_0/intr` (PFM.IRQ, 32 lines, as in your note) → `axi_intc_0/irq` →
  `pl_ps_irq0[0]` (GIC SPI 89). Camera IPs → `xlconcat` → `pl_ps_irq1` (SPI 104/105).
  *Fallback, if intc IRQs misbehave:* Mario's `dualcam2` routing (PFM.IRQ directly on `pl_ps_irq0`, zocl →
  `&gic`, SPI 89+). It is proven in the PoC.
- **Cell names are API.** Device‑tree labels come from block‑design cell names. `meta-avnet` references
  `axi_intc_0`, and the camera DT references `CAPTURE_PIPELINE_*` and `GPIO_axi_gpio_0`. Use the names below exactly.

---

## 2. Repo layout and version control

```
vitis_ai_practical_introduction/
├── STAGE1_GUIDE.md
├── hw/vivado/            # Vivado project dir (ignored) + scripts/u96v2_cam_bd.tcl + xdc/u96v2_cam.xdc (committed)
├── hw/platform/          # pfm.tcl (committed); xsct/ output (ignored)
├── overlays/dpu_ip/      # DPUCZDX8G_ip_repo_VAI_v3.0 (downloaded, ignored)
├── overlays/designs/dpu_b1152/   # Makefile, dpu_conf.vh, prj_conf/, kernel_xml/, scripts/, shell.json, dt/*.dtsi
├── petalinux/            # PetaLinux project: commit project-spec/ (+ .petalinux/metadata); ignore build/ components/ images/
├── ml/mnist/             # train / quantize / compile scripts (run in the Vitis‑AI docker)
├── apps/                 # mnist_vart/, qt_hello/
└── scripts/              # trim_static_dtb.sh, make_sdcard.sh
```
`overlays/designs/<x>/` keeps the PoC depth, so the DPU‑TRD scripts' `../../dpu_ip` resolves without edits.
Commit tcl/xdc/cfg/recipes/scripts/Makefiles and ignore generated files (the UG1701 recommendation).
Add the Avnet layers as **git submodules** (this pins the exact commit) or record their hashes in §13.

---

## 3. Prerequisites

```bash
source /tools/XilinxIDE/2023.2/Vivado/2023.2/settings64.sh
source /tools/XilinxIDE/2023.2/Vitis/2023.2/settings64.sh
source /tools/Petalinux/2023.2/settings.sh
export REPO=~/Avnet_2023_2/vitis_ai_practical_introduction
export POC=~/Avnet_2023_2/thesis_poc/u96v2
```
Why 2023.2 when your notes say 2024.1: Vitis‑AI 3.5 is the last release for MPSoC, and its runtime recipes,
DPU IP v3.0 and Avnet's layers are all proven together on 2023.2. The GUI steps in your notes are unchanged.

| Source | Location | Used in |
|---|---|---|
| Avnet BDF `ultra96v2` rev **1.2** | `~/Avnet_2023_2/bdf` (`set_param board.repoPaths ~/Avnet_2023_2/bdf`, or in `Vivado_init.tcl`) | §4 |
| Avnet official dual‑cam BD (reference) | `~/Avnet_2023_2/hdl/boards/u96v2_sbc/dualcam/u96v2_sbc_dualcam.{tcl,xdc}` | §4 |
| Mario's `dualcam2` BD (reference) | `$POC/platforms/vivado/u96v2_sbc_dualcam2/{scripts/config_bd.tcl,xdc/pin.xdc}` | §4 |
| Avnet PetaLinux base BSP (contains meta‑avnet 2023.2) | `~/Avnet_2023_2/petalinux/projects/u96v2_sbc_base_2023_2.bsp` | §7 |
| meta‑on‑semiconductor 2023.2 | `https://github.com/Avnet/meta-on-semiconductor.git` | §7 |
| DPU IP (DPUCZDX8G, VAI v3.0) | `~/Avnet_2023_2/thesis_poc/common/overlays/DPUCZDX8G_ip_repo_VAI_v3.0` (or `get_dpu_ip.sh`) | §6 |
| Vitis‑AI 3.5 repo + docker `xilinx/vitis-ai-pytorch-cpu:latest` | `~/Avnet_2023_2/Vitis-AI` (image already pulled) | §7, §9 |

---

## 4. Step 1 — Vivado extensible platform (GUI, by hand)  `[x]`

Follow your Obsidian note *"Ultra96V2 Vivado BSP image creation"* (12 steps) with these deltas:

| Note step | Change for this platform |
|---|---|
| 1 Project | Name `u96v2_cam`. Board **Ultra96v2 rev 1.2** |
| 4 BD | Name `u96v2_cam` (your note uses `system`, and the name becomes `<bd>_wrapper.bit` / `<bd>.hwh`) |
| 5 Zynq + preset | Same. Then PS config: keep **M_AXI_HPM0_FPD + M_AXI_HPM1_FPD** enabled, enable **S_AXI_HP0_FPD**, enable **PL‑PS IRQ0 and IRQ1**. Keep the preset's UART0‑over‑EMIO (Bluetooth) |
| 6 Clocks/resets | See 4.1. ⚠ Your note maps `ext_reset_in` → `clk_outN`. It must be `ext_reset_in ← pl_resetn0`, `dcm_locked ← clk_wiz_0/locked` |
| 7 Platform clocks | 5 platform clocks, ids 0–4, default = 200 MHz (4.1) |
| 8 HPM ports | **Differs:** don't disable the HPM0/1 FPD masters. They carry the platform's own control buses (4.2). HPM0_LPD isn't needed |
| 9 AXI INTC | Same IP and the same name `axi_intc_0`, Interrupt Output = **Single**, `irq → pl_ps_irq0`. Put it on the HPM0_FPD control bus (4.2) |
| 10 AXI ports | Exclude **HP0** (the frame buffer owns it). See 4.7 |
| 11 Validate | Same: the only expected critical warning is `axi_intc_0/intr` unconnected |
| 12 Export | Platform type **Hardware** (hw_emu not needed), pre‑synthesis, **Include bitstream**. Also export Tcl (4.8) |

### 4.1 Clocks — `clk_wiz_0` (in ← `pl_clk0` 100 MHz, active‑low reset ← `pl_resetn0`)
| Output | MHz | PFM id | Reset block | Drives |
|---|---|---|---|---|
| clk_out1 | 100 | 0 | proc_sys_reset_0 | HPM0_FPD control bus (intc, GPIOs, sysmon) |
| clk_out2 | 200 | **1, default** | proc_sys_reset_1 | camera pipeline (incl. `dphy_clk_200M`), HPM1_FPD bus, `saxihp0_fpd_aclk` |
| clk_out3 | 300 | 2 | proc_sys_reset_2 | DPU `aclk` (selected by v++) |
| clk_out4 | 400 | 3 | proc_sys_reset_3 | spare (B2304 DSP clock later) |
| clk_out5 | 600 | 4 | proc_sys_reset_4 | DPU `ap_clk_2` |
| clk_out6 | 48 | — (not PFM) | — | port `CLK48M` → mezzanine (AP1302 reference clock) |

All of these come from one 1200 MHz VCO, so the clocking wizard should settle without fractional dividers.

### 4.2 Control buses
- `ps8_0_axi_periph` (AXI Interconnect, S00 ← **M_AXI_HPM0_FPD**, 100 MHz): M00 `axi_intc_0`, M01 `GPIO/S_AXI`,
  M02 `axi_gpio_1` (fan), M03 `axi_gpio_2` (LEDs), M04 `system_management_wiz_0` (optional). **NUM_MI = 5**; v++
  adds more masters through the PFM ports.
- `ps8_0_axi_periph_1` (S00 ← **M_AXI_HPM1_FPD**, 200 MHz): M00 `csirxss_s_axi`, M01 `scaler_ctrl`,
  M02 `frmbuf_ctrl`, M03 `csc_ctrl` (all inside `CAPTURE_PIPELINE`).
- Interrupts: `axi_intc_0/irq → pl_ps_irq0`. Add `xlconcat_0` (2 ports): In0 ← `CAPTURE_PIPELINE/csirxss_csi_irq`,
  In1 ← `CAPTURE_PIPELINE/interrupt` (frmbuf), dout → `pl_ps_irq1`.

### 4.3 Camera hierarchy — `CAPTURE_PIPELINE` (names exactly as below; values from `dualcam2`)
| Cell | Settings |
|---|---|
| `mipi_csi2_rx_subsyst_0` | 4 lanes, **896 Mb/s**, `YUV422_8bit`, 1 pixel/clk, VFB on, CSI buffer 8192, CRC + active‑lanes on, IIC off. Pins (bank 65): clk **N2**, D0 **N5**, D1 **M2**, D2 **M5**, D3 **L2** |
| `axis_subset_converter_1` | S 2 B → M 3 B, TDATA remap `8'b00000000,tdata[15:0]`, TUSER 1, TLAST on |
| `v_proc_ss_csc_0` | Topology **Color Space Conversion only**, 1 ppc, 8‑bit |
| `v_proc_ss_scaler_0` | Topology **Scaler only**, 1 ppc, 8‑bit, 8/8 taps, polyphase, CSC enabled |
| `v_frmbuf_wr_0` | 1 ppc, 64‑bit AXI‑MM, formats **BGR8, UYVY8, Y8, YUYV8** only, 1 plane → `S_AXI_HP0_FPD` |
| `proc_sys_reset_1..3` (inside) | per‑IP resets. `aux_reset_in` ← GPIO bits 3 (frmbuf + subset converter) / 5 (scaler ctrl) / 4 (csc) |

Data path: `mipi video_out → subset_converter → csc → scaler → frmbuf → HP0`, all at 200 MHz.
*Optional shortcut:* copy `proc create_hier_cell_CAPTURE_PIPELINE` and `create_hier_cell_GPIO` out of Mario's
`config_bd.tcl` into a scratch `.tcl`, `source` it, and call `create_hier_cell_CAPTURE_PIPELINE [current_bd_instance .] CAPTURE_PIPELINE`.
Don't source the whole file, because it builds the entire design. Still review every IP in the GUI afterwards.

### 4.4 GPIO hierarchy — `GPIO`
`axi_gpio_0`: 8 bits, all outputs, default 0, split with `xlslice`s:
bit0 `TRG_INPUT` (A7), **bit1 `ICP3_I2C_ID_SELECT` (A6), must default to 0** (AP1302 then answers at I²C 0x3C),
bit2 `SP3` (G6), bit3 frmbuf resetn, bit4 csc resetn, bit5 scaler resetn.

### 4.5 Board I/O (copy from `dualcam2`)
`axi_gpio_1` 1‑bit output, **default 1** → `fan_pwm` (F4, LVCMOS12), so the fan runs at 100 %.
`axi_gpio_2` dual 1‑bit → `wifi_en_led` (A9), `bt_en_led` (B9).
`emio_uart0_ctsn ← bt_ctsn` (B7), `emio_uart0_rtsn → bt_rtsn` (B5). `CLK48M` → E8. `system_management_wiz_0` with all alarms off.
XDC: start from `$POC/platforms/vivado/u96v2_sbc_dualcam2/xdc/pin.xdc`. Keep the pin/IOSTANDARD lines. Drop its
`set_false_path` lines: they name another BD instance and clk_wiz outputs. Re‑add false paths only if timing fails.

### 4.6 Address map
Auto‑assign is fine. Matching Mario's map makes the PoC overlay `.dtsi` diffable line by line:
GPIO `0xA003_0000`, fan `0xA004_0000`, LEDs `0xA005_0000`, sysmon `0xA008_0000`, intc `0xA009_0000`;
csirxss `0xB000_0000` (8 K), csc `0xB001_0000`, frmbuf `0xB002_0000`, scaler `0xB004_0000` (256 K).
The frmbuf master sees **HP0_DDR_LOW only** (exclude `HP0_LPS_OCM`).

### 4.7 Platform Setup (Window → Platform Setup)
- **AXI Port:** `ps8_0_axi_periph` M05…M15 (`M_AXI_GP`). `zynq_ultra_ps_e_0` `S_AXI_HPC0_FPD`/`HPC1`/`HP1`/`HP2`/`HP3`
  (`S_AXI_HP`, sptag `HPC0`/`HPC1`/`HP1`/`HP2`/`HP3`). **Not HP0.**
- **Clock:** clk_out1…5, ids 0…4, each with its `proc_sys_reset_N`, **clk_out2 default**.
- **Interrupt:** `axi_intc_0/intr`.
- **Settings:** name `u96v2_cam`, vendor `thesis`, version `1.0`.

### 4.8 Build and export
Validate → HDL wrapper → Generate BD (Global) → **Generate Bitstream** → check **WNS ≥ 0**. Record LUT/BRAM/DSP %
in §13: this is the DPU budget, and it's thesis material. Export Platform → `hw/vivado/u96v2_cam.xsa`. In the Tcl console:
```tcl
write_bd_tcl -force -include_layout $env(REPO)/hw/vivado/scripts/u96v2_cam_bd.tcl   ;# the committed "source"
validate_hw_platform -verbose $env(REPO)/hw/vivado/u96v2_cam.xsa
```
Checkpoint: `unzip -l hw/vivado/u96v2_cam.xsa` lists a `.bit` and `u96v2_cam.hwh`.

---

## 5. Step 2 — Vitis platform (.xpfm)  `[ ]`

```bash
cd $REPO/hw/platform && cp $POC/platforms/scripts/pfm.tcl .
xsct pfm.tcl -xsa ../vivado/u96v2_cam.xsa
ls xsct/u96v2_cam/u96v2_cam/export/u96v2_cam/u96v2_cam.xpfm      # → $XPFM
export XPFM=$REPO/hw/platform/xsct/u96v2_cam/u96v2_cam/export/u96v2_cam/u96v2_cam.xpfm
```
`pfm.tcl` creates an `smp_linux` domain and `-remove-boot-bsp`. Vitis doesn't build boot files or SD images here:
PetaLinux runs as a parallel branch from the **same** XSA. The two branches rejoin in the firmware recipe.

---

## 6. Step 3 — DPU overlay (v++ link) + overlay device tree  `[ ]`

### 6.1 Set up
```bash
mkdir -p $REPO/overlays/designs/dpu_b1152
ln -s ~/Avnet_2023_2/thesis_poc/common/overlays/DPUCZDX8G_ip_repo_VAI_v3.0 $REPO/overlays/dpu_ip
cp -r $POC/overlays/examples/dualcam_dpu/{Makefile,dpu_conf.vh,prj_conf,kernel_xml,scripts} $REPO/overlays/designs/dpu_b1152/
```
- `dpu_conf.vh`: `` `define B1152 ``, URAM off, RAM_USAGE_HIGH, channel augmentation on, DWCV on, `MPSOC`. Keep it as is.
- `prj_conf/prj_config_1dpu`: `freqHz=300000000:DPUCZDX8G_1.aclk`, `freqHz=600000000:DPUCZDX8G_1.ap_clk_2`,
  `sp=…M_AXI_GP0:HPC1`, `M_AXI_HP0:HP1`, `M_AXI_HP2:HP3` (HP0 stays with the frame buffer), and
  `param=compiler.addOutputTypes=hw_export` (this produces the fixed XSA).

### 6.2 Build
```bash
cd $REPO/overlays/designs/dpu_b1152 && make all PLATFORM=$XPFM
cat binary_container_1/sd_card/arch.json        # expect {"fingerprint":"0x101000017010203"} (B1152)
```
Outputs: `binary_container_1/dpu.xclbin` (BITSTREAM section stripped), `binary_container_1/dpu.xsa` (**fixed XSA**),
`sd_card/{u96v2_cam_wrapper.bit, arch.json, u96v2_cam.hwh}`. Record WNS and utilization in §13.
Check: in `binary_container_1/link/vivado/vpl/prj/prj.xpr` the DPU interrupt lands on `axi_intc_0/intr[0]`.

### 6.3 Overlay `.dtsi` (generate, then merge the hand‑fixes)
```bash
cd $REPO/overlays/designs/dpu_b1152
xsct -eval 'createdts -hw binary_container_1/dpu.xsa -zocl -overlay -compile -platform-name u96v2_cam -git-branch xlnx_rel_v2023.2 -out dt_gen'
find dt_gen -name pl.dtsi        # → copy to dt/u96v2_cam_dpu.dtsi and edit it
```
Merge from the proven PoC overlay `$POC/petalinux/project-spec/meta-user/recipes-firmware/tria-u96v2-dualcam-dpu/files/tria_u96v2_dualcam_dpu.dtsi`:
1. Header: `/dts-v1/; /plugin/;` + `#include <dt-bindings/gpio/gpio.h>` + `#include <dt-bindings/media/xilinx-vip.h>`.
2. `&fpga_full`: `firmware-name` (the `dfx_user_dts` class rewrites it to `${PN}.bit.bin`), `resets` 116–119. Keep the `afi0` node.
3. Camera: the `ap1302_osc` 48 MHz fixed clock; `&i2c1 { i2c-mux@75 { reset-gpios … } }`; `&i2csw_2 { camera@3c … sensor@0/1 … port@2 → mipi endpoint }`.
4. Mario's `0xABBEEF` fixes: CSI `compatible = "xlnx,mipi-csi2-rx-subsystem-5.0"`, `xlnx,csi-pxl-format = <0x1e>`;
   csc `"xlnx,v-vpss-csc"`; scaler `"xlnx,v-vpss-scaler-2.2"`; `XVIP_VF_YUV_422` port formats; `reset-gpios`
   on `GPIO_axi_gpio_0` bits 3/4/5; the `vcap_CAPTURE_PIPELINE…` `xlnx,video` node (`dmas = <&…v_frmbuf_wr_0 0>`).
5. **zocl:** keep the createdts version (`interrupt-parent = <&axi_intc_0>`, 32 entries). `axi_intc_0` is now
   *defined in this same overlay*, so it is probed after the bitstream is programmed.
6. **Don't** add `&zynqmp_dpsub` / DP sound nodes. DP is static now.

`shell.json`: `{ "shell_type":"XRT_FLAT", "num_slots":"1" }`.

---

## 7. Step 4 — PetaLinux project (Avnet layers reused unchanged)  `[ ]`

### 7.1 Create and import the hardware
```bash
cd $REPO
petalinux-create -t project -s ~/Avnet_2023_2/petalinux/projects/u96v2_sbc_base_2023_2.bsp -n petalinux
cd petalinux
git clone -b 2023.2 https://github.com/Avnet/meta-on-semiconductor.git project-spec/meta-on-semiconductor
petalinux-config --get-hw-description=$REPO/hw/vivado/u96v2_cam.xsa
```
In the menu: **Yocto Settings → machine** = `u96v2-sbc-dualcam`. **User Layers** → add `${PROOT}/project-spec/meta-on-semiconductor`
(meta‑avnet is already layer 0). Keep the BSP defaults: SD boot, EXT4 rootfs on `/dev/mmcblk0p2`.
**DTG → "Remove PL from device tree": leave OFF.** meta‑avnet's `system-bsp.dtsi` references `&axi_intc_0`, so the
static DT must compile *with* PL; it is trimmed after the build (§8.3). **FPGA Manager: leave OFF** (as in the BSP).

### 7.2 Mask the static‑PL assumptions of meta‑on‑semi (without editing the layer)
`project-spec/meta-user/conf/petalinuxbsp.conf`:
```
# Camera pipeline lives in the firmware overlay, not in the static DT
BBMASK += "meta-on-semiconductor/recipes-bsp/"
IMAGE_INSTALL:remove = "camera-setup dualcam-python-examples"
```
(Its device‑tree bbappend would override our `system-user.dtsi` with PL‑label references. `camera-setup` rewrites
`/boot` DTs. `run-camera` and the `ap1302` module stay.)

### 7.3 Static DT
`project-spec/meta-user/recipes-bsp/device-tree/files/system-user.dtsi` = the BSP default (`/include/ "system-conf.dtsi"`).
**Don't** copy the PoC's DP‑disable block. DP stays enabled.

### 7.4 Recipes copied from the PoC (= upstream + 2023.2 fixes)
```bash
cp -r ~/Avnet_2023_2/Vitis-AI/src/vai_petalinux_recipes/recipes-vitis-ai project-spec/meta-user/
rm -rf project-spec/meta-user/recipes-vitis-ai/glog project-spec/meta-user/recipes-vitis-ai/vart/vart_3.5_vivado.bb
cp -r $POC/petalinux/project-spec/meta-user/recipes-graphics project-spec/meta-user/   # graphviz [configure-unsafe] fix
```
(This is exactly what the PoC's `recipes-vitis-ai` is. VVAS and ROS are skipped in stage 1.)

### 7.5 Rootfs packages — append to `project-spec/meta-user/conf/user-rootfsconfig`, then tick them in `petalinux-config -c rootfs`
```
CONFIG_packagegroup-petalinux-vitis-acceleration
CONFIG_xmutil
CONFIG_vitis-ai-library
CONFIG_vitis-ai-library-dev
CONFIG_packagegroup-petalinux-qt
```
2023.2 name: `packagegroup-petalinux-vitis-acceleration` (your 2024.1 note says `…-essential`). It brings XRT and
zocl; `xmutil` pulls in dfx‑mgr. X11, matchbox, GStreamer, OpenCV, v4l‑utils and openssh already come from
meta‑avnet's image bbappend. From your PetaLinux note, apply the kernel CPU‑idle/freq‑scaling disable only if you see instability.

### 7.6 Firmware recipe
```bash
D=$REPO/overlays/designs/dpu_b1152
petalinux-create -t apps --template dfx_user_dts -n u96v2-cam-dpu --enable --srcuri \
 "$D/binary_container_1/sd_card/u96v2_cam_wrapper.bit $D/dt/u96v2_cam_dpu.dtsi $D/binary_container_1/sd_card/dpu.xclbin $D/shell.json"
```
`--srcuri` **copies** the files. After every overlay rebuild, re‑copy them, or replace them with symlinks as the PoC did.
They install to `/lib/firmware/xilinx/u96v2-cam-dpu/u96v2-cam-dpu.{bit.bin,dtbo,xclbin}` + `shell.json`.

### 7.7 Boot defaults — `project-spec/meta-user/recipes-core/images/petalinux-image-minimal.bbappend`
```
inherit populate_sdk_qt5
ROOTFS_POSTPROCESS_COMMAND += "stage1_defaults; "
stage1_defaults () {
    install -d ${IMAGE_ROOTFS}/etc/dfx-mgrd
    echo "u96v2-cam-dpu" > ${IMAGE_ROOTFS}/etc/dfx-mgrd/default_firmware
    echo "firmware: /lib/firmware/xilinx/u96v2-cam-dpu/u96v2-cam-dpu.xclbin" > ${IMAGE_ROOTFS}/etc/vart.conf
}
```
(`populate_sdk_qt5` adds qmake/moc to the SDK. The PoC's `vart.conf` pointed at a non‑existent FAT‑partition xclbin.)

---

## 8. Step 5 — Build, BOOT.BIN, static‑DTB trim, SD card  `[ ]`

### 8.1 Build
```bash
petalinux-build                                   # first from-zero build takes hours
petalinux-build --sdk && ./images/linux/sdk.sh -d $REPO/sdk
```

### 8.2 BOOT.BIN with the platform bitstream (required)
```bash
petalinux-package --boot --u-boot --force \
  --fpga $REPO/hw/vivado/u96v2_cam/u96v2_cam.runs/impl_1/u96v2_cam_wrapper.bit
bootgen -read images/linux/BOOT.BIN -arch zynqmp | grep -i destination     # must show a pl partition; ~7.3 MB file
```

### 8.3 Trim the static DTB to zero PL nodes (required, and re‑run after every `petalinux-build`)
Create `scripts/trim_static_dtb.sh` from `$POC/sdcard/trim_image_dtb.sh` with **no kept node**. It removes every
`/amba_pl@0` child, including `axi_intc_0` and meta‑avnet's static `zyxclmm_drm`, prunes their `/__symbols__`, and
repacks `image.ub`. Verify:
```bash
dumpimage -T flat_dt -p 1 -o /tmp/dt.dtb images/linux/image.ub
fdtget -l /tmp/dt.dtb /amba_pl@0                 # → nothing
dtc -I dtb -O dts /tmp/dt.dtb 2>/dev/null | grep -A4 'display@fd4a0000' | grep status   # okay (or absent)
```
*Cleaner alternative to try later (untested):* in a meta‑user `device-tree.bbappend`, set
`SRC_URI:remove = "file://system-bsp.dtsi"` and add a PS‑only copy of it plus "Remove PL from DT".

### 8.4 SD card
Ignore the `images/linux/rootfs.wic` that `petalinux-build` writes: it predates 8.2/8.3. After 8.3:
```bash
petalinux-package --wic --bootfiles "BOOT.BIN boot.scr image.ub" --images-dir images/linux
sudo dd if=images/linux/petalinux-sdimage.wic of=/dev/sdX bs=4M status=progress conv=fsync
```
Then grow the rootfs partition (gparted / `resize2fs`) to leave room for models. Alternative: adapt `$POC/sdcard/generate_sdcard.sh`.

---

## 9. Step 6 — Board bring‑up checks (in this order)  `[ ]`

```bash
# serial console 115200, or ssh root@<ip> (DHCP: the IP changes between boots)
dmesg | grep -iE 'fpga|zocl|dfx|ap1302|csi|frmbuf|xilinx-video'
xmutil listapps                              # D3: u96v2-cam-dpu, Active slot 0
cat /sys/class/fpga_manager/fpga0/state      # operating
media-ctl -p -d /dev/media0 | less           # D4: ap1302 → csi → csc → scaler → vcap linked
run_camera --help                            # Avnet meta-on-semi preview → DP (D4)
xdputil query                                # D5: B1152, fingerprint == arch.json
```
D1/D2: the desktop is on miniDP and the fan spins **before** the firmware loads; watch the boot.
Manual swap if ever needed: stop camera streams, then `xmutil unloadapp && xmutil loadapp u96v2-cam-dpu`. This is
now safe for DP, which is static. Still never unload while a camera or the DPU is in use.

---

## 10. Step 7 — MNIST on the DPU (verification model)  `[ ]`

Host, Vitis‑AI 3.5 docker (`docker_run.sh` mounts the **current directory** as `/workspace`):
```bash
mkdir -p $REPO/ml/mnist && cd $REPO/ml/mnist
cp $REPO/overlays/designs/dpu_b1152/binary_container_1/sd_card/arch.json .
cp ~/Avnet_2023_2/Vitis-AI/sandbox/{train_mnist.py,quantize_mnist.py,make_image.py} .   # PoC templates (MLP)
~/Avnet_2023_2/Vitis-AI/docker_run.sh xilinx/vitis-ai-pytorch-cpu:latest
conda activate vitis-ai-pytorch
```
1. **Model:** replace the PoC MLP with a small CNN, so the DPU conv engine is exercised:
   `Conv(1→16,3)+ReLU+MaxPool → Conv(16→32,3)+ReLU+MaxPool → Flatten → Linear(→10)`. Train to ≈99 % float.
2. **Quantize** (`pytorch_nndct.apis.torch_quantizer`): `--quant_mode calib` (≈1000 images) → `export_quant_config()`.
   Then `--quant_mode test` with batch 1 → `export_xmodel()` → `quantize_result/<Net>_int.xmodel`. Note the quantized accuracy.
3. **Compile** against *this* overlay: `vai_c_xir -x quantize_result/<Net>_int.xmodel -a arch.json -o compiled -n mnist_cnn`.
   The log should report **one DPU subgraph**. (The PoC's `b2304_arch.json` is misnamed: it is B1152. Always use the overlay's file.)
4. **Test data:** export N test images and their labels to one `.bin` (extend `make_image.py`).

Board: reuse the raw‑VART app `~/Avnet_2023_2/thesis_poc/software/mnist` (`main.cpp`, `dpu_runner.hpp`; keep the
rank‑sized index trick) in `apps/mnist_vart/`. Extend it to loop over N images and print **top‑1 accuracy** and
**ms/inference** (DPU vs the CPU reference). Build it on the board (`bash build_all.sh`) or with the SDK
(`source $REPO/sdk/environment-setup-cortexa72-cortexa53-xilinx-linux`).
**Pass (D6):** DPU accuracy is within ±0.5 % of the host‑quantized accuracy.

---

## 11. Step 8 — GUI toolchain check (D7) and an optional bridge demo  `[ ]`

- `apps/qt_hello`: one `QLabel` window. Build it with the SDK's `qmake`, or on the board (the image is self‑hosted),
  then run `DISPLAY=:0 ./qt_hello` → visible on miniDP.
- *Optional bridge to stage 2:* camera → centre ROI → grey/threshold/invert → 28×28 → DPU → digit drawn in the Qt window.
  Capture with OpenCV **`cv::CAP_V4L2`** on the vcap node (after the `run_camera`‑style `media-ctl` setup). Never use
  OpenCV's GStreamer backend (PoC SIGBUS).

---

## 12. Pitfalls carried over from thesis_poc

| PoC failure | Handled here by |
|---|---|
| BOOT.BIN without bitstream → kernel hangs on dead PL | `--fpga` (8.2) |
| PL nodes in static DT → overlay `__symbols__` clash / dead‑PL MMIO | trim to zero PL (8.3) |
| DP in overlay → blank miniDP until `loadapp`; `unloadapp` Oops | DP static (7.3) |
| Two XSAs → zocl IRQ parent missing from the bitstream → SError | one XSA; intc defined in the overlay (1, 6.3) |
| graphviz `[configure-unsafe]` on from‑zero builds | PoC bbappend (7.4) |
| xmodel fingerprint ≠ DPU → VART abort (exit 134) | compile with the overlay's `arch.json`; model‑zoo symlink via `ln -sfn` |
| Stale firmware files after an overlay rebuild | re‑copy/symlink (7.6) |
| `rootfs.wic` from the build is stale | package after 8.2/8.3 (8.4) |
| OpenCV GStreamer appsink SIGBUS | `CAP_V4L2` |
| Custom `PWM_w_Int` IP missing | not used (plain `axi_gpio` fan) |

**When stuck, diff against:** Mario's `dualcam2` BD (`$POC/platforms/vivado/u96v2_sbc_dualcam2/scripts/config_bd.tcl`),
the official Avnet BD (`~/Avnet_2023_2/hdl/boards/u96v2_sbc/dualcam/`), the PoC overlay/firmware
(`$POC/overlays/examples/dualcam_dpu`, `…/recipes-firmware/tria-u96v2-dualcam-dpu`), `thesis_poc/README.md` §14,
`thesis_poc/FILE_PIPELINE.md`. Docs: UG1144 (PetaLinux), UG1701/UG1393 (Vitis), PG338 (DPU), UG1414 (Vitis‑AI).
Upstream: github.com/AlbertaBeef/tria-vitis-platforms (2023.2) and Mario's Hackster series.

---

## 13. Log

| Date | Step | Result / numbers / deviation |
|---|---|---|
| | §4 | WNS: · LUT/BRAM/DSP %: · |
| | §6 | fingerprint: · WNS: · utilization: · |
| | §7 | layer commits — meta-avnet: · meta-on-semiconductor: · |
| | §10 | float acc: · quant acc: · DPU acc: · DPU ms: · CPU ms: · |
