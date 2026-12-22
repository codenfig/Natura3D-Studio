# Development roadmap

The goals are incremental, not a claim that every planned feature is already implemented.

## v0.1 developer preview — implemented

- Original desktop workspace shell, templates, recent projects, keyboard actions and command search.
- GPU shader-based OpenGL viewport, camera navigation, mesh picking, four primitive generators, object transforms, subdivision, visibility, color, OBJ and local project JSON.
- Transform keyframes and playback; viewport PNG capture.
- Public JSON/Python extension protocol, install/update/enable/disable/uninstall, declarative workspace commands and trust prompt.
- Independent terrain, character blockout, image relief and FFmpeg clip trimming extensions.
- Tests and extension packaging.

## v0.2 — editor reliability and SDK

- Validate on physical Windows/Linux/macOS desktop graphics drivers. Improve renderer diagnostics.
- Vertex/edge/face editing, transform gizmos, smoothing, mesh normals, editable scene lights and cameras.
- Dockable, customizable panels, consistent accessibility, drag/drop assets, native installer.
- Add glTF/GLB and STL; investigate FBX support and license constraints.
- Scene transactions and memory-aware geometry/undo, persistent user preferences.
- Versioned API contracts, dependency metadata/resolution, package signatures and isolated OS permissions.
- Additional native UI extension points and documented app/plugin compatibility.
- Cross-platform automated UI integration tests.

## v0.3 — production extensions

- AI-assisted image-to-3D: independently downloaded model weights, reconstruction, mesh cleanup, UV/material generation; validate model licenses and GPU performance before shipping.
- Character modeling with topology, sculpting, rigging, facial animation, clothing and motion capture.
- Timeline video editor, audio synchronization, multi-track composition, transitions and VFX.
- Render output beyond viewport previews; camera controls, material/shader editor, offline renderer.
- Terrain erosion, plants, cities, water, cloth, particles, simulations and environment templates.

## Beyond

- Signed extension marketplace, developer documentation and submission review.
- Optional AI and cloud rendering, independent from offline core.
- Production hardening and performance profiling before commercial release.
