# hp-ml150g6-turbo-unlock

[![License: GPL v2](https://img.shields.io/badge/License-GPL_v2-blue.svg)](LICENSE)

[Читать по-русски](README_RU.md)

A Linux systemd service for a dual Xeon X5560 HP ProLiant ML150 G6 with Turbo Boost disabled and no working cpufreq driver. It clears the Turbo Disable bit on each socket and requests the turbo performance state on 16 logical CPUs.

> **Experimental.** Direct MSR writes can hang a server. Prefer the firmware setting when available. Keep a recovery console or physical access ready. A crash, SIGKILL or failed write can prevent rollback. No firmware flashing or power-limit changes.

## Measured on one server

HP ProLiant ML150 G6 · BIOS O21 (2011-01-18) · 2 × Xeon X5560 · Debian 13 · Linux 6.12 · 8 cores / 16 threads

| Load | Reference | Turbo | Peak observed |
|---|---:|---:|---:|
| 1 thread, 10 s | 2800 MHz | 3171 MHz | 53 °C |
| 16 threads, 15 s | 2800 MHz | 3067 MHz | 64 °C |

Clearing the disable bit alone left CPU 0 at 2800 MHz. Adding the performance request gave 3171 MHz. Under full load, all four 3-second turbostat samples showed 3067 MHz at 100% busy. The full-load reference is the nominal frequency. These short tests measure clock speed only. Sustained stability and game performance need separate testing.

## Exact hardware assumptions

- Socket 0 uses CPUs 0–3, 8–11. Socket 1 uses CPUs 4–7, 12–15.
- `IA32_MISC_ENABLE` (0x1A0), CPU 0 / 4: `0x4000850089 → 0x850089`.
- `IA32_PERF_CTL` (0x199), CPU 0–15: `0x15 → 0x16`.
- At least eight coretemp readings. The service checks every two seconds and attempts to restore the original registers on a sensor error, a reading ≥80 °C or a normal stop. Restart is manual after a fault.

Do not bypass preflight checks or run alongside other MSR writers. Motherboard and BIOS version are not automatically checked. Other CPUs and boards are untested.

## Test without root or hardware

```bash
python3 -B -m unittest -v
```

## First run on Debian 13

Review both files first. Run from the repository directory. Skip installation if this service is already installed.

```bash
sudo apt install python3 kmod linux-cpupower
sudo install -m 0755 xeon-turbo.py /usr/local/sbin/xeon-turbo.py
sudo install -m 0644 xeon-turbo.service /etc/systemd/system/xeon-turbo.service
sudo systemctl daemon-reload
sudo systemctl start xeon-turbo
sudo journalctl -u xeon-turbo -b -n 20 --no-pager
sudo turbostat --quiet --interval 2 --num_iterations 5 --show CPU,Busy%,Bzy_MHz,CoreTmp
```

Check for `TURBO ON` and inspect `Bzy_MHz` under load. Stop and verify rollback before enabling at boot. If the journal reports `RESTORE FAILED`, check the registers before proceeding.

```bash
sudo systemctl stop xeon-turbo
sudo journalctl -u xeon-turbo -b -n 10 --no-pager
```

After confirming `RESTORE OK`, optionally enable at boot.

```bash
sudo systemctl enable --now xeon-turbo
```

## Disable and remove

```bash
sudo systemctl disable --now xeon-turbo
sudo journalctl -u xeon-turbo -b -n 10 --no-pager
```

After verifying rollback, remove only the two installed files.

```bash
sudo rm /etc/systemd/system/xeon-turbo.service /usr/local/sbin/xeon-turbo.py
sudo systemctl daemon-reload
```

## References

- [Intel Xeon 5500 datasheet, §7.4](https://www.intel.com/content/dam/www/public/us/en/documents/datasheets/xeon-5500-vol-1-datasheet.pdf)
- [Intel SDM, Vol. 4, Nehalem MSRs](https://www.intel.com/content/dam/develop/external/us/en/documents/335592-sdm-vol-4.pdf)
- [Linux coretemp](https://docs.kernel.org/hwmon/coretemp.html)
