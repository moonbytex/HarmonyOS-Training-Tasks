#!/usr/bin/env python3
import argparse
import json
import os
import socket
from pathlib import Path
import subprocess
from datetime import datetime

ROOT = Path(__file__).resolve().parent
SLOT = int(os.environ.get("HARMONY_SLOT", "0"))
if SLOT not in range(4):
    raise SystemExit("HARMONY_SLOT must be 0, 1, 2 or 3")
BASE_STATE = ROOT / "state"
STATE = BASE_STATE if SLOT == 0 else BASE_STATE / f"emu{SLOT}"
NAME = "harmony-linux-desktop" + (f"-{SLOT}" if SLOT else "")
INSTANCE = "linux_smoke_api26" if SLOT == 0 else f"linux_eval_api26_{SLOT}"
OUTPUT = ROOT / "output" if SLOT == 0 else ROOT / "output" / f"emu{SLOT}"
CONFIG = ROOT / "config" if SLOT == 0 else ROOT / "config" / f"emu{SLOT}"
HDC_PORT, VNC_PORT, NOVNC_PORT = 10001 + SLOT * 10, 5901 + SLOT, 6080 + SLOT
IMAGE = "harmony-emulator:26.0.0-ubuntu22.04-vnc"
HDC = "/opt/harmony-clt/sdk/default/openharmony/toolchains/hdc"
SERVER = "127.0.0.1:18710"
TARGET = f"127.0.0.1:{HDC_PORT}"


def prepare_directories():
    for directory in (STATE / "home/instances", OUTPUT, CONFIG):
        directory.mkdir(parents=True, exist_ok=True)


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def bind(args, source, target):
    source = Path(source)
    if not source.exists():
        raise SystemExit(f"Missing mount source: {source}")
    args.extend(["--mount", f"type=bind,src={source},dst={target},readonly"])


def create_container():
    found = subprocess.run(
        ["docker", "container", "inspect", NAME], capture_output=True, text=True
    )
    if found.returncode == 0:
        started = not json.loads(found.stdout)[0]["State"]["Running"]
        if started:
            prepare_directories()
            run("docker", "start", NAME)
        print(f"Container ready: {NAME}")
        return started
    prepare_directories()
    for port in (HDC_PORT, VNC_PORT, NOVNC_PORT):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError as error:
                raise SystemExit(f"Port {port} is already occupied: {error}") from error
    args = [
        "docker", "run", "-d", "--pull=never", "--name", NAME,
        "--network", "host", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", f"{os.getuid()}:{os.getgid()}",
        "--cpus", "4", "--memory", "12g", "--memory-swap", "16g",
        "--pids-limit", "1024", "--shm-size", "1g",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=512m",
    ]
    devices = ["/dev/kvm", "/dev/dri/renderD128", "/dev/nvidia0", "/dev/nvidiactl", "/dev/nvidia-modeset"]
    for group in sorted({Path(p).stat().st_gid for p in devices}):
        args.extend(["--group-add", str(group)])
    for device in devices:
        args.append(f"--device={device}:{device}:rw")
    args.extend(["--mount", f"type=bind,src={STATE / 'home'},dst=/home/emulator"])
    args.extend(["--mount", f"type=bind,src={OUTPUT},dst=/output"])
    bind(args, CONFIG, "/config")
    if SLOT:
        bind(args, ROOT / "entrypoint.sh", "/usr/local/bin/entrypoint.sh")
        bind(args, ROOT / "harmony-start", "/usr/local/bin/harmony-start")
    args.extend(["--env", f"DISPLAY=:{99 + SLOT}", "--env", f"HDC_PORT={HDC_PORT}",
                 "--env", f"EMULATOR_NAME={INSTANCE}", "--env", f"VNC_PORT={VNC_PORT}",
                 "--env", f"NOVNC_PORT={NOVNC_PORT}",
                 "--health-cmd", f"curl -fsS http://127.0.0.1:{NOVNC_PORT}/vnc.html >/dev/null || exit 1"])
    bind(args, ROOT / "secrets/vnc-password", "/run/secrets/vnc-password")
    bind(args, os.environ.get("HARMONY_CLT", Path.home() / "command-line-tools"), "/opt/harmony-clt")
    bind(args, os.environ.get("HARMONY_SDK", Path.home() / "Library/Huawei/Sdk"), "/opt/harmony-images")

    libraries = Path("/usr/lib/x86_64-linux-gnu")
    patterns = [
        "libEGL_nvidia.so*", "libGLESv1_CM_nvidia.so*", "libGLESv2_nvidia.so*", "libGLX_nvidia.so*",
        "libnvidia-allocator.so*", "libnvidia-eglcore.so*", "libnvidia-glcore.so*",
        "libnvidia-glsi.so*", "libnvidia-tls.so*", "libnvidia-gpucomp.so*",
        "libnvidia-glvkspirv.so*", "libnvidia-egl-gbm.so*",
    ]
    driver_files = sorted({p for pattern in patterns for p in libraries.glob(pattern)})
    if not driver_files:
        raise SystemExit("NVIDIA driver libraries not found")
    for library in driver_files:
        bind(args, library.resolve(), f"/opt/nvidia/lib/{library.name}")
    bind(args, (libraries / "gbm/nvidia-drm_gbm.so").resolve(),
         "/opt/nvidia/lib/gbm/nvidia-drm_gbm.so")
    bind(args, "/usr/share/glvnd/egl_vendor.d/10_nvidia.json", "/opt/nvidia/egl/10_nvidia.json")
    bind(args, "/usr/share/egl/egl_external_platform.d/15_nvidia_gbm.json",
         "/opt/nvidia/platform/15_nvidia_gbm.json")
    args.append(IMAGE)
    run(*args)
    ((ROOT if SLOT == 0 else STATE) / "runtime-mounts.json").write_text(
        json.dumps({"image": IMAGE, "driver_files": [str(p) for p in driver_files],
                    "home": str(STATE / "home")}, indent=2) + "\n"
    )
    return True


