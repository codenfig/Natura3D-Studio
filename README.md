# Natura3D Studio

**v0.1.0 — desktop foundation (developer preview)**

A lightweight, extensible 3D creation studio focused on an approachable workflow, local processing and independently installable tools. The long-term vision is a platform for 3D content, characters, animation, environments and video production. This release is a real, early prototype, **not** a production replacement for Blender or a complete AI/VFX suite.

![Natura3D Studio home workspace](docs/home-preview.png)

## Quick start

Requirements: Python 3.11 or later, an OpenGL 3.3-capable GPU/driver, and a graphical desktop. Windows, Linux and macOS are development targets; only automated Linux headless checks have been performed.

```bash
git clone https://github.com/codenfig/Natura3D-Studio.git
cd Natura3D-Studio
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- Linux/macOS: `source .venv/bin/activate`

```bash
python -m pip install -e .
python -m natura3d
```

On Linux a working Qt platform plugin/display and OpenGL drivers are required. The default core install has no AI weights, video engine, cloud service or account requirement. PySide6 Essentials is used instead of the complete Qt distribution.

## Try it

1. Choose **Geometry**, **Product study**, or **Environment** on Home, or start an empty project.
2. Add a cube, sphere, cylinder or plane. Select via viewport click or Scene explorer.
3. Edit object position, rotation, scale, name, visibility and material color. Duplicate, delete, subdivide and undo/redo.
4. Orbit with middle/right mouse drag, pan with Shift+drag, zoom with scroll and frame an object using **F**.
5. Open Animation. Set a pose, click **+ Keyframe**, move to another frame, edit the pose and add another keyframe. Press Play to preview interpolated transforms.
6. Save the scene as `.n3d` (JSON). Import or export OBJ. Export the active viewport to PNG.
7. Search actions with Ctrl+K. Drop a project, OBJ or extension ZIP into the window.
8. Use Developer Studio to execute trusted local Python scripts. See [SDK guide](docs/SDK.md).

## Optional extensions

The core never installs these packages automatically. To build the independent ZIPs:

```bash
python scripts/package_addons.py
```

Install a ZIP from `dist/addons/` in Add-on Manager. Review its source before enabling; enabling adds its workspace to the navigation rail. Run the tool and edit the results in Modeling.

| Extension | Implemented capability |
|---|---|
| Terrain Generator | Seeded mountain/valley triangulated terrain |
| Character Blockout | Separate editable stylized humanoid mesh volumes |
| Image Relief | Grayscale brightness to 3D relief mesh, not AI reconstruction |
| Video Trim & Export | Trim local clips and export MP4; optional FFmpeg executable on PATH |

The video extension needs FFmpeg built with H.264/AAC encoders. It refuses existing output paths. Short clips only: the command worker has a 45-second limit. No FFmpeg binary or codec is bundled.

See [Extension developer guide](docs/SDK.md) and [development roadmap](docs/ROADMAP.md).

## Security and licensing

Extensions are validated at installation, installed in the local application data directory, disabled by default and require explicit trust before enablement. Enabled commands execute on demand in a child Python process, with a timeout and validated mesh output. This process is **not an OS sandbox**: trusted extensions and console code have the user's normal privileges. Permission declarations are informational, not enforced security policy. Do not install unknown code; no automatic dependency installation or online marketplace is provided.

A project license has not yet been selected by the owner. No redistribution license is granted by this repository until an explicit license is adopted. Third-party dependencies have their own licenses; review them (especially Qt's LGPL/commercial obligations and any FFmpeg build) before distributing installers.

## Tests

```bash
python -m unittest discover -s tests -v
```

The standard-library tests cover model validation, serialization, undo/redo, OBJ interchange, keyframes, ZIP installation, lifecycle/traversal safety and actual example extension results. FFmpeg testing is skipped when the executable is absent. Additional optional GUI and graphics checks:

```bash
python scripts/smoke_ui.py
python scripts/smoke_gl.py
```

Use a desktop with an OpenGL 3.3 graphics context to verify interactive drawing. On Linux headless environments, the GL check tries EGL; the Qt shell can use `QT_QPA_PLATFORM=offscreen`, but that platform cannot validate a visible QOpenGLWidget.

## Project layout

```text
natura3d/          desktop shell, scene, geometry, viewport, extension host
addons/            independent sample extension packages
scripts/           package and smoke-test tools
tests/             automated core and addon tests
docs/              SDK, roadmap and actual home workspace capture
pyproject.toml     minimal Python package metadata
```
