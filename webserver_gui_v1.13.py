"""
Egyszerű grafikus webszerver (Windows / Python 3.8+)

Funkciók:
  - helyi (LAN) és publikus IP-cím kijelzése
  - Start / Stop gomb
  - Windows rendszertálca-ikon a szerver állapotának jelzésére
  - konzol ablak a logokhoz
  - statikus HTML (és egyéb) fájlok kiszolgálása a kiválasztott mappából
    pl. https://<IP>:<port>/random.html
  - HTTPS (TLS 1.2+): saját cert.pem/key.pem, vagy automatikus önaláírt
    tanúsítvány; opcionális HTTP -> HTTPS átirányítás a 80-as porton
  - védelmek: biztonsági fejlécek, kérés- és hibakorlát IP-nként (ideiglenes,
    ismétlődéskor növekvő tiltás; támadási mintázatok azonnali tiltása), kapcsolatszám-korlát, időtúllépés, érzékeny fájlok elrejtése
  - opcionális jelszavas védelem: bejelentkezés nélkül semmilyen oldal, lista
    vagy fájl nem érhető el (kivéve a Let's Encrypt ellenőrzést)
  - ha a szerver publikus IP-címe megváltozik, mindenki automatikusan
    kijelentkezik (a munkamenet-kulcs újragenerálódik)

Exe készítése:
  py -m pip install -r requirements.txt   (pystray, Pillow, cryptography)
  py -m PyInstaller --onefile --noconsole --name Webszerver webserver_gui_v1.13.py

v1.13 – javítások:
  - a WordPress-szkennerek (wp-content, wp-json, wp-includes) azonnali tiltása
  - az elutasított tanúsítvány naplóüzenete megkülönbözteti az önaláírt és a
    megbízható tanúsítványt

v1.12 – biztonsági javítások:
  - rejtett elemek ellenőrzése a feloldott (valódi) útvonalon is (Windows 8.3
    rövid nevek, pl. GIT~1, ENV~1 nem kerülhetik meg)
  - HTML/SVG/XML fájlok megtekintése „sandbox” CSP-vel (nem futhat bennük szkript)
  - a statikus fájlokat a program maga szolgálja ki (nincs kétszeres URL-dekódolás)
  - ffprobe/kulcskocka-keresés párhuzamossági korláttal; IP-nkénti kapcsolat-,
    ZIP- és átkódolás-korlát
  - bejelentkezési próbálkozások korlátja a helyi hálózatról is
  - visszavonható munkamenetek (kijelentkezés érvényteleníti a sütit),
    „Mindenki kijelentkeztetése” gomb; kijelentkezés csak POST-tal, Origin-ellenőrzés
  - jelszófájl 0600, tanúsítványmappa 0700 jogosultsággal
  - lejátszási lista (HLS/concat) formátumú „videók” elutasítása (ffmpeg fájlolvasás ellen)
  - alapértelmezett megosztott mappa: <program>/www; jelszó nélküli indítás megerősítéssel
  - HTTP/1.1 keep-alive; Tk-hívások csak a fő szálból
"""

VERSION = "1.13"

import hashlib
import hmac
import html
import ipaddress
import io
import json
import math
import mimetypes
import os
import queue
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request
import zipfile
from collections import deque
from datetime import datetime, timedelta, timezone
from email.utils import formatdate, parsedate_to_datetime
from functools import partial
from http.server import (
    BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer)
from tkinter import filedialog, font as tkfont, messagebox, simpledialog, ttk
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

log_queue: "queue.Queue[str]" = queue.Queue(maxsize=5000)


def log(msg: str) -> None:
    try:
        log_queue.put_nowait(f"[{datetime.now():%H:%M:%S}] {msg}\n")
    except queue.Full:
        pass  # áradat esetén a memória ne nőjön korlátlanul


# ---- Biztonsági beállítások (szükség esetén itt módosíthatók) ----
MAX_CONNECTIONS = 100               # egyidejű kapcsolatok száma
MAX_CONNECTIONS_PER_IP = 16         # egyidejű kapcsolatok egy (nem helyi) IP-ről
MAX_ZIP_PER_IP = 1                  # párhuzamos ZIP-letöltés egy (nem helyi) IP-ről
MAX_TRANSCODE_PER_IP = 2            # párhuzamos átkódolás egy (nem helyi) IP-ről
MAX_LOGIN_FAILURES = 10             # hibás jelszó / 15 perc / IP (helyi hálózatra is)
LOGIN_FAILURE_WINDOW = 15 * 60
LOGIN_LOCK_SECONDS = 15 * 60
REQUEST_TIMEOUT = 20                # mp; lassú kliensek (slowloris) ellen
MAX_REQUESTS_PER_MINUTE = 600       # kérések/perc/publikus IP
MAX_ERRORS_PER_MINUTE = 10          # 403/404/TLS-hibák/perc/IP, efölött tiltás
BAN_SECONDS = 15 * 60               # első tiltás hossza
MAX_ERRORS_PER_HOUR = 20            # lassú szkennerek ellen: hibák/óra/IP, efölött tiltás
MAX_BAN_SECONDS = 6 * 60 * 60       # ismétlődő tiltásnál a tiltás legfeljebb ilyen hosszú
TRANSFER_TIMEOUT = 300              # mp; nagy letöltések közbeni szünetek tűrése
ZIP_STORED_EXTENSIONS = {            # már tömörített formátumok: nem érdemes újra tömöríteni
    ".zip", ".rar", ".7z", ".gz", ".bz2", ".xz", ".mp4", ".m4v", ".mkv", ".avi",
    ".mov", ".webm", ".wmv", ".mpg", ".mpeg", ".mp3", ".m4a", ".flac", ".ogg", ".opus",
    ".aac", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".pdf", ".docx",
    ".xlsx", ".pptx",
}
MAX_LOG_LINES = 2000                # a konzolon megtartott sorok
MAX_TREE_ENTRIES = 100000           # a fájlkezelő legfeljebb ennyi elemet listáz
MAX_TREE_DEPTH = 15                 # és legfeljebb ilyen mélyen

# Ezek soha nem szolgálhatók ki és nem jelennek meg a listában.
BLOCKED_EXTENSIONS = {
    ".py", ".pyw", ".pyc", ".spec",
    ".pem", ".key", ".crt", ".cer", ".pfx", ".p12", ".env",
}
BLOCKED_NAMES = {"folders.txt", "certs"}
# Böngészőben aktív tartalom (szkript futhat benne): megtekintéskor sandbox CSP-t kap.
ACTIVE_CONTENT_EXTENSIONS = {
    ".html", ".htm", ".xhtml", ".shtml", ".svg", ".svgz", ".xml", ".xsl",
    ".xslt", ".mht", ".mhtml",
}
SANDBOX_CSP = ("sandbox; default-src 'none'; img-src 'self' data:; "
               "media-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'")
# Ezek az ffmpeg-formátumok más (akár helyi) fájlokra hivatkozhatnak: nem
# játszhatók le, így egy álcázott lejátszási lista sem olvashat ki fájlokat.
UNSAFE_MEDIA_FORMATS = {
    "hls", "applehttp", "concat", "ffconcat", "dash", "webm_dash_manifest",
    "image2", "tee", "subfile", "data",
}
RESERVED_WINDOWS_NAMES = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10)),
}
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def clean_for_log(text: str, limit: int = 300) -> str:
    """Vezérlőkarakterek eltávolítása: a kérésből ne lehessen hamis logsort írni."""
    text = _CONTROL_CHARS.sub("?", str(text))
    return text if len(text) <= limit else text[:limit] + "…"


# A HTTP portra érkező HTTPS/TLS próbálkozások külön felismerése.
_TLS_PROBE_LOCK = threading.Lock()
_TLS_PROBE_LAST_LOGGED = {}
_TLS_PROBE_LOG_INTERVAL = 60.0


def is_tls_probe(handler) -> bool:
    """True, ha a HTTP kérés helyett TLS rekord érkezett a portra."""
    raw = getattr(handler, "raw_requestline", b"")
    if not isinstance(raw, (bytes, bytearray)) or len(raw) < 3:
        return False

    # TLS rekordok: ContentType 0x16 (Handshake), majd TLS major version 0x03.
    # A 0x80 prefix a régi SSLv2-kompatibilis ClientHello formátumot is lefedi.
    is_tls = (raw[0] == 0x16 and raw[1] == 0x03) or raw[0] == 0x80
    if not is_tls:
        return False

    ip = handler.client_address[0]
    now = time.monotonic()
    with _TLS_PROBE_LOCK:
        previous = _TLS_PROBE_LAST_LOGGED.get(ip, 0.0)
        if now - previous >= _TLS_PROBE_LOG_INTERVAL:
            _TLS_PROBE_LAST_LOGGED[ip] = now
            log(f"INFO {ip} - HTTPS/TLS kapcsolat érkezett a HTTP portra; "
                "a kérés elutasítva.")
        # Régi bejegyzések ritkítása.
        if len(_TLS_PROBE_LAST_LOGGED) > 2000:
            cutoff = now - _TLS_PROBE_LOG_INTERVAL * 2
            for address, timestamp in list(_TLS_PROBE_LAST_LOGGED.items()):
                if timestamp < cutoff:
                    del _TLS_PROBE_LAST_LOGGED[address]
    return True


# Egyértelmű támadási útvonalak (ismert router/IoT/CMS exploitok, útvonal-bejárás).
# FIGYELEM: csak az URL útvonal-részét vizsgáljuk, a query-t nem: a fájlkezelő
# a fájlneveket ott küldi (pl. ?action=view&item=Dal $(1).txt), azok szabályosak.
_EXPLOIT_PATH = re.compile(
    r"(?:^|/)(?:setup\.cgi|cgi-bin|boaform|hnap1|wp-admin|wp-content"
    r"|wp-includes|wp-json|wp-login\.php|xmlrpc\.php"
    r"|phpmyadmin|actuator|sdk/weblanguage|vendor/phpunit|\.env|\.git)(?:/|$)"
    r"|(?:^|/)\.\.(?:/|$)",
    re.IGNORECASE)


def is_exploit_request(path) -> bool:
    raw = str(path)[:2048].split("?", 1)[0].split("#", 1)[0]
    return bool(_EXPLOIT_PATH.search(raw) or _EXPLOIT_PATH.search(unquote(raw)))


def flag_exploit(handler) -> bool:
    """Támadási útvonal -> azonnali tiltás. True, ha az IP-t kizártuk.

    A fő kezelő csak akkor hívja, ha a kérés amúgy is hibával (403/404) végződött,
    így létező, kiszolgált tartalom soha nem válthat ki tiltást."""
    if not is_exploit_request(getattr(handler, "path", "")):
        return False
    ip = handler.client_address[0]
    if GUARD.ban(ip, "támadási mintázatú kérés"):
        log(f"BLOKKOLVA {ip} - {clean_for_log(handler.path, 120)}")
        return True
    return False  # helyi/kivételezett cím: nincs tiltás


_LOG_THROTTLE_LOCK = threading.Lock()
_LOG_THROTTLE = {}


def log_throttled(key, message, interval=60.0):
    """Azonos kulcsú üzenet legfeljebb percenként egyszer; jelzi a kihagyottak számát."""
    now = time.monotonic()
    with _LOG_THROTTLE_LOCK:
        last, skipped = _LOG_THROTTLE.get(key, (-interval, 0))
        if now - last < interval:
            _LOG_THROTTLE[key] = (last, skipped + 1)
            return
        _LOG_THROTTLE[key] = (now, 0)
        if len(_LOG_THROTTLE) > 2000:
            for k in [k for k, (t, _) in _LOG_THROTTLE.items()
                      if now - t > interval * 2]:
                del _LOG_THROTTLE[k]
    log(message + (f" (+{skipped} hasonló kihagyva)" if skipped else ""))


def _format_duration(seconds):
    return (f"{seconds // 3600} órára" if seconds >= 7200
            else f"{seconds // 60} percre")


class AbuseGuard:
    """IP-nkénti kérés- és hibaszámlálás, túllépés esetén ideiglenes tiltás.

    A tiltás hossza ismétlődő szabálysértésnél nő (15 perc, 1 óra, 4 óra, ...,
    legfeljebb 24 óra). A gyors (percenkénti) mellett lassú, óránkénti
    hibaszámlálás is van, így a ritkán próbálkozó szkennerek is kizárhatók.

    Helyi (privát/loopback) címekre nem vonatkozik, így a saját hálózat
    nem zárhatja ki magát.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._requests = {}
        self._errors = {}
        self._slow_errors = {}
        self._offences = {}      # ip -> (tiltások száma, utolsó tiltás ideje)
        self._banned = {}
        self._exempt_ips = set()

    def add_exempt(self, ip):
        """Kivétel a korlátozás alól (pl. a szerver saját publikus IP-je)."""
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            return
        with self._lock:
            self._exempt_ips.add(ip)
            self._banned.pop(ip, None)

    def remove_exempt(self, ip):
        """A korábbi publikus IP kivételének megszüntetése (az IP másé lehet)."""
        with self._lock:
            self._exempt_ips.discard(ip)

    def is_exempt(self, ip):
        return self._exempt(ip)

    def _exempt(self, ip):
        if ip in self._exempt_ips:
            return True
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return addr.is_private or addr.is_loopback or addr.is_link_local

    @staticmethod
    def _count(store, ip, now, window=60.0):
        events = store.setdefault(ip, deque())
        while events and now - events[0] > window:
            events.popleft()
        events.append(now)
        return len(events)

    def _prune(self, now):
        for store, window in ((self._requests, 60), (self._errors, 60),
                              (self._slow_errors, 3600)):
            if len(store) > 2000:
                for key in [k for k, v in store.items()
                            if not v or now - v[-1] > window]:
                    del store[key]
        if len(self._offences) > 2000:
            for key in [k for k, (_, t) in self._offences.items()
                        if now - t > MAX_BAN_SECONDS * 2]:
                del self._offences[key]
        for key in [k for k, until in self._banned.items() if until <= now]:
            del self._banned[key]

    def is_banned(self, ip):
        if self._exempt(ip):
            return False
        now = time.monotonic()
        with self._lock:
            until = self._banned.get(ip)
            if until is None:
                return False
            if until <= now:
                del self._banned[ip]
                return False
            return True

    def hit(self, ip):
        """Kérés számlálása; False, ha az IP túllépte a percenkénti korlátot."""
        if self._exempt(ip):
            return True
        now = time.monotonic()
        with self._lock:
            self._prune(now)
            return self._count(self._requests, ip, now) <= MAX_REQUESTS_PER_MINUTE

    def _ban_locked(self, ip, now):
        """Tiltás beállítása (a zár alatt hívandó); (másodperc, hányadik tiltás)."""
        count = self._offences.get(ip, (0, 0.0))[0] + 1
        self._offences[ip] = (count, now)
        seconds = min(BAN_SECONDS * 4 ** (count - 1), MAX_BAN_SECONDS)
        self._banned[ip] = now + seconds
        self._errors.pop(ip, None)
        self._slow_errors.pop(ip, None)
        return int(seconds), count

    def _log_ban(self, ip, reason, seconds, count):
        again = f" ({count}. tiltás)" if count > 1 else ""
        log(f"TILTÁS {ip} - {reason}, {_format_duration(seconds)} kizárva{again}.")

    def strike(self, ip, slow=True):
        """Hiba (403/404/TLS-hiba stb.) rögzítése; túl sok hiba -> tiltás.

        slow=False: csak a percenkénti számlálóba számít (pl. időtúllépés, amit a
        böngészők üres, előre megnyitott kapcsolatai is okozhatnak)."""
        if self._exempt(ip):
            return
        now = time.monotonic()
        result = None
        with self._lock:
            if ip in self._banned:
                return
            fast = self._count(self._errors, ip, now)
            slow = (self._count(self._slow_errors, ip, now, window=3600.0)
                    if slow else 0)
            if fast >= MAX_ERRORS_PER_MINUTE:
                result = ("túl sok hibás kérés percenként",
                          *self._ban_locked(ip, now))
            elif slow >= MAX_ERRORS_PER_HOUR:
                result = ("tartósan ismétlődő hibás kérések (lassú szkennelés)",
                          *self._ban_locked(ip, now))
        if result:
            self._log_ban(ip, *result)

    def ban(self, ip, reason):
        """Azonnali tiltás. False, ha az IP kivételezett (helyi/saját publikus)."""
        if self._exempt(ip):
            return False
        now = time.monotonic()
        with self._lock:
            if ip in self._banned:
                return True
            seconds, count = self._ban_locked(ip, now)
        self._log_ban(ip, reason, seconds, count)
        return True


GUARD = AbuseGuard()


class PerIpCounter:
    """Egyidejű erőforrás-használat IP-nként (kapcsolat, ZIP, átkódolás).

    Helyi/kivételezett címekre nem vonatkozik."""

    def __init__(self):
        self._lock = threading.Lock()
        self._active = {}

    def acquire(self, ip, limit):
        if GUARD.is_exempt(ip):
            return True
        with self._lock:
            count = self._active.get(ip, 0)
            if count >= limit:
                return False
            self._active[ip] = count + 1
            return True

    def release(self, ip):
        with self._lock:
            count = self._active.get(ip, 0) - 1
            if count > 0:
                self._active[ip] = count
            else:
                self._active.pop(ip, None)


ZIP_PER_IP = PerIpCounter()
TRANSCODE_PER_IP = PerIpCounter()


class LoginLimiter:
    """Hibás jelszavak IP-nként – a helyi hálózatra IS vonatkozik.

    Az AbuseGuard a helyi címeket nem tiltja (hogy a saját hálózat ne zárhassa
    ki magát), de a jelszópróbálgatást onnan is korlátozni kell: túl sok hiba
    után az adott IP egy ideig nem próbálkozhat (a többi oldal elérhető marad)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._failures = {}
        self._locked = {}

    def remaining_lock(self, ip):
        now = time.monotonic()
        with self._lock:
            until = self._locked.get(ip)
            if until is None:
                return 0
            if until <= now:
                del self._locked[ip]
                return 0
            return int(until - now) + 1

    def failure(self, ip):
        now = time.monotonic()
        with self._lock:
            if len(self._failures) > 2000:
                for key in [k for k, v in self._failures.items()
                            if not v or now - v[-1] > LOGIN_FAILURE_WINDOW]:
                    del self._failures[key]
                for key in [k for k, t in self._locked.items() if t <= now]:
                    del self._locked[key]
            events = self._failures.setdefault(ip, deque())
            while events and now - events[0] > LOGIN_FAILURE_WINDOW:
                events.popleft()
            events.append(now)
            if len(events) >= MAX_LOGIN_FAILURES:
                self._locked[ip] = now + LOGIN_LOCK_SECONDS
                events.clear()
                locked = True
            else:
                locked = False
        if locked:
            log(f"BELÉPÉS {ip} - túl sok hibás jelszó, a bejelentkezés "
                f"{LOGIN_LOCK_SECONDS // 60} percre letiltva erről a címről.")

    def success(self, ip):
        with self._lock:
            self._failures.pop(ip, None)


