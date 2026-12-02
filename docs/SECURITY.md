# Biztonsági tudnivalók

## Fontos korlátozások

Ez az alkalmazás egyszerű fájlkiszolgálásra készült. A jelenlegi kód:

- HTTP-t használ, nem HTTPS-t;
- nem tartalmaz felhasználói bejelentkezést vagy jogosultságkezelést;
- nem titkosítja a hálózati forgalmat;
- nem biztosít naplóalapú behatolásvédelmet, sebességkorlátozást vagy IP-engedélylistát.

Ezért az internetre publikált tartalom nyilvánosnak tekintendő. Ne ossz meg bizalmas, személyes vagy hitelesítő adatokat tartalmazó fájlokat.

## Javasolt óvintézkedések

1. Csak külön erre a célra létrehozott, nyilvános tartalmú könyvtárakat ossz meg.
2. Ne válassz teljes felhasználói profilt, dokumentumkönyvtárat vagy rendszermeghajtót webgyökérnek.
3. Csak a szükséges TCP-portot engedélyezd a Windows tűzfalon.
4. Ne használd a router DMZ funkcióját a program helyett.
5. Tartsd naprakészen a Windowst és a Python-csomagokat.
6. Ha az internet felől nincs szükség elérésre, ne állíts be porttovábbítást.
7. Ha nyilvános, tartós szolgáltatást szeretnél, használj HTTPS-t, hitelesítést és karbantartott reverse proxy/webszerver megoldást.

## Útvonalvédelem

A szerver a kért relatív útvonalat feloldja, majd ellenőrzi, hogy az a megosztott gyökérkönyvtáron belül marad-e. A rejtett elemeket és szimbolikus linkeket kizárja a fájlkezelőből és a kiszolgálásból.

Ezek hasznos védelmi intézkedések, de nem helyettesítik a hitelesítést és a titkosított kapcsolatot.

## Referer-alapú erőforrás-hozzáférés

A nem HTML-erőforrások közvetlen kérése csak azonos szerverről érkező `Referer` fejléc esetén engedélyezett. Ez a böngészős közvetlen fájlelérést korlátozó egyszerű szabály, nem tekinthető hitelesítésnek vagy erős hozzáférés-védelemnek.

## Publikus IP lekérése

A program külső szolgáltatásokat keres meg a publikus IP-cím meghatározásához. A kód tanúsítvány-ellenőrzési hiba esetén egy ellenőrzés nélküli HTTPS-próbát is végezhet, és erről naplóüzenetet ír. Ez a lekérdezés a megjelenített IP meghatározására szolgál; nem befolyásolja a fájlkiszolgálás titkosítását.
