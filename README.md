# Development Folder Crawler

Keyword: `code`

## Was der Workflow macht
- durchsucht beliebig viele konfigurierte Root-Verzeichnisse
- zeigt alle direkten Unterordner als Projekte dynamisch in Alfred an
- öffnet Projekte per Enter mit deinem frei konfigurierbaren Editor-Befehl
- unterstützt `alt`, `ctrl`, `shift` und `cmd` über frei definierbare Shell-Befehle

## Konfiguration
1. Workflow importieren
2. Alfred aufrufen und `code config` eingeben
3. `settings.json` anpassen:
   - `editor_command`: Standardaktion bei Enter
   - `roots`: Liste mit `name`, `path`, `emoji`
   - `modifier_actions`: Shell-Befehle je Modifier
4. Danach `code config` oder `code` und den Eintrag „Settings neu laden“ verwenden

## Platzhalter in Shell-Befehlen
- `{path}`: Projektpfad
- `{path_q}`: shell-escaped Projektpfad
- `{project_name}`: Ordnername des Projekts
- `{project_name_q}`: shell-escaped Projektname
- `{root_name}`: Anzeigename des konfigurierten Roots

## Beispiele
### VS Code als Standard
`open -a 'Visual Studio Code' '{path}'`

### Cursor als Standard
`open -a Cursor '{path}'`


### PhpStorm als Standard
Empfohlen mit JetBrains-Launcher:
`pstorm '{path}'`

Alternativ direkt per macOS `open` mit neuen Args:
`open -na 'PhpStorm.app' --args '{path}'`

### iTerm öffnen
`open -a iTerm '{path}'`

### neues Terminal im Projektpfad (zsh)
`osascript -e 'tell application "Terminal" to do script "cd {path_q}"'`

### Pfad kopieren
`printf %s {path_q} | pbcopy`


## v3 Hinweise
- Fuzzy Search mit einfachem Ranking
- Cache/Index für schnellere Ergebnisse
- zuletzt geöffnete Projekte werden bevorzugt
- `phpstorm {path}` wird abgefangen; falls der Launcher fehlt, wird auf `open -na "PhpStorm.app" --args ...` zurückgefallen
- `code reindex` baut den Index neu auf
