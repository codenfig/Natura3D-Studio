"""Instantiate and exercise the desktop shell. Run in a graphical environment or with QT_QPA_PLATFORM=offscreen."""
import tempfile
from PySide6.QtWidgets import QApplication
from natura3d.app import Studio, STYLE

def main():
    app=QApplication([]); app.setStyle("Fusion");app.setStyleSheet(STYLE)
    with tempfile.TemporaryDirectory() as tmp:
        w=Studio(tmp)
        assert w.nav.count()==8
        w.add("Sphere"); assert len(w.scene.objects)==2
        w.undo(); assert len(w.scene.objects)==1
        w.redo(); assert len(w.scene.objects)==2
        w.select(w.scene.objects[-1].id); w.subdivide(); assert len(w.scene.objects[-1].faces)==3840
        w.change_page("Animation");w.keyframe();assert "1" in w.scene.objects[-1].keyframes
        w.change_page("Add-on Manager")
        assert w.pages.currentWidget()==w.extension_page
        w.dirty=False
        print("Desktop shell smoke check passed (does not certify viewport graphics).")
if __name__=="__main__":main()
