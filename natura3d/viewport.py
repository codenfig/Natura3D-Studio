"""OpenGL viewport with orbital camera, GPU mesh shading and picking."""
import math
import numpy as np
import moderngl
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QSurfaceFormat, QPainter, QColor
from PySide6.QtOpenGLWidgets import QOpenGLWidget

VERTEX = """
#version 330
in vec3 in_pos;
in vec3 in_normal;
uniform mat4 mvp;
uniform mat4 model;
out vec3 n;
void main(){
    n=transpose(inverse(mat3(model))) * in_normal;
    gl_Position=mvp * vec4(in_pos,1.0);
}
"""
FRAGMENT = """
#version 330
in vec3 n;
uniform vec3 color;
uniform bool unlit;
out vec4 frag;
void main(){
    float diffuse=max(dot(normalize(n),normalize(vec3(-0.45,-0.65,1.0))),0.0);
    frag=vec4(color * (unlit ? 1.0 : 0.36+0.64*diffuse),1.0);
}
"""

def unit(a):
    n=np.linalg.norm(a)
    return a/(n if n>1e-12 else 1)

def look_at(eye,target):
    f=unit(target-eye)
    r=unit(np.cross(f,[0.,0.,1.]))
    u=np.cross(r,f)
    mat=np.eye(4,dtype="f4")
    mat[:3,:3]=[r,u,-f]
    mat[:3,3]=-mat[:3,:3]@eye
    return mat

def perspective(aspect):
    near,far=0.05,5000.
    f=1/math.tan(math.radians(48)/2)
    return np.array([[f/aspect,0,0,0],[0,f,0,0],[0,0,(far+near)/(near-far),2*far*near/(near-far)],[0,0,-1,0]],dtype="f4")

def model_matrix(obj,frame):
    t,r,s=obj.pose(frame)
    x,y,z=np.radians(r)
    cx,cy,cz=np.cos([x,y,z]); sx,sy,sz=np.sin([x,y,z])
    rx=np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])
    ry=np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])
    rz=np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])
    mat=np.eye(4,dtype="f4")
    mat[:3,:3]=rz@ry@rx@np.diag([max(1e-5,abs(k))* (1 if k>=0 else -1) for k in s])
    mat[:3,3]=t
    return mat

def nearest_hit(scene,origin,direction):
    best=float("inf"); selected=None
    for obj in scene.objects:
        if not obj.visible or not obj.faces: continue
        tri=np.asarray(obj.world_vertices(scene.frame))[np.asarray(obj.faces,dtype=int)]
        e1=tri[:,1]-tri[:,0]; e2=tri[:,2]-tri[:,0]
        h=np.cross(direction,e2); det=np.einsum("ij,ij->i",e1,h)
        good=np.abs(det)>1e-9
        inv=np.divide(1,det,out=np.zeros_like(det),where=good)
        s=origin-tri[:,0]; u=inv*np.einsum("ij,ij->i",s,h)
        q=np.cross(s,e1); v=inv*(q@direction)
        d=inv*np.einsum("ij,ij->i",e2,q)
        mask=good&(u>=0)&(v>=0)&(u+v<=1)&(d>0)
        if mask.any() and float(d[mask].min())<best:
            best=float(d[mask].min()); selected=obj.id
    return selected

