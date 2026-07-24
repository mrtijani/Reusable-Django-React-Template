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
})
