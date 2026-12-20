"""Entry point of uyomi-bridge.exe: Yomitan API bridge, launched by the browser.

    uyomi-bridge.exe --uninstall    (launched by the uninstaller: removes Uyomi's bridge keys)
"""
import sys

from uyomi.bridge import main
from uyomi.native import uninstall_bridge

if __name__ == "__main__":
    if sys.argv[1:] == ["--uninstall"]:
        uninstall_bridge()
        sys.exit(0)
    sys.exit(main())
