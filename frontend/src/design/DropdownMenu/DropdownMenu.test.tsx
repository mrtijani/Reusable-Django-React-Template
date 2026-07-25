import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { DropdownMenu } from './DropdownMenu'

function items(onSelect = vi.fn()) {
  return [
    { key: 'a', label: 'Profile', onSelect },
    { key: 'b', label: 'Settings', onSelect },
    { key: 'c', label: 'Sign out', onSelect },
  ]
}

describe('DropdownMenu', () => {
  it('starts closed and reports it', () => {
    render(<DropdownMenu label="Account" items={items()} />)
    expect(screen.getByRole('button', { name: 'Account' })).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('menu')).not.toBeInTheDocument()
  })

  it('opens on click and focuses the first item', async () => {
    const user = userEvent.setup()
    render(<DropdownMenu label="Account" items={items()} />)
    await user.click(screen.getByRole('button', { name: 'Account' }))

    expect(screen.getByRole('menu')).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: 'Profile' })).toHaveFocus()
  })

  it('moves through items with the arrow keys and wraps', async () => {
    const user = userEvent.setup()
    render(<DropdownMenu label="Account" items={items()} />)
    await user.click(screen.getByRole('button', { name: 'Account' }))

    await user.keyboard('{ArrowDown}')
    expect(screen.getByRole('menuitem', { name: 'Settings' })).toHaveFocus()

    await user.keyboard('{End}')
    expect(screen.getByRole('menuitem', { name: 'Sign out' })).toHaveFocus()

    await user.keyboard('{ArrowDown}')
    expect(screen.getByRole('menuitem', { name: 'Profile' })).toHaveFocus()

    await user.keyboard('{Home}')
    expect(screen.getByRole('menuitem', { name: 'Profile' })).toHaveFocus()
  })

  it('selects with Enter, closes, and returns focus to the trigger', async () => {
    const onSelect = vi.fn()
    const user = userEvent.setup()
    render(<DropdownMenu label="Account" items={items(onSelect)} />)
    const trigger = screen.getByRole('button', { name: 'Account' })

    await user.click(trigger)
    await user.keyboard('{Enter}')

    expect(onSelect).toHaveBeenCalledOnce()
    expect(screen.queryByRole('menu')).not.toBeInTheDocument()
    expect(trigger).toHaveFocus()
  })

  it('closes on Escape and returns focus to the trigger', async () => {
    const user = userEvent.setup()
    render(<DropdownMenu label="Account" items={items()} />)
    const trigger = screen.getByRole('button', { name: 'Account' })

    await user.click(trigger)
    await user.keyboard('{Escape}')

    expect(screen.queryByRole('menu')).not.toBeInTheDocument()
    expect(trigger).toHaveFocus()
  })

  it('does not select a disabled item', async () => {
    const onSelect = vi.fn()
    const user = userEvent.setup()
    render(
      <DropdownMenu label="Account" items={[{ key: 'a', label: 'Profile', onSelect, disabled: true }]} />,
    )
    await user.click(screen.getByRole('button', { name: 'Account' }))
    await user.click(screen.getByRole('menuitem', { name: 'Profile' }))
    expect(onSelect).not.toHaveBeenCalled()
  })
})
