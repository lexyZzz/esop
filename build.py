import os
import subprocess
import sys
from pathlib import Path

os.chdir(Path(__file__).parent)
if sys.platform == "win32":
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ziglang",
            "c++",
            "-std=c++17",
            "-shared",
            "-O3",
            "-nostdlib++",
            "lattice.cpp",
            "-o",
            "lattice_v2.dll",
        ],
        check=True,
    )
else:
    subprocess.run(
        [
            "c++",
            "-std=c++17",
            "-shared",
            "-fPIC",
            "-O3",
            "lattice.cpp",
            "-o",
            "lattice_v2.so",
        ],
        check=True,
    )