LOGIN_LIMIT = LoginLimiter()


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


FILE_MANAGER_HTML = r'''<!DOCTYPE html>
<html lang="hu">
<head>
<meta charset="utf-8">
<meta name="app" content="fajlkezelo">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fájlkezelő</title>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='16' fill='%231c3d74'/%3E%3Cpath d='M12 19a4 4 0 0 1 4-4h13l6 6h13a4 4 0 0 1 4 4v22a4 4 0 0 1-4 4H16a4 4 0 0 1-4-4z' fill='%23f8fbff'/%3E%3Cpath d='M12 28h40l-5 18a4 4 0 0 1-4 3H16a4 4 0 0 1-4-4z' fill='%238ab4ff'/%3E%3C/svg%3E">
<style>
:root{color-scheme:dark;--bg:#10151d;--panel:#171f2b;--line:#293547;--text:#e7edf6;--dim:#98a6ba;--accent:#82b4ff;--hover:#202c3c;--shadow:0 14px 38px rgba(0,0,0,.24)}
*{box-sizing:border-box}
body{min-height:100vh;margin:0;background:radial-gradient(ellipse at 50% -18%,#1b2b43 0,transparent 48%),var(--bg);color:var(--text);font:14px/1.5 "Segoe UI",system-ui,sans-serif}
main{max-width:1120px;margin:0 auto;padding:clamp(24px,5vw,56px) 20px 64px}
h1{font-size:clamp(25px,3vw,32px);line-height:1.2;letter-spacing:-.035em;font-weight:700;margin:0 0 24px}
.bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:18px;padding:14px;background:rgba(23,31,43,.88);border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow);backdrop-filter:blur(12px)}
.bar .grow{flex:1 1 280px}
input,select,button{min-height:40px;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:10px;padding:8px 13px;font:inherit;transition:border-color .18s,box-shadow .18s,background .18s}
input::placeholder{color:#8493a8}
input:focus,select:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(130,180,255,.17);outline:0}
button{cursor:pointer;font-weight:600}
button:hover{background:var(--hover);border-color:#435571}
button:focus-visible,a:focus-visible{outline:3px solid rgba(130,180,255,.45);outline-offset:2px}
#openAll{background:#1d3453;border-color:#304d73;color:#b8d5ff}
#openAll:hover{background:#264366}
#status{display:flex;align-items:center;color:var(--dim);font-size:13px;margin:0 2px 12px;min-height:20px}
.table{border:1px solid var(--line);border-radius:15px;background:var(--panel);overflow:hidden;box-shadow:var(--shadow)}
.row{display:grid;grid-template-columns:minmax(0,1fr) 160px 100px 175px 40px;gap:14px;align-items:center;min-height:48px;padding:8px 18px;color:var(--text);text-decoration:none;border-top:1px solid #242f3e;cursor:pointer;transition:background .15s}
.row:first-child{border-top:0}
.row:not(.head):hover{background:var(--hover)}
.head{min-height:42px;color:var(--dim);cursor:default;font-size:11px;font-weight:700;letter-spacing:.075em;text-transform:uppercase;background:#141b25}
.head:hover{background:#141b25}
.nm{display:flex;gap:9px;align-items:center;min-width:0}
.nm b{font-weight:550;overflow-wrap:anywhere}
.nm em{font-style:normal;color:var(--dim);font-size:12px;overflow-wrap:anywhere}
.car{width:14px;flex:none;color:#8292a8;font-size:10px;text-align:center}
.ico{flex:none;font-size:16px}
.c{color:var(--dim);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.r{text-align:right;font-variant-numeric:tabular-nums}
.msg{padding:24px 20px;color:var(--dim)}
.msg code{background:#222d3b;padding:2px 6px;border-radius:5px;color:var(--text)}
@media(max-width:700px){main{padding:28px 14px 40px}.bar{padding:11px;border-radius:13px;gap:8px}.bar .grow{flex-basis:100%}.row{grid-template-columns:minmax(0,1fr) 88px 34px;gap:8px;padding:8px 12px}.row .t,.row .d{display:none}.head{min-height:38px}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition:none!important}}
#player{position:fixed;inset:0;background:rgba(15,23,42,.88);backdrop-filter:blur(8px);display:none;flex-direction:column;align-items:center;justify-content:center;padding:16px;z-index:5}
#player.on{display:flex}
#player .top{width:100%;max-width:min(96vw,1600px);display:flex;justify-content:space-between;gap:12px;margin-bottom:12px;align-items:center;color:#fff}
#player .top button{background:rgba(23,31,43,.92);color:var(--text);border-color:var(--line);box-shadow:var(--shadow)}
#player .top button:hover{background:var(--hover);border-color:#435571}
#ptitle{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#stage{width:100%;max-width:min(96vw,1600px);display:flex;flex-direction:column;align-items:center}
#stage img{max-width:100%;max-height:82vh;background:#000;border-radius:12px;box-shadow:0 20px 60px rgba(0,0,0,.3)}
#stage video{width:100%;height:calc(100vh - 150px);max-height:none;object-fit:contain;background:#000;border-radius:12px;box-shadow:0 20px 60px rgba(0,0,0,.3)}
#stage audio{width:100%;max-width:600px}
#stage pre{width:100%;max-height:80vh;overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px;white-space:pre-wrap;margin:0;box-shadow:0 20px 60px rgba(0,0,0,.3)}
.nm a.fl{color:inherit;text-decoration:none}
.nm a.fl:hover b{color:var(--accent)}
.dlb{display:inline-block;color:var(--accent);text-decoration:none;font-size:15px;padding:4px 8px;border-radius:8px}
.dlb:hover{background:#2a3b52}
#where{color:var(--dim);margin:-14px 0 20px;overflow-wrap:anywhere}
#where a{color:var(--accent);text-decoration:none}
#where a:hover{text-decoration:underline}
.tp{position:relative;width:100%;display:flex;flex-direction:column;align-items:center;gap:10px}
.tp video{width:100%;height:calc(100vh - 150px);max-height:none;object-fit:contain;background:#000;border-radius:12px;box-shadow:0 20px 60px rgba(0,0,0,.3);cursor:pointer}
.tc{position:absolute;left:14px;right:14px;bottom:46px;display:flex;gap:10px;align-items:center;padding:10px 14px;color:#fff;font-variant-numeric:tabular-nums;background:rgba(15,21,29,.82);border:1px solid var(--line);border-radius:14px;backdrop-filter:blur(10px);transition:opacity .25s}
.tnote{transition:opacity .25s}
.tp.idle{cursor:none}
.tp.idle video{cursor:none}
.tp.idle .tc,.tp.idle .tnote{opacity:0;pointer-events:none}
.tc input[type=range]{min-height:24px;padding:0;border:0;background:transparent;accent-color:var(--accent)}
.tc .ts{flex:1;min-width:60px}
.tc .tv{width:90px}
.tc .tb,.tc select{min-height:34px;padding:4px 12px}
.tnote{color:#b9c6d8;font-size:12px;text-align:center}
.tp.fsm{position:fixed;inset:0;width:100vw;height:100vh;max-width:none;gap:0;background:#000;justify-content:center;z-index:10}
.tp.fsm video{width:100%;height:100%;border-radius:0;box-shadow:none}
.tp.fsm .tc{left:50%;right:auto;transform:translateX(-50%);bottom:28px;width:min(1100px,calc(100% - 48px))}
.tp.fsm .tnote{display:none}
</style>
</head>
<body>
<main>
  <h1>Fájlkezelő</h1>
  <div id="where"></div>
  <div class="bar">
    <input id="q" class="grow" type="search" placeholder="Keresés az összes mappában…" aria-label="Keresés">
    <select id="sort" aria-label="Rendezés">
      <option value="name">Név szerint</option>
      <option value="type">Típus szerint</option>
      <option value="size">Méret szerint</option>
      <option value="date">Dátum szerint</option>
    </select>
    <button id="openAll">Mind kinyit</button>
    <button id="closeAll">Mind becsuk</button>
  </div>
  <div id="status"></div>
  <div class="table" id="tbl"></div>
</main>

<div id="player" role="dialog" aria-modal="true">
  <div class="top"><span id="ptitle"></span><button id="close">Bezárás</button></div>
  <div id="stage"></div>
</div>

<script nonce="__NONCE__">
const $=id=>document.getElementById(id);
const CFG=__CFG__;
const PAGE=CFG.prefix+'/fajlok.html';
const TYPES={
 video:['Videó',['mp4','m4v','webm','mkv','mov','avi','wmv','flv','ogv','ts','mpg','mpeg'],'🎬'],
 audio:['Hang',['mp3','m4a','wav','flac','ogg','opus','aac','wma'],'🎵'],
 img:['Kép',['jpg','jpeg','png','gif','webp','bmp','svg','ico','tif','tiff','avif'],'🖼️'],
 sub:['Felirat',['srt','vtt','ass','sub'],'💬'],
 arc:['Tömörített',['zip','rar','7z','tar','gz','iso'],'🗜️'],
 doc:['Dokumentum',['pdf','doc','docx','xls','xlsx','ppt','pptx','odt','rtf','epub'],'📕'],
 txt:['Szöveg',['txt','md','log','nfo','csv','json','xml','ini','yml','yaml'],'📝'],
 code:['Kód',['html','htm','css','js','ts','py','php','cs','java','c','cpp','bat','ps1','sh'],'🧩'],
 exe:['Alkalmazás',['exe','msi','dll','apk'],'⚙️']
};
const PLAYABLE=['video','audio','img','txt'];
const DOWNLOAD_ONLY=['arc','exe','sub','file'];
const MAXROWS=2000;
const HIDE=['index.html','web.config','.htaccess','thumbs.db','desktop.ini'];
const ext=n=>n.includes('.')?n.split('.').pop().toLowerCase():'';
function kind(n){if(n.dir)return'dir';const e=ext(n.name);for(const k in TYPES)if(TYPES[k][1].includes(e))return k;return'file'}
const kname=n=>n.dir?'Mappa':kind(n)==='file'?(ext(n.name)?ext(n.name).toUpperCase()+'-fájl':'Fájl'):TYPES[kind(n)][0]+' ('+ext(n.name).toUpperCase()+')';
const kicon=n=>n.dir?'📁':kind(n)==='file'?'📄':TYPES[kind(n)][2];
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function fmt(b){if(b==null)return'';const u=['B','KB','MB','GB','TB'];let i=0;while(b>=1024&&i<4){b/=1024;i++}return(i?b.toFixed(b<10?1:0):b)+' '+u[i]}
const url=(act,rel)=>PAGE+'?action='+act+'&item='+encodeURIComponent(rel);
// A HTML-oldalak a saját címükön nyílnak meg (pl. /Games/game_wall.html): így a
// szkriptjeik futnak, és a relatív hivatkozásaik (a mappa többi fájlja) működnek.
// A ?action=view megtekintés sandboxolt (szkript nélküli), az csak más fájlokhoz kell.
const PAGE_EXT=['html','htm'];
const directUrl=rel=>CFG.prefix+'/'+rel.split('/').map(encodeURIComponent).join('/');
const openUrl=n=>PAGE_EXT.includes(ext(n.name))?directUrl(n.rel):url(DOWNLOAD_ONLY.includes(kind(n))?'download':'view',n.rel);
const dlUrl=n=>url(n.dir?'download_dir':'download',n.rel);

/* ---- fejléc: aktuális mappa és visszalépés ---- */
(function(){
  const w=$('where');
  if(!CFG.root){w.remove();return}
  const i=CFG.root.lastIndexOf('/');
  const parent=i<0?'':CFG.root.slice(0,i);
  w.innerHTML='<a href="'+esc(PAGE+(parent?'?path='+encodeURIComponent(parent):''))+'">⬆ Vissza a szülőmappába</a> · '+esc(CFG.root);
  document.title='Fájlkezelő – '+CFG.root;
})();

/* ---- a szerver adja a teljes fájlfát egyetlen kéréssel ---- */
const root={name:'',rel:CFG.root,dir:true,open:true,children:[],depth:-1,parent:null};
const byPath=new Map([['',root]]);
let folders=0,files=0,failed=null,loading=true,truncated=false;
async function load(){
  try{
    const res=await fetch(PAGE+'?action=tree&path='+encodeURIComponent(CFG.root),{cache:'no-store'});
    if(!res.ok)throw new Error('HTTP '+res.status);
    const data=await res.json();
    truncated=!!data.truncated;
    for(const [p,d,s,m] of data.items){
      const i=p.lastIndexOf('/');
      const par=byPath.get(i<0?'':p.slice(0,i));
      if(!par||HIDE.includes(p.slice(i+1).toLowerCase()))continue;
      const n={name:p.slice(i+1),rel:(CFG.root?CFG.root+'/':'')+p,dir:!!d,size:d?null:s,mtime:m||0,parent:par,depth:par.depth+1,open:false,children:d?[]:undefined};
      par.children.push(n);
      if(d){byPath.set(p,n);folders++}else files++;
    }
  }catch(e){failed=e}
  loading=false;status();render();
}
function status(){
  if(failed){$('status').textContent='';return}
  $('status').textContent=(loading?'Beolvasás… ':'Kész: ')+folders+' mappa, '+files+' fájl'+(truncated?' (a lista túl hosszú, csonkolva)':'');
}

/* ---- rendezés / megjelenítés ---- */
function cmp(a,b){
  if(a.dir!==b.dir)return a.dir?-1:1;
  const by=$('sort').value;
  let r=0;
  if(by==='type')r=ext(a.name).localeCompare(ext(b.name));
  else if(by==='size')r=(b.size||0)-(a.size||0);
  else if(by==='date')r=(b.mtime||0)-(a.mtime||0);
  return r||a.name.localeCompare(b.name,'hu',{numeric:true});
}
function flat(n,out){(n.children||[]).forEach(c=>{out.push(c);if(c.dir)flat(c,out)});return out}
function visible(n,out){[...(n.children||[])].sort(cmp).forEach(c=>{out.push(c);if(c.dir&&c.open)visible(c,out)});return out}
function relPath(n){const p=[];for(let x=n;x&&x!==root;x=x.parent)p.unshift(x.name);return p.join('/')}

function render(){
  const t=$('tbl');
  if(failed){
    t.innerHTML='<div class="msg">Nem sikerült beolvasni a mappát ('+esc(failed.message)+').</div>';
    $('status').textContent='';return;
  }
  const q=$('q').value.trim().toLowerCase();
  let rows=q?flat(root,[]).filter(n=>n.name.toLowerCase().includes(q)).sort(cmp):visible(root,[]);
  const total=rows.length;
  if(total>MAXROWS)rows=rows.slice(0,MAXROWS);
  const frag=document.createDocumentFragment();
  const h=document.createElement('div');h.className='row head';
  h.innerHTML='<span>Név</span><span class="t">Típus</span><span class="s r">Méret</span><span class="d">Módosítva</span><span></span>';
  frag.append(h);
  if(!rows.length)frag.append(Object.assign(document.createElement('div'),{className:'msg',textContent:loading?'Beolvasás…':q?'Nincs találat.':'Ez a mappa üres.'}));
  rows.forEach(n=>{
    const d=document.createElement('div');d.className='row';d._n=n;d.tabIndex=0;
    const pad=q?0:n.depth*20;
    const info=n.dir?n.children.length+' elem':fmt(n.size);
    const label=esc(n.name)+(n.dir?'/':'');
    const name=n.dir?'<b>'+label+'</b>':'<a class="fl" href="'+esc(openUrl(n))+'"><b>'+label+'</b></a>';
    d.innerHTML='<span class="nm" style="padding-left:'+pad+'px"><span class="car">'+(n.dir&&!q?(n.open?'▼':'▶'):'')+'</span><span class="ico">'+kicon(n)+'</span>'+name+(q&&n.parent!==root?'<em>'+esc(relPath(n.parent))+'</em>':'')+'</span>'+
      '<span class="c t">'+esc(kname(n))+'</span><span class="c s r">'+info+'</span><span class="c d">'+(n.mtime?new Date(n.mtime).toLocaleString('hu-HU'):'')+'</span>'+
      '<span class="c r"><a class="dlb" href="'+esc(dlUrl(n))+'" title="Letöltés'+(n.dir?' (ZIP)':'')+'" aria-label="Letöltés">⬇</a></span>';
    frag.append(d);
  });
  if(total>MAXROWS)frag.append(Object.assign(document.createElement('div'),{className:'msg',textContent:'Az első '+MAXROWS+' találat látható ('+total+' közül). Szűkítsd a keresést.'}));
  t.replaceChildren(frag);
}

function activate(n,e){
  const k=kind(n);
  if(n.dir){n.open=!n.open;render();return}
  if(PLAYABLE.includes(k)){if(e)e.preventDefault();play(n,k);return}
  if(e&&e.target.closest('a.fl'))return;   // a hivatkozás maga navigál
  location.href=openUrl(n);
}
$('tbl').addEventListener('click',e=>{
  const row=e.target.closest('.row');
  if(!row||!row._n||e.target.closest('.dlb'))return;
  activate(row._n,e);
});
$('tbl').addEventListener('keydown',e=>{
  if(e.key==='Enter'&&e.target.matches('.row')&&e.target._n)activate(e.target._n,e);
});
$('q').addEventListener('input',render);
$('sort').addEventListener('change',render);
$('openAll').onclick=()=>{flat(root,[]).forEach(n=>{if(n.dir)n.open=true});render()};
$('closeAll').onclick=()=>{flat(root,[]).forEach(n=>{if(n.dir)n.open=false});render()};

/* ---- lejátszó ---- */
const V_OK=['h264','vp8','vp9','av1'];
const A_OK=['aac','mp3','opus','vorbis','flac'];
let playToken=0,playerCleanup=null,fsChangeT=0;
const fsEl=()=>document.fullscreenElement||document.webkitFullscreenElement;
const fsExit=()=>{if(fsEl())(document.exitFullscreen||document.webkitExitFullscreen).call(document)};
['fullscreenchange','webkitfullscreenchange'].forEach(ev=>document.addEventListener(ev,()=>{fsChangeT=Date.now()}));
function fmtT(s){s=Math.max(0,Math.floor(s||0));const h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return(h?h+':'+String(m).padStart(2,'0'):m)+':'+String(x).padStart(2,'0')}
const dlLink=n=>'<a style="color:var(--accent)" href="'+esc(url('download',n.rel))+'" download>Letöltés</a>';

function play(n,k){
  if(playerCleanup){playerCleanup();playerCleanup=null}
  const st=$('stage');st.innerHTML='';$('ptitle').textContent=relPath(n);
  const token=++playToken;
  $('player').classList.add('on');$('close').focus();
  if(k==='video'){playVideo(n,token);return}
  const src=url('view',n.rel);
  let el;
  if(k==='img'){el=new Image();el.src=src}
  else if(k==='txt'){
    el=document.createElement('pre');el.textContent='Betöltés…';
    fetch(src).then(r=>r.text()).then(t=>el.textContent=t.slice(0,200000)).catch(()=>el.textContent='Nem olvasható.');
  }else{
    el=document.createElement('audio');
    el.controls=true;el.autoplay=true;el.preload='metadata';el.src=src;
    el.addEventListener('error',()=>st.insertAdjacentHTML('beforeend','<p class="msg">A böngésző nem tudja lejátszani ezt a formátumot. '+dlLink(n)+'</p>'));
  }
  st.append(el);
}

async function playVideo(n,token){
  const st=$('stage');
  let info=null;
  if(CFG.ffmpeg){
    st.innerHTML='<p class="msg" style="color:#fff">Fájl elemzése…</p>';
    try{const r=await fetch(url('probe',n.rel),{cache:'no-store'});if(r.ok)info=await r.json()}catch(e){}
    if(token!==playToken)return;   // közben bezárta vagy másik fájlt nyitott
  }
  let direct=true;
  if(info){
    const e=ext(n.name),a=info.audio[info.pref];
    const containerOk=['mp4','m4v','mov','webm'].includes(e)||(e==='mkv'&&!!document.createElement('video').canPlayType('video/x-matroska'));
    direct=containerOk&&V_OK.includes(info.vcodec)&&(!a||(info.pref===0&&A_OK.includes(a.codec)));
  }
  st.innerHTML='';
  direct?directPlayer(n,info):transcodePlayer(n,info);
}

function directPlayer(n,info){
  const st=$('stage');
  const el=document.createElement('video');
  el.controls=true;el.autoplay=true;el.preload='metadata';el.src=url('view',n.rel);
  const stem=n.name.replace(/\.[^.]+$/,'').toLowerCase();
  const vtt=(n.parent.children||[]).find(x=>!x.dir&&x.name.toLowerCase()===stem+'.vtt');
  if(vtt){const t=document.createElement('track');t.kind='subtitles';t.src=url('view',vtt.rel);t.default=true;t.label='Felirat';el.append(t)}
  el.addEventListener('error',()=>{if(el.getAttribute('src'))st.insertAdjacentHTML('beforeend','<p class="msg">A böngésző nem tudja lejátszani ezt a formátumot. '+dlLink(n)+'</p>')});
  if(!info){
    // Nincs ffmpeg: Chromiumban észrevehető, ha a hangot a böngésző nem tudja dekódolni.
    el.addEventListener('playing',()=>setTimeout(()=>{
      if('webkitAudioDecodedByteCount' in el&&!el.paused&&!el.muted&&el.currentTime>1&&el.webkitAudioDecodedByteCount===0&&!el._warned){
        el._warned=true;
        st.insertAdjacentHTML('beforeend','<p class="msg">Ennek a videónak a hangját a böngésző nem tudja lejátszani (valószínűleg AC3, E-AC3 vagy DTS hang). A szerver gépén telepített ffmpeg esetén a hang automatikusan átalakítva szólna. Addig: '+dlLink(n)+' és lejátszás pl. VLC-vel.</p>');
      }},3500),{once:true});
  }
  st.append(el);
}

function transcodePlayer(n,info){
  const st=$('stage');
  const wrap=document.createElement('div');wrap.className='tp';
  const v=document.createElement('video');v.autoplay=true;v.playsInline=true;
  const dur=info.duration||0;
  const bar=document.createElement('div');bar.className='tc';
  const pp=document.createElement('button');pp.className='tb';pp.textContent='⏸';pp.title='Lejátszás / szünet';
  const seek=document.createElement('input');seek.type='range';seek.className='ts';seek.min=0;seek.max=Math.max(1,Math.floor(dur));seek.step=1;seek.value=0;seek.setAttribute('aria-label','Pozíció');
  const tm=document.createElement('span');tm.textContent='0:00 / '+fmtT(dur);
  const vol=document.createElement('input');vol.type='range';vol.className='tv';vol.min=0;vol.max=1;vol.step=0.05;vol.value=1;vol.setAttribute('aria-label','Hangerő');
  const fs=document.createElement('button');fs.className='tb';fs.textContent='⛶';fs.title='Teljes képernyő';
  bar.append(pp,seek,tm,vol,fs);
  let audioIdx=info.pref,offset=0,dragging=false;
  if(info.audio.length>1){
    const sel=document.createElement('select');sel.setAttribute('aria-label','Hangsáv');
    info.audio.forEach((a,i)=>{const o=document.createElement('option');o.value=i;o.textContent=(a.lang||'?').toUpperCase()+' · '+a.codec.toUpperCase()+(a.ch?' · '+a.ch+' csat.':'')+(a.title?' · '+a.title:'');sel.append(o)});
    sel.value=info.pref;
    sel.addEventListener('change',()=>{audioIdx=+sel.value;load(offset+(v.currentTime||0))});
    bar.insertBefore(sel,vol);
  }
  const note=document.createElement('div');note.className='tnote';
  note.textContent='Átalakított adatfolyam (a hang AAC-re konvertálva). Ebben a módban nincs felirat.';
  let loadId=0;
  async function load(t){
    const my=++loadId;
    let at=Math.max(0,Math.min(Math.floor(t),Math.max(0,Math.floor(dur)-1)));
    // Másolt videónál a stream a kulcskockánál kezdődik: a szervertől kérjük a
    // tényleges indulási időt, hogy a kép, a hang és az időkijelzés egyezzen.
    if(at>0){
      try{const r=await fetch(url('keyframe',n.rel)+'&t='+at,{cache:'no-store'});
        if(r.ok){const j=await r.json();if(typeof j.t==='number'&&j.t>=0)at=j.t}}catch(e){}
      if(my!==loadId)return;   // közben újabb tekerés indult
    }
    offset=at;
    v.src=url('transcode',n.rel)+'&t='+at+'&a='+audioIdx;
    seek.value=Math.floor(at);
    v.play().catch(()=>{});
  }
  v.addEventListener('timeupdate',()=>{const t=offset+v.currentTime;tm.textContent=fmtT(t)+' / '+fmtT(dur);if(!dragging)seek.value=Math.floor(t)});
  seek.addEventListener('input',()=>{dragging=true;tm.textContent=fmtT(+seek.value)+' / '+fmtT(dur)});
  seek.addEventListener('change',()=>{dragging=false;load(+seek.value)});
  v.addEventListener('play',()=>{pp.textContent='⏸'});
  v.addEventListener('pause',()=>{pp.textContent='▶'});
  const toggle=()=>{v.paused?v.play().catch(()=>{}):v.pause()};
  pp.onclick=toggle;v.onclick=toggle;
  vol.addEventListener('input',()=>{v.volume=+vol.value});
  fs.onclick=()=>{fsEl()?fsExit():(wrap.requestFullscreen||wrap.webkitRequestFullscreen||(()=>{})).call(wrap)};
  // A vezérlőpanel automatikus elrejtése: 2 mp mozdulatlanság után eltűnik
  let idleT=0;
  const hideNow=()=>{if(!v.paused&&!v.ended&&!dragging)wrap.classList.add('idle')};
  const showUI=()=>{wrap.classList.remove('idle');clearTimeout(idleT);if(!v.paused&&!v.ended)idleT=setTimeout(hideNow,2000)};
  const keepUI=()=>{wrap.classList.remove('idle');clearTimeout(idleT)};
  ['mousemove','mousedown','touchstart'].forEach(ev=>wrap.addEventListener(ev,showUI,{passive:true}));
  v.addEventListener('play',showUI);v.addEventListener('playing',showUI);
  v.addEventListener('pause',keepUI);v.addEventListener('ended',keepUI);
  const onKey=e=>{
    if(!wrap.isConnected)return;
    if(e.code==='Space'||e.key===' '){
      const t=e.target,tg=t&&t.tagName;
      if(tg!=='SELECT'&&!(tg==='INPUT'&&t.type!=='range')){e.preventDefault();toggle()}
    }
    showUI();
  };
  const onKeyUp=e=>{if(wrap.isConnected&&(e.code==='Space'||e.key===' ')&&e.target&&e.target.tagName==='BUTTON')e.preventDefault()};
  const onFs=()=>{wrap.classList.toggle('fsm',fsEl()===wrap);showUI()};
  document.addEventListener('keydown',onKey);
  document.addEventListener('keyup',onKeyUp);
  document.addEventListener('fullscreenchange',onFs);
  document.addEventListener('webkitfullscreenchange',onFs);
  playerCleanup=()=>{
    clearTimeout(idleT);
    document.removeEventListener('keydown',onKey);
    document.removeEventListener('keyup',onKeyUp);
    document.removeEventListener('fullscreenchange',onFs);
    document.removeEventListener('webkitfullscreenchange',onFs);
  };
  v.addEventListener('error',()=>{if(v.getAttribute('src'))note.innerHTML='A videó átalakított lejátszása nem sikerült. '+dlLink(n)});
  wrap.append(v,bar,note);st.append(wrap);
  load(0);
}
function stop(){playToken++;if(playerCleanup){playerCleanup();playerCleanup=null}fsExit();const m=$('stage').querySelector('video,audio');if(m){m.pause();m.removeAttribute('src');m.load()}$('stage').innerHTML='';$('player').classList.remove('on')}
$('close').onclick=stop;
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('player').classList.contains('on')&&!fsEl()&&Date.now()-fsChangeT>400)stop()});

load();render();
</script>
</body>
</html>
'''


