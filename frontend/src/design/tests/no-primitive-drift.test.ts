import { mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'

import fg from 'fast-glob'
import { afterAll, describe, expect, it } from 'vitest'

import type { Violation } from './no-hardcoded-values'
import { scanForRawControls } from './no-primitive-drift'

const pagesRoot = resolve(__dirname, '../../pages')

describe('no primitive drift', () => {
  it('pages render design-system primitives, not raw controls', async () => {
    const files = await fg(['**/*.tsx'], {
      cwd: pagesRoot,
      absolute: true,
      // The showcase demonstrates primitives; tests may render raw elements.
      ignore: ['**/*.test.tsx', '**/design/**'],
    })
    expect(scanForRawControls(files)).toEqual<Violation[]>([])
  })

  it('DELIBERATE VIOLATION: the scanner catches each raw control, including multi-line tags', () => {
    const planted = resolve(__dirname, 'fixtures/raw-control.tsx')
    const violations = scanForRawControls([planted])
    const rules = violations.map((v) => v.rule).sort()
    expect(rules).toEqual(['raw-button', 'raw-input', 'raw-select', 'raw-table', 'raw-textarea'])

    // The <input ...\n/> and <button ...\n>...</button> in the fixture split
    // the opening tag across multiple lines — this is the dominant style in
    // frontend/src/pages/, and the whole point of this fix is that it's caught.
    const rawInput = violations.find((v) => v.rule === 'raw-input')
    expect(rawInput?.text).toBe('<input')

    const rawButton = violations.find((v) => v.rule === 'raw-button')
    expect(rawButton?.text).toBe('<button')
  })

  it('DELIBERATE VIOLATION: a page using primitives produces nothing', () => {
    const clean = resolve(__dirname, 'fixtures/clean-page.tsx')
    expect(scanForRawControls([clean])).toEqual([])
  })

  it('does not flag capitalized components — JSX is case-sensitive', () => {
    // Guards against a future careless edit adding the `i` flag to a rule: if
    // that happened, <Input /> and <Button> below (design-system primitives)
    // would start being flagged as raw controls, which would be wrong.
    const selfClosing = resolve(__dirname, 'fixtures/raw-input-self-closing.tsx')
    const violations = scanForRawControls([selfClosing])
    expect(violations.every((v) => v.rule !== 'raw-input' || v.text === '<input/>')).toBe(true)
    expect(violations.some((v) => v.text.includes('<Input') || v.text.includes('<Button'))).toBe(
      false,
    )
  })

  it('catches a self-closing raw control with no space before the slash', () => {
    // Only raw-textarea used to include '/' in its trailing-char class, so
    // <input/> (no space) evaded raw-input detection.
    const selfClosing = resolve(__dirname, 'fixtures/raw-input-self-closing.tsx')
    const violations = scanForRawControls([selfClosing])
    expect(violations.map((v) => v.rule)).toEqual(['raw-input'])
    expect(violations[0]?.text).toBe('<input/>')
  })

  // Platform-independent CRLF guard: on a Windows checkout with
  // core.autocrlf=true the working tree is CRLF, and the comment/rule regexes
  // (`.`/`$`) do not cross `\r` — so a `//` comment would fail to strip and its
  // contents would be scanned as code. This writes explicit CRLF so the guard
  // holds even on a Linux CI where checkouts are LF and the fixtures wouldn't
  // exercise it. See readSourceLines in no-hardcoded-values.ts.
  describe('is line-ending agnostic (CRLF)', () => {
    const dir = mkdtempSync(join(tmpdir(), 'primitive-drift-crlf-'))
    afterAll(() => rmSync(dir, { recursive: true, force: true }))

    it('strips a // comment that mentions a raw control, even with CRLF', () => {
      // The commented <input/> must NOT be flagged; only the real one must.
      const body = ['// Proves <input/> in a comment is ignored', '<input/>', ''].join('\r\n')
      const file = join(dir, 'crlf.tsx')
      writeFileSync(file, body)
      const violations = scanForRawControls([file])
      expect(violations.map((v) => v.rule)).toEqual(['raw-input'])
      expect(violations[0]?.line).toBe(2)
    })
  })
})
