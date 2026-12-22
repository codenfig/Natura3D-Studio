"""Validated ZIP discovery, install and explicit invocation for trusted plugins.

Subprocesses improve crash isolation, not security isolation. Python code runs
with the user's permissions. Never install or run an untrusted extension.
"""
import json, re, shutil, subprocess, sys, tempfile, zipfile, stat
from pathlib import Path, PurePosixPath
from dataclasses import dataclass
from . import API_VERSION
from .scene import MeshObject

ID_PATTERN=re.compile(r"^[a-z][a-z0-9_]{1,63}$")
MAX_ARCHIVE=32*1024*1024
MAX_FILES=250

@dataclass(frozen=True)
class Addon:
    id:str
    name:str
    version:str
    description:str
    workspace:str
    commands:list
    permissions:list
    path:Path

def read_manifest(path):
    data=json.loads((path/"manifest.json").read_text(encoding="utf-8"))
    identifier=data["id"]
    if not isinstance(identifier,str) or not ID_PATTERN.fullmatch(identifier): raise ValueError("Invalid add-on ID")
    if data["api_version"]!=API_VERSION: raise ValueError("Incompatible API version")
    if not (path/"addon.py").is_file(): raise ValueError("Missing addon.py")
    commands=data.get("commands",[])
    if not commands or len(commands)>30: raise ValueError("Expected 1–30 commands")
    seen=set()
    for command in commands:
        cid=command["id"]
        if not ID_PATTERN.fullmatch(cid) or cid in seen: raise ValueError("Invalid or duplicate command ID")
        seen.add(cid)
        if not str(command.get("label","")).strip(): raise ValueError("Missing command label")
        for option in command.get("parameters",[]):
            if not ID_PATTERN.fullmatch(option["id"]): raise ValueError("Invalid parameter ID")
            if option["type"] not in ("integer","number","text","image","video","output_video"): raise ValueError("Unsupported parameter type")
    return Addon(identifier,str(data["name"]),str(data["version"]),str(data.get("description","")),str(data.get("workspace","Extensions")),commands,list(data.get("permissions",[])),path)

class AddonManager:
    def __init__(self,root):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True)
        self.config=self.root/"enabled.json"; self.enabled=set()
        if self.config.exists():
            try: self.enabled=set(json.loads(self.config.read_text(encoding="utf-8")))
            except (ValueError,OSError,TypeError): pass

    def persist(self):
        self.config.write_text(json.dumps(sorted(self.enabled)),encoding="utf-8")

    def discover(self):
        plugins=[]
        for path in sorted(self.root.iterdir()):
            if path.is_dir() and ID_PATTERN.fullmatch(path.name):
                try:
                    plugin=read_manifest(path)
                    if plugin.id==path.name: plugins.append(plugin)
                except (OSError,ValueError,TypeError,KeyError): continue
        return plugins

    def install(self,archive,replace=False):
        """No code executes during installation. ZIP paths and sizes validated."""
        with zipfile.ZipFile(archive) as package:
            infos=package.infolist()
            if len(infos)>MAX_FILES or sum(i.file_size for i in infos)>MAX_ARCHIVE: raise ValueError("Add-on archive exceeds size limits")
            paths=set()
            for info in infos:
                name=info.filename
                p=PurePosixPath(name)
                if not p.parts or p.is_absolute() or "\\" in name or ":" in name or ".." in p.parts or stat.S_ISLNK(info.external_attr>>16):
                    raise ValueError("Unsafe ZIP path")
                folded=str(p).casefold()
                if folded in paths: raise ValueError("Duplicate ZIP path")
                paths.add(folded)
            with tempfile.TemporaryDirectory(dir=self.root) as folder:
                staging=Path(folder)/"package"; staging.mkdir()
                for info in infos:
                    dest=staging.joinpath(*PurePosixPath(info.filename).parts)
                    if info.is_dir(): dest.mkdir(parents=True,exist_ok=True); continue
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    with package.open(info) as src,dest.open("wb") as dst: shutil.copyfileobj(src,dst)
                plugin=read_manifest(staging)
                target=self.root/plugin.id
                if target.exists():
                    if not replace: raise ValueError("Add-on already installed; choose update")
                    self.disable(plugin.id)
                    backup=Path(folder)/"backup"; target.rename(backup)
                    try: staging.rename(target)
                    except Exception: backup.rename(target); raise
                else: staging.rename(target)
        return read_manifest(target)

    def enable(self,identifier):
        if not any(p.id==identifier for p in self.discover()): raise ValueError("Add-on not found")
        self.enabled.add(identifier); self.persist()

    def disable(self,identifier):
        self.enabled.discard(identifier); self.persist()

    def uninstall(self,identifier):
        if not any(p.id==identifier for p in self.discover()): raise ValueError("Add-on not found")
        self.disable(identifier)
        shutil.rmtree(self.root/identifier)

    def execute(self,identifier,command,parameters):
        plugin=next((p for p in self.discover() if p.id==identifier),None)
        if plugin is None or identifier not in self.enabled: raise ValueError("Add-on is not enabled")
        if command not in {c["id"] for c in plugin.commands}: raise ValueError("Unknown command")
        worker=Path(__file__).with_name("addon_worker.py").resolve()
        result=subprocess.run([sys.executable,"-I",str(worker),str(plugin.path.resolve()),command],
             input=json.dumps(parameters),capture_output=True,text=True,timeout=45,cwd=plugin.path)
        if result.returncode!=0: raise RuntimeError(result.stderr[-3000:] or "Add-on failed")
        if len(result.stdout)>50*1024*1024: raise ValueError("Add-on result too large")
        payload=json.loads(result.stdout)
        if isinstance(payload,dict):
            message=str(payload.get("message",""))[:500]
            payload=payload.get("objects",[])
        else: message=""
        if not isinstance(payload,list) or len(payload)>250: raise ValueError("Expected at most 250 mesh objects")
        objects=[MeshObject.from_dict(o) for o in payload]
        import uuid
        for obj in objects: obj.id=uuid.uuid4().hex
        return {"objects":objects,"message":message}
