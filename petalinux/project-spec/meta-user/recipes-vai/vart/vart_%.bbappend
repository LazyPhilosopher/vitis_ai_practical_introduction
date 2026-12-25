# Tell the runtime where OUR xclbin lies
do_install:append() {
    echo "firmware: ${libdir}/dpu.xclbin" > ${D}${sysconfdir}/vart.conf
}

