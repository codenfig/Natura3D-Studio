"""Image-to-heightmap conversion; no external dependencies or AI model."""

def run(command,p):
    if command!="generate_relief":raise ValueError("Unknown tool")
    image=p["reference"]
    h=len(image);w=len(image[0]) if h else 0
    if not 2<=w<=64 or not 2<=h<=64 or any(len(row)!=w for row in image):raise ValueError("Expected a rectangular 2–64 pixel grid")
    depth=min(10,max(.1,float(p.get("depth",1.5))))
    span=8/max(w-1,h-1)
    v=[[(x-(w-1)/2)*span,((h-1)/2-y)*span,max(0,min(1,float(image[y][x])))*depth] for y in range(h) for x in range(w)]
    f=[]
    for y in range(h-1):
        for x in range(w-1):
            a=y*w+x;f.extend([[a,a+w+1,a+1],[a,a+w,a+w+1]])
    return [{"name":"Image relief","vertices":v,"faces":f,"color":[.75,.65,.48]}]
