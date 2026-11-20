Name:           gnomojo
Version:        1.0.11
Release:        1%{?dist}
Summary:        Playful GTK camera studio for GNOME
License:        MIT and Apache-2.0 and BSD-3-Clause
BuildArch:      noarch
Source0:        gnomojo-%{version}.tar.gz

Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       gstreamer1
Requires:       gstreamer1-plugins-base
Requires:       gstreamer1-plugins-good
Requires:       python3-pillow
Requires:       python3-opencv

%description
GnoMojo adds live image effects, face-tracked lenses, generated scene art,
Swedish localization, and optional GStreamer virtual camera output.

%prep
%autosetup -n gnomojo

%build

%install
mkdir -p %{buildroot}
cp -a . %{buildroot}/
rm -rf %{buildroot}/usr/share/doc/gnomojo

%files
%license usr/share/doc/gnomojo/LICENSE
%doc usr/share/doc/gnomojo/README.md
/usr/bin/gnomojo
/usr/lib/gnomojo
/usr/share/applications/com.github.yeager.GnoMojo.desktop
/usr/share/icons/hicolor/scalable/apps/com.github.yeager.GnoMojo.svg

%changelog
* Fri Nov 20 2026 Yeager <yeager@users.noreply.github.com> - 1.0.11-1
- Keep animated scene highlights behind the segmented person.

* Fri Nov 20 2026 Yeager <yeager@users.noreply.github.com> - 1.0.10-1
- Fix fisheye and portal warps; cache lens maps for smoother preview.
- Refine landmark-based face accessory placement

* Fri Nov 20 2026 Yeager <yeager@users.noreply.github.com> - 1.0.8-1
- Add six face-tracked playful accessory lenses

* Thu Nov 19 2026 Yeager <yeager@users.noreply.github.com> - 1.0.7-1
- Add photo capture and processed MP4 video recording

* Thu Nov 19 2026 Yeager <yeager@users.noreply.github.com> - 1.0.6-1
- Add nerd workshop background and taped-bridge nerd glasses face lens

* Thu Nov 19 2026 Yeager <yeager@users.noreply.github.com> - 1.0.5-1
- Add a dedicated aurora background and raise the puppy lens muzzle alignment

* Thu Nov 19 2026 Yeager <yeager@users.noreply.github.com> - 1.0.4-1
- Add underwater, Matrix, dream portal, and party strobe effects

* Thu Nov 19 2026 Yeager <yeager@users.noreply.github.com> - 1.0.3-1
- Add VHS, prism, dream glow, night vision, pop art, and rainbow effects
- Raise face lens placements to align with facial landmarks

* Thu Nov 19 2026 Yeager <yeager@users.noreply.github.com> - 1.0.2-1
- Replace camera backgrounds with a bundled selfie segmentation model
- Fix face lens alignment, effect toggles, and virtual camera status

* Thu Nov 19 2026 Yeager <yeager@users.noreply.github.com> - 1.0.1-1
- Fix lens detection when OpenCV wheels omit cascade data
- Add Debian and RPM packages
