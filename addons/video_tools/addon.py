"""Optional video trimming with user-supplied FFmpeg."""
from pathlib import Path
import shutil,subprocess,uuid

def run(command,p):
    if command!="trim_video":raise ValueError("Unknown tool")
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:raise RuntimeError("Install FFmpeg and add it to PATH.")
    if not p.get("source") or not p.get("output"):raise ValueError("Choose source and output files")
    src=Path(p["source"]).resolve(); dest=Path(p["output"]).resolve()
    if not src.is_file() or src==dest or dest.exists() or dest.suffix.lower()!=".mp4" or not dest.parent.is_dir():
        raise ValueError("Choose a valid source and a new MP4 output path")
    start=max(0,float(p.get("start",0))); duration=min(120,max(.1,float(p.get("duration",5))))
    temp=dest.with_name("."+dest.stem+"-"+uuid.uuid4().hex+".mp4")
    try:
        result=subprocess.run([ffmpeg,"-nostdin","-v","error","-n","-ss",str(start),"-i",str(src),"-t",str(duration),"-map","0:v:0","-map","0:a?","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart",str(temp)],capture_output=True,text=True,timeout=37)
        if result.returncode:raise RuntimeError(result.stderr[-2000:])
        if dest.exists():raise ValueError("Output already exists")
        # exclusive creation avoids overwriting a destination created during export
        with dest.open("xb") as out,temp.open("rb") as source:
            shutil.copyfileobj(source,out)
    finally:
        temp.unlink(missing_ok=True)
    return {"objects":[],"message":"Exported video: "+str(dest)}
