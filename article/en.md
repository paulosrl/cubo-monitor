**English** | [Português](pt-BR.md)

# I Turned a $6 Desk Clock Into a 24/7 Personal Assistant

*A cube with a 240×240 screen, a Python program, and a pair of eyes that change color with my day.*

![A yellow cube on a desk, showing the time, 31°, two green cartoon eyes, and three lines of text in Portuguese](../photos/1-normal-green.jpg)

*At a glance: time, temperature, next meeting (18:00), chance of rain (100% at 3 pm), and 4 important emails. The screen is in Portuguese, my language.*

I bought [this little weather clock on AliExpress](https://www.aliexpress.com/item/1005011924447121.html) and found out that its photo gallery accepts animated GIFs. That was the opening I needed: if a program can draw a picture, it can control the screen. The firmware is still the original one.

An assistant needs a name. From now on, let's call it **Bento**, my personal assistant.

## The architecture

The project has three parts: online services, a PC, and Bento, which is the cube itself.

![Diagram: Open-Meteo, Google Calendar, and Gmail send data to the PC, which builds a GIF and sends it over Wi-Fi to Bento; Bento replies with a confirmation](images/architecture.png)

*The PC does all the work. Bento only displays the result.*

- **Online services:** provide the weather, my appointments, and the email count.
- **PC:** runs a program of about 450 lines that queries the services, decides what to show, and draws the screen.
- **Bento:** has an ESP8266 chip with Wi-Fi and a small web server. It receives the image and puts it on the screen.

This split has an advantage: the chip is modest, but it doesn't need to understand calendars or email.

## How Bento communicates over Wi-Fi

During the initial setup, I gave it the name and password of my Wi-Fi network. Since then, it joins the network on its own and gets an IP address, like any phone or printer.

At that address, Bento serves a settings page. When someone uploads a photo there, the browser sends an HTTP request to `/photo/upload`. My program sends that same request, without the browser.

The exchange is direct, stays inside the internal network, and always starts from the PC:

- The PC opens a connection to Bento's IP address.
- It sends the GIF as an HTTP form.
- Bento saves the file to its memory and replies with code 200, which means "received."
- Bento's gallery starts showing the new image.

With that path open, all that's missing is the image. It takes five steps.

## Step 1: fetch the data

The program runs continuously and checks each source at its own pace:

- **Weather, every 15 minutes:** Open-Meteo returns the temperature and the chance of rain for the coordinates of Belém, the city in the Brazilian Amazon where I live. No sign-up required.
- **Calendars, every 5 minutes:** Google Calendar offers a private iCal link for each calendar. The program downloads the four I use and looks for the next appointment of the day.
- **Email, every 2 minutes:** a read-only IMAP connection counts the important messages that arrived in the last 24 hours and are still unread. No message is opened.

If a source fails, the screen uses the last good data for up to an hour while the program keeps trying.

## Step 2: choose the state

With the data in hand, the program sets the color of the eyes. The list is in order of priority:

- **Amber:** a meeting is 15 minutes away or less, or has just started.
- **Red:** bedtime, from 10:30 pm to 6 am.
- **Blue:** the chance of rain is 50% or more. It appears for one minute out of every five.
- **Green:** nothing urgent.

![Bento with amber eyes and the text Reunião em 10 min](../photos/2-meeting-amber.jpg)

*"Meeting in 10 min." I notice the color before I even read the text.*

## Step 3: draw the frames

The Pillow library draws the screen in layers, on a black background:

![Four frames showing how the screen is built: text, ring and white of the eyes, pupil, color and effects](images/frame-steps.png)

*From a text-only screen to the finished frame, with rain.*

Getting to these eyes took several attempts. A face with a smile looked artificial, two ellipses looked like just two ellipses, and crescents still weren't convincing. The winner was the cartoon classic: a thick ring, a white center, and a big pupil.

To bring them to life, the ring stays still while the pupil rolls from side to side. Its angle is the sum of two waves:

```python
angle = wide * sin(phase) + slight * sin(2 * phase)
```

The values of `wide` and `slight` are picked at random for each image, so the movement is never identical.

## Step 4: build the GIF

There are 16 frames, including a blink. The waves end where they began, so the animation loops without a jump.

Each state also has its own rhythm. In the rain, the eyes shake and the pupil races while drops fall across the screen:

![Bento with blue eyes and raindrops falling across the screen](../photos/3-rain-blue.jpg)

*A rainy forecast, as told by Bento.*

At night, everything slows down. The eyelids droop, close for a moment, and open again:

![Bento at 22:30, with nearly closed red eyes and the text Hora de dormir](../photos/4-bedtime-red.jpg)

*"Time to sleep." Hard to argue with that.*

## Step 5: send it to Bento

The upload takes just a few lines:

```python
req = urllib.request.Request(
    "http://<bento-ip>/photo/upload",
    data=body,
    headers={"Content-Type": f"multipart/form-data; boundary={BOUNDARY}"},
    method="POST",
)
```

The file always has the same name, so each upload replaces the previous one and the memory never fills up. Because the clock is part of the drawing, a new GIF goes out every minute, usually around 50 KB. If Bento doesn't answer, the program waits 25 seconds and tries again.

After that, the cycle starts over without me. The program runs as a service: it is set up to start with the computer and to come back on its own if it crashes.

## Security: the work you don't see on the screen

Bento is small, but it lives on the internal network, next to my computer and my phone. And the program that feeds it uses important credentials: anyone with a calendar's private link can read every appointment, and a Gmail app password opens the entire mailbox.

That's why the project takes these precautions:

![Summary of six security precautions: secrets outside the code, verified identity, minimal access, no secrets in the log, filtered outside data, and no account credentials on Bento](images/security.png)

*Six precautions that apply to any similar project.*

A security review showed why this matters. The Gmail connection was encrypted, but it didn't check that Google was really on the other end. To test it, we set up a fake Gmail and used a made-up password: the old version handed it over, and the fixed one refused to connect. After that, I replaced the real password.

One precaution is up to the owner: the device accepts images without asking for a password. It belongs on a network you trust, never exposed to the internet.

The lesson applies to any device that joins your internal network and depends on passwords. Before you plug it in, check the code and what it can access. One oversight in a simple gadget can compromise the rest of your infrastructure.

## What I learned

**A number that never changes tells you nothing.** My first counter added up every important unread email. There were more than a thousand, so the screen would have said "99+" forever. The 24-hour limit brought the count down to 4.

**Calendars are harder than they look.** There are recurring events, skipped dates, rescheduled meetings, and cancellations. I tested each case with made-up events before using my own.

**Every shortcut has a limit.** The 24/7 in the title used to depend on the PC staying on: when I shut it down, the screen froze at the time of the last image. Since [version 1.3](https://github.com/paulosrl/cubo-monitor/releases/tag/v1.3), Windows gives a warning before it shuts down, and Bento switches to the clock it came with from the factory. When the PC starts again, the eyes come back. If it goes to sleep, crashes, or loses power, the time still freezes.

**A power outage is a test, too.** After one, Bento couldn't join the Wi-Fi and stopped at its setup screen, probably because it started up before the router was ready. Once it was back on the network, the program resumed sending images on its own, with no changes.

![Bento on its Manual screen, with instructions and a QR code](../photos/5-setup-screen.jpg)

*After the power outage: the factory setup screen.*

![Bento with a progress bar and the text Connecting to WiFi](../photos/6-reconnecting.jpg)

*Getting back on the network. The IP address is blurred.*

## Build your own

The code is at [github.com/paulosrl/cubo-monitor](https://github.com/paulosrl/cubo-monitor), with setup instructions. This article describes [version 1.0](https://github.com/paulosrl/cubo-monitor/releases/tag/v1.0), with one update from 1.3.

Before buying a similar device, make sure it has a gallery that accepts GIFs, because sellers can change the model without notice. If it does, the rest is imagination.

---

*Made with the help of Anthropic's Claude Code, in both the code and the text. I simulated some of the screens, because it doesn't always rain when you need the photo.*
