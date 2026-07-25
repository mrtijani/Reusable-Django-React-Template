import { useState } from 'react'

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Modal } from './Modal'

function Harness({ onClose = vi.fn() }: { onClose?: () => void }) {
  return (
    <div>
      <button type="button">outside</button>
      <Modal open onClose={onClose} title="Confirm">
        <p>Really?</p>
        <button type="button">first</button>
        <button type="button">second</button>
      </Modal>
    </div>
  )
}

describe('Modal', () => {
  it('renders nothing when closed', () => {
    render(
      <Modal open={false} onClose={vi.fn()} title="Confirm">
        body
      </Modal>,
    )
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('is a modal dialog labelled by its title', () => {
    render(<Harness />)
    const dialog = screen.getByRole('dialog', { name: 'Confirm' })
    expect(dialog).toHaveAttribute('aria-modal', 'true')
  })

  it('moves focus into the dialog on open', () => {
    render(<Harness />)
    expect(screen.getByRole('dialog')).toContainElement(document.activeElement as HTMLElement)
  })

  it('closes on Escape', async () => {
    const onClose = vi.fn()
    const user = userEvent.setup()
    render(<Harness onClose={onClose} />)
    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledOnce()
  })

  it('closes when the close button is used', async () => {
    const onClose = vi.fn()
    const user = userEvent.setup()
    render(<Harness onClose={onClose} />)
    await user.click(screen.getByRole('button', { name: 'Close dialog' }))
    expect(onClose).toHaveBeenCalledOnce()
  })

  it('traps Tab inside the dialog', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    // Tab enough times to have escaped an untrapped dialog several times over.
    for (let i = 0; i < 8; i += 1) {
      await user.tab()
      expect(screen.getByRole('dialog')).toContainElement(document.activeElement as HTMLElement)
    }
  })

  it('restores focus to the trigger when it closes', async () => {
    const user = userEvent.setup()

    function Toggling() {
      const [open, setOpen] = useState(false)
      return (
        <>
          <button type="button" onClick={() => setOpen(true)}>
            open
          </button>
          <Modal open={open} onClose={() => setOpen(false)} title="Confirm">
            body
          </Modal>
        </>
      )
    }

    render(<Toggling />)
    const trigger = screen.getByRole('button', { name: 'open' })
    await user.click(trigger)
    await user.keyboard('{Escape}')

    expect(document.activeElement).toBe(trigger)
  })
})
