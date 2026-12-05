# Konfiguráció és URL-ek

## Kezelőfelület

- **Publikus IP:** több külső szolgáltatást próbál sorban, TLS-tanúsítvány-ellenőrzéssel.
- **Másolás:** az érvényes, megjelenített IP-címet a vágólapra másolja.
- **Port:** 1–65535 közötti TCP-port. HTTPS alapértelmezése `443`, HTTP alapértelmezése `80`.
- **HTTPS:** bekapcsolva HTTPS/TLS-kiszolgálás történik; kikapcsolva a forgalom HTTP-n, titkosítás nélkül halad.
- **Mappa / További mappa:** a fő webgyökér és a további virtuális megosztások.
- **Start / Stop:** a szerver indítása és leállítása.
- **Állapotjelzés és napló:** a szerver állapotát, IP-lekérdezését, kéréseit, tanúsítványát és hibáit mutatja.
- **Log törlése:** törli a kezelőfelületen látható naplót.

HTTPS módnál a port `80`-ról `443`-ra, HTTP módnál a `443`-ról `80`-ra vált automatikusan, ha éppen az alapértelmezett másik port van beállítva. Más port megadható.

## Tanúsítványok

HTTPS használatakor a program elsőként az elérhető saját tanúsítványt próbálja betölteni, különben önaláírtat generál. Windows alatt a tanúsítványkönyvtár:

```text
%LOCALAPPDATA%\Webszerver\certs
```

Használható fájlpárok:

- `cert.pem` + `key.pem`;
- win-acme által készített `<név>-chain.pem` + `<név>-key.pem`.

A legutóbb módosított, betölthető saját tanúsítvány kap elsőbbséget. A program percenként ellenőrzi a tanúsítványfájlok változását, és az új tanúsítványt újraindítás nélkül betölti. A saját tanúsítványhoz a privát kulcsot ne tedd megosztott mappába. Megbízható tanúsítvány hiányában a létrehozott önaláírt tanúsítvány titkosítja a kapcsolatot, de a böngésző figyelmeztetést jelenít meg.

Ha HTTPS mellett a port `443`, a program a `80`-as porton is megpróbál átirányító szervert indítani. A `/.well-known/acme-challenge/` útvonal a Let's Encrypt HTTP-01 ellenőrzését támogatja.

## Főmappa és további megosztások

Alapértelmezésként a `.py` fájl (csomagolt EXE-nél az EXE) könyvtára a főmappa. Ha ott `folders.txt` található, a program az első nem üres sort főmappaként, a többi nem üres sort további megosztásként olvassa be. A fájl automatikus mentése nem része a programnak.

A főmappa gyökér URL-je `/`. Ha van ott `index.html`, a gyökér URL azt jeleníti meg. A `/fajlok.html` virtuális fájlkezelő-oldal, nem szükséges hozzá fizikai fájlt létrehozni.

A további megosztás neve a kiválasztott könyvtár utolsó eleme:

| Kiválasztott mappa | Mappaútvonal | Fájlkezelő-alias |
|---|---|---|
| `C:\Filmek` | `/Filmek/` | `/filmek.html` |

A mappaútvonalak és HTML-aliasok kis- és nagybetűtől függetlenek. A HTML-alias képzésénél a mappanév eleji `_` elhagyható. Két további mappa nem használhat egymással ütköző útvonalat vagy aliast. A `fajlok.html` és `favicon.ico` fenntartott név.

## Fájlkezelő

Nyisd meg:

```text
/fajlok.html
```

A fájlkezelő beolvassa a megosztott mappa fájdfáját (legfeljebb 100 000 elemet és 15 szintet). Lehet benne név szerint keresni, név/típus/méret/dátum szerint rendezni, mappákat kinyitni és becsukni, fájlokat megtekinteni vagy letölteni, mappákat pedig ZIP-ként letölteni. A képek, hangok, szövegek és videók böngészős megjelenítése a böngésző képességeitől függ.

A közvetlen könyvtárlistázás tiltott. A szerver rejtett elemeket, szimbolikus linkeket és meghatározott érzékeny kiterjesztéseket/neveket nem jelenít meg és nem szolgál ki. Részletek: [Biztonsági tudnivalók](SECURITY.md).

## Közvetlen HTML- és erőforrás-kiszolgálás

- A gyökér `index.html` automatikusan betöltődik.
- A megosztás gyökerében lévő HTML-oldalak közvetlenül megnyithatók.
- A HTML-oldal erőforrásai (például CSS, JavaScript, képek, hang- és médiafájlok) csak akkor szolgálhatók ki közvetlenül, ha a kérés azonos eredetű `Referer` fejlécet tartalmaz.
- Más fájlok a fájlkezelőből nézhetők meg vagy tölthetők le; puszta közvetlen URL-kérésük 403 választ kaphat.

## Videó és FFmpeg

Ha elérhető az `ffmpeg` és `ffprobe`, a böngészős fájlkezelő elemzi a videót, megpróbálja felismerni a közvetlenül lejátszható formátumokat, és szükség esetén élő MP4-adatfolyamot készít. Az átalakított lejátszás AAC hangsávot használ, több hangsáv esetén választást kínál, de feliratot nem tartalmaz. FFmpeg nélkül csak a böngésző által közvetlenül támogatott videó- és hangformátumok játszhatók le.

A program a végrehajtható fájlok/programfájl mappájában, a `%LOCALAPPDATA%\Webszerver\ffmpeg` mappában és a `PATH`-on keresi az FFmpeg-eszközöket. További információ: [Telepítés és indítás](INSTALLATION.md).

## Publikus IP és külső elérés

A publikus IP kijelzése nem konfigurálja a routert, és nem bizonyítja, hogy a szerver kívülről elérhető. Külső eléréshez tűzfalszabály és routeres TCP-porttovábbítás szükséges; CGNAT vagy dupla NAT esetén a szolgáltató közreműködése is kellhet. HTTPS használatához olyan tanúsítvány kell, amelyet a látogatók eszközei megbízhatónak fogadnak el.
