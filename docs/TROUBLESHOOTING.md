# Hibaelhárítás

Az útmutató a `webserver_gui_v1.13.py` változathoz készült. A legtöbb hiba okát a kezelőfelület naplója jelzi: érdemes a `HIBA`, `TILTÁS`, `BLOKKOLVA`, `BELÉPÉS` és `FIGYELEM` kezdetű sorokat keresni.

## A szerver nem indul el

Lehetséges okok:

- a megadott portot más alkalmazás használja, vagy nincs jogosultság a lefoglalásához;
- a port értéke nem 1–65535 közötti szám;
- a főmappa vagy valamelyik további mappa nem létezik, illetve nem olvasható;
- két további mappa azonos URL-útvonalra vagy -aliasra vezet, vagy egy mappa neve fenntartott (`fajlok.html`, `favicon.ico`, `robots.txt`, `.well-known`, `_bejelentkezes`, `_kijelentkezes`), illetve ponttal kezdődik;
- HTTPS módban a tanúsítvány hibás, a privát kulcs nem olvasható, vagy hiányzik a `cryptography` csomag az automatikus tanúsítványhoz;
- jelszó nélküli indításnál a megerősítő kérdésre „Nem” volt a válasz.

Teendők:

1. Ellenőrizd a kezelőfelület naplóüzenetét és a hibaablakot.
2. Próbálj ki másik portot, például `8443` HTTPS-hez vagy `8080` HTTP-hez.
3. Ellenőrizd a mappák elérési útját.
4. HTTPS esetén telepítsd újra a függőségeket: `py -m pip install -r requirements.txt`.
5. Saját tanúsítványnál ellenőrizd, hogy a tanúsítvány és a hozzá tartozó kulcs elérhető és egymáshoz tartozik-e.

Port ellenőrzése (példa a 443-as porthoz):

```powershell
netstat -ano | findstr :443
```

## Nem érhető el a böngészőből a helyi hálózaton

- Ellenőrizd, hogy a program állapota **Fut**.
- HTTPS módban használd a `https://127.0.0.1/` címet, HTTP módban a `http://127.0.0.1/` címet. Egyedi port esetén add meg a `:<PORT>` részt.
- Másik eszközről használd a szervergép `ipconfig` paranccsal lekért helyi IPv4-címét.
- HTTPS önaláírt tanúsítvány esetén a böngésző figyelmeztetést mutat; ez várható.
- Ellenőrizd a Windows tűzfal bejövő TCP-szabályát.
- A gyökér URL 404-et ad, ha a főmappában nincs `index.html`: ilyenkor a `/fajlok.html` címet használd.

## Saját HTML-oldal (pl. játék, galéria) nem működik

Tünet: az oldal megjelenik, de üres vagy mozdulatlan, a böngésző konzoljában (F12) ilyen hibák láthatók: *„Blocked script execution … because the document's frame is sandboxed”*, illetve a külső betűtípus (pl. Google Fonts) betöltése blokkolva.

Ok: az oldal szkript nélküli (sandboxolt) megtekintő nézetben nyílt meg. A v1.12 óta a fájlkezelő a `.html`/`.htm` fájlokat már a saját címükön nyitja meg (pl. `/Games/game_wall.html`), a régi `fajlok.html?action=view&item=…html` címek pedig oda irányítanak át.

Teendők:

1. **Indítsd újra a programot teljesen** (tálcaikon → Kilépés, majd újraindítás); a Stop/Start nem tölti be a frissített kódot. EXE esetén az EXE-t a v1.13 forrásából újra kell építeni.
2. Frissítsd az oldalt a gyorsítótár nélkül (Ctrl+F5).
3. Ha továbbra sem működik, nyisd meg az oldalt közvetlenül: `https://<cím>/<MAPPANÉV>/<oldal>.html`.

Ha az oldal képei, szkriptjei vagy adatfájljai 403-at kapnak, ellenőrizd, hogy relatív vagy azonos szerverre mutató hivatkozással töltődnek-e be (lásd lent a 403-as hibánál), és hogy nem rejtett (ponttal kezdődő) vagy blokkolt kiterjesztésű fájlok-e.

## Bejelentkezési problémák

