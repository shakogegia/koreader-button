# KOReader Button

A tiny wireless page turner for [KOReader](https://koreader.rocks/). Short press for next page, long press for previous page.

Built with a Seeed XIAO ESP32-C6 running [ESPHome](https://esphome.io/), housed in a 3D-printed case.

![KOReader Button](picture.jpeg)

## How It Works

The button connects to your Wi-Fi and sends HTTP requests to KOReader's built-in web server:

- **Short press** - next page
- **Long press** (800ms+) - previous page

The button finds the reader by itself. A small KOReader plugin, `buttonlink.koplugin`, answers when the button asks "where are you?" over the local network, and starts KOReader's HTTP server if it isn't running. The button keeps the last address that worked and only searches again when that fails, so a reader that got a new IP, or a different network such as a phone hotspot, needs no setup.

The device's own web page shows the reader it found, and has Next/Previous test buttons, the result of the last page turn, and Wi-Fi signal and uptime. Host and port can still be set there by hand.

## Parts

| Part | Description |
|------|-------------|
| ![ESP32-C6](images/parts/esp32%20c6.jpg) | **Seeed Studio XIAO ESP32-C6** |
| ![Push button](images/parts/push%20button.jpg) | **Tactile switch** 6x6x5mm, 4-pin through-hole (v2, with a printed cap). v1 used a 12x12x7.3mm switch with its own cap |
| ![Battery](images/parts/battery.jpg) | **680mAh LiPo battery** (802530) |
| ![On/off switch](images/parts/on-off%20switch.jpg) | **Slide switch** SS12D00G4 (on/off) |
| ![Screw](images/parts/screw.png) | **M1.7x8 screw** (v1 only, the v2 lid snaps shut) |

## Circuit

![Circuit diagram](images/Circuit.png)

- **Push button** connects to **GND** and **GPIO2 (D2)**
- **Battery GND** connects directly to the ESP32 **BAT-** pad
- **Battery +** goes through the **slide switch** to the ESP32 **BAT+** pad (on/off)

## Assembly

The photos below show v1. For v2, see [Assembly (v2)](#assembly-v2).

| | |
|---|---|
| ![Inside view](images/disassembled/IMG_5668.jpeg) | ![Open case](images/disassembled/IMG_5666.jpeg) |
| ![Assembly](images/disassembled/IMG_5667.jpeg) | ![Full view](images/disassembled/IMG_5669.jpeg) |

## Setup

### 1. KOReader

Copy the [`buttonlink.koplugin`](buttonlink.koplugin/) folder into KOReader's `plugins` folder and restart KOReader:

| Device | Folder |
|---|---|
| Kindle | `koreader/plugins/` on the USB drive |
| Kobo | `.adds/koreader/plugins/` on the USB drive |
| PocketBook | `applications/koreader/plugins/` |

It shows up as **Menu > Network > KOReader Button**, ticked. It listens on UDP port 18080 and opens that port in the Kindle's firewall while KOReader runs.

The plugin starts the HTTP server when the button asks. KOReader stops that server when you open another book, and the next press starts it again, which adds a second to that press. To avoid that, tick **Menu > Tools > More tools > KOReader HTTP inspector > Auto start HTTP server**.

Without the plugin, start the HTTP server by hand (**Menu > Tools > More tools > KOReader HTTP inspector > Start HTTP server**) and type the reader's IP address and port 8080 into the button's web page.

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

### 3. Configure

After flashing, open http://koreader-button.local (or the device's IP address) and log in as `admin` with your `web_password`. With KOReader open on the same network, press **Find reader** under **KOReader**: the reader and its address appear. Then press **Next page** under **Test** to check it works.

If the button can't reach your Wi-Fi, it opens a hotspot called `KOReader-Button Fallback` (password `ap_password`). Join it to set new Wi-Fi details.

Home Assistant finds the button on its own (Settings > Devices & services > Discovered). It asks for `koreader_button_api_key`.

The board uses an external antenna on its U.FL socket: the config switches the XIAO's RF switch away from the built-in ceramic antenna (GPIO3 low, GPIO14 high). Turn **External antenna** off under **Status** to go back to the built-in one until the next restart. Keep the antenna flat and away from the board and battery.

The config needs ESPHome 2025.12 or newer.

## 3D Model

Open [`3d-model/viewer.html`](3d-model/viewer.html) in a browser to orbit the case, explode it, cut a section through it, compare v1 with v2 and download the files.

### v2

Files are in [`3d-model/v2/`](3d-model/v2/). Case dimensions: 59x30x17.4 mm.

| File | Print |
|------|-------|
| `koreader-button-v2.3mf` | All parts on one plate, already oriented. Lid and slider come with their second-colour inlay as a part |
| `koreader-button-v2-body.stl` | Upright |
| `koreader-button-v2-lid.stl` + `-lid-logo-inlay.stl` | Top face on the bed, logo in a second colour |
| `koreader-button-v2-button-cap.stl` | Top face on the bed, for a smooth top. The two retaining tabs overhang 1.6 mm at the top of the print; add a support under them if your printer droops |
| `koreader-button-v2-slider.stl` + `-slider-flag-inlay.stl` | Plate down, ON flag in a second colour |

PLA, no supports (see the cap note). Use the **0.12 mm Fine** preset (v1 was printed with it on a Bambu A1). The 0.20 mm Standard preset is faster, but too coarse for the tiny slider, the snap beads and the small inlays. The second colour only appears in a few layers of each part, so colour changes are few.

Changes from v1:

- **Rounded shape for the hand:** 5 mm corner radius, chamfered and blended top and bottom edges. The lid seam is flush, with no groove or notch.
- **Snap-fit lid, no screw:** a 3.4 mm deep lip on the lid drops into a rabbet in the wall, with 0.4 mm snap beads on all four sides. The lip's bottom edge is chamfered, so it finds the opening by itself, and a key rib at the button end means it only goes on one way round. To open it, work a thin blade or guitar pick into the seam at the USB end. If it is too stiff for your printer, lower `SNAP_BEAD`. A screw post is still available (`SCREW = True` in `enclosure.py`).
- **Printed button cap:** a 6x6 tactile switch sits on a pedestal that holds it by its legs. The cap runs in a guide sleeve in the lid, so it can't wobble, and tabs keep it from falling out. It has a flat top with a chamfered rim.
- **Captive power slider:** the SS12D00G4 snaps into its own pocket. A printed slider sits behind the wall on a plate too big to pass the slot. Its rounded 4x2.8 mm knob stands 0.9 mm proud, so it's easy to push with a thumb. The handle's socket is open on top with a funnel, so the switch drops straight onto it. When it is pushed to ON (towards the logo), an orange flag shows in the slot; at OFF the slot looks dark.
- **XIAO the right way up:** the board now sits component side up on two short ledges, so the USB-C port is about 5 mm above the bottom instead of right at the edge. The space under the board leaves room for the wires on the BAT pads. Four corner posts with crush ribs grip the board's edges, and at the antenna end the posts are thin and carry small hooks, so that end clicks in. The USB end is held by the receptacle in its opening.
- **USB-C:** the wall in front of the port is thinned to 1.2 mm, with a plain rounded opening.
- The battery is held down by ribs under the lid and supported by posts at its far end.

The model is parametric: [`enclosure.py`](3d-model/v2/enclosure.py) ([build123d](https://github.com/gumyr/build123d)). Change a value at the top and run `python build_outputs.py` to regenerate the STL files, the 3MF and the viewer. Values worth checking against your parts:

- `ON_TOWARD`: which end the slider points to for ON. It depends on which outer pin of the slide switch you wired.
- `TACT_H`: height of your 6x6 switch. The pedestal adjusts automatically. The kit sizes 4.3–7 mm all fit.
- `SW_L`, `SW_D`, `SW_H`, `HANDLE_LEN`: slide switch body and handle size.

#### Assembly (v2)

1. Solder the wires to the 6x6 switch and push its legs into the holes in the pedestal.
2. Drop the slider into the empty switch bay with the knob facing the wall, then push the knob out through the slot.
3. Press the slide switch down into its pocket behind the slider. Its handle slides down into the slider's open socket, and the two lips click over the switch.
4. Solder the battery wires to the BAT pads under the XIAO, keeping the joints flat, and lead them out to the side. Put the board in component side up: USB-C end into the opening first, then press the other end down until the hooks click over it. Lay the battery on top.
5. Put the button cap into the lid from the inside. Line up the key gap in the lid's lip with the rib at the button end, then press the lid on until it clicks.

### v1

The original case is in [`3d-model/v1/`](3d-model/v1/) (STL and 3MF). Case dimensions: 54x29x16 mm. Also available on [MakerWorld](https://makerworld.com/en/models/2712283-koreader-button).

## License

MIT
