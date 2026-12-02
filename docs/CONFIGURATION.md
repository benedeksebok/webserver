# Konfiguráció és URL-ek

## Kezelőfelület

- **Publikus IP:** a program több külső IP-lekérdező szolgáltatást próbál sorban.
- **Másolás:** a megjelenített, érvényes IP-címet a vágólapra másolja.
- **Port:** a HTTP-szerver TCP-portja. Alapértelmezés: `80`; engedélyezett tartomány: 1–65535.
- **Mappa:** a fő webgyökér.
- **További mappa:** külön könyvtárat publikál egy virtuális URL-előtag alatt.
- **Start / Stop:** a HTTP-szerver indítása és leállítása.
- **Állapotjelzés:** futó vagy leállított állapot.
- **Napló:** indítási, IP-lekérdezési és HTTP-kérésekkel kapcsolatos események.

## Főmappa

Alapértelmezés:
- Python-futtatáskor a `webserver_gui.py` fájl könyvtára;
- PyInstaller EXE esetén az EXE könyvtára.

A főmappa gyökér URL-je `/`. Ha a gyökérben van `index.html`, a böngésző ezt kapja meg. A `/fajlok.html` virtuális fájlkezelő-oldal, nem szükséges hozzá fizikai HTML-fájlt létrehozni.

## További megosztott mappák

A program a kiválasztott további mappa utolsó könyvtárnevét használja URL-előtagként.

Példa:
- fizikai útvonal: `F:\Filmek`
- URL-előtag: `/Filmek/`
- virtuális HTML-alias: `/filmek.html`

Példa:
- fizikai útvonal: `F:\_Archive`
- URL-előtag: `/_Archive/`
- virtuális HTML-alias: `/archive.html`

Az URL-előtag és a HTML-alias mappafeloldása kis- és nagybetűtől független (`casefold`). A HTML-alias képzésénél a mappanév eleji aláhúzásjel elhagyható. Így `_Archive` esetén többek között az `/archive.html`, `/_archive.html` és `/ARCHIVE.HTML` cím is a mappára mutat.

A szerver indításkor ellenőrzi a névütközéseket. Két további mappa nem használhat olyan neveket, amelyek azonos aliasra vezetnek. A `fajlok.html` és `favicon.ico` fenntartott név.

## Fájlkezelő műveletek

A fájlkezelő URL-je:

```text
/fajlok.html
```

A virtuális oldalon:
- mappába lépés;
- visszalépés a szülőmappába;
- fájl megnyitása/megtekintése;
- fájl letöltése;
- mappa ZIP-fájlként történő letöltése.

A műveletek lekérdezési paramétereken keresztül történnek, de a felhasználónak nem kell ezeket kézzel összeállítania.

## Kiszolgálási szabályok

- A gyökér `index.html` automatikusan kiszolgálható.
- A `.html` kiterjesztésű oldalak közvetlenül megnyithatók a megosztott gyökéren belül.
- A HTML-oldal által hivatkozott erőforrások (például CSS, JavaScript, képek, médiafájlok) akkor tölthetők be, ha a kérés azonos szerverről érkező `Referer` fejlécet tartalmaz.
- A nem HTML-fájlok közvetlen, hivatkozó oldal nélküli kérése 403 választ kaphat.
- A könyvtárak közvetlen listázása tiltott; a fájlkezelőt kell használni.
- A rejtett, ponttal kezdődő vagy Windows rejtett attribútumú elemek nem jelennek meg és nem szolgálhatók ki.
- A szimbolikus linkek kizártak.
- A szerver ellenőrzi, hogy a feloldott útvonal a megosztott gyökéren belül maradjon.

## Publikus IP és külső elérés

A publikus IP-cím lekérése önmagában nem állítja be a routert. Külső eléréshez külön szükséges a tűzfal és a router porttovábbítása. CGNAT vagy dupla NAT esetén az internetszolgáltató közreműködésére is szükség lehet.
