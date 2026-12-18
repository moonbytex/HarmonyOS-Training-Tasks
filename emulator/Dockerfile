FROM nvidia/cuda@sha256:80d4d9ac041242f6ae5d05f9be262b3374e0e0b8bb5a49c6c3e94e192cde4a44

ARG DEBIAN_FRONTEND=noninteractive
ARG EMULATOR_UID=1000
ARG EMULATOR_GID=1000

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl tini procps iproute2 python3 python3-pil \
    xvfb x11vnc openbox novnc websockify x11-utils x11-xserver-utils xdotool xauth dbus-x11 \
    fonts-dejavu-core fonts-noto-cjk mesa-utils \
    libatomic1 libpulse0 libegl1 libgbm1 libgl1 libgl1-mesa-dri libglx-mesa0 \
    libpng16-16 libfontconfig1 libfreetype6 libglib2.0-0 libdbus-1-3 \
    libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
    libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 \
    libsm6 libice6 libxkbcommon-x11-0 libxkbcommon0 libxrender1 \
    libxi6 libxcursor1 libxrandr2 libxinerama1 libxss1 libxtst6 libasound2 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid "$EMULATOR_GID" emulator \
    && useradd --uid "$EMULATOR_UID" --gid "$EMULATOR_GID" \
        --create-home --home-dir /home/emulator --shell /bin/bash emulator \
    && dpkg-query -W > /opt/installed-packages.tsv

RUN sed -i \
      -e 's|http://archive.ubuntu.com/ubuntu|https://repo.huaweicloud.com/ubuntu|g' \
      -e 's|http://security.ubuntu.com/ubuntu|https://repo.huaweicloud.com/ubuntu|g' \
      /etc/apt/sources.list \
    && apt-get update && apt-get install -y --no-install-recommends \
    libqt5gui5 libqt5widgets5 libqt5svg5 libqt5xml5 libqt5multimedia5 libqt5printsupport5 patchelf \
    && rm -rf /var/lib/apt/lists/* \
    && dpkg-query -W > /opt/installed-packages.tsv

COPY --chown=emulator:emulator --from=emulator-tools / /opt/harmony-emulator/
RUN patchelf --set-rpath '$ORIGIN/lib:$ORIGIN' /opt/harmony-emulator/Emulator \
    && rm -f /opt/harmony-emulator/lib/libQt5*.so.5 \
    && rm -rf /opt/harmony-emulator/plugins

COPY entrypoint.sh harmony-start /usr/local/bin/
RUN chmod 755 /usr/local/bin/entrypoint.sh /usr/local/bin/harmony-start

ENV HOME=/home/emulator \
    DISPLAY=:99 \
    XDG_RUNTIME_DIR=/tmp/runtime-emulator \
    LANG=C.UTF-8 \
    TZ=Asia/Shanghai \
    PATH=/opt/harmony-emulator:/opt/harmony-clt/sdk/default/openharmony/toolchains:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    LD_LIBRARY_PATH=/opt/nvidia/lib:/opt/harmony-emulator:/opt/harmony-emulator/lib:/usr/lib/x86_64-linux-gnu \
    __EGL_VENDOR_LIBRARY_FILENAMES=/opt/nvidia/egl/10_nvidia.json:/usr/share/glvnd/egl_vendor.d/50_mesa.json \
    GBM_BACKENDS_PATH=/opt/nvidia/lib/gbm \
    __EGL_EXTERNAL_PLATFORM_CONFIG_DIRS=/opt/nvidia/platform \
    QT_PLUGIN_PATH=/usr/lib/x86_64-linux-gnu/qt5/plugins \
    QT_QPA_PLATFORM_PLUGIN_PATH=/usr/lib/x86_64-linux-gnu/qt5/plugins/platforms \
    QT_XCB_GL_INTEGRATION=xcb_glx \
    __GLX_VENDOR_LIBRARY_NAME=mesa \
    DEVECO_SDK_HOME=/opt/harmony-clt/sdk \
    DEVECO_CLI_REGION_DIR=/home/emulator/.config/deveco-cli

USER emulator
WORKDIR /home/emulator
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:6080/vnc.html >/dev/null || exit 1
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "/usr/local/bin/entrypoint.sh"]
