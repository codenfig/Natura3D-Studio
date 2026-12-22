"""Natura3D Studio desktop shell. All optional creative features are extensions."""
from pathlib import Path
from copy import deepcopy
import io, sys, traceback, contextlib
from PySide6.QtCore import Qt, QTimer, QStandardPaths, QSettings, Signal, QObject, QThread
from PySide6.QtGui import QAction, QKeySequence, QColor, QFont, QShortcut, QImage
from PySide6.QtWidgets import (
    QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QFormLayout,
    QLabel,QPushButton,QListWidget,QListWidgetItem,QStackedWidget,QSplitter,QFrame,
    QDoubleSpinBox,QSpinBox,QSlider,QFileDialog,QMessageBox,QColorDialog,QPlainTextEdit,
    QLineEdit,QDialog,QDialogButtonBox,QCheckBox,QScrollArea,QInputDialog,QGroupBox,
    QDockWidget,QMenu,QToolBar,QComboBox,QProgressDialog
)
from . import __version__
from .geometry import PRIMITIVES
from .scene import Scene, History, read_obj, write_obj, MeshObject
from .addons import AddonManager
from .viewport import Viewport

STYLE="""
QWidget{background:#171d24;color:#dce5eb;font-size:12px;font-family:'Inter','Segoe UI','Arial';}
QMainWindow::separator,QSplitter::handle{background:#34414b;width:2px;height:2px}
QMenuBar{background:#1c252e;color:#cad5df;padding:3px}
QMenuBar::item:selected,QMenu::item:selected{background:#32544f}
QMenu{background:#24313a;border:1px solid #43525d;padding:5px}
QLabel{background:transparent;border:0}
QLabel#brand{font-size:20px;font-weight:700;letter-spacing:1px;color:#ecf5f1}
QLabel#eyebrow{color:#68ccb9;font-size:11px;font-weight:700}
QLabel#heading{font-size:30px;font-weight:700;color:#f0f7f5}
QLabel#subheading{font-size:17px;font-weight:600;color:#e8f2ee}
QLabel#muted{color:#93a5b5}
QFrame#panel,QScrollArea,QGroupBox{background:#1e2831;border:1px solid #34434f;border-radius:7px}
QFrame#rail{background:#1b252e;border-right:1px solid #34434f}
QFrame#header{background:#202b35;border-bottom:1px solid #34434f}
QPushButton{background:#283641;border:1px solid #3a4d59;border-radius:6px;padding:7px 12px;color:#e0e8ec;font-weight:500}
QPushButton:hover{background:#354a53;border-color:#62bbaa}
QPushButton:pressed,QPushButton:checked{background:#285b57;border-color:#64bbaa}
QPushButton#primary{background:#64c7b4;color:#122820;border:1px solid #64c7b4;font-weight:700}
QPushButton#primary:hover{background:#86e0cc}
QPushButton:disabled{color:#71808c;background:#202b34;border-color:#283641}
QListWidget{background:#1d2730;border:1px solid #34434f;border-radius:6px;padding:3px;outline:0}
QListWidget::item{padding:8px 5px;border-radius:4px}
QListWidget::item:selected{background:#294d50;color:#ecfcf8;border-left:3px solid #69c9b6}
QListWidget::item:hover{background:#2c3b45}
QLineEdit,QPlainTextEdit,QDoubleSpinBox,QSpinBox,QComboBox{background:#151e26;color:#e0eaed;border:1px solid #3a4a57;border-radius:5px;padding:5px;selection-background-color:#397b71}
QPlainTextEdit{font-family:'Consolas','DejaVu Sans Mono',monospace}
QGroupBox{margin-top:12px;padding-top:12px;font-weight:600}
QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 4px;color:#99b7bc}
QStatusBar{background:#202b35;color:#9eb1bd}
QSlider::groove:horizontal{height:5px;background:#3a4b55;border-radius:2px}
QSlider::handle:horizontal{background:#68cbb7;width:13px;margin:-5px 0;border-radius:6px}
QCheckBox{spacing:7px}
QDockWidget::title{background:#25333d;padding:7px;color:#c8dedc}
QToolBar{background:#202b35;spacing:4px;border:0;padding:4px}
"""

def label(text,role=None):
    w=QLabel(text)
    if role:w.setObjectName(role)
    return w

def button(text,fn=None,primary=False,tip=None):
    b=QPushButton(text)
    if primary:b.setObjectName("primary")
    if fn:b.clicked.connect(fn)
    if tip:b.setToolTip(tip)
    return b

def panel():
    f=QFrame(); f.setObjectName("panel"); l=QVBoxLayout(f); l.setContentsMargins(14,12,14,12); l.setSpacing(9)
    return f,l

class PluginJob(QObject):
    done=Signal(object)
    error=Signal(str)
    def __init__(self,manager,addon,command,params):
        super().__init__(); self.manager=manager; self.addon=addon; self.command=command; self.params=params
    def run(self):
        try:self.done.emit(self.manager.execute(self.addon,self.command,self.params))
        except Exception as e:self.error.emit(str(e))

