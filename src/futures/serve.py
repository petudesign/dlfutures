"""A small local server for the pages. Only this computer can reach it."""

from __future__ import annotations

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SHOWN = ("web", "data/processed")  # nothing else in the folder is anyone's business


class Handler(SimpleHTTPRequestHandler):
    def send_head(self):
        path = Path(self.translate_path(self.path)).resolve()
        if path == Path(self.directory).resolve():
            self.send_response(302)
            self.send_header("Location", "/web/")
            self.end_headers()
            return None
        if not any(path.is_relative_to(Path(self.directory, part).resolve()) for part in SHOWN):
            self.send_error(404)
            return None
        return super().send_head()

    def list_directory(self, path):
        self.send_error(404)  # the pages link to every file they mean to show

    def send_error(self, code, message=None, explain=None) -> None:
        """A person who opens a missing page gets a page. A script gets the bare answer."""
        page = Path(self.directory, "web/404.html")
        wants_page = "text/html" in self.headers.get("Accept", "")
        if code != 404 or not wants_page or not page.exists():
            super().send_error(code, message, explain)
            return
        body = page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")  # so that a changed page shows at once
        super().end_headers()

    def log_message(self, *_) -> None:
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 128  # the usual 5 drops connections when a page has many pictures


def serve(port: int, folder: Path = Path()) -> Server:
    return Server(("127.0.0.1", port), lambda *a: Handler(*a, directory=str(folder.resolve())))
