"""Run the local simulator in a Windows desktop window."""
import ctypes
import os
from pathlib import Path
from threading import Thread
from traceback import format_exc

from launcher import create_server, server_url


TITLE = 'Trackfinity Railways'


def run_desktop(data_directory):
    import webview
    from webview.platforms.winforms import renderer

    if renderer != 'edgechromium':
        raise RuntimeError('Microsoft Edge WebView2 Runtime is required.')

    with create_server(range(8785, 8805)) as server:
        url = server_url(server)
        webview.create_window(TITLE, url, width=1280, height=800, min_size=(800, 500),
                              background_color='#071c23')
        server_thread = Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            webview.start(gui='edgechromium', private_mode=False,
                          storage_path=str(data_directory / 'WebView2'))
        finally:
            server.shutdown()
            server_thread.join()


if __name__ == '__main__':
    data_directory = Path(os.environ['LOCALAPPDATA']) / 'Trackfinity Railways'
    try:
        data_directory.mkdir(parents=True, exist_ok=True)
        run_desktop(data_directory)
    except Exception:
        try:
            (data_directory / 'startup-error.log').write_text(format_exc(), encoding='utf-8')
        except OSError:
            pass
        ctypes.windll.user32.MessageBoxW(
            None, 'ゲームを起動できませんでした。詳細はローカルの startup-error.log を確認してください。',
            TITLE, 0x10,
        )
        raise SystemExit(1)
