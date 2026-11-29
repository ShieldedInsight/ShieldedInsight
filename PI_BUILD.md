# True Path Collective — Raspberry Pi build (go-trader, 24/7)

go-trader is light: a Go binary at ~8 MB idle that runs short Python checks (~220 MB peak for
~30 s per cycle). The build is about **staying up** (power, storage, network, time), not speed.
Prices are rough late-2026 estimates; check before buying.

## Parts

| # | Part | Recommended | Why | ~Price |
|---|---|---|---|---|
| 1 | Computer | **Raspberry Pi 5, 8 GB** (4 GB is enough; a Pi 4 with 4 GB+ works) | headroom for Python checks, OpenBB, a local dashboard | $80 (8 GB) |
| 2 | Power | **Official Raspberry Pi 27 W USB-C PSU** | under-powered Pis corrupt storage and throttle | $12 |
| 3 | Cooling | **Official Pi 5 Active Cooler** | stays cool in a closed case 24/7 | $5 |
| 4 | Storage | **NVMe SSD 256–512 GB + M.2 HAT+** (or your 1 TB drive if it is a USB SSD) | SQLite state and price archive; SD cards wear out under constant writes | $12 HAT + $30–45 SSD |
| 5 | Case | case that fits the M.2 HAT+ and Active Cooler (e.g. Pimoroni NVMe Base case, Argon ONE V3 M.2) | protection and airflow | $15–45 |
| 6 | Clock battery | **Official Pi 5 RTC battery** (rechargeable ML-2020 on the J5 connector) | correct time right after a power cut, before NTP | $5 |
| 7 | Backup power | small UPS (e.g. APC BE425M, ~425 VA) or a Pi UPS HAT | rides through short outages; shuts down cleanly on long ones | $50–75 |
| 8 | Network | Cat 6 Ethernet cable to the router | steadier than Wi-Fi | $5–10 |
| 9 | Setup only | 32 GB A2 microSD + a USB card reader | first boot / recovery card | $10 |
| 10 | Optional | USB stick or second SSD | nightly backup of `state.db` and configs | $10–20 |

Total ≈ **$200–300** with the UPS. If your 1 TB drive is a **USB SSD**, use it as #4 and skip the
NVMe parts; if it is an **SD card**, use it only as the recovery card.

## Software (in this order)

1. Raspberry Pi Imager → **Raspberry Pi OS Lite (64-bit)**; set hostname `trader`, enable SSH
   (key login), your user, time zone `America/New_York`.
2. Boot from NVMe/USB SSD (Pi 5: `sudo rpi-eeprom-config --edit`, `BOOT_ORDER=0xf416`), then
   `sudo apt update && sudo apt full-upgrade -y && sudo apt install -y git sqlite3 chrony`.
3. `curl -LsSf https://astral.sh/uv/install.sh | sh` (Python 3.12+ via uv); Go: install the
   linux-arm64 tarball from go.dev (go-trader needs **Go 1.26.2**).
4. go-trader exactly as in its README: clone, `uv sync --no-dev`, `cd scheduler && go build`,
   `./go-trader init` (**paper**; TopStep MES/MNQ; portfolio drawdown 4 %), `--once` smoke test,
   then `sudo bash scripts/install-service.sh` (systemd, `Restart=always`). Never `--mode=live`
   until four clean paper weeks.
5. Tailscale on the Pi and iPad; reach the status page (port 8099) only over Tailscale.
6. Discord or Telegram bot for hourly summaries and trade alerts (token in the service's env
   file, never in git).
7. Heartbeat: a free healthchecks.io check pinged by a cron job each hour, so you get an alert
   if the Pi or the bot goes silent.
8. Backups: nightly `sqlite3 state.db ".backup ..."` to the backup drive; keep 14 days.
9. Updates: turn off go-trader's auto-update-on-reply for now; update on weekends only
   (`bash scripts/update.sh --restart`), never during the session.
