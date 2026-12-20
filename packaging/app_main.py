"""Entry point of Uyomi.exe (Windows) and Uyomi.app (Mac): without arguments, launches the application (otherwise, same commands as python -m uyomi)."""
import sys

from uyomi.__main__ import main

if __name__ == "__main__":
    main(sys.argv[1:] or ["run"])
