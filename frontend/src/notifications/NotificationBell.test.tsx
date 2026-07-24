import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { NotificationBell } from './NotificationBell'
import * as notifications from '../api/notifications'

function row(id: number, title: string, readAt: string | null) {
  return {
    id,
    category: 'system',
    event_type: 'system.announcement',
    title,
    body: 'Body text.',
    data: {},
    organization: null,
    read_at: readAt,
    created_at: '2026-01-01T12:00:00Z',
  }
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('NotificationBell', () => {
  it('shows the unread count as a badge', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 3 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 0, next: null, previous: null, results: [],
    })

    render(<NotificationBell />)

    expect(await screen.findByText('3')).toBeInTheDocument()
  })

  it('hides the badge when there is nothing unread', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 0 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 0, next: null, previous: null, results: [],
    })

    render(<NotificationBell />)

    await waitFor(() => {
      expect(screen.queryByTestId('unread-badge')).not.toBeInTheDocument()
    })
  })

  it('lists notifications when opened', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 1 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 1, next: null, previous: null, results: [row(1, 'Payment failed', null)],
    })

    render(<NotificationBell />)
    await userEvent.click(await screen.findByRole('button', { name: /notifications/i }))

    expect(await screen.findByText('Payment failed')).toBeInTheDocument()
  })

  it('marks one notification read and drops the count', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 1 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 1, next: null, previous: null, results: [row(1, 'Payment failed', null)],
    })
    const markRead = vi
      .spyOn(notifications, 'markRead')
      .mockResolvedValue(row(1, 'Payment failed', '2026-01-02T00:00:00Z'))

    render(<NotificationBell />)
    await userEvent.click(await screen.findByRole('button', { name: /notifications/i }))
    await userEvent.click(await screen.findByRole('button', { name: /mark read/i }))

    expect(markRead).toHaveBeenCalledWith(1)
    await waitFor(() => {
      expect(screen.queryByTestId('unread-badge')).not.toBeInTheDocument()
    })
  })

  it('refetches the list each time the panel is opened, so a new notification is not stuck behind the frozen mount-time list', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 1 })
    const listNotifications = vi
      .spyOn(notifications, 'listNotifications')
      .mockResolvedValueOnce({
        count: 1, next: null, previous: null, results: [row(1, 'Payment failed', null)],
      })
      .mockResolvedValueOnce({
        count: 2,
        next: null,
        previous: null,
        results: [row(1, 'Payment failed', null), row(2, 'New signup', null)],
      })

    render(<NotificationBell />)
    const toggle = await screen.findByRole('button', { name: /notifications/i })

    await userEvent.click(toggle)
    expect(await screen.findByText('Payment failed')).toBeInTheDocument()

    await userEvent.click(toggle) // close
    await userEvent.click(toggle) // reopen -> should refetch

    expect(await screen.findByText('New signup')).toBeInTheDocument()
    expect(listNotifications).toHaveBeenCalledTimes(2)
  })

  it('marks everything read', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 2 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 2,
      next: null,
      previous: null,
      results: [row(1, 'One', null), row(2, 'Two', null)],
    })
    const markAllRead = vi
      .spyOn(notifications, 'markAllRead')
      .mockResolvedValue({ updated: 2 })

    render(<NotificationBell />)
    await userEvent.click(await screen.findByRole('button', { name: /notifications/i }))
    await userEvent.click(await screen.findByRole('button', { name: /mark all read/i }))

    expect(markAllRead).toHaveBeenCalled()
  })
})
