"""Dependency-free geometry generators for the core and extensions."""
import math

def cube():
    v = [[x,y,z] for x,y,z in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
    f = [[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]]
    return v,f

def plane():
    return [[-2,-2,0],[2,-2,0],[2,2,0],[-2,2,0]], [[0,1,2],[0,2,3]]

def sphere(segments=32, rings=16):
    vertices = [[0,0,1]]
    for j in range(1,rings):
        theta=math.pi*j/rings
        for i in range(segments):
            a=2*math.pi*i/segments
            vertices.append([math.sin(theta)*math.cos(a), math.sin(theta)*math.sin(a), math.cos(theta)])
    vertices.append([0,0,-1])
    faces=[]
    for i in range(segments):
        n=(i+1)%segments
        faces.append([0,1+i,1+n])
        for j in range(rings-2):
            a=1+j*segments+i; b=1+j*segments+n
            faces.extend([[a,a+segments,b],[b,a+segments,b+segments]])
        a=1+(rings-2)*segments+i; b=1+(rings-2)*segments+n
        faces.append([a,len(vertices)-1,b])
    return vertices,faces

def cylinder(segments=32):
    v=[[math.cos(i*2*math.pi/segments),math.sin(i*2*math.pi/segments),z] for z in [-1,1] for i in range(segments)]
    v.extend([[0,0,-1],[0,0,1]])
    f=[]
    for i in range(segments):
        n=(i+1)%segments
        f.extend([[i,n,n+segments],[i,n+segments,i+segments],[2*segments,n,i],[2*segments+1,i+segments,n+segments]])
    return v,f

PRIMITIVES={"Cube":cube,"Sphere":sphere,"Plane":plane,"Cylinder":cylinder}

def transformed(vertices, location, rotation, scale):
    """Scale, Euler XYZ (degrees), then translate."""
    rx,ry,rz=map(math.radians,rotation)
    cx,sx=math.cos(rx),math.sin(rx); cy,sy=math.cos(ry),math.sin(ry); cz,sz=math.cos(rz),math.sin(rz)
    result=[]
    for x,y,z in vertices:
        x,y,z=x*scale[0],y*scale[1],z*scale[2]
        y,z=y*cx-z*sx,y*sx+z*cx
        x,z=x*cy+z*sy,-x*sy+z*cy
        x,y=x*cz-y*sz,x*sz+y*cz
        result.append([x+location[0],y+location[1],z+location[2]])
    return result


def subdivide(vertices,faces):
    """Split every triangle into four with shared edge midpoints."""
    output=[list(v) for v in vertices]
    edges={}
    def midpoint(a,b):
        key=(min(a,b),max(a,b))
        if key not in edges:
            edges[key]=len(output)
            output.append([(x+y)/2 for x,y in zip(output[a],output[b])])
        return edges[key]
    triangles=[]
    for a,b,c in faces:
        ab=midpoint(a,b);bc=midpoint(b,c);ca=midpoint(c,a)
        triangles.extend([[a,ab,ca],[ab,b,bc],[ca,bc,c],[ab,bc,ca]])
    return output,triangles
