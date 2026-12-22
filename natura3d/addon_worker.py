"""JSON bridge for trusted add-on execution in a separate Python process."""
import contextlib
import importlib.util
import json
from pathlib import Path
import sys

def main():
    folder=Path(sys.argv[1])
    spec=importlib.util.spec_from_file_location("natura_extension",folder/"addon.py",submodule_search_locations=[str(folder)])
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    parameters=json.load(sys.stdin)
    with contextlib.redirect_stdout(sys.stderr):
        spec.loader.exec_module(module)
        result=module.run(sys.argv[2],parameters)
    json.dump(result,sys.stdout,allow_nan=False)

if __name__=="__main__":
    main()
