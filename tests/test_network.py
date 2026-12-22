"""Answers cut short or senseless: Anki, Yomitan, the pronunciation, a download. Nothing may fail but that request."""
import http.client
import socket
import threading

import pytest

from uyomi import audio, bridge
from uyomi.anki import AnkiClient, AnkiError
from uyomi.yomitan import YomitanClient, YomitanError

CUT = b"HTTP/1.1 200 OK\r\nContent-Length: 5000\r\n\r\n{\"result\""     # http.client.IncompleteRead
NOT_HTTP = b"SSH-2.0-OpenSSH_9.8\r\n"                                        # http.client.BadStatusLine


@pytest.fixture(params=[CUT, NOT_HTTP], ids=["cut short", "not a web server"])
def url(request):
    """A program that answers this to any request."""
    server = socket.create_server(("127.0.0.1", 0))

    def serve():
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return
            with conn:
                conn.settimeout(2)
                try:
                    data = b""
                    while b"\r\n\r\n" not in data:
                        data += conn.recv(65536)
                    conn.sendall(request.param)
                    conn.shutdown(socket.SHUT_WR)
                    conn.recv(65536)
                except OSError:
                    pass
    threading.Thread(target=serve, daemon=True).start()
    yield "http://127.0.0.1:%d" % server.getsockname()[1]
    server.close()


def test_yomitan(url):
    client = YomitanClient(url)
    with pytest.raises(YomitanError):
        client.term_entries("食べる")
    assert not client.available()


def test_yomitan_at_an_address_that_is_not_one():
    with pytest.raises(YomitanError):
        YomitanClient("yomitan").term_entries("食べる")


def test_anki(url):
    client = AnkiClient(url)
    with pytest.raises(AnkiError):
        client.invoke("deckNames")
    assert not client.connected()


def test_the_pronunciation(url, monkeypatch):
    """Half a recording passed for the whole one, and went into Anki; an answer that was not one stopped the card
    from being added at all."""
    monkeypatch.setattr(audio, "JPOD_URL", url)
    monkeypatch.setattr(audio.web, "urlopen", audio.urllib.request.urlopen)          # no certificate here
    assert audio.word_audio("食べる", "たべる") == (audio.UNREACHABLE, None)


def test_the_previous_bridge(url):
    bridge.ask_previous_to_quit(int(url.rsplit(":", 1)[1]))       # no error: the port is waited for


def test_a_dictionary_download_cut_off_says_so(tmp_path, monkeypatch):
    from PySide6.QtWidgets import QApplication
    from uyomi import dictionary_ui
    from uyomi.dictionary import LocalDictionary
    app = QApplication.instance() or QApplication([])

    def cut(name, folder, progress):
        raise http.client.IncompleteRead(b"PK", 5000)
    monkeypatch.setattr(dictionary_ui, "download_dictionary", cut)
    text = dictionary_ui.progress_dialog(LocalDictionary(tmp_path / "d.sqlite"), [], None, ["JMnedict.zip"])
    assert "Le téléchargement a échoué" in text
    app.processEvents()
