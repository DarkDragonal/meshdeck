<div align="center">

<img src="docs/icone.png" width="96" alt="MeshDeck icon">

# MeshDeck

**3D model viewer & library for 3D printing, for Windows.**
Open, measure, position and resize your models, and browse your folders with thumbnails.
A free alternative to the discontinued Windows 3D Viewer.

<sub>Formerly known as <i>Visualizador STL / STL Viewer</i>.</sub>

[![Ko-fi](https://img.shields.io/badge/Support_on-Ko--fi-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/darkdragonal)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![MIT License](https://img.shields.io/badge/license-MIT-00ae9b)

🇺🇸 **English** &nbsp;|&nbsp; 🇧🇷 [Português](README.pt-BR.md)

</div>

![Viewer](docs/en/viewer.png)

## Features

- **Formats:** STL (ASCII and binary), 3MF (including OrcaSlicer, Bambu Studio and PrusaSlicer projects), OBJ and PLY. **.zip** files from Printables and Thingiverse open directly, letting you pick the models inside.
- **On-model tools:** move, rotate (free or in 5° steps) and scale by dragging handles on the model.
- **Measure distance** between two points on the model, with ΔX, ΔY and ΔZ.
- **Multiple objects on the bed:** import more models, select with a click and use **Auto-arrange** to spread them out without touching.
- **Undo and redo** (Ctrl+Z / Ctrl+Y) for every change.
- **Configurable build volume:** objects turn red when they leave the print area.
- **Library** that works like a file explorer: browse into folders (← button, Backspace or the mouse back button), folders show a collage of the models inside, switch between **Thumbnails** and **List**, resize thumbnails in Settings or with Ctrl + mouse wheel, search by name and see details (dimensions, triangles, size and date).
- **Manage your files without leaving the app:** copy, cut, paste, rename (F2), duplicate, new folder, extract .zip and delete (goes to the Recycle Bin). Everything can be undone with **Ctrl+Z**, and duplicate names ask whether to replace, skip or keep both.
- **Up to 4 panes side by side**, each with its own tabs: drag files from one to another to move them (Ctrl copies) or drop files straight from Windows Explorer.
- **Save the plate** (Ctrl+S): keeps every part in place in a `.meshdeck` file, to continue later.
- **Smooth with heavy models:** files open in the background, with a progress bar and Cancel; thumbnails too.
- **Looks:** plate shadow, smooth surfaces, outline on the selected part, animated camera, auto-rotate and light or dark theme (follows Windows).
- **Rotating preview** of the selected model in the Library, and drag files and folders between folders, tree, Favorites and tabs.
- **Split and merge parts:** a file with several loose parts becomes separate parts (named as in the 3MF) that you can move on their own; **Ctrl + click** selects several to move, rotate or merge; **Lay face on plate** (L) puts the clicked face down on the plate.
- **Export to STL, 3MF, OBJ or PLY** (all in one file or each part in its own file) and **take a screenshot of the plate (PNG)** from the right-click menu.
- **Side panel with 5 tabs:** Object, Parts on the plate (hide, duplicate, plate usage), Quick library (drag onto the plate), Appearance (colors, plate name and size) and Settings. The width is adjustable and one button hides the panel.
- **Three ways to switch between Library and Viewer:** switch, side bar or single button, your choice, plus **Ctrl+Tab** in all of them.
- **Windows 11–style library:** back, forward and up at the top (Alt+← / Alt+→ and the mouse side buttons), **Recent**, **Favorites**, **Your folders** (each added folder with its name, location and model count), sort by name, date, size or type, and a **Details** pane you can show, hide and resize (Alt+Shift+P).
- **For 3D printing: open in your slicer.** Pick your slicer in **Settings → Slicer** (OrcaSlicer, PrusaSlicer, Bambu Studio, UltiMaker Cura, SuperSlicer, Creality Print, CHITUBOX, Lychee Slicer or any other). Right-clicking a model in the library or on the plate then shows **Open in slicer**. From the plate, objects keep their current position. If you only want to view models, you can ignore this option.
- **7 languages:** Português (Brasil), English, Español, Français, Deutsch, Italiano and 日本語. The program starts in your Windows language and can be changed in **Settings → Language**.

<p align="center">
  <img src="docs/en/library.png" width="49%" alt="Library">
  <img src="docs/en/tools.png" width="49%" alt="Tools and right-click menu">
</p>

## How to use

| Action | How |
|---|---|
| Move a part | Drag the part with the left button |
| Rotate the plate | Drag with the right button (or the left one off the parts) |
| Pan the view | Drag with the middle button or with **Shift** |
| Select several parts | **Ctrl** + click · **Ctrl+A** for all |
| Split into parts / merge parts | **Ctrl+Shift+S** / **Ctrl+J** |
| Lay a face on the plate | **L**, then click the face |
| Zoom | Mouse wheel |
| Tools menu | Right-click (without dragging) |
| Move / Rotate / Scale / Measure | **M** / **R** / **S** / **D** (Esc to exit) |
| Free rotation, without 5° steps | Hold **Shift** while dragging the ring |
| Fit to screen | **F** or double-click |
| Open / Add to plate / Export | **Ctrl+O** / **Ctrl+I** / **Ctrl+E** |
| Undo / Redo | **Ctrl+Z** / **Ctrl+Y** |
| Remove object | **Delete** |

All shortcuts, including the library ones, are in **Settings → Keyboard shortcuts** (or **F1**). The most used tools are also in the toolbar at the top left of the plate.

**Updates:** the GitHub version tells you at the bottom of the window when a new version is out (it checks GitHub at most once a day; you can turn it off in **Settings → System**). The Microsoft Store version is updated by the Store.

## Installation

### Option 1: download the ready-to-use program
1. On the [Releases](../../releases/latest) page, download **`MeshDeck-…-windows.zip`**.
2. Extract it to a folder (for example, `Documents\MeshDeck`) and open **MeshDeck.exe**.

> **“Windows protected your PC”?** This appears because the program is not signed with a paid certificate. Click **More info → Run anyway**. The code is open source and the `.exe` is built automatically by GitHub from it (see the *Actions* tab).

### Option 2: run from source
1. Install [Python 3.10 or newer](https://www.python.org/downloads/), checking **Add python.exe to PATH**.
2. Download this repository (**Code → Download ZIP**) and extract it.
3. Double-click **`Testar_sem_EXE.bat`** to open the program directly.
4. To build the `.exe`, double-click **`Gerar_EXE.bat`**. The program ends up in `dist\MeshDeck`.

Or from a terminal:

```bat
pip install -r requirements.txt
python MeshDeck.py
```

### Open files with a double-click
In the program (`.exe` version), go to **Settings → System → Use as default viewer** and follow the instructions. It works for `.stl`, `.3mf`, `.obj` and `.ply`.

## FAQ

**Where are the settings and thumbnails stored?**
In the `Dados` folder, next to the program, so they go along on OneDrive or a USB drive and survive a Windows reinstall. A copy is kept on the PC, so you can download a new version to any folder without losing them. Thumbnails and the error log stay in `%APPDATA%\VisualizadorSTL`. If something goes wrong, the `erros.log` file in that folder helps find the cause. Thumbnails can be cleared in **Library → Clear thumbnail cache**.

**The model shows up in red.**
It is outside the build volume. Set your printer size in **Appearance → Printer plate** (default is 220 × 220 × 250 mm).

## Translations

All texts live in [`idiomas.py`](idiomas.py). Found an odd translation or want to add a language? Open an issue or send a pull request — just follow the pattern of the existing languages.

## Support the project

If MeshDeck helped you, consider buying me a coffee ☕

[![Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/darkdragonal)

Suggestions and bug reports are welcome in [Issues](../../issues).

## License

Distributed under the MIT License. See [LICENSE](LICENSE).
