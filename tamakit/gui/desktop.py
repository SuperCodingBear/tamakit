# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Open the app in its own window.

Opens full screen (F11 switches to a window and back; `tamakit app --window` starts in a window); Quit in the
top bar closes it. Order: pywebview (a real native window; `pip install pywebview`), else Chrome / Edge / Chromium / Brave in app mode
(a window with no tabs or address bar), else the default browser. Closing the window stops the app.
"""
import os, shutil, subprocess, sys, threading, time, webbrowser

CANDIDATES = {
    'win32': [r'%ProgramFiles%\Google\Chrome\Application\chrome.exe', r'%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe',
              r'%LocalAppData%\Google\Chrome\Application\chrome.exe', r'%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe',
              r'%ProgramFiles%\Microsoft\Edge\Application\msedge.exe', r'%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe'],
    'darwin': ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
               '/Applications/Chromium.app/Contents/MacOS/Chromium', '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser'],
    'linux': ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge', 'brave-browser'],
}


def find_browser():
    for c in CANDIDATES.get(sys.platform if sys.platform in CANDIDATES else 'linux', []):
        p = os.path.expandvars(c)
        if os.path.isabs(p):
            if os.path.exists(p): return p
        elif shutil.which(p): return shutil.which(p)
    return None


def browser_args(b, url, prof, fullscreen=True):
    size = ['--start-fullscreen'] if fullscreen else ['--window-size=1280,860']          # F11 switches between the two
    return [b, f'--app={url}', f'--user-data-dir={prof}', '--no-first-run', '--no-default-browser-check'] + size


def run(port=0, workspace=None, roms=None, fullscreen=True):
    from .server import App, handler, default_roms
    from http.server import ThreadingHTTPServer
    ws = workspace or os.path.join(os.path.expanduser('~'), 'TamaKit')
    app = App(ws, roms or default_roms(ws))
    srv = ThreadingHTTPServer(('127.0.0.1', port), handler(app))
    url = f'http://127.0.0.1:{srv.server_address[1]}/'
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f'tamakit app: {url}  (workspace {app.ws})', flush=True)
    try:
        import webview                                       # pywebview: a native window
        w = webview.create_window('TamaKit', url, width=1280, height=860, fullscreen=fullscreen)
        app.on_quit = w.destroy; webview.start()
        return 0
    except ImportError:
        pass
    b = find_browser()
    if b:
        prof = os.path.join(app.ws, '.window')               # its own profile, so the window closes the app
        proc = subprocess.Popen(browser_args(b, url, prof, fullscreen))
        app.on_quit = proc.terminate                         # the app's Quit button (no window frame in full screen)
        proc.wait()
        return 0
    webbrowser.open(url)
    print('opened in your browser; press Ctrl+C here to stop the app')
    try:
        while True: time.sleep(3600)
    except KeyboardInterrupt: return 0
