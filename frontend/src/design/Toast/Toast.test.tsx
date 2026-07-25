import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ToastProvider, useToast } from './ToastProvider'

function Trigger({ tone }: { tone?: 'info' | 'success' | 'danger' }) {
  const { show } = useToast()
  return (
    <button type="button" onClick={() => show({ message: 'Saved', tone })}>
      fire
    </button>
  )
}

describe('ToastProvider', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('renders a polite live region even with no toasts', () => {
    render(
      <ToastProvider>
        <span />
      </ToastProvider>,
    )
    expect(screen.getByTestId('toast-region')).toHaveAttribute('aria-live', 'polite')
  })

  it('shows a toast when asked', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'fire' }))
    expect(screen.getByText('Saved')).toBeInTheDocument()
  })

  it('auto-dismisses an info toast', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'fire' }))
    act(() => {
      vi.advanceTimersByTime(5001)
    })
    expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  })

  it('never auto-dismisses a danger toast', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    render(
      <ToastProvider>
        <Trigger tone="danger" />
      </ToastProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'fire' }))
    act(() => {
      vi.advanceTimersByTime(60_000)
    })
    expect(screen.getByText('Saved')).toBeInTheDocument()
  })

  it('can be dismissed by hand', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    render(
      <ToastProvider>
        <Trigger tone="danger" />
      </ToastProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'fire' }))
    await user.click(screen.getByRole('button', { name: 'Dismiss notification' }))
    expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  })

  it('throws outside a provider, rather than silently doing nothing', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(() => render(<Trigger />)).toThrow(/ToastProvider/)
    spy.mockRestore()
  })
})
