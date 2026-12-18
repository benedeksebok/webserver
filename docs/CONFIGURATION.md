# Konfiguráció és URL-ek

Az útmutató a `webserver_gui_v1.13.py` változathoz készült.

## Kezelőfelület

- **Publikus IP:** több külső szolgáltatást próbál sorban, TLS-tanúsítvány-ellenőrzéssel; 2 percenként újra ellenőrzi.
- **Másolás:** az érvényes, megjelenített IP-címet a vágólapra másolja.
- **Port:** 1–65535 közötti TCP-port. HTTPS alapértelmezése `443`, HTTP alapértelmezése `80`.
- **HTTPS:** bekapcsolva HTTPS/TLS-kiszolgálás történik; kikapcsolva a forgalom HTTP-n, titkosítás nélkül halad.
- **Mappa / További mappa:** a fő webgyökér és a további megosztások; a `+` gomb új sort ad hozzá, a `−` gomb eltávolítja.
- **Tallózás…:** mappa kiválasztása párbeszédablakból.
- **Start / Stop:** a szerver indítása és leállítása. Jelszó nélküli indításnál a program megerősítést kér.
- **Jelszó: KI / BE:** jelszó beállítása (legalább 8 karakter, kétszeri megadással), cseréje, vagy üresen hagyva a védelem kikapcsolása. A változás azonnal érvényes, a szervert nem kell újraindítani. Jelszócserekor mindenki kijelentkezik.
- **Kiléptetés:** minden bejelentkezett böngésző kijelentkeztetése, a jelszó megtartásával.
- **Állapotjelzés és napló:** a szerver állapotát, IP-lekérdezését, kéréseit, bejelentkezéseit, tiltásait, tanúsítványát és hibáit mutatja (legfeljebb 2000 sor).
- **Log törlése:** törli a kezelőfelületen látható naplót.

HTTPS módnál a port `80`-ról `443`-ra, HTTP módnál a `443`-ról `80`-ra vált automatikusan, ha éppen az alapértelmezett másik port van beállítva. Más port megadható.

Windowson a kis méretre állított ablak a rendszertálcára kerül. A tálcaikon zöld, ha a szerver fut, piros, ha le van állítva; menüjéből az ablak visszaállítható, vagy a program bezárható.

## Főmappa és további megosztások

Alapértelmezésként a főmappa a program (`.py` fájl, illetve csomagolt EXE) melletti **`www`** almappa. Ha nem létezik, a program indításkor létrehozza egy egyszerű `index.html` fájllal.

Ha a program mellett `folders.txt` található, a program az első nem üres sort főmappaként, a többi nem üres sort további megosztásként olvassa be (UTF-8 kódolás). A fájl automatikus mentése nem része a programnak. Példa:

```text
D:\Web\www
F:\Filmek
F:\_Archive
```

A főmappa gyökér URL-je `/`. Ha van ott `index.html` (vagy `index.htm`), a gyökér URL azt jeleníti meg. A `/fajlok.html` virtuális fájlkezelő-oldal, nem szükséges hozzá fizikai fájlt létrehozni.

A további megosztás neve a kiválasztott könyvtár utolsó eleme:

| Kiválasztott mappa | Mappaútvonal | Fájlkezelő-alias |
|---|---|---|
| `C:\Filmek` | `/Filmek/` | `/filmek.html` |
| `F:\_Archive` | `/_Archive/` | `/archive.html` és `/_archive.html` |

- A mappaútvonalak és HTML-aliasok kis- és nagybetűtől függetlenek. A HTML-alias képzésénél a mappanév eleji `_` elhagyható.
- A `/Filmek` (záró `/` nélküli) cím a `/Filmek/` címre irányít, hogy a megosztás `index.html` oldalának relatív hivatkozásai helyesen működjenek.
- Két további mappa nem használhat egymással ütköző útvonalat vagy aliast.
- Fenntartott, nem használható mappanevek: `fajlok.html`, `favicon.ico`, `robots.txt`, `.well-known`, `_bejelentkezes`, `_kijelentkezes`. Ponttal kezdődő (rejtett) mappa sem osztható meg.

## Webes címek

