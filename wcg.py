import os
import subprocess
import shutil
import time
import logging
from utils import generateKonsoleColors, getPalette, getWallpaper, lighten, setColorScheme, kcolorschemes
from watchdog.observers import Observer
from watchdog.events import LoggingEventHandler
from watchdog.events import FileSystemEventHandler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")


def _replace_placeholders_in_file(path, mapping):
    with open(path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    with open(path, "w", encoding="utf-8") as f:
        for line in lines:
            for key, val in mapping.items():
                line = line.replace("{" + key + "}", val)
            f.write(line)


def changeWallpaper(imagePath):
    logging.info("Change wallpaper called for: %s", imagePath)
    palette = getPalette(imagePath)

    if not palette:
        logging.warning("getPalette returned None or empty for %s — skipping", imagePath)
        return

    colorTuple = palette[0]
    background1 = lighten(palette[0], 1)
    background2 = lighten(palette[0], 1.1)
    background3 = lighten(palette[0], 0.8)
    background4 = lighten(palette[0], 0.9)
    background5 = lighten(palette[0], 1.2)
    background6 = lighten(palette[0], 1.2)
    accent1 = lighten(palette[1], 1)
    accent2 = lighten(palette[1], 0.9)
    accent3 = lighten(palette[1], 1.1)
    header1 = background2
    header2 = background1
    header3 = background4

    # Ensure destination directory exists
    os.makedirs(kcolorschemes, exist_ok=True)

    colorName = "WCG"

    newColorScheme = os.path.join(kcolorschemes, f"{colorName}.colors")
    newColorSchemeNoHeader = os.path.join(kcolorschemes, f"{colorName}-NoHeader.colors")
    newColorSchemeDarkHeader = os.path.join(kcolorschemes, f"{colorName}-DarkHeader.colors")
    newColorSchemePlain = os.path.join(kcolorschemes, f"{colorName}-Plain.colors")

    colorScheme, mode = setColorScheme(colorTuple)

    # copy base template to all variants
    shutil.copy(colorScheme, newColorScheme)
    shutil.copy(colorScheme, newColorSchemeNoHeader)
    shutil.copy(colorScheme, newColorSchemeDarkHeader)
    shutil.copy(colorScheme, newColorSchemePlain)

    mapping = {
        "BACKGROUND_1": background1,
        "BACKGROUND_2": background2,
        "BACKGROUND_3": background3,
        "BACKGROUND_4": background4,
        "BACKGROUND_5": background5,
        "BACKGROUND_6": background6,
        "ACCENT_1": accent1,
        "ACCENT_2": accent2,
        "ACCENT_3": accent3,
        "HEADER_1": header1,
        "HEADER_2": header2,
        "HEADER_3": header3,
        "NAME": colorName,
    }

    # Replace placeholders in all generated files
    for path in (newColorScheme, newColorSchemeNoHeader, newColorSchemePlain, newColorSchemeDarkHeader):
        try:
            _replace_placeholders_in_file(path, mapping)
        except Exception:
            logging.exception("Failed to replace placeholders in %s", path)

    # Apply color scheme
    try:
        subprocess.Popen(["plasma-apply-colorscheme", "BreezeDark"], stdout=subprocess.PIPE).wait()
        subprocess.Popen(["plasma-apply-colorscheme", colorName], stdout=subprocess.PIPE).wait()
    except Exception:
        logging.exception("Failed to apply colorscheme via plasma-apply-colorscheme")

    # Generate konsole colors and profile
    try:
        generateKonsoleColors(mode, palette)
    except Exception:
        logging.exception("Failed to generate konsole colors")


# main watcher loop
wallpaperConfigFile = os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
oldWallpaper = getWallpaper()

# reduce watchdog internal verbosity (prevents repeated INFO lines)
logging.getLogger("watchdog").setLevel(logging.WARNING)

class WallpaperEventHandler(FileSystemEventHandler):
    def __init__(self, target_path, debounce_seconds=1.0):
        super().__init__()
        self.target_path = os.path.abspath(target_path)
        self.debounce = float(debounce_seconds)
        self._last_time = 0.0

    def _is_target(self, event):
        try:
            return os.path.abspath(event.src_path) == self.target_path
        except Exception:
            return False

    def on_modified(self, event):
        if not self._is_target(event):
            return
        now = time.time()
        if now - self._last_time < self.debounce:
            return
        self._last_time = now

        global oldWallpaper
        try:
            newWallpaper = getWallpaper()
            if newWallpaper and newWallpaper != oldWallpaper:
                try:
                    changeWallpaper(newWallpaper)
                    oldWallpaper = newWallpaper
                except Exception:
                    logging.exception("Failed to handle wallpaper change")
        except Exception:
            logging.exception("Error while reading wallpaper in event handler")

event_handler = WallpaperEventHandler(wallpaperConfigFile, debounce_seconds=1.0)
observer = Observer()
# schedule the directory that contains the config file (watchdog expects a directory path)
observer.schedule(event_handler, os.path.dirname(wallpaperConfigFile) or ".", recursive=False)
observer.start()

try:
    while True:
        try:
            newWallpaper = getWallpaper()
            if newWallpaper and (newWallpaper != oldWallpaper):
                try:
                    changeWallpaper(newWallpaper)
                    oldWallpaper = newWallpaper
                except Exception:
                    logging.exception("changeWallpaper failed for newWallpaper; attempting to restore oldWallpaper")
                    try:
                        changeWallpaper(oldWallpaper)
                    except Exception:
                        logging.exception("Failed to restore oldWallpaper")
            time.sleep(1)
        except Exception:
            logging.exception("Error in main loop; sleeping briefly")
            time.sleep(1)
except KeyboardInterrupt:
    observer.stop()
observer.join()
