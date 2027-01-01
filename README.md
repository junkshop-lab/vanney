<img src="docs/images/vanney-logo.png" width="720" alt="Vanney">

English | [日本語](README.ja.md)

# Vanney

## 1. What Vanney does

A management tool for downloading files in parallel across several Microsoft Edge profiles.

It consists of the main app and two kinds of extensions, Agent and Sender.
Install Agent into the profiles that actually download files.
Install Sender into the profile used to send URLs to Vanney.

Here, a profile is the unit of environment created inside Edge, and also the unit registered with Vanney. A browser is the window open in that profile.

Each profile's state, exit IP and country, and each download's progress, speed, remaining time and expected finish can be seen on one screen. The downloads themselves are done by each profile's browser, and page operations are done by hand.

<img src="docs/images/vanney-architecture-en.png" width="900" alt="How Vanney works">

For background, see the [Vanney Explanation](docs/EXPLANATION.md).

## 2. Extracting and starting

Download `Vanney-vX.Y.Z.zip` from [Releases](https://github.com/junkshop-lab/vanney/releases) and extract it. It contains the main app with its packages, and the two extension folders, `agent` and `sender`.

Start it from `Vanney\Vanney.exe`. The exe is not code-signed, so Windows SmartScreen may show a warning on first run.

Vanney uses `127.0.0.1:8765` on this PC for communication between the main app and the extensions. If another program is already using port 8765, Vanney cannot receive reports from Agent, so stop that program first.

Load the extensions from Edge's extensions page (`edge://extensions`): turn on Developer mode, click "Load unpacked", and choose the folder. Do not move or rename the `agent` / `sender` folders after loading them. If you move them, remove the extension and load it again from the new location.

## 3. Usage

### (1) Registration

Create the Edge profiles you will use beforehand, and start Vanney.

Load `agent` as an extension into a profile and press "Register with Vanney" in the Agent popup, and a new Agent is added to Vanney. The Front button brings that browser to the front, so check its profile name and select that name from the list to register it. Repeat this for each profile you will use.

Load the same `agent` folder into every profile you want to register. Install VPN extensions in each profile as usual.

Sender is optional. Load `sender` as an extension into the profile used for finding URLs. A profile with Sender does not appear in Vanney's registered list.

### (2) Using it

In the browser of the profile with Sender, find a URL you want to download and choose "Send link to Vanney" or "Send this page to Vanney" from the right-click menu, and the URL is added at the end of Vanney's queue. Without Sender, paste the URL into Vanney's input field and add it.

In Vanney, choose a profile for a queued URL and press "Start", and the URL opens in that profile's browser. Proceed by hand until the download starts.

When the download starts, the queue row changes to Downloading and shows progress, speed, remaining time and expected finish.

<img src="docs/images/vanney-screenshot-en.png" width="900" alt="Vanney main window (English UI)">

Browsers are started normally in Edge. Vanney does not start them.

Vanney does not pause or resume downloads. It has no feature to automatically get through site-side waiting, Captcha, or download limits.

## 4. Notes

Agent and Sender are unpacked extensions loaded through Edge's developer mode. They have not gone through Microsoft Edge Add-ons review, signing, or automatic updates.

Agent's permissions are limited to tabs, downloads, storage, alarms, reading the list and icons of the other extensions enabled in the same profile, a hidden offscreen page used only to convert those icons to images, and communication with IP-check sites and with Vanney itself on `127.0.0.1`. It has no permission to read page contents. It does, however, handle tab URLs, download destinations and file names. Sender's permissions are only the current tab, the right-click menu, and communication with Vanney on `127.0.0.1`.

Use it only if you understand what installing an extension in developer mode means and what the risks are, and after checking the source. Do not use copies whose origin you do not know.

## 5. Requirements and license

- A Windows PC
- Microsoft Edge (Edge only, for now)

For Windows. Free to use, with no warranty and no support. This software was made almost entirely with AI.

To run from source, Python 3.12 and PySide6 are required; start it with `py Vanney.py`. To build an exe, run `py -m PyInstaller Vanney.spec` on Windows.

Qt / PySide6 are LGPL. See `docs/licenses/LICENSE-NOTICE.txt` and `docs/licenses/LGPL-3.0.txt` for details.
