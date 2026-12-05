# Biztonsági tudnivalók

## Mire való a program?

Ez egy egyszerű, saját felelősségre használható fájlkiszolgáló, nem hitelesítést nyújtó vagy internetes tárhelyszolgáltatás. A megosztott fájlokat a hálózaton elérő látogatók számára nem kér felhasználónevet vagy jelszót.

- A HTTPS titkosítja a kapcsolatot, ha be van kapcsolva, de önmagában nem korlátozza, ki férhet hozzá a tartalomhoz.
- Az automatikus önaláírt tanúsítvány nem igazolja megbízhatóan a szerver azonosságát; a böngésző figyelmeztetése várható.
- HTTP módban a forgalom titkosítatlan.
- A naplózás, IP-nkénti korlátok és útvonalvédelmek nem helyettesítik a hitelesítést, a jogosultságkezelést vagy egy karbantartott, internetre tervezett webszervert.

Az internetre továbbított mappák tartalmát tekintsd nyilvánosnak. Ne ossz meg bizalmas, személyes vagy hitelesítő adatot tartalmazó fájlokat.

## Javasolt óvintézkedések

1. Csak erre a célra létrehozott, nyilvános tartalmú könyvtárakat ossz meg.
2. Ne válassz teljes felhasználói profilt, dokumentumkönyvtárat vagy rendszermeghajtót webgyökérnek.
3. Ha nincs szükség internetes elérésre, ne állíts be routeres porttovábbítást.
4. Csak a szükséges TCP-portokat engedélyezd a Windows tűzfalon. HTTPS/443 esetén a program a HTTP-átirányításhoz a 80-as portot is megpróbálja használni.
5. Ne használd a router DMZ funkcióját a program helyett.
6. Használj az IP-címhez/domainhez illő, érvényes és megbízható TLS-tanúsítványt, ha HTTPS-t teszel közzé.
7. Tartsd naprakészen a Windowst és a Python-csomagokat.
8. Tartós, nyilvános szolgáltatáshoz válassz hitelesítéssel, jogosultságkezeléssel és naplózással rendelkező, karbantartott szervermegoldást.

## HTTPS és tanúsítványok

HTTPS módban a szerver legalább TLS 1.2-t használ. Saját tanúsítvány hiányában automatikus önaláírt tanúsítványt generál. Az önaláírt tanúsítvánnyal létrejön a titkosított kapcsolat, de a böngésző nem tudja ellenőrizni a szerver azonosságát, ezért figyelmeztetést mutat.

A saját `key.pem` privát kulcsot kezeld titkos adatként; ne helyezd webgyökérbe vagy további megosztásba. A program alapértelmezett tanúsítványkönyvtára a megosztott mappákon kívül található. HTTPS/443 esetén a HTTP → HTTPS átirányítás a 80-as portot használja. Megbízható tanúsítvánnyal a szerver HSTS fejlécet is küld.

## Kérések és erőforráskorlátok

A v1.5 többek között:

- legfeljebb 100 egyidejű kapcsolatot fogad;
- 20 másodperces kérés-időtúllépést alkalmaz;
- IP-címenként percenként legfeljebb 600 kérést enged, további kérésre 429 választ küld;
- IP-címenként percenként 10 hibát követően 15 perces ideiglenes tiltást alkalmaz;
- legfeljebb négy párhuzamos ZIP-letöltést és három párhuzamos videóátalakítást enged;
- biztonsági HTTP-fejléceket küld.

A privát, loopback és link-local címek mentesülnek az IP-korlátok egy része alól, hogy a helyi hálózat ne tilthassa ki magát. Ezek a korlátok egyszerű alkalmazásszintű védelmek, nem garantálják a szolgáltatás rendelkezésre állását vagy a túlterhelés elleni védelmet.

## Fájl- és útvonalvédelem

A szerver a kért útvonalat feloldja és ellenőrzi, hogy az a megosztott gyökérkönyvtáron belül marad-e. Kizárja a szimbolikus linkeket, a rejtett (ponttal kezdődő vagy Windows attribútummal rejtett) elemeket, valamint többek között a `.py`, `.pyw`, `.pyc`, `.spec`, tanúsítvány-/kulcsfájlok és `.env` fájlok kiszolgálását. A `folders.txt` és `certs` nevű elemek is blokkoltak.

A könyvtárak közvetlen listázása tiltott. A gyökérben lévő HTML-oldalak megnyithatók; a nem HTML-erőforrásokat az azonos eredetű `Referer` fejléc, illetve a fájlkezelőn keresztüli megtekintés engedélyezi. A `Referer` ellenőrzése nem hitelesítés, és nem tekinthető erős hozzáférés-védelemnek.

## Publikus IP lekérdezése

A program több külső szolgáltatást keres meg HTTPS-en a publikus IP-cím meghatározásához. Ez a lekérdezés nem konfigurál porttovábbítást, és nem titkosítja a szerver által kiszolgált tartalmat.
