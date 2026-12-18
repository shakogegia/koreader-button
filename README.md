# KOReader Button

A tiny wireless page turner (a Kindle remote, or clicker) for [KOReader](https://koreader.rocks/). Short press for next page, long press for previous page.

Built with a Seeed XIAO ESP32-C6 running [ESPHome](https://esphome.io/), housed in a 3D-printed case. Print files are also on [MakerWorld](https://makerworld.com/en/models/2712283-koreader-button).

It works with KOReader, not with the stock Kindle software: on a Kindle that means a jailbroken Kindle running KOReader. Kobo, PocketBook and other readers running KOReader work too.

<p align="center">
  <img src="images/v2/usb-end.jpeg" alt="KOReader Button v2" width="300">
  <a href="images/v2/demo.mp4"><img src="images/v2/demo.webp" alt="A press turns the page" width="494"></a>
</p>

## How It Works

The button connects to your Wi-Fi and talks to a small KOReader plugin, [`buttonlink.koplugin`](buttonlink.koplugin/), on the reader:

- **Short press** (up to half a second) - next page
- **Long press** (0.8 s or more) - previous page

A press between the two does nothing.

The button finds the reader by itself. It broadcasts "where are you?" on the local network, and the plugin answers. The button keeps the last address that worked and only searches again when that fails. A reader that got a new IP, or moved to a different network such as a phone hotspot, needs no setup.

Page turns are short UDP messages. The plugin replies to each one, and the button resends until it gets that reply. Every press carries a number, and the plugin turns the page only once per number, so a lost reply never turns two pages.

The plugin is off until you turn it on, so the reader isn't kept awake by a button you aren't using. It turns itself off again after a while without a press.

The device's own web page shows the reader it found, and has Next/Previous test buttons, the result of the last page turn, and Wi-Fi signal, IP address and uptime. It also has the deep sleep settings (**Sleep after**, **Stay awake**), the **External antenna** switch and a **Restart** button. Host and port can still be set there by hand.

## Parts

| Part | Description |
|------|-------------|
| <img src="images/parts/esp32%20c6.jpg" alt="ESP32-C6" width="72"> | **Seeed Studio XIAO ESP32-C6**. A XIAO ESP32-C3 should also work |
| <img src="images/parts/push%20button.jpg" alt="Push button" width="72"> | **Tactile switch** 6x6 mm, 4-pin through-hole, 4.3 to about 8 mm tall, with the printed cap (v2). The photo shows the 12x12x7.3 mm switch with its own cap that v1 uses |
| <img src="images/parts/battery.jpg" alt="Battery" width="72"> | **680mAh LiPo battery** (802530) |
| <img src="images/parts/on-off%20switch.jpg" alt="On/off switch" width="72"> | **Slide switch** SS12D00G4 (on/off) |
| | **2.4 GHz antenna with a U.FL plug**, a small flat one. The firmware uses it; without one, see [Antenna](#antenna) |
| <img src="images/parts/screw.png" alt="Screw" width="72"> | **M1.7x8 screw** (v1 only, the v2 lid snaps shut) |

Tools: a soldering iron and thin wire, and a USB-C cable for the first flash.

## Circuit

<img src="images/Circuit.png" alt="Circuit diagram" width="420">

- **Push button** connects to **GND** and **GPIO2 (D2)**
- **Battery GND** connects directly to the ESP32 **BAT-** pad
- **Battery +** goes through the **slide switch** to the ESP32 **BAT+** pad (on/off)

The diagram shows v1's 12x12 switch; the 6x6 switch of v2 is wired the same way, across two legs on opposite sides.

## Assembly

For v2, follow [Assembly (v2)](#assembly-v2). Flash the button and test a page turn before you close the lid.

| | | |
|---|---|---|
| <img src="images/v2/top.jpeg" alt="v2 from the top" width="260"> | <img src="images/v2/usb-end.jpeg" alt="v2, USB-C end" width="260"> | <img src="images/v2/side-slider.jpeg" alt="v2 side, power slider at ON" width="260"> |

The photos below show the inside of v1:

| | | | |
|---|---|---|---|
| <img src="images/disassembled/IMG_5668.jpeg" alt="Inside view" width="190"> | <img src="images/disassembled/IMG_5666.jpeg" alt="Open case" width="190"> | <img src="images/disassembled/IMG_5667.jpeg" alt="Assembly" width="190"> | <img src="images/disassembled/IMG_5669.jpeg" alt="Full view" width="190"> |

## Setup

### 1. KOReader

Copy the [`buttonlink.koplugin`](buttonlink.koplugin/) folder into KOReader's `plugins` folder and restart KOReader:

| Device | Folder |
|---|---|
| Kindle | `koreader/plugins/` on the USB drive |
| Kobo | `.adds/koreader/plugins/` on the USB drive |
| PocketBook | `applications/koreader/plugins/` |

Or copy it over Wi-Fi with KOReader's SSH server (**Menu > Network > SSH server**, port 2222). It has no SFTP, so send it with tar (Kindle path shown):

```bash
tar -c buttonlink.koplugin | ssh -p 2222 root@<reader-ip> 'cd /mnt/us/koreader/plugins && tar x'
```

The plugin appears under **Menu > Network > KOReader Button**:

| Network menu, plugin off | Network menu, button connected | The plugin's own menu |
|---|---|---|
| <img src="images/koreader/menu-off.png" alt="KOReader Button in the Network menu, off" width="260"> | <img src="images/koreader/network-connected.png" alt="KOReader Button connected, in the Network menu" width="260"> | <img src="images/koreader/menu-connected.png" alt="The plugin's menu, connected" width="260"> |

Turn it on there before you use the button. While it's on, it listens on UDP port 18080, and opens that port in the Kindle's firewall. When you turn it on, it also turns Wi-Fi on if Wi-Fi is off. Right after KOReader restarts, the port can be busy for a few seconds; the plugin keeps trying for 20 seconds before it reports an error.

It turns itself off:

- after 15 minutes without a press (5, 15, 30 or 60, or never, in the same menu)
- when the reader goes to sleep
- when Wi-Fi goes down

When it turns off, it also turns Wi-Fi off if it was the one that turned it on.

Tick **Turn on when KOReader starts or wakes** to have it on whenever you pick up the reader. It still turns off after the idle time.

A Wi-Fi reader stays awake while the plugin listens: KOReader checks the network 20 times a second, and Wi-Fi stays on. That's why the plugin is off unless you're using the button.

KOReader's **Disable Wi-Fi connection when inactive** (**Menu > Network**) can switch Wi-Fi off during a slow chapter, and the plugin then turns off too. If that happens, untick it while you use the button.

To see whether the plugin is on:

- The menu entry reads **KOReader Button: Off**, **On, waiting for the button** or **Connected, last press 2 min ago**.
- While it's on, the status bar at the bottom of a book page shows **Button**, as its **External content** item. You only see it next to your other items when the status bar shows **Show all selected items at once** (in its settings); otherwise it's one of the items a tap on the status bar cycles through. You can turn it off in the plugin's menu.

To turn it on and off without the menu, set a gesture to **Toggle KOReader Button**: **Menu > Taps and gestures > Gesture manager**, pick a gesture such as a corner tap, then **General**.

With the Simple UI plugin, the same action can be a home-screen button: **Quick Actions > Create Quick Action > System Actions > Toggle KOReader Button**. The button doesn't show whether it's on; a short note does when you tap it.

The plugin doesn't need KOReader's HTTP inspector, so you can leave that off.

### 2. ESPHome

Create a `secrets.yaml` next to the config file:

```yaml
wifi_ssid: "YOUR_WIFI_SSID"
wifi_password: "YOUR_WIFI_PASSWORD"
ota_password: "pick-a-password"
ap_password: "pick-a-password"
web_password: "pick-a-password"
koreader_button_api_key: "..."   # openssl rand -base64 32
```

Flash with ESPHome:

```bash
esphome run koreader-button.yaml
```

The first flash needs a USB cable. After that, `esphome run` offers to update the button over Wi-Fi.

### 3. Configure

After flashing, open http://koreader-button.local (or the device's IP address) and log in as `admin` with your `web_password`. With KOReader open on the same network and the plugin on, press **Find reader** under **KOReader**: the reader and its address appear. Then press **Next page** under **Test** to check it works.

#### Deep sleep

After 10 minutes without a press, the button goes into deep sleep, where it uses almost no power. Set the time under **Status > Sleep after**; 0 means it never sleeps.

Pressing the button wakes it. It reconnects to Wi-Fi, which takes a second or two, and then turns the page. Hold the waking press for about a second to turn back instead. Presses after that are instant until it sleeps again.

While it sleeps, its web page, Home Assistant and updates over Wi-Fi can't reach it. Press the button to wake it, then turn on **Status > Stay awake** before an update or setup. That switch turns itself off at the next restart, so the button goes back to sleeping after an update.

If the button can't reach your Wi-Fi, it opens a hotspot called `KOReader-Button Fallback` (password `ap_password`). Join it to set new Wi-Fi details.

Home Assistant finds the button on its own (Settings > Devices & services > Discovered). It asks for `koreader_button_api_key`.

#### Antenna

The board uses an external antenna on its U.FL socket: the config switches the XIAO's RF switch away from the built-in ceramic antenna (GPIO3 low, GPIO14 high). Keep the antenna flat and away from the board and battery.

**External antenna** under **Status** goes back to the built-in antenna, but only until the next restart, and every wake from deep sleep is a restart. If you have no external antenna, change `restore_mode: ALWAYS_ON` to `ALWAYS_OFF` under `name: "External antenna"` in `koreader-button.yaml` and flash again.

The config needs ESPHome 2025.12 or newer.

#### Troubleshooting

The web page's **Last page turn** says what happened to the last press:

| It says | What to do |
|---|---|
| `Next: OK (120 ms)` | All good; the time is how long the reader took to answer |
| `no book open` | The reader answered, but KOReader is on its file browser. Open a book |
| `no reader answered (is the plugin on?)` | Turn the plugin on (**Menu > Network > KOReader Button**), and check the reader is on the same Wi-Fi. Then press **Find reader** |
| `network error` | The button isn't on Wi-Fi. Check the Wi-Fi signal on the same page, or the antenna |

If the first press after a long break takes a second or two, the button was asleep: that's normal.

## 3D Model

Open [`3d-model/viewer.html`](3d-model/viewer.html) in a browser to orbit the case, explode it, cut a section through it, compare v1 with v2 and download the files.

### v2

Files are in [`3d-model/v2/`](3d-model/v2/). Case dimensions: 59x30x17.4 mm.

| File | Print |
|------|-------|
| `koreader-button-v2-A1.3mf` | Bambu Studio project for the A1, ready to slice: 0.20 mm Standard, body in white and inlays in orange as printed in the photos. Pick your own filaments when you open it |
| `koreader-button-v2.3mf` | All parts on one plate, already oriented, for any slicer. Lid and slider come with their second-colour inlay as a part; the colours in it are placeholders |
| `koreader-button-v2-body.stl` | Upright |
| `koreader-button-v2-lid.stl` + `-lid-logo-inlay.stl` | Top face on the bed, logo in a second colour |
| `koreader-button-v2-button-cap.stl` | Top face on the bed, for a smooth top. The two retaining tabs overhang 1.6 mm at the top of the print; add a support under them if your printer droops |
| `koreader-button-v2-slider.stl` + `-slider-flag-inlay.stl` | Plate down, ON flag in a second colour |

PLA, no supports (see the cap note). The 0.20 mm Standard preset works: the case in the photos was printed with it on a Bambu A1, in about an hour and a half. A 0.12 mm preset gives slightly crisper small parts (the slider, the snap beads, the inlays), but it isn't needed. The second colour only appears in a few layers of each part, so colour changes are few.

Changes from v1:

- **Rounded shape for the hand:** 5 mm corner radius, chamfered and blended top and bottom edges. The lid seam is flush, with no groove or notch.
- **Snap-fit lid, no screw:** a 3.4 mm deep lip on the lid drops into a rabbet in the wall, with 0.4 mm snap beads on all four sides. The lip's bottom edge is chamfered, so it finds the opening by itself, and a key rib at the button end means it only goes on one way round. To open it, work a thin blade or guitar pick into the seam at the USB end. If it is too stiff for your printer, lower `SNAP_BEAD`. A screw post is still available (`SCREW = True` in `enclosure.py`).
- **Printed button cap:** a 6x6 tactile switch sits on a pedestal that holds it by its legs. The cap runs in a guide sleeve in the lid, so it can't wobble, and tabs keep it from falling out. It has a flat top with a chamfered rim.
- **Captive power slider:** the SS12D00G4 snaps into its own pocket. A printed slider sits behind the wall on a plate too big to pass the slot. Its rounded 4x2.8 mm knob stands 0.9 mm proud, so it's easy to push with a thumb. The handle's socket is open on top with a funnel, so the switch drops straight onto it. When it is pushed to ON (towards the logo), an orange flag shows in the slot; at OFF the slot looks dark.
- **XIAO the right way up:** the board now sits component side up on two short ledges, so the USB-C port is about 5 mm above the bottom instead of right at the edge. The space under the board leaves room for the wires on the BAT pads. Four corner posts with crush ribs grip the board's edges, and at the antenna end the posts are thin and carry small hooks, so that end clicks in. The USB end is held by the receptacle in its opening.
- **USB-C:** the wall in front of the port is thinned to 1.2 mm, with a plain rounded opening.
- The battery is held down by ribs under the lid and supported by posts at its far end.

The model is parametric: [`enclosure.py`](3d-model/v2/enclosure.py) ([build123d](https://github.com/gumyr/build123d)). Change a value at the top and run `python build_outputs.py` to regenerate the STL files, the 3MF and the viewer (it needs `pip install build123d trimesh numpy`). The A1 project file isn't regenerated: open the new 3MF in Bambu Studio and save it again. Values worth checking against your parts:

- `ON_TOWARD`: which end the slider points to for ON. It depends on which outer pin of the slide switch you wired.
- `TACT_H`: height of your 6x6 switch (default 5.0 mm). The pedestal adjusts automatically, so switches from 4.3 to about 8 mm tall all fit.
- `SW_L`, `SW_D`, `SW_H`, `HANDLE_LEN`: slide switch body and handle size.

#### Assembly (v2)

1. Solder the wires to the 6x6 switch and push its legs into the holes in the pedestal.
2. Drop the slider into the empty switch bay with the knob facing the wall, then push the knob out through the slot.
3. Press the slide switch down into its pocket behind the slider. Its handle slides down into the slider's open socket, and the two lips click over the switch.
4. Solder the battery wires to the BAT pads under the XIAO, keeping the joints flat, and lead them out to the side. Put the board in component side up: USB-C end into the opening first, then press the other end down until the hooks click over it. Lay the battery on top.
5. Connect the antenna to the U.FL socket and lay it flat beside the battery, away from the board.
6. Flash the firmware and test a page turn (see [Setup](#setup)) before you close the case.
7. Put the button cap into the lid from the inside. Line up the key gap in the lid's lip with the rib at the button end, then press the lid on until it clicks.

### v1

The original case is in [`3d-model/v1/`](3d-model/v1/) (STL and 3MF), for the 12x12 switch and an M1.7x8 screw. Case dimensions: 54x29x16 mm. Both versions are on [MakerWorld](https://makerworld.com/en/models/2712283-koreader-button).

## License

MIT
