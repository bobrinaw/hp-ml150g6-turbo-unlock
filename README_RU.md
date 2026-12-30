# hp-ml150g6-turbo-unlock

[![License: GPL v2](https://img.shields.io/badge/License-GPL_v2-blue.svg)](LICENSE)

[English](README.md)

Служба systemd для HP ProLiant ML150 G6 с двумя Xeon X5560, отключённым Turbo Boost и недоступным драйвером cpufreq. Снимает запрет Turbo на каждом сокете и запрашивает турборежим на 16 логических процессорах.

> **Экспериментальный проект.** Прямая запись в MSR может вызвать зависание сервера. По возможности включайте Turbo через BIOS. Подготовьте доступ к удалённой консоли или физический доступ. При зависании, SIGKILL или ошибке записи откат может не сработать. Служба не прошивает BIOS и не меняет лимиты мощности.

## Замеры на одном сервере

HP ProLiant ML150 G6 · BIOS O21 (2011-01-18) · 2 × Xeon X5560 · Debian 13 · Linux 6.12 · 8 ядер / 16 потоков

| Нагрузка | База | Turbo | Пик температуры |
|---|---:|---:|---:|
| 1 поток, 10 с | 2800 MHz | 3171 MHz | 53 °C |
| 16 потоков, 15 с | 2800 MHz | 3067 MHz | 64 °C |

После снятия одного запрета CPU 0 оставался на 2800 МГц. После запроса турборежима получили 3171 МГц. Под полной нагрузкой во всех четырёх трёхсекундных замерах turbostat показал 3067 МГц при занятости 100%. За базу для полной нагрузки взята номинальная частота. Длительную стабильность и прирост FPS эти тесты не измеряют.

## Условия запуска

- Сокет 0 использует CPU 0–3, 8–11. Сокет 1 использует CPU 4–7, 12–15.
- `IA32_MISC_ENABLE` (0x1A0), CPU 0 / 4: `0x4000850089 → 0x850089`.
- `IA32_PERF_CTL` (0x199), CPU 0–15: `0x15 → 0x16`.
- Минимум восемь показаний coretemp. Проверка каждые две секунды. При ошибке датчика, температуре ≥80 °C или штатной остановке служба пытается восстановить исходные регистры. После сбоя перезапуск ручной.

Не обходите предварительные проверки и не запускайте параллельно другие утилиты записи MSR. Модель платы и версия BIOS автоматически не проверяются. Другие процессоры и платы не тестировались.

## Тесты без root и реального оборудования

```bash
python3 -B -m unittest -v
```

## Первый запуск на Debian 13

Проверьте содержимое обоих файлов. Выполните в каталоге проекта. Если служба уже установлена, пропустите установку.

```bash
sudo apt install python3 kmod linux-cpupower
sudo install -m 0755 xeon-turbo.py /usr/local/sbin/xeon-turbo.py
sudo install -m 0644 xeon-turbo.service /etc/systemd/system/xeon-turbo.service
sudo systemctl daemon-reload
sudo systemctl start xeon-turbo
sudo journalctl -u xeon-turbo -b -n 20 --no-pager
sudo turbostat --quiet --interval 2 --num_iterations 5 --show CPU,Busy%,Bzy_MHz,CoreTmp
```

Проверьте строку `TURBO ON` и частоту `Bzy_MHz` под нагрузкой. До включения автозагрузки остановите службу и проверьте откат. Если журнал сообщает `RESTORE FAILED`, проверьте регистры до продолжения.

```bash
sudo systemctl stop xeon-turbo
sudo journalctl -u xeon-turbo -b -n 10 --no-pager
```

После подтверждения `RESTORE OK` можно включить автозапуск.

```bash
sudo systemctl enable --now xeon-turbo
```

## Отключение и удаление

```bash
sudo systemctl disable --now xeon-turbo
sudo journalctl -u xeon-turbo -b -n 10 --no-pager
```

После проверки отката удалите только два установленных файла.

```bash
sudo rm /etc/systemd/system/xeon-turbo.service /usr/local/sbin/xeon-turbo.py
sudo systemctl daemon-reload
```

## Документация

- [Intel Xeon 5500 datasheet, §7.4](https://www.intel.com/content/dam/www/public/us/en/documents/datasheets/xeon-5500-vol-1-datasheet.pdf)
- [Intel SDM, Vol. 4, Nehalem MSRs](https://www.intel.com/content/dam/develop/external/us/en/documents/335592-sdm-vol-4.pdf)
- [Linux coretemp](https://docs.kernel.org/hwmon/coretemp.html)