_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # Windows: ne villanjon konzolablak
_ffmpeg_cache = {}
_probe_cache = {}
_probe_lock = threading.Lock()
_probe_slots = threading.BoundedSemaphore(3)     # párhuzamos ffprobe-futtatások
_keyframe_slots = threading.BoundedSemaphore(2)  # párhuzamos kulcskocka-keresések
SUBPROCESS_SLOT_WAIT = 15                         # mp; ennyit vár szabad helyre

# Windows: a shutil.which ne az aktuális könyvtárban keresse először a programot.
os.environ.setdefault("NoDefaultCurrentDirectoryInExePath", "1")


def find_ffmpeg():
    """(ffmpeg_út, ffprobe_út); hiányzó elem None. A program mellett, a
    Webszerver\\ffmpeg mappában, vagy a PATH-on keresi."""
    now = time.monotonic()
    cached = _ffmpeg_cache.get("v")
    if cached and now - cached[0] < 30:
        return cached[1]
    suffix = ".exe" if sys.platform == "win32" else ""
    here = (os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
            else os.path.dirname(os.path.abspath(__file__)))
    folders = [here, os.path.join(os.path.dirname(cert_dir()), "ffmpeg")]

    def locate(name):
        for folder in folders:
            for sub in ("", "bin"):
                candidate = os.path.join(folder, sub, name + suffix)
                if os.path.isfile(candidate):
                    return candidate
        found = shutil.which(name)
        return os.path.abspath(found) if found else None

    result = (locate("ffmpeg"), locate("ffprobe"))
    _ffmpeg_cache["v"] = (now, result)
    return result


