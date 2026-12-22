"""Versioned scene data, undo/redo, animation and OBJ interchange."""
from dataclasses import dataclass, field, asdict
from pathlib import Path
from copy import deepcopy
import json, math, uuid, os, tempfile
from .geometry import PRIMITIVES, transformed

def vector(value, length=3):
    if not isinstance(value,(list,tuple)) or len(value)!=length:
        raise ValueError("Invalid vector")
    values=[float(x) for x in value]
    if not all(math.isfinite(x) and abs(x)<1e8 for x in values):
        raise ValueError("Nonfinite or excessive numeric value")
    return values

@dataclass
class MeshObject:
    name: str
    vertices: list
    faces: list
    id: str = field(default_factory=lambda:uuid.uuid4().hex)
    location: list = field(default_factory=lambda:[0.,0.,0.])
    rotation: list = field(default_factory=lambda:[0.,0.,0.])
    scale: list = field(default_factory=lambda:[1.,1.,1.])
    color: list = field(default_factory=lambda:[0.33,0.65,0.73])
    keyframes: dict = field(default_factory=dict)
    visible: bool = True

    @classmethod
    def from_dict(cls,d):
        name=str(d.get("name","Mesh"))[:100]
        v=d["vertices"]; f=d["faces"]
        if len(v)>500000 or len(f)>1000000: raise ValueError("Mesh exceeds starter limits")
        vertices=[vector(x) for x in v]
        faces=[]
        for face in f:
            if len(face)!=3 or any(type(i) is not int or not 0<=i<len(v) for i in face):
                raise ValueError("Triangle contains invalid vertex indices")
            faces.append(list(face))
        o=cls(name,vertices,faces)
        if "id" in d:
            o.id=str(d["id"])
            if not o.id or len(o.id)>100: raise ValueError("Invalid object ID")
        for k in ("location","rotation","scale","color"):
            if k in d: setattr(o,k,vector(d[k]))
        o.color=[min(1,max(0,x)) for x in o.color]
        o.visible=bool(d.get("visible",True))
        for frame,values in d.get("keyframes",{}).items():
            frame=int(frame)
            if not 1<=frame<=100000: raise ValueError("Invalid keyframe")
            o.keyframes[str(frame)]={k:vector(values[k]) for k in ("location","rotation","scale")}
        return o

    def pose(self,frame=None):
        if frame is None or not self.keyframes:
            return self.location,self.rotation,self.scale
        keys=sorted(map(int,self.keyframes))
        a=max((k for k in keys if k<=frame),default=keys[0])
        b=min((k for k in keys if k>=frame),default=keys[-1])
        t=0 if a==b else (frame-a)/(b-a)
        return tuple([x+(y-x)*t for x,y in zip(self.keyframes[str(a)][attr],self.keyframes[str(b)][attr])] for attr in ("location","rotation","scale"))

    def world_vertices(self,frame=None):
        return transformed(self.vertices,*self.pose(frame))

class Scene:
    def __init__(self):
        self.name="Untitled scene"
        self.objects=[]
        self.frame=1
        self.frame_end=120

    def add(self,kind,name=None):
        vertices,faces=PRIMITIVES[kind]()
        obj=MeshObject(name or kind,vertices,faces)
        base=obj.name
        n=2
        while any(o.name==obj.name for o in self.objects):
            obj.name=f"{base} {n:02}"; n+=1
        self.objects.append(obj)
        return obj

    def get(self,identifier):
        return next((o for o in self.objects if o.id==identifier),None)

    def to_dict(self):
        return {"format":"natura3d","version":1,"name":self.name,"frame":self.frame,"frame_end":self.frame_end,"objects":[asdict(o) for o in self.objects]}

    @classmethod
    def from_dict(cls,data):
        if data.get("format")!="natura3d" or data.get("version")!=1: raise ValueError("Unsupported project format")
        scene=cls()
        scene.name=str(data.get("name","Untitled scene"))[:100]
        scene.frame_end=max(1,min(100000,int(data.get("frame_end",120))))
        scene.frame=max(1,min(scene.frame_end,int(data.get("frame",1))))
        scene.objects=[MeshObject.from_dict(o) for o in data["objects"]]
        if len({o.id for o in scene.objects})!=len(scene.objects): raise ValueError("Duplicate object ID")
        return scene

    def save(self,path):
        path=Path(path)
        path.parent.mkdir(parents=True,exist_ok=True)
        fd,temp=tempfile.mkstemp(dir=path.parent,prefix=".natura-",suffix=".tmp")
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump(self.to_dict(),f,indent=2,allow_nan=False)
            os.replace(temp,path)
        finally:
            if os.path.exists(temp): os.unlink(temp)

    @classmethod
    def load(cls,path):
        path=Path(path)
        if path.stat().st_size>100*1024*1024: raise ValueError("Project exceeds 100 MB starter limit")
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))

class History:
    def __init__(self,limit=25):
        self.past=[]; self.future=[]; self.limit=limit

    def checkpoint(self,scene):
        self.past.append(deepcopy(scene.to_dict()))
        self.past=self.past[-self.limit:]
        self.future.clear()

    def undo(self,scene):
        if not self.past: return scene
        self.future.append(scene.to_dict())
        return Scene.from_dict(self.past.pop())

    def redo(self,scene):
        if not self.future: return scene
        self.past.append(scene.to_dict())
        return Scene.from_dict(self.future.pop())

def read_obj(path):
    vertices=[]; faces=[]
    p=Path(path)
    if p.stat().st_size>50*1024*1024: raise ValueError("OBJ too large")
    for line in p.read_text(encoding="utf-8",errors="replace").splitlines():
        parts=line.split("#",1)[0].split()
        if not parts: continue
        if parts[0]=="v" and len(parts)>=4:
            vertices.append(vector(parts[1:4]))
        elif parts[0]=="f" and len(parts)>=4:
            ids=[]
            for part in parts[1:]:
                i=int(part.split("/")[0])
                if i==0: raise ValueError("OBJ index zero is invalid")
                ids.append(i-1 if i>0 else len(vertices)+i)
            faces.extend([[ids[0],ids[j],ids[j+1]] for j in range(1,len(ids)-1)])
    if not vertices or not faces: raise ValueError("OBJ contains no mesh triangles")
    return MeshObject.from_dict({"name":p.stem,"vertices":vertices,"faces":faces})

def write_obj(scene,path):
    with Path(path).open("w",encoding="utf-8") as out:
        out.write("# Natura3D Studio OBJ export\n")
        offset=1
        for o in scene.objects:
            if not o.visible: continue
            out.write("o "+o.name.replace("\n"," ").replace("\r"," ")+"\n")
            for v in o.world_vertices(scene.frame):
                out.write("v "+" ".join(format(x,".7g") for x in v)+"\n")
            for f in o.faces: out.write("f "+" ".join(str(i+offset) for i in f)+"\n")
            offset+=len(o.vertices)
