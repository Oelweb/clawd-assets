# Clawd Discord Presence

Zeigt in Discord, was Claude Code gerade macht, mit animierten 3D-Clawds aus Blender.

| Denkt nach | Schreibt Code | Führt Befehle aus | Sucht / liest | Wartet auf dich | Fertig | Schläft |
|---|---|---|---|---|---|---|
| ![](3d/thinking.gif) | ![](3d/coding.gif) | ![](3d/running.gif) | ![](3d/searching.gif) | ![](3d/waiting.gif) | ![](3d/done.gif) | ![](3d/sleeping.gif) |

## Installieren

Schick Claude Code einfach das hier:

> Richte mir das Discord Presence aus https://github.com/Oelweb/clawd-assets ein. Folge der README.

Oder selbst (braucht Node.js 20.11+, git und die Discord-Desktop-App):

```sh
git clone https://github.com/Oelweb/clawd-assets.git
cd clawd-assets
node setup.mjs
```

Danach Claude Code neu starten. Den Ordner nicht verschieben, sonst `node setup.mjs` noch einmal ausführen.

**Gut zu wissen:** Der Name des Projektordners und der gerade bearbeiteten Datei sind für andere in Discord sichtbar.
Wer das nicht will, löscht in `clawd.mjs` die Zeile, die mit `state: [top.project, top.file]` anfängt.

## Anleitung für Claude

1. Prüfe `node --version` (mindestens 20.11) und `git --version`. Fehlt etwas, sag es dem Nutzer.
2. Sag dem Nutzer, dass Projektordner und Dateiname in Discord sichtbar sind, und frag, ob das okay ist.
   Wenn nicht: nach dem Klonen die Zeile mit `state: [top.project, top.file]` in `clawd.mjs` löschen.
3. Läuft schon ein anderes Claude-Presence (z. B. `claude-rpc`), zeigt Discord beide. Frag, bevor du es entfernst.
4. Klone das Repo an einen dauerhaften Ort, nicht in einen Temp-Ordner. Frag nicht nach dem Ort, nimm z. B. `~/clawd-assets`.
5. Führe im Ordner `node setup.mjs` aus. Das ergänzt die Hooks in `~/.claude/settings.json`, lässt alles andere stehen
   und legt vorher `settings.json.clawd-backup` an.
6. Der Nutzer startet Claude Code neu. Discord muss als Desktop-App laufen, und dort muss unter
   Einstellungen → Aktivitätsdatenschutz das Teilen der Aktivität an sein.

Fehlersuche: `CLAWD_DEBUG=1 node clawd.mjs daemon '{"id":"t","event":"PreToolUse","tool":"Edit","cwd":"/x/test","ts":<jetzt in ms>}'`
zeigt die Antworten von Discord (mit Strg+C beenden). Darin steht auch das Discord-Profil des Nutzers, also nicht weitergeben.

## Entfernen

```sh
node setup.mjs uninstall
```

Danach den Ordner löschen.

## Selbst ändern

- `clawd.mjs`: das Presence, ohne Abhängigkeiten. Startet mit der ersten Session und beendet sich nach der letzten.
- `clawd.py`: Modelle und Animationen. Rendern: `blender -b --factory-startup -P clawd.py -- coding`
- `gifs.py`: macht aus den Bildern die GIFs in `3d/` (braucht Pillow).
- Tests: `node --test`

Die GIFs lädt Discord aus diesem Repo. Für eigene `IMAGES` in `clawd.mjs` auf dein Repo ändern.

Inoffizielles Fan-Projekt, nicht von Anthropic.