def create_instance():
    create_container()
    run("docker", "exec", NAME, "bash", "-c",
        'for attempt in $(seq 1 100); do xdpyinfo -display "$DISPLAY" >/dev/null 2>&1 && exit 0; sleep 0.2; done; exit 1',
        timeout=30)
    if (STATE / "home/instances" / INSTANCE / "config.ini").exists():
        print(f"Instance already exists: {INSTANCE}")
        return
    run("docker", "exec", NAME, "/opt/harmony-emulator/Emulator", "-create", INSTANCE,
        "-deviceType", "Phone", "-osVersion", "HarmonyOS 7.0.0(26.0.0)",
        "-instancePath", "/home/emulator/instances", "-imageRoot", "/opt/harmony-images",
        "-screen", "1080 2340 480 6.5", "-memory", "8", "-storage", "8", "-hotBoot", "false",
        timeout=180)
    config = STATE / "home/instances" / INSTANCE / "config.ini"
    if not config.is_file():
        raise SystemExit(f"Emulator did not create {config}; inspect its output before retrying")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["container", "create", "boot", "connect", "status", "stop", "shell", "password", "screenshot"])
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.action == "container":
        create_container()
    elif args.action == "create":
        create_instance()
    elif args.action == "boot":
        started = create_container()
        if started and (CONFIG / "autostart").is_file():
            # Let the entrypoint start it; do not race a second Emulator process.
            run("docker", "exec", NAME, "bash", "-c",
                'for attempt in $(seq 1 100); do pgrep -x Emulator >/dev/null && exit 0; sleep 0.2; done; exit 1',
                timeout=30)
            print("Emulator started by container autostart")
            return
        active = subprocess.run(
            ["docker", "exec", NAME, "pgrep", "-x", "Emulator"],
            capture_output=True, text=True
        )
        if active.returncode == 0:
            print("Emulator is already running")
            return
        run("docker", "exec", "-d", NAME, "/bin/bash", "-c",
            "exec /usr/local/bin/harmony-start > /output/emulator.log 2>&1")
    elif args.action == "connect":
        run("docker", "exec", NAME, HDC, "-s", SERVER, "tconn", TARGET)
    elif args.action == "status":
        run("docker", "ps", "--filter", f"name=^{NAME}$", "--format", "{{.Names}} {{.Status}}")
        run("docker", "exec", NAME, HDC, "-s", SERVER, "list", "targets", "-v")
    elif args.action == "stop":
        run("docker", "exec", NAME, "/opt/harmony-emulator/Emulator",
            "-stop", INSTANCE, "-instancePath", "/home/emulator/instances")
    elif args.action == "shell":
        run("docker", "exec", NAME, HDC, "-s", SERVER, "-t", TARGET, "shell", *args.command)
    elif args.action == "password":
        print((ROOT / "secrets/vnc-password").read_text().strip())
    elif args.action == "screenshot":
        name = f"screen-{datetime.now():%Y%m%d-%H%M%S}.jpeg"
        run("docker", "exec", NAME, HDC, "-s", SERVER, "-t", TARGET,
            "shell", "snapshot_display", "-f", "/data/local/tmp/linux-smoke.jpeg")
        run("docker", "exec", NAME, HDC, "-s", SERVER, "-t", TARGET,
            "file", "recv", "/data/local/tmp/linux-smoke.jpeg", f"/output/{name}")
        destination = OUTPUT / name
        if not destination.exists() or destination.stat().st_size == 0:
            raise SystemExit("Screenshot file was not downloaded")
        print(destination)


if __name__ == "__main__":
    main()
