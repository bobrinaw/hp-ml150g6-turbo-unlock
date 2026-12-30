# SPDX-License-Identifier: GPL-2.0-only
import os, signal, time
from pathlib import Path

stop = False
def finish(*args):
    global stop
    stop = True

signal.signal(signal.SIGTERM, finish)
signal.signal(signal.SIGINT, finish)

def read(cpu, reg):
    with open(f"/dev/cpu/{cpu}/msr", "rb", buffering=0) as f:
        data = os.pread(f.fileno(), 8, reg)
    if len(data) != 8:
        raise IOError("MSR read failed")
    return int.from_bytes(data, "little")

def write(cpu, reg, value):
    with open(f"/dev/cpu/{cpu}/msr", "r+b", buffering=0) as f:
        n = os.pwrite(f.fileno(), value.to_bytes(8, "little"), reg)
    if n != 8 or read(cpu, reg) != value:
        raise IOError(f"CPU {cpu} MSR {reg:#x} verify failed")

def temperature():
    values = [int(p.read_text()) for p in sensors]
    if min(values) <= 0 or max(values) >= 80000:
        raise RuntimeError(f"Temperature stop: {values}")
    return max(values) / 1000

base = Path("/sys/devices/system/cpu")
if (base/"online").read_text().strip() != "0-15":
    raise RuntimeError("Unexpected CPU topology")
if "X5560" not in Path("/proc/cpuinfo").read_text():
    raise RuntimeError("Unexpected CPU model")
for i in range(16):
    if int((base/f"cpu{i}/topology/physical_package_id").read_text()) != (i//4)%2:
        raise RuntimeError("Unexpected socket mapping")

sensors = sorted(Path("/sys/devices/platform").glob("coretemp.*/hwmon/hwmon*/temp*_input"))
if len(sensors) < 8:
    raise RuntimeError("Missing coretemp sensors")
print("Preflight C:", temperature())

plan = [(i, 0x1a0, 0x4000850089, 0x850089) for i in (0, 4)]
plan += [(i, 0x199, 0x15, 0x16) for i in range(16)]
for i, reg, old, new in plan:
    if read(i, reg) != old:
        raise RuntimeError(f"Unexpected CPU {i} MSR {reg:#x}")

saved = []
try:
    for i, reg, old, new in plan:
        if stop:
            raise SystemExit
        saved.append((i, reg, old))
        write(i, reg, new)
    print("TURBO ON: 2 sockets, 16 threads")
    while not stop:
        temperature()
        time.sleep(2)
finally:
    failed = []
    for i, reg, old in reversed(saved):
        try:
            write(i, reg, old)
        except Exception as e:
            failed.append((i, hex(reg), str(e)))
    if failed:
        raise RuntimeError(f"RESTORE FAILED: {failed}")
    print("RESTORE OK")
