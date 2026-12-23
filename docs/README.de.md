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
- **Es mergt, deployt und gibt Geld aus nur, wenn du es sagst.** Es fasst nie die Dateien an, die du geöffnet hast.

## Installation

Du brauchst [Claude Code](https://code.claude.com/docs), git und die [GitHub CLI](https://cli.github.com), angemeldet mit `gh auth login`. Dein Projekt muss ein Repository auf GitHub sein; ist es das noch nicht, bietet `init` an, ein privates anzulegen, und hilft dir beim Anmelden. Gib in Claude Code ein:

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

Claude Code fragt dann, wo es installiert werden soll: Nimm die erste Zeile, **Install for you**. Es funktioniert sofort, ohne Neustart. War Claude Code schon in einem anderen Fenster offen, gib dort `/reload-plugins` ein.

Richte es dann in jedem Projekt einmal ein. In einem Terminal:

```
cd <dein Projekt>
claude
```

Und in Claude Code:

```
/autopilot:init
```

Es fragt zuerst, welche Sprache du verwenden möchtest. Dann schaut es sich an, wie das Projekt funktioniert, stellt dir zwei oder drei Fragen auf einer Seite (du kannst überall die empfohlene Antwort nehmen), prüft deinen Rechner und endet mit einer kurzen Anleitung und einem ersten Befehl zum Einfügen. Fehlt [uv](https://docs.astral.sh/uv), das die Skripte ausführt, bietet es die Installation an.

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

**Anders überlegt?** Schreib direkt unter den Bericht, was anders sein soll, und derselbe Pull Request wird aktualisiert. Später nennst du den Pull Request, hier für einen, den `full` geöffnet hat:

```
/autopilot:full PR #12: auch als CSV exportieren
```

**Überblick und Wartung.**

| Befehl | Was er macht |
|---|---|
| `/autopilot:status` | Zeigt, was gerade läuft, wie weit es ist und welche Pull Requests offen sind. |
| `/autopilot:merge #12` | Mergt ihn, löscht seinen Branch und bringt deinen Ordner auf den neuesten Stand. Eigene Worte gehen auch: `merge #12`. |
| `/autopilot:doctor` | Prüft, ob autopilot hier ohne dich arbeiten kann, und sagt dir, wie du Hindernisse beseitigst. |
| `/autopilot:init` | Damit änderst du deine Antworten aus der Einrichtung. |

## Das Flugzeug

Eine Zeile über deiner eigenen Statuszeile, nur solange gearbeitet wird:

```
🛫 ━━━━● Export ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ Import ────○ Teilen ────🏁  1/3 stops  🔔 2 to look at: type “decisions”
```

| Du siehst | Das heißt |
|---|---|
| `●` `○` | Ein Stopp ist eine Story (bei `fix` ein Bug): erledigt oder noch offen. |
| turbulence | Eine Prüfung ist fehlgeschlagen, der Fehler wird gerade behoben. |
| holding | Der Pull Request ist offen und wartet auf die CI, oder autopilot stellt sicher, dass keine weiteren Prüfungen starten. |
| `✕` (skipped) | Dieser Teil braucht etwas von dir. Der Rest ging weiter, und der Bericht sagt, was fehlt. |
| `🔔` | Entscheidungen des Teams, die du dir vielleicht ansehen willst. Die Arbeit wartet nicht darauf. Gib `decisions` ein, um sie zu sehen; sag, welche in Ordnung sind, und die Zahl sinkt. Der Bericht führt die Entscheidungen unter denselben Nummern auf. |
| paused | Du hast es unterbrochen, oder ein Fehler ist aufgetreten. Gib `weiter` ein. |
| stopped, needs you | Ohne dich geht es nicht weiter. Der Grund steht dahinter, und der Bericht nennt die Zeile zum Eintippen. |

Das Flugzeug spricht Englisch und Chinesisch; Berichte und Meldungen kommen in der Sprache, in der du schreibst. Ausschalten: `/autopilot:init Flugzeug ausschalten`.

## Zurückkommen, anhalten, weitermachen

- **Wenn es angekommen ist**, klingelt das Terminal. Der Bericht beginnt mit dem, was du tun musst. Oft ist das nur eins: über den Merge entscheiden.
- **Zum Anhalten** schreib jederzeit `Arbeit anhalten`. Mit derselben Anfrage geht es später weiter.
- **Nach einer Unterbrechung** schreib `weiter`. In einem neuen Terminal gehst du zuerst in das Projekt (`cd <dein Projekt>`) und startest dann mit `claude --continue`.

## Wenn etwas nicht klappt

| Was passiert | Was du tust |
|---|---|
| Es sagt, das Projekt sei nicht eingerichtet | `/autopilot:init`, dann deine Anfrage noch einmal |
| Es sagt, das sei kein Git-Repository, oder GitHub fehlt | `/autopilot:init` im Ordner des Projekts: Es bietet an, beides einzurichten |
| Es hält an und fragt nach einer Berechtigung | Antworte, dann geht es weiter; antwortet niemand, meldet sich das Terminal mit einem Ton. Danach `/autopilot:doctor`, damit es nicht wieder passiert |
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

Starte Claude Code neu und gib in jedem Projekt `/autopilot:update` ein. Zum Entfernen gib zuerst in jedem Projekt `/autopilot:init entferne autopilot aus diesem Projekt` ein: Es nimmt heraus, was es hinzugefügt hat, und nennt, was bleibt (Branches, Pull Requests, uv). Dann in einem Terminal:

```
claude plugin uninstall autopilot@autopilot-bright
claude plugin marketplace remove autopilot-bright
```

Entfernst du das Plugin ohne diesen Schritt, bleiben die Berechtigungsregeln und `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` in der `.claude/settings.local.json` des Projekts und die Aufzeichnungen von autopilot in `.git/autopilot`; beides kannst du von Hand löschen.

## Mehr

- [So funktioniert es](reference.md) (Englisch): das Team, wo was liegt, alle Einstellungen, und wie es unbeaufsichtigt arbeitet und Tokens spart.
- [An autopilot mitarbeiten](reference.md#develop) (Englisch).

MIT-Lizenz. Wie das Team die Planung in Dokumente und Storys aufteilt, ist von der [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD) inspiriert; autopilot ist ein eigenständiges Projekt und nicht mit ihr verbunden.