def ffmpeg_available() -> bool:
    ffmpeg, ffprobe = find_ffmpeg()
    return bool(ffmpeg and ffprobe)


def probe_media(path):
    """A videó adatai (hossz, kodekek, hangsávok) az ffprobe-ból; None, ha nem elérhető."""
    ffprobe = find_ffmpeg()[1]
    if not ffprobe:
        return None
    try:
        stat = os.stat(path)
    except OSError:
        return None
    key = (path, stat.st_mtime_ns, stat.st_size)
    with _probe_lock:
        cached = _probe_cache.get(key)
    if cached:
        return cached
    if not _probe_slots.acquire(timeout=SUBPROCESS_SLOT_WAIT):
        return None   # túl sok egyidejű elemzés
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-protocol_whitelist", "file",
             "-print_format", "json", "-show_streams", "-show_format", path],
            capture_output=True, timeout=30, creationflags=_NO_WINDOW)
        data = json.loads(result.stdout.decode("utf-8", "replace") or "{}")
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    finally:
        _probe_slots.release()
    format_names = {
        name.strip().lower() for name in
        str((data.get("format") or {}).get("format_name") or "").split(",")}
    if format_names & UNSAFE_MEDIA_FORMATS:
        # Lejátszási lista / hivatkozó formátum: más fájlokat olvasna be.
        log_throttled(("unsafe-media", path),
                      f"Figyelem: nem lejátszható (hivatkozó) médiaformátum: "
                      f"{clean_for_log(os.path.basename(path), 120)}")
        return None
    streams = data.get("streams") or []
    video = next((x for x in streams if x.get("codec_type") == "video"
                  and not (x.get("disposition") or {}).get("attached_pic")), None)
    if video is None:
        return None
    audio = []
    for stream in (x for x in streams if x.get("codec_type") == "audio"):
        tags = stream.get("tags") or {}
        audio.append({
            "i": len(audio),
            "codec": str(stream.get("codec_name") or ""),
            "lang": str(tags.get("language") or "").lower()[:8],
            "ch": int(stream.get("channels") or 0),
            "title": str(tags.get("title") or "")[:60],
            "default": bool((stream.get("disposition") or {}).get("default")),
        })
    pref = next((a["i"] for a in audio if a["lang"] in ("hun", "hu")), None)
    if pref is None:
        pref = next((a["i"] for a in audio if a["default"]), 0)
    try:
        duration = float((data.get("format") or {}).get("duration")
                         or video.get("duration") or 0)
    except (TypeError, ValueError):
        duration = 0.0
    info = {
        "duration": duration,
        "vcodec": str(video.get("codec_name") or ""),
        "pix_fmt": str(video.get("pix_fmt") or ""),
        "audio": audio,
        "pref": pref,
    }
    with _probe_lock:
        if len(_probe_cache) > 200:
            _probe_cache.clear()
        _probe_cache[key] = info
    return info


# Az ffmpeg a pontosan egy kulcskocka időpontjára kért -ss-nél gyakran az ELŐZŐ
# kulcskockára ugrik (a B-képkockák miatti időbélyeg-eltolás miatt, kb. 0,2 mp-ig).
# A ráhagyással pontosan a kért kulcskockán landol; a -noaccurate_seek miatt a hang
# is onnan indul, így a ráhagyás nem okoz hanghiányt.
KEYFRAME_SEEK_MARGIN = 0.5


def ffmpeg_seek_time(keyframe):
    return keyframe + KEYFRAME_SEEK_MARGIN if keyframe > 0 else 0.0


def parse_start_time(value):
    """A kért kezdőidő másodpercben (>= 0, véges szám); None, ha érvénytelen.

    A float() az "inf" és "nan" szöveget is elfogadná: ezek az ffmpeg-nek
    hibás paramétert, a JSON-válaszban pedig érvénytelen értéket adnának."""
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return max(0.0, number)


def uses_video_copy(info):
    """True, ha a videó átalakítás nélkül másolódik (a böngésző közvetlenül tudja)."""
    return info["vcodec"] == "h264" and info.get("pix_fmt") in ("yuv420p", "yuvj420p")


def find_keyframe_before(path, t):
    """A t időpontnál nem későbbi legközelebbi videó-kulcskocka ideje másodpercben.

    Másolt videónál az ffmpeg csak kulcskockától tud indulni, a (mindig újrakódolt)
    hang viszont a pontosan kért időponttól: a kettő között a különbség a stream
    elején hanghiányként/csúszásként jelentkezik. Ha az indulási időt a
    kulcskockára igazítjuk, a kép és a hang ugyanabból a pontból indul.
    Hiba esetén (vagy ha túl sok keresés fut egyszerre) t-t adja vissza."""
    ffprobe = find_ffmpeg()[1]
    if not ffprobe or not math.isfinite(t) or t <= 0:
        return max(0.0, t) if math.isfinite(t) else 0.0
    if not _keyframe_slots.acquire(timeout=SUBPROCESS_SLOT_WAIT):
        return t
    try:
        return _find_keyframe_before_locked(ffprobe, path, t)
    finally:
        _keyframe_slots.release()


def _find_keyframe_before_locked(ffprobe, path, t):
    for window in (60.0, 600.0):
        begin = max(0.0, t - window)
        try:
            result = subprocess.run(
                [ffprobe, "-v", "error", "-protocol_whitelist", "file",
                 "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags",
                 "-of", "csv=p=0", "-read_intervals", f"{begin:.3f}%{t + 0.05:.3f}",
                 path],
                capture_output=True, timeout=30, creationflags=_NO_WINDOW)
        except (OSError, subprocess.SubprocessError):
            return t
        best = None
        for line in result.stdout.decode("utf-8", "replace").splitlines():
            parts = line.strip().split(",")
            if len(parts) >= 2 and parts[1].startswith("K"):
                try:
                    pts = float(parts[0])
                except ValueError:
                    continue
                if pts <= t + 0.05 and (best is None or pts > best):
                    best = pts
        if best is not None:
            return best
        if begin == 0.0:
            break
    return t


def build_transcode_command(ffmpeg, path, info, start, audio_index):
    """ffmpeg-parancs: tördelt MP4 a kimeneten; a hang mindig AAC (sztereó), a videó
    másolódik, ha a böngésző közvetlenül tudja (H.264 8 bites), különben H.264-re kódolódik."""
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin"]
    if start > 0:
        if uses_video_copy(info):
            # Másolt videó a kulcskockánál kezd; a hangot sem vágjuk pontosan a kért
            # időpontra, hogy a kép és a hang ugyanabból a pontból induljon.
            cmd += ["-noaccurate_seek"]
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-protocol_whitelist", "file", "-i", path, "-map", "0:v:0"]
    if info["audio"]:
        cmd += ["-map", f"0:a:{audio_index}"]
    if uses_video_copy(info):
        cmd += ["-c:v", "copy"]
    else:
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-vf", "scale='min(1920,iw)':-2"]
    if info["audio"]:
        # aresample: a hangot az időbélyegekhez igazítja (hézagok, késleltetett hangsáv),
        # és 0-tól indítja, hogy ne csússzon el a képhez képest hosszabb lejátszás alatt sem.
        cmd += ["-c:a", "aac", "-b:a", "192k", "-ac", "2",
                "-af", "aresample=async=1:first_pts=0"]
    cmd += ["-sn", "-dn", "-max_muxing_queue_size", "1024",
            "-movflags", "frag_keyframe+empty_moov+default_base_moof",
            "-f", "mp4", "pipe:1"]
    return cmd


class _ChunkedZipWriter(io.RawIOBase):
    """Nem visszatekerhető ZIP-kimenet, HTTP „chunked” kódolással a kliens felé.

    Így a ZIP menet közben készül: nincs méretkorlát, nincs ideiglenes fájl,
    és a letöltés azonnal elindul.
    """

    BUFFER = 256 * 1024

    def __init__(self, wfile):
        super().__init__()
        self._wfile = wfile
        self._buffer = bytearray()
        self._position = 0

    def writable(self):
        return True

    def seekable(self):
        return False

    def tell(self):
        return self._position

    def write(self, data):
        data = bytes(data)
        self._buffer += data
        self._position += len(data)
        if len(self._buffer) >= self.BUFFER:
            self._emit()
        return len(data)

    def _emit(self):
        if self._buffer:
            self._wfile.write(b"%x\r\n" % len(self._buffer) + bytes(self._buffer) + b"\r\n")
            self._buffer.clear()

    def finish(self):
        self._emit()
        self._wfile.write(b"0\r\n\r\n")


def format_bytes(size):
    units = ["B", "KB", "MB", "GB", "TB"]
    value, index = float(size), 0
    while value >= 1024 and index < 4:
        value /= 1024
        index += 1
    return f"{value:.1f} {units[index]}" if index else f"{int(value)} B"


class _LimitedFile:
    """Egy fájl első `remaining` bájtját adja vissza (Range-kérésekhez)."""

    def __init__(self, file_obj, remaining):
        self._file = file_obj
        self._remaining = remaining

    def read(self, size=-1):
        if self._remaining <= 0:
            return b""
        if size is None or size < 0 or size > self._remaining:
            size = self._remaining
        data = self._file.read(size)
        self._remaining -= len(data)
        return data

    def close(self):
        self._file.close()


def parse_byte_range(header, size):
    """None: nincs/figyelmen kívül hagyott Range; "bad": kielégíthetetlen;
    különben (kezdet, vég) – egyetlen bájttartomány támogatott."""
    if not header or size <= 0:
        return None
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
    if not match or not (match.group(1) or match.group(2)):
        return None
    if match.group(1):
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else size - 1
    else:
        start = max(size - int(match.group(2)), 0)
        end = size - 1
    end = min(end, size - 1)
    if start >= size or start > end:
        return "bad"
    return start, end


