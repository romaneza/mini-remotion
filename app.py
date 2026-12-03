#!/usr/bin/env python3
"""Launcher Mini-Remotion Studio.

Pakai:  python3 app.py [proyek.json]

Selalu memakai interpreter .venv proyek kalau ada, karena hanya di sanalah
seluruh dependency engine terpasang (Pillow, NumPy, SciPy, faster-whisper).
Interpreter sistem bisa saja punya Pillow/Tkinter tapi tidak punya SciPy —
kalau dipakai, preview jalan tapi QC/render audio gagal.

Mau memaksa interpreter yang sekarang? set MINI_REMOTION_NO_VENV=1
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _ensure_venv() -> None:
    if os.environ.get("MINI_REMOTION_NO_VENV"):
        return
    venv_dir = ROOT / ".venv"
    venv_py = venv_dir / "bin" / "python"
    if not venv_py.exists():
        return
    # .venv/bin/python adalah symlink ke interpreter framework, jadi membandingkan
    # sys.executable.resolve() akan menganggap venv == interpreter sistem.
    # sys.prefix-lah yang membedakan: di dalam venv nilainya = folder .venv.
    if Path(sys.prefix).resolve() == venv_dir.resolve():
        return
    os.execv(str(venv_py), [str(venv_py), str(Path(__file__).resolve()), *sys.argv[1:]])


def _print_env() -> None:
    """Diagnostik: tampilkan interpreter & paket yang terpakai, lalu keluar."""
    import importlib
    print(f"interpreter : {sys.executable}")
    print(f"sys.prefix  : {sys.prefix}")
    print(f"versi       : {sys.version.split()[0]}")
    for m in ("PIL", "numpy", "scipy", "faster_whisper", "tkinter"):
        try:
            mod = importlib.import_module(m)
            print(f"  {m:<15} ADA {getattr(mod, '__version__', '')}")
        except Exception:
            print(f"  {m:<15} TIDAK ADA")


def main() -> None:
    if "--print-env" in sys.argv:
        _print_env()
        return
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    try:
        import tkinter  # noqa: F401
    except ImportError:
        sys.exit(
            "Tkinter tidak tersedia di Python ini.\n"
            "Di macOS/Homebrew: brew install python-tk@3.13\n"
            "Alternatif tanpa GUI: pakai CLI -> python cli.py render-spec proyek.json"
        )
    from studio.app import main as run
    run()


if __name__ == "__main__":
    _ensure_venv()
    main()
