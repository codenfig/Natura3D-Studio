"""Low-poly character blockout made of independent ellipsoids."""
import math

def ellipsoid(name,position,scale,color):
    seg=16; rings=8; vertices=[[0,0,1]]
    for j in range(1,rings):
        t=math.pi*j/rings
        for i in range(seg):
            a=2*math.pi*i/seg
            vertices.append([math.sin(t)*math.cos(a),math.sin(t)*math.sin(a),math.cos(t)])
    vertices.append([0,0,-1]); faces=[]
    for i in range(seg):
        ni=(i+1)%seg;faces.append([0,1+i,1+ni])
        for j in range(rings-2):
            a=1+j*seg+i;b=1+j*seg+ni
            faces.extend([[a,a+seg,b],[b,a+seg,b+seg]])
        a=1+(rings-2)*seg+i; b=1+(rings-2)*seg+ni
        faces.append([a,len(vertices)-1,b])
    return {"name":name,"vertices":vertices,"faces":faces,"location":position,"scale":scale,"color":color}

def run(command,p):
    if command!="make_character":raise ValueError("Unknown tool")
    h=min(10,max(1,float(p.get("height",4))))/4
    w=min(2,max(.5,float(p.get("build",1))))
    skin=[.72,.52,.39];shirt=[.15,.48,.48];pants=[.19,.24,.33]
    objects=[]
    def add(name,pos,scale,color):
        objects.append(ellipsoid(name,[pos[0]*h*w,pos[1]*h,pos[2]*h],[scale[0]*h*w,scale[1]*h,scale[2]*h],color))
    add("Head",[0,0,3.57],[.39,.35,.43],skin)
    add("Neck",[0,0,3.15],[.16,.16,.22],skin)
    add("Torso",[0,0,2.52],[.56,.32,.68],shirt)
    add("Pelvis",[0,0,1.91],[.41,.29,.27],pants)
    for sign,side in [(-1,"L"),(1,"R")]:
        add(side+" upper arm",[sign*.7,0,2.63],[.15,.17,.45],shirt)
        add(side+" forearm",[sign*.77,0,1.96],[.13,.14,.33],skin)
        add(side+" hand",[sign*.78,0,1.58],[.13,.11,.19],skin)
        add(side+" thigh",[sign*.25,0,1.43],[.21,.24,.49],pants)
        add(side+" shin",[sign*.25,0,.59],[.15,.17,.44],pants)
        add(side+" foot",[sign*.25,-.13,.16],[.19,.31,.15],[.1,.13,.17])
    return objects