class Handler(SimpleHTTPRequestHandler):
    """
    A fő webgyökér mellett további mappák is publikálhatók saját URL-előtaggal.
    Például a "Képek" nevű mappa a /Képek/ útvonalon érhető el.
    """

    timeout = REQUEST_TIMEOUT          # lassú kliensek ellen
    server_version = "Webszerver"      # ne áruljuk el a Python-verziót
    sys_version = ""
    # HTTP/1.1: egy kapcsolaton több kérés (kevesebb TLS-kézfogás). Minden
    # válasz Content-Length-et vagy „Connection: close”-t küld.
    protocol_version = "HTTP/1.1"
    zip_slots = threading.BoundedSemaphore(4)  # párhuzamos ZIP-letöltések
    transcode_slots = threading.BoundedSemaphore(3)  # párhuzamos átalakított videók
    tree_slots = threading.BoundedSemaphore(2)  # párhuzamos fájlfa-olvasások
    _tree_cache = {}
    _tree_lock = threading.Lock()

    def __init__(self, *args, mounts=None, hsts=False, **kwargs):
        self.mounts = mounts or {}
        self._hsts = hsts
        self._mount_prefix = ""
        self._base_directory = os.fspath(kwargs.get("directory") or os.getcwd())
        self._handled = 0          # ezen a kapcsolaton kiszolgált kérések
        self._idle = False
        self._quiet_error = False  # True: a következő hiba nem számít támadásnak
        super().__init__(*args, **kwargs)

    def handle_one_request(self):
        # Keep-alive mellett minden kérés tiszta állapotból indul: a további
        # megosztott mappa ne „ragadjon” rá a következő kérésre, és egy korábbi
        # letöltés hosszú időkorlátja se maradjon érvényben.
        self.directory = self._base_directory
        self._mount_prefix = ""
        self._quiet_error = False
        self._idle = self._handled > 0
        try:
            self.connection.settimeout(self.timeout)
        except OSError:
            pass
        super().handle_one_request()
        self._handled += 1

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
        for part in parts:
            # Windows-specifikus trükkök: alternatív adatfolyam (fájl:ADS),
            # eszköznevek (CON, NUL...), záró pont/szóköz, vezérlőkarakterek.
            if (part == ".." or ":" in part or _CONTROL_CHARS.search(part)
                    or part.endswith((".", " "))
                    or part.split(".")[0].casefold() in RESERVED_WINDOWS_NAMES):
                raise FileNotFoundError("Érvénytelen útvonal-összetevő.")
        candidate = os.path.realpath(os.path.join(root, *parts))
        if not self._inside_root(candidate):
            raise PermissionError("A kért útvonal kívül esik a megosztott mappán.")

        # Rejtett útvonal-összetevő közvetlen URL-lel se legyen elérhető.
        probe = root
        for part in parts:
            probe = os.path.join(probe, part)
            if os.path.lexists(probe) and self._is_hidden(probe, part):
                raise FileNotFoundError("Rejtett elem.")

        # A feloldott (valódi) útvonal minden elemét is ellenőrizzük: Windowson
        # egy rejtett elem rövid (8.3) néven is megnyitható (pl. .git -> GIT~1,
        # folders.txt -> FOLDER~1.TXT), a realpath viszont a valódi nevet adja.
        if not self._resolved_path_visible(candidate):
            raise FileNotFoundError("Rejtett elem.")

        return candidate

    def _resolved_path_visible(self, resolved):
        """True, ha a gyökéren belüli, feloldott útvonal egyik eleme sem rejtett."""
        root = self._root()
        try:
            rel = os.path.relpath(resolved, root)
        except ValueError:
            return False
        if rel == ".":
            return True
        if rel == ".." or rel.startswith(".." + os.sep):
            return False
        probe = root
        for part in rel.split(os.sep):
            probe = os.path.join(probe, part)
            if self._is_hidden(probe, part):
                return False
        return True

    @staticmethod
    def _is_hidden(path, name=None):
        """Ponttal kezdődő és Windows rejtett attribútumú elemek felismerése."""
        name = name if name is not None else os.path.basename(path)
        lowered = name.casefold()
        if (name.startswith(".") or lowered in BLOCKED_NAMES
                or os.path.splitext(lowered)[1] in BLOCKED_EXTENSIONS):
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
        if GUARD.is_banned(self.client_address[0]):
            self.close_connection = True   # nyitva maradt kapcsolaton se
            return None
        if not GUARD.hit(self.client_address[0]):
            self.send_response(429)
            self.send_header("Retry-After", "60")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None

        acme = read_acme_token(self.path)
        if acme is not None:  # Let's Encrypt ellenőrző fájl (nyilvános, Referer nélkül)
            if not acme:
                self.send_error(404, "Not found.")
                return None
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(acme)))
            self.end_headers()
            return io.BytesIO(acme)

        if urlsplit(self.path).path == LOGOUT_PATH:
            # GET-tel csak egy megerősítő űrlap jelenik meg: a kijelentkezés
            # POST-kérés, így idegen oldal nem jelentkeztethet ki (CSRF).
            if AUTH.enabled and self._authenticated():
                return self._send_simple_page(LOGOUT_HTML.replace(
                    "__ACTION__", LOGOUT_PATH))
            return self._redirect_see_other("/")

        if AUTH.enabled and not self._authenticated():
            return self._auth_required()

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
            elif len(path_parts) == 1:
                # /Filmek -> /Filmek/ (különben az index.html relatív hivatkozásai
                # a szülő útvonalhoz képest töltődnének be)
                return self._redirect_see_other(
                    self._mount_prefix + "/"
                    + (("?" + parsed.query) if parsed.query else ""), status=301)
            else:
                # Az url_path már dekódolt: a fájlokat a program maga szolgálja
                # ki, nem kerül újra dekódolásra (v1.11-ben ez kettős dekódolás volt).
                url_path = "/" + path_parts[1]

        # A fájlkezelő virtuális végpont: nincs szükség fizikai fajlok.html-re.
        if url_path.rstrip("/").casefold() == "/fajlok.html":
            action = query.get("action", [""])[0]
            item = query.get("item", [""])[0]
            folder = query.get("path", [""])[0]

            if action in ("view", "download"):
                return self._send_file(item, attachment=(action == "download"))
            if action == "download_dir":
                return self._send_directory_zip(item)
            if action == "tree":
                return self._send_tree(folder)
            if action == "probe":
                return self._send_probe(item)
            if action == "keyframe":
                return self._send_keyframe(item, query.get("t", [""])[0])
            if action == "transcode":
                return self._send_transcode(
                    item, query.get("t", [""])[0], query.get("a", [""])[0])
            return self._directory_page(folder)

        # A böngészők automatikus favicon-kérését külön kezeljük.
        # Ha van saját favicon.ico a webgyökérben, azt kiszolgáljuk;
        # ha nincs, 204-es üres választ adunk (nem keletkezik 403-as hiba).
        if url_path == "/favicon.ico":
            favicon_path = os.path.realpath(
                os.path.join(self._root(), "favicon.ico"))
            if (os.path.isfile(favicon_path)
                    and self._inside_root(favicon_path)
                    and self._resolved_path_visible(favicon_path)):
                return self._send_resolved(favicon_path)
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

        # A fájlokat a program maga szolgálja ki a már ellenőrzött útvonalról
        # (nem a SimpleHTTPRequestHandler saját, eltérő útvonal-feloldásával).
        root = self._root()
        if os.path.isdir(target):
            if target == root:
                for name in ("index.html", "index.htm"):
                    index = os.path.realpath(os.path.join(root, name))
                    if (os.path.isfile(index) and self._inside_root(index)
                            and self._resolved_path_visible(index)):
                        return self._send_resolved(index, allow_active=True)
                self.send_error(404, "No index.html in the shared folder.")
                return None
            self.send_error(403, "Directories are available only via fajlok.html.")
            return None

        if os.path.isfile(target):
            extension = os.path.splitext(target)[1].lower()

            # A HTML-oldalakhoz tartozó erőforrásokat (képek, CSS, JavaScript,
            # betűtípusok, médiafájlok, JSON/adatfájlok stb.) a böngésző
            # ugyanarról a szerverről töltheti be. Közvetlen, hivatkozó oldal
            # nélküli fájlkérések továbbra is tiltottak.
            # FIGYELEM: a Referer a kliens által küldött fejléc, nem
            # hozzáférés-védelem – csak a közvetlen „hotlinkelést” nehezíti. A
            # valódi védelem a jelszó és a rejtett fájlok szűrése.
            if extension in (".html", ".htm"):
                return self._send_resolved(target, allow_active=True)

            if self._is_same_origin_reference():
                return self._send_resolved(target)

            # Hivatkozó oldal nélküli kérés (pl. Referer-t nem küldő böngésző):
            # nem támadás, ezért nem számít bele a tiltási küszöbbe.
            self._quiet_error = True

        self.send_error(403, "This file is available only through fajlok.html or a same-site page.")
        return None

    def _redirect_see_other(self, location, status=303, cookie=None):
        self.send_response(status)
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return None

    def _send_simple_page(self, page, status=200):
        content = page.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
            "base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        return io.BytesIO(content)

    def _send_resolved(self, path, attachment=None, allow_active=False):
        """Egy már ellenőrzött, feloldott fájl kiszolgálása (Range, 304 támogatással).

        attachment: None = nincs Content-Disposition, True/False = attachment/inline.
        allow_active: False esetén a HTML/SVG/XML fájlok „sandbox” CSP-t kapnak,
        így bennük szkript nem futhat a szerver nevében (tárolt XSS ellen)."""
        try:
            file_obj = open(path, "rb")
            stat = os.fstat(file_obj.fileno())
        except OSError:
            self.send_error(404, "File cannot be read.")
            return None
        size = stat.st_size
        last_modified = formatdate(stat.st_mtime, usegmt=True)
        extension = os.path.splitext(path)[1].lower()

        def common_headers():
            self.send_header("Last-Modified", last_modified)
            if extension in ACTIVE_CONTENT_EXTENSIONS and not allow_active:
                self.send_header("Content-Security-Policy", SANDBOX_CSP)

        range_header = self.headers.get("Range")
        since = self.headers.get("If-Modified-Since")
        if since and not range_header and "If-None-Match" not in self.headers:
            try:
                since_dt = parsedate_to_datetime(since)
                if since_dt.tzinfo is None:
                    since_dt = since_dt.replace(tzinfo=timezone.utc)
                if int(stat.st_mtime) <= since_dt.timestamp():
                    file_obj.close()
                    self.send_response(304)
                    common_headers()
                    self.end_headers()
                    return None
            except (TypeError, ValueError, IndexError, OverflowError):
                pass

        byte_range = parse_byte_range(range_header, size)
        if byte_range == "bad":
            file_obj.close()
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None

        body = file_obj
        if byte_range:
            start, end = byte_range
            length = end - start + 1
            file_obj.seek(start)
            body = _LimitedFile(file_obj, length)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            length = size
            self.send_response(200)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        common_headers()
        if attachment is not None:
            disposition = "attachment" if attachment else "inline"
            self.send_header(
                "Content-Disposition",
                f"{disposition}; filename*=UTF-8''"
                f"{quote(os.path.basename(path), safe='')}")
        self.end_headers()
        if self.command != "HEAD":
            self.connection.settimeout(TRANSFER_TIMEOUT)
        return body

    # ---------- Jelszavas védelem ----------
    def _cookie_name(self):
        # A __Host- előtagú sütit a böngésző csak HTTPS-en, Path=/ mellett,
        # domain nélkül fogadja el, így aldomainről sem írható felül.
        return "__Host-wsid" if self._scheme() == "https" else "wsid"

    def _session_cookie(self, value, max_age):
        cookie = (f"{self._cookie_name()}={value}; Path=/; Max-Age={max_age}; "
                  "HttpOnly; SameSite=Lax")
        if self._scheme() == "https":
            cookie += "; Secure"
        return cookie

    def _session_token(self):
        """A kérés érvényes munkamenet-tokenje, vagy None."""
        name = self._cookie_name()
        for header in self.headers.get_all("Cookie") or []:
            for part in header.split(";"):
                key, _, value = part.strip().partition("=")
                if key == name and AUTH.check_token(value.strip()):
                    return value.strip()
        return None

    def _authenticated(self):
        return self._session_token() is not None

    def _cross_site_request(self):
        """True, ha a POST egy idegen oldalról érkezik (CSRF elleni védelem)."""
        site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if site and site not in ("same-origin", "none"):
            return True
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return False      # régi böngésző: a SameSite=Lax süti így is véd
        if origin == "null":
            return True
        try:
            parts = urlsplit(origin)
        except ValueError:
            return True
        host = (self.headers.get("Host") or "").strip()
        return (parts.scheme != self._scheme()
                or parts.netloc.casefold() != host.casefold())

    @staticmethod
    def _safe_next(target):
        """Csak saját, relatív útvonalra irányítunk vissza (nincs open redirect)."""
        target = _CONTROL_CHARS.sub("", str(target or ""))[:2048]
        if (not target.startswith("/") or target.startswith("//")
                or "\\" in target or target.startswith((LOGIN_PATH, LOGOUT_PATH))):
            return "/"
        return target

    def _send_login_page(self, next_path, error=False, status=401):
        if error is True:
            message = '<p class="err">Hibás jelszó.</p>'
        elif error:
            message = f'<p class="err">{html.escape(str(error))}</p>'
        else:
            message = ""
        content = (LOGIN_HTML.replace("__ACTION__", LOGIN_PATH)
                   .replace("__NEXT__", html.escape(self._safe_next(next_path), quote=True))
                   .replace("__ERROR__", message)).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
            "base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        return io.BytesIO(content)

    def _auth_required(self):
        """Bejelentkezés nélküli kérés: semmi nem érhető el a belépőoldalon kívül."""
        path = urlsplit(self.path).path
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return None
        if path == "/robots.txt":
            content = b"User-agent: *\nDisallow: /\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            return io.BytesIO(content)
        if is_exploit_request(self.path):
            # Támadási mintázat: hiba + tiltás, mint jelszó nélkül.
            self.send_error(403, "Forbidden.")
            return None
        return self._send_login_page(self.path)

    def do_POST(self):
        ip = self.client_address[0]
        if GUARD.is_banned(ip):
            self.close_connection = True
            return
        path = urlsplit(self.path).path
        if path not in (LOGIN_PATH, LOGOUT_PATH) or (
                path == LOGIN_PATH and not AUTH.enabled):
            self.send_error(501, f"Unsupported method ({self.command!r})")
            return
        if not GUARD.hit(ip):
            self.send_error(429, "Too many requests.")
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if not 0 <= length <= 4096:
            self.send_error(400, "Bad request.")
            return
        body_bytes = self.rfile.read(length)
        if self._cross_site_request():
            log(f"FIGYELEM {ip} - idegen oldalról érkező POST elutasítva ({path}).")
            self.send_error(403, "Cross-site request refused.")
            return

        if path == LOGOUT_PATH:
            token = self._session_token()
            if token:
                AUTH.revoke(token)   # a süti máshol (pl. ellopva) sem használható
                log(f"KIJELENTKEZÉS {ip}")
            self._redirect_see_other("/", cookie=self._session_cookie("", 0))
            return

        form = parse_qs(body_bytes.decode("utf-8", "replace"))
        password = form.get("jelszo", [""])[0]
        next_path = self._safe_next(form.get("next", ["/"])[0])

        locked = LOGIN_LIMIT.remaining_lock(ip)
        if locked:
            self._write_body(self._send_login_page(
                next_path, status=429,
                error=f"Túl sok hibás próbálkozás. Próbáld újra "
                      f"{max(1, locked // 60)} perc múlva."))
            return

        if not AUTH.login_slots.acquire(timeout=10):
            self.send_error(503, "Server busy, try again.")
            return
        try:
            ok = AUTH.verify(password)
        finally:
            AUTH.login_slots.release()

        if ok:
            LOGIN_LIMIT.success(ip)
            log(f"BELÉPÉS {ip} - sikeres bejelentkezés.")
            self._redirect_see_other(next_path, cookie=self._session_cookie(
                AUTH.make_token(), AUTH_SESSION_DAYS * 86400))
            return
        log(f"BELÉPÉS {ip} - hibás jelszó.")
        LOGIN_LIMIT.failure(ip)   # a helyi hálózatra is vonatkozik
        GUARD.strike(ip)          # sok hibás próbálkozás -> tiltás (nem helyi IP)
        self._write_body(self._send_login_page(next_path, error=True))

    def _write_body(self, body):
        if body is None:
            return
        try:
            shutil.copyfileobj(body, self.wfile)
        finally:
            body.close()

    def _scheme(self):
        return "https" if isinstance(self.connection, ssl.SSLSocket) else "http"

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "same-origin")
        # HSTS csak megbízható (nem önaláírt) tanúsítvánnyal: önaláírttal a
        # böngésző nem engedné a figyelmeztetés átlépését.
        if ((self._hsts or getattr(self.server, "hsts", False))
                and self._scheme() == "https"):
            self.send_header("Strict-Transport-Security", "max-age=15552000")
        super().end_headers()

    def _is_same_origin_reference(self):
        """Csak azonos szerverről érkező oldal/erőforrás kérés tölthet be mellékfájlt."""
        referer = self.headers.get("Referer")
        host = self.headers.get("Host")
        if not referer or not host:
            return False

        try:
            referer_parts = urlsplit(referer)
            return (
                referer_parts.scheme == self._scheme()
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
        if (not attachment
                and os.path.splitext(path)[1].lower() in (".html", ".htm")):
            # HTML-oldal megtekintése: átirányítás a saját címére (pl.
            # /Games/game_wall.html). Ott teljes weboldalként fut (szkriptek,
            # külső betűtípusok), és a relatív hivatkozásai is a saját mappájára
            # mutatnak. Így a régi ?action=view könyvjelzők is működnek.
            rel = os.path.relpath(path, self._root())
            location = (getattr(self, "_mount_prefix", "") + "/"
                        + "/".join(quote(part, safe="")
                                   for part in rel.split(os.sep)))
            return self._redirect_see_other(location, status=302)
        # A megtekintett HTML/SVG/XML fájlok sandbox CSP-t kapnak: a megosztott
        # mappába került idegen fájl szkriptje nem futhat a szerver nevében.
        return self._send_resolved(path, attachment=attachment)

    def _send_directory_zip(self, relative):
        try:
            folder = self._safe_relative_path(relative)
            if not os.path.isdir(folder) or self._is_hidden(folder):
                raise FileNotFoundError
        except (OSError, PermissionError, ValueError):
            self.send_error(404, "Directory not found.")
            return None

        ip = self.client_address[0]
        if not ZIP_PER_IP.acquire(ip, MAX_ZIP_PER_IP):
            self._quiet_error = True
            self.send_error(429, "A ZIP download is already running from this address.")
            return None
        if not self.zip_slots.acquire(blocking=False):
            ZIP_PER_IP.release(ip)
            self.send_error(503, "Too many zip downloads, try again later.")
            return None
        try:
            zip_name = os.path.basename(folder.rstrip(os.sep)) or "mappa"
            # A méret előre nem ismert, ezért „chunked” kódolással küldjük.
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Disposition",
                f"attachment; filename*=UTF-8''{quote(zip_name + '.zip', safe='')}")
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command == "HEAD":
                return None

            self.connection.settimeout(TRANSFER_TIMEOUT)
            stream = _ChunkedZipWriter(self.wfile)
            archive = zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED,
                                      compresslevel=3)
            count = 0
            try:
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
                        kind = (zipfile.ZIP_STORED
                                if os.path.splitext(filename)[1].lower() in ZIP_STORED_EXTENSIONS
                                else zipfile.ZIP_DEFLATED)
                        try:
                            archive.write(full_path, os.path.relpath(full_path, folder),
                                          compress_type=kind)
                        except (FileNotFoundError, PermissionError):
                            continue  # időközben eltűnt/zárolt fájl: kihagyjuk
                        count += 1
                archive.close()
                stream.finish()
                log(f"{self.client_address[0]} - ZIP letöltés kész: {count} fájl, "
                    f"{format_bytes(stream.tell())}")
            except Exception as e:
                # Megszakadt kapcsolat vagy váratlan hiba: a lezáró „chunk” nélkül a
                # kliens hibásnak veszi a letöltést (nem marad csonka, de „sikeres” ZIP).
                archive.fp = None  # a ZipFile ne próbálja lezárni
                self.close_connection = True
                if not isinstance(e, (OSError, ssl.SSLError)):
                    log(f"HIBA ZIP-készítés: {clean_for_log(repr(e), 200)}")
            return None
        finally:
            self.zip_slots.release()
            ZIP_PER_IP.release(ip)

    def _resolve_file(self, relative):
        try:
            path = self._safe_relative_path(relative)
            if not os.path.isfile(path) or self._is_hidden(path):
                raise FileNotFoundError
            return path
        except (OSError, PermissionError, ValueError):
            self.send_error(404, "File not found.")
            return None

    def _send_probe(self, relative):
        """A videó adatai JSON-ban (a lejátszó ebből dönt az átalakításról)."""
        path = self._resolve_file(relative)
        if path is None:
            return None
        if not ffmpeg_available():
            self.send_error(501, "ffmpeg is not installed.")
            return None
        info = probe_media(path)
        if info is None:
            self.send_error(500, "Probe failed.")
            return None
        payload = json.dumps(info).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        return io.BytesIO(payload)

    def _send_keyframe(self, relative, start):
        """A kért időponthoz tartozó tényleges indulási idő JSON-ban: másolt videónál
        az előző kulcskocka, egyébként maga a kért idő (a lejátszó ebből számol)."""
        path = self._resolve_file(relative)
        if path is None:
            return None
        if not ffmpeg_available():
            self.send_error(501, "ffmpeg is not installed.")
            return None
        info = probe_media(path)
        if info is None:
            self.send_error(500, "Probe failed.")
            return None
        start = parse_start_time(start)
        if start is None:
            self.send_error(400, "Bad parameters.")
            return None
        if info["duration"] and start >= info["duration"]:
            start = max(0.0, info["duration"] - 1)
        if start > 0 and uses_video_copy(info):
            # a keresés párhuzamosságát a find_keyframe_before maga korlátozza
            start = find_keyframe_before(path, start)
        payload = json.dumps({"t": round(start, 3)}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        return io.BytesIO(payload)

    def _send_transcode(self, relative, start, audio_index):
        """Élő, átalakított (AAC hangú) MP4-adatfolyam az ffmpeg-gel."""
        path = self._resolve_file(relative)
        if path is None:
            return None
        ffmpeg = find_ffmpeg()[0]
        info = probe_media(path) if ffmpeg else None
        if not ffmpeg or info is None:
            self.send_error(501, "Transcoding is not available.")
            return None
        start = parse_start_time(start)
        try:
            audio_index = int(audio_index) if str(audio_index).strip() else info["pref"]
        except ValueError:
            audio_index = None
        if start is None or audio_index is None:
            self.send_error(400, "Bad parameters.")
            return None
        if info["duration"] and start >= info["duration"]:
            start = max(0.0, info["duration"] - 1)
        if info["audio"] and not 0 <= audio_index < len(info["audio"]):
            audio_index = info["pref"]

        if self.command == "HEAD":
            # HEAD-re nem indítunk kulcskocka-keresést / ffmpeg-et
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Connection", "close")
            self.end_headers()
            return None

        ip = self.client_address[0]
        if not TRANSCODE_PER_IP.acquire(ip, MAX_TRANSCODE_PER_IP):
            self._quiet_error = True
            self.send_error(429, "Too many transcodes from this address.")
            return None
        try:
            return self._run_transcode(ffmpeg, path, info, start, audio_index)
        finally:
            TRANSCODE_PER_IP.release(ip)

    def _run_transcode(self, ffmpeg, path, info, start, audio_index):
        if start > 0 and uses_video_copy(info):
            # Kulcskockára igazítás (a lejátszó ezt már kérés előtt is megteszi, ilyenkor
            # a keresés ugyanazt az értéket adja vissza).
            start = ffmpeg_seek_time(find_keyframe_before(path, start))

        if not self.transcode_slots.acquire(blocking=False):
            self.send_error(503, "Too many transcodes, try again later.")
            return None
        process = None
        try:
            try:
                process = subprocess.Popen(
                    build_transcode_command(ffmpeg, path, info, start, audio_index),
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW)
                first = process.stdout.read1(65536)
            except OSError:
                first = b""
            if not first:
                self.send_error(500, "Transcoding failed.")
                return None

            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.connection.settimeout(TRANSFER_TIMEOUT)
            try:
                data = first
                while data:
                    self.wfile.write(b"%x\r\n" % len(data) + data + b"\r\n")
                    data = process.stdout.read1(65536)
                self.wfile.write(b"0\r\n\r\n")
            except (OSError, ssl.SSLError):
                self.close_connection = True  # a kliens bezárta (pl. tekerés)
            return None
        finally:
            if process is not None:
                try:
                    process.kill()
                    process.stdout.close()
                    process.wait(timeout=5)
                except (OSError, subprocess.SubprocessError):
                    pass
            self.transcode_slots.release()

    def _send_tree(self, relative):
        """A mappa teljes fájlfája JSON-ban (a fájlkezelő oldal használja)."""
        try:
            start = self._safe_relative_path(relative)
            if not os.path.isdir(start) or self._is_hidden(start):
                raise FileNotFoundError
        except (OSError, PermissionError, ValueError):
            self.send_error(404, "Directory not found.")
            return None

        now = time.monotonic()
        with Handler._tree_lock:
            cached = Handler._tree_cache.get(start)
        if cached and now - cached[0] < 30:
            payload = cached[1]
        else:
            if not self.tree_slots.acquire(blocking=False):
                self.send_error(503, "Busy, try again later.")
                return None
            try:
                payload = self._build_tree(start)
            finally:
                self.tree_slots.release()
            with Handler._tree_lock:
                if len(Handler._tree_cache) > 50:
                    Handler._tree_cache.clear()
                Handler._tree_cache[start] = (now, payload)

        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        return io.BytesIO(payload)

    def _build_tree(self, start):
        items = []
        truncated = False
        stack = [(start, "", 0)]
        while stack and not truncated:
            folder, rel, depth = stack.pop()
            subdirs = []
            try:
                with os.scandir(folder) as scan:
                    for entry in scan:
                        try:
                            if self._is_hidden(entry.path, entry.name):
                                continue
                            if entry.is_symlink():
                                continue
                            is_dir = entry.is_dir(follow_symlinks=False)
                            if is_dir and not self._inside_root(entry.path):
                                continue
                            info = entry.stat(follow_symlinks=False)
                        except OSError:
                            continue
                        path = f"{rel}/{entry.name}" if rel else entry.name
                        items.append([
                            path, 1 if is_dir else 0,
                            0 if is_dir else info.st_size,
                            int(info.st_mtime * 1000)])
                        if is_dir and depth < MAX_TREE_DEPTH:
                            subdirs.append((entry.path, path, depth + 1))
                        if len(items) >= MAX_TREE_ENTRIES:
                            truncated = True
                            break
            except OSError:
                continue
            stack.extend(subdirs)
        return json.dumps(
            {"items": items, "truncated": truncated},
            ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    def _directory_page(self, relative):
        try:
            current = self._safe_relative_path(relative)
            if not os.path.isdir(current) or self._is_hidden(current):
                raise FileNotFoundError
        except (OSError, PermissionError, ValueError):
            self.send_error(404, "Directory not found.")
            return None

        rel_current = os.path.relpath(current, self._root())
        config = {
            "prefix": getattr(self, "_mount_prefix", ""),
            "root": "" if rel_current == "." else rel_current.replace(os.sep, "/"),
            "ffmpeg": ffmpeg_available(),
        }
        config_js = (json.dumps(config).replace("<", "\\u003c")
                     .replace(">", "\\u003e").replace("&", "\\u0026"))
        nonce = secrets.token_urlsafe(16)
        content = (FILE_MANAGER_HTML.replace("__NONCE__", nonce)
                   .replace("__CFG__", config_js)).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header(
            "Content-Security-Policy",
            f"default-src 'none'; script-src 'nonce-{nonce}'; "
            "style-src 'unsafe-inline'; img-src 'self' data:; "
            "media-src 'self'; connect-src 'self'; "
            "base-uri 'none'; form-action 'none'")
        self.end_headers()
        return io.BytesIO(content)

    def log_message(self, fmt, *args):
        if is_tls_probe(self):
            return
        log(f"{self.client_address[0]} - {clean_for_log(fmt % args)}")

    def log_error(self, fmt, *args):
        if is_tls_probe(self):
            return
        timed_out = str(fmt).startswith("Request timed out")
        if timed_out and self._idle:
            # Keep-alive: a böngésző nyitva tartotta a kapcsolatot egy korábbi
            # kérés után, majd nem küldött újat. Ez szabályos, nem hiba.
            return
        if not self._quiet_error:
            GUARD.strike(self.client_address[0], slow=not timed_out)
        log(f"HIBA {self.client_address[0]} - {clean_for_log(fmt % args)}")
        if str(fmt).startswith("code "):   # send_error: a kérés hibával végződött
            flag_exploit(self)


PUBLIC_IP_SERVICES = (
    "https://api.ipify.org",
    "https://checkip.amazonaws.com",
    "https://icanhazip.com",
    "https://ifconfig.me/ip",
    "https://ipinfo.io/ip",
)


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi  # ha telepítve van, ezt használjuk
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def get_public_ip() -> str:
    """Publikus IP lekérdezése több szolgáltatóval, mindig ellenőrzött TLS-sel."""
    ctx = _ssl_context()
    for url in PUBLIC_IP_SERVICES:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
            with urllib.request.urlopen(req, timeout=6, context=ctx) as r:
                ip = r.read(100).decode().strip()
            ipaddress.ip_address(ip)  # érvényes IP-e
            return ip
        except Exception as e:
            log(f"IP lekérdezés sikertelen ({url}): {e}")
    return "nem elérhető"


# ---------- HTTPS / tanúsítvány ----------
def cert_dir() -> str:
    """A tanúsítványok helye: a megosztott mappákon KÍVÜL, hogy ne legyen elérhető."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        path = os.path.join(base, "Webszerver", "certs")
    else:
        path = os.path.join(os.path.expanduser("~"), ".webszerver", "certs")
    # Csak a tulajdonos olvashatja (Linux/macOS; Windowson a LOCALAPPDATA
    # eleve felhasználónkénti).
    os.makedirs(path, mode=0o700, exist_ok=True)
    if sys.platform != "win32":
        for folder in (os.path.dirname(path), path):
            try:
                os.chmod(folder, 0o700)
            except OSError:
                pass
    return path


ACME_PREFIX = "/.well-known/acme-challenge/"
ACME_TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{8,256}")


def acme_webroot_dir() -> str:
    """Let's Encrypt (http-01) ellenőrző fájlok mappája – a megosztott mappákon kívül."""
    path = os.path.join(os.path.dirname(cert_dir()), "acme-webroot")
    os.makedirs(os.path.join(path, ".well-known", "acme-challenge"), exist_ok=True)
    return path


def read_acme_token(request_path):
    """None: nem ACME-kérés. Egyébként a fájl tartalma (b"" ha nincs ilyen)."""
    path = request_path.split("?", 1)[0]
    if not path.startswith(ACME_PREFIX):
        return None
    token = path[len(ACME_PREFIX):]
    if not ACME_TOKEN_RE.fullmatch(token):  # nem lehet benne útvonal-trükk
        return b""
    file_path = os.path.join(acme_webroot_dir(), ".well-known",
                             "acme-challenge", token)
    try:
        if os.path.isfile(file_path) and os.path.getsize(file_path) <= 4096:
            with open(file_path, "rb") as f:
                return f.read()
    except OSError:
        pass
    return b""


# ---- Jelszavas védelem ----
AUTH_SESSION_DAYS = 14              # ennyi ideig marad bejelentkezve egy böngésző
_SESSION_ID_RE = re.compile(r"[A-Za-z0-9_-]{16,32}")
AUTH_PBKDF2_ITERATIONS = 600_000    # a jelszó-hash költsége (lassítja a próbálgatást)
AUTH_MIN_LENGTH = 8
IP_WATCH_INTERVAL = 120             # mp; ennyi időnként ellenőrizzük a publikus IP-t
LOGIN_PATH = "/_bejelentkezes"
LOGOUT_PATH = "/_kijelentkezes"
# Ezek a nevek nem lehetnek további megosztott mappák URL-előtagjai.
RESERVED_MOUNT_NAMES = {
    "fajlok.html", "favicon.ico", "robots.txt", ".well-known",
    LOGIN_PATH.lstrip("/").casefold(), LOGOUT_PATH.lstrip("/").casefold(),
}


def auth_file() -> str:
    """A jelszó hash-e a megosztott mappákon KÍVÜL (a tanúsítványok mellett)."""
    return os.path.join(os.path.dirname(cert_dir()), "jelszo.json")


class PasswordAuth:
    """Jelszó-ellenőrzés és aláírt munkamenet-süti.

    Maga a jelszó sehol nincs tárolva, csak a PBKDF2-SHA256 hash-e. A süti
    „lejárat.munkamenet-azonosító.HMAC-aláírás”; a titkos kulcs jelszócserekor
    és „Mindenki kijelentkeztetése”-kor újra generálódik, így minden korábbi
    bejelentkezés érvénytelenné válik. Kijelentkezéskor az adott munkamenet
    azonosítója visszavonási listára kerül (lejáratáig), így a süti egy
    ellopott példánya sem használható tovább. A süti a szerver újraindítását
    túléli."""

    def __init__(self):
        self._lock = threading.Lock()
        self._salt = self._hash = self._key = None
        self._iterations = AUTH_PBKDF2_ITERATIONS
        self._revoked = {}         # munkamenet-azonosító -> lejárat (unix idő)
        self._broken = False
        self._known_ip = None      # a szerver utoljára megerősített publikus IP-je
        self._pending_ip = None    # új IP, amelyet még egyszer meg kell erősíteni
        self.login_slots = threading.BoundedSemaphore(2)  # CPU-védelem
        self.load()

    @property
    def enabled(self):
        return self._broken or self._hash is not None

    def load(self):
        try:
            with open(auth_file(), "r", encoding="utf-8") as f:
                data = json.load(f)
            salt = bytes.fromhex(data["salt"])
            hashed = bytes.fromhex(data["hash"])
            key = bytes.fromhex(data["key"])
            iterations = int(data["iterations"])
            known_ip = data.get("ip")
            if known_ip is not None:
                ipaddress.ip_address(known_ip)
            if len(key) < 32 or len(salt) < 16 or iterations < 1:
                raise ValueError("hiányos adatok")
            now = time.time()
            revoked = {
                str(sid): int(exp)
                for sid, exp in dict(data.get("revoked") or {}).items()
                if _SESSION_ID_RE.fullmatch(str(sid)) and int(exp) > now}
        except FileNotFoundError:
            return
        except (OSError, ValueError, KeyError, TypeError) as e:
            # Hibás fájl esetén ZÁRVA maradunk: senki nem tud belépni,
            # amíg új jelszót nem állítasz be.
            self._broken = True
            log(f"HIBA: a jelszófájl sérült ({auth_file()}): {e}. "
                "Senki nem tud bejelentkezni, állíts be új jelszót.")
            return
        with self._lock:
            self._salt, self._hash, self._key = salt, hashed, key
            self._iterations = iterations
            self._broken = False
            self._known_ip = known_ip
            self._revoked = revoked
        if sys.platform != "win32":
            try:
                os.chmod(auth_file(), 0o600)   # régebbi, tágabb jogú fájl javítása
            except OSError:
                pass

    def _save_locked(self):
        """A jelszófájl atomi mentése (a self._lock birtokában hívandó).

        A fájl csak a tulajdonos számára olvasható (0600): benne van az aláíró
        kulcs, amellyel bárki érvényes munkamenet-sütit készíthetne."""
        path = auth_file()
        now = time.time()
        self._revoked = {sid: exp for sid, exp in self._revoked.items()
                         if exp > now}
        data = {"salt": self._salt.hex(), "hash": self._hash.hex(),
                "key": self._key.hex(), "iterations": self._iterations}
        if self._known_ip:
            data["ip"] = self._known_ip
        if self._revoked:
            data["revoked"] = self._revoked
        tmp = path + ".tmp"
        try:
            os.remove(tmp)    # egy korábbi (esetleg tágabb jogú) maradék
        except FileNotFoundError:
            pass
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, path)

    def observe_ip(self, ip):
        """A szerver aktuális publikus IP-jének megfigyelése.

        Ha az IP megváltozott, az aláíró kulcs újragenerálódik, így minden
        meglévő bejelentkezés (süti) érvénytelenné válik. Az új IP-t két
        egymást követő lekérdezésnek kell megerősítenie, hogy egy átmeneti
        hiba ne jelentkeztessen ki mindenkit. True, ha kijelentkeztettünk."""
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            return False          # pl. „nem elérhető”: nem számít változásnak
        with self._lock:
            if ip == self._known_ip:
                self._pending_ip = None
                return False
            if self._known_ip is not None and self._pending_ip != ip:
                self._pending_ip = ip   # első észlelés: várunk a megerősítésre
                return False
            changed = self._known_ip is not None
            self._known_ip, self._pending_ip = ip, None
            if self._hash is None:
                return False
            if changed:
                self._key = secrets.token_bytes(32)
            try:
                self._save_locked()
            except OSError as e:
                log(f"HIBA: a jelszófájl nem menthető: {e}")
            return changed

    def set_password(self, password):
        """Új jelszó; üres jelszó: védelem kikapcsolása."""
        path = auth_file()
        if not password:
            try:
                os.remove(path)
            except FileNotFoundError:
                pass
            with self._lock:
                self._salt = self._hash = self._key = None
                self._revoked = {}
                self._broken = False
            return
        salt = secrets.token_bytes(16)
        key = secrets.token_bytes(32)
        hashed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                     salt, AUTH_PBKDF2_ITERATIONS)
        with self._lock:
            self._salt, self._hash, self._key = salt, hashed, key
            self._iterations = AUTH_PBKDF2_ITERATIONS
            self._revoked = {}
            self._broken = False
            self._save_locked()

    def revoke_all(self):
        """Minden munkamenet érvénytelenítése (új aláíró kulcs). False, ha nincs jelszó."""
        with self._lock:
            if self._hash is None:
                return False
            self._key = secrets.token_bytes(32)
            self._revoked = {}
            self._save_locked()
            return True

    def revoke(self, token):
        """Egyetlen (érvényes) munkamenet visszavonása – kijelentkezéskor."""
        parsed = self._parse_token(token)
        if parsed is None:
            return
        expires, sid = parsed
        with self._lock:
            self._revoked[sid] = expires
            try:
                self._save_locked()
            except OSError as e:
                log(f"HIBA: a jelszófájl nem menthető: {e}")

    def verify(self, password):
        with self._lock:
            salt, hashed, iterations = self._salt, self._hash, self._iterations
        if hashed is None or not password or len(password) > 1024:
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                        salt, iterations)
        return hmac.compare_digest(candidate, hashed)

    def _sign(self, key, payload):
        return hmac.new(key, payload.encode("ascii"), hashlib.sha256).hexdigest()

    def make_token(self):
        with self._lock:
            key = self._key
        expires = int(time.time()) + AUTH_SESSION_DAYS * 86400
        payload = f"{expires}.{secrets.token_urlsafe(16)}"
        return f"{payload}.{self._sign(key, payload)}"

    def _parse_token(self, token):
        """(lejárat, azonosító), ha a token aláírása érvényes és nem járt le."""
        with self._lock:
            key = self._key
        if key is None or not token or len(token) > 200:
            return None
        parts = token.split(".")
        if len(parts) != 3:
            return None      # a v1.11 előtti formátum is ide tartozik
        expires, sid, signature = parts
        if not expires.isdigit() or not _SESSION_ID_RE.fullmatch(sid):
            return None
        if not hmac.compare_digest(self._sign(key, f"{expires}.{sid}"), signature):
            return None
        if int(expires) <= time.time():
            return None
        return int(expires), sid

    def check_token(self, token):
        parsed = self._parse_token(token)
        if parsed is None:
            return False
        with self._lock:
            return parsed[1] not in self._revoked


