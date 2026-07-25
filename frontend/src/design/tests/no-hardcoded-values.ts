import { readFileSync } from 'node:fs'

export interface Violation {
  file: string
  line: number
  text: string
  rule: string
}

/*
 * Four rules, each targeting a value that IS a design decision:
 *
 *   hex-colour / rgb-colour — any literal colour.
 *   named-scale-literal     — a px/rem value on a property that has a scale
 *                             token (font-size, padding, margin, gap, radius).
 *   literal-duration        — a bare ms/s literal on an animation/transition
 *                             declaration that has a duration token.
 *
 * Deliberately NOT flagged: structural pixel values (border-width: 1px,
 * outline-offset, transform translations, media-query widths). Those are not
 * design tokens and flagging them would produce noise the team learns to ignore
 * — which is how a gate dies.
 */
const HEX = /#[0-9a-fA-F]{3,8}\b/
const RGB = /\b(?:rgba?|hsla?)\s*\(/
const SCALE =
  /\b(font-size|padding|padding-\w+|margin|margin-\w+|gap|row-gap|column-gap|border-radius)\s*:\s*[^;]*?\d+(?:\.\d+)?(px|rem|em)/

/*
 * literal-duration targets `animation`/`transition` (and their `-duration`
 * longhands) declarations — the colon must follow the property name with only
 * whitespace between, which is what keeps this from matching sibling
 * properties like `animation-delay` or `transition-timing-function`.
 */
const DURATION_PROPERTY = /\b(animation|animation-duration|transition|transition-duration)\s*:/
const DURATION_LITERAL = /\b\d+(?:\.\d+)?(ms|s)\b/

/** Lines carrying this marker are exempt; the reason must follow it. */
const ALLOW = /design-token-exempt:/

/** Media queries must repeat breakpoint numbers — CSS @media cannot read var(). */
const MEDIA = /^\s*@(media|container)\b/

/** A `//` not immediately preceded by `:` (so `https://…` survives). */
const LINE_COMMENT = /(^|[^:])\/\/.*$/

/**
 * Reads a source file into lines, normalising line endings first.
 *
 * A CRLF checkout (Windows with `core.autocrlf=true`) would otherwise leave a
 * trailing `\r` on every line, and the comment/rule regexes use `.`/`$`, which
 * do not cross `\r` — so a `//` comment would fail to strip and its contents
 * would be scanned as if they were code. Normalising here keeps both this
 * scanner and `no-primitive-drift` line-ending-agnostic on every platform.
 */
export function readSourceLines(file: string): string[] {
  return readFileSync(file, 'utf8').replace(/\r\n?/g, '\n').split('\n')
}

/**
 * Strips comment content from a line so the rule regexes only ever see code.
 *
 * Block comments (`/* … *\/`) can span multiple lines, so callers must track
 * `insideBlockComment` across the lines of a single file and pass it in/out.
 * Line comments (`//`) only apply outside CSS, since `//` is not a CSS
 * comment marker.
 */
export function stripComments(
  text: string,
  insideBlockComment: boolean,
  supportsLineComments: boolean,
): { code: string; insideBlockComment: boolean } {
  let code = ''
  let rest = text
  let inside = insideBlockComment

  for (;;) {
    if (inside) {
      // Known limitation: this is line-based with no string-literal awareness, so a
      // `/*`-like substring inside a string with no later `*/` in that string could
      // desynchronize block-comment state (accepted trade-off vs. a full tokenizer).
      const end = rest.indexOf('*/')
      if (end === -1) return { code, insideBlockComment: true }
      rest = rest.slice(end + 2)
      inside = false
      continue
    }

    const start = rest.indexOf('/*')
    if (start === -1) {
      code += rest
      break
    }
    code += rest.slice(0, start)
    rest = rest.slice(start + 2)
    inside = true
  }

  if (supportsLineComments) code = code.replace(LINE_COMMENT, '$1')

  return { code, insideBlockComment: inside }
}

export function scanForHardcodedValues(files: string[]): Violation[] {
  const violations: Violation[] = []

  for (const file of files) {
    const supportsLineComments = !file.endsWith('.css')
    let insideBlockComment = false
    const lines = readSourceLines(file)

    lines.forEach((rawText, index) => {
      const stripped = stripComments(rawText, insideBlockComment, supportsLineComments)
      insideBlockComment = stripped.insideBlockComment
      const text = stripped.code

      if (ALLOW.test(rawText) || MEDIA.test(text)) return

      const line = index + 1
      if (HEX.test(text)) violations.push({ file, line, text: text.trim(), rule: 'hex-colour' })
      if (RGB.test(text)) violations.push({ file, line, text: text.trim(), rule: 'rgb-colour' })
      if (SCALE.test(text)) {
        violations.push({ file, line, text: text.trim(), rule: 'named-scale-literal' })
      }
      if (DURATION_PROPERTY.test(text) && DURATION_LITERAL.test(text)) {
        violations.push({ file, line, text: text.trim(), rule: 'literal-duration' })
      }
    })
  }

  return violations
}
