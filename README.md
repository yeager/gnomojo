# GnoMojo

GnoMojo is a playful GTK 4 camera studio for GNOME. It adds real-time image effects, face-tracked 3D lenses, generated scene artwork, and a virtual camera that video-call apps can select.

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

## GnoMojo 1.0.11

The latest release includes a full visual pass over all image effects, face lenses, and scene backgrounds using a generated test portrait. Animated aurora, stars, and bokeh stay behind the segmented person. The fisheye and portal effects use smooth inverse warps with cached geometry for a responsive 640×480 preview. Face placement includes the angled pirate patch, hoop earrings beside the ears, and cheek plaster. It includes the six newer accessories—pirate eye patch, cheek plaster, hoop earrings, wild hair, green hair, and clown nose—along with photo capture and MP4 recording of the processed camera feed. Earlier additions include the electronics-filled Nerd Workshop, taped-bridge Nerd Glasses, distinct aurora artwork, and improved animal-lens nose placement.

- [Download the Debian package](https://github.com/yeager/deb-repo/releases/download/v1.0.11/gnomojo_1.0.11_all.deb)
- [Download the RPM package](https://github.com/yeager/rpm-repo/releases/download/gnomojo-v1.0.11/gnomojo-1.0.11-1.noarch.rpm)

## Run from source

Requirements: Python 3, GTK 4, PyGObject, Pillow, OpenCV 4, plus GStreamer with `v4l2src`, `v4l2sink`, and `videoconvert`.

On Ubuntu or Debian, install:

```sh
sudo apt install python3-gi gir1.2-gtk-4.0 \
  gir1.2-gst-plugins-base-1.0 python3-pil python3-opencv \
  gstreamer1.0-tools gstreamer1.0-plugins-good
```

Then start the app:

```sh
./run.sh
```

The face lenses use the bundled YuNet face and eye landmark model. The background replacement uses Google's bundled MediaPipe selfie-segmentation model to cut out the person before compositing a scene. Both models run locally; no camera frames are uploaded. Their licenses and attribution are included beside the model files. OpenCV 4 is required for these features.

## Virtual camera

Install `v4l2loopback-dkms`. Press **Start** in GnoMojo; if the module is available, the app asks for permission to create `/dev/video10`. Then select **GnoMojo Camera** in the other app. If your desktop has no Polkit authentication agent, create the device from a terminal:

```sh
./setup-virtual-camera.sh
```

The setup script uses `sudo modprobe`. Secure Boot may require signing the kernel module. GnoMojo reports missing devices and pipeline errors in the app instead of silently claiming the virtual camera is live.

## Install

Run `./install.sh` to install the app, generated image assets, Swedish translation, and desktop launcher for the current user.

## Packages

Download the Debian package from [deb-repo](https://github.com/yeager/deb-repo) or the RPM package from [rpm-repo](https://github.com/yeager/rpm-repo). Package build scripts and definitions are in `packaging/`; run `sh packaging/build-packages.sh` to rebuild both packages.

## License

MIT. See [LICENSE](LICENSE).

The bundled OpenCV Haar cascade (`assets/cascades/haarcascade_frontalface_default.xml`) is distributed under its included Intel License Agreement. It is based on the OpenCV face detector and is included so face lenses work even when a Python OpenCV wheel does not ship cascade data.
