"""Build separate installable extension ZIPs; core installation never installs them."""
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parents[1]

def main():
    output=ROOT/"dist"/"addons";output.mkdir(parents=True,exist_ok=True)
    for folder in sorted((ROOT/"addons").iterdir()):
        if not (folder/"manifest.json").is_file():continue
        target=output/(folder.name+".zip")
        with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(folder.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts and path.suffix!=".pyc":
                    archive.write(path,path.relative_to(folder).as_posix())
        print(target.relative_to(ROOT))

if __name__=="__main__":main()
