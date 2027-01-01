"""The HTTP side: the pages, their data, the file API and the command API. Bound to this machine only, and
every request needs the key made at start (see README.md, Safety)."""

import datetime as dt
import json
import mimetypes
import secrets
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import rtk_outputs
from rtk_core import plugins
from rtk_core.api import Context
from rtk_core.config import Config
from rtk_core.paths import Paths
from rtk_documents import rules as profiles
from rtk_outputs.settings_data import settings_data
from rtk_outputs.viewer import application_forms, application_log

from . import documents, forms
from .commands import BadRequest, Busy, Runner, document
from .files import MAX_BYTES, Files, NotAllowed

PAGES = Path(rtk_outputs.__file__).resolve().parent
WEB = Path(__file__).resolve().parent / "web"
HOST = "127.0.0.1"
# served name -> where it comes from: always the current page code, whatever the last run wrote
STATIC = {
    "index.html": PAGES / "viewer.html",
    "preferences.html": PAGES / "preferences.html",
    "editor.html": Path(__file__).parent / "web" / "editor.html",
    "shared.js": PAGES / "shared.js",
    "shared.css": PAGES / "shared.css",
    "controls.js": PAGES / "controls.js",
    "toml.js": PAGES / "toml.js",
    "profile-edit.js": PAGES / "profile-edit.js",
    "whats-new.js": PAGES / "whats-new.js",
    "whats-new-shots.js": PAGES / "whats-new-shots.js",
    "releases.html": PAGES / "releases.html",
    "terms.js": PAGES / "terms.js",
    "toolkit.html": WEB / "toolkit.html",
    "server.js": WEB / "server.js",
    "preview-click.js": WEB / "preview-click.js",
}
DATA_FOLDERS = ("data", "postings", "applications")  # served from <home>/jobs
DOCUMENT_TYPES = (".txt", ".md", ".html", ".pdf", ".png", ".docx")
SHARED_TAG = '<script src="shared.js"></script>'


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, paths: Paths, port: int = 0) -> None:
        super().__init__((HOST, port), Handler)
        self.paths = paths
        self.files = Files(paths)
        self.runner = Runner(paths)
        self.key = secrets.token_urlsafe(24)
        self.port = self.server_address[1]
        self.cookie = f"rtk_key_{self.port}"  # cookies are shared between ports, so the name says which

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.port}/?key={self.key}"

    def context(self) -> Context:
        return Context(self.paths, Config.load(self.paths.config), today=dt.date.today())

    def page(self, name: str) -> bytes:
        html = STATIC[name].read_text()
        boot = {"home": self.paths.home.name, "homePath": str(self.paths.home), "files": self.files.kinds()}
        text = json.dumps(boot).replace("<", "\\u003c")
        html = html.replace(
            SHARED_TAG,
            f'{SHARED_TAG}\n<script>window.RTK_SERVER = {text};</script>\n<script src="controls.js"></script>\n<script src="server.js"></script>',
            1,
        )
        return html.encode()

    def data(self, name: str) -> str | None:
        """data/<name> built from the files as they are now, or None to serve what the last run wrote."""
        builders = {
            "applications.js": ("applications", application_log),
            "forms.js": ("forms", application_forms),
            "settings.js": ("settings", lambda ctx: settings_data(ctx, self.skills())),
        }
        if name not in builders:
            return None
        key, build = builders[name]
        try:
            value = build(self.context())
        except Exception:  # a broken config or CSV: the page still opens with what the last run wrote
            return None
        return (
            f"window.JOBWATCH = window.JOBWATCH || {{}};\nJOBWATCH.{key} = {json.dumps(value, ensure_ascii=False)};\n"
        )

    def skills(self) -> dict[str, int]:
        try:
            days = json.loads((self.paths.jobs / "data" / "skills.json").read_text())
            total: dict[str, int] = {}
            for counts in days.values():
                for skill, n in counts.items():
                    total[skill] = total.get(skill, 0) + n
            return total
        except (OSError, ValueError, AttributeError):
            return {}

    def logged(self) -> dict[str, str]:
        return documents.logged_companies(self.paths.resolve(self.files.kinds()["applications"]))

    def documents(self) -> list[dict[str, Any]]:
        logged = self.logged()
        out = [
            documents.describe(self.paths, txt, logged)
            for folder in (self.paths.base, self.paths.tailored)
            if folder.is_dir()
            for txt in folder.rglob("*.txt")
        ]
        return sorted(out, key=lambda d: (d["company"] != "Base documents", d["company"].lower(), d["path"]))

    def command(self, request: dict[str, Any]) -> dict[str, Any]:
        """Start a command. Rendering over a PDF asks only when the document was probably sent; otherwise
        the old PDF is kept in previous/."""
        if request.get("name") == "render" and not self.runner.running():
            path = document(self.paths, request.get("path"))
            word = bool(request.get("word"))
            day = documents.marked_on(self.paths, path)
            # a marked file is never made again; a first Word copy of it is still fine
            if day and (not word or path.with_suffix(".docx").is_file()):
                raise BadRequest(f"marked as sent on {day}: save a copy to generate it again")
            if word:
                documents.keep_copy(path, ".docx")
            elif path.with_suffix(".pdf").is_file():
                if documents.describe(self.paths, path, self.logged())["sent"] and not request.get("overwrite"):
                    raise documents.Frozen("this PDF was probably sent")
                documents.keep_copy(path)
                request = {**request, "overwrite": True}
        return self.runner.start(request)

    def problems(self) -> dict[str, Any]:
        """The end of the watcher's error log, and the job pages waiting to be retried."""
        try:
            errors = (self.paths.jobs / "logs" / "errors.log").read_text(errors="replace").splitlines()[-40:]
        except OSError:
            errors = []
        try:
            waiting = json.loads((self.paths.jobs / "retry.json").read_text())["jobs"]
            retry = [{k: str(v.get(k, "")) for k in ("source", "error", "attempts")} for v in waiting.values()]
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            retry = []
        return {"errors": errors, "retry": retry}

    def sources(self) -> dict[str, Any]:
        """Every installed source, and the ones each profile runs."""
        try:
            cfg = Config.load(self.paths.config)
            mine = {name: list(cfg.profile(name)["sources"]) for name in cfg.profiles}
        except Exception:
            mine = {}
        found = {name for kind, name in plugins.available() if kind == "source"}
        return {"sources": sorted(found | {s for names in mine.values() for s in names}), "profile_sources": mine}

    def info(self) -> dict[str, Any]:
        profiles, default = [], ""
        try:
            cfg = Config.load(self.paths.config)
            profiles, default = list(cfg.profiles), cfg.default_profile()
        except Exception:  # "Validate config" says what is wrong
            pass
        days = sorted(p.stem for p in (self.paths.jobs / "data").glob("????-??-??.js"))
        return {
            "home": str(self.paths.home),
            "profiles": profiles,
            "default_profile": default,
            "days": days,
            "set_up": self.paths.config.exists(),
            **self.sources(),
        }

    def server_close(self) -> None:
        self.runner.stop()
        self.runner.wait(30)
        super().server_close()


