# GnoMojo

GnoMojo is a playful GTK 4 camera studio for GNOME. It adds real-time image effects, face-tracked 3D lenses, generated scene artwork, and a virtual camera that video-call apps can select.

## Screenshots

These are direct screenshots of the GTK application. The camera preview is intentionally off in the captures so no webcam footage is saved in the repository.

![GnoMojo camera studio and effect library](screenshots/gnomojo-studio.png)

![GnoMojo scene backgrounds and virtual camera controls](screenshots/gnomojo-filters-and-scenes.png)

## Features

- Starts the first available camera automatically and keeps manual camera selection available.
- Image effects: monochrome, neon, pixel art, warm tone, fisheye, thermal, comic, glitch, kaleidoscope, and halo.
- Face-tracked AR lenses with generated 3D transparent overlays: puppy, cat, alien, glam glasses, royal crown, and floating hearts.
- Realistic generated scene artwork: office, beach, cocktail bar, café, rooftop, sunset lounge, space station, forest, and lavender field.
- Animated details: aurora ribbons and drifting stars in the aurora scene, moving bokeh in warm scenes, floating hearts, and animated glitch scan lines.
- Swedish localization with English as the fallback language.
- Optional system status icon. GNOME Shell requires the AppIndicator and KStatusNotifierItem Support extension to display legacy tray icons.
- Virtual camera output through GStreamer and `v4l2loopback` for browsers and conferencing apps.

Background scenes are blended into the camera image. Person segmentation is not included yet, so the scenes do not cleanly cut a person out of the original background.

## Run from source

Requirements: Python 3, GTK 4, PyGObject, Pillow, OpenCV 4, plus GStreamer with `v4l2src`, `v4l2sink`, and `videoconvert`.

On Ubuntu or Debian, install:

```sh
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-gdk-4.0 \
  gir1.2-gst-plugins-base-1.0 python3-pil python3-opencv \
  gstreamer1.0-tools gstreamer1.0-plugins-good
```

Then start the app:

```sh
./run.sh
```

The face lenses use OpenCV 4 and the bundled Haar face cascade, so the detector data is available even when a Python OpenCV wheel omits it. Without OpenCV, the regular image effects still work.

## Virtual camera

Install `v4l2loopback-dkms`, then create `/dev/video10` once:

```sh
./setup-virtual-camera.sh
```

This script uses `sudo modprobe`. In GnoMojo, start **Virtual camera**, then select **GnoMojo Camera** in the other app. Secure Boot may require signing the kernel module.

## Install

Run `./install.sh` to install the app, generated image assets, Swedish translation, and desktop launcher for the current user.

## Packages

Download the Debian package from [deb-repo](https://github.com/yeager/deb-repo) or the RPM package from [rpm-repo](https://github.com/yeager/rpm-repo). Package build scripts and definitions are in `packaging/`; run `sh packaging/build-packages.sh` to rebuild both packages.

## License

MIT. See [LICENSE](LICENSE).

The bundled OpenCV Haar cascade (`assets/cascades/haarcascade_frontalface_default.xml`) is distributed under its included Intel License Agreement. It is based on the OpenCV face detector and is included so face lenses work even when a Python OpenCV wheel does not ship cascade data.
