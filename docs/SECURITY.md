# Biztonsági tudnivalók

Az útmutató a `webserver_gui_v1.13.py` változathoz készült.

## Mire való a program?

Ez egy egyszerű, saját felelősségre használható fájlkiszolgáló otthoni és kisebb célokra, nem karbantartott, internetre tervezett tárhelyszolgáltatás.

- **Jelszó nélkül** a megosztott mappák tartalmát bárki elérheti, aki a szervert eléri. Ilyenkor indításkor a program figyelmeztet, és megerősítést kér.
- **Jelszóval** bejelentkezés nélkül semmilyen oldal, fájllista vagy fájl nem érhető el (kivétel: Let's Encrypt-ellenőrzés, `favicon.ico`, `robots.txt`). Egyetlen közös jelszó van, felhasználónként eltérő jogosultság nincs.
- A HTTPS titkosítja a kapcsolatot, de önmagában nem korlátozza, ki férhet hozzá a tartalomhoz.
- Az automatikus önaláírt tanúsítvány nem igazolja megbízhatóan a szerver azonosságát; a böngésző figyelmeztetése várható.
- HTTP módban a forgalom – a jelszót is beleértve – titkosítatlan.

A naplózás, az IP-nkénti korlátok és az útvonalvédelmek nem helyettesítik egy karbantartott, internetre tervezett webszerver biztonsági szolgáltatásait.

## Javasolt óvintézkedések

1. Internetes elérésnél mindig kapcsold be a jelszavas védelmet, és csak HTTPS módban használd. A jelszó legyen hosszú és egyedi (legalább 8 karakter, de ennél hosszabb ajánlott).
2. Csak erre a célra létrehozott könyvtárakat ossz meg. Ne válassz teljes felhasználói profilt, Letöltések/Dokumentumok mappát vagy rendszermeghajtót webgyökérnek. Az alapértelmezett főmappa a program melletti `www` almappa.
3. **A megosztott mappákba csak megbízható HTML-fájlt tegyél** (lásd lent: [HTML-oldalak és szkriptek](#html-oldalak-és-szkriptek)).
4. Ha nincs szükség internetes elérésre, ne állíts be routeres porttovábbítást. Ne használd a router DMZ funkcióját.
5. Csak a szükséges TCP-portokat engedélyezd a Windows tűzfalon. HTTPS/443 esetén a program a 80-as portot is használja átirányításhoz és a Let's Encrypt-ellenőrzéshez.
6. Használj a domainhez illő, megbízható TLS-tanúsítványt (pl. Let's Encrypt win-acme-mal), ha HTTPS-t teszel közzé.
7. Elveszett vagy idegen kézbe került eszköz esetén használd a **Kiléptetés** gombot, vagy cserélj jelszót.
8. Tartsd naprakészen a Windowst, a Pythont és a Python-csomagokat.

## Jelszavas védelem és munkamenetek

- A jelszót a program nem tárolja, csak PBKDF2-SHA256 hash-ét (600 000 iteráció, véletlen sóval).
- Sikeres bejelentkezés után a böngésző egy aláírt munkamenet-sütit kap. A süti `HttpOnly`, `SameSite=Lax`, HTTPS-en `Secure` és `__Host-` előtagú, **14 napig** érvényes, és a szerver újraindítását túléli.
- Minden munkamenet egyedi azonosítót kap. **Kijelentkezéskor** (`/_kijelentkezes` → megerősítő gomb) ez visszavonási listára kerül, így a süti egy esetleg ellopott másolata sem használható tovább.
- Minden bejelentkezés érvénytelenné válik:
  - jelszócserekor vagy a védelem kikapcsolásakor,
  - a **Kiléptetés** gombbal,
  - ha a szerver publikus IP-címe megváltozik (két egymást követő lekérdezéssel megerősítve).
- A kijelentkezés csak POST kéréssel történik, a bejelentkezési és kijelentkezési POST kéréseket pedig a szerver elutasítja, ha idegen oldalról érkeznek (`Origin` / `Sec-Fetch-Site` ellenőrzés). Így egy külső weboldal nem jelentkeztethet be vagy ki (CSRF).
- A belépés utáni visszairányítás csak saját, relatív útvonalra mehet (nincs open redirect).
- **Próbálgatás elleni védelem:**
  - egy IP-ről 15 percen belül 10 hibás jelszó után 15 percig nem lehet bejelentkezni – ez a helyi hálózatra és a reverse proxy/tunnel mögül érkező kérésekre is vonatkozik;
  - nem helyi IP-ről a hibás jelszavak a hibaszámlálóba is beleszámítanak, és IP-tiltáshoz vezethetnek;
  - egyszerre legfeljebb 2 jelszó-ellenőrzés fut (CPU-védelem).
- Sérült jelszófájl esetén a szerver zárva marad: senki nem tud belépni, amíg új jelszó nincs beállítva.

## Tárolt érzékeny adatok

A következő fájlok a megosztott mappákon kívül, a `%LOCALAPPDATA%\Webszerver\` (Linux/macOS: `~/.webszerver/`) mappában vannak:

| Fájl / mappa | Tartalom |
|---|---|
| `jelszo.json` | jelszó-hash, só, munkamenet-aláírókulcs, utolsó publikus IP, visszavont munkamenetek |
| `certs\` | TLS-tanúsítványok és **privát kulcsok** |
| `acme-webroot\` | Let's Encrypt ellenőrző fájlok (nyilvánosak) |

A `jelszo.json` aláírókulcsával érvényes munkamenet-süti készíthető, ezért ezt a fájlt titkos adatként kezeld. Linux/macOS alatt a program a `jelszo.json`-t `0600`, a tanúsítványmappát `0700` jogosultsággal hozza létre (és a régebbi, tágabb jogú fájlokat is javítja). Windows alatt a `%LOCALAPPDATA%` eleve felhasználónkénti mappa.

## HTTPS és tanúsítványok

- HTTPS módban a szerver legalább TLS 1.2-t használ; TLS 1.2-ben csak ECDHE-kulcscserét és AEAD-titkosítókat (AES-GCM, ChaCha20) enged. Tömörítés és újratárgyalás tiltva.
- Saját tanúsítvány hiányában automatikus önaláírt tanúsítványt generál (1 évig érvényes, lejárat előtt 30 nappal megújul).
- Megbízható (nem önaláírt) tanúsítvány esetén a szerver HSTS fejlécet is küld.
- A megújított saját tanúsítványt a program percenként ellenőrzi, és újraindítás nélkül betölti.
- A privát kulcsot (`key.pem`, `<név>-key.pem`) soha ne tedd megosztott mappába. A `.pem`, `.key`, `.crt`, `.cer`, `.pfx`, `.p12` kiterjesztésű fájlokat a szerver akkor sem szolgálja ki, ha megosztott mappába kerülnek.

## Fájl- és útvonalvédelem

- A szerver minden kért útvonalat feloldja (szimbolikus linkek, Windows junction-ök), és ellenőrzi, hogy a megosztott gyökérkönyvtáron belül marad-e.
- **Rejtett elemek:** a ponttal kezdődő (pl. `.git`, `.env`) és a Windows rejtett attribútumú elemek, a `.py`, `.pyw`, `.pyc`, `.spec`, `.env` és tanúsítvány-/kulcsfájlok, valamint a `folders.txt` és `certs` nevű elemek nem jelennek meg és nem tölthetők le. A program ezt (a v1.12 óta) a feloldott, valódi útvonal minden elemére is ellenőrzi, így a Windows rövid (8.3) nevei (pl. `GIT~1`) vagy szimbolikus linkek sem kerülhetik meg.
- Windows-specifikus trükkök tiltva: alternatív adatfolyam (`fájl:stream`), eszköznevek (`CON`, `NUL`, `COM1` …), záró pont/szóköz, vezérlőkarakterek.
- A könyvtárak közvetlen listázása tiltott; mappák tartalma csak a `fajlok.html` fájlkezelőn keresztül látható.
- A szimbolikus linkek a fájlkezelőben és a ZIP-letöltésben nem jelennek meg.
- A nem HTML-fájlok közvetlen URL-lel csak azonos eredetű `Referer` fejléccel (azaz egy saját HTML-oldal erőforrásaként) tölthetők be. **A `Referer` a kliens által küldött fejléc, ezért ez nem hozzáférés-védelem**, csak a közvetlen linkelést nehezíti. A valódi védelem a jelszó és a rejtett fájlok szűrése.

## HTML-oldalak és szkriptek

A megosztott mappák `.html`/`.htm` oldalai teljes értékű weboldalként futnak: a közvetlen címükön (pl. `/Games/game_wall.html`) és a fájlkezelőből megnyitva is (a `fajlok.html?action=view` cím ilyenkor a saját címükre irányít). Ez kell ahhoz, hogy a saját oldalaid (pl. játékok, galériák) működjenek.

Következmény: egy megosztott mappába került **idegen HTML-fájl szkriptje** a bejelentkezett felhasználó nevében futhat, és elérheti a megosztott mappák fájljait. Ezért:

- ne tegyél nem megbízható forrásból származó `.html` fájlt (pl. letöltött weboldal-mentést, torrentből érkező tartalmat) megosztott mappába;
- ha ilyen tartalmat kell megosztanod, tömörítsd ZIP-be, vagy nevezd át a kiterjesztését.

Az SVG-, XML-, XHTML-, MHT- és hasonló „aktív” fájlok a fájlkezelőből megtekintve `Content-Security-Policy: sandbox` fejlécet kapnak, így bennük szkript nem fut.

A fájlkezelő oldala saját, szigorú CSP-vel (nonce-alapú szkriptengedéllyel) fut. Minden válasz `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN` és `Referrer-Policy: same-origin` fejlécet kap.

## Videóátalakítás (FFmpeg)

- Az `ffmpeg`/`ffprobe` csak a megosztott mappák fájljait kapja meg, és csak helyi fájlprotokollt használhat.
- A hivatkozó formátumú fájlokat (HLS/m3u8-, concat-lejátszási lista, DASH, képsorozat stb.) a program nem játssza le, mert ezek más helyi fájlokat olvastathatnának be az ffmpeg-gel, és a videóba ágyazva kiszivárogtathatnák őket.
- Az ffmpeg a program/EXE melletti mappából, a `%LOCALAPPDATA%\Webszerver\ffmpeg` mappából vagy a `PATH`-ról töltődik be (az aktuális munkakönyvtárból nem). A programmappa csak a te felhasználód számára legyen írható.

## Kérések és erőforráskorlátok

| Korlát | Érték |
|---|---|
| Egyidejű kapcsolatok összesen / egy (nem helyi) IP-ről | 100 / 16 |
| Kérés-időtúllépés / letöltés közbeni időkorlát | 20 mp / 300 mp |
| Kérések percenként IP-nként | 600 (felette 429 válasz) |
| Hibás kérések (403/404/TLS-hiba) | percenként 10 vagy óránként 20 felett ideiglenes tiltás |
| Tiltás hossza | 15 perc, ismétlődéskor 1 óra, 4 óra, legfeljebb 6 óra |
| Párhuzamos ZIP-letöltés összesen / IP-nként | 4 / 1 |
| Párhuzamos videóátalakítás összesen / IP-nként | 3 / 2 |
| Párhuzamos ffprobe-elemzés / kulcskocka-keresés | 3 / 2 |
| Párhuzamos fájlfa-olvasás | 2 (30 mp-es gyorsítótárral) |

- **Támadási útvonalak** (pl. `cgi-bin`, `wp-login.php`, `phpmyadmin`, `.env`, `.git`, `../`, a v1.13 óta `wp-content`, `wp-includes` és `wp-json` is) hibával végződő kérésnél azonnali tiltást váltanak ki. Bekapcsolt jelszavas védelemnél a be nem jelentkezett kliens minden ilyen kérése hibával végződik, akkor is, ha létezik ilyen nevű mappa; ezért ne ossz meg ilyen nevű mappát.
- A hivatkozó oldal (`Referer`) nélküli 403-as válaszok és a böngészők nyitva tartott, üres (keep-alive) kapcsolatainak időtúllépése nem számít bele a tiltási küszöbbe.
- A **helyi (privát, loopback, link-local) címekre** és a szerver saját publikus IP-jére az IP-tiltás és az IP-nkénti korlátok nem vonatkoznak, hogy a saját hálózat ne zárhassa ki magát. A bejelentkezési korlát viszont rájuk is érvényes.
- A tiltólista csak memóriában él; a program teljes újraindítása törli (a Stop/Start nem).

Ezek egyszerű alkalmazásszintű védelmek, nem garantálják a szolgáltatás rendelkezésre állását nagyobb túlterheléses támadás esetén.

## Publikus IP lekérdezése

A program több külső szolgáltatást (ipify, Amazon, icanhazip, ifconfig.me, ipinfo) keres meg ellenőrzött HTTPS-kapcsolaton a publikus IP-cím meghatározásához, induláskor és 2 percenként. Ez a lekérdezés nem konfigurál porttovábbítást, és nem küld adatot a kiszolgált tartalomról.
