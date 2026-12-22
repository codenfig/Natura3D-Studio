"""Compile viewport GLSL and draw real triangles to an offscreen framebuffer."""
import moderngl,numpy as np
from natura3d.viewport import VERTEX,FRAGMENT,nearest_hit,model_matrix
from natura3d.scene import Scene

def main():
    try: ctx=moderngl.create_standalone_context(backend="egl",require=330)
    except Exception: ctx=moderngl.create_standalone_context(require=330)
    program=ctx.program(vertex_shader=VERTEX,fragment_shader=FRAGMENT)
    scene=Scene();obj=scene.add("Cube")
    tri=np.asarray(obj.vertices,dtype="f4")[np.asarray(obj.faces,dtype=int)]*.35
    normal=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    data=np.column_stack([tri.reshape(-1,3),np.repeat(normal,3,axis=0)]).astype("f4")
    vbo=ctx.buffer(data.tobytes())
    vao=ctx.vertex_array(program,[(vbo,"3f 3f","in_pos","in_normal")])
    fbo=ctx.simple_framebuffer((128,128),components=4);fbo.use();fbo.clear(0,0,0,1)
    ctx.enable(moderngl.DEPTH_TEST)
    mat=np.eye(4,dtype="f4")
    program["mvp"].write(mat.tobytes());program["model"].write(mat.tobytes())
    program["color"].value=(.3,.7,.6);program["unlit"].value=False
    vao.render(moderngl.TRIANGLES)
    pixels=np.frombuffer(fbo.read(components=4),dtype=np.uint8).reshape(128,128,4)
    assert pixels[:,:,:3].max()>0
    assert np.allclose(model_matrix(obj,1),mat)
    assert nearest_hit(scene,np.array([0.,0.,3.]),np.array([0.,0.,-1.]))==obj.id
    print("OpenGL draw, shader and mesh picking passed:",ctx.info["GL_RENDERER"])
if __name__=="__main__":main()
