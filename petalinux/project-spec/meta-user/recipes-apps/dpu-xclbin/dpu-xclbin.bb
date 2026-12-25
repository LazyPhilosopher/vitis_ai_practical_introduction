SUMMARY = "The description of our DPU, for the runtime"
SECTION = "PETALINUX/apps"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

# The file comes from the link in hw/dpu. TOPDIR is petalinux/build.
FILESEXTRAPATHS:prepend := "${TOPDIR}/../../hw/dpu/build:"
SRC_URI = "file://dpu.xclbin"

S = "${WORKDIR}"

do_install() {
    install -d ${D}${libdir}
    install -m 0644 ${S}/dpu.xclbin ${D}${libdir}/
}

FILES:${PN} = "${libdir}/dpu.xclbin"

