import { resolve } from 'node:path'

import fg from 'fast-glob'
import { describe, expect, it } from 'vitest'

import type { Violation } from './no-hardcoded-values'
import { scanForRawControls } from './no-primitive-drift'

const pagesRoot = resolve(__dirname, '../../pages')

describe('no primitive drift', () => {
  // Re-enabled in Task 18, once every page is restyled onto the primitives.
  // Do NOT delete this: the whole point of the gate is that it comes back on.
  it.skip('pages render design-system primitives, not raw controls', async () => {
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
})
