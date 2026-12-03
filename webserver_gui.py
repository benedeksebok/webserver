"""
Egyszerű grafikus webszerver (Windows / Python 3.8+)

Funkciók:
  - helyi (LAN) és publikus IP-cím kijelzése
  - Start / Stop gomb
  - Windows rendszertálca-ikon a szerver állapotának jelzésére
  - konzol ablak a logokhoz
  - statikus HTML (és egyéb) fájlok kiszolgálása a kiválasztott mappából
    pl. http://<IP>:<port>/random.html

Exe készítése:
  py -m pip install -r requirements.txt
  py -m PyInstaller --onefile --noconsole --name Webszerver webserver_gui.py
"""

import html
import ipaddress
import io
import mimetypes
import os
import queue
import socket
import ssl
import sys
import threading
import tkinter as tk
import urllib.request
import zipfile
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from tkinter import filedialog, font as tkfont, messagebox, ttk
from urllib.parse import parse_qs, quote, unquote, urlsplit

# ---- Dark téma színek ----
BG = "#1e1e1e"
BG_FIELD = "#2b2b2b"
BG_BTN = "#3a3a3a"
BG_BTN_ACTIVE = "#4a4a4a"
FG = "#e6e6e6"
FG_DISABLED = "#777777"
RED = "#ff5555"
GREEN = "#50fa7b"
CONSOLE_BG = "#0c0c0c"
CONSOLE_FG = "#00ff66"  # zöld konzolszöveg
FONT_SIZE = 12

log_queue: "queue.Queue[str]" = queue.Queue()


def log(msg: str) -> None:
    log_queue.put(f"[{datetime.now():%H:%M:%S}] {msg}\n")


def _rounded_polygon(canvas, x1, y1, x2, y2, radius, **kwargs):
    points = (
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1,
    )
    return canvas.create_polygon(points, smooth=True, splinesteps=18, **kwargs)


