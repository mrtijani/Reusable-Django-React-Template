import { resolve } from 'node:path'

import fg from 'fast-glob'
import { describe, expect, it } from 'vitest'

import { scanForHardcodedValues, type Violation } from './no-hardcoded-values'

const frontendRoot = resolve(__dirname, '../..')
const websiteRoot = resolve(__dirname, '../../../../website/src')

/*
 * Only design/tokens.css and its generated copies may contain literal colours
 * and scale values. Everywhere else must go through a semantic token, because
 * that is the entire mechanism by which editing one file rebrands the product.
 */
const EXEMPT = [
  '**/tokens.generated.css',
  '**/*.test.ts',
  '**/*.test.tsx',
  '**/node_modules/**',
  '**/dist/**',
  '**/design/tests/fixtures/**',
]

describe('no hardcoded design values', () => {
  it('finds none in the frontend', async () => {
    const files = await fg(['**/*.css', '**/*.tsx', '**/*.ts'], {
      cwd: frontendRoot,
      absolute: true,
      ignore: EXEMPT,
    })
    expect(scanForHardcodedValues(files)).toEqual<Violation[]>([])
  })

  it('finds none in the website', async () => {
    const files = await fg(['**/*.css', '**/*.astro'], {
      cwd: websiteRoot,
      absolute: true,
      ignore: EXEMPT,
    })
    expect(scanForHardcodedValues(files)).toEqual<Violation[]>([])
  })

  // The companion. Without this, a scanner that silently matched nothing would
  // pass forever and we would never know the gate had stopped working.
  it('DELIBERATE VIOLATION: the scanner actually catches each rule', () => {
    const planted = resolve(__dirname, 'fixtures/violation.css')
    const violations = scanForHardcodedValues([planted])
    const rules = violations.map((v) => v.rule).sort()

    expect(rules).toEqual(['hex-colour', 'named-scale-literal', 'rgb-colour'])
  })

  it('DELIBERATE VIOLATION: a clean fixture produces nothing', () => {
    const clean = resolve(__dirname, 'fixtures/clean.css')
    expect(scanForHardcodedValues([clean])).toEqual([])
  })

  it('ignores a scale/hex value inside a single-line block comment', () => {
    const fixture = resolve(__dirname, 'fixtures/comment-block.css')
    expect(scanForHardcodedValues([fixture])).toEqual([])
  })

  it('ignores scale/hex values inside a multi-line block comment', () => {
    const fixture = resolve(__dirname, 'fixtures/comment-multiline.css')
    expect(scanForHardcodedValues([fixture])).toEqual([])
  })

  it('ignores a scale value inside a `//` line comment but still catches real code', () => {
    const fixture = resolve(__dirname, 'fixtures/comment-line.tsx')
    const violations = scanForHardcodedValues([fixture])
    expect(violations).toHaveLength(1)
    expect(violations[0]?.rule).toBe('named-scale-literal')
    expect(violations[0]?.line).toBe(3)
  })

  it('still flags a real violation sharing a line with a block comment', () => {
    // The primary risk case: the stripper must remove only the comment
    // portion and leave the code portion intact, in both orderings.
    const fixture = resolve(__dirname, 'fixtures/comment-and-code.css')
    const violations = scanForHardcodedValues([fixture])
    const rules = violations.map((v) => v.rule).sort()

    expect(violations).toHaveLength(2)
    expect(rules).toEqual(['named-scale-literal', 'named-scale-literal'])
    expect(violations.find((v) => v.line === 2)?.text).toBe('padding: 33px;')
    expect(violations.find((v) => v.line === 5)?.text).toBe('font-size: 20px;')
  })

  it('does not truncate a URL when stripping `//` comments', () => {
    const fixture = resolve(__dirname, 'fixtures/comment-url.tsx')
    const violations = scanForHardcodedValues([fixture])
    // The `//` in `https://` must survive stripping (it is preceded by `:`),
    // so the line is scanned in full. The hex-looking `#aabbcc` fragment
    // inside the URL string is then a residual, documented false positive
    // of the hex-colour rule — string-literal content is out of scope for
    // these CSS-oriented rules. What this test guards against is the `//`
    // rule eating the scheme and silently hiding the rest of the line.
    expect(violations).toEqual([
      { file: fixture, line: 1, text: violations[0]?.text, rule: 'hex-colour' },
    ])
    expect(violations[0]?.text).toContain('https://example.com')
  })
})