class Studio(QMainWindow):
    def __init__(self,addon_root=None):
        super().__init__()
        self.setWindowTitle("Natura3D Studio")
        self.resize(1280,800); self.setMinimumSize(900,630); self.setAcceptDrops(True)
        self.settings=QSettings("Natura3D","Studio")
        root=Path(addon_root or QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))/"addons"
        self.manager=AddonManager(root)
        self.scene=Scene(); self.history=History(); self.path=None; self.dirty=False; self.selected=None
        self.scene.add("Cube"); self.selected=self.scene.objects[0].id
        self.timer=QTimer(self); self.timer.setInterval(42);self.timer.timeout.connect(self.tick)
        self.thread=None
        self.build()
        self.refresh()
        self.change_page("Home")
        self.statusBar().showMessage("Ready — offline workspace")

    def build(self):
        self.make_menus()
        central=QWidget(); self.setCentralWidget(central)
        outer=QVBoxLayout(central); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        header=QFrame(); header.setObjectName("header"); top=QHBoxLayout(header)
        top.setContentsMargins(18,9,18,9); top.setSpacing(12)
        top.addWidget(label("◈  NATURA3D","brand")); top.addWidget(label("STUDIO  /  0.1","eyebrow"))
        top.addStretch()
        self.project_label=label("Untitled scene","muted");top.addWidget(self.project_label)
        top.addWidget(button("Search commands  Ctrl+K",self.search_commands))
        top.addWidget(button("Save project",self.save,True))
        outer.addWidget(header)
        body=QHBoxLayout();body.setContentsMargins(0,0,0,0);body.setSpacing(0);outer.addLayout(body,1)
        rail=QFrame();rail.setObjectName("rail");rail.setFixedWidth(192)
        r=QVBoxLayout(rail);r.setContentsMargins(10,15,10,10);r.addWidget(label("WORKSPACES","eyebrow"))
        self.nav=QListWidget();self.nav.setStyleSheet("QListWidget{border:0;background:#1b252e}")
        self.nav.currentTextChanged.connect(self.on_nav);r.addWidget(self.nav,1)
        r.addWidget(label("LOCAL PROJECT  •  OFFLINE","muted"));body.addWidget(rail)
        self.pages=QStackedWidget();body.addWidget(self.pages,1)
        self.page_map={}
        self.home=self.make_home();self.add_page("Home",self.home)
        self.editor=self.make_editor();self.add_page("Modeling",self.editor)
        self.asset_page=self.make_assets();self.add_page("Asset Library",self.asset_page)
        self.extension_page=self.make_extensions();self.add_page("Add-on Manager",self.extension_page)
        self.dev=self.make_developer();self.add_page("Developer Studio",self.dev)
        self.prefs=self.make_settings();self.add_page("Settings",self.prefs)
        self.plugin_page=QWidget();self.plugin_layout=QVBoxLayout(self.plugin_page)
        self.add_page("_plugin",self.plugin_page)
        self.rebuild_nav()

    def make_menus(self):
        for title,items in [
            ("File",[("New project","Ctrl+N",self.new),("Open project","Ctrl+O",self.open),("Save","Ctrl+S",self.save),("Save as","Ctrl+Shift+S",lambda:self.save(True)),("Import OBJ",None,self.import_obj),("Export OBJ",None,self.export_obj),("Export viewport PNG",None,self.export_png)]),
            ("Edit",[("Undo","Ctrl+Z",self.undo),("Redo","Ctrl+Shift+Z",self.redo),("Duplicate object","Ctrl+D",self.duplicate),("Delete object","Delete",self.delete),("Subdivide mesh",None,self.subdivide),("Search commands","Ctrl+K",self.search_commands)]),
            ("View",[("Reset camera","Home",lambda:self.viewport.reset_camera()),("Frame selection","F",self.frame_selected)]),
        ]:
            menu=self.menuBar().addMenu(title)
            for name,key,callback in items:
                action=QAction(name,self)
                if key:action.setShortcut(QKeySequence(key))
                action.triggered.connect(lambda checked=False,cb=callback:cb());menu.addAction(action)
        help_menu=self.menuBar().addMenu("Help")
        help_menu.addAction("Quick start",self.help)

    def add_page(self,name,widget):
        self.page_map[name]=self.pages.addWidget(widget)

    def rebuild_nav(self):
        current=self.nav.currentItem().text() if self.nav.currentItem() else "Home"
        self.nav.blockSignals(True);self.nav.clear()
        for n in ["Home","Modeling","Animation","Materials","Asset Library","Add-on Manager","Developer Studio","Settings"]:
            self.nav.addItem(n)
        for addon in self.manager.discover():
            if addon.id in self.manager.enabled:
                item=QListWidgetItem("↳ "+addon.workspace)
                item.setData(Qt.ItemDataRole.UserRole,addon.id)
                self.nav.addItem(item)
        matches=self.nav.findItems(current,Qt.MatchFlag.MatchExactly)
        self.nav.setCurrentItem(matches[0] if matches else self.nav.item(0))
        self.nav.blockSignals(False)

    def change_page(self,name):
        matches=self.nav.findItems(name,Qt.MatchFlag.MatchExactly)
        if matches:self.nav.setCurrentItem(matches[0]);self.on_nav(name)

    def on_nav(self,name):
        if not name:return
        if name.startswith("↳ "):
            item=self.nav.currentItem()
            self.show_plugin(item.data(Qt.ItemDataRole.UserRole));return
        if name in ("Modeling","Animation","Materials"):
            self.pages.setCurrentWidget(self.editor)
            self.workspace_title.setText(name+" workspace")
            self.timeline.setVisible(name=="Animation")
            self.viewport.update()
        elif name in self.page_map:
            self.pages.setCurrentIndex(self.page_map[name])
            if name=="Add-on Manager":self.refresh_addons()
            if name=="Home":self.update_recent()

    def make_home(self):
        w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(32,28,32,24);l.setSpacing(16)
        l.addWidget(label("YOUR CREATIVE WORKSPACE","eyebrow"))
        l.addWidget(label("Projects","heading"))
        description=label("Start with an empty scene or build from a simple template.\nAdd specialized tools only when you need them.","muted");l.addWidget(description)
        action=QHBoxLayout()
        action.addWidget(button("＋ New project",self.new,True));action.addWidget(button("Open project",self.open));action.addWidget(button("Continue editing",lambda:self.change_page("Modeling")));action.addStretch();l.addLayout(action)
        l.addWidget(label("Start a project","subheading"))
        grid=QGridLayout()
        for i,(name,desc,kind) in enumerate([
            ("Geometry","A clean scene with a starter mesh.","Cube"),
            ("Product study","Smooth geometry for a material study.","Sphere"),
            ("Environment","A ground plane ready for terrain extensions.","Plane"),
        ]):
            f,fl=panel();fl.addWidget(label(["◇","◉","▱"][i],"heading"));fl.addWidget(label(name,"subheading"));d=label(desc,"muted");d.setWordWrap(True);fl.addWidget(d)
            fl.addWidget(button("Start "+name.lower(),lambda checked=False,k=kind:self.template(k)));grid.addWidget(f,0,i)
        l.addLayout(grid)
        l.addWidget(label("Recent projects","subheading"))
        self.recent=QListWidget();self.recent.setMaximumHeight(144);self.recent.itemDoubleClicked.connect(lambda item:self.open_path(item.data(Qt.ItemDataRole.UserRole)) if item.data(Qt.ItemDataRole.UserRole) else None);l.addWidget(self.recent)
        q=button("Learn the essentials  →",self.help);l.addWidget(q);l.addStretch()
        return w

    def make_editor(self):
        w=QWidget();layout=QVBoxLayout(w);layout.setContentsMargins(10,10,10,10);layout.setSpacing(8)
        header=QHBoxLayout();self.workspace_title=label("Modeling workspace","subheading");header.addWidget(self.workspace_title);header.addStretch()
        for kind in PRIMITIVES:header.addWidget(button("＋ "+kind,lambda checked=False,k=kind:self.add(k)))
        header.addWidget(button("Import",self.import_obj));layout.addLayout(header)
        split=QSplitter(Qt.Orientation.Horizontal);layout.addWidget(split,1)
        viewport_box=QWidget();v=QVBoxLayout(viewport_box);v.setContentsMargins(0,0,0,0);v.setSpacing(6)
        bar=QHBoxLayout();bar.addWidget(label("PERSPECTIVE","eyebrow"));bar.addStretch();self.wire=QCheckBox("Wire");self.wire.toggled.connect(lambda value:self.toggle_view("wireframe",value));bar.addWidget(self.wire)
        self.grid=QCheckBox("Grid");self.grid.setChecked(True);self.grid.toggled.connect(lambda value:self.toggle_view("show_grid",value));bar.addWidget(self.grid)
        bar.addWidget(button("Frame",self.frame_selected));bar.addWidget(button("Reset view",lambda:self.viewport.reset_camera()));v.addLayout(bar)
        self.viewport=Viewport(self.scene);self.viewport.selected.connect(self.select);self.viewport.failed.connect(lambda error:self.statusBar().showMessage("Graphics error: "+error));v.addWidget(self.viewport,1)
        nav=label("Middle/right drag orbit  •  Shift + drag pan  •  Scroll zoom  •  Click select","muted");v.addWidget(nav)
        split.addWidget(viewport_box)
        inspector=QWidget();ins=QVBoxLayout(inspector);ins.setContentsMargins(8,0,0,0);ins.setSpacing(8)
        ins.addWidget(label("Scene explorer","subheading"));self.list=QListWidget();self.list.itemSelectionChanged.connect(self.from_list);self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu);self.list.customContextMenuRequested.connect(self.scene_context);ins.addWidget(self.list,1)
        row=QHBoxLayout();row.addWidget(button("Duplicate",self.duplicate));row.addWidget(button("Delete",self.delete));ins.addLayout(row)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setMinimumHeight(240)
        props=QWidget();p=QVBoxLayout(props);p.setContentsMargins(9,9,9,9);p.setSpacing(6);scroll.setWidget(props)
        p.addWidget(label("Object inspector","subheading"));p.addWidget(button("Subdivide mesh",self.subdivide))
        self.name_edit=QLineEdit();self.name_edit.editingFinished.connect(self.rename);p.addWidget(self.name_edit)
        self.controls={}
        for attr,title in [("location","Position"),("rotation","Rotation (°)"),("scale","Scale")]:
            p.addWidget(label(title,"muted"));line=QHBoxLayout()
            for axis in range(3):
                spin=QDoubleSpinBox();spin.setRange(-10000,10000);spin.setDecimals(3);spin.setSingleStep(.1 if attr!="rotation" else 5);spin.setKeyboardTracking(False);spin.setPrefix("XYZ"[axis]+"  ")
                spin.editingFinished.connect(lambda a=attr,i=axis,s=spin:self.transform(a,i,s.value()))
                self.controls[(attr,axis)]=spin;line.addWidget(spin)
            p.addLayout(line)
        self.color_button=button("Material color",self.choose_color);p.addWidget(self.color_button)
        self.visible_check=QCheckBox("Visible");self.visible_check.toggled.connect(self.visibility);p.addWidget(self.visible_check);p.addStretch()
        ins.addWidget(scroll,2);split.addWidget(inspector);split.setSizes([850,315])
        self.timeline=QFrame();self.timeline.setObjectName("panel");t=QHBoxLayout(self.timeline)
        self.play=button("▶ Play",self.play_pause);t.addWidget(self.play);t.addWidget(button("＋ Keyframe",self.keyframe))
        self.slider=QSlider(Qt.Orientation.Horizontal);self.slider.setRange(1,self.scene.frame_end);self.slider.valueChanged.connect(self.set_frame);t.addWidget(self.slider,1)
        self.frame_num=QSpinBox();self.frame_num.setRange(1,self.scene.frame_end);self.frame_num.valueChanged.connect(self.set_frame);t.addWidget(self.frame_num)
        self.keys_label=label("No keyframes","muted");t.addWidget(self.keys_label);layout.addWidget(self.timeline)
        return w

    def make_assets(self):
        w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(28,28,28,28);l.addWidget(label("Asset library","heading"));l.addWidget(label("Built-in primitives and imported meshes","muted"))
        grid=QGridLayout()
        for i,kind in enumerate(PRIMITIVES):
            f,fl=panel();fl.addWidget(label(["◇","◉","▱","◈"][i],"heading"));fl.addWidget(label(kind,"subheading"));fl.addWidget(button("Add to scene",lambda checked=False,k=kind:(self.add(k),self.change_page("Modeling"))));grid.addWidget(f,i//2,i%2)
        l.addLayout(grid);l.addWidget(button("Import OBJ mesh",self.import_obj));l.addStretch();return w

    def make_extensions(self):
        w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(28,24,28,24);l.addWidget(label("Add-on manager","heading"));d=label("Extend the studio with independent packages. Installed add-ons stay disabled until you trust and enable them.","muted");d.setWordWrap(True);l.addWidget(d)
        row=QHBoxLayout();row.addWidget(button("Install ZIP",self.install,True));row.addWidget(button("Update from ZIP",lambda:self.install(True)));row.addWidget(button("Enable / disable",self.toggle_addon));row.addWidget(button("Uninstall",self.uninstall));row.addStretch();l.addLayout(row)
        self.addon_list=QListWidget();self.addon_list.itemDoubleClicked.connect(lambda _:self.toggle_addon());l.addWidget(self.addon_list,1)
        self.addon_description=label("No package selected.","muted");self.addon_description.setWordWrap(True);l.addWidget(self.addon_description)
        self.addon_list.currentItemChanged.connect(self.addon_details)
        return w

    def make_developer(self):
        w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(24,24,24,24)
        l.addWidget(label("Developer studio","heading"));l.addWidget(label("Local Python console — trusted scripts only. Context: scene, studio, MeshObject.","muted"))
        self.code=QPlainTextEdit("obj = scene.add('Sphere')\nobj.location = [3, 0, 1]\nprint('Created', obj.name)");l.addWidget(self.code,2)
        l.addWidget(button("Run Python",self.run_script,True))
        self.output=QPlainTextEdit();self.output.setReadOnly(True);self.output.setPlaceholderText("Script output");l.addWidget(self.output,1)
        return w

    def make_settings(self):
        w=QWidget();l=QVBoxLayout(w);l.setContentsMargins(28,28,28,28)
        l.addWidget(label("Settings","heading"));l.addWidget(label("Viewport and playback","subheading"))
        fps=QSpinBox();fps.setRange(1,120);fps.setValue(24);fps.valueChanged.connect(lambda x:self.timer.setInterval(round(1000/x)))
        end=QSpinBox();end.setRange(1,100000);end.setValue(self.scene.frame_end);end.valueChanged.connect(self.set_end)
        form=QFormLayout();form.addRow("Playback FPS",fps);form.addRow("Timeline end",end);l.addLayout(form)
        l.addWidget(label("Extension directory","subheading"));p=label(str(self.manager.root),"muted");p.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse);l.addWidget(p);l.addStretch();return w

    def checkpoint(self):
        self.history.checkpoint(self.scene);self.dirty=True
    def refresh(self):
        self.viewport.scene=self.scene;self.viewport.selection=self.selected
        self.project_label.setText(self.scene.name+("  •" if self.dirty else ""))
        self.list.blockSignals(True);self.list.clear()
        for obj in self.scene.objects:
            item=QListWidgetItem(("◇  " if obj.visible else "○  ")+obj.name);item.setData(Qt.ItemDataRole.UserRole,obj.id);self.list.addItem(item)
            if obj.id==self.selected:self.list.setCurrentItem(item)
        self.list.blockSignals(False);self.update_inspector();self.sync_timeline();self.viewport.update()

    def update_inspector(self):
        obj=self.scene.get(self.selected)
        self.name_edit.setEnabled(bool(obj));self.name_edit.setText(obj.name if obj else "")
        for (attr,i),spin in self.controls.items():
            spin.blockSignals(True);spin.setEnabled(bool(obj))
            if obj:spin.setValue(getattr(obj,attr)[i])
            spin.blockSignals(False)
        self.color_button.setEnabled(bool(obj));self.visible_check.blockSignals(True);self.visible_check.setChecked(bool(obj and obj.visible));self.visible_check.setEnabled(bool(obj));self.visible_check.blockSignals(False)
        if obj:
            rgb=QColor.fromRgbF(*obj.color);self.color_button.setText("Material  "+rgb.name().upper())
            self.color_button.setStyleSheet("border-left:6px solid "+rgb.name()+";")
        else:self.color_button.setText("Material color");self.color_button.setStyleSheet("")
    def select(self,identifier):
        self.selected=identifier;self.refresh()
    def from_list(self):
        items=self.list.selectedItems()
        self.selected=items[0].data(Qt.ItemDataRole.UserRole) if items else None
        self.viewport.selection=self.selected;self.update_inspector();self.sync_timeline();self.viewport.update()
    def scene_context(self,pos):
        menu=QMenu(self);menu.addAction("Duplicate",self.duplicate);menu.addAction("Delete",self.delete);menu.addAction("Frame",self.frame_selected);menu.exec(self.list.mapToGlobal(pos))
    def add(self,kind):
        self.checkpoint();obj=self.scene.add(kind);self.selected=obj.id;self.refresh();self.change_page("Modeling")
    def duplicate(self):
        obj=self.scene.get(self.selected)
        if obj:
            import uuid
            self.checkpoint();copy=deepcopy(obj);copy.id=uuid.uuid4().hex;copy.name+=" copy";copy.location[0]+=1;self.scene.objects.append(copy);self.selected=copy.id;self.refresh()
    def subdivide(self):
        obj=self.scene.get(self.selected)
        if not obj:return
        if len(obj.faces)>100000:self.alert("Mesh is too large for starter subdivision.");return
        from .geometry import subdivide
        self.checkpoint();obj.vertices,obj.faces=subdivide(obj.vertices,obj.faces);self.refresh()
    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls() and any(Path(u.toLocalFile()).suffix.lower() in (".obj",".n3d",".zip") for u in event.mimeData().urls() if u.isLocalFile()):
            event.acceptProposedAction()
    def dropEvent(self,event):
        for url in event.mimeData().urls():
            if not url.isLocalFile():continue
            path=Path(url.toLocalFile())
            if path.suffix.lower()==".n3d":self.open_path(path)
            elif path.suffix.lower()==".obj":
                try:
                    obj=read_obj(path);self.checkpoint();self.scene.objects.append(obj);self.selected=obj.id;self.refresh();self.change_page("Modeling")
                except Exception as exc:self.alert(exc)
            elif path.suffix.lower()==".zip":
                if QMessageBox.question(self,"Install extension",f"Install {path.name} (disabled until trusted)?")==QMessageBox.StandardButton.Yes:
                    try:self.manager.install(path);self.rebuild_nav();self.change_page("Add-on Manager")
                    except Exception as exc:self.alert(exc)
        event.acceptProposedAction()
    def delete(self):
        obj=self.scene.get(self.selected)
        if obj:self.checkpoint();self.scene.objects.remove(obj);self.selected=None;self.refresh()
    def rename(self):
        obj=self.scene.get(self.selected);name=self.name_edit.text().strip()[:100]
        if obj and name and name!=obj.name:self.checkpoint();obj.name=name;self.refresh()
    def transform(self,attr,i,value):
        obj=self.scene.get(self.selected)
        if obj and getattr(obj,attr)[i]!=value:
            self.checkpoint();getattr(obj,attr)[i]=value;self.refresh()
    def choose_color(self):
        obj=self.scene.get(self.selected)
        if not obj:return
        c=QColorDialog.getColor(QColor.fromRgbF(*obj.color),self,"Object material color")
        if c.isValid():self.checkpoint();obj.color=[c.redF(),c.greenF(),c.blueF()];self.refresh()
    def visibility(self,value):
        obj=self.scene.get(self.selected)
        if obj and obj.visible!=value:self.checkpoint();obj.visible=value;self.refresh()
    def toggle_view(self,attr,value):
        setattr(self.viewport,attr,value);self.viewport.update()
    def frame_selected(self):
        obj=self.scene.get(self.selected)
        if obj:self.viewport.frame_object(obj)
    def undo(self):
        self.scene=self.history.undo(self.scene)
        if not self.scene.get(self.selected):self.selected=None
        self.dirty=True;self.refresh()
    def redo(self):
        self.scene=self.history.redo(self.scene)
        if not self.scene.get(self.selected):self.selected=None
        self.dirty=True;self.refresh()
    def sync_timeline(self):
        for widget in (self.slider,self.frame_num):
            widget.blockSignals(True);widget.setMaximum(self.scene.frame_end);widget.setValue(self.scene.frame);widget.blockSignals(False)
        obj=self.scene.get(self.selected);keys=sorted(map(int,obj.keyframes)) if obj else []
        self.keys_label.setText("Keys: "+", ".join(map(str,keys[:8])) if keys else "No keyframes")
    def set_frame(self,frame):
        self.scene.frame=frame;self.sync_timeline();self.viewport.update()
    def set_end(self,end):
        self.checkpoint();self.scene.frame_end=end;self.set_frame(min(end,self.scene.frame));self.refresh()
    def tick(self):self.set_frame(1 if self.scene.frame>=self.scene.frame_end else self.scene.frame+1)
    def play_pause(self):
        if self.timer.isActive():self.timer.stop();self.play.setText("▶ Play")
        else:self.timer.start();self.play.setText("Ⅱ Pause")
    def keyframe(self):
        obj=self.scene.get(self.selected)
        if obj:
            self.checkpoint();obj.keyframes[str(self.scene.frame)]={a:list(getattr(obj,a)) for a in ("location","rotation","scale")};self.refresh()
    def confirm_discard(self):
        if not self.dirty:return True
        choice=QMessageBox.question(self,"Unsaved changes","Save changes to this project?",QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel)
        if choice==QMessageBox.StandardButton.Save:return self.save()
        return choice==QMessageBox.StandardButton.Discard
    def template(self,kind):
        if not self.confirm_discard():return
        self.scene=Scene();self.history=History();self.path=None;self.dirty=False
        if kind:self.selected=self.scene.add(kind).id
        else:self.selected=None
        self.viewport.reset_camera();self.refresh();self.change_page("Modeling")
    def new(self):self.template(None)
    def open(self):
        p,_=QFileDialog.getOpenFileName(self,"Open Natura3D project","","Natura3D (*.n3d)")
        if p:self.open_path(p)
    def open_path(self,path):
        if not path or not self.confirm_discard():return
        try:
            self.scene=Scene.load(path);self.path=Path(path);self.history=History();self.selected=None;self.dirty=False;self.record_recent(path);self.refresh();self.change_page("Modeling")
        except Exception as exc:self.alert(exc)
    def save(self,as_new=False):
        path=self.path
        if not path or as_new:
            p,_=QFileDialog.getSaveFileName(self,"Save project",str(path or "Untitled.n3d"),"Natura3D (*.n3d)")
            if not p:return False
            path=Path(p)
            if path.suffix.lower()!=".n3d":path=path.with_suffix(".n3d")
        old=self.scene.name
        try:
            self.scene.name=path.stem;self.scene.save(path);self.path=path;self.dirty=False;self.record_recent(path);self.refresh();self.statusBar().showMessage("Saved "+str(path),5000);return True
        except Exception as exc:self.scene.name=old;self.alert(exc);return False
    def record_recent(self,path):
        p=str(path);recent=[s for s in self.settings.value("recent",[],list) if s!=p];self.settings.setValue("recent",[p]+recent[:7])
    def update_recent(self):
        self.recent.clear()
        for p in self.settings.value("recent",[],list):
            item=QListWidgetItem(Path(p).name+"   ·   "+str(Path(p).parent));item.setData(Qt.ItemDataRole.UserRole,p);self.recent.addItem(item)
        if not self.recent.count():self.recent.addItem("No recent projects. Create or open one to begin.")
    def import_obj(self):
        p,_=QFileDialog.getOpenFileName(self,"Import mesh","","Wavefront OBJ (*.obj)")
        if p:
            try:
                obj=read_obj(p);self.checkpoint();self.scene.objects.append(obj);self.selected=obj.id;self.refresh();self.change_page("Modeling");self.frame_selected()
            except Exception as exc:self.alert(exc)
    def export_obj(self):
        p,_=QFileDialog.getSaveFileName(self,"Export scene","scene.obj","Wavefront OBJ (*.obj)")
        if p:
            try:write_obj(self.scene,p);self.statusBar().showMessage("Exported OBJ",4000)
            except Exception as exc:self.alert(exc)
    def export_png(self):
        self.change_page("Modeling")
        if not self.viewport.isValid():self.alert("OpenGL viewport is unavailable.");return
        p,_=QFileDialog.getSaveFileName(self,"Export viewport","scene.png","PNG (*.png)")
        if p and not self.viewport.grabFramebuffer().save(p):self.alert("Could not save preview")
    def refresh_addons(self):
        current=self.addon_list.currentItem();identifier=current.data(Qt.ItemDataRole.UserRole) if current else None
        self.addon_list.clear()
        for addon in self.manager.discover():
            state="ENABLED" if addon.id in self.manager.enabled else "DISABLED"
            item=QListWidgetItem(f"{addon.name}  ·  v{addon.version}     [{state}]");item.setData(Qt.ItemDataRole.UserRole,addon.id);self.addon_list.addItem(item)
            if addon.id==identifier:self.addon_list.setCurrentItem(item)
    def addon_selected(self):
        item=self.addon_list.currentItem()
        return next((a for a in self.manager.discover() if item and a.id==item.data(Qt.ItemDataRole.UserRole)),None)
    def addon_details(self,*args):
        addon=self.addon_selected()
        self.addon_description.setText(addon.description+"\nDeclared permissions: "+(", ".join(addon.permissions) or "none")+"\nTrusted Python code runs with your OS user rights." if addon else "Choose an installed extension.")
    def install(self,replace=False):
        p,_=QFileDialog.getOpenFileName(self,"Install add-on package","","ZIP archive (*.zip)")
        if p:
            try:
                addon=self.manager.install(p,replace);self.refresh_addons();self.rebuild_nav();self.statusBar().showMessage("Installed disabled: "+addon.name,6000)
            except Exception as exc:self.alert(exc)
    def toggle_addon(self):
        addon=self.addon_selected()
        if not addon:return
        try:
            if addon.id in self.manager.enabled:self.manager.disable(addon.id)
            else:
                answer=QMessageBox.question(self,"Trust extension?",f"Enable {addon.name}?\nPython code can access files, network and OS resources as your user. Only enable code you trust. Declared permissions: {', '.join(addon.permissions) or 'none'}.")
                if answer!=QMessageBox.StandardButton.Yes:return
                self.manager.enable(addon.id)
            self.rebuild_nav();self.refresh_addons()
        except Exception as exc:self.alert(exc)
    def uninstall(self):
        addon=self.addon_selected()
        if addon and QMessageBox.question(self,"Remove extension",f"Uninstall {addon.name}?")==QMessageBox.StandardButton.Yes:
            try:self.manager.uninstall(addon.id);self.rebuild_nav();self.refresh_addons()
            except Exception as exc:self.alert(exc)
    def show_plugin(self,identifier):
        addon=next((a for a in self.manager.discover() if a.id==identifier and a.id in self.manager.enabled),None)
        if not addon:return
        while self.plugin_layout.count():
            item=self.plugin_layout.takeAt(0)
            if item.widget():item.widget().deleteLater()
        self.plugin_layout.setContentsMargins(28,24,28,24);self.plugin_layout.addWidget(label(addon.workspace,"heading"));self.plugin_layout.addWidget(label(addon.description,"muted"))
        for command in addon.commands:
            f,l=panel();l.addWidget(label(command["label"],"subheading"));d=label(command.get("description",""),"muted");d.setWordWrap(True);l.addWidget(d)
            l.addWidget(button("Run tool",lambda checked=False,a=addon,c=command:self.plugin_params(a,c),True));self.plugin_layout.addWidget(f)
        self.plugin_layout.addStretch();self.pages.setCurrentWidget(self.plugin_page)
    def plugin_params(self,addon,command):
        if self.thread:return
        dialog=QDialog(self);dialog.setWindowTitle(command["label"]);layout=QVBoxLayout(dialog);form=QFormLayout();layout.addLayout(form);fields={}
        for p in command.get("parameters",[]):
            kind=p["type"]
            if kind in ("integer","number"):
                widget=QSpinBox() if kind=="integer" else QDoubleSpinBox();widget.setRange(p.get("min",0),p.get("max",1000));widget.setValue(p.get("default",1));getter=widget.value
            elif kind in ("image","video","output_video"):
                widget=QPushButton("Choose file…");holder={"value":""}
                def choose(w=widget,h=holder,k=kind):
                    if k=="output_video": path,_=QFileDialog.getSaveFileName(dialog,"Export video","clip.mp4","MP4 video (*.mp4)")
                    elif k=="video": path,_=QFileDialog.getOpenFileName(dialog,"Source video","","Video (*.mp4 *.mov *.mkv *.webm *.avi)")
                    else: path,_=QFileDialog.getOpenFileName(dialog,"Image reference","","Images (*.png *.jpg *.jpeg)")
                    if path:w.setText(Path(path).name);h["value"]=path
                widget.clicked.connect(choose);getter=lambda h=holder:h["value"]
            else:widget=QLineEdit(str(p.get("default","")));getter=widget.text
            fields[p["id"]]=getter
            form.addRow(p.get("label",p["id"]),widget)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        params={k:get() for k,get in fields.items()}
        # Image tools receive downsampled pixel data, not a reference path.
        for p in command.get("parameters",[]):
            if p["type"]=="image":
                image=QImage(params[p["id"]])
                if image.isNull():self.alert("Select a valid image.");return
                image=image.scaled(64,64,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                params[p["id"]]=[[QColor(image.pixel(x,y)).lightnessF() for x in range(image.width())] for y in range(image.height())]
        self.thread=QThread();self.job=PluginJob(self.manager,addon.id,command["id"],params);self.job.moveToThread(self.thread)
        self.thread.started.connect(self.job.run);self.job.done.connect(self.plugin_complete);self.job.error.connect(self.plugin_error)
        self.job.done.connect(self.thread.quit);self.job.error.connect(self.thread.quit);self.thread.finished.connect(self.job.deleteLater);self.thread.finished.connect(self.job_finished)
        self.statusBar().showMessage("Running "+addon.name+"…");self.thread.start()
    def plugin_complete(self,result):
        objects=result["objects"]
        if objects:self.checkpoint();self.scene.objects.extend(objects);self.selected=objects[-1].id;self.refresh();self.change_page("Modeling");self.frame_selected()
        self.statusBar().showMessage(result.get("message") or f"Extension added {len(objects)} mesh object(s)",10000)
        if result.get("message") and not objects: QMessageBox.information(self,"Extension complete",result["message"])
    def plugin_error(self,message):self.alert(message);self.statusBar().showMessage("Extension failed",5000)
    def job_finished(self):
        self.thread.deleteLater();self.thread=None;self.job=None
    def run_script(self):
        self.checkpoint();out=io.StringIO()
        try:
            with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
                exec(compile(self.code.toPlainText(),"<studio-console>","exec"),{"scene":self.scene,"studio":self,"MeshObject":MeshObject})
        except Exception:traceback.print_exc(file=out)
        self.output.setPlainText(out.getvalue() or "Script completed.");self.refresh()
    def search_commands(self):
        commands={"New project":self.new,"Open project":self.open,"Save project":self.save,"Import OBJ":self.import_obj,"Export OBJ":self.export_obj,"Undo":self.undo,"Redo":self.redo,"Quick start":self.help}
        commands.update({"Add "+k:lambda k=k:self.add(k) for k in PRIMITIVES})
        dialog=QDialog(self);dialog.setWindowTitle("Search commands");dialog.resize(430,350)
        layout=QVBoxLayout(dialog);query=QLineEdit();query.setPlaceholderText("Type a command…");results=QListWidget();layout.addWidget(query);layout.addWidget(results)
        def filter_commands(text):
            results.clear();results.addItems([name for name in commands if text.casefold() in name.casefold()])
            if results.count():results.setCurrentRow(0)
        query.textChanged.connect(filter_commands);query.returnPressed.connect(dialog.accept);results.itemDoubleClicked.connect(lambda _:dialog.accept());filter_commands("")
        if dialog.exec()==QDialog.DialogCode.Accepted and results.currentItem():commands[results.currentItem().text()]()
    def help(self):
        QMessageBox.information(self,"Quick start","1. Open Modeling and add a mesh.\n2. Click a mesh or choose it in Scene explorer.\n3. Change its position, rotation, scale or color in the inspector.\n4. Middle/right drag orbits the camera; scroll to zoom.\n5. In Animation, set transforms and add keyframes on different frames.\n6. Save as .n3d or export OBJ.\n7. Install and trust optional ZIP extensions in Add-on Manager.")
    def alert(self,error):QMessageBox.warning(self,"Natura3D Studio",str(error))
    def closeEvent(self,event):
        if self.thread:self.alert("Wait for the running extension to finish.");event.ignore();return
        event.accept() if self.confirm_discard() else event.ignore()

def main():
    app=QApplication(sys.argv)
    app.setApplicationName("Natura3D Studio");app.setOrganizationName("Natura3D")
    app.setStyle("Fusion");app.setStyleSheet(STYLE)
    w=Studio();w.show()
    return app.exec()
