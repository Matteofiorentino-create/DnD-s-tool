import os
import sys
import subprocess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = ["dnd_battaglia.py", "dnd_orologio.py"]


def main():
    for script in SCRIPTS:
        path = os.path.join(SCRIPT_DIR, script)
        if not os.path.exists(path):
            print(f"File non trovato: {script}")
            continue
        subprocess.Popen([sys.executable, path], cwd=SCRIPT_DIR)
    print("Avviati dnd_battaglia.py e dnd_orologio.py")


if __name__ == "__main__":
    main()