| Cím | Leírás |
|---|---|
| `/` | a főmappa `index.html` oldala |
| `/fajlok.html` | a főmappa fájlkezelője |
| `/fajlok.html?path=<almappa>` | a fájlkezelő egy almappától indítva |
| `/<MAPPANÉV>/` | további megosztás (`index.html`, ha van) |
| `/<MAPPANÉV>/fajlok.html` vagy `/<mappanév>.html` | a további megosztás fájlkezelője |
| `/<útvonal>/oldal.html` | bármely megosztott HTML-oldal közvetlenül |
| `/_bejelentkezes` | a bejelentkezési űrlap célcíme (POST) |
| `/_kijelentkezes` | kijelentkezés: megerősítő gomb, majd POST kérés |
| `/.well-known/acme-challenge/<token>` | Let's Encrypt HTTP-01 ellenőrzés |

Más port esetén add meg a `:<PORT>` részt is. HTTP módban a címek `http://` sémával használhatók.

## Jelszavas védelem

Bekapcsolt védelemnél bármelyik cím a bejelentkezési oldalt mutatja, amíg a böngésző nincs bejelentkezve; sikeres belépés után a böngésző visszatér az eredetileg kért oldalra. Bejelentkezés nélkül csak a Let's Encrypt-ellenőrzés, a `favicon.ico` és a `robots.txt` (`Disallow: /`) érhető el.

