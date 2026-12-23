FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI:append = " file://system-user.dtsi"

require ${@'device-tree-sdt.inc' if d.getVar('SYSTEM_DTFILE') != '' else ''}

# Our own facts, added after Avnet's file
SRC_URI:append = " file://u96v2-cam.dtsi"

add_our_facts () {
    cp ${WORKDIR}/u96v2-cam.dtsi ${DT_FILES_PATH}/
    echo '#include "u96v2-cam.dtsi"' >> ${DT_FILES_PATH}/${BASE_DTS}.dts
}
do_configure[postfuncs] += "add_our_facts"

