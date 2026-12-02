# Telepítés és indítás

## 1. Python telepítése

Töltsd le a Windowsra készült Python 3 telepítőt a [python.org](https://www.python.org/downloads/windows/) oldalról. A telepítéskor jelöld be az **Add Python to PATH** lehetőséget.

Ellenőrzés:

```powershell
py --version
python --version
```

A program Tkintert használ. A hivatalos Windows Python-telepítő rendszerint tartalmazza a Tkintert.

## 2. Repository letöltése

Git használatával:

```powershell
git clone <REPOSITORY-URL>
cd <REPOSITORY-MAPPANEVE>
```

Vagy töltsd le a GitHub **Code → Download ZIP** funkciójával, majd csomagold ki.

## 3. Függőségek

```powershell
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

A `pystray` és a Pillow a Windows rendszertálca-ikonhoz szükséges. A `certifi` a HTTPS tanúsítványlánc ellenőrzéséhez használható; hiányában a program a Python alapértelmezett tanúsítványtárát próbálja használni.

## 4. Indítás

```powershell
py webserver_gui.py
```

A program főmappaként automatikusan a Python-fájl könyvtárát állítja be. Csomagolt EXE esetén az EXE könyvtára lesz az alapértelmezett főmappa.

A szerver nem indul el automatikusan: a kezelőfelületen a **Start** gombra kell kattintani.

## 5. Windows tűzfal

A kiválasztott porton engedélyezni kell a bejövő TCP-forgalmat. Alapértelmezett port esetén rendszergazdai PowerShellben vagy Parancssorban:

```powershell
netsh advfirewall firewall add rule name="Webszerver TCP 80" dir=in action=allow protocol=TCP localport=80
```

Másik port használatakor a `80` értéket cseréld a beállított portra.

A szabály eltávolítása:

```powershell
netsh advfirewall firewall delete rule name="Webszerver TCP 80"
```

## 6. Indítás tesztelése

Ugyanazon a számítógépen:

```text
http://127.0.0.1/
```

Másik helyi eszközről a szervergép helyi IPv4-címét használd, például:

```text
http://192.168.1.105/
```

A fenti IP-cím csak példa. A saját címet az `ipconfig` paranccsal kérheted le.

## 7. EXE készítése

```powershell
py -m pip install pyinstaller
py -m PyInstaller --clean --onefile --noconsole --name Webszerver webserver_gui.py
```

Az EXE a `dist` mappába kerül. Az ikonfájlok (`webserver_icon.ico`, `webserver_icon.png`) opcionálisak; ha a program mellett vagy a PyInstaller csomagban elérhetők, a program megpróbálja használni őket.