class Handler(BaseHTTPRequestHandler):
    server: Server
    protocol_version = "HTTP/1.1"
    server_version = "rtk-server"
    sys_version = ""

    def log_message(self, format: str, *args: Any) -> None:
        pass  # the address carries the key, and the pages poll: nothing worth printing

    # ---- who may ask
    def refused(self, path: str) -> str | None:
        """Why this request isn't answered, or None."""
        port = self.server.port
        if self.headers.get("Host") not in (f"{HOST}:{port}", f"localhost:{port}"):
            return "unknown host name"  # another site pointing its own name at this machine
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers.get('Host')}":
            return "another site's request"
        site = self.headers.get("Sec-Fetch-Site")
        if site not in (None, "same-origin", "none"):
            # a link from elsewhere may open a page; nothing else may be read or run from another site
            opening = self.command == "GET" and self.headers.get("Sec-Fetch-Dest") == "document"
            if not (opening and (path == "/" or path.endswith(".html"))):
                return "another site's request"
        return None

    def has_key(self) -> bool:
        given = self.headers.get("X-RTK-Key")
        if given is None:
            try:
                morsel = SimpleCookie(self.headers.get("Cookie", "")).get(self.server.cookie)
            except CookieError:
                morsel = None
            given = morsel.value if morsel else ""
        return secrets.compare_digest(given.encode(), self.server.key.encode())

    # ---- answers
    def send(self, status: int, body: bytes = b"", kind: str = "text/plain; charset=utf-8", **headers: str) -> None:
        self.send_response(status)
        for name, value in {
            "Content-Type": kind,
            "Content-Length": str(len(body)),
            "Cache-Control": "no-store",
            "Cross-Origin-Resource-Policy": "same-origin",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            **{k.replace("_", "-"): v for k, v in headers.items()},
        }.items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, value: Any, status: int = 200) -> None:
        self.send(status, json.dumps(value).encode(), "application/json; charset=utf-8")

    def fail(self, status: int, message: str) -> None:
        self.send_json({"error": message}, status)

    def send_file(self, path: Path) -> None:
        if not path.is_file():
            return self.fail(HTTPStatus.NOT_FOUND, "not found")
        kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.suffix in (".md", ".txt", ".toml", ".csv"):
            kind = "text/plain"
        if kind.startswith("text/") or kind.endswith(("javascript", "json")):
            kind += "; charset=utf-8"
        # a rendered document is shown on the server's own address: sandboxed, so nothing in it can use the key
        extra = {"Content_Security_Policy": "sandbox allow-scripts allow-modals"} if path.suffix == ".html" else {}
        self.send(HTTPStatus.OK, path.read_bytes(), kind, **extra)

    def under(self, root: Path, name: str) -> Path | None:
        path = (root / name).resolve()
        return path if path.is_relative_to(root.resolve()) else None

    # ---- routes
    def do_GET(self) -> None:
        self.handle_request()

    def do_HEAD(self) -> None:
        self.handle_request()

    def do_PUT(self) -> None:
        self.handle_request()

    def do_POST(self) -> None:
        self.handle_request()

    def handle_request(self) -> None:
        url = urlsplit(self.path)
        path, query = unquote(url.path), {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            body = self.read_body()  # always read, so a refused request leaves the connection clean
            if why := self.refused(path):
                return self.fail(HTTPStatus.FORBIDDEN, why)
            if (path == "/" or path.endswith(".html")) and secrets.compare_digest(
                query.get("key", "").encode(), self.server.key.encode()
            ):
                cookie = f"{self.server.cookie}={self.server.key}; Path=/; HttpOnly; SameSite=Strict"
                return self.send(
                    HTTPStatus.SEE_OTHER, Set_Cookie=cookie, Location="/index.html" if path == "/" else path
                )
            if not self.has_key():
                return self.fail(HTTPStatus.FORBIDDEN, "open the address that toolkit-server printed when it started")
            if self.command in ("GET", "HEAD"):
                return self.get(path, query)
            # a change must carry a header no other site can add without permission it won't get
            if self.headers.get("X-RTK") != "1":
                return self.fail(HTTPStatus.FORBIDDEN, "missing X-RTK header")
            return self.change(path, query, body)
        except documents.Frozen as e:
            self.fail(HTTPStatus.CONFLICT, str(e))
        except Busy as e:
            self.fail(HTTPStatus.CONFLICT, str(e))
        except BadRequest as e:
            self.fail(HTTPStatus.BAD_REQUEST, str(e))
        except NotAllowed as e:
            self.fail(HTTPStatus.FORBIDDEN, f"not one of the pages' files: {e}")
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # say what failed instead of dropping the connection
            self.fail(HTTPStatus.INTERNAL_SERVER_ERROR, f"{type(e).__name__}: {e}")

    def read_body(self) -> bytes:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BYTES:
            self.close_connection = True
            raise BadRequest("the request is too large")
        return self.rfile.read(length)

    def get(self, path: str, query: dict[str, str]) -> None:
        server = self.server
        name = path.lstrip("/") or "index.html"
        if name == "favicon.ico":  # none: say so without an error in the console
            return self.send(HTTPStatus.NO_CONTENT)
        if name in STATIC:
            if name.endswith(".html"):
                return self.send(HTTPStatus.OK, server.page(name), "text/html; charset=utf-8")
            return self.send_file(STATIC[name])
        if path == "/api/info":
            return self.send_json(server.info())
        if path == "/api/command":
            return self.send_json(server.runner.status())
        if path == "/api/documents":
            return self.send_json(server.documents())
        if path == "/api/problems":
            return self.send_json(server.problems())
        if path == "/api/form":
            url, company, title = (query.get(k, "") for k in ("url", "company", "title"))
            card = {k: query.get(k, "") for k in ("location", "posted", "salary_low", "salary_high")}
            return self.send_json(forms.find(server.paths, url, company, title, card))
        if path == "/api/document":
            return self.send_json(documents.read(server.paths, query.get("path", "")))
        if path == "/api/rules":
            return self.send_json(documents.rules_for(server.context(), query.get("path", "")))
        if path == "/api/list":
            folder = query.get("dir", "")
            if folder and not server.files.is_dir(folder):
                if query.get("probe"):  # "is it there?" is not an error, so the browser doesn't log one
                    return self.send_json({"missing": True})
                return self.fail(HTTPStatus.NOT_FOUND, "no such folder")
            return self.send_json(server.files.listing(folder))
        if path == "/api/file":
            found = server.files.read(query.get("path", ""))
            if query.get("probe"):
                return self.send_json({"exists": found is not None})
            if found is None:
                return self.fail(HTTPStatus.NOT_FOUND, "not found")
            return self.send(HTTPStatus.OK, found[0], "text/plain; charset=utf-8", X_Modified=str(found[1]))
        folder, _, rest = name.partition("/")
        if folder == "data":
            built = server.data(rest)
            if built is not None:
                return self.send(HTTPStatus.OK, built.encode(), "text/javascript; charset=utf-8")
        if folder in DATA_FOLDERS:
            target = self.under(server.paths.jobs / folder, rest)
            if target is not None:
                if name == "data/index.js" and not target.is_file():  # no run yet
                    return self.send(
                        HTTPStatus.OK,
                        b"window.JOBWATCH = window.JOBWATCH || {};\nJOBWATCH.days = [];\n",
                        "text/javascript",
                    )
                return self.send_file(target)
        if folder in ("tailored", "base"):
            target = self.under(server.paths.home / folder, rest)
            if target is not None and target.suffix in DOCUMENT_TYPES:
                return self.send_file(target)
        self.fail(HTTPStatus.NOT_FOUND, "not found")

    def change(self, path: str, query: dict[str, str], body: bytes) -> None:
        server = self.server
        if self.command == "PUT" and path == "/api/file":
            server.files.write(query.get("path", ""), body)
            return self.send_json({"ok": True})
        if self.command == "PUT" and path == "/api/document":
            documents.save(
                server.paths,
                query.get("path", ""),
                body.decode("utf-8", "replace"),
                logged=server.logged(),
                new=query.get("new") == "1",
                sent_ok=query.get("sent") == "ok",
            )
            return self.send_json({"ok": True})
        if self.command == "POST" and path == "/api/sent":
            return self.send_json(documents.set_mark(server.paths, query.get("path", ""), query.get("mark") == "1"))
        if self.command == "POST" and path == "/api/coverage":
            try:
                asked = json.loads(body or b"{}")
                name, text = str(asked["path"]), str(asked["text"])
                chosen = str(asked.get("posting") or "")
            except (ValueError, KeyError, TypeError, AttributeError):
                raise BadRequest("expected a path and text") from None
            found = documents.posting_coverage(server.paths, name, text, chosen, list(server.skills()), server.logged())
            return self.send_json(found)
        if self.command == "PUT" and path == "/api/rules/use":
            name = query.get("path", "")
            document(server.paths, name)
            try:
                profiles.assign(server.context(), name, query.get("id", ""))
            except profiles.RulesError as e:
                raise BadRequest(str(e)) from None
            return self.send_json({"ok": True})
        if self.command == "POST" and path == "/api/rules/save":
            try:
                asked = json.loads(body or b"{}")
                pid = profiles.save(
                    server.context(),
                    str(asked["name"]),
                    str(asked.get("base", "")),
                    asked.get("rules", {}),
                    asked.get("design", {}),
                    overwrite=bool(asked.get("overwrite")),
                    doc_type="letter" if asked.get("kind") == "letter" else "resume",
                )
            except (ValueError, KeyError, TypeError, AttributeError):
                raise BadRequest("expected a name, rules and design") from None
            except profiles.RulesError as e:
                raise BadRequest(str(e)) from None
            return self.send_json({"id": pid})
        if self.command == "POST" and path == "/api/preview":
            try:
                asked = json.loads(body or b"{}")
                name, text = str(asked["path"]), str(asked["text"])
            except (ValueError, KeyError, TypeError):
                raise BadRequest("expected a path and text") from None
            try:
                chosen = asked.get("rules")
                return self.send_json(documents.preview(server.context(), name, text, chosen, asked.get("changes")))
            except Exception as e:  # half-typed text the parser can't read yet
                raise BadRequest(f"can't preview this yet: {e}") from None
        if self.command == "POST" and path in ("/api/form/answer", "/api/form/links"):
            save = forms.save_answer if path.endswith("answer") else forms.keep_links
            try:
                asked = json.loads(body or b"{}")
                return self.send_json(save(server.paths, asked))
            except forms.Refused as e:
                raise BadRequest(str(e)) from None
            except (ValueError, TypeError, AttributeError):
                raise BadRequest("expected a JSON object") from None
        if self.command == "POST" and path == "/api/folder":
            server.files.make_dir(query.get("path", ""))
            return self.send_json({"ok": True})
        if self.command == "POST" and path == "/api/command":
            try:
                request = json.loads(body or b"{}")
            except ValueError:
                request = None
            if not isinstance(request, dict):
                raise BadRequest("expected a JSON object")
            return self.send_json(server.command(request))
        if self.command == "POST" and path == "/api/stop":
            server.runner.stop()
            return self.send_json(server.runner.status())
        self.fail(HTTPStatus.NOT_FOUND, "not found")