class Viewport(QOpenGLWidget):
    selected=Signal(object)
    camera_changed=Signal()
    failed=Signal(str)

    def __init__(self,scene,parent=None):
        super().__init__(parent)
        fmt=QSurfaceFormat()
        fmt.setVersion(3,3); fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        fmt.setDepthBufferSize(24); fmt.setSamples(0)
        self.setFormat(fmt)
        self.setMinimumSize(360,260)
        self.scene=scene; self.selection=None
        self.azimuth=-55.; self.elevation=30.; self.distance=12.
        self.target=np.array([0.,0.,0.4])
        self.wireframe=False; self.show_grid=True
        self.gl=None; self.error=None; self.cache={}; self.last=None; self.moved=False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip("Left click: select  •  Middle/right drag: orbit  •  Shift+drag: pan  •  Wheel: zoom")

    def reset_camera(self):
        self.azimuth=-55.; self.elevation=30.; self.distance=12.; self.target=np.array([0.,0.,0.4]); self.update()

    def camera(self):
        a,e=map(math.radians,[self.azimuth,self.elevation])
        eye=self.target+self.distance*np.array([math.cos(e)*math.cos(a),math.cos(e)*math.sin(a),math.sin(e)])
        return eye,look_at(eye,self.target)

    def pv(self):
        _,v=self.camera()
        return perspective(max(1,self.width())/max(1,self.height()))@v

    def initializeGL(self):
        try:
            self.gl=moderngl.create_context(require=330)
            self.prog=self.gl.program(vertex_shader=VERTEX,fragment_shader=FRAGMENT)
            grid=[]
            for i in range(-20,21):
                if i==0: continue
                grid.extend([[i,-20,0],[i,20,0],[-20,i,0],[20,i,0]])
            self.grid=self.line_mesh(grid)
            self.xaxis=self.line_mesh([[-20,0,0],[20,0,0]])
            self.yaxis=self.line_mesh([[0,-20,0],[0,20,0]])
        except Exception as exc:
            self.error=str(exc); self.failed.emit(self.error)

    def line_mesh(self,points):
        p=np.asarray(points,dtype="f4")
        data=np.column_stack([p,np.tile([0,0,1],(len(p),1))]).astype("f4")
        buffer=self.gl.buffer(data.tobytes())
        return buffer,self.gl.vertex_array(self.prog,[(buffer,"3f 3f","in_pos","in_normal")])

    def mesh(self,obj):
        signature=(id(obj.vertices),id(obj.faces),len(obj.vertices),len(obj.faces))
        previous=self.cache.get(obj.id)
        if previous and previous[0]==signature: return previous[2]
        if previous:
            previous[2].release(); previous[1].release()
        positions=np.asarray(obj.vertices,dtype="f4")[np.asarray(obj.faces,dtype=int)]
        normals=np.cross(positions[:,1]-positions[:,0],positions[:,2]-positions[:,0])
        lengths=np.linalg.norm(normals,axis=1)
        normals=normals/np.maximum(lengths[:,None],1e-8)
        data=np.column_stack([positions.reshape(-1,3),np.repeat(normals,3,axis=0)]).astype("f4")
        buf=self.gl.buffer(data.tobytes())
        vao=self.gl.vertex_array(self.prog,[(buf,"3f 3f","in_pos","in_normal")])
        self.cache[obj.id]=(signature,buf,vao)
        return vao

    def draw(self,vao,model,pv,color,mode,flat=False):
        self.prog["model"].write(model.T.astype("f4").tobytes())
        self.prog["mvp"].write((pv@model).T.astype("f4").tobytes())
        self.prog["color"].value=tuple(float(x) for x in color)
        self.prog["unlit"].value=flat
        vao.render(mode=mode)

    def paintGL(self):
        if self.error or not self.gl:
            p=QPainter(self)
            p.fillRect(self.rect(),QColor("#1d222b"))
            p.setPen(QColor("#ccd5df"))
            p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"OpenGL 3.3 unavailable.\nUpdate the graphics driver or use a compatible GPU.")
            p.end(); return
        target=self.gl.detect_framebuffer(glo=self.defaultFramebufferObject())
        target.use()
        dpr=self.devicePixelRatioF()
        self.gl.viewport=(0,0,round(self.width()*dpr),round(self.height()*dpr))
        target.clear(0.055,0.075,0.095,1.0,depth=1.)
        self.gl.enable(moderngl.DEPTH_TEST)
        self.gl.depth_func="<="
        pv=self.pv(); identity=np.eye(4,dtype="f4")
        if self.show_grid:
            self.draw(self.grid[1],identity,pv,(.15,.19,.23),moderngl.LINES,True)
            self.draw(self.xaxis[1],identity,pv,(.50,.22,.25),moderngl.LINES,True)
            self.draw(self.yaxis[1],identity,pv,(.18,.42,.35),moderngl.LINES,True)
        live={o.id for o in self.scene.objects}
        for key in list(self.cache):
            if key not in live:
                _,buf,vao=self.cache.pop(key); vao.release(); buf.release()
        for obj in self.scene.objects:
            if not obj.visible or not obj.faces: continue
            vao=self.mesh(obj); model=model_matrix(obj,self.scene.frame)
            self.gl.wireframe=self.wireframe
            self.draw(vao,model,pv,obj.color,moderngl.TRIANGLES)
            self.gl.wireframe=False
            if obj.id==self.selection and not self.wireframe:
                self.gl.wireframe=True
                self.draw(vao,model,pv,(.34,.88,.79),moderngl.TRIANGLES,True)
                self.gl.wireframe=False

    def mousePressEvent(self,event):
        self.last=event.position(); self.moved=False

    def mouseMoveEvent(self,event):
        if self.last is None: return
        delta=event.position()-self.last
        self.last=event.position()
        if abs(delta.x())+abs(delta.y())>1: self.moved=True
        if event.buttons() & (Qt.MouseButton.MiddleButton|Qt.MouseButton.RightButton):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                _,view=self.camera()
                self.target+=(-delta.x()*view[0,:3]+delta.y()*view[1,:3])*self.distance*.0017
            else:
                self.azimuth-=delta.x()*.38; self.elevation=max(-85,min(85,self.elevation+delta.y()*.38))
            self.update(); self.camera_changed.emit()

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and not self.moved:
            x=event.position().x()/max(1,self.width())*2-1
            y=1-event.position().y()/max(1,self.height())*2
            inv=np.linalg.inv(self.pv())
            near=inv@np.array([x,y,-1,1]); far=inv@np.array([x,y,1,1])
            origin=near[:3]/near[3]; direction=unit(far[:3]/far[3]-origin)
            self.selected.emit(nearest_hit(self.scene,origin,direction))
        self.last=None

    def wheelEvent(self,event):
        self.distance=max(.6,min(1000,self.distance*math.exp(-event.angleDelta().y()/1000)))
        self.update(); self.camera_changed.emit()

    def frame_object(self,obj):
        pts=np.asarray(obj.world_vertices(self.scene.frame))
        if not len(pts): return
        self.target=pts.mean(axis=0)
        self.distance=max(2.,float(np.linalg.norm(np.ptp(pts,axis=0)))*1.8)
        self.update()
