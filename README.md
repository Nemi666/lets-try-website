# lets-try-website

Dateien der Website lets-try.it.

- `vorschau/` → wird automatisch nach **lets-try.it/vorschau/** hochgeladen (nicht für Google).
- `live/` → wird automatisch auf **lets-try.it** hochgeladen. Nur freigegebene Seiten.
- `sicherung/` → Kopie der Live-Seite vom Server (Workflow „Sicherung vom Server holen“).

Benötigte Secrets (Settings → Secrets and variables → Actions):
`FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD`, `FTP_ROOT` (Ordner der Domain auf dem Server, mit `/` am Ende).
