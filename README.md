# GnoMojo

GnoMojo is a playful GTK 4 camera studio for GNOME. It adds real-time image effects, face-tracked 3D lenses, generated scene artwork, and a virtual camera that video-call apps can select.

## Install GnoMojo 1.0.12

[Version 1.0.12](https://github.com/yeager/gnomojo/releases/tag/v1.0.12)
adds Swedish translations for the desktop launcher and the initial recording status.

| System | Repository setup | Install from the configured repository | Direct download |
| --- | --- | --- | --- |
| Debian or Ubuntu | [APT instructions](https://github.com/yeager/debian-repo#setup) | `sudo apt update && sudo apt install gnomojo` | [DEB](https://github.com/yeager/gnomojo/releases/download/v1.0.12/gnomojo_1.0.12_all.deb) |
| Fedora | [DNF instructions](https://github.com/yeager/rpm-repo#setup) | `sudo dnf install gnomojo` | [RPM](https://github.com/yeager/gnomojo/releases/download/v1.0.12/gnomojo-1.0.12-1.noarch.rpm) |

Open **GnoMojo** from the application launcher or run `gnomojo`.
The first available camera starts automatically. Select a camera, choose a
lens or scene, and capture a photo or record a video. To use the processed
feed in a meeting, follow the [virtual camera instructions](#virtual-camera).

## Screenshots

These are direct screenshots of the GTK application. The camera preview is intentionally off in the captures so no webcam footage is saved in the repository.

![GnoMojo camera studio and effect library](screenshots/gnomojo-studio.png)

![GnoMojo scene backgrounds and virtual camera controls](screenshots/gnomojo-filters-and-scenes.png)

## Features

- Starts the first available camera automatically and keeps manual camera selection available.
- Captures processed photos and MP4 video, with a save dialog for each capture and `Pictures/GnoMojo` as the default folder.
- Image effects: monochrome, neon, pixel art, warm tone, fisheye, thermal, comic, glitch, kaleidoscope, halo, VHS, prism, dream glow, night vision, pop art, animated rainbow, underwater caustics, Matrix rain, a swirling dream portal, and party strobe.
- Face-tracked AR lenses with generated 3D transparent overlays: puppy, cat, pirate eye patch, cheek plaster, hoop earrings, wild hair, green hair, clown nose, alien eyes, glam glasses, taped-bridge nerd glasses, royal crown, and floating hearts.
- Realistic generated scene artwork: office, beach, cocktail bar, café, rooftop, sunset lounge, aurora landscape, space station, electronics-filled nerd workshop, forest, and lavender field.
- Animated details: aurora ribbons and drifting stars in the aurora scene, moving bokeh in warm scenes, floating hearts, and animated glitch scan lines.
- Swedish localization with English as the fallback language.
- Optional system status icon. GNOME Shell requires the AppIndicator and KStatusNotifierItem Support extension to display legacy tray icons.
- Virtual camera output through GStreamer and `v4l2loopback` for browsers and conferencing apps.

Scene backgrounds replace the room behind the person using local selfie segmentation. Face accessories are aligned to detected eye landmarks, with crown and animal lenses placed higher on the face.

## Run from source

Requirements: Python 3, GTK 4, PyGObject, Pillow, OpenCV 4, plus GStreamer with `v4l2src`, `v4l2sink`, and `videoconvert`.

On Ubuntu or Debian, install:

```sh
sudo apt install gettext python3-gi gir1.2-gtk-4.0 \
  gir1.2-gst-plugins-base-1.0 python3-pil python3-opencv \
  gstreamer1.0-tools gstreamer1.0-plugins-good
```

From the repository root, start the app with

```sh
sh run.sh
```

The face lenses use the bundled YuNet face and eye landmark model. The background replacement uses Google's bundled MediaPipe selfie-segmentation model to cut out the person before compositing a scene. Both models run locally; no camera frames are uploaded. Their licenses and attribution are included beside the model files. OpenCV 4 is required for these features.

## Virtual camera

Install `v4l2loopback-dkms`. Press **Start** in GnoMojo; if the module is available, the app asks for permission to create `/dev/video10`. Then select **GnoMojo Camera** in the other app. If your desktop has no Polkit authentication agent, create the device from a terminal:

```sh
sh setup-virtual-camera.sh
```

The setup script uses `sudo modprobe`. Secure Boot may require signing the kernel module. GnoMojo reports missing devices and pipeline errors in the app instead of silently claiming the virtual camera is live.

## Install from source or build packages

Run `sh install.sh` from the repository root to install the application,
assets, Swedish translation and desktop launcher for the current user.

To rebuild the [DEB and RPM packages](packaging/) from the release sources,
use the `v1.0.12` tag and specify the version explicitly. The build requires
`dpkg-deb`, `rpmbuild` and `msgfmt`.

```sh
sh packaging/build-packages.sh 1.0.12
```

The build writes packages to `dist/deb/` and `dist/rpm/`.

## License

MIT. See [LICENSE](LICENSE).

The bundled OpenCV Haar cascade (`assets/cascades/haarcascade_frontalface_default.xml`) is distributed under its included Intel License Agreement. It is based on the OpenCV face detector and is included so face lenses work even when a Python OpenCV wheel does not ship cascade data.
