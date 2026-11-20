#!/usr/bin/env python3
"""GnoMojo: a playful camera for GNOME."""
import base64
import gettext
import hashlib
import locale
import math
import os
import shutil
import subprocess
import threading
import time

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gst", "1.0")
from gi.repository import Gdk, Gio, GLib, Gst, Gtk

try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AppIndicator
except (ValueError, ImportError):
    AppIndicator = None

APP_ID = "com.github.yeager.GnoMojo"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LOCALE = os.path.join(ROOT, "locale")
if not os.path.isdir(LOCALE):
    LOCALE = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "locale")
# Respect LANGUAGE first (GNU gettext convention), then the active message locale.
language_env = os.environ.get("LANGUAGE", "").split(":")
message_locale = locale.getlocale(locale.LC_MESSAGES)[0]
language_env.extend([message_locale, os.environ.get("LC_MESSAGES"), os.environ.get("LANG")])
languages = []
for language in language_env:
    if language:
        normalized = language.split(".")[0].split("@")[0].replace("_", "-")
        if normalized not in languages:
            languages.append(normalized)
_ = gettext.translation("gnomojo", localedir=LOCALE, languages=languages, fallback=True).gettext

Gst.init(None)

EFFECTS = [
    (_("NONE"), "none", "camera-web-symbolic"),
    (_("FLIP"), "flip", "object-flip-vertical-symbolic"),
    (_("MONO"), "mono", "color-select-symbolic"),
    (_("NEON"), "neon", "weather-clear-night-symbolic"),
    (_("PIXEL"), "pixel", "view-grid-symbolic"),
    (_("WARM"), "warm", "weather-clear-symbolic"),
    (_("FISHEYE"), "fisheye", "zoom-in-symbolic"),
    (_("THERMAL"), "thermal", "temperature-symbolic"),
    (_("COMIC"), "comic", "applications-graphics-symbolic"),
    (_("GLITCH"), "glitch", "media-playlist-shuffle-symbolic"),
    (_("KALEIDO"), "kaleido", "view-grid-symbolic"),
    (_("HALO"), "halo", "weather-clear-symbolic"),
    (_("VHS TAPE"), "vhs", "media-record-symbolic"),
    (_("PRISM"), "prism", "weather-clear-night-symbolic"),
    (_("DREAM GLOW"), "dream", "weather-clear-symbolic"),
    (_("NIGHT VISION"), "night", "weather-night-symbolic"),
    (_("POP ART"), "pop-art", "applications-graphics-symbolic"),
    (_("RAINBOW"), "rainbow", "color-select-symbolic"),
    (_("UNDERWATER"), "underwater", "weather-showers-symbolic"),
    (_("MATRIX"), "matrix", "utilities-terminal-symbolic"),
    (_("DREAM PORTAL"), "portal", "weather-clear-night-symbolic"),
    (_("PARTY STROBE"), "strobe", "org.gnome.SoundRecorder-symbolic"),
    (_("PUPPY LENS"), "puppy", "puppy"), (_("CAT LENS"), "cat", "cat"),
    (_("PIRATE PATCH"), "pirate", "pirate"),
    (_("CHEEK PLASTER"), "plaster", "plaster"),
    (_("EARRINGS"), "earrings", "earrings"),
    (_("WILD HAIR"), "wild-hair", "wild-hair"),
    (_("GREEN HAIR"), "green-hair", "green-hair"),
    (_("CLOWN NOSE"), "clown-nose", "clown-nose"),
    (_("ALIEN LENS"), "alien", "alien"), (_("GLAM GLASSES"), "glasses", "glasses"),
    (_("NERD GLASSES"), "nerd-glasses", "nerd-glasses"),
    (_("ROYAL CROWN"), "crown", "crown"), (_("HEART CLOUD"), "hearts", "hearts"),
]
SCENES = [
    (_("NONE scene"), "none", None), (_("OFFICE"), "office", "office"),
    (_("BEACH"), "beach", "beach"), (_("BAR"), "bar", "bar"),
    (_("CAFE"), "cafe", "cafe"), (_("ROOFTOP"), "rooftop", "rooftop"),
    (_("SUNSET"), "sunset", "sunset"), (_("SPACE"), "space", "space"),
    (_("AURORA"), "aurora", "aurora"), (_("FOREST"), "forest", "forest"),
    (_("LAVENDER"), "lavender", "lavender"),
    (_("NERD WORKSHOP"), "nerd", "nerd"),
]

LENS_FILES = {key: os.path.join(ROOT, "assets", "lenses", f"{key}.png")
              for key in ("puppy", "cat", "pirate", "plaster", "earrings",
                          "wild-hair", "green-hair", "clown-nose", "alien",
                          "glasses", "nerd-glasses", "crown", "hearts")}
FACE_MODEL = os.path.join(ROOT, "assets", "faces", "face_detection_yunet_2023mar.onnx")
SEGMENTATION_MODEL = os.path.join(ROOT, "assets", "segmentation", "selfie_segmentation.tflite")


def resolve_model_file(path):
    """Resolve a bundled model, decoding its text-safe GitHub copy if needed."""
    if os.path.isfile(path):
        return path
    encoded_path = path + ".b64"
    if not os.path.isfile(encoded_path):
        return None
    with open(encoded_path, "rb") as model_file:
        payload = base64.b64decode(model_file.read(), validate=True)
    digest = hashlib.sha256(payload).hexdigest()[:16]
    cache_root = os.path.join(
        os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")),
        "gnomojo", "models")
    os.makedirs(cache_root, mode=0o700, exist_ok=True)
    stem, extension = os.path.splitext(os.path.basename(path))
    resolved = os.path.join(cache_root, f"{stem}-{digest}{extension}")
    if not os.path.isfile(resolved):
        with open(resolved, "wb") as model_file:
            model_file.write(payload)
    return resolved
SCENE_FILES = {key: os.path.join(ROOT, "assets", "backgrounds", f"{filename}.jpg")
               for _, key, filename in SCENES if filename}
SCENE_THUMBNAILS = {key: os.path.join(ROOT, "assets", "backgrounds", "thumbs", f"{filename}.jpg")
                    for _, key, filename in SCENES if filename}
LENS_THUMBNAILS = {key: os.path.join(ROOT, "assets", "lenses", "thumbs", f"{key}.png")
                   for key in LENS_FILES}


