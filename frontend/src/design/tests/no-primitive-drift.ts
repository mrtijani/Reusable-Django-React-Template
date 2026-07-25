import { readFileSync } from 'node:fs'

import type { Violation } from './no-hardcoded-values'
import { stripComments } from './no-hardcoded-values'

/*
 * Pages orchestrate; primitives decide how a control looks and behaves. A raw
 * <input> in a page is how a design system dies — it works, it looks nearly
 * right, and it silently opts out of the label wiring, focus ring, touch target,
 * and dark theme that Field and Input provide for free.
 *
 * Only these five are checked, because these are the ones with primitives that
 * carry non-obvious behaviour. <div>, <span>, <a>, <form>, <label> stay free.
 *
 * JSX opening tags routinely wrap the tag name and its attributes across
 * several lines (`<input\n  type="text"\n/>`), so matching must not assume
 * the tag stays on one line. Each pattern matches `<tagname` followed by a
 * JSX boundary character — whitespace (including a newline), `/`, or `>` —
 * via a lookahead, and runs against the whole (comment-stripped) file text
 * with the global flag rather than line-by-line. Case-sensitive: JSX treats
 * lowercase tags as DOM elements and Capitalized tags as components, so
 * `<Button>`/`<Input>`/etc. (the primitives themselves) must never match.
 */
const RULES: Array<{ rule: string; pattern: RegExp }> = [
  { rule: 'raw-button', pattern: /<button(?=[\s/>])/g },
  { rule: 'raw-input', pattern: /<input(?=[\s/>])/g },
  { rule: 'raw-textarea', pattern: /<textarea(?=[\s/>])/g },
  { rule: 'raw-select', pattern: /<select(?=[\s/>])/g },
  { rule: 'raw-table', pattern: /<table(?=[\s/>])/g },
]

/** Lines carrying this marker are exempt; the reason must follow it. */
const ALLOW = /primitive-drift-exempt:/

export function scanForRawControls(files: string[]): Violation[] {
  const violations: Violation[] = []

  for (const file of files) {
    const rawLines = readFileSync(file, 'utf8').split('\n')

    // Strip comments line-by-line (sharing no-hardcoded-values' tokenizer) but
    // rejoin with '\n' so the stripped text has exactly as many lines as the
    // original — that keeps match-index-to-line-number mapping accurate.
    let insideBlockComment = false
    const strippedLines = rawLines.map((rawText) => {
      const stripped = stripComments(rawText, insideBlockComment, true)
      insideBlockComment = stripped.insideBlockComment
      return stripped.code
    })
    const content = strippedLines.join('\n')

    for (const { rule, pattern } of RULES) {
      pattern.lastIndex = 0
      let match: RegExpExecArray | null
      while ((match = pattern.exec(content)) !== null) {
        const upToMatch = content.slice(0, match.index)
        const line = upToMatch.split('\n').length
        const rawText = rawLines[line - 1] ?? ''

        if (!ALLOW.test(rawText)) {
          violations.push({ file, line, text: rawText.trim(), rule })
        }

        // Zero-width lookahead means lastIndex won't auto-advance past a
        // repeat match at the same position for degenerate patterns; these
        // patterns always consume at least the tag name, so this is just a
        // defensive guard against infinite loops.
        if (pattern.lastIndex === match.index) pattern.lastIndex++
      }
    }
  }

  return violations
}
