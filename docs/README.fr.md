<div align="center">

<img src="../.claude-plugin/icon.png" width="96" alt="">

# autopilot

**Confiez à Claude Code une idée, une modification ou une liste de bugs, puis éloignez-vous du clavier.**<br>
Une petite équipe planifie, développe, relit et teste. À votre retour, une pull request vous attend, et c’est vous qui décidez de la fusionner ou non.

[English](../README.md) · [繁體中文](README.zh-Hant.md) · [简体中文](README.zh-Hans.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · **Français** · [Deutsch](README.de.md)

<img src="demo/fr.svg" width="702" alt="Démo : on saisit une idée, un avion passe par trois escales au-dessus de la barre d’état, et une pull request testée attend à la fin.">

</div>

<sub>Traduction de la version anglaise. Une tournure maladroite ? [Dites-le-nous](https://github.com/liangyu-git/autopilot-bright/issues).</sub>

## Ce que vous obtenez

| Vous tapez | À votre retour |
|---|---|
| `/autopilot:quick <modification>` | Votre modification dans une seule pull request, relue et testée. |
| `/autopilot:full <idée>` | Une idée, planifiée puis développée story par story, dans une seule pull request. |
| `/autopilot:fix <bugs>` | Une pull request par bug, avec sa cause et un test qui échouait avant la correction. |

- **Il suit les usages de votre dépôt** : votre format de commit, vos noms de branches, vos tests et votre CI.
- **Il ne pose aucune question en route.** L’équipe décide, et la pull request liste chaque décision, en commençant par celles qui méritent un coup d’œil.
- **Il ne fusionne, ne déploie et ne dépense d’argent que si vous l’y autorisez.** Il ne touche jamais aux fichiers que vous avez ouverts.

## Installation

Il vous faut [Claude Code](https://code.claude.com/docs), git et la [CLI GitHub](https://cli.github.com), connectée avec `gh auth login`. Votre projet doit être un dépôt sur GitHub ; si ce n’est pas encore le cas, `init` propose d’en créer un, privé, et vous aide à vous connecter. Dans Claude Code, tapez :

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

Claude Code demande ensuite où l’installer : prenez la première ligne, **Install for you**. Il fonctionne tout de suite, sans redémarrage. Si Claude Code était déjà ouvert dans une autre fenêtre, tapez-y `/reload-plugins`.

Configurez-le ensuite une fois par projet. Dans un terminal :

```
cd <votre projet>
claude
```

Puis dans Claude Code :

```
/autopilot:init
```

Il demande d’abord quelle langue vous voulez utiliser. Ensuite, il observe comment le projet fonctionne, pose deux ou trois questions sur un seul écran (vous pouvez accepter toutes les réponses recommandées), vérifie votre machine et termine par un court guide et une première commande prête à coller. Si [uv](https://docs.astral.sh/uv), qui exécute ses scripts, est absent, il propose de l’installer.

## Votre premier vol

Choisissez quelque chose de petit et de concret :

```
/autopilot:quick afficher un message quand la recherche ne trouve rien
```

En une demi-minute environ, un avion apparaît au-dessus de votre barre d’état. Vous pouvez partir. Veillez seulement à ce que l’ordinateur ne se mette pas en veille (sur Mac : `caffeinate -i` dans un autre terminal).

## Utilisation

**Une modification.** Une retouche d’interface, un nouveau champ, une petite fonctionnalité :

```
/autopilot:quick ajouter un bouton « Copier le lien » à la fenêtre de partage
```

**Une idée.** Il rédige un plan court, le découpe en stories (de petites parties que l’on peut développer et tester séparément), puis développe, relit et teste chacune d’elles :

```
/autopilot:full pouvoir exporter, importer et partager ses notes
```

**Des bugs.** Des numéros ou des liens d’issues, un label, un fichier contenant une liste, ou vos propres mots. Relancez-le plus tard : il prend en charge les nouveaux bugs et répond aux commentaires de relecture :

```
/autopilot:fix #12 #15
/autopilot:fix label:bug
```

**Vous changez d’avis ?** Écrivez juste sous le rapport ce que vous voulez changer, et la même pull request est mise à jour. Plus tard, indiquez la pull request, ici une que `full` a ouverte :

```
/autopilot:full PR #12: exporter aussi en CSV
```

**Suivre et entretenir.**

| Commande | Ce qu’elle fait |
|---|---|
| `/autopilot:status` | Affiche les travaux en cours, leur avancement et les pull requests ouvertes. |
| `/autopilot:merge #12` | Fusionne la pull request, supprime sa branche et met votre dossier à jour. Vos propres mots suffisent aussi : `fusionne #12`. |
| `/autopilot:doctor` | Vérifie qu’autopilot peut travailler ici sans vous et indique comment lever les blocages. |
| `/autopilot:init` | Permet de modifier vos réponses de configuration. |

## L’avion

Une ligne au-dessus de votre propre barre d’état, uniquement pendant un travail :

```
🛫 ━━━━● exporter ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ importer ────○ partager ────🏁  1/3 stops  🔔 2 to look at: type “decisions”
```

| Vous voyez | Cela signifie |
|---|---|
| `●` `○` | Une escale est une story (avec `fix`, un bug) : terminée ou à venir. |
| turbulence | Une vérification a échoué, la correction est en cours. |
| holding | La pull request est ouverte et attend la CI, ou vérifie qu’aucun autre contrôle ne démarre. |
| `✕` (skipped) | Cette partie a besoin de vous. Le reste a continué, et le rapport dit quoi fournir. |
| `🔔` | Des décisions de l’équipe auxquelles vous voudrez peut-être jeter un œil. Elles ne bloquent rien. Tapez `decisions` pour les voir ; dites lesquelles vous conviennent et le nombre diminue. Le rapport les liste avec les mêmes numéros. |
| paused | Vous l’avez interrompu, ou une erreur s’est produite. Tapez `continue`. |
| stopped, needs you | Impossible de continuer sans vous. La raison est indiquée à côté, et le rapport donne la ligne à taper. |

L’avion parle anglais et chinois ; les rapports et les messages arrivent dans la langue où vous écrivez. Pour le masquer : `/autopilot:init masquer l’avion`.

## Revenir, arrêter, reprendre

- **À l’arrivée**, le terminal sonne. Le rapport commence par ce que vous avez à faire ; souvent une seule chose : décider de la fusion.
- **Pour arrêter un travail**, écrivez `arrête ce travail`, à tout moment. Refaites la même demande pour le reprendre.
- **Après une interruption**, écrivez `continue`. Dans un nouveau terminal, allez d’abord dans le projet (`cd <votre projet>`), puis lancez `claude --continue`.

## En cas de problème

| Ce qui se passe | Que faire |
|---|---|
| Il dit que le projet n’est pas configuré | `/autopilot:init`, puis refaites votre demande |
| Il dit que ce n’est pas un dépôt git, ou que GitHub manque | `/autopilot:init` dans le dossier du projet : il propose de configurer les deux |
| Il s’arrête et demande une autorisation | Répondez et il continue ; si personne ne répond, le terminal sonne. Ensuite, `/autopilot:doctor`, pour que cela ne se reproduise pas |
| Il ne peut pas ouvrir de pull request | `gh auth login`, avec un compte qui peut écrire dans le dépôt |
| Pas d’avion, mais le travail avance | Quittez, puis dans un terminal, depuis le dossier du projet, lancez `claude update`, puis `claude --continue`. L’avion revient ; si le travail est arrêté, écrivez `continue` |
| Autre chose | `/autopilot:doctor`, puis [ouvrez une issue](https://github.com/liangyu-git/autopilot-bright/issues) |

## Mettre à jour et désinstaller

Les nouvelles versions peuvent s’installer toutes seules : tapez `/plugin`, ouvrez **Marketplaces**, choisissez `autopilot-bright`, puis **Turn on auto-update**. Sinon, autopilot vous prévient au début d’un travail quand une nouvelle version est sortie, et vous l’installez à la main.

Dans un terminal :

```
claude plugin marketplace update autopilot-bright
claude plugin update autopilot@autopilot-bright
```

Redémarrez Claude Code, puis tapez `/autopilot:update` dans chaque projet. Pour le désinstaller, tapez d’abord `/autopilot:init retire autopilot de ce projet` dans chaque projet : il enlève ce qu’il a ajouté et indique ce qui reste (branches, pull requests, uv). Puis, dans un terminal :

```
claude plugin uninstall autopilot@autopilot-bright
claude plugin marketplace remove autopilot-bright
```

Si vous désinstallez le plugin sans cette étape, les règles d’autorisation et `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` restent dans le `.claude/settings.local.json` du projet, et les traces d’autopilot dans `.git/autopilot` ; vous pouvez supprimer les deux à la main.

## En savoir plus

- [Fonctionnement](reference.md) (en anglais) : l’équipe, l’emplacement des fichiers, tous les réglages, et comment il travaille sans surveillance en consommant moins de tokens.
- [Contribuer à autopilot](reference.md#develop) (en anglais).

Licence MIT. La façon dont l’équipe découpe la planification en documents et en stories s’inspire de la [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD) ; autopilot est un projet indépendant, sans affiliation avec elle.
