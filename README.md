# Kjøkkenskjerm

Kjøkkenside for en Google Nest Hub: radio, vær, oppskrifter, klokker og handleliste.
En Android-telefon med Termux kjører serveren og caster siden med `catt`.

- `src/server.py`: serveren
- `src/index.html`: siden på skjermen
- `src/lytt.html`: platelytteren (`/lytt`), åpnes på selve telefonen. Fingeravtrykket er portert fra ShazamIO (MIT)
- `src/admin.html`: oppsett fra mobilen (`/admin`)
- `kjokken.py`: ferdig bygget fil. Ikke rediger den; endre i `src/` og kjør `python3 build.py`
- `docs/`: handlelisten på mobilen, publisert med GitHub Pages. QR-koden på skjermen åpner den
- `start.sh`: starter serveren og finner skjermen på nettet
- `oppdater.sh`: henter siste `kjokken.py` og `start.sh` på telefonen og starter på nytt

Oppskrifter, handleliste og sted ligger i `data.json` på telefonen og er ikke med her.
