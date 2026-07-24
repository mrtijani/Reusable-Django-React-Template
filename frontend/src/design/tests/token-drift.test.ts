import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

// vitest runs with the frontend/ directory as root.
const frontendRoot = resolve(__dirname, '../../..')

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

// DESIGN_TOKENS_DIR overrides this inside the frontend container, where
// design/ is bind-mounted read-only at /design (see compose.yaml). On the
// host, design/ is the frontend directory's sibling one level up.
const tokensDir = process.env.DESIGN_TOKENS_DIR || resolve(frontendRoot, '..', 'design')

// NOTE: this test only checks the FRONTEND generated copy against the
// canonical design/tokens.css. It deliberately does NOT also check
// website's generated copy: the frontend container has no legitimate way to
// see the website service's build context (a sibling Docker build context
// under a different service), and mounting the whole repository in just to
// reach it was rejected as too broad for a dependency-running container
// (backend source, .git, any host .env would all be exposed). The website
// copy is instead covered by the host-side regenerate-and-diff step in
// scripts/test.sh / scripts/test.ps1, which is the authoritative
// both-copies drift gate.
describe('design token copies', () => {
  const canonical = readLf(resolve(tokensDir, 'tokens.css'))

  it('frontend copy matches design/tokens.css', () => {
    const actual = readLf(resolve(frontendRoot, 'src/styles/tokens.generated.css'))
    expect(actual).toBe(HEADER + canonical)
  })

  it('the canonical file is the only one without the generated banner', () => {
    expect(canonical.startsWith('/* GENERATED FILE')).toBe(false)
  })
})
