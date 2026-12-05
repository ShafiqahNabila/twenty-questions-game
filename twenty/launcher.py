import os
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from twenty.api import DEFAULT_PORT, app, pick_port
from twenty.settings import data_dir, setting


def wait_until_up(url: str, seconds: float = 20) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=1):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def window(url: str, server: uvicorn.Server) -> bool:
    try:
        import tkinter as tk
    except ImportError:
        return False
    try:
        root = tk.Tk()
    except tk.TclError:
        return False

    def stop() -> None:
        server.should_exit = True
        root.destroy()

    root.title("Twenty Questions")
    root.geometry("420x200")
    root.resizable(False, False)
    tk.Label(root, text="Twenty Questions is running", font=("Segoe UI", 14, "bold")).pack(pady=(22, 6))
    tk.Label(root, text=url, fg="#6043d2").pack()
    tk.Label(root, text="Closing this window stops the game.", fg="#555").pack(pady=(6, 12))
    buttons = tk.Frame(root)
    buttons.pack()
    tk.Button(buttons, text="Open the game", width=16, command=lambda: webbrowser.open(url)).pack(side="left", padx=6)
    tk.Button(buttons, text="Quit", width=10, command=stop).pack(side="left", padx=6)
    root.protocol("WM_DELETE_WINDOW", stop)
    root.mainloop()
    return True


def main() -> None:
    port = pick_port(int(setting("TWENTY_PORT", str(DEFAULT_PORT))), allow_other=True)
    url = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    if wait_until_up(url):
        webbrowser.open(url)
    print(f"Twenty Questions is running at {url}")
    print(f"Your data folder: {data_dir()}")
    print("Close this window to stop the game.")
    if not window(url, server):
        try:
            while thread.is_alive():
                thread.join(0.5)
        except KeyboardInterrupt:
            server.should_exit = True
    thread.join(5)
    os._exit(0)


if __name__ == "__main__":
    main()
