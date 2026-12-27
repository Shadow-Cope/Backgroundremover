import threading
import time
import urllib.request
import webbrowser
import uvicorn

URL = "http://127.0.0.1:8000"

def open_when_ready():
    for _ in range(120):
        try:
            with urllib.request.urlopen(URL, timeout=1) as response:
                if response.status == 200 and b"BgRemover" in response.read():
                    webbrowser.open(URL)
                    return
        except OSError:
            pass
        time.sleep(0.5)

if __name__ == "__main__":
    threading.Thread(target=open_when_ready, daemon=True).start()
    uvicorn.run("app:app", host="127.0.0.1", port=8000)
