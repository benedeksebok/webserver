# Webszerver

Egyszerű, grafikus felületű, Python 3-alapú HTTP-fájlszerver Windowsra. A program egy kiválasztott főmappát és tetszőleges számú további mappát tesz elérhetővé a helyi hálózaton vagy – megfelelő hálózati beállítások mellett – az internet felől.

A kezelőfelület tartalmazza a publikus IP-cím kijelzését és másolását, a port beállítását, a mappák kiválasztását, a szerver indítását/leállítását, az állapotjelzést és a naplóablakot.

> **Figyelem:** a projekt jelenlegi változata HTTP-t használ, nem biztosít HTTPS-t vagy felhasználói hitelesítést. Nyilvános internetes használat előtt olvasd el a [Biztonsági tudnivalókat](docs/SECURITY.md).

[Letöltés Windows-ra (.exe)](https://github.com/benedeksebok/webserver/releases/)

<p align="center">
  <img src="screenshots/Webszerver screenshot.png" alt="Webserver main window" width="49%"><br>
</p>

## Funkciók

- Sötét témájú, Tkinter-alapú Windows grafikus kezelőfelület.
- Publikus IP-cím lekérdezése több külső szolgáltatástól.
- IP-cím másolása a vágólapra.
- Beállítható TCP-port (alapértelmezés: `80`).
- Főmappa automatikus kiválasztása: Python-futtatáskor a `.py` fájl könyvtára, csomagolt EXE esetén az EXE könyvtára.
- További megosztott mappák hozzáadása és eltávolítása.
- Virtuális mappacímek és HTML-aliasok, kis- és nagybetűtől független feloldással.
- Böngészőből használható fájlkezelő: mappák megnyitása, fájlok megtekintése/letöltése, teljes mappák ZIP-letöltése.
- Közvetlen HTML-oldalak és azok azonos eredetű erőforrásainak kiszolgálása.
- Rejtett fájlok és mappák, illetve szimbolikus linkek kihagyása.
- Útvonal-ellenőrzés a megosztott gyökérkönyvtár elhagyásának megakadályozására.
- Windows rendszertálca-ikon; minimalizáláskor az ablak a tálcára kerül.

## Követelmények

- Windows 10/11 ajánlott.
- Python 3.8 vagy újabb.
- A `tkinter` modul (a hivatalos Windows Python-telepítő része).
- A `requirements.txt` fájlban felsorolt Python-csomagok.

## Gyors indítás

1. Telepítsd a Pythont a [python.org](https://www.python.org/downloads/windows/) oldalról. A telepítőben jelöld be az **Add Python to PATH** opciót.
2. Klónozd vagy töltsd le ezt a repositoryt.
3. Nyiss parancssort a projekt könyvtárában.
4. Telepítsd a függőségeket:

   ```powershell
   py -m pip install --upgrade pip
   py -m pip install -r requirements.txt
   ```

5. Indítsd el:

   ```powershell
   py webserver_gui.py
   ```

6. Ellenőrizd a főmappa és a további mappák elérési útját, állítsd be a portot, majd kattints a **Start** gombra.

Részletes leírás: [Telepítés és indítás](docs/INSTALLATION.md).

## Webes címek és mappaaliasok

A főmappa gyökere:

- `http://<IP>:<PORT>/` – a főmappa `index.html` fájlja, ha létezik.
- `http://<IP>:<PORT>/fajlok.html` – a böngészős fájlkezelő.

Minden további megosztás neve a kiválasztott mappa utolsó könyvtárnevéből származik. Például:

| Kiválasztott mappa | Mappaútvonal | HTML-alias |
|---|---|---|
| `F:\Filmek` | `/Filmek/` | `/filmek.html` |

A mappanév pontos URL-előtagja a naplóban is megjelenik. Az aliasok nem jelentenek külön fizikai HTML-fájlt: a szerver virtuális fájlkezelő-oldalra irányítja a kérést.

## Fájlkezelő

A `/fajlok.html` oldalon:

- a mappák megnyithatók;
- a fájlok megtekinthetők vagy letölthetők;
- a mappák ZIP-archívumként letölthetők;
- a rejtett elemek nem jelennek meg.

A könyvtárak közvetlen listázása tiltott. A fájlkezelő a megosztott mappán belül maradó relatív útvonalakat használja.

## Beállítások

A részletes leírást lásd: [Konfiguráció és URL-ek](docs/CONFIGURATION.md).

Röviden:

- **Port:** 1–65535 közötti TCP-port. Alapértelmezés: 80.
- **Főmappa:** alapértelmezésben a programfájl könyvtára.
- **További mappák:** a `+` gombbal adhatók hozzá, a `−` gombbal távolíthatók el.
- **Publikus IP:** külső IP-lekérdező szolgáltatásokból származik; nem garantálja, hogy a router porttovábbítása működik.

## Windows tűzfal és router

A helyi hálózaton kívüli eléréshez jellemzően szükséges:
1. a Windows tűzfalon bejövő TCP-szabály a kiválasztott portra;
2. állandó vagy DHCP-foglalással rögzített helyi IP-cím;
3. routeren porttovábbítás a számítógép helyi IP-címére;
4. nyilvános WAN IP-cím (CGNAT esetén a hagyományos porttovábbítás nem feltétlenül működik).

TP-Link Archer C7-hez készített külön útmutató is rendelkezésre állhat; a pontos menü a hardververziótól és firmware-től függ.

## EXE készítése

A PyInstallerrel készíthető egyfájlos Windows-alkalmazás:

```powershell
py -m pip install pyinstaller
py -m PyInstaller --clean --onefile --noconsole --name Webszerver webserver_gui.py
```

A kimenet a `dist\Webszerver.exe` fájl lesz. Ha egyedi ikonfájlokat vagy további adatfájlokat szeretnél beépíteni, a PyInstaller parancsot ennek megfelelően bővíteni kell.

## Hibaelhárítás

Gyakori problémák és ellenőrzési lépések: [Hibaelhárítás](docs/TROUBLESHOOTING.md).

## Projektstruktúra

```text
.
├── webserver_gui.py
├── requirements.txt
├── LICENSE
├── README.md
├── .gitignore
└── docs/
    ├── INSTALLATION.md
    ├── CONFIGURATION.md
    ├── SECURITY.md
    └── TROUBLESHOOTING.md
```

## Licenc

A projekt MIT licenc alatt érhető el. Részletek a [LICENSE](LICENSE) fájlban.

## Közreműködés

Hibajelentéshez vagy fejlesztési javaslathoz nyiss GitHub Issue-t. Pull Request előtt ellenőrizd a Python-szintaxist:

```powershell
py -m py_compile webserver_gui.py
```

A projekt jelen állapotában nem tartalmaz automatikus integrációs teszteket; a hálózati működést külön, helyi és külső hálózatról is ellenőrizni kell.