- **„Hibás jelszó.”** – Ellenőrizd a billentyűzetkiosztást és a Caps Lockot. Elfelejtett jelszó esetén a szervergépen a **Jelszó** gombbal állíts be újat.
- **„Túl sok hibás próbálkozás.”** – Az adott IP-ről 15 percen belül 10 hibás jelszó érkezett, ezért a bejelentkezés 15 percig tiltva van (a helyi hálózatról is). Várj, vagy indítsd újra teljesen a programot (a Stop/Start nem elég).
- **Minden böngésző kijelentkezett.** – Ez jelszócserekor, a **Kiléptetés** gomb használatakor, a szerver publikus IP-címének megváltozásakor és a v1.11-ről vagy korábbi verzióról frissítéskor szándékos. Lépj be újra.
- **Bejelentkezés után újra a belépőoldal jelenik meg.** – Ellenőrizd, hogy a böngésző engedélyezi-e a sütiket. HTTP és HTTPS között váltva újra be kell jelentkezni, mert a két mód külön sütit használ.
- **„Senki nem tud bejelentkezni” a naplóban** – a `jelszo.json` sérült. Állíts be új jelszót a **Jelszó** gombbal.
- **403 „Cross-site request refused”** – a bejelentkezési vagy kijelentkezési kérés idegen oldalról érkezett (pl. egy másik weboldalba ágyazott űrlapból). Nyisd meg közvetlenül a szerver címét.

## HTTPS-tanúsítvány hiba

- Windows alatt ellenőrizd a `%LOCALAPPDATA%\Webszerver\certs` mappát.
- A szokásos saját tanúsítványpár neve `cert.pem` és `key.pem`; a program a win-acme `<név>-chain.pem` + `<név>-key.pem` párját is felismeri.
- A tanúsítványfájl tartalmazza a teljes tanúsítványláncot (fullchain), ha a kibocsátó köztes tanúsítványt is kiadott; ennek hiányára a napló figyelmeztet.
- Ellenőrizd a lejáratot és azt, hogy a tanúsítványhoz tartozik-e a privát kulcs.
- Ha saját tanúsítvány nélkül használnád, nevezd át vagy helyezd át a hibás saját fájlpárt; a program ezután önaláírt tanúsítványt generál.
- **„a kliens nem fogadta el a tanúsítványt” a naplóban** – önaláírt tanúsítványnál ez várható. Ha az üzenet szerint a tanúsítvány nem önaláírt, gyakran IP-címre csatlakozó szkenner vagy elavult kliens okozza. Ha a saját böngésződ is hibát jelez, a tanúsítványban szereplő domainnéven nyisd meg a szervert, és ellenőrizd a lejáratot és a tanúsítványláncot.
- Győződj meg róla, hogy a `cryptography` telepítve van a programot futtató Python-környezetbe. PyInstaller EXE esetén a csomagot a build környezetében kell telepíteni, majd az EXE-t újra kell építeni.

## HTTPS/443 működik, de a HTTP-átirányítás nem

HTTPS/443 esetén a program külön HTTP-szervert indít a `80`-as porton. Ha a 80-as port foglalt vagy a programnak nincs jogosultsága használni, az átirányító szerver nem indul el; a HTTPS-szerver ettől még fut. Ellenőrizd a naplót és a tűzfalban a 80-as TCP-portot.

Egyedi HTTPS port esetén automatikus HTTP → HTTPS átirányítás nem indul. Add meg a megfelelő `https://<cím>:<PORT>/` címet közvetlenül.

## 403 – a fájl csak a fájlkezelőn vagy azonos eredetű oldalról érhető el

Ez akkor fordul elő, ha nem HTML-fájlt közvetlen URL-lel, hivatkozó oldal nélkül próbálsz megnyitni.

- Nyisd meg a `/fajlok.html` oldalt, és onnan nyisd meg vagy töltsd le a fájlt.
- Vagy hivatkozz rá a szerverről betöltött HTML-oldalból.
- Egyes böngészők vagy adatvédelmi bővítmények nem küldenek `Referer` fejlécet; ilyenkor egy HTML-oldal erőforrásai is 403-at kaphatnak. Engedélyezd az azonos webhelyen belüli `Referer` küldését.
- A könyvtárak közvetlen URL-es listázása szándékosan tiltott.

## 404 – a kért oldal vagy fájl nem található

