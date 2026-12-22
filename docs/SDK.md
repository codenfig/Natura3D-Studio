# Natura3D extension SDK v1

## Design

The API runs a JSON-based mesh-producing command on demand in a child Python interpreter. It decouples extensions from Qt and the renderer. The core consumes validated scene data. No extension is imported during scanning or installation.

Each package has a root-level `manifest.json` and `addon.py`. ZIP the **contents**, not the enclosing folder. Extra Python files/assets can be provided alongside the entry point. Independently package and test every extension; include README, license and dependency instructions before distribution.

Example manifest:

```json
{
  "id": "example_mesh",
  "name": "Example Mesh",
  "version": "0.1.0",
  "api_version": 1,
  "description": "Adds a triangle",
  "workspace": "Example workspace",
  "permissions": [],
  "commands": [
    {"id": "make_mesh", "label": "Make triangle", "parameters": []}
  ]
}
```

Example entry point:

```python
def run(command, parameters):
    if command != "make_mesh":
        raise ValueError("Unknown command")
    return [{
        "name": "Triangle",
        "vertices": [[0, 0, 0], [2, 0, 0], [0, 2, 0]],
        "faces": [[0, 1, 2]],
        "color": [0.3, 0.7, 0.6]
    }]
```

The returned list may contain up to 250 mesh dictionaries. Optional keys: location, rotation (XYZ degrees), scale, color (RGB from 0 to 1), visible and keyframes (frame-number strings mapping to location/rotation/scale vectors). IDs are assigned by the host.

Alternatively return `{"objects": [], "message": "Export completed"}` for a tool that produces a user-selected external file rather than mesh data.

Supported parameter types: integer, number, text, image, video and output_video. Numeric parameters can specify min, max and default. Image parameters provide a luminance grid no larger than 64×64 instead of the source path; video paths are explicitly selected by the user. For all parameters, validate values before use. Raise exceptions for errors. Do not assume the host will enforce declared permissions.

## Lifecycle

1. Install ZIP (safe paths, size limit, compatible API manifest).
2. User explicitly trusts and enables. Workspace appears.
3. Run a command; the host executes the package with a 45-second timeout.
4. Disable to remove access; uninstall to remove package files.
5. Update via ZIP; existing installation is replaced only via explicit update, then disabled until trusted again.

The public API v1 is intentionally small. Registration of arbitrary native panels, menus and nodes, remote marketplace updates, signing and OS sandboxing are future SDK work. Manage extension dependencies explicitly (no automatic dependency downloads). The process runs as the user's OS account; it is not a security sandbox.

## Trusted scripting

The Developer Studio exposes the current scene, studio window and MeshObject class. For example:

```python
obj = scene.add("Cube")
obj.location = [2, 0, 0]
obj.color = [0.6, 0.5, 0.2]
print(obj.name)
```

Scripts execute in the GUI process. Use only your own reviewed scripts. This is a developer preview and not a stable public GUI object API.
