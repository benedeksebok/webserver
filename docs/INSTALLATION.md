# Telepítés és indítás

Az útmutató a `webserver_gui_v1.13.py` változathoz készült.

## 1. Python telepítése

Töltsd le a Windowsra készült Python 3 telepítőt (3.8 vagy újabb) a [python.org](https://www.python.org/downloads/windows/) oldalról. Telepítéskor jelöld be az **Add Python to PATH** lehetőséget.

Ellenőrzés:

```powershell
py --version
```

A program Tkintert használ; a hivatalos Windows Python-telepítő rendszerint tartalmazza.

> Ha csak a kész EXE-t használod (a [Releases](https://github.com/benedeksebok/webserver/releases/) oldalról), Pythonra nincs szükség: ugorj az [5. lépésre](#5-első-beállítás).

## 2. A repository letöltése

Git használatával:

```powershell
git clone <REPOSITORY-URL>
cd <REPOSITORY-MAPPANEVE>
```

Vagy töltsd le a GitHub **Code → Download ZIP** funkciójával, majd csomagold ki.

## 3. Függőségek telepítése

```powershell
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

A `requirements.txt` tartalma:

| Csomag | Mire kell |
|---|---|
| `cryptography` | automatikus (önaláírt) HTTPS-tanúsítvány, tanúsítványadatok kiírása |
| `pystray`, `Pillow` | Windows rendszertálca-ikon |
| `certifi` | a publikus IP lekérdezésének TLS-ellenőrzése |

## 4. Indítás

```powershell
py webserver_gui_v1.13.py
```

Alapértelmezett beállítások:

- HTTPS bekapcsolva, port `443`;
- főmappa a program (EXE esetén az EXE) melletti `www` almappa – ha nem létezik, indításkor létrejön egy egyszerű `index.html` fájllal;
- jelszavas védelem kikapcsolva;
- nincs automatikus szerverindítás: a kezelőfelületen kattints a **Start** gombra.

Ha a program melletti `folders.txt` fájl létezik, a nem üres sorait induláskor beolvassa: az első sor a főmappa, a többi sor további megosztás. A `folders.txt` közvetlenül nem tölthető le a szerverről.

## 5. Első beállítás

1. Ellenőrizd a főmappát és a további mappákat (**Tallózás…**, `+`, `−`).
2. Válaszd ki a HTTP/HTTPS módot és a portot.
3. Ha a szerver az internetről is elérhető lesz, kattints a **Jelszó: KI** gombra, és adj meg egy legalább 8 karakteres jelszót kétszer. A jelszó a következő indításkor is érvényes marad.
4. Kattints a **Start** gombra. Jelszó nélkül a program figyelmeztet, hogy a megosztott tartalom bárki számára elérhető, és megerősítést kér.

A naplóban megjelenik a publikus elérési cím, a betöltött tanúsítvány adatai, a további megosztások címe és az ffmpeg állapota.

### Frissítés korábbi verzióról

- A beállítások (`folders.txt`, jelszó, tanúsítványok) megmaradnak.
- **v1.12-ről:** a bejelentkezések is megmaradnak. Ne legyen a megosztásokban `wp-content`, `wp-includes` vagy `wp-json` nevű mappa, mert a v1.13 ezeket támadási útvonalként kezeli (lásd [Biztonsági tudnivalók](SECURITY.md)).
- **v1.11 vagy korábbi verzióról:** a munkamenet-süti formátuma megváltozott, ezért frissítés után mindenkinek újra be kell jelentkeznie.
- Ha korábban `folders.txt` nélkül a programmappát osztottad meg, a program a v1.12 óta alapértelmezésként már a `www` almappát osztja meg. A korábbi viselkedéshez add meg a kívánt mappát a felületen vagy a `folders.txt` első sorában.

## 6. Tanúsítvány és HTTPS

HTTPS módban a program megpróbálja betölteni a saját tanúsítványt, ennek hiányában önaláírt tanúsítványt generál. Windows alatt a tanúsítványok helye:

```text
%LOCALAPPDATA%\Webszerver\certs
```

Saját tanúsítvány esetén helyezd ide a `cert.pem` és `key.pem` fájlokat. A win-acme `<név>-chain.pem` és `<név>-key.pem` fájlpárját is felismeri. A tanúsítvány csak akkor megbízható a látogatók böngészőjében, ha a domainhez érvényes, megbízható kibocsátó által kiállított tanúsítványt használsz. Az önaláírt tanúsítvány titkosít, de a böngésző figyelmeztetését nem szünteti meg.

### Let's Encrypt (win-acme)

1. Szerezz domainnevet (pl. dinamikus DNS-szolgáltatással), amely a szerver publikus IP-címére mutat.
2. Indítsd el a Webszervert HTTPS/443 módban: a 80-as porton ekkor elindul az átirányító és az ellenőrző kiszolgáló.
3. win-acme-ban válaszd a HTTP-01 ellenőrzést, „Save verification files on path” módban, és add meg a naplóban kiírt `acme-webroot` mappát (`%LOCALAPPDATA%\Webszerver\acme-webroot`).
4. A tanúsítványt PEM formátumban a `%LOCALAPPDATA%\Webszerver\certs` mappába mentsd.

A megújított tanúsítványt a program percenként ellenőrzi, és újraindítás nélkül betölti.

HTTPS módban, a `443`-as port használatakor a program külön HTTP-kiszolgálót indít a `80`-as porton átirányításra és a Let's Encrypt-ellenőrzéshez. Ez a port foglaltsága vagy jogosultság hiánya esetén nem indulhat el; maga a HTTPS-szerver ettől még elindul.

HTTP-hez kapcsold ki a **HTTPS** jelölőt. Ebben a módban a forgalom – a jelszót is beleértve – titkosítatlan; a 80-as port az alapértelmezett.

## 7. Windows tűzfal és helyi teszt

A választott porton engedélyezd a bejövő TCP-forgalmat. HTTPS/443 esetén – ha az automatikus átirányítás és a Let's Encrypt is kell – a 80-as portot is engedélyezni kell. Példa rendszergazdai PowerShellben:

```powershell
netsh advfirewall firewall add rule name="Webszerver TCP 443" dir=in action=allow protocol=TCP localport=443
netsh advfirewall firewall add rule name="Webszerver TCP 80" dir=in action=allow protocol=TCP localport=80
```

A szabályok eltávolítása:

```powershell
netsh advfirewall firewall delete rule name="Webszerver TCP 443"
netsh advfirewall firewall delete rule name="Webszerver TCP 80"
```

Helyi teszt HTTPS módban:

```text
https://127.0.0.1/
https://127.0.0.1/fajlok.html
```

Az automatikus önaláírt tanúsítvány miatt a böngésző figyelmeztetést mutat. Másik helyi eszközről a szervergép helyi IPv4-címét használd, például `https://192.168.1.105/`. Ez a cím csak példa; a saját címet az `ipconfig` paranccsal kérheted le.

## 8. Opcionális FFmpeg videóátalakításhoz

A fájlkezelő böngészőben lejátszhat médiát. A böngésző által nem támogatott videók (pl. MKV, HEVC, AC3/DTS hang) élő átalakításához töltsd le az `ffmpeg` és `ffprobe` programot (pl. a [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) „essentials” csomagjából), és tedd őket az alábbi helyek egyikére:

- a program/EXE mellé;
- a `%LOCALAPPDATA%\Webszerver\ffmpeg` mappába vagy annak `bin` almappájába;
- egy, a `PATH`-on szereplő mappába.

Indításkor a napló jelzi, hogy megtalálta-e. Videóátalakítás nélkül a fájlok letölthetők, és a böngésző által közvetlenül támogatott formátumok továbbra is lejátszhatók. Az átalakított lejátszás nem tartalmaz feliratot.

## 9. EXE készítése

```powershell
py -m pip install pyinstaller
py -m PyInstaller --clean --onefile --noconsole --name Webszerver webserver_gui_v1.13.py
```

Az EXE a `dist` mappába kerül. A `requirements.txt` csomagjait a PyInstaller build környezetében is telepítsd, különben az EXE-ből hiányozni fognak. Az opcionális ikonfájlok `webserver_icon.ico` és `webserver_icon.png` néven használhatók. Ha `.spec` fájlt használsz, abban is frissítsd a forrásfájl nevét.

A program kódjának módosítása (pl. a biztonsági korlátok átállítása) után az EXE-t újra kell építeni.
