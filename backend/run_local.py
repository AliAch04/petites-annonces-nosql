"""Lance le consommateur et FastAPI ensemble après le premier Bulk."""
import subprocess
import sys
import time
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent.parent
    processes = []
    try:
        for module in (["backend.scripts.change_stream"], ["uvicorn", "backend.main:app"]):
            processes.append(subprocess.Popen(
                [sys.executable, "-X", "utf8", "-m", *module], cwd=root
            ))
        while all(p.poll() is None for p in processes):
            time.sleep(0.5)
        raise SystemExit("Un service s'est arrêté. Vérifier les journaux ci-dessus.")
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
            process.wait()


if __name__ == "__main__":
    main()
