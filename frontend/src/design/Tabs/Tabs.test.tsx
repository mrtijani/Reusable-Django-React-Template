import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Tabs } from './Tabs'

const tabs = [
  { key: 'overview', label: 'Overview', content: <p>Overview body</p> },
  { key: 'invoices', label: 'Invoices', content: <p>Invoices body</p> },
  { key: 'methods', label: 'Payment methods', content: <p>Methods body</p> },
]

describe('Tabs', () => {
  it('renders a labelled tablist with one tab per definition', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="overview" onChange={vi.fn()} />)
    expect(screen.getByRole('tablist', { name: 'Billing sections' })).toBeInTheDocument()
    expect(screen.getAllByRole('tab')).toHaveLength(3)
  })

  it('shows only the active panel', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="overview" onChange={vi.fn()} />)
    expect(screen.getByText('Overview body')).toBeInTheDocument()
    expect(screen.queryByText('Invoices body')).not.toBeInTheDocument()
  })

  it('marks the active tab selected and the others not', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="invoices" onChange={vi.fn()} />)
    expect(screen.getByRole('tab', { name: 'Invoices' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Overview' })).toHaveAttribute('aria-selected', 'false')
  })

  it('associates each panel with its tab', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="overview" onChange={vi.fn()} />)
    const panel = screen.getByRole('tabpanel')
    const tab = screen.getByRole('tab', { name: 'Overview' })
    expect(panel).toHaveAttribute('aria-labelledby', tab.id)
  })

  it('moves between tabs with the arrow keys', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="overview" onChange={onChange} />)

    screen.getByRole('tab', { name: 'Overview' }).focus()
    await user.keyboard('{ArrowRight}')
    expect(onChange).toHaveBeenCalledWith('invoices')
  })

  it('only the selected tab is in the tab order', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="invoices" onChange={vi.fn()} />)
    expect(screen.getByRole('tab', { name: 'Invoices' })).toHaveAttribute('tabindex', '0')
    expect(screen.getByRole('tab', { name: 'Overview' })).toHaveAttribute('tabindex', '-1')
  })
})
