import { readFileSync } from 'node:fs'

import type { Violation } from './no-hardcoded-values'

/*
 * Pages orchestrate; primitives decide how a control looks and behaves. A raw
 * <input> in a page is how a design system dies — it works, it looks nearly
 * right, and it silently opts out of the label wiring, focus ring, touch target,
 * and dark theme that Field and Input provide for free.
 *
 * Only these five are checked, because these are the ones with primitives that
 * carry non-obvious behaviour. <div>, <span>, <a>, <form>, <label> stay free.
 */
const RULES: Array<{ rule: string; pattern: RegExp }> = [
  { rule: 'raw-button', pattern: /<button[\s>]/ },
  { rule: 'raw-input', pattern: /<input[\s>]/ },
  { rule: 'raw-textarea', pattern: /<textarea[\s>/]/ },
  { rule: 'raw-select', pattern: /<select[\s>]/ },
  { rule: 'raw-table', pattern: /<table[\s>]/ },
]

/** Lines carrying this marker are exempt; the reason must follow it. */
const ALLOW = /primitive-drift-exempt:/

export function scanForRawControls(files: string[]): Violation[] {
  const violations: Violation[] = []

  for (const file of files) {
    const lines = readFileSync(file, 'utf8').split('\n')
    lines.forEach((text, index) => {
      if (ALLOW.test(text)) return
      for (const { rule, pattern } of RULES) {
        if (pattern.test(text)) {
          violations.push({ file, line: index + 1, text: text.trim(), rule })
        }
      }
    })
  }

  return violations
}
