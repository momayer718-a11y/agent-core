"""Read-only graph generator using a temporary C++17 build."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

BOUNDARY = 23205933248
HERE = Path(__file__).resolve().parent


def build(folder, fresh=False):
    source = (HERE / "orbits.cpp").read_text()
    if fresh:
        # Same inventory and order. Only change the reporting window.
        assert source.count("if(roots<=2048)") == 1
        source = source.replace("if(roots<=2048)", "if(n==9 && id>"+str(BOUNDARY)+"ULL)")
    folder=Path(folder).resolve()
    folder.mkdir()
    with TemporaryDirectory() as temp:
        p = Path(temp)
        code = p/"atlas.cpp"
        executable = p/"graph_table"
        code.write_text(source)
        subprocess.run(["c++","-O3","-std=c++17","-Wall","-Wextra","-Werror",
                        str(code),"-o",str(executable)],check=True)
        subprocess.run([str(executable),str(folder)],check=True)
    if fresh:
        (folder/"orbits.csv").rename(folder/"remainder.csv")
        (folder/"candidates.csv").rename(folder/"fresh.csv")


if __name__=="__main__":
    assert len(sys.argv) in (2,3) and (len(sys.argv)==2 or sys.argv[2]=="--fresh")
    build(sys.argv[1],len(sys.argv)==3)
