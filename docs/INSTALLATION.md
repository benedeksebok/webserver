# Telepítés és indítás

Az útmutató a `webserver_gui_v1.5.py` változathoz készült.

## 1. Python telepítése

Töltsd le a Windowsra készült Python 3 telepítőt a [python.org](https://www.python.org/downloads/windows/) oldalról. Telepítéskor jelöld be az **Add Python to PATH** lehetőséget.

Ellenőrzés:

```powershell
py --version
```

A program Tkintert használ; a hivatalos Windows Python-telepítő rendszerint tartalmazza.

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

A `requirements.txt` tartalmazza a tálcaikonhoz használt `pystray` és Pillow csomagokat, a publikus IP lekérdezéshez használható `certifi` csomagot, valamint az automatikus HTTPS-tanúsítvány generálásához szükséges `cryptography` csomagot.

## 4. Indítás

```powershell
py webserver_gui_v1.5.py
```

Alapértelmezett beállítások:

- HTTPS bekapcsolva, port `443`;
- főmappa a `.py` fájl könyvtára (EXE esetén az EXE könyvtára);
- nincs automatikus szerverindítás: a kezelőfelületen kattints a **Start** gombra.

Ha a program melletti `folders.txt` fájl létezik, a nem üres sorait induláskor beolvassa: az első sor a főmappa, a többi sor további megosztás. A `folders.txt` közvetlenül nem tölthető le a szerverről.

## 5. Tanúsítvány és HTTPS

HTTPS módban a program megpróbálja betölteni a saját tanúsítványt, majd ennek hiányában önaláírt tanúsítványt generál. Windows alatt a tanúsítványok helye:

```text
%LOCALAPPDATA%\Webszerver\certs
```

Saját tanúsítvány esetén helyezd ide a `cert.pem` és `key.pem` fájlokat. A win-acme `<név>-chain.pem` és `<név>-key.pem` fájlpárját is felismeri. A tanúsítvány csak akkor megbízható a látogatók böngészőjében, ha az adott domainhez/IP-címhez érvényes, megbízható kibocsátó által kiállított tanúsítványt használsz. Az önaláírt tanúsítvány titkosít, de a böngésző figyelmeztetését nem szünteti meg.

HTTPS módban, a `443`-as port használatakor a program külön HTTP-folyamatot indít a `80`-as porton átirányításra és a Let's Encrypt HTTP-01 ellenőrzési fájljaihoz. Ez a port foglaltsága vagy jogosultság hiánya esetén nem indulhat el; maga a HTTPS-szerver ettől még elindulhat.

HTTP-hez kapcsold ki a **HTTPS** jelölőt. Ebben a módban a forgalom titkosítatlan; a 80-as port az alapértelmezett.

## 6. Windows tűzfal és helyi teszt

A választott porton engedélyezd a bejövő TCP-forgalmat. HTTPS/443 esetén – ha az automatikus átirányítás is kell – a 80-as portot is engedélyezni kell. Példa a 443-as port tűzfalszabályára, rendszergazdai PowerShellben:

```powershell
netsh advfirewall firewall add rule name="Webszerver TCP 443" dir=in action=allow protocol=TCP localport=443
```

A szabály eltávolítása:

```powershell
netsh advfirewall firewall delete rule name="Webszerver TCP 443"
```

Helyi teszt HTTPS módban:

```text
https://127.0.0.1/
```

Az automatikus önaláírt tanúsítvány miatt a böngésző figyelmeztetést mutat. Másik helyi eszközről a szervergép helyi IPv4-címét használd, például `https://192.168.1.105/`. Ez a cím csak példa; a saját címet az `ipconfig` paranccsal kérheted le.

## 7. Opcionális FFmpeg videóátalakításhoz

A fájlkezelő böngészőben lejátszhat médiát. A böngésző által nem támogatott videók élő átalakításához telepítsd az `ffmpeg` és `ffprobe` programot. A szerver a program/EXE könyvtárában, a `%LOCALAPPDATA%\Webszerver\ffmpeg` vagy annak `bin` alkönyvtárában, illetve a `PATH`-on keresi őket.

Videóátalakítás nélkül a fájlok letölthetők, és a böngésző által közvetlenül támogatott formátumok továbbra is lejátszhatók. Az átalakított lejátszás nem tartalmaz feliratot.

## 8. EXE készítése

```powershell
py -m pip install pyinstaller
py -m PyInstaller --clean --onefile --noconsole --name Webszerver webserver_gui_v1.5.py
```

Az EXE a `dist` mappába kerül. Az automatikus tanúsítvány-generáláshoz szükséges Python-csomagokat a PyInstaller build környezetében is telepítsd. Az opcionális ikonfájlok `webserver_icon.ico` és `webserver_icon.png` néven használhatók.
