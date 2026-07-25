import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { BillingPage } from './BillingPage'
import * as client from '../../api/client'
import { AuthProvider } from '../../auth/AuthProvider'
import type { MeResponse } from '../../auth/types'
import { ToastProvider } from '../../design'

function me(permissions: string[]): MeResponse {
  return {
    id: 1,
    email: 'owner@example.com',
    first_name: 'Ada',
    last_name: 'Lovelace',
    is_verified: true,
    date_joined: '2026-01-01T12:00:00Z',
    memberships: [{ slug: 'acme', name: 'Acme', role: 'Owner' }],
    active_organization: { slug: 'acme', name: 'Acme' },
    permissions,
  }
}

const FREE_PLAN = {
  id: 1,
  group: 'core',
  slug: 'free',
  name: 'Free',
  description: 'The free tier.',
  interval: 'month',
  amount: 0,
  currency: 'NGN',
  trial_days: 0,
  entitlements: [],
}

const PRO_PLAN = {
  id: 2,
  group: 'core',
  slug: 'pro',
  name: 'Pro',
  description: 'The paid tier.',
  interval: 'month',
  amount: 500000,
  currency: 'NGN',
  trial_days: 14,
  entitlements: [],
}

const PLANS = { count: 2, next: null, previous: null, results: [FREE_PLAN, PRO_PLAN] }

const SUBSCRIPTION_SNAPSHOT = {
  subscription: {
    id: 1,
    status: 'active',
    plan: { id: 1, slug: 'free', name: 'Free', interval: 'month', amount: 0, currency: 'NGN' },
    current_period_start: '2026-01-01T00:00:00Z',
    current_period_end: '2026-02-01T00:00:00Z',
    trial_end: null,
    cancel_at_period_end: false,
    canceled_at: null,
    grace_until: null,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  },
  entitlements: {},
}

const NO_SUBSCRIPTION_SNAPSHOT = { subscription: null, entitlements: {} }

const PAYMENTS = { count: 0, next: null, previous: null, results: [] }
const INVOICES = { count: 0, next: null, previous: null, results: [] }

function renderBilling(permissions: string[], snapshot: unknown = SUBSCRIPTION_SNAPSHOT) {
  vi.spyOn(client.api, 'get').mockImplementation((path: string) => {
    if (path === '/api/v1/auth/me/') return Promise.resolve(me(permissions))
    if (path === '/api/v1/billing/plans/') return Promise.resolve(PLANS)
    if (path.includes('/billing/subscription/')) return Promise.resolve(snapshot)
    if (path.includes('/billing/payments/')) return Promise.resolve(PAYMENTS)
    if (path.includes('/billing/invoices/')) return Promise.resolve(INVOICES)
    return Promise.reject(new Error(`unexpected GET ${path}`))
  })
  return render(
    <MemoryRouter initialEntries={['/orgs/acme/billing']}>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="/orgs/:slug/billing" element={<BillingPage />} />
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('BillingPage', () => {
  it('renders the current plan and the plan grid', async () => {
    renderBilling(['billing.view'])

    await waitFor(() => {
      expect(screen.getByTestId('current-plan')).toHaveTextContent('Free')
    })
    expect(screen.getByTestId('current-plan')).toHaveTextContent('active')
    expect(screen.getByTestId('plan-pro')).toBeInTheDocument()
  })

  it('redirects to the Paystack authorization url on subscribe when billing.manage is held', async () => {
    renderBilling(['billing.view', 'billing.manage'], NO_SUBSCRIPTION_SNAPSHOT)
    vi.spyOn(client.api, 'post').mockResolvedValue({
      authorization_url: 'https://paystack.test/pay/abc',
      reference: 'chk_1_abc',
    })

    await waitFor(() => {
      expect(screen.getByTestId('plan-pro')).toBeInTheDocument()
    })

    const originalLocation = window.location
    Object.defineProperty(window, 'location', {
      configurable: true,
      value: { ...originalLocation, href: '' },
    })

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Subscribe to Pro' }))

    await waitFor(() => {
      expect(client.api.post).toHaveBeenCalledWith('/api/v1/orgs/acme/billing/checkout/', { plan_slug: 'pro' })
    })
    await waitFor(() => {
      expect(window.location.href).toBe('https://paystack.test/pay/abc')
    })

    Object.defineProperty(window, 'location', { configurable: true, value: originalLocation })
  })

  it('hides manage actions without billing.manage', async () => {
    renderBilling(['billing.view'], NO_SUBSCRIPTION_SNAPSHOT)

    await waitFor(() => {
      expect(screen.getByTestId('plan-pro')).toBeInTheDocument()
    })
    expect(screen.queryByRole('button', { name: 'Subscribe to Pro' })).not.toBeInTheDocument()
  })
})
