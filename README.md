# cubo-monitor

**English** | [Português](README.pt-BR.md)

Turns a cheap "Smart Weather Clock" cube (ESP8266, 240×240 screen) into a desk assistant with eyes. No custom firmware: a Python script draws an animated GIF and uploads it to the cube's photo gallery over HTTP.

![The cube on a desk, with green eyes and the next meeting on screen](photos/1-normal-green.jpg)

The story behind it: [read the article](article/en.md).

## What it shows

- Time and current temperature
- Next meeting today, across any number of calendars
- Next rain in the coming 24 hours: the first hour with a 50% or higher chance or, if there is none, the hour with the highest chance. It appears as a rain cloud with the chance and the hour, such as "100% / 17h", plus the day of the week if it is tomorrow ("dom 16h")
- Important unread emails from the last 24 hours (optional)

The eyes change with the situation:

| Eyes | When |
|---|---|
| Green | Normal |
| Amber | A meeting starts within 15 minutes, or started up to 5 minutes ago |
| Red and sleepy | Bedtime, 22:30 to 6:00 |
| Blue and restless, with rain | One minute out of every five, when the chance of rain is 50% or more within the next 12 hours |

If several apply, meetings come first, then bedtime, then rain.

| Meeting | Rain | Bedtime |
|---|---|---|
| ![Amber eyes](photos/2-meeting-amber.jpg) | ![Blue eyes and raindrops](photos/3-rain-blue.jpg) | ![Sleepy red eyes](photos/4-bedtime-red.jpg) |

The on-screen text and the code comments are in Portuguese. The text is set in `texto_reuniao()`, `texto_emails()`, `texto_chuva()`, `SEM_CLIMA`, `DIAS`, `montar_gif()` and `main()`.

## Will it work with my cube?

I tested it with [this one](https://www.aliexpress.com/item/1005011924447121.html). Sellers can change hardware and firmware without notice. Open your cube's IP address in a browser and go to `/photo`: you need a "Photo Manager" page that accepts 240×240 GIFs.

## Setup

You need Linux or WSL, Python 3.10 or later, and the DejaVu Sans or Liberation Sans font.

```bash
git clone https://github.com/paulosrl/cubo-monitor.git
cd cubo-monitor
pip install -r requirements.txt

export CUBE_UPLOAD_URL="http://192.168.1.50/photo/upload"   # your cube's IP
python3 dia_a_dia.py --uma-vez                              # send one image and exit
python3 dia_a_dia.py                                        # keep running
```

Then prepare the cube once:

1. On its main page, select only the **Photo** theme.
2. On the `/photo` page, leave only `agente_live.gif` checked.

### Settings

| Variable | Default |
|---|---|
| `CUBE_UPLOAD_URL` | required |
| `CUBE_LATITUDE`, `CUBE_LONGITUDE` | Belém, Brazil |
| `CUBE_TIMEZONE` | `America/Belem` |
| `AGENDA_ICAL_FILE` | `~/.config/cubo-monitor/agenda_ical.txt` |
| `EMAIL_FILE` | `~/.config/cubo-monitor/gmail.txt` |

### Calendars and email

Both are plain text files kept outside the repository:

```bash
mkdir -p -m 700 ~/.config/cubo-monitor
touch ~/.config/cubo-monitor/agenda_ical.txt ~/.config/cubo-monitor/gmail.txt
chmod 600 ~/.config/cubo-monitor/*.txt
```

- **`agenda_ical.txt`**: one iCal address per line. In Google Calendar, open Settings, click a calendar, and copy the "Secret address in iCal format".
- **`gmail.txt`**: your Gmail address on the first line and an [app password](https://myaccount.google.com/apppasswords) on the second. App passwords require 2-Step Verification on your Google account. Delete this file if you don't want the email line.

The email line counts inbox messages that are unread, marked important by Gmail, and less than 24 hours old. It refreshes every 2 minutes, and a new password takes effect on the next refresh.

### Security

**Treat both files as passwords.** An iCal address lets anyone read that calendar, and an app password gives access to the whole mailbox.

What the code does:

- Verifies Gmail's certificate before sending the password.
- Opens the inbox read-only and only counts messages.
- When a fetch fails, logs only the type of the error, never its message, which could contain an address or a password.
- Skips malformed calendar events instead of crashing.
- Sends the cube only the finished image, never the email password or calendar links.

If a credential leaks, revoke it: delete the app password in your Google account, or reset the calendar's secret address in its settings. Then update the file.

Before you connect any device like this to your internal network, check its code and what it can access.

### Start automatically

- **Linux or WSL with systemd:** edit [examples/cubo-dia-a-dia.service](examples/cubo-dia-a-dia.service), copy it to `~/.config/systemd/user/`, and run:

  ```bash
  systemctl --user enable --now cubo-dia-a-dia
  loginctl enable-linger "$USER"
  ```

- **Windows with WSL:** also edit [examples/cubo-wsl.vbs](examples/cubo-wsl.vbs) and put it in the Startup folder (`Win+R`, then `shell:startup`). It opens WSL hidden and keeps it running.

### Show the cube's own clock when Windows shuts down

Without this, the screen freezes at the time of the last image when you turn the PC off. A small hidden watcher switches the cube to its built-in **Classic** clock as Windows shuts down. `dia_a_dia.py` brings the normal screen back after its first upload.

1. Set your cube's address in [examples/cubo-relogio.ps1](examples/cubo-relogio.ps1) and copy the file to `%LOCALAPPDATA%\cubo-monitor\`.
2. Copy [examples/cubo-relogio.vbs](examples/cubo-relogio.vbs) to the Startup folder (`Win+R`, then `shell:startup`) and double-click it to start the watcher now.

To use another clock, change the theme number in both `cubo-relogio.ps1` and `dia_a_dia.py`: 0 is Classic, 3 is Dial, 4 is Simple, and 6 is Flip Clock. The watcher writes to `cubo-relogio.log`, next to the script.

## If the cube goes back to the "Manual" screen

After a power outage, the cube may fail to join the Wi-Fi and show its "Manual" screen, with the "Smart weather clock" network. This can happen when it starts up before the router is ready.

![The cube on its Manual screen, with instructions and a QR code](photos/5-setup-screen.jpg)

1. Wait for the router to come back, then restart the cube by unplugging its USB cable.
2. If the "Manual" screen shows up again, connect your phone to the **Smart weather clock** network and enter your 2.4 GHz Wi-Fi details on the page that opens. If it doesn't open by itself, try `http://192.168.4.1`, the usual address for this type of chip.

If the cube keeps the same IP address, the program resumes sending on its own. If the address changes, update `CUBE_UPLOAD_URL`. To prevent that, reserve a fixed IP for the cube in your router.

## Limitations

- The cube only shows what the computer sends. If the computer sleeps, crashes, or loses power, the screen freezes on the last image. A normal Windows shutdown can [switch to the cube's own clock](#show-the-cubes-own-clock-when-windows-shuts-down).
- My cube accepts uploads without a password. Keep yours on a trusted network, and never expose it to the internet.
- All-day events are ignored, and every event with a start time counts as a meeting.

## Credits

Built in conversation with [Claude Code](https://claude.com/claude-code). Weather data by [Open-Meteo](https://open-meteo.com/).

## License

[MIT](LICENSE)
