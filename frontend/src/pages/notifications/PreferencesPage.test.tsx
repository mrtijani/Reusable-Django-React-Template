import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { PreferencesPage } from './PreferencesPage'
import * as notifications from '../../api/notifications'
import { ToastProvider } from '../../design'

function renderPreferences() {
  return render(
    <ToastProvider>
      <PreferencesPage />
    </ToastProvider>,
  )
}

const MATRIX = [
  {
    category: 'billing',
    label: 'Billing and subscription',
    channels: { in_app: true, email: true },
  },
  {
    category: 'system',
    label: 'System announcements',
    channels: { in_app: true, email: false },
  },
]

afterEach(() => {
  vi.restoreAllMocks()
})

describe('PreferencesPage', () => {
  it('renders every category and channel with its current value', async () => {
    vi.spyOn(notifications, 'getPreferences').mockResolvedValue(MATRIX)

    renderPreferences()

    expect(await screen.findByText('Billing and subscription')).toBeInTheDocument()
    expect(screen.getByText('System announcements')).toBeInTheDocument()

    const billingEmail = screen.getByLabelText('Billing and subscription — email')
    const systemEmail = screen.getByLabelText('System announcements — email')
    expect(billingEmail).toBeChecked()
    expect(systemEmail).not.toBeChecked()
  })

  it('sends only the toggled cell and shows the returned grid', async () => {
    vi.spyOn(notifications, 'getPreferences').mockResolvedValue(MATRIX)
    const put = vi.spyOn(notifications, 'putPreferences').mockResolvedValue([
      { ...MATRIX[0], channels: { in_app: true, email: false } },
      MATRIX[1],
    ])

    renderPreferences()
    await userEvent.click(await screen.findByLabelText('Billing and subscription — email'))

    await waitFor(() => {
      expect(put).toHaveBeenCalledWith([
        { category: 'billing', channel: 'email', enabled: false },
      ])
    })
    await waitFor(() => {
      expect(screen.getByLabelText('Billing and subscription — email')).not.toBeChecked()
    })
  })
})