AUTH = PasswordAuth()

LOGIN_HTML = """<!DOCTYPE html>
<html lang="hu"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Bejelentkezés</title>
<style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;
background:#1e1e1e;color:#e6e6e6;font-family:Segoe UI,system-ui,sans-serif}
form{background:#2b2b2b;padding:28px;border-radius:12px;width:min(320px,86vw)}
h1{font-size:20px;margin:0 0 18px}
input{box-sizing:border-box;width:100%;padding:10px;border-radius:8px;border:1px solid #444;
background:#1e1e1e;color:#e6e6e6;font-size:16px}
button{margin-top:14px;width:100%;padding:10px;border:0;border-radius:8px;
background:#3a7bd5;color:#fff;font-size:16px;cursor:pointer}
p.err{color:#ff5555;margin:12px 0 0}
</style></head><body>
<form method="post" action="__ACTION__">
<h1>Bejelentkezés</h1>
<input type="hidden" name="next" value="__NEXT__">
<input type="password" name="jelszo" placeholder="Jelszó" autocomplete="current-password" autofocus required>
<button type="submit">Belépés</button>
__ERROR__
</form></body></html>"""

LOGOUT_HTML = """<!DOCTYPE html>
<html lang="hu"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Kijelentkezés</title>
<style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;
background:#1e1e1e;color:#e6e6e6;font-family:Segoe UI,system-ui,sans-serif}
form{background:#2b2b2b;padding:28px;border-radius:12px;width:min(320px,86vw)}
h1{font-size:20px;margin:0 0 18px}
button{margin-top:14px;width:100%;padding:10px;border:0;border-radius:8px;
background:#3a7bd5;color:#fff;font-size:16px;cursor:pointer}
</style></head><body>
<form method="post" action="__ACTION__">
<h1>Kijelentkezés</h1>
<p>Biztosan kijelentkezel?</p>
<button type="submit">Kijelentkezés</button>
</form></body></html>"""


