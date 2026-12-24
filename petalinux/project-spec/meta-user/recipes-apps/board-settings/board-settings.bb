#
# This file is the board-settings recipe.
#

SUMMARY = "Our own settings: which services start by themselves"
SECTION = "PETALINUX/apps"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://10-board-settings.preset"

S = "${WORKDIR}"

do_install() {
    # On: our list, read during the image build
    install -d ${D}${systemd_unitdir}/system-preset
    install -m 0644 ${S}/10-board-settings.preset ${D}${systemd_unitdir}/system-preset/

    # Off: a link to nowhere, the same as "systemctl mask"
    install -d ${D}${sysconfdir}/systemd/system
    for unit in tcf-agent.service inetd.busybox.service \
                rpcbind.service rpcbind.socket nfs-statd.service; do
        ln -s /dev/null ${D}${sysconfdir}/systemd/system/$unit
    done
}

FILES:${PN} += "${systemd_unitdir}/system-preset"
