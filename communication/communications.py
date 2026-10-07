import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "127.0.0.1"
PORT = 8000

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Communications</title>
  <style>
    body {
      margin: 0;
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      font-family: Georgia, "Times New Roman", serif;
      background: #eef2f5;
      color: #1d2b36;
    }
    .box {
      width: 320px;
      padding: 0;
      border: 2px solid #1d2b36;
      border-radius: 6px;
      background: #ffffff;
      text-align: center;
    }
    .box h2 {
      margin: 0;
      padding: 14px;
      font-size: 1.25rem;
      border-bottom: 2px solid #1d2b36;
      background: #dfe8ee;
    }
    .box .content {
      padding: 36px 20px;
    }
    button {
      font-family: inherit;
      font-size: 1rem;
      padding: 12px 28px;
      border: 2px solid #1d2b36;
      border-radius: 4px;
      background: #1d2b36;
      color: #ffffff;
      cursor: pointer;
    }
    button:hover { background: #34536b; }
    button:active { transform: translateY(1px); }
    button:focus-visible { outline: 3px solid #e0a100; outline-offset: 2px; }
  </style>
</head>
<body>
  <div class="box">
    <h2>Communications</h2>
    <div class="content">
      <button type="button">Contact Us</button>
    </div>
  </div>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # keep the terminal quiet


def main():
    server = HTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}"

    # Open the browser shortly after the server starts
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    print(f"Page running at {url}  (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()