class RoundedEntry(ttk.Frame):
    def __init__(self, parent, textvariable=None, state="normal", width=None,
                 height=36):
        super().__init__(parent, style="RoundedSurface.TFrame")
        pixel_width = width * 9 + 16 if width else None
        self.configure(height=height)
        if pixel_width:
            self.configure(width=pixel_width)
        self.pack_propagate(False)
        self.canvas = tk.Canvas(
            self, height=height, width=pixel_width, bg=BG,
            highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.entry = tk.Entry(
            self.canvas, textvariable=textvariable, state=state,
            bg=BG_FIELD, fg=FG, readonlybackground=BG_FIELD,
            insertbackground=FG, relief="flat", borderwidth=0,
            highlightthickness=0, width=width)
        self.entry_window = self.canvas.create_window(
            8, 8, anchor="nw", window=self.entry)
        self.canvas.bind("<Configure>", self._redraw)

    def _redraw(self, event):
        self.canvas.delete("surface")
        _rounded_polygon(
            self.canvas, 2, 2, event.width - 2, event.height - 2, 8,
            fill=BG_FIELD, outline=BG_BTN, width=1, tags="surface")
        self.canvas.coords(
            self.entry_window, 8, 8)
        self.canvas.itemconfigure(
            self.entry_window, width=max(20, event.width - 16),
            height=max(20, event.height - 16))


class RoundedButton(ttk.Frame):
    def __init__(self, parent, text, command=None, state="normal", width=None):
        super().__init__(parent, style="RoundedSurface.TFrame")
        self.command = command
        self.text = text
        self.state = state
        self.width = width
        self.canvas = tk.Canvas(
            self, height=34, width=width, bg=BG,
            highlightthickness=0, bd=0)
        self.canvas.pack()
        self.canvas.bind("<Configure>", lambda event: self._draw())
        self.canvas.bind("<Enter>", lambda event: self._draw(active=True))
        self.canvas.bind("<Leave>", lambda event: self._draw())
        self.canvas.bind("<ButtonRelease-1>", self._clicked)
        self._draw()

    def _clicked(self, event):
        if self.state != "disabled" and self.command:
            self.command()

    def _draw(self, active=False):
        width = self.width or max(82, len(self.text) * 8 + 28)
        self.canvas.configure(width=width)
        self.canvas.delete("all")
        fill = BG if self.state == "disabled" else (
            BG_BTN_ACTIVE if active else BG_BTN)
        fg = FG_DISABLED if self.state == "disabled" else FG
        _rounded_polygon(
            self.canvas, 2, 2, width - 2, 32, 8,
            fill=fill, outline=BG_BTN, width=1)
        self.canvas.create_text(
            width // 2, 17, text=self.text, fill=fg,
            font=("TkDefaultFont", FONT_SIZE))

    def configure(self, cnf=None, **kwargs):
        if cnf is not None and isinstance(cnf, dict):
            kwargs.update(cnf)
        if "text" in kwargs:
            self.text = kwargs["text"]
        if "state" in kwargs:
            self.state = kwargs["state"]
        self._draw()


class RoundedStatus(ttk.Frame):
    def __init__(self, parent, text, foreground):
        super().__init__(parent, style="RoundedSurface.TFrame")
        self.text = text
        self.foreground = foreground
        self.canvas = tk.Canvas(
            self, height=34, width=150, bg=BG,
            highlightthickness=0, bd=0)
        self.canvas.pack()
        self.configure(text=text, foreground=foreground)

    def configure(self, cnf=None, **kwargs):
        if cnf is not None and isinstance(cnf, dict):
            kwargs.update(cnf)
        if "text" in kwargs:
            self.text = kwargs["text"]
        if "foreground" in kwargs:
            self.foreground = kwargs["foreground"]
        self.canvas.delete("all")
        width = max(150, len(self.text) * 8 + 28)
        self.canvas.configure(width=width)
        _rounded_polygon(
            self.canvas, 2, 2, width - 2, 32, 8,
            fill=BG_FIELD, outline=BG_BTN, width=1)
        self.canvas.create_text(
            width // 2, 17, text=self.text, fill=self.foreground,
            font=("TkDefaultFont", FONT_SIZE))


class Handler(SimpleHTTPRequestHandler):
    """
    A fő webgyökér mellett további mappák is publikálhatók saját URL-előtaggal.
    Például a "Képek" nevű mappa a /Képek/ útvonalon érhető el.
    """

    def __init__(self, *args, mounts=None, **kwargs):
        self.mounts = mounts or {}
        self._mount_prefix = ""
        super().__init__(*args, **kwargs)

    def _root(self):
        return os.path.realpath(self.directory)

    def _inside_root(self, path):
        root = self._root()
        resolved = os.path.realpath(path)
        try:
            return os.path.commonpath((root, resolved)) == root
        except ValueError:
            return False

    def _safe_relative_path(self, relative):
        """Relatív útvonal feloldása, gyökéren kívüli elérés tiltásával."""
        root = self._root()
        relative = relative.replace("\\", "/").lstrip("/")
        parts = [part for part in relative.split("/") if part not in ("", ".")]
        candidate = os.path.realpath(os.path.join(root, *parts))
        if not self._inside_root(candidate):
            raise PermissionError("A kért útvonal kívül esik a megosztott mappán.")

        # Rejtett útvonal-összetevő közvetlen URL-lel se legyen elérhető.
        probe = root
        for part in parts:
            probe = os.path.join(probe, part)
            if os.path.lexists(probe) and self._is_hidden(probe, part):
                raise FileNotFoundError("Rejtett elem.")

        return candidate

    @staticmethod
    def _is_hidden(path, name=None):
        """Ponttal kezdődő és Windows rejtett attribútumú elemek felismerése."""
        name = name if name is not None else os.path.basename(path)
        if name.startswith("."):
            return True
        try:
            attrs = os.stat(path, follow_symlinks=False).st_file_attributes
            hidden_flag = getattr(__import__("stat"), "FILE_ATTRIBUTE_HIDDEN", 0x2)
            return bool(attrs & hidden_flag)
        except (OSError, AttributeError):
            return False

    def guess_type(self, path):
        ctype = super().guess_type(path)
        textual = ctype.startswith("text/") or ctype in (
            "application/javascript", "application/json",
            "image/svg+xml", "application/xml",
        )
        if textual and "charset" not in ctype:
            ctype += "; charset=utf-8"
        return ctype

    def send_head(self):
        parsed = urlsplit(self.path)
        url_path = unquote(parsed.path)
        query = parse_qs(parsed.query, keep_blank_values=True)

        # További megosztott mappák feloldása URL-előtag vagy
        # a mappanév.html virtuális cím alapján.
        # Például: /Filmek/ és /filmek.html ugyanazt a mappát nyitja meg.
        self._mount_prefix = ""
        mount_page = False
        path_parts = url_path.lstrip("/").split("/", 1)
        requested_name = path_parts[0] if path_parts and path_parts[0] else ""

        # A mappanevek kis- és nagybetűtől függetlenek.
        # A HTML-aliasnál a név eleji "_" opcionális:
        # például _Archive -> /archive.html és /_archive.html.
        mount_lookup = {
            name.casefold(): name for name in self.mounts
        }
        mount_alias_lookup = {
            name.lstrip("_").casefold(): name for name in self.mounts
        }
        matched_mount = None
        if requested_name.casefold().endswith(".html"):
            alias_name = requested_name[:-5].lstrip("_").casefold()
            matched_mount = mount_alias_lookup.get(alias_name)
            if matched_mount is not None and len(path_parts) == 1:
                mount_page = True
        if matched_mount is None:
            matched_mount = mount_lookup.get(requested_name.casefold())

        if matched_mount is not None:
            self.directory = os.path.realpath(self.mounts[matched_mount])
            self._mount_prefix = "/" + quote(matched_mount, safe="")
            if mount_page:
                url_path = "/fajlok.html"
                self.path = url_path
            else:
                remainder = path_parts[1] if len(path_parts) > 1 else ""
                url_path = "/" + remainder
                self.path = url_path + (("?" + parsed.query) if parsed.query else "")

        # A fájlkezelő virtuális végpont: nincs szükség fizikai fajlok.html-re.
        if url_path.rstrip("/").casefold() == "/fajlok.html":
            action = query.get("action", [""])[0]
            item = query.get("item", [""])[0]
            folder = query.get("path", [""])[0]

            if action in ("view", "download"):
                return self._send_file(item, attachment=(action == "download"))
            if action == "download_dir":
                return self._send_directory_zip(item)
            return self._directory_page(folder)

        # A böngészők automatikus favicon-kérését külön kezeljük.
        # Ha van saját favicon.ico a webgyökérben, azt kiszolgáljuk;
        # ha nincs, 204-es üres választ adunk (nem keletkezik 403-as hiba).
        if url_path == "/favicon.ico":
            favicon_path = os.path.join(self._root(), "favicon.ico")
            if (os.path.isfile(favicon_path)
                    and self._inside_root(favicon_path)
                    and not self._is_hidden(favicon_path)):
                return super().send_head()
            self.send_response(204)
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            return None

        # A gyökér URL-en csak az index.html töltődik be automatikusan.
        # Bármely .html fájl közvetlenül megnyitható a megosztott gyökéren belül,
        # de egyéb fájlok és mappák továbbra is csak a fajlok.html felületén érhetők el.
        try:
            relative_path = url_path.lstrip("/")
            target = self._safe_relative_path(relative_path)
        except (OSError, PermissionError, ValueError):
            self.send_error(404, "Requested page not found.")
            return None

        root = self._root()
        if os.path.isdir(target):
            if os.path.realpath(target) == root:
                return super().send_head()  # index.html betöltése
            self.send_error(403, "Directories are available only via fajlok.html.")
            return None

        if os.path.isfile(target):
            extension = os.path.splitext(target)[1].lower()

            # A HTML-oldalakhoz tartozó erőforrásokat (képek, CSS, JavaScript,
            # betűtípusok, médiafájlok, JSON/adatfájlok stb.) a böngésző
            # ugyanarról a szerverről töltheti be. Közvetlen, hivatkozó oldal
            # nélküli fájlkérések továbbra is tiltottak.
            if extension == ".html":
                return super().send_head()

            if self._is_same_origin_reference():
                return super().send_head()

        self.send_error(403, "This file is available only through fajlok.html or a same-site page.")
        return None

    def _is_same_origin_reference(self):
        """Csak azonos szerverről érkező oldal/erőforrás kérés tölthet be mellékfájlt."""
        referer = self.headers.get("Referer")
        host = self.headers.get("Host")
        if not referer or not host:
            return False

        try:
            referer_parts = urlsplit(referer)
            return (
                referer_parts.scheme in ("http", "https")
                and referer_parts.netloc.casefold() == host.casefold()
                and bool(referer_parts.path)
            )
        except (TypeError, ValueError):
            return False

    def list_directory(self, path):
        # A SimpleHTTPRequestHandler alapértelmezett listázása tiltott.
        self.send_error(403, "Directory listing is available only via /fajlok.html.")
        return None

    def _send_file(self, relative, attachment=False):
        try:
            path = self._safe_relative_path(relative)
            if not os.path.isfile(path) or self._is_hidden(path):
                raise FileNotFoundError
        except (OSError, PermissionError, ValueError):
            self.send_error(404, "File not found.")
            return None

        try:
            file_obj = open(path, "rb")
        except OSError:
            self.send_error(404, "File cannot be read.")
            return None

        filename = os.path.basename(path)
        disposition = "attachment" if attachment else "inline"
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Length", str(os.path.getsize(path)))
        self.send_header(
            "Content-Disposition",
            f"{disposition}; filename*=UTF-8''{quote(filename, safe='')}"
        )
        self.end_headers()
        return file_obj

    def _send_directory_zip(self, relative):
        try:
            folder = self._safe_relative_path(relative)
            if not os.path.isdir(folder) or self._is_hidden(folder):
                raise FileNotFoundError
        except (OSError, PermissionError, ValueError):
            self.send_error(404, "Directory not found.")
            return None

        memory_file = io.BytesIO()
        try:
            with zipfile.ZipFile(memory_file, "w", zipfile.ZIP_DEFLATED) as archive:
                for current, dirs, files in os.walk(folder, followlinks=False):
                    dirs[:] = [
                        d for d in dirs
                        if not self._is_hidden(os.path.join(current, d), d)
                        and self._inside_root(os.path.join(current, d))
                        and not os.path.islink(os.path.join(current, d))
                    ]
                    for filename in files:
                        full_path = os.path.join(current, filename)
                        if self._is_hidden(full_path, filename):
                            continue
                        if os.path.islink(full_path) or not self._inside_root(full_path):
                            continue
                        archive_name = os.path.relpath(full_path, folder)
                        archive.write(full_path, archive_name)
        except OSError:
            self.send_error(500, "Directory compression failed.")
            return None

        data = memory_file.getvalue()
        zip_name = os.path.basename(folder.rstrip(os.sep)) or "mappa"
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Length", str(len(data)))
        self.send_header(
            "Content-Disposition",
            f"attachment; filename*=UTF-8''{quote(zip_name + '.zip', safe='')}"
        )
        self.end_headers()
        return io.BytesIO(data)

    def _directory_page(self, relative):
        try:
            current = self._safe_relative_path(relative)
            if not os.path.isdir(current) or self._is_hidden(current):
                raise FileNotFoundError
        except (OSError, PermissionError, ValueError):
            self.send_error(404, "Directory not found.")
            return None

        root = self._root()
        entries = []
        try:
            with os.scandir(current) as scan:
                for entry in scan:
                    try:
                        if self._is_hidden(entry.path, entry.name):
                            continue
                        if not self._inside_root(entry.path):
                            continue
                        if os.path.islink(entry.path):
                            # Szimbolikus linkeket nem kínálunk fel.
                            continue
                        entries.append((entry.is_dir(follow_symlinks=False), entry.name))
                    except OSError:
                        continue
        except OSError:
            self.send_error(403, "Directory cannot be read.")
            return None

        entries.sort(key=lambda item: (not item[0], item[1].casefold()))
        relative_current = os.path.relpath(current, root)
        title = "Főmappa" if relative_current == "." else relative_current.replace(os.sep, "/")

        def route(**params):
            from urllib.parse import urlencode
            prefix = getattr(self, "_mount_prefix", "")
            return prefix + "/fajlok.html?" + urlencode(params, doseq=True)

        page = [
            "<!DOCTYPE html>", "<html lang='hu'>", "<head>",
            "<meta charset='utf-8'>",
            "<meta name='viewport' content='width=device-width, initial-scale=1'>",
            f"<title>Fájlok – {html.escape(title)}</title>",
            """
            <style>
              * { box-sizing: border-box; }
              body { margin:0; padding:24px; background:#1e1e1e; color:#e6e6e6;
                     font-family:Arial,sans-serif; }
              main { max-width:1000px; margin:auto; }
              h1 { color:#50fa7b; font-size:24px; overflow-wrap:anywhere; }
              .row { display:flex; align-items:center; gap:12px; margin:7px 0;
                     padding:9px 10px; background:#2b2b2b; border:1px solid #3a3a3a;
                     border-radius:8px; }
              .name { flex:1; min-width:0; color:#e6e6e6; text-decoration:none;
                      overflow-wrap:anywhere; padding:5px; }
              .name.folder { color:#8be9fd; }
              .name:hover { color:#50fa7b; }
              .download { flex:none; padding:9px 12px; border-radius:6px;
                          background:#3a3a3a; color:#50fa7b; text-decoration:none;
                          white-space:nowrap; }
              .download:hover { background:#4a4a4a; }
              .back { display:inline-block; margin:4px 0 14px; color:#f1fa8c;
                      text-decoration:none; }
              .empty,.count { color:#999; }
              .count { margin-top:16px; font-size:13px; }
              @media(max-width:560px) {
                body { padding:12px; }
                .row { gap:5px; padding:7px; }
                .download { padding:8px; font-size:13px; }
              }
            </style>
            """,
            "</head><body><main>",
            f"<h1>📁 {html.escape(title)}</h1>",
        ]

        if current != root:
            parent_rel = os.path.relpath(os.path.dirname(current), root)
            if parent_rel == ".":
                parent_rel = ""
            page.append(f"<a class='back' href='{route(path=parent_rel)}'>⬆ Vissza a szülőmappába</a>")

        if not entries:
            page.append("<p class='empty'>Ez a mappa üres.</p>")

        for is_dir, name in entries:
            rel_item = os.path.relpath(os.path.join(current, name), root).replace(os.sep, "/")
            safe_name = html.escape(name)
            if is_dir:
                open_url = route(path=rel_item)
                download_url = route(action="download_dir", item=rel_item)
                icon = "📁"
                css_class = "folder"
                display_name = safe_name + "/"
            else:
                open_url = route(action="view", item=rel_item)
                download_url = route(action="download", item=rel_item)
                icon = "📄"
                css_class = ""
                display_name = safe_name

            page.append(
                "<div class='row'>"
                f"<a class='name {css_class}' href='{open_url}'>{icon} {display_name}</a>"
                f"<a class='download' href='{download_url}'>⬇ Letöltés</a>"
                "</div>"
            )

        page.extend([
            f"<div class='count'>{len(entries)} elem</div>",
            "</main></body></html>",
        ])

        content = "\n".join(page).encode("utf-8")
        response = io.BytesIO(content)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        return response

    def log_message(self, fmt, *args):
        log(f"{self.client_address[0]} - {fmt % args}")

    def log_error(self, fmt, *args):
        log(f"HIBA {self.client_address[0]} - {fmt % args}")


PUBLIC_IP_SERVICES = (
    "https://api.ipify.org",
    "https://checkip.amazonaws.com",
    "https://icanhazip.com",
    "https://ifconfig.me/ip",
    "https://ipinfo.io/ip",
    # sima HTTP tartalék, ha a HTTPS-tanúsítványok nem ellenőrizhetők
    "http://api.ipify.org",
    "http://checkip.amazonaws.com",
    "http://icanhazip.com",
)


def _ssl_context(verify: bool = True) -> ssl.SSLContext:
    if not verify:
        return ssl._create_unverified_context()
    try:
        import certifi  # ha telepítve van, ezt használjuk
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def get_public_ip() -> str:
    """Publikus IP lekérdezése több szolgáltatóval; a hibákat a konzolra írja."""
    # 1. kör: normál tanúsítvány-ellenőrzéssel, 2. kör: ellenőrzés nélkül
    # (macOS-en a python.org-os Python gyakran tanúsítvány nélkül települ)
    for verify in (True, False):
        ctx = _ssl_context(verify)
        for url in PUBLIC_IP_SERVICES:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
                with urllib.request.urlopen(req, timeout=6, context=ctx) as r:
                    ip = r.read().decode().strip()
                ipaddress.ip_address(ip)  # érvényes IP-e
                if not verify and url.startswith("https"):
                    log("Figyelem: a tanúsítvány-ellenőrzés nem sikerült, "
                        "ellenőrzés nélkül kértem le az IP-t.")
                return ip
            except Exception as e:
                log(f"IP lekérdezés sikertelen ({url}): {e}")
    return "nem elérhető"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Webszerver")
        self.geometry("720x480")
        self.minsize(560, 380)
        self._set_window_icon()

        self.server = None
        self.thread = None

        # Alapértelmezett megosztott mappa az alkalmazás könyvtára:
        # EXE esetén az EXE helye, Python-futtatásnál a .py fájl helye.
        base = os.path.dirname(
            os.path.abspath(sys.executable if getattr(sys, "frozen", False)
                            else __file__)
        )
        folders_file = os.path.join(base, "folders.txt")
        folders = []
        if os.path.isfile(folders_file):
            try:
                with open(folders_file, "r", encoding="utf-8-sig") as file:
                    folders = [
                        line.strip() for line in file
                        if line.strip()
                    ]
            except (OSError, UnicodeError) as error:
                log(f"A folders.txt betöltése nem sikerült: {error}")
        self.root_dir = tk.StringVar(value=folders[0] if folders else base)
        self.additional_folders = folders[1:]
        self.folder_rows = []
        self.port = tk.StringVar(value="80")
        self.public_ip = tk.StringVar(value="lekérdezés...")

        self._apply_dark_theme()
        self._build_ui()
        self._dark_title_bar()
        threading.Thread(target=self._fetch_public_ip, daemon=True).start()
        self.after(100, self._drain_log)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.tray_icon = None
        self._setup_tray_icon()
        if sys.platform == "win32":
            self.bind("<Unmap>", self._on_minimize)

    # ---------- Téma ----------
    def _set_window_icon(self):
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        png_path = os.path.join(base, "webserver_icon.png")
        ico_path = os.path.join(base, "webserver_icon.ico")

        if sys.platform == "win32" and os.path.isfile(ico_path):
            try:
                self.iconbitmap(ico_path)
                return
            except tk.TclError:
                pass

        if os.path.isfile(png_path):
            try:
                self._icon_image = tk.PhotoImage(file=png_path)
                self.iconphoto(True, self._icon_image)
            except tk.TclError:
                pass

    def _apply_dark_theme(self):
        self.configure(bg=BG)
        for name in (
            "TkDefaultFont",
            "TkTextFont",
            "TkMenuFont",
            "TkHeadingFont",
            "TkFixedFont",
            "TkCaptionFont",
            "TkSmallCaptionFont",
            "TkIconFont",
            "TkTooltipFont",
        ):
            try:
                tkfont.nametofont(name).configure(size=FONT_SIZE)
            except tk.TclError:
                pass

        st = ttk.Style(self)
        st.theme_use("clam")  # ez támogatja a színek teljes testreszabását
        st.configure(".", background=BG, foreground=FG, fieldbackground=BG_FIELD,
                     bordercolor=BG_BTN, lightcolor=BG, darkcolor=BG,
                     font=("TkDefaultFont", FONT_SIZE))
        st.configure("TFrame", background=BG)
        st.configure("RoundedSurface.TFrame", background=BG, borderwidth=0)
        st.configure("TLabel", background=BG, foreground=FG)
        st.configure("TEntry", fieldbackground=BG_FIELD, foreground=FG,
                     insertcolor=FG, bordercolor=BG_BTN, padding=6,
                     relief="flat", borderwidth=2)
        st.map("TEntry",
               fieldbackground=[("readonly", BG_FIELD)],
               foreground=[("readonly", FG)])
        st.configure("TButton", background=BG_BTN, foreground=FG,
                     bordercolor=BG_BTN, focuscolor=BG_BTN, padding=(14, 7),
                     relief="flat", borderwidth=1)
        st.map("TButton",
               background=[("disabled", BG), ("pressed", BG_BTN_ACTIVE),
                           ("active", BG_BTN_ACTIVE)],
               foreground=[("disabled", FG_DISABLED)])
        st.configure("Vertical.TScrollbar", background=BG_BTN, troughcolor=BG,
                     bordercolor=BG, arrowcolor=FG, lightcolor=BG_BTN,
                     darkcolor=BG_BTN)
        st.map("Vertical.TScrollbar", background=[("active", BG_BTN_ACTIVE)])

    def _dark_title_bar(self):
        """Windows 10/11: sötét címsor (hiba esetén szó nélkül kihagyja)."""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            self.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            value = ctypes.c_int(1)
            for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(value), ctypes.sizeof(value))
        except Exception:
            pass

    @staticmethod
    def _create_tray_image(running):
        from PIL import Image, ImageDraw

        image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        color = (80, 220, 110, 255) if running else (235, 65, 65, 255)
        draw.ellipse((8, 8, 56, 56), fill=color, outline=(35, 35, 35, 255),
                     width=4)
        return image

    def _setup_tray_icon(self):
        if sys.platform != "win32":
            return
        try:
            import pystray
            initial_image = self._create_tray_image(False)
        except ImportError as e:
            log(f"A rendszertálca-ikon nem indítható el: {e}")
            messagebox.showwarning(
                "Rendszertálca",
                "A tálcaikonhoz telepítsd a requirements.txt csomagjait.")
            return

        menu = pystray.Menu(
            pystray.MenuItem(
                "Megnyitás", self._tray_restore, default=True),
            pystray.MenuItem("Kilépés", self._tray_exit))
        self.tray_icon = pystray.Icon(
            "webserver", initial_image, "Webszerver - Leállítva", menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _tray_restore(self, icon, item):
        self.after(0, self._restore_window)

    def _tray_exit(self, icon, item):
        self.after(0, self._on_close)

    def _on_minimize(self, event=None):
        self.after_idle(self._hide_if_minimized)

    def _hide_if_minimized(self):
        if self.state() == "iconic":
            self.withdraw()

    def _restore_window(self):
        self.deiconify()
        self.state("normal")
        self.lift()

    def _update_tray_icon(self, running):
        if self.tray_icon:
            state = "Fut" if running else "Leállítva"
            self.tray_icon.title = f"Webszerver - {state}"
            self.tray_icon.icon = self._create_tray_image(running)

    @staticmethod
    def _console_font():
        families = set(tkfont.families())
        for name in ("Consolas", "Menlo", "Cascadia Mono", "DejaVu Sans Mono"):
            if name in families:
                return (name, FONT_SIZE)
        return ("Courier", FONT_SIZE)

    # ---------- UI ----------
    def _build_ui(self):
        pad = {"padx": 8, "pady": 4}
        top = ttk.Frame(self)
        top.pack(fill="x", **pad)
        top.columnconfigure(1, weight=1)
        top.columnconfigure(2, weight=0, minsize=110)
        top.rowconfigure(0, minsize=36)
        top.rowconfigure(1, minsize=36)

        ttk.Label(top, text="Publikus IP:").grid(row=0, column=0, sticky="w")
        RoundedEntry(top, textvariable=self.public_ip, state="readonly").grid(
            row=0, column=1, sticky="ew", padx=4, pady=2)
        self.btn_copy = RoundedButton(
            top, text="Másolás", command=self._copy_ip, width=92)
        self.btn_copy.grid(row=0, column=2, sticky="e")

        ttk.Label(top, text="Port:").grid(row=1, column=0, sticky="w")
        RoundedEntry(top, textvariable=self.port, width=8).grid(
            row=1, column=1, sticky="w", padx=4, pady=2)

        self.folder_rows_frame = ttk.Frame(top)
        self.folder_rows_frame.grid(
            row=2, column=0, columnspan=3, sticky="ew", pady=2)
        self.folder_rows_frame.columnconfigure(0, weight=1)
        self._add_folder_row(initial=True)
        for directory in self.additional_folders:
            self._add_folder_row(directory=directory)

        btns = ttk.Frame(self)
        btns.pack(fill="x", **pad)
        self.btn_start = RoundedButton(btns, text="Start", command=self.start)
        self.btn_start.pack(side="left")
        self.btn_stop = RoundedButton(
            btns, text="Stop", command=self.stop, state="disabled")
        self.btn_stop.pack(side="left", padx=6)
        self.status = RoundedStatus(btns, text="● Leállítva", foreground=RED)
        self.status.pack(side="left", padx=12)
        self.btn_clear_log = RoundedButton(
            btns, text="Log törlése", command=self._clear_log, width=110)
        self.btn_clear_log.pack(side="right")

        box = tk.Canvas(
            self, bg=BG, highlightthickness=0, bd=0)
        box.pack(fill="both", expand=True, **pad)
        content = ttk.Frame(box, style="RoundedSurface.TFrame")
        box_window = box.create_window(
            8, 8, anchor="nw", window=content)

        def redraw_console(event):
            box.delete("surface")
            _rounded_polygon(
                box, 2, 2, event.width - 2, event.height - 2, 10,
                fill=CONSOLE_BG, outline=BG_BTN, width=1, tags="surface")
            box.coords(box_window, 8, 8)
            box.itemconfigure(
                box_window, width=max(20, event.width - 16),
                height=max(20, event.height - 16))

        box.bind("<Configure>", redraw_console)

        self.console = tk.Text(
            content, state="disabled", height=15, wrap="word",
            bg=CONSOLE_BG, fg=CONSOLE_FG, insertbackground=CONSOLE_FG,
            font=self._console_font(), relief="flat", borderwidth=0,
            highlightthickness=0, padx=8, pady=6)
        scroll = ttk.Scrollbar(content, orient="vertical",
                               command=self.console.yview)
        self.console.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.console.pack(side="left", fill="both", expand=True)

    def _copy_ip(self):
        ip = self.public_ip.get().strip()
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            log("Nincs még másolható IP-cím (a lekérdezés folyamatban van, vagy sikertelen volt).")
            return
        self.clipboard_clear()
        self.clipboard_append(ip)
        self.update()  # a vágólap tartalma így biztosan kikerül a rendszernek
        log(f"IP-cím a vágólapra másolva: {ip}")
        self.btn_copy.configure(text="Kimásolva ✓")
        self.after(1500, lambda: self.btn_copy.configure(text="Másolás"))

    def _add_folder_row(self, initial=False, directory=None):
        """Új mappaválasztó sort ad a felülethez."""
        if initial:
            variable = self.root_dir
        else:
            variable = tk.StringVar(value=directory or "")
        row_index = len(self.folder_rows)
        row = ttk.Frame(self.folder_rows_frame)
        row.grid(row=row_index, column=0, sticky="ew", pady=2)
        row.columnconfigure(1, weight=1)

        label = "Mappa:" if row_index == 0 else "További mappa:"
        ttk.Label(row, text=label).grid(row=0, column=0, sticky="w")
        RoundedEntry(row, textvariable=variable).grid(
            row=0, column=1, sticky="ew", padx=4, pady=2)
        RoundedButton(
            row, text="Tallózás...",
            command=lambda var=variable: self._browse_folder(var)
        ).grid(row=0, column=2, padx=(0, 4))
        RoundedButton(
            row, text="+", width=34,
            command=lambda: self._add_folder_row()
        ).grid(row=0, column=4 if row_index > 0 else 3)

        if row_index > 0:
            RoundedButton(
                row, text="−", width=34,
                command=lambda frame=row, var=variable: self._remove_folder_row(frame, var)
            ).grid(row=0, column=3, padx=(0, 4))

        self.folder_rows.append({"frame": row, "variable": variable})

    def _remove_folder_row(self, frame, variable):
        """További mappasor eltávolítása; az első (fő) sor nem törölhető."""
        if variable is self.root_dir:
            return
        frame.destroy()
        self.folder_rows = [
            item for item in self.folder_rows if item["frame"] is not frame
        ]
        # A sorok újrarendezése, hogy ne maradjanak üres helyek.
        for index, item in enumerate(self.folder_rows):
            item["frame"].grid_configure(row=index)

    def _browse_folder(self, variable):
        initial = variable.get().strip() or self.root_dir.get().strip() or None
        directory = filedialog.askdirectory(initialdir=initial)
        if directory:
            variable.set(directory)

    # ---------- IP ----------
    def _fetch_public_ip(self, port=None):
        ip = get_public_ip()
        self.after(0, lambda: self.public_ip.set(ip))
        if port is not None:
            suffix = "" if port == 80 else f":{port}"
            log(f"Publikus elérés: http://{ip}{suffix}/ ")

    # ---------- Log ----------
    def _clear_log(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")
        try:
            while True:
                log_queue.get_nowait()
        except queue.Empty:
            pass

    def _drain_log(self):
        try:
            while True:
                line = log_queue.get_nowait()
                self.console.configure(state="normal")
                self.console.insert("end", line)
                self.console.see("end")
                self.console.configure(state="disabled")
        except queue.Empty:
            pass
        self.after(100, self._drain_log)

    # ---------- Szerver ----------
    def start(self):
        if self.server:
            return
        try:
            port = int(self.port.get())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showerror("Hiba", "Érvénytelen port (1–65535).")
            return

        directory = self.root_dir.get().strip()
        if not directory:
            messagebox.showerror("Hiba", "Válaszd ki a főmappát.")
            return
        if not os.path.isdir(directory):
            try:
                os.makedirs(directory)
                with open(os.path.join(directory, "index.html"), "w",
                          encoding="utf-8") as f:
                    f.write("<!DOCTYPE html><html><head><meta charset='utf-8'>"
                            "<title>Működik</title></head><body>"
                            "<h1>A webszerver működik!</h1></body></html>")
                log(f"Mappa létrehozva: {directory}")
            except OSError as e:
                messagebox.showerror("Hiba", f"Nem hozható létre a mappa:\n{e}")
                return

        mounts = {}
        used_paths = {os.path.normcase(os.path.realpath(directory))}
        for item in self.folder_rows[1:]:
            extra_directory = item["variable"].get().strip()
            if not extra_directory:
                continue
            if not os.path.isdir(extra_directory):
                messagebox.showerror(
                    "Hiba", f"A kiválasztott további mappa nem létezik:\n{extra_directory}")
                return
            real_extra = os.path.realpath(extra_directory)
            normalized = os.path.normcase(real_extra)
            if normalized in used_paths:
                messagebox.showerror(
                    "Hiba", f"Ezt a mappát már hozzáadtad:\n{extra_directory}")
                return
            used_paths.add(normalized)

            mount_name = os.path.basename(os.path.normpath(real_extra))
            if not mount_name or mount_name in (".", "..") or "/" in mount_name or "\\" in mount_name:
                messagebox.showerror("Hiba", f"Nem használható mappanév URL-előtagként:\n{mount_name}")
                return
            if mount_name.casefold() in ("fajlok.html", "favicon.ico"):
                messagebox.showerror(
                    "Hiba", f"A mappanév ütközik egy fenntartott webes útvonallal: {mount_name}")
                return
            # A kezdő "_" opcionális a HTML-aliasban, ezért az ilyen
            # nevekből képzett aliasok sem ütközhetnek (Archive / _Archive).
            mount_alias = mount_name.lstrip("_").casefold()
            if any(existing.casefold() == mount_name.casefold()
                   or existing.lstrip("_").casefold() == mount_alias
                   for existing in mounts):
                messagebox.showerror(
                    "Hiba",
                    f"Két mappa neve azonos webes címet eredményez: {mount_name}\\n"
                    "Nevezd át az egyik mappát, vagy válassz másik mappát.")
                return
            mounts[mount_name] = real_extra

        try:
            handler = partial(Handler, directory=directory, mounts=mounts)
            self.server = ThreadingHTTPServer(("0.0.0.0", port), handler)
        except OSError as e:
            self.server = None
            log(f"Nem sikerült elindítani a szervert: {e}")
            messagebox.showerror(
                "Hiba", f"A szerver nem indítható (a port foglalt, vagy nincs jogosultság?):\n{e}")
            return

        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()

        log(f"Szerver elindítva, főmappa: {directory}")
        for mount_name, mount_directory in mounts.items():
            log(f"További megosztás: http://<IP>:{port}/{quote(mount_name, safe='')}/ -> {mount_directory}")
        log("Publikus IP lekérdezése...")
        threading.Thread(target=self._fetch_public_ip, args=(port,),
                         daemon=True).start()

        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.status.configure(text="● Fut", foreground=GREEN)
        self._update_tray_icon(True)

    def stop(self):
        if not self.server:
            return
        server, self.server = self.server, None
        self.btn_stop.configure(state="disabled")

        def _shutdown():
            server.shutdown()
            server.server_close()
            log("Szerver leállítva.")
            self.after(0, self._set_stopped)

        threading.Thread(target=_shutdown, daemon=True).start()

    def _set_stopped(self):
        self.btn_start.configure(state="normal")
        self.status.configure(text="● Leállítva", foreground=RED)
        self._update_tray_icon(False)

    def _on_close(self):
        if self.tray_icon:
            self.tray_icon.stop()
        if self.server:
            try:
                self.server.shutdown()
                self.server.server_close()
            except Exception:
                pass
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
