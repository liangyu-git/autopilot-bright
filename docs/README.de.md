<div align="center">

<img src="../.claude-plugin/icon.png" width="96" alt="">

# autopilot

**Gib Claude Code eine Idee, eine Änderung oder eine Liste von Bugs und mach solange etwas anderes.**<br>
Ein kleines Team plant, entwickelt, prüft und testet. Wenn du zurückkommst, wartet ein Pull Request, und du entscheidest, ob er gemergt wird.

[English](../README.md) · [繁體中文](README.zh-Hant.md) · [简体中文](README.zh-Hans.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Français](README.fr.md) · **Deutsch**

<img src="demo/de.svg" width="702" alt="Demo: Eine Idee wird eingegeben, ein Flugzeug fliegt über der Statuszeile an drei Stopps vorbei, am Ende wartet ein getesteter Pull Request.">

</div>

<sub>Übersetzung der englischen Fassung. Klingt etwas holprig? [Sag uns Bescheid](https://github.com/liangyu-git/autopilot-bright/issues).</sub>

## Was du bekommst

| Du gibst ein | Das wartet auf dich |
|---|---|
| `/autopilot:quick <Änderung>` | Eine Änderung in einem Pull Request, geprüft und getestet. |
| `/autopilot:full <Idee>` | Eine Idee, geplant und Story für Story umgesetzt, in einem Pull Request. |
| `/autopilot:fix <Bugs>` | Ein Pull Request pro Bug, mit der Ursache und einem Test, der vor der Korrektur fehlschlug. |

- **Es hält sich an die Regeln deines Repositorys**: an dein Commit-Format, deine Branch-Namen, deine Tests und deine CI.
- **Unterwegs stellt es keine Fragen.** Das Team entscheidet, und der Pull Request führt jede Entscheidung auf, angefangen mit denen, die einen Blick wert sind.
- **Es mergt nur, wenn du es sagst, deployt nie und gibt nie Geld aus.** Es fasst nie die Dateien an, die du geöffnet hast.

## Installation

Du brauchst [Claude Code](https://code.claude.com/docs), git und die [GitHub CLI](https://cli.github.com), angemeldet mit `gh auth login`. Gib in Claude Code ein:

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

Es funktioniert sofort, ohne Neustart. War Claude Code schon in einem anderen Fenster offen, gib dort `/reload-plugins` ein.

Richte es dann in jedem Projekt einmal ein. In einem Terminal:

```
cd <dein Projekt>
claude
```

Und in Claude Code:

```
/autopilot:init
```

Es fragt zuerst, welche Sprache du verwenden möchtest. Dann schaut es sich an, wie das Projekt funktioniert, zeigt dir eine einzige Seite mit Fragen (du kannst überall die empfohlene Antwort nehmen), prüft deinen Rechner und endet mit einer kurzen Anleitung und einem ersten Befehl zum Einfügen. Fehlt [uv](https://docs.astral.sh/uv), das die Skripte ausführt, bietet es die Installation an.

## Dein erster Flug

Nimm etwas Kleines, das du wirklich brauchst:

```
/autopilot:quick zeig eine Meldung, wenn die Suche nichts findet
```

Nach etwa einer halben Minute erscheint ein Flugzeug über deiner Statuszeile. Jetzt kannst du gehen. Lass nur den Rechner nicht einschlafen (auf dem Mac: `caffeinate -i` in einem zweiten Terminal).

## Benutzung

**Eine Änderung.** Eine kleine Anpassung der Oberfläche, ein neues Feld, eine kleine Funktion:

```
/autopilot:quick füge im Teilen-Dialog einen Button „Link kopieren“ hinzu
```

**Eine Idee.** Es schreibt einen kurzen Plan, teilt ihn in Storys auf (kleine Teile, die sich einzeln entwickeln und testen lassen) und entwickelt, prüft und testet jede einzelne:

```
/autopilot:full Notizen exportieren, importieren und teilen
```

**Bugs.** Issue-Nummern oder Links, ein Label, eine Datei mit einer Liste oder deine eigenen Worte. Starte es später noch einmal: Es kümmert sich um neue Bugs und beantwortet die Review-Kommentare:

```
/autopilot:fix #12 #15
/autopilot:fix label:bug
```

**Anders überlegt?** Gib Feedback zu einem Pull Request, den `full` geöffnet hat, und es arbeitet dort weiter:

```
/autopilot:full PR #12: auch als CSV exportieren
```

**Überblick und Wartung.**

| Befehl | Was er macht |
|---|---|
| `/autopilot:status` | Zeigt, was gerade läuft, wie weit es ist und welche Pull Requests offen sind. |
| `/autopilot:doctor` | Prüft, ob autopilot hier ohne dich arbeiten kann, und sagt dir, wie du Hindernisse beseitigst. |
| `/autopilot:init` | Damit änderst du deine Antworten aus der Einrichtung. |

## Das Flugzeug

Eine Zeile über deiner eigenen Statuszeile, nur solange gearbeitet wird:

```
🛫 ━━━━● Export ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ Import ────○ Teilen ────🏁  1/3 stops  🔔 2 for you to confirm
```

| Du siehst | Das heißt |
|---|---|
| `●` `○` | Ein Stopp ist eine Story (bei `fix` ein Bug): erledigt oder noch offen. |
| turbulence | Eine Prüfung ist fehlgeschlagen, der Fehler wird gerade behoben. |
| holding | Der Pull Request ist offen und wartet auf die CI. |
| `✕` (skipped) | Dieser Teil braucht etwas von dir. Der Rest ging weiter, und der Bericht sagt, was fehlt. |
| `🔔` | Entscheidungen des Teams, die du vielleicht bestätigen willst. Die Arbeit wartet nicht darauf. |
| paused | Du hast es unterbrochen, oder ein Fehler ist aufgetreten. Gib `weiter` ein. |
| stopped, needs you | Ohne dich geht es nicht weiter. Der Grund steht dahinter, und der Bericht nennt die Zeile zum Eintippen. |

Das Flugzeug spricht Englisch und Chinesisch; Berichte und Meldungen kommen in der Sprache, in der du schreibst. Ausschalten: `/autopilot:init Flugzeug ausschalten`.

## Zurückkommen, anhalten, weitermachen

- **Wenn du zurückkommst**, beginnt der Bericht mit dem, was du tun musst. Oft ist das nur eins: über den Merge entscheiden.
- **Zum Anhalten** drück Esc und schreib `Arbeit anhalten`. Mit derselben Anfrage geht es später weiter.
- **Nach einer Unterbrechung** schreib `weiter`. In einem neuen Terminal startest du im selben Ordner mit `claude --continue`.

## Wenn etwas nicht klappt

| Was passiert | Was du tust |
|---|---|
| Es sagt, das Projekt sei nicht eingerichtet | `/autopilot:init`, dann deine Anfrage noch einmal |
| Es hält an und fragt nach einer Berechtigung | `/autopilot:doctor` |
| Es kann keinen Pull Request öffnen | `gh auth login`, mit einem Konto, das ins Repository schreiben darf |
| Kein Flugzeug, aber die Arbeit läuft | Beende Claude Code und führe in einem Terminal im Ordner des Projekts `claude update` und dann `claude --continue` aus. Das Flugzeug kommt zurück; steht die Arbeit still, schreib `weiter` |
| Etwas anderes | `/autopilot:doctor`, dann [ein Issue öffnen](https://github.com/liangyu-git/autopilot-bright/issues) |

## Aktualisieren und entfernen

Neue Versionen können von selbst kommen: Gib `/plugin` ein, öffne **Marketplaces**, wähle `autopilot-bright` und dann **Turn on auto-update**. Sonst sagt dir autopilot zu Beginn einer Arbeit, wenn es eine neue Version gibt, und du aktualisierst von Hand.

In einem Terminal:

```
claude plugin marketplace update autopilot-bright
claude plugin update autopilot@autopilot-bright
```

Starte Claude Code neu und gib in jedem Projekt `/autopilot:update` ein. Zum Entfernen:

```
claude plugin uninstall autopilot@autopilot-bright
```

Was `init` in jedem Projekt in `.claude/settings.local.json` eingetragen hat (Berechtigungsregeln und `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`), bleibt dort stehen; lösch diese Zeilen, wenn du sie nicht mehr brauchst.

## Mehr

- [So funktioniert es](reference.md) (Englisch): das Team, wo was liegt, alle Einstellungen, und wie es unbeaufsichtigt arbeitet und Tokens spart.
- [An autopilot mitarbeiten](reference.md#develop) (Englisch).

MIT-Lizenz. Wie das Team die Planung in Dokumente und Storys aufteilt, ist von der [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD) inspiriert; autopilot ist ein eigenständiges Projekt und nicht mit ihr verbunden.
