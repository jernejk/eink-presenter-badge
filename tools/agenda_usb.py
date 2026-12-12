"""Read the Waveshare agenda badge or sync its Brisbane clock using macOS USB serial."""
import argparse
import datetime as dt
import fcntl
import os
import select
import struct
import termios
import time
import tty


def status(fd, command):
    # End any partial line left by another device's USB discovery probes.
    os.write(fd, b"\n" + command + b"\n")
    deadline = time.monotonic() + 10
    buf = b""
    clock = None
    while time.monotonic() < deadline:
        if not select.select([fd], [], [], .25)[0]:
            continue
        chunk = os.read(fd, 4096)
        if not chunk:
            raise OSError("Board disconnected")
        lines = (buf + chunk).split(b"\n")
        buf = lines.pop()
        for line in lines:
            line = line.strip().decode("ascii", "replace")
            if line.startswith("BOARD clock="):
                clock = line
            if clock and line.startswith("BOARD view="):
                return clock, line
    raise TimeoutError("No agenda badge response. Check the port and stop other serial readers.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["status", "sync"])
    parser.add_argument("--port", required=True)
    args = parser.parse_args()
    fd = os.open(args.port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    original = termios.tcgetattr(fd)
    try:
        tty.setraw(fd, termios.TCSANOW)
        mode = termios.tcgetattr(fd)
        mode[4:6] = [termios.B115200] * 2
        mode[2] = (mode[2] | termios.CLOCAL) & ~termios.HUPCL
        termios.tcsetattr(fd, termios.TCSANOW, mode)
        fcntl.ioctl(fd, termios.TIOCMBIC, struct.pack("i", termios.TIOCM_DTR | termios.TIOCM_RTS))
        termios.tcflush(fd, termios.TCIFLUSH)
        clock, view = status(fd, b"STATUS")
        if args.command == "sync":
            now = int(time.time())
            clock, view = status(fd, f"CLOCK {now}".encode())
            expected = dt.datetime.fromtimestamp(now, dt.timezone(dt.timedelta(hours=10)))
            actual = dt.datetime.strptime(clock, "BOARD clock=%Y-%m-%d %H:%M:%S AEST")
            if abs((actual - expected.replace(tzinfo=None)).total_seconds()) > 10:
                raise ValueError("Board clock did not sync")
        print(clock, view, sep="\n")
    finally:
        original[2] &= ~termios.HUPCL
        termios.tcsetattr(fd, termios.TCSANOW, original)
        os.close(fd)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
