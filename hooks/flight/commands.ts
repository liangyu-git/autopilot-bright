// Which command a Bash call runs, as far as the strip needs to know.

const HEREDOC = /<<-?\s*(['"]?)(\w+)\1([^\n]*)\n(?:[\s\S]*?\n)?\s*\2(?=\n|$)/g
/** Where a command may begin: at the start or after a separator, behind variables and time limits. */
const START = /(?:^|[;&|(\n]|\b(?:then|do|else))\s*(?:(?:\w+=\S*|timeout\s+\S+|time|nice|nohup|exec)\s+)*$/

const isOpen = (text: string): boolean => (text.match(/'/g) ?? []).length % 2 > 0 || (text.match(/"/g) ?? []).length % 2 > 0

/** What makes the shell report something else than the check's own result: a pipe, a list, the background. */
const HIDES = /[|;\n]|(?<![&>])&(?![&>])/

/**
 * Whether a call's result is that of `check`: it runs the check, and does not only mention it in a text
 * (a decision, a commit message, a search) or hand its output to another command.
 */
export const isRun = (command: string, check: string): boolean => {
  const text = command.replace(HEREDOC, '$3')
  for (let index = text.indexOf(check); index >= 0; index = text.indexOf(check, index + 1)) {
    const before = text.slice(0, index)
    const after = text.slice(index + check.length)
    if (!START.test(before) || isOpen(before) || !/^(?:$|[\s;&|)])/.test(after)) continue
    if (!HIDES.test(after.replace(/'[^']*'|"[^"]*"/g, '').trimEnd())) return true
  }

  return false
}
