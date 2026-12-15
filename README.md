# Webszerver v1.11

Grafikus, Python 3-alapú HTTP/HTTPS-fájlszerver Windowsra. A kiválasztott főmappát és tetszőleges számú további mappát teszi elérhetővé a helyi hálózaton vagy – megfelelő hálózati beállítások mellett – az internet felől.

A v1.11 HTTPS-t, tanúsítványkezelést, opcionális jelszavas védelmet (amely a szerver publikus IP-címének megváltozásakor automatikusan kijelentkeztet mindenkit), megerősített kérés- és útvonalvédelmet (a lassú szkennerek és az ismert támadási útvonalak elleni ideiglenes IP-tiltással), valamint gazdagabb böngészős fájlkezelőt és opcionális videóátalakítást tartalmaz. A titkosított kapcsolat önmagában nem jelent felhasználói hitelesítést: **jelszó beállítása nélkül** az internetre publikált megosztott tartalmat nyilvánosnak kell tekinteni. Ha a szerver az internetről is elérhető, a jelszavas védelem bekapcsolása erősen ajánlott. Részletek: [Biztonsági tudnivalók](docs/SECURITY.md).

[Letöltés Windowsra (.exe)](https://github.com/benedeksebok/webserver/releases/)

<p align="center">
  <img src="screenshots/Webserver v1.10 screenshot.PNG" alt="Webserver v1.10 main window" width="49%"><br>
  <img src="screenshots/video stream screenshot.png" alt="Webserver v1.5 video stream" width="49%"><br>
</p>

## Funkciók

- Sötét témájú, Tkinter-alapú grafikus kezelőfelület és Windows rendszertálca-ikon.
- Publikus IP-cím lekérdezése több ellenőrzött HTTPS-szolgáltatástól, másolási lehetőséggel.
- HTTP vagy HTTPS mód; HTTPS-en TLS 1.2 vagy újabb.
- Opcionális jelszavas védelem: bejelentkezés nélkül egyetlen oldal, fájllista vagy fájl sem érhető el.
- Automatikus kijelentkeztetés: ha a szerver publikus IP-címe megváltozik, minden meglévő bejelentkezés érvénytelenné válik, és mindenkinek újra be kell lépnie.
- Saját TLS-tanúsítvány használata vagy automatikusan generált, önaláírt tanúsítvány.
- Saját HTTPS-tanúsítványok megújításának figyelése és újratöltése szerver-újraindítás nélkül; az önaláírt tanúsítvány szükség esetén induláskor újragenerálódik.
- HTTPS használatakor, 443-as porton automatikus HTTP → HTTPS átirányítás a 80-as porton.
- Főmappa és további megosztások; a további mappák útvonal- és HTML-aliasokkal is elérhetők.
- Fájlkezelő kereséssel, rendezéssel, mappák megnyitásával, fájlmegtekintéssel és letöltéssel, valamint mappák ZIP-letöltésével.
- Képek, hangfájlok, szövegek és videók böngészős megtekintése/lejátszása; opcionális FFmpeg-alapú videóátalakítás, amely tekerés után is szinkronban tartja a képet és a hangot.
- Biztonsági HTTP-fejlécek, kapcsolatszám- és időkorlát, IP-nkénti kérés-/hibakorlát ismétlődéskor növekvő ideiglenes tiltással, útvonal-ellenőrzés, rejtett és érzékeny fájlok kizárása.

## Újdonságok a v1.11-ben

A v1.10-hez képest a munkamenet-kezelés változott:

- **Kijelentkeztetés IP-váltáskor:** a program 2 percenként (`IP_WATCH_INTERVAL`) ellenőrzi a szerver publikus IP-címét. Ha az megváltozott, a munkamenet-süti aláírókulcsa újragenerálódik, így minden meglévő (akár 30 napos) bejelentkezés érvénytelenné válik, és a felhasználóknak újra meg kell adniuk a jelszót. Maga a jelszó nem változik. A konzol naplózza a változást (`régi IP -> új IP`).
- **Téves riasztás elleni védelem:** az új IP-nek két egymást követő lekérdezésben egyeznie kell, mielőtt a program kijelentkeztet. Sikertelen vagy hibás lekérdezés (pl. „nem elérhető”) nem számít IP-változásnak.
- **Újraindítást túlélő észlelés:** az utoljára megerősített IP a `jelszo.json` fájlban az új `ip` mezőben tárolódik, így az új IP-vel induló szerver is észleli a változást. Első indításkor, amikor még nincs rögzített IP, a program csak elmenti azt, és nem jelentkeztet ki senkit. A régi, `ip` mező nélküli fájl változtatás nélkül használható.
- **Jelszócsere:** megőrzi a rögzített IP-t; jelszó nélküli módban az IP-figyelés nem csinál semmit.
- **Saját IP kivétel frissítése:** a szerver saját publikus IP-je (hairpin NAT) IP-váltáskor is kikerül a kérés- és hibakorlát alól: az új IP kivétel lesz, és az esetleges tiltása feloldódik, a régi IP kivétele pedig megszűnik. Korábban ez csak induláskor történt meg, így IP-váltás után a saját új publikus IP is tiltásba futhatott.

A böngészők a sütit az adott címhez (IP-hez) kötik, ezért ha a szervert IP-cím alapján éred el, az új címen a böngésző a régi sütit amúgy sem küldi el, és a belépőoldal jelenik meg. A v1.11 azt biztosítja, hogy a régi cím sütije akkor sem válik újra érvényessé, ha a szerver később visszakapja a korábbi IP-t.

## Újdonságok a v1.10-ben

A v1.9-hez képest a hozzáférés-védelem változott:

- **Jelszavas védelem:** a főablak új **Jelszó: KI / BE** gombjával jelszó állítható be (legalább 8 karakter, kétszeri megadással), módosítható vagy kikapcsolható. A változás azonnal érvényes, a szervert nem kell újraindítani.
- **Teljes lefedés:** bekapcsolt védelemnél bejelentkezés nélkül sem a főoldal, sem a fájlkezelő és a fájllisták, sem a fájlok, videók és ZIP-letöltések nem érhetők el, a további megosztásokat is beleértve. Kivétel csak a Let's Encrypt-ellenőrzés (`/.well-known/acme-challenge/`), a `favicon.ico` és a `robots.txt`.
- **Belépőoldal:** a védett címek helyett bejelentkezési űrlap jelenik meg, sikeres belépés után a böngésző visszatér az eredetileg kért oldalra. Kijelentkezés: `/_kijelentkezes`.
- **Tartós bejelentkezés:** a böngésző 30 napig bejelentkezve marad, a szerver újraindítása után is. Jelszócserekor minden korábbi bejelentkezés érvénytelenné válik.
- **Biztonságos tárolás:** a jelszót a program nem tárolja, csak PBKDF2-SHA256 hash-ét (600 000 iteráció), a `%LOCALAPPDATA%\Webszerver\jelszo.json` fájlban, a megosztott mappákon kívül. A munkamenet-süti HMAC-aláírású, `HttpOnly`, `SameSite=Lax`, HTTPS-en `Secure` és `__Host-` előtagú. Sérült jelszófájl esetén a szerver zárva marad, amíg új jelszó nincs beállítva.
- **Próbálgatás elleni védelem:** a hibás jelszavak a meglévő hibaszámlálóba számítanak, így ismételt próbálkozásnál az IP tiltásba kerül; egyszerre legfeljebb 2 jelszó-ellenőrzés fut. A belépés utáni visszairányítás csak saját, relatív útvonalra mehet (nincs open redirect).
- **`robots.txt`:** bekapcsolt védelemnél a szerver `Disallow: /` tartalmú `robots.txt`-t ad, így a szabálykövető crawlerek nem indexelik az oldalt.
- **Tiltás nyitott kapcsolaton:** a kitiltott IP már nyitva maradt kapcsolaton keresztül sem kap választ.
- **Indítási napló:** a konzol induláskor jelzi, be van-e kapcsolva a jelszavas védelem, HTTP módban pedig figyelmeztet, hogy a jelszó titkosítatlanul utazik.

A támadási mintázatú kérések (pl. `.git/config`, `wp-login.php`) bekapcsolt védelem mellett is azonnali tiltást kapnak. A védelem a helyi hálózatról érkező kérésekre is vonatkozik; a helyi címeket és a saját publikus IP-t a tiltás továbbra sem érinti.

## Újdonságok a v1.9-ben

A v1.8-hoz képest az átalakított (ffmpeg-es) videólejátszás változott:

- **Hangcsúszás javítása tekerés után:** az átalakított adatfolyamnál a videó másolódik, a hang AAC-re kódolódik. Tekeréskor a másolt videó csak a kért pozíció előtti kulcskockától tud indulni, a hang viszont a kért időponttól indult, ezért a stream eleje hang nélkül szaladhatott (akár egy teljes kulcskocka-távolságnyi, pl. 10 másodpercig), és az időkijelzés is eltért a valós képtől.
- **Kulcskockára igazított tekerés:** a lejátszó az új `action=keyframe` végponttól kéri el a tényleges indulási időt, a szerver pedig onnan indítja az ffmpeg-et. A kép, a hang, az időkijelzés és a csúszka így egyezik. A csúszka egy kattintás után néhány másodpercet visszaugorhat a legközelebbi korábbi kulcskockára.
- **Közös indulópont:** másolt videónál a hangot sem vágja pontosan a kért időpontra (`-noaccurate_seek`, kis ráhagyással), így a stream elején legfeljebb kb. 0,5 másodpercnyi hang hiányozhat a korábbi több másodperc helyett.
- **Hosszú lejátszás:** a hang időbélyegekhez igazítása (`aresample`) védi a szinkront a lejátszás közbeni fokozatos elcsúszás ellen.
- **Terheléskorlát:** egyszerre legfeljebb 2 kulcskocka-keresés fut; érvénytelen paraméterre a szerver 400-as hibát ad.

A közvetlenül lejátszott videókat (átalakítás nélkül) és az újrakódolt videójú átalakítást a módosítás nem érinti.

## Újdonságok a v1.8-ban

A v1.6-hoz képest a visszaélés elleni védelem változott:

- **Lassú szkennerek kizárása:** a percenkénti hibaszámláló (`MAX_ERRORS_PER_MINUTE`, 10) mellett óránkénti számláló is van (`MAX_ERRORS_PER_HOUR`, 20), így a ritkán próbálkozó botok is tiltásba kerülnek.
- **Növekvő tiltási idő:** ismétlődő szabálysértésnél a tiltás 15 percről (`BAN_SECONDS`) 1 órára, 4 órára, majd legfeljebb 6 órára (`MAX_BAN_SECONDS`) nő.
- **Azonnali tiltás támadási útvonalra:** ismert router-, IoT- és CMS-exploit útvonalak (pl. `setup.cgi`, `cgi-bin`, `/SDK/webLanguage`, `wp-login.php`, `.env`, `.git`) és útvonal-bejárás (`../`) esetén. Csak az URL útvonal-részét vizsgálja, a query-t nem, mert a fájlkezelő ott küldi a fájlneveket. A fő szerveren csak akkor tilt, ha a kérés amúgy is hibával (403/404) végződött, így létező, kiszolgált tartalom soha nem váltja ki. A 80-as portos átirányítónál a kapcsolat válasz nélkül záródik.
- **Időtúllépések:** a böngészők üres, előre megnyitott kapcsolatai miatti időtúllépés csak a percenkénti számlálóba számít bele.
- **Kevesebb naplózaj:** az ismétlődő TLS-hibák IP-nként percenként legfeljebb egyszer jelennek meg a konzolon, a kihagyott darabszám jelzésével.

A helyi (privát, loopback) címekre és a szerver saját publikus IP-jére a korlátozás nem vonatkozik. A tiltólista csak memóriában él: a szerver újraindítása törli. Ha egy kliens nem éri el a szervert, a konzolban a `TILTÁS` és `BLOKKOLVA` sorokat érdemes keresni. A küszöbök a program elején, a biztonsági beállítások között módosíthatók.

## Mi változott a `webserver_gui.py`-hoz képest?

- A v1.11 IP-változáskor automatikusan kijelentkeztet mindenkit.
- A v1.10 opcionális jelszavas védelemmel zárja le a teljes tartalmat bejelentkezés nélküli elérés elől.
- A v1.9 már valódi HTTPS-kiszolgáló TLS 1.2+-szal; saját vagy automatikus önaláírt tanúsítványt használ, a saját tanúsítványok frissítését újraindítás nélkül átveszi, és HTTPS/443 esetén HTTP → HTTPS átirányítást indíthat. Az önaláírt tanúsítvány szükség esetén induláskor újragenerálódik.
- Új, alkalmazásszintű terhelés- és visszaéléskorlátok: IP-nkénti kérés-/hibaszámlálás és ideiglenes tiltás, egyidejű kapcsolatok, kérések és adatátvitel időkorlátai, párhuzamos ZIP-/videófeladatok korlátozása.
- A fájlkezelő teljes fájlfát, keresést és rendezést kínál; a böngészőben képek, hangok, szövegek és videók is megnyithatók.
- Opcionális `ffmpeg`/`ffprobe` videóelemzés és élő átalakítás került be, több hangsáv kiválasztásával; a ZIP-letöltés is adatfolyamban készül, nem a teljes archívum memóriába olvasásával.
- A megosztások induláskor a `folders.txt` fájlból is betölthetők; a v1.9 alapértelmezett módja HTTPS/443 (a korábbi változat HTTP/80-at használt).

Az alapvető GUI, a mappamegosztás és aliasok, a rendszertálca, valamint a fájlkezelő és ZIP-letöltés a korábbi változatban is megtalálható volt; a v1.9, a v1.10 és a v1.11 ezekre épít.

## Követelmények

- Windows 10/11 ajánlott.
- Python 3.8 vagy újabb.
- A `tkinter` modul (a hivatalos Windows Python-telepítő része).
- A `requirements.txt` csomagjai. A `cryptography` az automatikus HTTPS-tanúsítványhoz szükséges; a `pystray` és a Pillow a Windows tálcaikonhoz használatos.
- Opcionális videóátalakításhoz `ffmpeg` és `ffprobe` (lásd a [Telepítési útmutatót](docs/INSTALLATION.md)).

## Gyors indítás

1. Telepítsd a Pythont a [python.org](https://www.python.org/downloads/windows/) oldalról. Jelöld be az **Add Python to PATH** lehetőséget.
2. Klónozd vagy töltsd le a repositoryt.
3. Nyiss PowerShellt a projekt könyvtárában, majd telepítsd a függőségeket:

   ```powershell
   py -m pip install --upgrade pip
   py -m pip install -r requirements.txt
   ```

4. Indítsd el a v1.11-et:

   ```powershell
   py webserver_gui_v1.11.py
   ```

5. Ellenőrizd a megosztott mappákat és a portot, válaszd ki a HTTP/HTTPS módot, majd kattints a **Start** gombra.
6. Internetes elérés esetén a **Jelszó: KI** gombbal állíts be jelszót. A beállítás megmarad, a következő indításkor nem kell újra megadni.

HTTPS módban a program alapértelmezésben a 443-as portot használja, és automatikusan készít egy önaláírt tanúsítványt. A böngésző erre figyelmeztetést jelenít meg. Megbízható, saját tanúsítvány használatáról a [Konfigurációs útmutató](docs/CONFIGURATION.md) ír.

Részletes leírás: [Telepítés és indítás](docs/INSTALLATION.md).

## Webes címek és megosztások

HTTPS és alapértelmezett port esetén:

- `https://<IP>/` – a főmappa `index.html` fájlja, ha létezik.
- `https://<IP>/fajlok.html` – a böngészős fájlkezelő.
- `https://<IP>/<MAPPANÉV>/` – további megosztás útvonala.
- `https://<IP>/<mappanév>.html` – a további megosztás fájlkezelő-aliasa.
- `https://<IP>/_kijelentkezes` – kijelentkezés (bekapcsolt jelszavas védelemnél).

Bekapcsolt jelszavas védelemnél bármelyik cím a bejelentkezési oldalt mutatja, amíg a böngésző nincs bejelentkezve; az űrlap a `/_bejelentkezes` címre küldi a jelszót. A szerver publikus IP-címének megváltozása után minden böngészőnek újra be kell jelentkeznie.

Más port esetén add meg a `:<PORT>` részt is. HTTP módban a címek `http://` sémával használhatók.

Példa: az `F:\_Archive` mappa `/_Archive/` útvonalon és `/archive.html` fájlkezelő-aliasán érhető el. Az aliasok kis- és nagybetűtől függetlenek, az eleji `_` opcionális. A szerver az aliasütközést okozó megosztásokkal nem indul el.

A `/fajlok.html` fájl virtuális végpont, nem kell hozzá fizikai HTML-fájlt létrehozni. A gyökér `index.html` és a megosztott gyökér HTML-oldalai közvetlenül megnyithatók. Más fájlok megtekintése és letöltése a fájlkezelőből, illetve az azonos eredetű HTML-oldal erőforrásaként történik.

Részletek: [Konfiguráció és URL-ek](docs/CONFIGURATION.md).

## Windows tűzfal és router

A helyi hálózaton kívüli eléréshez jellemzően szükséges:

1. bejövő TCP-szabály a választott porthoz (HTTPS alapértelmezésben 443; a 443-as HTTPS mód a 80-as portot is használja átirányításhoz);
2. rögzített helyi IP-cím a szervergépnek;
3. routeres porttovábbítás a gép helyi IP-címére;
4. nyilvános WAN IP-cím. CGNAT vagy dupla NAT esetén a hagyományos porttovábbítás nem feltétlenül működik.

Ne tedd ki a szervert az internetre jelszavas védelem nélkül, illetve ha nem érted és nem vállalod a [biztonsági korlátozásokat](docs/SECURITY.md). A jelszavas védelem HTTPS módban használandó: HTTP módban a jelszó titkosítatlanul utazik.

## Opcionális videóátalakítás

Az alkalmazás böngészős lejátszója a támogatott videókat közvetlenül játssza le. Ha egy videó kodekje vagy hangsávja nem támogatott, a szervergépen elérhető `ffmpeg` és `ffprobe` segítségével a program élő MP4-adatfolyamot készíthet; a hangsáv AAC-re alakítható. Tekerésnél a szerver a kért időpontot a megelőző videó-kulcskockára igazítja, hogy a kép és a hang szinkronban maradjon (a csúszka ilyenkor néhány másodpercet visszaugorhat). Nélkülük a közvetlen lejátszás továbbra is használható, de a böngésző által nem támogatott formátumok nem biztos, hogy megszólalnak vagy lejátszhatók.

Helyezd az `ffmpeg.exe` és `ffprobe.exe` fájlokat a program/EXE mellé vagy a `%LOCALAPPDATA%\Webszerver\ffmpeg` mappába, illetve tedd mindkettőt a `PATH`-ra.

## EXE készítése

```powershell
py -m pip install pyinstaller
py -m PyInstaller --clean --onefile --noconsole --name Webszerver webserver_gui_v1.11.py
```

A kimenet a `dist\Webszerver.exe`. A `requirements.txt` függőségeit az EXE elkészítése előtt telepítsd ugyanazzal a Python-környezettel.

## Projektstruktúra

```text
.
├── webserver_gui_v1.11.py
├── webserver_gui.py
├── requirements.txt
├── LICENSE
├── README.md
├── docs/
│   ├── INSTALLATION.md
│   ├── CONFIGURATION.md
│   ├── SECURITY.md
│   └── TROUBLESHOOTING.md
└── screenshots/
```

A `webserver_gui.py` a korábbi változat; a jelenlegi dokumentáció és az indítási példák a `webserver_gui_v1.11.py` fájlra vonatkoznak.

## Licenc és közreműködés

A projekt MIT licenc alatt érhető el; részletek a [LICENSE](LICENSE) fájlban. Hibajelentéshez vagy fejlesztési javaslathoz nyiss GitHub Issue-t.

Szintaxisellenőrzés:

```powershell
py -m py_compile webserver_gui_v1.11.py
```

A repository nem tartalmaz automatikus hálózati integrációs teszteket; a működést külön, helyi és külső hálózatról is ellenőrizd.
