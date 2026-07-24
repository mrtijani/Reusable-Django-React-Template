import { readFileSync } from 'node:fs'

export interface Violation {
  file: string
  line: number
  text: string
  rule: string
}

/*
 * Three rules, each targeting a value that IS a design decision:
 *
 *   hex-colour / rgb-colour — any literal colour.
 *   named-scale-literal     — a px/rem value on a property that has a scale
 *                             token (font-size, padding, margin, gap, radius).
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

/** Lines carrying this marker are exempt; the reason must follow it. */
const ALLOW = /design-token-exempt:/

/** Media queries must repeat breakpoint numbers — CSS @media cannot read var(). */
const MEDIA = /^\s*@(media|container)\b/

export function scanForHardcodedValues(files: string[]): Violation[] {
  const violations: Violation[] = []

  for (const file of files) {
    const lines = readFileSync(file, 'utf8').split('\n')
    lines.forEach((text, index) => {
      if (ALLOW.test(text) || MEDIA.test(text)) return

      const line = index + 1
      if (HEX.test(text)) violations.push({ file, line, text: text.trim(), rule: 'hex-colour' })
      if (RGB.test(text)) violations.push({ file, line, text: text.trim(), rule: 'rgb-colour' })
      if (SCALE.test(text)) {
        violations.push({ file, line, text: text.trim(), rule: 'named-scale-literal' })
      }
    })
  }

  return violations
}