- Ellenőrizd az URL-t és a mappa hozzáadását.
- További mappánál ellenőrizd, hogy a kiválasztott könyvtár még létezik-e, és nézd meg a naplóban a „További megosztás” sort.
- A HTML-alias a mappanévből képződik; az eleji `_` elhagyható.
- A rejtett (ponttal kezdődő vagy Windows-attribútummal rejtett) és blokkolt elemek (`.py`, `.pem`, `.key`, `.env`, `folders.txt` stb.) szándékosan nem érhetők el, rövid (8.3) néven vagy linken keresztül sem.

## 429 – túl sok kérés

- Az IP-cím elérte a percenkénti kéréskorlátot (600). Várj legalább egy percet.
- A ZIP-letöltésnél egy IP-ről egyszerre csak 1, videóátalakításnál 2 futhat. Várd meg, amíg az előző letöltés befejeződik, vagy zárd be a másik lejátszót.

## Egy kliens egyáltalán nem éri el a szervert (tiltás)

Ismétlődő hibás kérések (percenként 10 vagy óránként 20), támadási mintázatú kérések vagy hibás jelszavak után a nem helyi IP-cím ideiglenes tiltást kap (15 perc, ismétlődéskor egyre hosszabb, legfeljebb 6 óra). A kitiltott kliens kapcsolata válasz nélkül záródik.

- Keresd a naplóban a `TILTÁS` és `BLOKKOLVA` sorokat.
- Ha a `BLOKKOLVA` sorban egy saját mappád szerepel (pl. `wp-content`), nevezd át: az ilyen nevű útvonalakat a program támadásnak tekinti.
- A tiltólista csak memóriában él: a program teljes újraindítása (tálcaikon → Kilépés, majd újraindítás) törli. A Stop/Start gomb nem elég.
- A helyi hálózati címeket és a szerver saját publikus IP-jét a tiltás nem érinti.

## 503 – a szerver foglalt

Egyszerre legfeljebb 4 ZIP-letöltés, 3 videóátalakítás és 2 fájlfa-olvasás futhat. Próbáld újra néhány másodperc múlva.

## A videó nem játszható le, vagy nincs hang

- A böngészők nem minden videókonténert és kodeket támogatnak (pl. AC3/DTS hang, HEVC videó).
- Telepítsd az `ffmpeg` és `ffprobe` eszközöket a program/EXE mellé, a `%LOCALAPPDATA%\Webszerver\ffmpeg` mappába vagy a `PATH`-ra. Indításkor a napló jelzi, hogy megtalálta-e.
- A program szükség esetén élő MP4-adatfolyamot készít, és a hangsávot AAC-re alakítja. Az átalakított lejátszásban nincs felirat.
- A hivatkozó formátumú fájlokat (HLS/m3u8-, concat-lejátszási lista) a program biztonsági okból nem játssza le; a naplóban „nem lejátszható (hivatkozó) médiaformátum” üzenet jelenik meg.
- FFmpeg nélkül a böngésző által közvetlenül támogatott formátumokra korlátozódik a lejátszás. Ilyenkor töltsd le a fájlt, és nyisd meg például VLC-vel.

## Kívülről nem érhető el

- Állíts be routeres porttovábbítást a szervergép rögzített helyi IP-címére.
- A port és protokoll egyezzen a program beállításával (TCP). HTTPS/443 esetén a 80-as port is kell az automatikus átirányításhoz és a Let's Encrypt-ellenőrzéshez.
- Ellenőrizd, hogy a router WAN IP-címe nyilvános-e, és egyezik-e a megjelenített címmel.
- Dinamikus DNS (pl. No-IP) esetén ellenőrizd, hogy a domainnév a jelenlegi publikus IP-re mutat-e.
- CGNAT vagy dupla NAT esetén kérj segítséget az internetszolgáltatótól.
- Egyes szolgáltatók blokkolhatják a 80-as portot; ilyenkor az átirányítás vagy a Let's Encrypt HTTP-01 ellenőrzés nem működik.
- Routeren belüli publikus-IP-teszt NAT loopback hiányában sikertelen lehet. Próbáld mobilinternet-kapcsolatról, kikapcsolt Wi-Fi mellett.

## A publikus IP „nem elérhető”

A program több külső IP-lekérdező szolgáltatást próbál. Ellenőrizd az internetkapcsolatot, a DNS-t és a kimenő HTTPS-forgalmat. A publikus IP lekérdezése akkor is sikertelen lehet, ha a helyi webszerver működik.
