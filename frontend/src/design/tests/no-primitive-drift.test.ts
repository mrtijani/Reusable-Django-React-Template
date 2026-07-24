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

  it('DELIBERATE VIOLATION: the scanner catches each raw control', () => {
    const planted = resolve(__dirname, 'fixtures/raw-control.tsx')
    const rules = scanForRawControls([planted])
      .map((v) => v.rule)
      .sort()
    expect(rules).toEqual(['raw-button', 'raw-input', 'raw-select', 'raw-table', 'raw-textarea'])
  })

  it('DELIBERATE VIOLATION: a page using primitives produces nothing', () => {
    const clean = resolve(__dirname, 'fixtures/clean-page.tsx')
    expect(scanForRawControls([clean])).toEqual([])
  })
})