class CameraWorker:
    def __init__(self, device, frame_callback, status_callback):
        self.device = device
        self.frame_callback = frame_callback
        self.status_callback = status_callback
        self.stop_event = threading.Event()
        self.capture = None
        self.thread = threading.Thread(target=self.run, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.capture is not None:
            self.capture.set_state(Gst.State.NULL)
        self.thread.join(timeout=2)

    def run(self):
        launch = (f'v4l2src device="{self.device}" ! video/x-raw,width=640,height=480,framerate=30/1 '
                  '! videoconvert ! video/x-raw,format=RGB ! appsink name=framesink max-buffers=1 drop=true sync=false')
        try:
            self.capture = Gst.parse_launch(launch)
            sink = self.capture.get_by_name("framesink")
            self.capture.set_state(Gst.State.PLAYING)
            bus = self.capture.get_bus()
            GLib.idle_add(self.status_callback, "")
            while not self.stop_event.is_set():
                msg = bus.timed_pop_filtered(0, Gst.MessageType.ERROR)
                if msg:
                    raise RuntimeError(msg.parse_error()[0].message)
                sample = sink.emit("try-pull-sample", 200 * Gst.MSECOND)
                if sample is None:
                    continue
                buf = sample.get_buffer()
                caps = sample.get_caps().get_structure(0)
                width, height = caps.get_value("width"), caps.get_value("height")
                ok, info = buf.map(Gst.MapFlags.READ)
                if not ok:
                    continue
                try:
                    frame = bytes(info.data[:width * height * 3])
                finally:
                    buf.unmap(info)
                GLib.idle_add(self.frame_callback, frame, width, height)
        except Exception as exc:
            GLib.idle_add(self.status_callback, str(exc))
        finally:
            if self.capture:
                self.capture.set_state(Gst.State.NULL)


class GnoMojo(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.window = None
        self.worker = None
        self.devices = []
        self.effect = "none"
        self.scene = "none"
        self.custom_background = None
        self.mirror = True
        self.paused = False
        self.virtual = None
        self.latest_frame = None
        self.latest_processed_frame = None
        self.pending_capture = None
        self.capture_dialog = None
        self.video_writer = None
        self.video_path = None
        self.recording_started = None
        self.recording_timer = None
        self.indicator = None
        self.virtual_bus = None
        self.minimize_requested = False
        self._face_cascade = None
        self._face_detection_attempted = False
        self._face_detector = None
        self._face_detector_size = None
        self._lens_assets = {}
        self._segmentation_net = None
        self._segmentation_attempted = False
        self._segmentation_mask = None
        self._segmentation_last_run = 0.0

    def do_activate(self):
        if self.window:
            self.window.present()
            return
        self.build_window()
        self.window.present()
        GLib.timeout_add(700, self.refresh_devices)
        self.setup_indicator()
        if self.minimize_requested:
            self.window.set_visible(False)

    def build_window(self):
        self.window = Gtk.ApplicationWindow(application=self, title=_("GnoMojo Camera"))
        self.window.set_default_size(1120, 760)
        self.window.add_css_class("app-window")
        self.window.connect("close-request", self.on_close)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.add_css_class("app-shell")
        self.window.set_child(outer)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        header.add_css_class("topbar")
        logo = Gtk.Label(label="✦")
        logo.add_css_class("brand-mark")
        header.append(logo)
        titlebox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        title = Gtk.Label(label="GnoMojo")
        title.set_xalign(0)
        title.add_css_class("brand-title")
        subtitle = Gtk.Label(label=_("A little camera magic"))
        subtitle.set_xalign(0)
        subtitle.add_css_class("brand-subtitle")
        titlebox.append(title)
        titlebox.append(subtitle)
        header.append(titlebox)
        spacer = Gtk.Box(hexpand=True)
        header.append(spacer)
        live = Gtk.Label(label="●  " + _("LIVE STUDIO"))
        live.add_css_class("live-pill")
        header.append(live)
        self.minimize_button = Gtk.Button(label="⌄")
        self.minimize_button.set_tooltip_text(_("Minimize to status area"))
        self.minimize_button.add_css_class("icon-button")
        self.minimize_button.connect("clicked", lambda *_: self.minimize())
        header.append(self.minimize_button)
        outer.append(header)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=22)
        body.set_margin_top(20)
        body.set_margin_bottom(18)
        body.set_margin_start(22)
        body.set_margin_end(22)
        outer.append(body)

        preview_column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, hexpand=True)
        body.append(preview_column)
        self.preview = Gtk.Picture()
        self.preview.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.preview.set_hexpand(True)
        self.preview.set_vexpand(True)
        self.preview.add_css_class("preview")
        self.placeholder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.placeholder.set_halign(Gtk.Align.CENTER)
        self.placeholder.set_valign(Gtk.Align.CENTER)
        camera_icon = Gtk.Label(label="📷")
        camera_icon.add_css_class("placeholder-icon")
        self.placeholder.append(camera_icon)
        offline = Gtk.Label(label=_("CAMERA OFFLINE"))
        offline.add_css_class("placeholder-title")
        self.placeholder.append(offline)
        note = Gtk.Label(label=_("No camera signal yet. Choose a camera below to bring the magic to life."))
        note.set_wrap(True)
        note.set_max_width_chars(44)
        note.set_justify(Gtk.Justification.CENTER)
        note.add_css_class("placeholder-note")
        self.placeholder.append(note)
        self.camera_status = Gtk.Label(label="")
        self.camera_status.set_wrap(True)
        self.camera_status.add_css_class("placeholder-note")
        self.placeholder.append(self.camera_status)
        self.preview_overlay = Gtk.Overlay()
        self.preview_overlay.set_child(self.preview)
        self.preview_overlay.add_overlay(self.placeholder)
        self.effect_status = Gtk.Label(label="")
        self.effect_status.set_halign(Gtk.Align.START)
        self.effect_status.set_valign(Gtk.Align.END)
        self.effect_status.set_margin_start(14)
        self.effect_status.set_margin_bottom(14)
        self.effect_status.add_css_class("effect-status")
        self.effect_status.set_visible(False)
        self.preview_overlay.add_overlay(self.effect_status)
        self.preview_overlay.add_css_class("preview-frame")
        preview_column.append(self.preview_overlay)

        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        controls.add_css_class("camera-controls")
        self.device_model = Gtk.StringList.new([_("Choose a camera…")])
        self.device_dropdown = Gtk.DropDown(model=self.device_model)
        self.device_dropdown.set_hexpand(True)
        self.device_dropdown.add_css_class("device-select")
        self.device_dropdown.connect("notify::selected", self.select_device)
        controls.append(self.device_dropdown)
        self.mirror_button = Gtk.ToggleButton(label="↔")
        self.mirror_button.set_active(True)
        self.mirror_button.set_tooltip_text(_("Mirror preview"))
        self.mirror_button.add_css_class("icon-button")
        self.mirror_button.connect("toggled", self.toggle_mirror)
        controls.append(self.mirror_button)
        self.pause_button = Gtk.Button(label="Ⅱ")
        self.pause_button.set_tooltip_text(_("Pause"))
        self.pause_button.add_css_class("icon-button")
        self.pause_button.connect("clicked", self.toggle_pause)
        controls.append(self.pause_button)
        preview_column.append(controls)

        capture_controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        capture_controls.add_css_class("capture-controls")
        self.photo_button = Gtk.Button(label=_("Take photo"))
        self.photo_button.add_css_class("capture-button")
        self.photo_button.connect("clicked", self.take_photo)
        capture_controls.append(self.photo_button)
        self.record_button = Gtk.Button(label=_("Record video"))
        self.record_button.add_css_class("record-button")
        self.record_button.connect("clicked", self.toggle_recording)
        capture_controls.append(self.record_button)
        self.capture_status = Gtk.Label(label="")
        self.capture_status.set_xalign(0)
        self.capture_status.set_hexpand(True)
        self.capture_status.add_css_class("capture-status")
        capture_controls.append(self.capture_status)
        preview_column.append(capture_controls)

        sidebar_scroll = Gtk.ScrolledWindow()
        sidebar_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sidebar_scroll.set_size_request(370, -1)
        sidebar_scroll.set_hexpand(False)
        sidebar_scroll.set_vexpand(True)
        sidebar_scroll.add_css_class("sidebar-scroll")
        self.sidebar_scroll = sidebar_scroll
        body.append(sidebar_scroll)
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        sidebar.set_size_request(310, -1)
        sidebar.add_css_class("sidebar")
        sidebar_scroll.set_child(sidebar)
        self.section(sidebar, _("EFFECTS"))
        effects_grid = Gtk.Grid(column_spacing=8, row_spacing=8)
        sidebar.append(effects_grid)
        self.effect_buttons = {}
        for i, (name, key, icon_name) in enumerate(EFFECTS):
            b = Gtk.ToggleButton()
            b.set_child(self.tile(icon_name, name, key, LENS_THUMBNAILS.get(key)))
            b.add_css_class("effect-tile")
            b.set_size_request(96, 92)
            b.set_active(key == self.effect)
            b.connect("toggled", self.effect_selected, key)
            effects_grid.attach(b, i % 3, i // 3, 1, 1)
            self.effect_buttons[key] = b

        self.section(sidebar, _("BACKGROUND SCENES"))
        scene_grid = Gtk.Grid(column_spacing=8, row_spacing=8)
        sidebar.append(scene_grid)
        self.scene_buttons = {}
        for i, (name, key, image_key) in enumerate(SCENES):
            b = Gtk.ToggleButton()
            thumbnail = SCENE_THUMBNAILS.get(key)
            b.set_child(self.tile(image_key, name, key, thumbnail))
            b.add_css_class("scene-tile")
            b.set_size_request(96, 92)
            b.set_active(key == self.scene)
            b.connect("toggled", self.scene_selected, key)
            scene_grid.attach(b, i % 3, i // 3, 1, 1)
            self.scene_buttons[key] = b
        choose = Gtk.Button(label=_("Choose image…"))
        choose.add_css_class("choose-image")
        choose.connect("clicked", self.choose_background)
        sidebar.append(choose)

        vc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        vc.add_css_class("virtual-card")
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.append(Gtk.Label(label="◎"))
        vl = Gtk.Label(label=_("Virtual camera"))
        vl.set_xalign(0)
        vl.set_hexpand(True)
        vl.add_css_class("virtual-title")
        row.append(vl)
        self.virtual_button = Gtk.Button(label=_("Start"))
        self.virtual_button.add_css_class("suggested-action")
        self.virtual_button.connect("clicked", self.toggle_virtual)
        row.append(self.virtual_button)
        vc.append(row)
        self.virtual_status = Gtk.Label(label=_("Select GnoMojo Camera in your video-call app."))
        self.virtual_status.set_xalign(0)
        self.virtual_status.set_wrap(True)
        self.virtual_status.add_css_class("virtual-status")
        vc.append(self.virtual_status)
        sidebar.append(vc)
        self.load_css()

    def section(self, parent, text):
        label = Gtk.Label(label=text)
        label.set_xalign(0)
        label.add_css_class("section-title")
        parent.append(label)

    def tile(self, icon_name, name, key=None, thumbnail=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        if thumbnail and os.path.isfile(thumbnail):
            icon = Gtk.Picture.new_for_filename(thumbnail)
            icon.set_content_fit(Gtk.ContentFit.CONTAIN)
            icon.set_size_request(64, 38)
            icon.add_css_class("tile-thumb")
            box.append(icon)
        else:
            icon = Gtk.Image.new_from_icon_name(icon_name or "image-x-generic-symbolic")
            icon.set_pixel_size(26)
            icon.add_css_class("tile-icon")
            box.append(icon)
        title = Gtk.Label(label=name)
        title.add_css_class("tile-name")
        title.set_wrap(False)
        title.set_single_line_mode(True)
        title.set_justify(Gtk.Justification.CENTER)
        title.set_width_chars(12)
        title.set_max_width_chars(12)
        title.set_size_request(82, 16)
        box.append(title)
        return box

    def load_css(self):
        css = """
        .app-window { background: #11101a; color: #f5f1fc; }
        .app-shell { background: #11101a; color: #f5f1fc; }
        .topbar { padding: 18px 24px; background: #171522; border-bottom: 1px solid #302a3e; }
        .brand-mark { color: #e3adff; background: #38294b; border-radius: 14px; padding: 8px 12px; font-size: 24px; }
        .brand-title { font-size: 20px; font-weight: 800; }
        .brand-subtitle { color: #a49aae; font-size: 12px; }
        .live-pill { color: #ff9eac; background: #46232f; border-radius: 14px; padding: 8px 12px; font-size: 11px; font-weight: 800; }
        .icon-button { color: #eee7f7; background: #272332; border: 1px solid #3b3546; border-radius: 12px; min-width: 42px; min-height: 40px; font-size: 18px; }
        .preview-frame { background: #1c1926; border: 1px solid #373042; border-radius: 20px; min-height: 485px; }
        .preview { border-radius: 18px; }
        .placeholder-icon { color: #ac7bd7; font-size: 48px; }
        .placeholder-title { color: #eee5f9; font-weight: 800; letter-spacing: 2px; }
        .placeholder-note { color: #aaa0b6; }
        .camera-controls { background: #1b1824; border: 1px solid #302b39; border-radius: 14px; padding: 9px; }
        .capture-controls { background: #1b1824; border: 1px solid #302b39; border-radius: 14px; padding: 9px; }
        .capture-button, .record-button { color: #f5f1fc; background: #33283f; border: 1px solid #584268; border-radius: 11px; min-height: 40px; padding: 0 14px; font-weight: 700; }
        .record-button { background: #542936; border-color: #874254; }
        .capture-status { color: #b9adca; font-size: 11px; }
        .device-select { min-height: 40px; }
        .sidebar { padding: 4px 0; }
        .sidebar-scroll, .sidebar-scroll viewport { background: #11101a; border: none; }
        .section-title { color: #aaa0b7; font-size: 11px; font-weight: 800; letter-spacing: 1.4px; margin-top: 3px; }
        .effect-tile, .scene-tile { background: #1d1a27; color: #f3edf9; border: 1px solid #332d3c; border-radius: 13px; min-width: 96px; min-height: 78px; padding: 7px; }
        .effect-tile:hover, .scene-tile:hover { background: #2a2435; }
        .effect-tile:checked, .scene-tile:checked { background: #392849; border-color: #c47bea; box-shadow: inset 0 0 0 1px #c47bea; }
        .tile-icon { color: #c9a8f5; }
        .tile-thumb { border-radius: 7px; }
        .tile-name { color: #d7cfe1; font-size: 10px; font-weight: 800; letter-spacing: .5px; }
        .choose-image { color: #e4d9ee; background: #292431; border: 1px solid #403747; border-radius: 12px; min-height: 38px; }
        .virtual-card { background: #1e1a28; border: 1px solid #453650; border-radius: 15px; padding: 13px; margin-top: 4px; }
        .virtual-title { font-weight: 800; }
        .virtual-status { color: #a79bac; font-size: 11px; }
        .effect-status { color: #fff; background: alpha(#171522, .88); border: 1px solid #59456d; border-radius: 10px; padding: 7px 10px; font-size: 11px; }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def refresh_devices(self):
        self.devices = []
        self.device_model.splice(0, self.device_model.get_n_items(), [_("Choose a camera…")])
        for path in sorted(p for p in os.listdir("/dev") if p.startswith("video") and p[5:].isdigit()):
            full = "/dev/" + path
            if not os.access(full, os.R_OK):
                continue
            self.devices.append(full)
            self.device_model.append(full)
        # Prefer the first readable video node and begin the preview automatically.
        if self.devices:
            self.device_dropdown.set_selected(1)
        return GLib.SOURCE_REMOVE

    def select_device(self, dropdown, _pspec):
        index = dropdown.get_selected()
        if index == 0 or index - 1 >= len(self.devices):
            return
        if self.worker:
            self.stop_camera()
        self.paused = False
        self.worker = CameraWorker(self.devices[index - 1], self.on_frame, self.camera_error)
        self.worker.start()

    def on_frame(self, frame, width, height):
        self.latest_frame = (frame, width, height)
        if self.paused:
            return GLib.SOURCE_REMOVE
        if self.virtual and self.virtual_status.get_text() == _(
                "Virtual camera is ready; waiting for a camera frame."):
            self.virtual_status.set_text(_("Virtual camera is live"))
        output = self.process_frame(frame, width, height)
        self.latest_processed_frame = (output, width, height)
        self.show_frame(output, width, height)
        self.write_recorded_frame(output, width, height)
        if self.virtual:
            self.push_virtual_frame(output, width, height)
        return GLib.SOURCE_REMOVE

    def capture_directory(self):
        pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        path = os.path.join(pictures or os.path.expanduser("~/Pictures"), "GnoMojo")
        os.makedirs(path, exist_ok=True)
        return path

    def capture_dialog_for(self, title, filename, mime_type, response_handler):
        dialog = Gtk.FileChooserNative.new(
            title, self.window, Gtk.FileChooserAction.SAVE, _("Save"), _("Cancel"))
        dialog.set_current_name(filename)
        dialog.set_current_folder(Gio.File.new_for_path(self.capture_directory()))
        file_filter = Gtk.FileFilter()
        file_filter.set_name(mime_type)
        file_filter.add_mime_type(mime_type)
        dialog.add_filter(file_filter)
        dialog.connect("response", response_handler)
        self.capture_dialog = dialog
        dialog.show()

    def take_photo(self, *_):
        if not self.latest_processed_frame:
            self.capture_status.set_text(_("Wait for a camera frame before taking a photo."))
            return
        self.pending_capture = self.latest_processed_frame
        filename = time.strftime("GnoMojo-%Y%m%d-%H%M%S.jpg")
        self.capture_dialog_for(
            _("Save photo"), filename, "image/jpeg", self.photo_chosen)

    def photo_chosen(self, dialog, response):
        try:
            if response == Gtk.ResponseType.ACCEPT:
                from PIL import Image

                path = dialog.get_file().get_path()
                raw, width, height = self.pending_capture
                Image.frombytes("RGB", (width, height), raw).save(path, "JPEG", quality=95)
                self.capture_status.set_text(_("Photo saved: %s") % os.path.basename(path))
        except Exception as exc:
            self.capture_status.set_text(_("Could not save photo: %s") % str(exc))
        finally:
            self.pending_capture = None
            self.capture_dialog = None
            dialog.destroy()

    def toggle_recording(self, *_):
        if self.video_writer:
            self.stop_recording()
            return
        if not self.latest_processed_frame:
            self.capture_status.set_text(_("Wait for a camera frame before recording."))
            return
        filename = time.strftime("GnoMojo-%Y%m%d-%H%M%S.mp4")
        self.capture_dialog_for(
            _("Save video"), filename, "video/mp4", self.video_chosen)

    def video_chosen(self, dialog, response):
        try:
            if response != Gtk.ResponseType.ACCEPT:
                return
            path = dialog.get_file().get_path()
            _, width, height = self.latest_processed_frame
            import cv2

            writer = cv2.VideoWriter(
                path, cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (width, height))
            if not writer.isOpened():
                writer.release()
                self.capture_status.set_text(_("Could not start video recording."))
                return
            self.video_writer = writer
            self.video_path = path
            self.recording_started = time.monotonic()
            self.record_button.set_label(_("Stop recording"))
            self.capture_status.set_text(_("Recording: 00:00"))
            self.recording_timer = GLib.timeout_add_seconds(1, self.update_recording_status)
        except Exception as exc:
            self.capture_status.set_text(_("Could not start video recording: %s") % str(exc))
        finally:
            self.capture_dialog = None
            dialog.destroy()

    def write_recorded_frame(self, raw, width, height):
        if not self.video_writer:
            return
        try:
            import cv2
            import numpy as np

            frame = np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 3))
            self.video_writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
        except Exception as exc:
            self.stop_recording()
            self.capture_status.set_text(_("Video recording failed: %s") % str(exc))

    def update_recording_status(self):
        if not self.video_writer:
            self.recording_timer = None
            return GLib.SOURCE_REMOVE
        elapsed = int(time.monotonic() - self.recording_started)
        self.capture_status.set_text(_("Recording: %s") % time.strftime("%M:%S", time.gmtime(elapsed)))
        return GLib.SOURCE_CONTINUE

    def stop_recording(self):
        if not self.video_writer:
            return
        writer, self.video_writer = self.video_writer, None
        writer.release()
        path, self.video_path = self.video_path, None
        self.recording_started = None
        if self.recording_timer:
            GLib.source_remove(self.recording_timer)
            self.recording_timer = None
        self.record_button.set_label(_("Record video"))
        self.capture_status.set_text(_("Video saved: %s") % os.path.basename(path))

    def process_frame(self, raw, w, h):
        # Pillow handles artistic transforms; OpenCV is used for face-tracked lenses.
        try:
            from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps
            im = Image.frombytes("RGB", (w, h), raw)
            if self.mirror:
                im = ImageOps.mirror(im)
            if self.effect == "flip":
                im = im.rotate(180)
            elif self.effect == "mono":
                im = ImageOps.grayscale(im).convert("RGB")
            elif self.effect == "warm":
                im = ImageEnhance.Color(im).enhance(1.25)
                tint = Image.new("RGB", im.size, (255, 168, 94))
                im = Image.blend(im, tint, .14)
            elif self.effect == "neon":
                im = ImageEnhance.Color(im).enhance(2.3)
                im = ImageEnhance.Contrast(im).enhance(1.3)
                im = ImageOps.invert(im)
            elif self.effect == "pixel":
                small = im.resize((max(1, w // 24), max(1, h // 24)), Image.Resampling.BILINEAR)
                im = small.resize((w, h), Image.Resampling.NEAREST)
            elif self.effect == "fisheye":
                import cv2
                import numpy as np

                # Inverse radial mapping keeps the warp continuous and fills the
                # whole frame. A forward mesh left gaps at tile boundaries and
                # produced black wedges on portrait aspect ratios.
                cached_maps = getattr(self, "_fisheye_maps", None)
                if cached_maps is None or cached_maps[0] != (w, h):
                    cx, cy = w / 2.0, h / 2.0
                    yy, xx = np.indices((h, w), dtype=np.float32)
                    dx, dy = (xx - cx) / cx, (yy - cy) / cy
                    scale = 1.0 - 0.22 * (dx * dx + dy * dy)
                    map_x = cx + dx * scale * cx
                    map_y = cy + dy * scale * cy
                    self._fisheye_maps = ((w, h), map_x, map_y)
                _, map_x, map_y = self._fisheye_maps
                warped = cv2.remap(np.asarray(im), map_x, map_y,
                                   interpolation=cv2.INTER_LINEAR,
                                   borderMode=cv2.BORDER_REPLICATE)
                im = Image.fromarray(warped)
            elif self.effect == "thermal":
                gray = ImageOps.autocontrast(ImageOps.grayscale(im))
                im = ImageOps.colorize(gray, black="#160047", blackpoint=0,
                                       mid="#ed1768", midpoint=120,
                                       white="#fff174", whitepoint=255).convert("RGB")
            elif self.effect == "comic":
                base = ImageOps.posterize(ImageEnhance.Color(im).enhance(1.65), 3)
                edges = ImageOps.invert(ImageOps.grayscale(im).filter(ImageFilter.FIND_EDGES))
                edges = ImageEnhance.Contrast(edges).enhance(3.0)
                im = ImageChops.multiply(base, edges.convert("RGB"))
            elif self.effect == "glitch":
                r, g, b = im.split()
                r = ImageChops.offset(r, 5, 0)
                b = ImageChops.offset(b, -5, 0)
                im = Image.merge("RGB", (r, g, b))
                draw = ImageDraw.Draw(im, "RGB")
                phase = int(time.monotonic() * 9) % max(1, h)
                for y in range(phase, h, 5):
                    draw.line((0, y, w, y), fill=(18, 12, 36), width=1)
                band_y = (phase * 7) % max(1, h - 18)
                band = im.crop((0, band_y, w, band_y + 12))
                im.paste(ImageChops.offset(band, 18, 0), (0, band_y))
            elif self.effect == "kaleido":
                left = im.crop((0, 0, w // 2, h // 2))
                top = Image.new("RGB", (w, h // 2))
                top.paste(left, (0, 0))
                top.paste(ImageOps.mirror(left), (w // 2, 0))
                bottom = ImageOps.flip(top)
                im = Image.new("RGB", (w, h))
                im.paste(top, (0, 0))
                im.paste(bottom, (0, h // 2))
            elif self.effect == "halo":
                glow = ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(15))).enhance(1.3)
                tint = Image.new("RGB", im.size, (155, 100, 255))
                glow = Image.blend(glow, tint, .23)
                im = Image.blend(im, glow, .42)
            elif self.effect == "vhs":
                r, g, b = im.split()
                im = Image.merge("RGB", (ImageChops.offset(r, 4, 0), g,
                                          ImageChops.offset(b, -4, 0)))
                draw = ImageDraw.Draw(im, "RGB")
                phase = int(time.monotonic() * 37) % max(1, h)
                for y in range(phase % 4, h, 4):
                    draw.line((0, y, w, y), fill=(10, 8, 20), width=1)
                band_y = phase % max(1, h - 20)
                band = im.crop((0, band_y, w, band_y + 12))
                im.paste(ImageChops.offset(band, int(10 + 8 * math.sin(phase)), 0),
                         (0, band_y))
                im = Image.blend(im, Image.effect_noise(im.size, 22).convert("RGB"), .045)
            elif self.effect == "prism":
                r, g, b = im.split()
                r = ImageChops.offset(r, 7, -2)
                b = ImageChops.offset(b, -7, 2)
                im = Image.merge("RGB", (r, g, b))
                im = ImageEnhance.Color(im).enhance(1.7)
                leak = Image.new("RGB", im.size, (255, 70, 175))
                im = Image.blend(im, leak, .08 + .04 * math.sin(time.monotonic() * 1.1))
            elif self.effect == "dream":
                soft = im.filter(ImageFilter.GaussianBlur(max(5, w // 65)))
                bloom = ImageEnhance.Brightness(soft).enhance(1.35)
                pink = Image.new("RGB", im.size, (255, 183, 222))
                blue = Image.new("RGB", im.size, (133, 170, 255))
                tint = Image.blend(pink, blue, .5 + .15 * math.sin(time.monotonic() * .7))
                bloom = Image.blend(bloom, tint, .22)
                im = Image.blend(im, bloom, .38)
            elif self.effect == "night":
                gray = ImageOps.autocontrast(ImageOps.grayscale(im))
                green = ImageOps.colorize(gray, black="#03130c", blackpoint=0,
                                          mid="#32a85b", midpoint=120,
                                          white="#d6ff9a", whitepoint=255).convert("RGB")
                green = Image.blend(green, Image.effect_noise(im.size, 36).convert("RGB"), .07)
                vignette = Image.new("L", im.size, 0)
                ImageDraw.Draw(vignette).ellipse((-w * .15, -h * .2, w * 1.15, h * 1.2), fill=255)
                vignette = vignette.filter(ImageFilter.GaussianBlur(max(18, w // 8)))
                im = Image.composite(green, Image.new("RGB", im.size, (0, 8, 4)), vignette)
                draw = ImageDraw.Draw(im)
                draw.rectangle((12, 12, 42, 15), fill="#8cff9a")
                draw.rectangle((12, 12, 15, 42), fill="#8cff9a")
                draw.rectangle((w - 42, 12, w - 12, 15), fill="#8cff9a")
                draw.rectangle((w - 15, 12, w - 12, 42), fill="#8cff9a")
            elif self.effect == "pop-art":
                color = ImageEnhance.Color(im).enhance(1.8)
                poster = ImageOps.posterize(color, 3)
                gray = ImageOps.grayscale(poster)
                ink = ImageOps.colorize(gray, black="#1d174d", white="#ffd84d").convert("RGB")
                hot = ImageOps.colorize(gray, black="#122b59", white="#ff4e78").convert("RGB")
                im = Image.blend(ink, hot, .38)
                draw = ImageDraw.Draw(im)
                for y in range(10, h, 16):
                    for x in range(10, w, 16):
                        if (x // 16 + y // 16) % 2 == 0:
                            draw.ellipse((x, y, x + 2, y + 2), fill="#fff2bd")
            elif self.effect == "rainbow":
                hue, sat, val = im.convert("HSV").split()
                shift = int((time.monotonic() * 24) % 256)
                hue = hue.point(lambda value: (value + shift) % 256)
                im = Image.merge("HSV", (hue, ImageEnhance.Contrast(sat).enhance(1.15), val)).convert("RGB")
            elif self.effect == "underwater":
                # Cool aquatic grade, moving caustic highlights, and soft vignette.
                blue = Image.new("RGB", im.size, (16, 120, 178))
                im = Image.blend(ImageEnhance.Color(im).enhance(1.35), blue, .22)
                shimmer = Image.new("RGBA", im.size, (0, 0, 0, 0))
                draw = ImageDraw.Draw(shimmer)
                phase = time.monotonic() * 2.2
                for x in range(-h, w + h, 54):
                    y = int(h * .34 + math.sin(x * .035 + phase) * h * .12)
                    draw.arc((x, y, x + 78, y + 38), 195, 345,
                             fill=(151, 246, 255, 105), width=3)
                im = Image.alpha_composite(im.convert("RGBA"), shimmer).convert("RGB")
            elif self.effect == "matrix":
                gray = ImageOps.grayscale(im)
                green = ImageOps.colorize(gray, black="#001008", blackpoint=0,
                                          mid="#087a31", midpoint=112,
                                          white="#baffcf", whitepoint=255).convert("RGB")
                draw = ImageDraw.Draw(green, "RGB")
                phase = int(time.monotonic() * 70) % max(1, h)
                for x in range(14, w, 29):
                    head = (phase + x * 7) % max(1, h)
                    for trail in range(4):
                        y = (head - trail * 20) % h
                        shade = max(45, 240 - trail * 48)
                        draw.rectangle((x, y, x + 2, y + 8), fill=(40, shade, 90))
                im = green
            elif self.effect == "portal":
                # Inverse swirl mapping avoids the holes and folded tiles of a
                # forward mesh while keeping the face inside the portal.
                import cv2
                import numpy as np

                cached_maps = getattr(self, "_portal_maps", None)
                if cached_maps is None or cached_maps[0] != (w, h):
                    cx, cy = w / 2.0, h / 2.0
                    yy, xx = np.indices((h, w), dtype=np.float32)
                    dx, dy = xx - cx, yy - cy
                    radius = np.sqrt((dx / cx) ** 2 + (dy / cy) ** 2)
                    strength = 0.95 * np.exp(-((radius - 0.62) / 0.25) ** 2)
                    ca, sa = np.cos(strength), np.sin(strength)
                    map_x = (cx + dx * ca - dy * sa).astype(np.float32)
                    map_y = (cy + dx * sa + dy * ca).astype(np.float32)
                    self._portal_maps = ((w, h), map_x, map_y)
                _, map_x, map_y = self._portal_maps
                phase = time.monotonic() * 1.4
                warped = cv2.remap(np.asarray(im), map_x, map_y,
                                   interpolation=cv2.INTER_LINEAR,
                                   borderMode=cv2.BORDER_REFLECT)
                im = Image.fromarray(warped)
                tint = Image.new("RGB", im.size, (124, 42, 240))
                im = Image.blend(ImageEnhance.Color(im).enhance(1.55), tint, .15)
                glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
                draw = ImageDraw.Draw(glow)
                cx, cy = w / 2.0, h / 2.0
                ring = min(w, h) * (.23 + .035 * math.sin(phase * 1.8))
                width = max(3, w // 120)
                draw.ellipse((cx-ring, cy-ring, cx+ring, cy+ring),
                             outline=(95, 231, 255, 185), width=width)
                ring2 = ring * 1.22
                draw.ellipse((cx-ring2, cy-ring2, cx+ring2, cy+ring2),
                             outline=(194, 110, 255, 105), width=max(2, width // 2))
                glow = Image.fromarray(cv2.GaussianBlur(
                    np.asarray(glow), (0, 0), max(4, w // 90)))
                im = Image.alpha_composite(im.convert("RGBA"), glow).convert("RGB")
            elif self.effect == "strobe":
                # Fast alternating club color wash and animated radial rays.
                beat = int(time.monotonic() * 5) % 4
                colors = ((255, 28, 120), (20, 210, 255), (255, 195, 32), (140, 48, 255))
                wash = Image.new("RGB", im.size, colors[beat])
                im = Image.blend(ImageEnhance.Color(im).enhance(1.8), wash, .18)
                overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
                draw = ImageDraw.Draw(overlay)
                cx, cy = w / 2, h / 2
                phase = time.monotonic() * 2.8
                for i in range(12):
                    angle = phase + i * math.tau / 12
                    x = cx + math.cos(angle) * w
                    y = cy + math.sin(angle) * h
                    draw.line((cx, cy, x, y), fill=(*colors[(i+beat) % 4], 40), width=max(2, w//140))
                im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
            elif self.effect in LENS_FILES:
                im = self.apply_face_lens(im)
            if self.scene == "custom" and self.custom_background:
                bg = ImageOps.fit(Image.open(self.custom_background).convert("RGB"), im.size,
                                  method=Image.Resampling.LANCZOS)
                im = self.replace_background(im, bg)
            elif self.scene != "none":
                im = self.decorate_scene(im)
            elif self.effect not in LENS_FILES:
                self.set_effect_status("")
            return im.tobytes()
        except Exception as exc:
            print(f"GnoMojo frame processing failed: {exc}")
            self.set_effect_status(_("Effect processing failed") + ": " + str(exc))
            return raw

    def apply_face_lens(self, image):
        """Detect a face and place its transparent lens using detected landmarks."""
        import cv2
        import numpy as np
        from PIL import Image

        h, w = image.height, image.width
        face = None
        face_model = resolve_model_file(FACE_MODEL)
        if face_model and hasattr(cv2, "FaceDetectorYN_create"):
            if self._face_detector is None or self._face_detector_size != (w, h):
                self._face_detector = cv2.FaceDetectorYN_create(
                    face_model, "", (w, h), 0.45, 0.3, 5000)
                self._face_detector_size = (w, h)
            frame_bgr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
            _, detected = self._face_detector.detect(frame_bgr)
            if detected is not None and len(detected):
                face = max(detected, key=lambda item: item[2] * item[3])
        if face is None:
            if not self._face_detection_attempted:
                self._face_detection_attempted = True
                cascade_path = os.path.join(ROOT, "assets", "cascades",
                                            "haarcascade_frontalface_default.xml")
                if os.path.isfile(cascade_path):
                    self._face_cascade = cv2.CascadeClassifier(cascade_path)
            if self._face_cascade is not None and not self._face_cascade.empty():
                gray = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY)
                faces = self._face_cascade.detectMultiScale(
                    gray, scaleFactor=1.06, minNeighbors=3, minSize=(36, 36))
                if len(faces):
                    x, y, fw, fh = max(faces, key=lambda rect: rect[2] * rect[3])
                    face = (x, y, fw, fh)
        if face is None:
            self.set_effect_status(_("Face not detected — face the camera"))
            return image
        asset_path = LENS_FILES.get(self.effect)
        if not asset_path or not os.path.isfile(asset_path):
            self.set_effect_status(_("Lens asset is missing"))
            return image
        if self.effect not in self._lens_assets:
            self._lens_assets[self.effect] = Image.open(asset_path).convert("RGBA")
        asset = self._lens_assets[self.effect]
        x, y, fw, fh = [float(value) for value in face[:4]]
        cx = x + fw / 2
        aspect = asset.width / asset.height
        pirate_eye_anchor = None
        pirate_eye_roll = 0.0
        plaster_anchor = None

        if self.effect in {"puppy", "cat"}:
            target_h = int(fh * (1.03 if self.effect == "puppy" else 1.05))
            target_w = int(target_h * aspect)
            # Lift both animal muzzles so their noses land over the user's nose.
            offset = .25
            pos = (int(cx - target_w / 2), int(y - fh * offset))
        elif self.effect in {"alien", "glasses", "nerd-glasses"}:
            lens_scale = {"alien": 1.50, "glasses": 1.42, "nerd-glasses": 1.48}[self.effect]
            target_w = int(fw * lens_scale)
            target_h = int(target_w / aspect)
            if len(face) >= 8:
                eyes_x = (float(face[4]) + float(face[6])) / 2
                eyes_y = (float(face[5]) + float(face[7])) / 2
            else:
                eyes_x, eyes_y = cx, y + fh * .37
            anchor_y = .60 if self.effect == "alien" else .50
            pos = (int(eyes_x - target_w / 2), int(eyes_y - target_h * anchor_y))
        elif self.effect == "pirate":
            if len(face) >= 8:
                eye_left, eye_right = sorted(
                    ((float(face[4]), float(face[5])),
                     (float(face[6]), float(face[7]))), key=lambda point: point[0])
                eye_x, eye_y = eye_left
                pirate_eye_roll = math.degrees(math.atan2(
                    eye_right[1] - eye_left[1], eye_right[0] - eye_left[0]))
            else:
                eye_x, eye_y = cx - fw * .16, y + fh * .37
            pirate_eye_anchor = (eye_x, eye_y)
            target_w = int(fw * 1.08)
            target_h = int(target_w / aspect)
            pos = (int(eye_x - target_w / 2), int(eye_y - target_h / 2))
        elif self.effect == "plaster":
            nose_x, nose_y = ((float(face[8]), float(face[9])) if len(face) >= 10
                              else (cx, y + fh * .56))
            eye_x = min(float(face[4]), float(face[6])) if len(face) >= 8 else cx - fw * .16
            cheek_x = eye_x + (nose_x - eye_x) * .12
            cheek_y = nose_y + fh * .07
            plaster_anchor = (cheek_x, cheek_y)
            target_w = int(fw * .25)
            target_h = max(1, int(target_w / aspect))
            pos = (int(cheek_x - target_w / 2), int(cheek_y - target_h / 2))
        elif self.effect == "earrings":
            target_w = target_h = 1
            pos = (0, 0)
        elif self.effect in {"wild-hair", "green-hair"}:
            target_w = int(fw * 1.24)
            target_h = int(target_w / aspect)
            pos = (int(cx - target_w / 2), int(y + fh * .12 - target_h))
        elif self.effect == "clown-nose":
            nose_x, nose_y = ((float(face[8]), float(face[9])) if len(face) >= 10
                              else (cx, y + fh * .56))
            target_w = int(fw * .22)
            target_h = int(target_w / aspect)
            pos = (int(nose_x - target_w / 2), int(nose_y - target_h / 2))
        elif self.effect == "crown":
            target_w = int(fw * 1.55)
            target_h = int(target_w / aspect)
            pos = (int(cx - target_w / 2), int(y + fh * .04 - target_h))
        else:  # Floating heart cloud
            target_w = int(fw * 1.18)
            target_h = int(target_w / aspect)
            drift = math.sin(time.monotonic() * 1.3) * fw * .04
            pos = (int(cx - target_w / 2 + drift), int(y - fh * .13))

        layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        if self.effect == "earrings":
            # Split the pair and anchor each hoop beside the corresponding ear.
            middle = asset.width // 2
            ear_y = int(y + fh * .55)
            for index, crop in enumerate((asset.crop((0, 0, middle, asset.height)),
                                          asset.crop((middle, 0, asset.width, asset.height)))):
                bounds = crop.getchannel("A").getbbox()
                if bounds:
                    crop = crop.crop(bounds)
                ear_h = int(fh * .38)
                ear_w = max(1, int(ear_h * crop.width / crop.height))
                earring = crop.resize((ear_w, ear_h), Image.Resampling.LANCZOS)
                ear_x = x + fw * (.04 if index == 0 else .96)
                layer.paste(earring, (int(ear_x - ear_w / 2), ear_y))
        else:
            lens = asset.resize((target_w, target_h), Image.Resampling.LANCZOS)
            if self.effect == "pirate":
                # Keep the eyepatch slightly cocked while following the eye line.
                angle = -12.0 - pirate_eye_roll
                lens = lens.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
                pos = (int(pirate_eye_anchor[0] - lens.width / 2),
                       int(pirate_eye_anchor[1] - lens.height / 2))
            elif self.effect == "plaster":
                lens = lens.rotate(-8, resample=Image.Resampling.BICUBIC, expand=True)
                pos = (int(plaster_anchor[0] - lens.width / 2),
                       int(plaster_anchor[1] - lens.height / 2))
            layer.paste(lens, pos)
        self.set_effect_status("")
        return Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB")

    def set_effect_status(self, message):
        if not self.effect_status:
            return
        self.effect_status.set_text(message)
        self.effect_status.set_visible(bool(message))

    def person_mask(self, image):
        """Run the bundled lightweight selfie segmenter and return a soft alpha mask."""
        import cv2
        import numpy as np
        from PIL import Image

        if not self._segmentation_attempted:
            self._segmentation_attempted = True
            segmentation_model = resolve_model_file(SEGMENTATION_MODEL)
            if segmentation_model:
                self._segmentation_net = cv2.dnn.readNetFromTFLite(segmentation_model)
        if self._segmentation_net is None:
            self.set_effect_status(_("Background segmentation model is unavailable"))
            return None
        now = time.monotonic()
        if self._segmentation_mask is None or now - self._segmentation_last_run >= .10:
            rgb = np.asarray(image.convert("RGB"))
            blob = cv2.dnn.blobFromImage(rgb, 1.0 / 255.0, (256, 256), swapRB=False)
            self._segmentation_net.setInput(blob)
            prediction = np.squeeze(self._segmentation_net.forward()).astype(np.float32)
            prediction = np.clip((prediction - .12) / .72, 0.0, 1.0)
            prediction = cv2.GaussianBlur(prediction, (0, 0), 1.25)
            self._segmentation_mask = cv2.resize(
                prediction, image.size, interpolation=cv2.INTER_LINEAR)
            self._segmentation_last_run = now
        mask = Image.fromarray(np.uint8(np.clip(self._segmentation_mask, 0, 1) * 255), "L")
        return mask

    def replace_background(self, foreground, background):
        """Composite a segmented person cleanly over a replacement image."""
        from PIL import Image

        mask = self.person_mask(foreground)
        if mask is None:
            return foreground
        cutout = foreground.convert("RGBA")
        cutout.putalpha(mask)
        composite = background.convert("RGBA")
        composite.alpha_composite(cutout)
        self.set_effect_status("")
        return composite.convert("RGB")

    def decorate_scene(self, im):
        """Replace the camera background and animate subtle scene details."""
        from PIL import Image, ImageChops, ImageDraw, ImageOps

        scene = self.scene
        path = SCENE_FILES.get(scene)
        foreground_mask = None
        if path and os.path.isfile(path):
            if not hasattr(self, "_scene_cache"):
                self._scene_cache = {}
            if scene not in self._scene_cache:
                self._scene_cache[scene] = Image.open(path).convert("RGB")
            background = ImageOps.fit(self._scene_cache[scene], im.size,
                                      method=Image.Resampling.LANCZOS)
            foreground_mask = self.person_mask(im)
            im = self.replace_background(im, background)

        w, h = im.size
        phase = time.monotonic()
        overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        if scene == "aurora":
            # Soft, slowly moving ribbons over the generated space environment.
            for band, color in enumerate(((55, 244, 201, 38), (108, 125, 255, 30), (170, 80, 255, 24))):
                top, bottom = [], []
                for px in range(-24, w + 25, 16):
                    wave = math.sin(px / 86 + phase * .32 + band * 1.7)
                    y0 = h * (.17 + band * .045) + wave * h * .055
                    top.append((px, y0))
                    bottom.append((px, y0 + h * .075))
                draw.polygon(top + list(reversed(bottom)), fill=color)
        if scene in {"aurora", "space"}:
            for i in range(24):
                px = (i * 131 + phase * (8 + i % 5)) % w
                py = (i * 71 + 13) % int(h * .72)
                pulse = int(90 + 100 * (0.5 + 0.5 * math.sin(phase * 1.5 + i)))
                r = 1 + i % 2
                draw.ellipse((px-r, py-r, px+r, py+r), fill=(255, 255, 255, pulse))
        elif scene in {"bar", "cafe", "rooftop", "sunset"}:
            for i in range(12):
                px = (i * 167 + phase * (5 + i % 4)) % w
                py = (i * 83 + 30) % max(1, int(h * .72))
                r = 3 + i % 5
                alpha = int(28 + 35 * (0.5 + 0.5 * math.sin(phase + i)))
                draw.ellipse((px-r, py-r, px+r, py+r), fill=(255, 213, 139, alpha))
        if scene == "aurora" or scene in {"space", "bar", "cafe", "rooftop", "sunset"}:
            if foreground_mask is not None:
                # Keep animated stars, aurora ribbons, and bokeh behind the
                # segmented person instead of drawing them across the face.
                background_mask = ImageOps.invert(foreground_mask)
                overlay.putalpha(ImageChops.multiply(
                    overlay.getchannel("A"), background_mask))
            im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
        return im

    def show_frame(self, raw, w, h):
        data = GLib.Bytes.new(raw)
        texture = Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8, data, w * 3)
        self.preview.set_paintable(texture)
        self.placeholder.set_visible(False)

    def camera_error(self, error):
        if error:
            next_device = self.device_dropdown.get_selected() + 1
            if next_device - 1 < len(self.devices):
                self.device_dropdown.set_selected(next_device)
                return GLib.SOURCE_REMOVE
            self.camera_status.set_text(_("Camera could not start") + ": " + error)
            self.placeholder.set_visible(True)
        else:
            self.camera_status.set_text("")
        return GLib.SOURCE_REMOVE

    def stop_camera(self):
        self.stop_recording()
        worker, self.worker = self.worker, None
        if worker:
            worker.stop()
        self.latest_frame = None
        self.latest_processed_frame = None
        self.preview.set_paintable(None)
        self.placeholder.set_visible(True)

    def effect_selected(self, button, key):
        if button.get_active():
            self.effect = key
            self.set_effect_status("")
            for _, other, _ in EFFECTS:
                if other != key and self.effect_buttons[other].get_active():
                    self.effect_buttons[other].set_active(False)
        elif self.effect == key:
            self.effect = "none"
            if key != "none" and not self.effect_buttons["none"].get_active():
                self.effect_buttons["none"].set_active(True)

    def scene_selected(self, button, key):
        if button.get_active():
            self.scene = key
            self.set_effect_status("")
            for _, other, _ in SCENES:
                if other != key and self.scene_buttons[other].get_active():
                    self.scene_buttons[other].set_active(False)
        elif self.scene == key:
            self.scene = "none"
            if key != "none" and not self.scene_buttons["none"].get_active():
                self.scene_buttons["none"].set_active(True)

    def toggle_mirror(self, button):
        self.mirror = button.get_active()

    def toggle_pause(self, *_):
        self.paused = not self.paused
        self.pause_button.set_label("▶" if self.paused else "Ⅱ")
        if self.paused:
            self.stop_recording()
            self.preview.set_paintable(None)
            self.placeholder.set_visible(True)
            self.virtual_status.set_text(_("Camera is paused"))
        elif self.latest_frame:
            raw, w, h = self.latest_frame
            output = self.process_frame(raw, w, h)
            self.latest_processed_frame = (output, w, h)
            self.show_frame(output, w, h)
            self.virtual_status.set_text(_("Virtual camera is live") if self.virtual else _("Select GnoMojo Camera in your video-call app."))

    def choose_background(self, *_):
        dialog = Gtk.FileChooserNative.new(_("Choose an image"), self.window, Gtk.FileChooserAction.OPEN, _("Choose image…"), _("Cancel"))
        filt = Gtk.FileFilter()
        filt.set_name(_("All images"))
        for mime in ("image/png", "image/jpeg", "image/webp", "image/bmp"):
            filt.add_mime_type(mime)
        dialog.add_filter(filt)
        dialog.connect("response", self.background_chosen)
        dialog.show()

    def background_chosen(self, dialog, response):
        if response == Gtk.ResponseType.ACCEPT:
            self.custom_background = dialog.get_file().get_path()
            self.scene = "custom"
            for _, key, _ in SCENES:
                self.scene_buttons[key].set_active(False)
        dialog.destroy()

    def toggle_virtual(self, *_):
        if self.virtual:
            self.stop_virtual()
            return
        device = os.environ.get("GNOMOJO_VIRTUAL_DEVICE", "/dev/video10")
        if not Gst.ElementFactory.find("v4l2sink"):
            self.virtual_status.set_text(_("Virtual camera needs v4l2loopback and GStreamer v4l2sink. See README.md."))
            return
        if not os.path.exists(device):
            self.virtual_button.set_sensitive(False)
            self.virtual_button.set_label(_("Loading…"))
            self.virtual_status.set_text(_("Requesting permission to create the virtual camera…"))
            threading.Thread(target=self.request_virtual_device, args=(device,), daemon=True).start()
            return
        if not os.access(device, os.W_OK):
            self.virtual_status.set_text(_("No permission to write to virtual camera device") + ": " + device)
            return
        self.start_virtual_output(device)

    def request_virtual_device(self, device):
        """Ask Polkit to load v4l2loopback after the user explicitly starts output."""
        device_index = device.rsplit("video", 1)[-1]
        pkexec = shutil.which("pkexec")
        modprobe = shutil.which("modprobe") or "/usr/sbin/modprobe"
        if not pkexec or not os.path.exists(modprobe):
            GLib.idle_add(self.finish_virtual_device, device,
                          _("Install v4l2loopback, then retry virtual camera."))
            return
        try:
            proc = subprocess.run(
                [pkexec, modprobe, "v4l2loopback", "devices=1",
                 f"video_nr={device_index}", "card_label=GnoMojo Camera",
                 "exclusive_caps=1"], capture_output=True, text=True, timeout=45)
            if proc.returncode:
                detail = (proc.stderr or proc.stdout).strip()
                GLib.idle_add(self.finish_virtual_device, device,
                              detail or _("Permission was not granted to load v4l2loopback."))
                return
            for _attempt in range(30):
                if os.path.exists(device):
                    break
                time.sleep(.1)
            GLib.idle_add(self.finish_virtual_device, device, "")
        except Exception as exc:
            GLib.idle_add(self.finish_virtual_device, device, str(exc))

    def finish_virtual_device(self, device, error):
        self.virtual_button.set_sensitive(True)
        self.virtual_button.set_label(_("Start"))
        if error:
            self.virtual_status.set_text(_("Virtual camera could not start") + ": " + error)
            return GLib.SOURCE_REMOVE
        if not os.path.exists(device):
            self.virtual_status.set_text(_("Virtual camera device was not created") + ": " + device)
            return GLib.SOURCE_REMOVE
        if not os.access(device, os.W_OK):
            self.virtual_status.set_text(_("No permission to write to virtual camera device") + ": " + device)
            return GLib.SOURCE_REMOVE
        self.start_virtual_output(device)
        return GLib.SOURCE_REMOVE

    def start_virtual_output(self, device):
        try:
            pipeline = Gst.parse_launch(
                f'appsrc name=framesrc is-live=true format=time do-timestamp=true '
                f'caps="video/x-raw,format=RGB,width=640,height=480,framerate=30/1" '
                f'! videoconvert ! v4l2sink device="{device}" sync=false')
            self.virtual_src = pipeline.get_by_name("framesrc")
            self.virtual_bus = pipeline.get_bus()
            self.virtual_bus.add_signal_watch()
            self.virtual_bus.connect("message::error", self.virtual_output_error)
            result = pipeline.set_state(Gst.State.PLAYING)
            if result == Gst.StateChangeReturn.FAILURE:
                raise RuntimeError(_("GStreamer rejected the virtual camera pipeline"))
            self.virtual = pipeline
            self.virtual_button.set_label(_("Stop"))
            self.virtual_status.set_text(
                _("Virtual camera is live") if self.latest_frame else
                _("Virtual camera is ready; waiting for a camera frame."))
        except Exception as exc:
            self.virtual = None
            self.virtual_status.set_text(_("Virtual camera could not start") + ": " + str(exc))

    def virtual_output_error(self, _bus, message):
        error, debug = message.parse_error()
        if self.virtual:
            self.virtual.set_state(Gst.State.NULL)
            self.virtual = None
        if self.virtual_bus:
            self.virtual_bus.remove_signal_watch()
            self.virtual_bus = None
        self.virtual_button.set_label(_("Start"))
        self.virtual_status.set_text(_("Virtual camera could not start") + ": " + error.message)

    def push_virtual_frame(self, raw, w, h):
        if not self.virtual or w != 640 or h != 480 or self.paused:
            return
        buf = Gst.Buffer.new_allocate(None, len(raw), None)
        buf.fill(0, raw)
        buf.duration = Gst.SECOND // 30
        self.virtual_src.emit("push-buffer", buf)

    def stop_virtual(self):
        if self.virtual:
            self.virtual.set_state(Gst.State.NULL)
            self.virtual = None
        if self.virtual_bus:
            self.virtual_bus.remove_signal_watch()
            self.virtual_bus = None
        self.virtual_button.set_label(_("Start"))
        self.virtual_status.set_text(_("Virtual camera stopped"))

    def setup_indicator(self):
        if AppIndicator is None:
            self.minimize_button.set_tooltip_text(_("Status icon requires Ayatana AppIndicator3."))
            return
        try:
            self.indicator = AppIndicator.Indicator.new(APP_ID, "camera-web", AppIndicator.IndicatorCategory.APPLICATION_STATUS)
            self.indicator.set_status(AppIndicator.IndicatorStatus.ACTIVE)
            menu = Gtk.Menu()
            for label, callback in ((_("Open GnoMojo"), self.restore), (_("Pause camera"), self.toggle_pause), (_("Quit"), self.quit_app)):
                item = Gtk.MenuItem.new_with_label(label)
                item.connect("activate", callback)
                menu.append(item)
            menu.show_all()
            self.indicator.set_menu(menu)
        except Exception:
            self.indicator = None

    def minimize(self):
        if self.indicator:
            self.window.set_visible(False)
        else:
            self.window.minimize()

    def restore(self, *_):
        self.window.set_visible(True)
        self.window.present()

    def on_close(self, *_):
        self.window.set_visible(False)
        return True

    def quit_app(self, *_):
        if self.worker:
            self.stop_camera()
        if self.virtual:
            self.stop_virtual()
        self.quit()

    def do_shutdown(self):
        if self.worker:
            self.stop_camera()
        if self.virtual:
            self.stop_virtual()
        Gtk.Application.do_shutdown(self)


if __name__ == "__main__":
    app = GnoMojo()
    raise SystemExit(app.run(None))
