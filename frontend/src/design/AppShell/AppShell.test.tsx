import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { AppShell } from './AppShell'

const nav = [
  { key: 'home', label: 'Overview', to: '/', current: true },
  { key: 'orgs', label: 'Organizations', to: '/orgs' },
]

describe('AppShell', () => {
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

  it('renders header actions', () => {
    render(
      <AppShell brand="Acme" nav={nav} headerActions={<button type="button">Bell</button>}>
        <p>content</p>
      </AppShell>,
    )
    expect(screen.getByRole('button', { name: 'Bell' })).toBeInTheDocument()
  })
})
