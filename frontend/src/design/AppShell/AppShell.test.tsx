import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AppShell } from './AppShell'

/**
 * Minimal, controllable matchMedia mock. jsdom doesn't implement matchMedia,
 * and the real implementation can't be driven from a test (the viewport
 * doesn't actually resize), so this stands in a MediaQueryList whose `change`
 * listener the test can invoke directly to simulate crossing the breakpoint.
 */
function mockMatchMedia() {
  let changeListener: ((event: MediaQueryListEvent) => void) | undefined

  const mediaQueryList = {
    matches: false,
    media: '(min-width: 768px)',
    addEventListener: vi.fn((type: string, listener: (event: MediaQueryListEvent) => void) => {
      if (type === 'change') changeListener = listener
    }),
    removeEventListener: vi.fn(),
  }

  vi.stubGlobal(
    'matchMedia',
    vi.fn().mockReturnValue(mediaQueryList) as unknown as typeof window.matchMedia,
  )

  return {
    fireDesktopChange: () => {
      changeListener?.({ matches: true } as MediaQueryListEvent)
    },
  }
}

const nav = [
  { key: 'home', label: 'Overview', to: '/', current: true },
  { key: 'orgs', label: 'Organizations', to: '/orgs' },
]

describe('AppShell', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders its brand, navigation, and content', () => {
    render(
      <AppShell brand="Acme" nav={nav}>
        <p>content</p>
      </AppShell>,
    )
    expect(screen.getByText('Acme')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Organizations' })).toHaveAttribute('href', '/orgs')
    expect(screen.getByRole('main')).toHaveTextContent('content')
  })

  it('marks the current item for assistive technology', () => {
    render(
      <AppShell brand="Acme" nav={nav}>
        <p>content</p>
      </AppShell>,
    )
    expect(screen.getByRole('link', { name: 'Overview' })).toHaveAttribute('aria-current', 'page')
  })

  it('exposes a skip link as the first focusable element', async () => {
    const user = userEvent.setup()
    render(
      <AppShell brand="Acme" nav={nav}>
        <p>content</p>
      </AppShell>,
    )
    await user.tab()
    expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveFocus()
  })

  it('opens and closes the mobile drawer, reporting its state', async () => {
    const user = userEvent.setup()
    render(
      <AppShell brand="Acme" nav={nav}>
        <p>content</p>
      </AppShell>,
    )
    const toggle = screen.getByRole('button', { name: 'Open navigation' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')

    await user.click(toggle)
    expect(screen.getByRole('button', { name: 'Close navigation' })).toHaveAttribute('aria-expanded', 'true')

    await user.keyboard('{Escape}')
    expect(screen.getByRole('button', { name: 'Open navigation' })).toBeInTheDocument()
  })

  it('force-closes the drawer when the viewport crosses into desktop', async () => {
    const media = mockMatchMedia()
    const user = userEvent.setup()
    render(
      <AppShell brand="Acme" nav={nav}>
        <p>content</p>
      </AppShell>,
    )

    const toggle = screen.getByRole('button', { name: 'Open navigation' })
    await user.click(toggle)
    expect(screen.getByRole('button', { name: 'Close navigation' })).toHaveAttribute('aria-expanded', 'true')

    act(() => {
      media.fireDesktopChange()
    })

    expect(screen.getByRole('button', { name: 'Open navigation' })).toHaveAttribute('aria-expanded', 'false')
  })

  it('renders header actions', () => {
    render(
      <AppShell brand="Acme" nav={nav} headerActions={<button type="button">Bell</button>}>
        <p>content</p>
      </AppShell>,
    )
    expect(screen.getByRole('button', { name: 'Bell' })).toBeInTheDocument()
  })
})
