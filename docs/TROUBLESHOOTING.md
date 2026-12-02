# Hibaelhárítás

## A szerver nem indul el

Lehetséges okok:
- a megadott portot más alkalmazás használja;
- a port értéke nem 1–65535 közötti szám;
- a főmappa nem létezik és nem hozható létre;
- valamelyik további mappa nem létezik;
- két további mappa azonos URL-aliasra vezet.

Teendők:
1. Ellenőrizd a naplóablak hibaüzenetét.
2. Próbálj ki egy másik portot, például `8080`.
3. Ellenőrizd a kiválasztott mappák elérési útját.
4. Zárd be azt az alkalmazást, amelyik a portot foglalja.

A 80-as port ellenőrzéséhez rendszergazdai parancssorban:

```powershell
netstat -ano | findstr :80
```

## A böngésző nem éri el a szervert a helyi hálózaton

- Ellenőrizd, hogy a programban a státusz **Fut**.
- Próbáld a `http://127.0.0.1/` címet a szervergépen.
- Másik eszközről használd a szervergép `ipconfig` paranccsal lekért IPv4-címét.
- Ellenőrizd a Windows tűzfal bejövő TCP-szabályát.
- Ellenőrizd, hogy a kliens és a szerver ugyanazon, egymást elérő hálózaton van-e.

## Kívülről nem érhető el

- A router porttovábbítása a szervergép aktuális, rögzített helyi IP-címére mutasson.
- A külső és belső port egyezzen a programban beállított porttal.
- A protokoll TCP legyen.
- A router WAN IP-címe legyen nyilvános, és egyezzen a külső IP-lekérdezés eredményével.
- CGNAT vagy dupla NAT esetén kérj segítséget az internetszolgáltatótól.
- Egyes szolgáltatók blokkolhatják a 80-as portot; ilyenkor másik külső port vagy szolgáltatói egyeztetés lehet szükséges.

A router saját Wi-Fi hálózatáról a publikus IP tesztje nem minden routeren működik (NAT loopback hiánya). Külső teszthez használj mobilinternetet, kikapcsolt Wi-Fi mellett.

## 403 – This file is available only through fajlok.html or a same-site page

Ez a válasz a jelenlegi hozzáférési szabály szerint akkor jelenhet meg, ha nem HTML-fájlt közvetlenül, hivatkozó oldal nélkül próbálsz megnyitni.

Megoldás:
- nyisd meg a `/fajlok.html` oldalt, és onnan válaszd ki a fájlt; vagy
- hivatkozz az erőforrásra a szerverről kiszolgált HTML-oldalból.

A könyvtárak közvetlen URL-es listázása szándékosan tiltott.

## 404 – Requested page not found

- Ellenőrizd az URL-t és a mappa hozzáadását.
- További mappánál ellenőrizd, hogy a kiválasztott könyvtár még létezik-e.
- A HTML-alias a mappanévből képződik; az eleji `_` elhagyható az aliasban.
- A szerver újraindítása után nézd meg a naplóban a „További megosztás” sort.

## A /filmek.html vagy /archive.html nem a kívánt mappát mutatja

Ellenőrizd, hogy:
1. a Filmek vagy `_Archive` könyvtár valóban hozzá van adva a „További mappa” sorban;
2. a mappa neve nem ütközik egy másik megosztás aliasával;
3. a szervert a módosított programverzióval indítottad újra.

A mappa aliasai kis- és nagybetűtől függetlenek. Az `_Archive` mappához az `/archive.html` cím is tartozik.

## A publikus IP „nem elérhető”

A program több külső IP-lekérdező szolgáltatást próbál elérni. Ellenőrizd az internetkapcsolatot, a DNS-t és a tűzfalat. A publikus IP lekérése sikertelen lehet akkor is, ha a helyi webszerver egyébként működik.
