import os
import shutil
import subprocess
import sys
import argparse
import time
import stat
import tempfile
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).parent
VENV_DIR = BASE_DIR / '.venv'
REQ_FILE = BASE_DIR / 'requirements.txt'
PYTHON = sys.executable  # current interpreter


def run(cmd, **kwargs):
    print(f"[run] {' '.join(cmd)}")
    result = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kwargs)
    print(result.stdout)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def _on_rm_error(func, path, exc_info):
    # Handle read-only and in-use files on Windows
    try:
        # Make writable
        os.chmod(path, stat.S_IWRITE)
    except Exception:
        pass
    try:
        func(path)
        return
    except PermissionError:
        # Try moving the file out of the way to a temp dir
        try:
            tmp_dir = Path(tempfile.gettempdir()) / f"venv_cleanup_{int(time.time())}"
            tmp_dir.mkdir(exist_ok=True)
            dst = tmp_dir / Path(path).name
            shutil.move(path, dst)
            return
        except Exception:
            pass
    # Re-raise last error if we couldn't handle
    raise


def remove_venv():
    if VENV_DIR.exists():
        print(f"Removing existing virtualenv: {VENV_DIR}")
        # Try a few attempts with small delays
        attempts = 3
        for i in range(1, attempts + 1):
            try:
                shutil.rmtree(VENV_DIR, onerror=_on_rm_error)
                return
            except Exception as e:
                if i < attempts:
                    print(f"[warn] Failed to remove .venv (attempt {i}/{attempts}): {e}. Retrying...")
                    time.sleep(0.75 * i)
                else:
                    # Fallback: rename the venv and continue
                    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                    backup = VENV_DIR.with_name(f"{VENV_DIR.name}.old_{ts}")
                    try:
                        VENV_DIR.rename(backup)
                        print(f"[warn] Could not delete .venv due to locked files. Renamed to: {backup}")
                        return
                    except Exception as e2:
                        print(f"[error] Failed to rename .venv as well: {e2}")
                        raise


def create_venv():
    run([PYTHON, '-m', 'venv', str(VENV_DIR)])


def install_requirements():
    if not REQ_FILE.exists():
        print("requirements.txt not found; skipping installs")
        return
    python_path = VENV_DIR / 'Scripts' / 'python.exe'
    if not python_path.exists():
        raise SystemExit("python.exe not found in the new virtual environment")
    # Upgrade pip using python -m pip (required for self-update on Windows)
    run([str(python_path), '-m', 'pip', 'install', '--upgrade', 'pip'])
    # Install dependencies via python -m pip
    run([str(python_path), '-m', 'pip', 'install', '-r', str(REQ_FILE)])


def parse_args():
    parser = argparse.ArgumentParser(description="Reset or update the Python virtual environment")
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Option A: Do NOT remove .venv; just (create if missing) and install/upgrade dependencies.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    if args.quick:
        print("[Option A] Quick update of Python environment (no deletion)...")
        if not VENV_DIR.exists():
            print(".venv not found; creating new virtual environment...")
            create_venv()
        install_requirements()
    else:
        print("[Full] Resetting Python environment (delete & recreate .venv)...")
        # Prevent deleting the venv while running inside it
        if VENV_DIR.exists() and str(VENV_DIR) in sys.executable:
            print("You're running this script using the venv you're trying to delete.")
            print("Please run 'deactivate' first, then re-run this script.")
            raise SystemExit(1)
        remove_venv()
        create_venv()
        install_requirements()

    print("Environment ready. Activate with: .\\.venv\\Scripts\\activate")
    print("Run app: .\\.venv\\Scripts\\python.exe -m uvicorn main:app --reload")

if __name__ == '__main__':
    main()
