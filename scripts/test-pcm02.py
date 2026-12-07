#!/usr/bin/env python3
"""Build and exercise PCM-02 in a new host-only directory."""
import os
from pathlib import Path
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main(out):
    out.mkdir()
    out = out.resolve()
    src = ROOT / "audio/pcm-bridge/transport"
    exe = out / "transport_test"
    subprocess.run(["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(src / "transport.c"), str(src / "transport_test.c"),
                    "-o", str(exe)], check=True)
    subprocess.run(["javac", "--release", "8", "-d", str(out),
                    str(src / "Pcm02Producer.java")], check=True)
    cls = (out / "Pcm02Producer.class").read_bytes()
    if cls[6:8] != b"\x00\x34":
        raise RuntimeError("not Java 8 class version 52")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(10)
        port = listener.getsockname()[1]
        java = subprocess.Popen(["java", "-cp", str(out), "Pcm02Producer", str(port)],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            with listener.accept()[0] as connection:
                connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                fd = connection.fileno()
                subprocess.run([str(exe), str(fd)], pass_fds=(fd,), check=True, timeout=30)
            log, _ = java.communicate(timeout=10)
            print(log, end="")
            if java.returncode != 0 or "PCM02_JAVA_CLEAN_EOF" not in log:
                raise RuntimeError("Java producer did not exit cleanly")
        finally:
            if java.poll() is None:
                java.kill()
                java.wait()
    print("PCM02_HOST_GATE=PASS")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
