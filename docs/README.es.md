<div align="center">

<img src="../.claude-plugin/icon.png" width="96" alt="">

# autopilot

**Dale a Claude Code una idea, un cambio o una lista de errores y aléjate del teclado.**<br>
Un pequeño equipo planifica, desarrolla, revisa y prueba. Al volver encuentras un pull request, y tú decides si se fusiona.

[English](../README.md) · [繁體中文](README.zh-Hant.md) · [简体中文](README.zh-Hans.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · **Español** · [Français](README.fr.md) · [Deutsch](README.de.md)

<img src="demo/es.svg" width="702" alt="Demostración: se escribe una idea, un avión pasa por tres escalas encima de la línea de estado y al final espera un pull request ya probado.">

</div>

<sub>Traducción de la versión en inglés. Si algo suena raro, [avísanos](https://github.com/liangyu-git/autopilot-bright/issues).</sub>

## Qué obtienes

| Escribes | Al volver encuentras |
|---|---|
| `/autopilot:quick <cambio>` | Un solo pull request con el cambio, revisado y probado. |
| `/autopilot:full <idea>` | Una idea, planificada y desarrollada historia por historia, en un solo pull request. |
| `/autopilot:fix <errores>` | Un pull request para cada error, con la causa y una prueba que fallaba antes del arreglo. |

- **Sigue las costumbres de tu repositorio**: tu formato de commits, tus nombres de ramas, tus pruebas y tu CI.
- **No pregunta nada por el camino.** El equipo decide, y el pull request enumera cada decisión, empezando por las que conviene revisar.
- **Solo fusiona, despliega o gasta dinero si tú lo autorizas.** Nunca toca los archivos que tienes abiertos.

## Instalación

Necesitas [Claude Code](https://code.claude.com/docs), git y la [CLI de GitHub](https://cli.github.com) con la sesión iniciada (`gh auth login`). Tu proyecto debe ser un repositorio en GitHub; si aún no lo es, `init` te ofrece crear uno privado y te ayuda a iniciar sesión. En Claude Code, escribe:

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

Claude Code pregunta entonces dónde instalarlo: elige la primera línea, **Install for you**. Funciona al momento, sin reiniciar. Si ya tenías Claude Code abierto en otra ventana, escribe allí `/reload-plugins`.

Después, configúralo una vez en cada proyecto. En una terminal:

```
cd <tu proyecto>
claude
```

Y en Claude Code:

```
/autopilot:init
```

Primero te pregunta qué idioma quieres usar. Después analiza cómo funciona el proyecto, te hace dos o tres preguntas en una sola pantalla (puedes aceptar todas las respuestas recomendadas), revisa tu máquina y termina con una guía breve y un primer comando listo para pegar. Si falta [uv](https://docs.astral.sh/uv), que ejecuta sus scripts, te ofrece instalarlo.

## Tu primer vuelo

Elige algo pequeño y real:

```
/autopilot:quick muestra un mensaje cuando la búsqueda no encuentra nada
```

En aproximadamente medio minuto aparece un avión encima de tu línea de estado. Ya puedes irte. Solo evita que tu máquina se suspenda (en un Mac: `caffeinate -i` en otra terminal).

## Uso

**Un cambio.** Un retoque en una pantalla, un campo nuevo, una función pequeña:

```
/autopilot:quick añade un botón «Copiar enlace» al diálogo de compartir
```

**Una idea.** El equipo escribe un plan breve, lo divide en historias (partes pequeñas que se pueden desarrollar y probar por separado) y desarrolla, revisa y prueba cada una:

```
/autopilot:full que se puedan exportar, importar y compartir las notas
```

**Errores.** Números o enlaces de issues, una etiqueta, un archivo con una lista o tus propias palabras. Ejecútalo de nuevo más tarde: recogerá los errores nuevos y responderá a los comentarios de la revisión:

```
/autopilot:fix #12 #15
/autopilot:fix label:bug
```

**Si cambias de opinión.** Escribe justo debajo del informe qué quieres cambiar y se actualizará el mismo pull request. Más tarde, indica el pull request; aquí, uno que abrió `full`:

```
/autopilot:full PR #12: que también se pueda exportar a CSV
```

**Consultar y mantener.**

| Comando | Qué hace |
|---|---|
| `/autopilot:status` | Muestra los trabajos en curso, por dónde va cada uno y los pull requests abiertos. |
| `/autopilot:merge #12` | Lo fusiona, borra su rama y actualiza tu carpeta. También con tus palabras: `fusiona #12`. |
| `/autopilot:doctor` | Comprueba si autopilot puede trabajar aquí sin ti y te dice cómo resolver lo que lo impida. |
| `/autopilot:init` | Te permite cambiar tus respuestas de la configuración. |

## El avión

Una fila encima de tu propia línea de estado, solo mientras hay un trabajo en curso:

```
🛫 ━━━━● exportar ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ importar ────○ compartir ────🏁  1/3 stops  🔔 2 to look at: type “decisions”
```

| Ves | Significa |
|---|---|
| `●` `○` | Una escala es una historia (con `fix`, un error): hecha o pendiente. |
| turbulence | Falló una comprobación y se está corrigiendo el problema. |
| holding | El pull request está abierto y espera a la CI, o comprueba que no empiecen más verificaciones. |
| `✕` (skipped) | Esta parte necesita algo de ti. El resto siguió adelante, y el informe dice qué tienes que aportar. |
| `🔔` | Decisiones del equipo que quizá quieras mirar. El trabajo no se detiene por ellas. Escribe «decisions» para verlas; di cuáles te parecen bien y el número baja. El informe las enumera con los mismos números. |
| paused | Lo interrumpiste tú o hubo un error. Escribe `continúa`. |
| stopped, needs you | No puede seguir sin ti. El motivo aparece al lado, y el informe te da la línea que debes escribir. |

El avión habla inglés y chino; los informes y mensajes llegan en el idioma en que escribes. Para quitarlo: `/autopilot:init quita el avión`.

## Volver, parar, seguir

- **Cuando ha llegado**, suena el terminal. El informe empieza por lo que tienes que hacer; muchas veces, una sola cosa: decidir si se fusiona.
- **Para parar un trabajo**, escribe `detén el trabajo` en cualquier momento. Repite la misma petición para retomarlo.
- **Después de una interrupción**, escribe `continúa`. En una terminal nueva, ve primero al proyecto (`cd <tu proyecto>`) y luego usa `claude --continue`.

## Cuando algo va mal

| Qué pasa | Qué hacer |
|---|---|
| Dice que el proyecto no está configurado | `/autopilot:init` y, después, repite tu petición |
| Dice que esto no es un repositorio de git, o que falta GitHub | `/autopilot:init` en la carpeta del proyecto: te ofrece configurar ambos |
| Se detiene y pide permiso | Responde y continúa; si nadie responde, la terminal avisa con un sonido. Después, `/autopilot:doctor`, para que no vuelva a pasar |
| No puede abrir un pull request | `gh auth login`, con una cuenta que pueda escribir en el repositorio |
| No hay avión, pero el trabajo avanza | Sal y, en una terminal, desde la carpeta del proyecto, ejecuta `claude update` y luego `claude --continue`. El avión vuelve; si el trabajo está parado, escribe `continúa` |
| Cualquier otra cosa | `/autopilot:doctor` y, si no basta, [abre un issue](https://github.com/liangyu-git/autopilot-bright/issues) |

## Actualizar y desinstalar

Las versiones nuevas pueden llegar solas: escribe `/plugin`, abre **Marketplaces**, elige `autopilot-bright` y luego **Turn on auto-update**. Si no lo activas, autopilot te avisa al empezar un trabajo cuando hay una versión nueva, y la instalas a mano.

En una terminal:

```
claude plugin marketplace update autopilot-bright
claude plugin update autopilot@autopilot-bright
```

Reinicia Claude Code y escribe `/autopilot:update` en cada proyecto. Para desinstalarlo, escribe primero `/autopilot:init quita autopilot de este proyecto` en cada proyecto: retira lo que añadió y te dice qué se queda (ramas, pull requests, uv). Después, en una terminal:

```
claude plugin uninstall autopilot@autopilot-bright
claude plugin marketplace remove autopilot-bright
```

Si desinstalas el plugin sin ese paso, las reglas de permisos y `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE` se quedan en `.claude/settings.local.json` del proyecto, y los registros de autopilot en `.git/autopilot`; puedes borrar ambos a mano.

## Más

- [Cómo funciona](reference.md) (en inglés): el equipo, dónde se guarda cada cosa, todos los ajustes y cómo trabaja sin supervisión y gasta menos tokens.
- [Colaborar en autopilot](reference.md#develop) (en inglés).

Licencia MIT. La forma en que el equipo divide la planificación en documentos e historias se inspira en el [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD); autopilot es un proyecto independiente, sin afiliación con él.
