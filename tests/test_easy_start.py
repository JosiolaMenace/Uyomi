"""Easy to start and to find help: a failed first download can be tried again, missing dictionaries come back at
the next start, and the icon's menu leads to the guide, a bug report and the version."""
import threading
from types import SimpleNamespace

from uyomi import dictionary_ui
from uyomi.config import Settings
from uyomi.welcome import Installer


def test_the_installer_remembers_what_failed_for_try_again(monkeypatch):
    def download(name, folder, progress):
        if name == dictionary_ui.BCCWJ:
            raise OSError("no Internet")
        path = dictionary_ui.Path(folder) / name
        path.write_bytes(b"zip")
        return str(path)
    monkeypatch.setattr(dictionary_ui, "download_dictionary", download)
    store = SimpleNamespace(import_zip=lambda path, progress=None: SimpleNamespace(title=path.name),
                            close=lambda: None)
    done = threading.Event()
    told = []
    installer = Installer(SimpleNamespace(store=store), lambda *a: None,
                          lambda imported, errors: (told.append((imported, errors)), done.set()))
    installer.add(dictionary_ui.BASE_DICTIONARIES)
    assert done.wait(10)
    imported, errors = told[0]
    assert dictionary_ui.BCCWJ not in imported and len(errors) == 1
    assert installer.last_failed == [dictionary_ui.BCCWJ]                 # what "Try again" installs


def test_welcome_offers_try_again_only_when_something_failed():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from uyomi.welcome import WelcomeDialog
    state = {"value": ("Téléchargement : Jitendex", 3, 10, True, False)}
    retried = []
    dlg = WelcomeDialog(lambda: state["value"], "fr", "⌥S", retry=lambda: retried.append(1))
    assert dlg.retry.isHidden()                                            # installing: nothing to retry
    state["value"] = ("Certains dictionnaires n'ont pas pu être installés.", 0, 0, False, True)
    dlg.update_state()
    assert not dlg.retry.isHidden()
    dlg.retry.click()
    assert retried == [1]
    old_style = WelcomeDialog(lambda: ("Terminé", 0, 0, False), "fr", "⌥S")   # (label, done, total, busy) still read
    assert old_style.retry.isHidden()
    dlg.done(0)
    old_style.done(0)


def bare_app(local, setup_shown=True):
    from uyomi.app import App
    app = App.__new__(App)
    app.s = Settings(setup_shown=setup_shown, startup_notice=False)
    app.notify = lambda *a, **k: None
    app._register_hotkeys = lambda: []
    app.qapp = SimpleNamespace(exec=lambda: 0)
    app.lookup_vk = None
    app.shutdown = lambda: None
    app.yomitan = local
    return app


def test_missing_dictionaries_are_installed_again_at_the_next_start(monkeypatch):
    from uyomi import app as app_module
    later = []
    monkeypatch.setattr(app_module.QTimer, "singleShot", lambda ms, fn: later.append(fn))
    monkeypatch.setattr("uyomi.native.screen_readable", lambda: True, raising=False)
    empty = SimpleNamespace(builtin=True, store=SimpleNamespace(dictionaries=lambda enabled_only=False: []))
    app = bare_app(empty)
    app.start()
    assert later == [app._install_basics]                                  # no internet at the first start…
    switched_off = SimpleNamespace(builtin=True, store=SimpleNamespace(
        dictionaries=lambda enabled_only=False: [SimpleNamespace(terms=1000, enabled=False)]))
    later.clear()
    bare_app(switched_off).start()
    assert later == []                                                     # turned off on purpose: left alone


def test_retry_installs_only_what_failed():
    app = bare_app(None)
    asked = []
    app._installer = SimpleNamespace(last_failed=["KANJIDIC_english.zip"])
    app._install_errors = ["Kanji : non installé"]
    app.install_dictionaries = lambda names: asked.append(names)
    app.retry_install()
    assert asked == [["KANJIDIC_english.zip"]] and app._install_errors == [] and app._installer.last_failed == []
    app.retry_install()                                                    # nothing left: nothing downloaded
    assert len(asked) == 1


def test_the_menu_leads_to_settings_help_and_the_version(monkeypatch):
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from uyomi import __version__, app as app_module
    from uyomi.app import App
    qapp = QApplication.instance() or QApplication([])
    app = App.__new__(App)
    app.s, app.qapp, app.icon = Settings(), qapp, QIcon()
    app.links, app._links_busy = {"yomitan": True, "anki": False}, True
    tray = app._make_tray()
    try:
        top = [a.text() for a in tray.contextMenu().actions() if a.text()]
        assert top.index("Réglages…") < top.index("Vérifier l'installation…") < top.index("Aide")
        assert top[-1] == "Quitter"
        help_menu = next(a.menu() for a in tray.contextMenu().actions() if a.text() == "Aide")
        items = [a.text() for a in help_menu.actions() if a.text()]
        assert items[:3] == ["Guide d'utilisation (ouvre le navigateur)", "Signaler un problème…",
                             "Copier le diagnostic (pour signaler un problème)"]
        version = next(a for a in help_menu.actions() if a.text() == f"Uyomi {__version__}")
        assert not version.isEnabled()                                     # shown, not clickable
        opened, copied = [], []
        monkeypatch.setattr(app_module.webbrowser, "open", opened.append)
        app.copy_diagnostic = lambda: copied.append(1)
        app.report_problem()
        assert copied == [1] and opened == ["https://github.com/JosiolaMenace/Uyomi/issues/new/choose"]
    finally:
        tray.hide()
