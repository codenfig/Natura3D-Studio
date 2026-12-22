"""Deterministic multi-frequency terrain mesh."""
import math,random

def run(command,parameters):
    if command!="generate_terrain": raise ValueError("Unknown tool")
    seed=int(parameters.get("seed",42))
    n=min(129,max(9,int(parameters.get("resolution",65))))
    width=min(100,max(2,float(parameters.get("width",22))))
    height=min(20,max(.1,float(parameters.get("height",5))))
    rng=random.Random(seed)
    phases=[rng.uniform(0,2*math.pi) for _ in range(8)]
    vertices=[]; faces=[]
    for j in range(n):
        y=j/(n-1)*2-1
        for i in range(n):
            x=i/(n-1)*2-1
            ridge=(math.sin(x*5+phases[0])*math.cos(y*4+phases[1])+.5*math.sin(x*9+y*3+phases[2])+.23*math.cos(x*19-y*12+phases[3]))
            valley=1-math.exp(-((x-.25*math.sin(y*3+phases[4]))/.24)**2)
            z=height*(max(0,.45+ridge*.28)*valley+.025*math.cos(x*35+y*28+phases[5]))
            vertices.append([x*width/2,y*width/2,z])
    for j in range(n-1):
        for i in range(n-1):
            a=j*n+i; faces.extend([[a,a+1,a+n+1],[a,a+n+1,a+n]])
    return [{"name":"Mountain terrain","vertices":vertices,"faces":faces,"color":[.34,.49,.26]}]
