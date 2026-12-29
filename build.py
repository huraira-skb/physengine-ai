"""Portable native build runner: python build.py [--test]. Uses GCC/Clang on PATH."""
from pathlib import Path
import argparse, os, shlex, subprocess, sys

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--test",action="store_true",help="Build and run C and Python tests")
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    cc=shlex.split(os.environ.get("CC","gcc"))
    ext=".exe" if os.name=="nt" else ""
    flags=["-O2","-std=c17","-Wall","-Wextra","-Wpedantic"]
    try:
        subprocess.run(cc+flags+["main.c","physengine.c","-o","physengine"+ext,"-lm"],cwd=root,check=True)
        print("Built native engine:",root/("physengine"+ext),flush=True)
        if args.test:
            subprocess.run(cc+flags+["test_engine.c","physengine.c","-o","test_engine"+ext,"-lm"],cwd=root,check=True)
            subprocess.run([str(root/("test_engine"+ext))],cwd=root,check=True)
            subprocess.run([sys.executable,"-m","unittest","-v","test_api.py"],cwd=root,check=True)
    except FileNotFoundError:
        raise SystemExit("C compiler not found. Install GCC/Clang and add it to PATH.")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode)

if __name__=="__main__": main()
