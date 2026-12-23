<div align="center">

<img src="../.claude-plugin/icon.png" width="96" alt="">

# autopilot

**아이디어나 변경 사항, 또는 버그 목록을 Claude Code에 맡기고 자리를 비우세요.**<br>
작은 팀이 계획하고, 구현하고, 리뷰하고, 테스트합니다. 돌아오면 풀 리퀘스트가 준비되어 있고, 병합 여부는 직접 결정하면 됩니다.

[English](../README.md) · [繁體中文](README.zh-Hant.md) · [简体中文](README.zh-Hans.md) · [日本語](README.ja.md) · **한국어** · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md)

<img src="demo/ko.svg" width="702" alt="데모: 아이디어를 입력하면 상태 줄 위의 비행기가 세 경유지를 지나고, 마지막에 테스트를 마친 풀 리퀘스트가 남습니다.">

</div>

<sub>영어판을 번역한 문서입니다. 어색한 표현이 있으면 [알려 주세요](https://github.com/liangyu-git/autopilot-bright/issues).</sub>

## 받게 되는 결과

| 입력하는 것 | 돌아왔을 때 있는 것 |
|---|---|
| `/autopilot:quick <변경>` | 변경 하나를 풀 리퀘스트 하나로. 리뷰와 테스트를 마친 상태입니다. |
| `/autopilot:full <아이디어>` | 아이디어를 계획하고 스토리별로 구현해 풀 리퀘스트 하나로. |
| `/autopilot:fix <버그>` | 버그마다 풀 리퀘스트 하나. 원인과, 수정 전에는 실패하던 테스트가 함께 들어 있습니다. |

- **저장소의 방식을 그대로 따릅니다**: 커밋 형식, 브랜치 이름, 테스트, CI를 바꾸지 않고 사용합니다.
- **도중에 묻지 않습니다.** 팀이 결정하고, 모든 결정을 풀 리퀘스트에 적습니다. 살펴볼 만한 결정이 맨 앞에 옵니다.
- **병합, 배포, 돈이 드는 작업은 허락할 때만 합니다.** 열어 둔 파일도 건드리지 않습니다.

## 설치

[Claude Code](https://code.claude.com/docs), git, 그리고 `gh auth login`으로 로그인한 [GitHub CLI](https://cli.github.com)가 필요합니다. 프로젝트는 GitHub에 있는 저장소여야 합니다. 아직 아니라면 `init`이 비공개 저장소를 만들고 로그인하는 것을 도와줍니다. Claude Code에 다음을 입력하세요.

```
/plugin marketplace add liangyu-git/autopilot-bright
/plugin install autopilot@autopilot-bright
```

그러면 Claude Code가 어디에 설치할지 묻습니다. 첫 줄의 **Install for you**를 고르세요. 다시 시작하지 않아도 바로 쓸 수 있습니다. 다른 창에 Claude Code가 이미 열려 있었다면 그 창에서 `/reload-plugins`를 입력하세요.

그런 다음 프로젝트마다 한 번씩 설정합니다. 터미널에서:

```
cd <내 프로젝트>
claude
```

Claude Code에서:

```
/autopilot:init
```

먼저 어떤 언어를 쓸지 물어봅니다. 그런 다음 프로젝트의 작업 방식을 파악하고, 한 화면에서 두세 가지 질문을 하고(모두 추천 답변을 골라도 됩니다), 컴퓨터 환경을 확인한 뒤, 짧은 안내와 바로 붙여 넣을 수 있는 첫 명령을 알려 줍니다. 스크립트 실행에 쓰는 [uv](https://docs.astral.sh/uv)가 없으면 설치할지 물어봅니다.

## 첫 비행

작지만 실제로 필요한 일을 하나 고르세요.

```
/autopilot:quick 검색 결과가 없을 때 안내 문구를 보여 줘
```

30초쯤 지나면 상태 줄 위에 비행기가 나타납니다. 이제 자리를 비워도 됩니다. 컴퓨터가 절전 모드로 들어가지 않게만 해 두세요(Mac이라면 다른 터미널에서 `caffeinate -i` 실행).

## 사용법

**변경 하나.** 화면 수정, 필드 추가, 작은 기능:

```
/autopilot:quick 공유 창에 "링크 복사" 버튼을 추가해 줘
```

**아이디어.** 짧은 계획을 쓰고 스토리(따로 구현하고 테스트할 수 있는 작은 단위)로 나눈 다음, 하나씩 구현하고 리뷰하고 테스트합니다.

```
/autopilot:full 메모를 내보내고 가져오고 공유할 수 있게 해 줘
```

**버그.** 이슈 번호나 링크, 라벨, 목록이 적힌 파일, 또는 평소 쓰는 말로 알려 주세요. 나중에 다시 실행하면 새 버그를 찾아 처리하고 리뷰 의견에도 답합니다.

```
/autopilot:fix #12 #15
/autopilot:fix label:bug
```

**생각이 바뀌었을 때.** 보고서 바로 아래에 바꾸고 싶은 점을 쓰면 같은 풀 리퀘스트가 업데이트됩니다. 나중에 말할 때는 풀 리퀘스트 번호를 적으세요(아래는 `full`이 연 풀 리퀘스트의 예).

```
/autopilot:full PR #12: CSV로도 내보낼 수 있게 해 줘
```

**확인과 관리.**

| 명령 | 하는 일 |
|---|---|
| `/autopilot:status` | 각 작업의 진행 정도와 열려 있는 풀 리퀘스트를 보여 줍니다. |
| `/autopilot:merge #12` | 병합하고 브랜치를 삭제한 다음 내 폴더를 최신 상태로 만듭니다. `#12 병합해 줘`처럼 평소 말로 해도 됩니다. |
| `/autopilot:doctor` | 자리를 비워도 작업이 잘 진행될지 확인하고, 방해되는 문제의 해결 방법을 알려 줍니다. |
| `/autopilot:init` | 설정할 때 고른 답변을 바꿉니다. |

## 비행기

작업이 진행되는 동안에만 원래 상태 줄 위에 한 줄이 나타납니다.

```
🛫 ━━━━● 내보내기 ━━━━━━━━━━━━━━✈╌╌ ╌╌╌ ╌╌╌ ╌╌╌ ○ 가져오기 ────○ 공유 ────🏁  1/3 stops  🔔 2 to look at: type “decisions”
```

| 보이는 것 | 뜻 |
|---|---|
| `●` `○` | 경유지 하나가 스토리 하나(`fix`에서는 버그 하나)입니다. ●는 완료, ○는 아직 남은 스토리입니다. |
| turbulence | 검사에 실패해 고치는 중입니다. |
| holding | 풀 리퀘스트를 열고 CI를 기다리거나, 더 시작되는 검사가 없는지 확인하는 중입니다. |
| `✕` (skipped) | 이 부분을 진행하려면 사용자의 도움이 필요합니다. 나머지는 계속 진행했고, 무엇이 필요한지는 보고서에 적혀 있습니다. |
| `🔔` | 팀이 내린 결정 중 살펴볼 만한 것입니다. 이 때문에 작업이 멈추지는 않습니다. `decisions`라고 입력하면 하나씩 설명해 줍니다. 괜찮은 결정을 알려 주면 🔔 숫자가 줄어듭니다. 보고서에도 같은 번호로 나옵니다. |
| paused | 직접 중단했거나 오류가 났습니다. `계속`이라고 입력하세요. |
| stopped, needs you | 사용자가 처리해 주어야 계속할 수 있습니다. 이유는 그 뒤에 표시되고, 입력할 명령은 보고서에 있습니다. |

비행기 줄은 영어와 중국어를 지원합니다. 보고서와 메시지는 사용하는 언어로 나옵니다. 끄려면: `/autopilot:init 비행기 표시를 꺼 줘`

## 돌아오기, 멈추기, 이어 하기

- **도착하면** 터미널에서 알림음이 울립니다. 보고서 맨 앞에 해야 할 일이 적혀 있습니다. 대개는 병합할지 결정하는 것 하나뿐입니다.
- **멈추려면** 언제든지 `작업을 중지해 줘`라고 입력하세요. 같은 요청을 다시 하면 이어서 진행합니다.
- **중단된 뒤에는** `계속`이라고 입력하세요. 새 터미널에서는 먼저 프로젝트 폴더로 이동한 다음(`cd <프로젝트>`) `claude --continue`로 시작하세요.

## 문제가 생겼을 때

| 상황 | 해결 방법 |
|---|---|
| 프로젝트가 설정되지 않았다고 나올 때 | `/autopilot:init`을 실행한 뒤 다시 요청하기 |
| git 저장소가 아니거나 GitHub에 연결되지 않았다고 할 때 | 프로젝트 폴더에서 `/autopilot:init`: 둘 다 설정하도록 도와줍니다 |
| 권한을 요청하며 멈출 때 | 답하면 계속 진행됩니다. 아무도 답하지 않으면 터미널이 소리로 알려 줍니다. 그런 다음 `/autopilot:doctor`로 다음에는 멈추지 않게 하기 |
| 풀 리퀘스트를 열지 못할 때 | 저장소에 쓸 수 있는 계정으로 `gh auth login` |
| 작업은 진행되는데 비행기가 없을 때 | 종료한 뒤, 터미널의 프로젝트 폴더에서 `claude update`, `claude --continue`를 차례로 실행하기. 비행기가 다시 나타납니다. 작업이 멈춰 있으면 `계속`이라고 입력하기 |
| 그 밖의 문제 | `/autopilot:doctor`, 그래도 안 되면 [이슈 남기기](https://github.com/liangyu-git/autopilot-bright/issues) |

## 업데이트와 제거

자동으로 업데이트하려면 `/plugin`을 입력하고 **Marketplaces**에서 `autopilot-bright`를 고른 다음 **Turn on auto-update**를 선택하세요. 켜지 않으면 새 버전이 나왔을 때 작업을 시작하면서 알려 주니, 직접 업데이트하면 됩니다.

터미널에서:

```
claude plugin marketplace update autopilot-bright
claude plugin update autopilot@autopilot-bright
```

Claude Code를 다시 시작한 다음 프로젝트마다 `/autopilot:update`를 입력하세요. 제거하려면 먼저 프로젝트마다 `/autopilot:init 이 프로젝트에서 autopilot을 제거해 줘`를 입력하세요. 추가했던 것을 지우고 남는 것(브랜치, 풀 리퀘스트, uv)을 알려 줍니다. 그런 다음 터미널에서:

```
claude plugin uninstall autopilot@autopilot-bright
claude plugin marketplace remove autopilot-bright
```

이 단계 없이 플러그인을 제거하면 권한 규칙과 `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`는 프로젝트의 `.claude/settings.local.json`에, autopilot의 기록은 `.git/autopilot`에 남습니다. 둘 다 직접 지울 수 있습니다.

## 더 알아보기

- [작동 방식](reference.md)(영어): 팀, 파일이 저장되는 위치, 모든 설정, 사람 없이 작업을 이어 가고 토큰을 아끼는 방법.
- [autopilot 개발에 참여하기](reference.md#develop)(영어).

MIT 라이선스. 계획을 문서와 스토리로 나누는 방식은 [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD)에서 영감을 받았습니다. autopilot은 독립 프로젝트이며 해당 프로젝트와 제휴 관계가 없습니다.
