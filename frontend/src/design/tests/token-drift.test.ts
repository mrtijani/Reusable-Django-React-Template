import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

// vitest runs with the frontend/ directory as root; the repo root is two up.
// REPO_ROOT_DIR overrides this inside the frontend container, where /app is
// only the frontend build context and the website copy this test also checks
// is unreachable by relative path (see compose.yaml's `.:/repo:ro` mount).
const repoRoot = process.env.REPO_ROOT_DIR || resolve(__dirname, '../../../..')

const HEADER = [
  '/* GENERATED FILE — DO NOT EDIT.',
  ' * Source: design/tokens.css',
  ' * Regenerate: bash scripts/sync-tokens.sh   (or: powershell -File scripts/sync-tokens.ps1)',
  ' */',
  '',
].join('\n')

function readLf(path: string): string {
  return readFileSync(path, 'utf8').replace(/\r\n/g, '\n')
}

const tokensDir = process.env.DESIGN_TOKENS_DIR || resolve(repoRoot, 'design')

describe('design token copies', () => {
  const canonical = readLf(resolve(tokensDir, 'tokens.css'))

  it.each([
    ['frontend', 'frontend/src/styles/tokens.generated.css'],
    ['website', 'website/src/styles/tokens.generated.css'],
  ])('%s copy matches design/tokens.css', (_app, relative) => {
    const actual = readLf(resolve(repoRoot, relative))
    expect(actual).toBe(HEADER + canonical)
  })

  it('the canonical file is the only one without the generated banner', () => {
    expect(canonical.startsWith('/* GENERATED FILE')).toBe(false)
  })
})
