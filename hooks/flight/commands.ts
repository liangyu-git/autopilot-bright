// Which command a Bash call runs, as far as the strip needs to know.

const HEREDOC = /<<-?\s*(['"]?)(\w+)\1([^\n]*)\n(?:[\s\S]*?\n)?\s*\2(?=\n|$)/g
/** Where a command may begin: at the start or after a separator, behind variables and time limits. */
const START = /(?:^|[;&|(\n]|\b(?:then|do|else))\s*(?:(?:\w+=\S*|timeout\s+\S+|time|nice|nohup|exec)\s+)*$/

const isOpen = (text: string): boolean => (text.match(/'/g) ?? []).length % 2 > 0 || (text.match(/"/g) ?? []).length % 2 > 0

/** Whether a call runs `check`, not only mentions it in a text: a decision, a commit message, a search. */
export const isRun = (command: string, check: string): boolean => {
  const text = command.replace(HEREDOC, '$3')
  for (let index = text.indexOf(check); index >= 0; index = text.indexOf(check, index + 1)) {
    const before = text.slice(0, index)
    if (START.test(before) && !isOpen(before) && /^(?:$|[\s;&|)])/.test(text.slice(index + check.length))) return true
  }

  return false
}