def local_ip_addresses():
    found = {"127.0.0.1"}
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.add(info[4][0])
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # UDP: nem küld csomagot
            found.add(s.getsockname()[0])
    except OSError:
        pass
    return sorted(found)


def _generate_self_signed(cert_path, key_path, extra_ips):
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import NameOID
    except ImportError as e:
        raise RuntimeError(
            "Az önaláírt tanúsítványhoz kell a 'cryptography' csomag, de "
            "ez a program nem tudja betölteni.\n"
            f"Eredeti hiba: {e}\n"
            f"Futtató Python: {sys.executable}\n"
            f"Telepítés ehhez: \"{sys.executable}\" -m pip install cryptography\n"
            "(Ha EXE-ből indítod, az EXE-t újra kell építeni telepített "
            "cryptography mellett.)\n"
            f"Vagy tegyél saját cert.pem és key.pem fájlt ide: {cert_dir()}") from e

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Webszerver")])
    sans = [x509.DNSName("localhost")]
    hostname = socket.gethostname()
    if hostname and re.fullmatch(r"[A-Za-z0-9.-]+", hostname):
        sans.append(x509.DNSName(hostname))
    for ip in local_ip_addresses() + [i for i in extra_ips if i]:
        try:
            sans.append(x509.IPAddress(ipaddress.ip_address(ip)))
        except ValueError:
            pass
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.SubjectAlternativeName(sans), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None),
                       critical=True)
        .sign(key, hashes.SHA256())
    )
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption()))
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))


def _expires_soon(cert_path, days=30):
    try:
        from cryptography import x509
        with open(cert_path, "rb") as f:
            cert = x509.load_pem_x509_certificate(f.read())
        end = getattr(cert, "not_valid_after_utc", None)
        if end is None:
            end = cert.not_valid_after.replace(tzinfo=timezone.utc)
        return end - datetime.now(timezone.utc) < timedelta(days=days)
    except Exception:
        return True


def _mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0


def list_certificate_pairs():
    """Saját (nem önaláírt) tanúsítvány+kulcs párok, a legújabb elöl.

    Felismeri a cert.pem + key.pem párt és a win-acme neveit is
    (<név>-chain.pem + <név>-key.pem), átnevezés nélkül.
    """
    folder = cert_dir()
    pairs = []
    cert, key = os.path.join(folder, "cert.pem"), os.path.join(folder, "key.pem")
    if os.path.isfile(cert) and os.path.isfile(key):
        pairs.append((cert, key))
    for name in sorted(os.listdir(folder)):
        if name.lower().endswith("-chain.pem"):  # a "-chain-only.pem" nem illik ide
            key = os.path.join(folder, name[:-len("-chain.pem")] + "-key.pem")
            if os.path.isfile(key):
                pairs.append((os.path.join(folder, name), key))
    pairs.sort(key=lambda p: _mtime(p[0]), reverse=True)
    return pairs


def load_ssl_context(extra_ips=()):
    """(SSLContext, cert_út, kulcs_út, önaláírt?) – a legújabb betölthető saját
    tanúsítvány, ennek hiányában önaláírt."""
    last_error = None
    for cert, key in list_certificate_pairs():
        try:
            return build_ssl_context(cert, key), cert, key, False
        except (OSError, ssl.SSLError, ValueError) as e:
            last_error = e
            log(f"{os.path.basename(cert)} nem tölthető be: {e}")
    if last_error:
        raise last_error
    cert, key, _ = find_certificate(extra_ips)
    return build_ssl_context(cert, key), cert, key, True


def find_certificate(extra_ips=()):
    """(cert_út, kulcs_út, önaláírt?) – saját tanúsítvány az elsőbbségi."""
    folder = cert_dir()
    pairs = list_certificate_pairs()
    if pairs:
        return pairs[0][0], pairs[0][1], False

    auto_cert = os.path.join(folder, "selfsigned_cert.pem")
    auto_key = os.path.join(folder, "selfsigned_key.pem")
    if not (os.path.isfile(auto_cert) and os.path.isfile(auto_key)
            and not _expires_soon(auto_cert)):
        _generate_self_signed(auto_cert, auto_key, extra_ips)
        log("Új önaláírt tanúsítvány generálva (érvényes: 1 év).")
    return auto_cert, auto_key, True


def build_ssl_context(cert_path, key_path) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2   # TLS 1.0/1.1 és SSL tiltva
    ctx.maximum_version = ssl.TLSVersion.MAXIMUM_SUPPORTED  # TLS 1.3, ha elérhető
    # TLS 1.2: csak ECDHE kulcscsere (forward secrecy) és AEAD titkosítók
    # (AES-GCM, ChaCha20). A TLS 1.3 csomagjai ettől függetlenül mind biztonságosak.
    ctx.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20")
    ctx.options |= (ssl.OP_NO_COMPRESSION | ssl.OP_CIPHER_SERVER_PREFERENCE
                    | getattr(ssl, "OP_NO_RENEGOTIATION", 0))
    ctx.load_cert_chain(cert_path, key_path)
    return ctx


def tls_summary() -> str:
    versions = "TLS 1.2 és 1.3" if ssl.HAS_TLSv1_3 else "csak TLS 1.2 (ez a Python/OpenSSL nem támogat 1.3-at!)"
    return (f"TLS: {versions}; TLS 1.2-ben csak ECDHE + AES-GCM/ChaCha20 "
            f"({ssl.OPENSSL_VERSION})")


def describe_certificate(cert_path):
    """Naplósorok a betöltött tanúsítványról (kiadó, nevek, lejárat, lánc)."""
    lines = [f"Tanúsítvány fájl: {cert_path}"]
    try:
        from cryptography import x509
        from cryptography.x509.oid import NameOID
        with open(cert_path, "rb") as f:
            data = f.read()
        count = data.count(b"-----BEGIN CERTIFICATE-----")
        cert = x509.load_pem_x509_certificate(data)

        def short(name):
            attrs = (name.get_attributes_for_oid(NameOID.COMMON_NAME)
                     or name.get_attributes_for_oid(NameOID.ORGANIZATION_NAME))
            return attrs[0].value if attrs else name.rfc4514_string()

        try:
            names = cert.extensions.get_extension_for_class(
                x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
        except x509.ExtensionNotFound:
            names = []
        end = getattr(cert, "not_valid_after_utc", None)
        if end is None:
            end = cert.not_valid_after.replace(tzinfo=timezone.utc)
        lines.append(f"Kiadó: {short(cert.issuer)} | Nevek: "
                     f"{', '.join(names) or short(cert.subject)} | Lejár: {end:%Y-%m-%d}")
        if cert.issuer == cert.subject:
            lines.append("Figyelem: ez önaláírt tanúsítvány, a böngészők nem bíznak benne.")
        elif count < 2:
            lines.append("Figyelem: a fájl csak 1 tanúsítványt tartalmaz, a köztes lánc hiányzik. "
                         "Használd a teljes láncot tartalmazó fájlt (fullchain / ...-chain.pem).")
        if end < datetime.now(timezone.utc):
            lines.append("Figyelem: a tanúsítvány LEJÁRT.")
    except Exception as e:
        lines.append(f"A tanúsítvány részletei nem olvashatók: {e}")
    return lines


class CertificateWatcher(threading.Thread):
    """Figyeli a tanúsítványmappát; új/megújított tanúsítványt újraindítás
    nélkül tölt be (az új kapcsolatok már az újat kapják)."""

    def __init__(self, server, cert_path, key_path, interval=60):
        super().__init__(daemon=True)
        self.server = server
        self.interval = interval
        self._stop_event = threading.Event()
        self._seen = self._signature(cert_path, key_path)
        self._last_error = None

    @staticmethod
    def _signature(cert, key):
        try:
            return (cert, key, os.path.getmtime(cert), os.path.getmtime(key))
        except OSError:
            return None

    def stop(self):
        self._stop_event.set()

    def run(self):
        while not self._stop_event.wait(self.interval):
            try:
                self.check()
            except Exception as e:
                log(f"Tanúsítványfigyelő hiba: {clean_for_log(e, 150)}")

    def check(self):
        pairs = list_certificate_pairs()
        if not pairs:
            return
        cert, key = pairs[0]
        signature = self._signature(cert, key)
        if signature is None or signature == self._seen:
            return
        try:
            context = build_ssl_context(cert, key)
        except (OSError, ssl.SSLError, ValueError) as e:
            # pl. a megújítás még írja a fájlokat – később újrapróbáljuk
            if str(e) != self._last_error:
                self._last_error = str(e)
                log(f"Az új tanúsítvány még nem tölthető be ({clean_for_log(e, 150)}); "
                    "újrapróbálom.")
            return
        self.server.ssl_context = context
        self.server.hsts = True
        self._seen = signature
        self._last_error = None
        log("Új tanúsítvány betöltve, újraindítás nélkül.")
        for line in describe_certificate(cert):
            log(line)


# ---------- Szerver ----------
class SecureServer(ThreadingHTTPServer):
    """Szálas szerver kapcsolatkorláttal, tiltólistával és (opcionális) TLS-sel.

    A TLS-kézfogás a kérést kiszolgáló szálban, időkorláttal történik, így egy
    lassú vagy csonka kapcsolat nem tudja megállítani az új kapcsolatok fogadását.
    """

    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, handler, ssl_context=None,
                 max_connections=MAX_CONNECTIONS):
        self.ssl_context = ssl_context
        self.https_port = None
        self.hsts = False
        self.cert_watcher = None
        self._cert_notice = {}
        self._cert_notice_lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(max_connections)
        self._per_ip = PerIpCounter()   # egy IP ne foglalhassa le az összes helyet
        super().__init__(address, handler)

    def get_request(self):
        sock, addr = super().get_request()
        if self.ssl_context is not None:
            try:
                sock = self.ssl_context.wrap_socket(
                    sock, server_side=True, do_handshake_on_connect=False)
            except OSError:
                sock.close()
                raise
        return sock, addr

    def server_close(self):
        if self.cert_watcher:
            self.cert_watcher.stop()
        super().server_close()

    def verify_request(self, request, client_address):
        ip = client_address[0]
        if GUARD.is_banned(ip):
            return False
        if not self._per_ip.acquire(ip, MAX_CONNECTIONS_PER_IP):
            log_throttled((ip, "conn-limit"),
                          f"{ip} - túl sok egyidejű kapcsolat, az újak elutasítva.")
            return False
        if not self._slots.acquire(blocking=False):
            self._per_ip.release(ip)
            return False
        return True

    def process_request(self, request, client_address):
        try:
            super().process_request(request, client_address)
        except Exception:
            # a szál el sem indult: a helyeket itt kell felszabadítani
            self._slots.release()
            self._per_ip.release(client_address[0])
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()
            self._per_ip.release(client_address[0])

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        ip = client_address[0]
        text = str(exc).upper()
        if isinstance(exc, ssl.SSLError) and (
                "CERTIFICATE" in text or "UNKNOWN_CA" in text):
            # A böngésző nem fogadta el a (pl. önaláírt) tanúsítványt: nem
            # támadás, ezért nem számít hibának; IP-nként percenként egyszer logoljuk.
            now = time.monotonic()
            with self._cert_notice_lock:
                notify = now - self._cert_notice.get(ip, -60) >= 60
                if notify:
                    self._cert_notice[ip] = now
                if len(self._cert_notice) > 2000:   # memória ne nőjön korlátlanul
                    for key in [k for k, t in self._cert_notice.items()
                                if now - t > 120]:
                        del self._cert_notice[key]
            if notify:
                # self.hsts: megbízható (nem önaláírt) tanúsítvány van betöltve
                hint = ("a kiszolgált tanúsítvány nem önaláírt; gyakran IP-címre "
                        "csatlakozó szkenner vagy elavult kliens okozza"
                        if self.hsts else "önaláírt tanúsítványnál ez várható")
                log(f"{ip} - a kliens nem fogadta el a tanúsítványt ({hint}).")
            return
        if isinstance(exc, (ConnectionError, socket.timeout,
                            ssl.SSLEOFError, ssl.SSLZeroReturnError)):
            return  # a kliens megszakította a kapcsolatot (pl. videó tekerése)
        GUARD.strike(ip)
        if isinstance(exc, ssl.SSLError):
            log_throttled((ip, "tls"),
                          f"{ip} - kapcsolati/TLS hiba: {clean_for_log(exc, 120)}")
        else:
            log(f"HIBA {ip} - váratlan hiba: {clean_for_log(repr(exc), 200)}")