A bejelentkezés 14 napig marad érvényes ugyanabban a böngészőben. Az érvényesség a program elején az `AUTH_SESSION_DAYS` értékkel módosítható. Részletek: [Biztonsági tudnivalók](SECURITY.md#jelszavas-védelem-és-munkamenetek).

## Fájlkezelő

A fájlkezelő beolvassa a megosztott mappa fájlfáját (legfeljebb 100 000 elemet és 15 szintet). Lehet benne az összes almappában név szerint keresni, név/típus/méret/dátum szerint rendezni, mappákat kinyitni és becsukni, fájlokat megtekinteni vagy letölteni (`⬇`), mappákat pedig ZIP-ként letölteni.

Megnyitás típus szerint:

| Fájltípus | Viselkedés |
|---|---|
| Kép, hang, videó, szöveg (`txt`, `md`, `log`, `csv`, `json` …) | beépített megjelenítő / lejátszó |
| HTML (`.html`, `.htm`) | megnyitás a saját címén, teljes weboldalként |
| PDF, Office-dokumentum, kód stb. | megnyitás a böngészőben (`?action=view`) |
| SVG, XML | megnyitás sandboxban (szkript nélkül) |
| Tömörített fájl, alkalmazás, felirat, ismeretlen típus | letöltés |

A `fajlok.html?action=view&item=<fájl>.html` formájú régi címek a HTML-oldal saját címére irányítanak.

A közvetlen könyvtárlistázás tiltott. A szerver rejtett elemeket, szimbolikus linkeket és meghatározott érzékeny kiterjesztéseket/neveket nem jelenít meg és nem szolgál ki. Részletek: [Biztonsági tudnivalók](SECURITY.md#fájl--és-útvonalvédelem).

## Közvetlen HTML- és erőforrás-kiszolgálás

- A gyökér `index.html` automatikusan betöltődik.
- A megosztott mappák bármely `.html`/`.htm` oldala közvetlenül megnyitható, szkriptjeivel együtt. **Csak megbízható HTML-fájlt tegyél megosztott mappába.**
- A HTML-oldalak erőforrásai (CSS, JavaScript, képek, betűtípusok, hang- és médiafájlok, JSON-adatok) közvetlenül kiszolgálhatók, ha a kérés azonos eredetű `Referer` fejlécet tartalmaz – vagyis ha egy, a szerverről betöltött oldal hivatkozik rájuk.
- Más fájlok a fájlkezelőből nézhetők meg vagy tölthetők le; puszta közvetlen URL-kérésük 403 választ kap.
- A szerver támogatja a részleges letöltést (`Range`, videótekeréshez) és a böngésző-gyorsítótárat (`Last-Modified` / `304 Not Modified`).

## Tanúsítványok

HTTPS használatakor a program elsőként az elérhető saját tanúsítványt próbálja betölteni, különben önaláírtat generál. A tanúsítványkönyvtár:

```text
%LOCALAPPDATA%\Webszerver\certs        (Windows)
~/.webszerver/certs                     (Linux/macOS)
```

Használható fájlpárok:

- `cert.pem` + `key.pem`;
- win-acme által készített `<név>-chain.pem` + `<név>-key.pem`.

A legutóbb módosított, betölthető saját tanúsítvány kap elsőbbséget. A program percenként ellenőrzi a tanúsítványfájlok változását, és az új tanúsítványt újraindítás nélkül betölti. A naplóban megjelenik a kiadó, a nevek, a lejárat, és figyelmeztetés, ha a köztes tanúsítványlánc hiányzik vagy a tanúsítvány lejárt.

Ha HTTPS mellett a port `443`, a program a `80`-as porton is elindít egy átirányító szervert (HTTP → HTTPS). A `/.well-known/acme-challenge/` útvonal a Let's Encrypt HTTP-01 ellenőrzését támogatja; win-acme-ban válaszd a „Save verification files on path” lehetőséget, és add meg a naplóban kiírt `acme-webroot` mappát.

## Biztonsági korlátok módosítása

A korlátok a program elején, a „Biztonsági beállítások” részben, illetve a „Jelszavas védelem” résznél módosíthatók:

| Beállítás | Alapérték |
|---|---|
| `MAX_CONNECTIONS` / `MAX_CONNECTIONS_PER_IP` | 100 / 16 |
| `MAX_ZIP_PER_IP` / `MAX_TRANSCODE_PER_IP` | 1 / 2 |
| `MAX_REQUESTS_PER_MINUTE` | 600 |
| `MAX_ERRORS_PER_MINUTE` / `MAX_ERRORS_PER_HOUR` | 10 / 20 |
| `BAN_SECONDS` / `MAX_BAN_SECONDS` | 15 perc / 6 óra |
| `MAX_LOGIN_FAILURES` / `LOGIN_FAILURE_WINDOW` / `LOGIN_LOCK_SECONDS` | 10 / 15 perc / 15 perc |
| `REQUEST_TIMEOUT` / `TRANSFER_TIMEOUT` | 20 mp / 300 mp |
| `MAX_TREE_ENTRIES` / `MAX_TREE_DEPTH` | 100 000 / 15 |
| `AUTH_SESSION_DAYS` | 14 |
| `AUTH_MIN_LENGTH` | 8 |
| `IP_WATCH_INTERVAL` | 120 mp |

Módosítás után a programot újra kell indítani (EXE esetén újra kell építeni).

## Videó és FFmpeg

Ha elérhető az `ffmpeg` és `ffprobe`, a fájlkezelő elemzi a videót, felismeri a közvetlenül lejátszható formátumokat, és szükség esetén élő MP4-adatfolyamot készít. Az átalakított lejátszás AAC (sztereó) hangsávot használ, több hangsáv esetén választást kínál (a magyar sáv az alapértelmezett, ha van), de feliratot nem tartalmaz. A H.264 (8 bites) videó átkódolás nélkül másolódik, más kodek H.264-re kódolódik (legfeljebb 1920 px szélességgel). FFmpeg nélkül csak a böngésző által közvetlenül támogatott formátumok játszhatók le; közvetlen lejátszásnál az azonos nevű `.vtt` felirat automatikusan betöltődik.

A program a program/EXE mappájában, a `%LOCALAPPDATA%\Webszerver\ffmpeg` mappában (vagy annak `bin` almappájában) és a `PATH`-on keresi az FFmpeg-eszközöket. A hivatkozó formátumú fájlokat (pl. HLS/m3u8-lejátszási lista) biztonsági okból nem játssza le. További információ: [Telepítés és indítás](INSTALLATION.md#8-opcionális-ffmpeg-videóátalakításhoz).

## Publikus IP és külső elérés

A publikus IP kijelzése nem konfigurálja a routert, és nem bizonyítja, hogy a szerver kívülről elérhető. Külső eléréshez tűzfalszabály és routeres TCP-porttovábbítás szükséges; CGNAT vagy dupla NAT esetén a szolgáltató közreműködése is kellhet. Változó IP-cím esetén dinamikus DNS-szolgáltatás (pl. No-IP) használható; HTTPS-hez a domainnévre kiállított tanúsítvány kell.
