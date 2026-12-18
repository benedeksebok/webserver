# Webszerver v1.13

Grafikus, Python 3-alapú HTTP/HTTPS-fájlszerver Windowsra. A kiválasztott főmappát és tetszőleges számú további mappát teszi elérhetővé a helyi hálózaton vagy – megfelelő hálózati beállítások mellett – az internet felől.

A program HTTPS-t, tanúsítványkezelést, opcionális jelszavas védelmet, visszaélés elleni IP-korlátozást, böngészős fájlkezelőt és opcionális videóátalakítást tartalmaz. A v1.13 a WordPress-szkennerek azonnali tiltásával és pontosabb tanúsítvány-naplózással egészíti ki a v1.12 biztonsági javításait (részletek lent).

A titkosított kapcsolat önmagában nem jelent felhasználói hitelesítést: **jelszó beállítása nélkül** az internetre publikált megosztott tartalmat nyilvánosnak kell tekinteni. Ha a szerver az internetről is elérhető, kapcsold be a jelszavas védelmet. Részletek: [Biztonsági tudnivalók](docs/SECURITY.md).

[Letöltés Windowsra (.exe)](https://github.com/benedeksebok/webserver/releases/)

<p align="center">
  <img src="screenshots/Webserver v1.12 screenshot.PNG" alt="Webserver main window" width="49%"><br>
  <img src="screenshots/video stream screenshot.png" alt="Webserver video stream" width="49%"><br>
</p>

## Funkciók

- Sötét témájú, Tkinter-alapú grafikus kezelőfelület és Windows rendszertálca-ikon.
- Publikus IP-cím lekérdezése több ellenőrzött HTTPS-szolgáltatástól, másolási lehetőséggel.
- HTTP vagy HTTPS mód; HTTPS-en TLS 1.2 vagy újabb, csak ECDHE-kulcscserével és AEAD-titkosítókkal.
- Saját TLS-tanúsítvány (win-acme / Let's Encrypt neveket is felismer) vagy automatikusan generált, önaláírt tanúsítvány; a megújított saját tanúsítványt újraindítás nélkül átveszi.
- HTTPS használatakor, 443-as porton automatikus HTTP → HTTPS átirányítás a 80-as porton.
- Opcionális jelszavas védelem: bejelentkezés nélkül egyetlen oldal, fájllista vagy fájl sem érhető el.
- Visszavonható munkamenetek: a kijelentkezés a sütit a szerveren is érvényteleníti, a **Kiléptetés** gomb pedig mindenkit kijelentkeztet. A szerver publikus IP-címének megváltozásakor is mindenki kijelentkezik.
- Főmappa és további megosztások; a további mappák útvonal- és HTML-aliasokkal is elérhetők.
- Fájlkezelő kereséssel, rendezéssel, mappák megnyitásával, fájlmegtekintéssel és letöltéssel, valamint mappák ZIP-letöltésével.
- Képek, hangfájlok, szövegek és videók böngészős megtekintése/lejátszása; opcionális FFmpeg-alapú videóátalakítás, amely tekerés után is szinkronban tartja a képet és a hangot.
- Védelmek: biztonsági HTTP-fejlécek, kapcsolatszám- és időkorlát (összesen és IP-nként), IP-nkénti kérés-/hibakorlát ismétlődéskor növekvő ideiglenes tiltással, támadási útvonalak azonnali tiltása, útvonal-ellenőrzés, rejtett és érzékeny fájlok kizárása.

## Újdonságok a v1.13-ban

- **WordPress-szkennerek azonnali tiltása:** a `wp-content`, `wp-includes` és `wp-json` útvonalak felkerültek a támadási mintalistára (a `wp-admin`, `wp-login.php` és `xmlrpc.php` már korábban is rajta volt). Bekapcsolt jelszavas védelemnél a be nem jelentkezett kliens már az első ilyen kérésért tiltást kap; korábban ezekre a bejelentkezési oldal (401) ment ki, ami nem számított hibának.
- **Pontosabb tanúsítványüzenet:** ha egy kliens nem fogadja el a tanúsítványt, a napló megkülönbözteti az önaláírt és a saját (pl. Let's Encrypt) tanúsítványt. Korábban mindkét esetben az önaláírt tanúsítványra utalt.

> **Megosztott mappák neve:** ne ossz meg `wp-content`, `wp-includes` vagy `wp-json` nevű mappát (almappaként se), mert a be nem jelentkezett látogatót már a megnyitása is kitiltja.

> **Frissítés v1.12-ről:** a jelszó, a beállítások és a bejelentkezések megmaradnak.

## Újdonságok a v1.12-ben

A v1.11-hez képest a változások biztonsági javítások:

- **Rejtett fájlok szigorúbb szűrése:** a ponttal kezdődő elemek (pl. `.git`, `.env`), a `folders.txt` és az érzékeny kiterjesztések (`.pem`, `.key`, `.py` stb.) szűrése most a feloldott, valódi útvonal minden elemére is lefut. Így Windows rövid (8.3) néven (pl. `GIT~1`, `FOLDER~1.TXT`) vagy szimbolikus linken át sem érhetők el.
- **HTML-oldalak a saját címükön:** a fájlkezelő a `.html`/`.htm` fájlokat a saját címükön nyitja meg (pl. `/Games/game_wall.html`), a régi `fajlok.html?action=view&item=…html` címek pedig oda irányítanak át. Így az oldalak szkriptjei futnak, és a relatív hivatkozásaik (pl. a mappában lévő játékok, képek) helyesen működnek. A `.htm` fájlok is közvetlenül megnyithatók.
- **Sandbox az SVG/XML megtekintéshez (tárolt XSS ellen):** a fájlkezelőből megtekintett SVG-, XML- és hasonló „aktív” fájlok `Content-Security-Policy: sandbox` fejlécet kapnak, így a bennük lévő szkript nem futhat a szerver nevében.
- **Saját fájlkiszolgálás:** a szerver a már ellenőrzött útvonalról maga szolgálja ki a fájlokat (Range-, `Last-Modified`- és 304-támogatással). Ezzel megszűnt a további megosztásoknál előforduló kettős URL-dekódolás: a `%` jelet tartalmazó fájlnevek is megnyílnak. A `/Mappanév` cím most `/Mappanév/`-re irányít.
- **IP-nkénti terheléskorlát:** egy (nem helyi) IP-ről egyszerre legfeljebb 16 kapcsolat, 1 ZIP-letöltés és 2 videóátalakítás futhat, így egyetlen kliens nem foglalhatja le a szerver összes erőforrását.
- **ffprobe-korlát:** egyszerre legfeljebb 3 videóelemzés és 2 kulcskocka-keresés fut; HEAD kérésre nem indul ffmpeg. Az `inf`/`nan` időparamétert a szerver 400-as hibával elutasítja.
- **Lejátszási listák tiltása:** a HLS-, concat- és hasonló hivatkozó formátumú „videókat” a program nem játssza le, így egy álcázott lejátszási lista nem olvashat be más helyi fájlokat az ffmpeg-en keresztül.
- **Jelszópróbálgatás a helyi hálózatról is korlátozott:** 10 hibás jelszó után 15 percig nem lehet bejelentkezni az adott IP-ről. Ez a helyi hálózatra és reverse proxy / tunnel mögötti működésre is vonatkozik (az IP-tiltás továbbra sem érinti a helyi címeket).
- **Visszavonható munkamenetek:** a süti egyedi munkamenet-azonosítót tartalmaz. Kijelentkezéskor ez visszavonási listára kerül (a szerver újraindítása után is), így a süti egy ellopott példánya sem használható tovább. Új **Kiléptetés** gomb: minden bejelentkezett böngészőt kijelentkeztet. A bejelentkezés 30 helyett **14 napig** érvényes.
- **CSRF elleni védelem:** a kijelentkezés csak POST kéréssel működik (a `/_kijelentkezes` cím megerősítő űrlapot mutat). Idegen oldalról érkező bejelentkezési/kijelentkezési POST-ot a szerver elutasít (`Origin` / `Sec-Fetch-Site` ellenőrzés).
- **Szigorúbb fájljogosultságok (Linux/macOS):** a `jelszo.json` `0600`, a tanúsítványmappa `0700` jogosultságot kap; a régebbi, tágabb jogú fájlokat a program javítja.
- **Biztonságosabb alapbeállítás:** az alapértelmezett főmappa a program melletti `www` almappa (nem maga a programmappa). Jelszó nélküli indításnál a program figyelmeztet, és megerősítést kér.
- **HTTP/1.1 keep-alive:** egy kapcsolaton több kérés is mehet, így kevesebb TLS-kézfogás kell. A böngészők nyitva tartott, üres kapcsolatainak időtúllépése nem számít hibának.
- **Kisebb javítások:** a Tkinter-hívások csak a fő szálon futnak (ritka összeomlások ellen); a `shutil.which` nem keres az aktuális mappában; szigorúbb `Host`-ellenőrzés a 80-as porton; a `.well-known`, `robots.txt`, `_bejelentkezes`, `_kijelentkezes` nevű és a ponttal kezdődő mappák nem oszthatók meg; a tanúsítvány-figyelmeztetések nyilvántartása nem nő korlátlanul; a hivatkozó oldal (`Referer`) nélküli 403-as válaszok nem vezetnek kitiltáshoz.

> **Frissítés v1.11-ről:** a süti formátuma megváltozott, ezért a frissítés után mindenkinek újra be kell jelentkeznie. A jelszó és a beállítások megmaradnak. Ha eddig a programmappát osztottad meg alapértelmezésként, a `folders.txt` első sorában add meg a kívánt főmappát, vagy válaszd ki a felületen.

## Követelmények

- Windows 10/11 ajánlott.
- Python 3.8 vagy újabb.
- A `tkinter` modul (a hivatalos Windows Python-telepítő része).
- A `requirements.txt` csomagjai: a `cryptography` az automatikus HTTPS-tanúsítványhoz, a `pystray` és a `Pillow` a Windows tálcaikonhoz, a `certifi` a publikus IP ellenőrzött lekérdezéséhez kell.
- Opcionális videóátalakításhoz `ffmpeg` és `ffprobe` (lásd a [Telepítési útmutatót](docs/INSTALLATION.md)).

## Gyors indítás

1. Telepítsd a Pythont a [python.org](https://www.python.org/downloads/windows/) oldalról. Jelöld be az **Add Python to PATH** lehetőséget.
2. Klónozd vagy töltsd le a repositoryt.
3. Nyiss PowerShellt a projekt könyvtárában, majd telepítsd a függőségeket:

   ```powershell
   py -m pip install --upgrade pip
   py -m pip install -r requirements.txt
   ```

4. Indítsd el a v1.13-at:

   ```powershell
   py webserver_gui_v1.13.py
   ```

5. Ellenőrizd a megosztott mappákat (alapértelmezés: a program melletti `www` mappa, amelyet a program szükség esetén létrehoz) és a portot, válaszd ki a HTTP/HTTPS módot.
6. Internetes elérés esetén a **Jelszó: KI** gombbal állíts be jelszót (legalább 8 karakter). A beállítás megmarad, a következő indításkor nem kell újra megadni.
7. Kattints a **Start** gombra. Jelszó nélkül a program megerősítést kér.

HTTPS módban a program alapértelmezésben a 443-as portot használja, és automatikusan készít egy önaláírt tanúsítványt. A böngésző erre figyelmeztetést jelenít meg. Megbízható, saját tanúsítvány használatáról a [Konfigurációs útmutató](docs/CONFIGURATION.md) ír.

Részletes leírás: [Telepítés és indítás](docs/INSTALLATION.md).

## A kezelőfelület

| Elem | Feladat |
|---|---|
| **Publikus IP** / **Másolás** | A szerver publikus IP-címe; a gomb a vágólapra másolja. |
| **Port**, **HTTPS** | A figyelt port; HTTPS-re váltáskor 443, HTTP-re váltáskor 80 az alapértelmezés. |
| **Mappa** / **További mappa** | A főmappa és a további megosztások (`+` / `−` gombbal bővíthető). |
| **Start** / **Stop** | A szerver indítása és leállítása. |
| **Jelszó: KI / BE** | Jelszó beállítása, cseréje vagy (üresen hagyva) kikapcsolása. Jelszócserekor mindenki kijelentkezik. |
| **Kiléptetés** | Minden bejelentkezett böngésző kijelentkeztetése (pl. elveszett eszköz esetén); a jelszó nem változik. |
| **Log törlése** | A konzol ürítése. |

Windowson a kis méretre állított ablak a rendszertálcára kerül; a tálcaikon zöld, ha a szerver fut, és piros, ha le van állítva.

## Webes címek és megosztások

HTTPS és alapértelmezett port esetén:

- `https://<IP>/` – a főmappa `index.html` (vagy `index.htm`) fájlja, ha létezik.
- `https://<IP>/fajlok.html` – a böngészős fájlkezelő.
- `https://<IP>/<MAPPANÉV>/` – további megosztás útvonala.
- `https://<IP>/<mappanév>.html` – a további megosztás fájlkezelő-aliasa.
- `https://<IP>/_kijelentkezes` – kijelentkezés (megerősítő gombbal; bekapcsolt jelszavas védelemnél).

Bekapcsolt jelszavas védelemnél bármelyik cím a bejelentkezési oldalt mutatja, amíg a böngésző nincs bejelentkezve; az űrlap a `/_bejelentkezes` címre küldi a jelszót. Kivétel csak a Let's Encrypt-ellenőrzés (`/.well-known/acme-challenge/`), a `favicon.ico` és a `robots.txt` (`Disallow: /`).

Más port esetén add meg a `:<PORT>` részt is. HTTP módban a címek `http://` sémával használhatók.

Példa: az `F:\_Archive` mappa `/_Archive/` útvonalon és `/archive.html` fájlkezelő-aliasán érhető el. Az aliasok kis- és nagybetűtől függetlenek, az eleji `_` opcionális. A szerver az aliasütközést okozó vagy fenntartott nevű megosztásokkal nem indul el.

A `/fajlok.html` virtuális végpont, nem kell hozzá fizikai HTML-fájlt létrehozni. A megosztott mappák `.html`/`.htm` oldalai közvetlenül megnyithatók, és szkriptjeik futnak – ezért ezekbe a mappákba csak megbízható HTML-fájlt tegyél. Más fájlok megtekintése és letöltése a fájlkezelőből, illetve az azonos eredetű HTML-oldal erőforrásaként (képek, CSS, JavaScript stb.) történik. Ez utóbbi a hivatkozó oldal (`Referer`) alapján dől el, ami csak a közvetlen linkelést nehezíti, nem hozzáférés-védelem; a valódi védelem a jelszó.

### Mappák betöltése fájlból

A program melletti `folders.txt` fájl soronként egy mappát tartalmazhat: az első sor a főmappa, a többi a további megosztások. A fájl maga soha nem szolgálható ki.

Részletek: [Konfiguráció és URL-ek](docs/CONFIGURATION.md).

## Biztonsági beállítások

A korlátok a program elején, a „Biztonsági beállítások” részben módosíthatók:

| Beállítás | Alapérték | Jelentés |
|---|---|---|
| `MAX_CONNECTIONS` | 100 | Egyidejű kapcsolatok összesen |
| `MAX_CONNECTIONS_PER_IP` | 16 | Egyidejű kapcsolatok egy (nem helyi) IP-ről |
| `MAX_ZIP_PER_IP` / `MAX_TRANSCODE_PER_IP` | 1 / 2 | Párhuzamos ZIP-letöltés / videóátalakítás egy IP-ről |
| `MAX_REQUESTS_PER_MINUTE` | 600 | Kérések percenként IP-nként |
| `MAX_ERRORS_PER_MINUTE` / `MAX_ERRORS_PER_HOUR` | 10 / 20 | Hibás kérések, amelyek felett az IP tiltásba kerül |
| `BAN_SECONDS` / `MAX_BAN_SECONDS` | 15 perc / 6 óra | Első tiltás hossza / ismétlődő tiltás felső határa |
| `MAX_LOGIN_FAILURES` / `LOGIN_LOCK_SECONDS` | 10 / 15 perc | Hibás jelszavak (15 percen belül), majd a bejelentkezés letiltásának hossza |
| `AUTH_SESSION_DAYS` | 14 | Ennyi napig marad bejelentkezve egy böngésző |
| `REQUEST_TIMEOUT` / `TRANSFER_TIMEOUT` | 20 / 300 mp | Kérés-, illetve letöltés közbeni időkorlát |

A helyi (privát, loopback) címekre és a szerver saját publikus IP-jére az IP-tiltás és az IP-nkénti korlátok nem vonatkoznak, a bejelentkezési korlát viszont igen. A tiltólista csak memóriában él: a program teljes újraindítása törli (a Stop/Start nem). Ha egy kliens nem éri el a szervert, a konzolban a `TILTÁS`, `BLOKKOLVA` és `BELÉPÉS` sorokat érdemes keresni.

### Tárolt adatok

Minden érzékeny adat a megosztott mappákon kívül, a `%LOCALAPPDATA%\Webszerver\` mappában (Linux/macOS: `~/.webszerver/`) van:

- `jelszo.json` – a jelszó PBKDF2-SHA256 hash-e (600 000 iteráció), a munkamenet-aláírókulcs, az utoljára észlelt publikus IP és a visszavont munkamenetek. Maga a jelszó sehol nincs tárolva. Sérült fájl esetén a szerver zárva marad, amíg új jelszó nincs beállítva.
- `certs\` – a TLS-tanúsítványok (`cert.pem` + `key.pem`, vagy win-acme `<név>-chain.pem` + `<név>-key.pem`; ennek hiányában az önaláírt tanúsítvány).
- `acme-webroot\` – a Let's Encrypt ellenőrző fájljai (win-acme: „Save verification files on path”).
- `ffmpeg\` – opcionális helye az `ffmpeg`/`ffprobe` programoknak.

## Windows tűzfal és router

A helyi hálózaton kívüli eléréshez jellemzően szükséges:

1. bejövő TCP-szabály a választott porthoz (HTTPS alapértelmezésben 443; a 443-as HTTPS mód a 80-as portot is használja átirányításhoz és a Let's Encrypt-ellenőrzéshez);
2. rögzített helyi IP-cím a szervergépnek;
3. routeres porttovábbítás a gép helyi IP-címére;
4. nyilvános WAN IP-cím. CGNAT vagy dupla NAT esetén a hagyományos porttovábbítás nem feltétlenül működik.

Ne tedd ki a szervert az internetre jelszavas védelem nélkül, illetve ha nem érted és nem vállalod a [biztonsági korlátozásokat](docs/SECURITY.md). A jelszavas védelem HTTPS módban használandó: HTTP módban a jelszó titkosítatlanul utazik.

## Opcionális videóátalakítás

A böngészős lejátszó a támogatott videókat közvetlenül játssza le. Ha egy videó kodekje vagy hangsávja nem támogatott (pl. AC3/DTS hang), a szervergépen elérhető `ffmpeg` és `ffprobe` segítségével a program élő MP4-adatfolyamot készít; a hang AAC-re alakul, több hangsáv esetén választható. Tekerésnél a szerver a kért időpontot a megelőző videó-kulcskockára igazítja, hogy a kép és a hang szinkronban maradjon (a csúszka ilyenkor néhány másodpercet visszaugorhat).

Helyezd az `ffmpeg.exe` és `ffprobe.exe` fájlokat a program/EXE mellé vagy a `%LOCALAPPDATA%\Webszerver\ffmpeg` mappába, illetve tedd mindkettőt a `PATH`-ra. A programmappa csak a te felhasználód számára legyen írható, mert az ott talált `ffmpeg.exe` fut le.

Hivatkozó formátumú fájlokat (HLS/m3u8-, concat-lejátszási lista) a program biztonsági okból nem játszik le.

## EXE készítése

```powershell
py -m pip install pyinstaller
py -m PyInstaller --clean --onefile --noconsole --name Webszerver webserver_gui_v1.13.py
```

A kimenet a `dist\Webszerver.exe`. A `requirements.txt` függőségeit az EXE elkészítése előtt telepítsd ugyanazzal a Python-környezettel. Ha `.spec` fájlt használsz, abban is frissítsd a forrásfájl nevét.

## Projektstruktúra

```text
.
├── webserver_gui_v1.13.py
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

A `webserver_gui.py` a korábbi változat; a jelenlegi dokumentáció és az indítási példák a `webserver_gui_v1.13.py` fájlra vonatkoznak.

## Korábbi változások

- **v1.12:** biztonsági kiadás; részletesen lásd fent, az [Újdonságok a v1.12-ben](#újdonságok-a-v112-ben) részben.
- **v1.11:** automatikus kijelentkeztetés a szerver publikus IP-címének megváltozásakor (két egymást követő lekérdezéssel megerősítve, a `jelszo.json` `ip` mezőjében tárolva); a saját publikus IP kivétele IP-váltáskor is frissül.
- **v1.10:** opcionális jelszavas védelem a teljes tartalomra, belépőoldal, HMAC-aláírású `HttpOnly`/`SameSite=Lax`/`__Host-` süti, PBKDF2-hash, `robots.txt`, tiltás nyitott kapcsolaton is.
- **v1.9:** kulcskockára igazított tekerés az átalakított videóknál (`action=keyframe`), hangcsúszás javítása, `aresample` a hosszú lejátszás szinkronjáért.
- **v1.8:** óránkénti hibaszámláló a lassú szkennerek ellen, növekvő tiltási idő, ismert támadási útvonalak azonnali tiltása, kevesebb naplózaj.
- **v1.1–v1.6:** HTTPS (TLS 1.2+), saját és önaláírt tanúsítvány, tanúsítványfigyelés, HTTP → HTTPS átirányítás, további megosztások és aliasok, teljes fájlfás fájlkezelő, médialejátszás, adatfolyamos ZIP-letöltés, `folders.txt`.

## Licenc és közreműködés

A projekt MIT licenc alatt érhető el; részletek a [LICENSE](LICENSE) fájlban. Hibajelentéshez vagy fejlesztési javaslathoz nyiss GitHub Issue-t.

Szintaxisellenőrzés:

```powershell
py -m py_compile webserver_gui_v1.13.py
```

A repository nem tartalmaz automatikus hálózati integrációs teszteket; a működést külön, helyi és külső hálózatról is ellenőrizd.