class RedirectHandler(BaseHTTPRequestHandler):
    """HTTP -> HTTPS átirányítás (csak GET/HEAD)."""

    timeout = REQUEST_TIMEOUT
    server_version = "Webszerver"
    sys_version = ""
    _HOST_RE = re.compile(r"[A-Za-z0-9.-]+")

    def _redirect(self):
        if flag_exploit(self):
            self.close_connection = True
            return
        if not GUARD.hit(self.client_address[0]):
            self.send_error(429, "Too many requests.")
            return
        acme = read_acme_token(self.path)
        if acme is not None:  # Let's Encrypt ellenőrzés: átirányítás nélkül
            if not acme:
                self.send_error(404, "Not found.")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(acme)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(acme)
            return
        host = (self.headers.get("Host") or "").strip()
        if host.count(":") == 1:
            host = host.split(":")[0]  # a portot lecseréljük
        # Csak szabályos (legfeljebb 253 karakteres) gépnév vagy IPv4-cím; így
        # a Location fejlécbe nem kerülhet útvonal, port-trükk vagy vezérlőkarakter.
        host = host.rstrip(".").lower()
        if (len(host) > 253 or not self._HOST_RE.fullmatch(host)
                or ".." in host or host.startswith((".", "-"))):
            self.send_error(400, "Bad host.")
            return
        port = getattr(self.server, "https_port", None) or 443
        netloc = host if port == 443 else f"{host}:{port}"
        path = self.path if self.path.startswith("/") else "/"
        path = _CONTROL_CHARS.sub("", path)
        self.send_response(302)
        self.send_header("Location", f"https://{netloc}{path}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_HEAD = _redirect

    def log_message(self, fmt, *args):
        if is_tls_probe(self):
            return
        log(f"{self.client_address[0]} - [átirányítás] "
            f"{clean_for_log(fmt % args)}")

    def log_error(self, fmt, *args):
        if is_tls_probe(self):
            return
        timed_out = str(fmt).startswith("Request timed out")
        GUARD.strike(self.client_address[0], slow=not timed_out)
        log(f"HIBA {self.client_address[0]} - {clean_for_log(fmt % args)}")
        if str(fmt).startswith("code "):   # send_error: a kérés hibával végződött
            flag_exploit(self)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Webszerver v{VERSION}")
        self.geometry("820x480")
        self.minsize(660, 380)
        self._set_window_icon()

        self.server = None
        self.redirect_server = None
        self.thread = None
        # Háttérszálakból érkező GUI-műveletek: csak a fő szál hajtja végre őket
        # (a Tkinter nem szálbiztos).
        self._ui_queue = queue.Queue()

        # Alapértelmezett megosztott mappa: a program melletti „www” almappa
        # (nem maga a programmappa, amelyben más fájlok is lehetnek).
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
        self.root_dir = tk.StringVar(
            value=folders[0] if folders else os.path.join(base, "www"))
        self.additional_folders = folders[1:]
        self.folder_rows = []
        self.port = tk.StringVar(value="443")
        self.use_https = tk.BooleanVar(value=True)
        self.use_https.trace_add("write", self._on_https_toggle)
        self.public_ip = tk.StringVar(value="lekérdezés...")
        self._last_public_ip = None
        self._ip_watch_running = True

        self._apply_dark_theme()
        self._build_ui()
        self._dark_title_bar()
        threading.Thread(target=self._fetch_public_ip, daemon=True).start()
        threading.Thread(target=self._watch_public_ip, daemon=True).start()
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
        st.configure("TCheckbutton", background=BG, foreground=FG,
                     focuscolor=BG, indicatorcolor=BG_FIELD)
        st.map("TCheckbutton",
               background=[("active", BG)],
               foreground=[("disabled", FG_DISABLED)],
               indicatorcolor=[("selected", GREEN), ("pressed", BG_BTN_ACTIVE)])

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

    def _ui(self, func):
        """GUI-művelet ütemezése a fő szálra (bármely szálból hívható)."""
        self._ui_queue.put(func)

    def _tray_restore(self, icon, item):
        self._ui(self._restore_window)

    def _tray_exit(self, icon, item):
        self._ui(self._on_close)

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
        ttk.Checkbutton(top, text="HTTPS", variable=self.use_https).grid(
            row=1, column=2, sticky="e")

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
        self.btn_password = RoundedButton(
            btns, text=self._password_button_text(),
            command=self._set_password, width=130)
        self.btn_password.pack(side="left")
        self.btn_logout_all = RoundedButton(
            btns, text="Kiléptetés", command=self._logout_everyone, width=110)
        self.btn_logout_all.pack(side="left", padx=(6, 0))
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

    def _logout_everyone(self):
        """Minden bejelentkezett böngésző kijelentkeztetése (pl. elveszett eszköz)."""
        if not AUTH.enabled:
            messagebox.showinfo("Kiléptetés", "A jelszavas védelem ki van kapcsolva.",
                                parent=self)
            return
        if not messagebox.askyesno(
                "Mindenki kijelentkeztetése",
                "Minden bejelentkezett böngésző kijelentkezik, és újra meg kell "
                "adnia a jelszót. Folytatod?", parent=self):
            return
        try:
            done = AUTH.revoke_all()
        except OSError as e:
            messagebox.showerror("Hiba", f"A jelszófájl nem menthető:\n{e}", parent=self)
            return
        if done:
            log("Minden munkamenet érvénytelenítve: mindenki kijelentkezett.")

    @staticmethod
    def _password_button_text():
        return "Jelszó: BE" if AUTH.enabled else "Jelszó: KI"

    def _set_password(self):
        first = simpledialog.askstring(
            "Jelszó beállítása",
            f"Új jelszó (legalább {AUTH_MIN_LENGTH} karakter).\n"
            "Üresen hagyva a jelszavas védelem kikapcsol.",
            show="*", parent=self)
        if first is None:
            return
        if not first:
            if not AUTH.enabled:
                return
            if not messagebox.askyesno(
                    "Védelem kikapcsolása",
                    "Biztosan kikapcsolod a jelszavas védelmet?\n"
                    "Ezután a megosztott mappák bárki számára elérhetők.",
                    parent=self):
                return
            AUTH.set_password("")
            log("Jelszavas védelem KIKAPCSOLVA: a megosztott mappák nyilvánosak.")
        else:
            if len(first) < AUTH_MIN_LENGTH:
                messagebox.showerror(
                    "Hiba", f"A jelszó legalább {AUTH_MIN_LENGTH} karakter legyen.",
                    parent=self)
                return
            second = simpledialog.askstring(
                "Jelszó beállítása", "Jelszó még egyszer:", show="*", parent=self)
            if second is None:
                return
            if second != first:
                messagebox.showerror("Hiba", "A két jelszó nem egyezik.", parent=self)
                return
            try:
                AUTH.set_password(first)
            except OSError as e:
                messagebox.showerror("Hiba", f"A jelszó nem menthető:\n{e}", parent=self)
                return
            log("Jelszavas védelem BEKAPCSOLVA (azonnal érvényes, a korábbi "
                "bejelentkezések érvénytelenek). Kijelentkezés: " + LOGOUT_PATH)
        self.btn_password.configure(text=self._password_button_text())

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
    def _on_https_toggle(self, *_):
        """HTTPS-nél alapértelmezett a 443-as, HTTP-nél a 80-as port."""
        current = self.port.get().strip()
        if self.use_https.get() and current == "80":
            self.port.set("443")
        elif not self.use_https.get() and current == "443":
            self.port.set("80")

    def _fetch_public_ip(self, port=None, https=False):
        ip = get_public_ip()
        self._apply_public_ip(ip)
        if port is not None:
            suffix = "" if port == (443 if https else 80) else f":{port}"
            scheme = "https" if https else "http"
            log(f"Publikus elérés: {scheme}://{ip}{suffix}/ ")

    def _apply_public_ip(self, ip):
        """Új publikus IP kezelése: kivétel, kijelzés, kijelentkeztetés."""
        previous = self._last_public_ip
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            return                      # sikertelen lekérdezés: semmi nem változik
        GUARD.add_exempt(ip)  # a saját publikus IP (hairpin NAT) ne tiltódjon ki
        self._ui(lambda: self.public_ip.set(ip))
        if AUTH.observe_ip(ip):
            log(f"A szerver publikus IP-címe megváltozott ({previous} -> {ip}): "
                "minden felhasználó kijelentkeztetve, újra be kell lépniük.")
        if ip != previous:
            if previous:
                GUARD.remove_exempt(previous)
            self._last_public_ip = ip

    def _watch_public_ip(self):
        """Háttérszál: rendszeresen ellenőrzi, nem változott-e a publikus IP."""
        while self._ip_watch_running:
            time.sleep(IP_WATCH_INTERVAL)
            if not self._ip_watch_running:
                break
            try:
                self._apply_public_ip(get_public_ip())
            except Exception as e:
                log(f"IP-figyelő hiba: {e}")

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
        # Először a háttérszálakból ütemezett GUI-műveletek (fő szálon futnak).
        try:
            while True:
                func = self._ui_queue.get_nowait()
                try:
                    func()
                except tk.TclError:
                    pass
                if func == self._on_close:
                    return   # az ablak megszűnt, nincs több ütemezés
        except queue.Empty:
            pass
        added = False
        try:
            while True:
                line = log_queue.get_nowait()
                if not added:
                    self.console.configure(state="normal")
                    added = True
                self.console.insert("end", line)
        except queue.Empty:
            pass
        if added:
            total = int(self.console.index("end-1c").split(".")[0])
            if total > MAX_LOG_LINES:
                self.console.delete("1.0", f"{total - MAX_LOG_LINES}.0")
            self.console.see("end")
            self.console.configure(state="disabled")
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
        if not AUTH.enabled and not messagebox.askyesno(
                "Jelszó nélküli indítás",
                "A jelszavas védelem KI van kapcsolva: a megosztott mappák "
                "tartalmát bárki letöltheti, aki eléri a szervert (az internetről "
                "is, ha a port nyitva van a routeren).\n\n"
                f"Megosztott főmappa:\n{directory}\n\n"
                "Biztosan jelszó nélkül indítod? (Jelszó: „Jelszó” gomb)",
                icon="warning", default="no", parent=self):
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
            if mount_name.casefold() in RESERVED_MOUNT_NAMES:
                messagebox.showerror(
                    "Hiba", f"A mappanév ütközik egy fenntartott webes útvonallal: {mount_name}")
                return
            if mount_name.startswith("."):
                messagebox.showerror(
                    "Hiba", f"Ponttal kezdődő (rejtett) mappa nem osztható meg: {mount_name}")
                return
            # A kezdő "_" opcionális a HTML-aliasban, ezért az ilyen
            # nevekből képzett aliasok sem ütközhetnek (Archive / _Archive).
            mount_alias = mount_name.lstrip("_").casefold()
            if any(existing.casefold() == mount_name.casefold()
                   or existing.lstrip("_").casefold() == mount_alias
                   for existing in mounts):
                messagebox.showerror(
                    "Hiba",
                    f"Két mappa neve azonos webes címet eredményez: {mount_name}\n"
                    "Nevezd át az egyik mappát, vagy válassz másik mappát.")
                return
            mounts[mount_name] = real_extra

        use_https = self.use_https.get()
        ssl_context = None
        self_signed = False
        cert_info = []
        if use_https:
            try:
                ssl_context, cert_path, key_path, self_signed = load_ssl_context(
                    [self.public_ip.get().strip()])
                cert_info = describe_certificate(cert_path)
            except (RuntimeError, OSError, ValueError, ssl.SSLError) as e:
                log(f"HTTPS tanúsítvány hiba: {e}")
                messagebox.showerror(
                    "HTTPS hiba", f"A tanúsítvány nem tölthető be:\n{e}")
                return

        try:
            handler = partial(Handler, directory=directory, mounts=mounts)
            self.server = SecureServer(
                ("0.0.0.0", port), handler, ssl_context=ssl_context)
        except OSError as e:
            self.server = None
            log(f"Nem sikerült elindítani a szervert: {e}")
            messagebox.showerror(
                "Hiba", f"A szerver nem indítható (a port foglalt, vagy nincs jogosultság?):\n{e}")
            return

        self.server.hsts = use_https and not self_signed
        if use_https:
            self.server.cert_watcher = CertificateWatcher(
                self.server, cert_path, key_path)
            self.server.cert_watcher.start()
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()

        scheme = "https" if use_https else "http"
        log(f"Szerver elindítva ({scheme.upper()}), főmappa: {directory}")
        ff_path = find_ffmpeg()[0]
        if ffmpeg_available():
            log(f"ffmpeg megtalálva ({ff_path}): a böngészők által nem támogatott "
                "hangú filmek (AC3/DTS) átalakítva, hanggal játszhatók le.")
        else:
            log("ffmpeg nem található: az AC3/DTS hangú filmek hang nélkül "
                "játszódnak le. Tedd az ffmpeg.exe és ffprobe.exe fájlt a "
                "Webszerver.exe mellé.")
        for mount_name, mount_directory in mounts.items():
            log(f"További megosztás: {scheme}://<IP>:{port}/{quote(mount_name, safe='')}/ -> {mount_directory}")
        if use_https:
            for line in cert_info:
                log(line)
            log(tls_summary())
            if self_signed:
                log("Figyelem: önaláírt tanúsítványt használ, a látogatók "
                    "böngészője figyelmeztetést mutat. Megbízható tanúsítványhoz "
                    "tedd a cert.pem és key.pem fájlt ide: " + cert_dir())
            else:
                log("Saját tanúsítvány betöltve. A mappa figyelve van: a "
                    "megújított tanúsítványt újraindítás nélkül átveszi.")
            if port == 443:
                self._start_redirect_server(port)
                log("Let's Encrypt ellenőrző mappa (win-acme: Save verification "
                    "files on path): " + acme_webroot_dir())
        else:
            log("Figyelem: titkosítatlan HTTP üzemmód.")
        if AUTH.enabled:
            log("Jelszavas védelem: BE – minden oldal, lista és fájl csak "
                "bejelentkezés után érhető el.")
            if not use_https:
                log("Figyelem: HTTP módban a jelszó titkosítatlanul utazik!")
        else:
            log("Figyelem: jelszavas védelem KI – a megosztott mappák bárki "
                "számára elérhetők. Bekapcsolás: „Jelszó” gomb.")
        log("Publikus IP lekérdezése...")
        threading.Thread(target=self._fetch_public_ip, args=(port, use_https),
                         daemon=True).start()

        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.status.configure(text="● Fut", foreground=GREEN)
        self._update_tray_icon(True)

    def _start_redirect_server(self, https_port):
        try:
            server = SecureServer(
                ("0.0.0.0", 80), RedirectHandler,
                max_connections=MAX_CONNECTIONS // 2)
        except OSError as e:
            log(f"A HTTP -> HTTPS átirányítás (80-as port) nem indítható: {e}")
            return
        server.https_port = https_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.redirect_server = server
        log("HTTP (80-as port) -> HTTPS átirányítás aktív.")

    def stop(self):
        if not self.server:
            return
        server, self.server = self.server, None
        redirect, self.redirect_server = self.redirect_server, None
        self.btn_stop.configure(state="disabled")

        def _shutdown():
            for item in (server, redirect):
                if item:
                    item.shutdown()
                    item.server_close()
            log("Szerver leállítva.")
            self._ui(self._set_stopped)

        threading.Thread(target=_shutdown, daemon=True).start()

    def _set_stopped(self):
        self.btn_start.configure(state="normal")
        self.status.configure(text="● Leállítva", foreground=RED)
        self._update_tray_icon(False)

    def _on_close(self):
        self._ip_watch_running = False
        if self.tray_icon:
            self.tray_icon.stop()
        for item in (self.server, self.redirect_server):
            if item:
                try:
                    item.shutdown()
                    item.server_close()
                except Exception:
                    pass
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
