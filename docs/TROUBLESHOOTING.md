# Hibaelhárítás

## A szerver nem indul el

Lehetséges okok:

- a megadott portot más alkalmazás használja, vagy nincs jogosultság a lefoglalásához;
- a port értéke nem 1–65535 közötti szám;
- a főmappa vagy valamelyik további mappa nem létezik, illetve nem olvasható;
- két további mappa azonos URL-aliasra vezet;
- HTTPS módban a tanúsítvány hibás, a privát kulcs nem olvasható, vagy hiányzik a `cryptography` csomag az automatikus tanúsítványhoz.

Teendők:

1. Ellenőrizd a kezelőfelület naplóüzenetét.
2. Próbálj ki másik portot, például `8443` HTTPS-hez vagy `8080` HTTP-hez.
3. Ellenőrizd a mappák elérési útját.
4. HTTPS esetén telepítsd újra a függőségeket: `py -m pip install -r requirements.txt`.
5. Saját tanúsítványnál ellenőrizd, hogy a tanúsítvány és a hozzá tartozó kulcs elérhető és egymáshoz tartozik-e.

Port ellenőrzése (példa a 443-as porthoz), parancssorban:

```powershell
netstat -ano | findstr :443
```

## Nem érhető el a böngészőből a helyi hálózaton

- Ellenőrizd, hogy a program állapota **Fut**.
- HTTPS módban használd a `https://127.0.0.1/` címet, HTTP módban a `http://127.0.0.1/` címet. Egyedi port esetén add meg a `:<PORT>` részt.
- Másik eszközről használd a szervergép `ipconfig` paranccsal lekért helyi IPv4-címét.
- HTTPS önaláírt tanúsítvány esetén a böngésző figyelmeztetést mutat; ez várható. A figyelmeztetés elfogadása csak megbízható helyi tesztelésnél javasolt.
- Ellenőrizd a Windows tűzfal bejövő TCP-szabályát.
- Ellenőrizd, hogy a kliens és a szerver egymást elérő hálózaton van-e.

## HTTPS-tanúsítvány hiba

- Windows alatt ellenőrizd a `%LOCALAPPDATA%\Webszerver\certs` mappát.
- A szokásos saját tanúsítványpár neve `cert.pem` és `key.pem`; a program a win-acme `<név>-chain.pem` + `<név>-key.pem` párját is felismeri.
- A `cert.pem` fájl tartalmazza a teljes tanúsítványláncot, ha a kibocsátó köztes tanúsítványt is kiadott.
- Ellenőrizd a lejáratot és azt, hogy a tanúsítványhoz tartozik-e a privát kulcs.
- Ha saját tanúsítvány nélkül használnád, nevezd át vagy helyezd át a hibás saját fájlpárt; a program ezután megpróbál önaláírt tanúsítványt generálni.
- Győződj meg róla, hogy a `cryptography` telepítve van a programot futtató Python-környezetbe. PyInstaller EXE esetén a csomagot a build környezetében kell telepíteni, majd az EXE-t újra kell építeni.

## HTTPS/443 működik, de a HTTP-átirányítás nem

HTTPS/443 esetén a program külön HTTP-szervert indít a `80`-as porton. Ha a 80-as port foglalt vagy a programnak nincs jogosultsága használni, az átirányító szerver nem indulhat el; a HTTPS-szerver ettől még futhat. Ellenőrizd a naplót és a tűzfalban a 80-as TCP-portot.

Egyedi HTTPS port esetén automatikus HTTP → HTTPS átirányítás nem indul. Add meg a megfelelő `https://<IP>:<PORT>/` címet közvetlenül.

## 403 – a fájl csak a fájlkezelőn vagy azonos eredetű oldalról érhető el

Ez akkor fordulhat elő, ha nem HTML-fájlt közvetlen URL-lel, fájlkezelőn kívül próbálsz megnyitni.

- Nyisd meg a `/fajlok.html` oldalt, és onnan válaszd ki/nyisd meg a fájlt.
- Vagy hivatkozz rá a szerverről betöltött HTML-oldalból.
- A könyvtárak közvetlen URL-es listázása szándékosan tiltott.

Egyes érzékeny fájlnevek és kiterjesztések akkor sem érhetők el, ha a megosztott mappában vannak.

## 429 – túl sok kérés

Az IP-cím elérte a percenkénti kéréskorlátot. Várj legalább egy percet, majd próbáld újra. Ismétlődő hibás kérések ideiglenes, 15 perces IP-tiltást eredményezhetnek.

## 404 – a kért oldal vagy fájl nem található

- Ellenőrizd az URL-t és a mappa hozzáadását.
- További mappánál ellenőrizd, hogy a kiválasztott könyvtár még létezik-e.
- A HTML-alias a mappanévből képződik; az eleji `_` elhagyható.
- Nézd meg a naplóban a „További megosztás” sort.
- A rejtett és blokkolt elemek szándékosan nem érhetők el.

## A videó nem játszható le, vagy nincs hang

- A böngészők nem minden videókonténert és kodeket támogatnak.
- Telepítsd az `ffmpeg` és `ffprobe` eszközöket a program/EXE mellé, a `%LOCALAPPDATA%\Webszerver\ffmpeg` mappába vagy a `PATH`-ra.
- A v1.5 szükség esetén élő MP4-adatfolyamot készít, és az audio hangsávot AAC-re alakítja. Az átalakított lejátszásban nincs felirat.
- FFmpeg nélkül a böngésző által közvetlenül támogatott formátumokra korlátozódik a lejátszás. Ilyenkor töltsd le a fájlt, és nyisd meg például VLC-vel.

## Kívülről nem érhető el

- Állíts be routeres porttovábbítást a szervergép rögzített helyi IP-címére.
- A port és protokoll egyezzen a program beállításával (TCP). HTTPS/443 esetén a HTTPS mellett a 80-as port is kell az automatikus átirányításhoz és HTTP-01 ellenőrzéshez.
- Ellenőrizd, hogy a router WAN IP-címe nyilvános-e, és egyezik-e a megjelenített címmel.
- CGNAT vagy dupla NAT esetén kérj segítséget az internetszolgáltatótól.
- Egyes szolgáltatók blokkolhatják a 80-as portot; ilyenkor az átirányítás vagy a Let's Encrypt HTTP-01 ellenőrzés nem működhet.
- Routeren belüli publikus-IP-teszt NAT loopback hiányában sikertelen lehet. Próbáld mobilinternet-kapcsolatról, kikapcsolt Wi-Fi mellett.

## A publikus IP „nem elérhető”

A program több külső IP-lekérdező szolgáltatást próbál. Ellenőrizd az internetkapcsolatot, a DNS-t és a kimenő HTTPS-forgalmat. A publikus IP lekérdezése akkor is sikertelen lehet, ha a helyi webszerver működik.
