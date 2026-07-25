import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Table } from './Table'

interface Member {
  id: string
  email: string
  role: string
}

const columns = [
  { key: 'email', header: 'Email', cell: (row: Member) => row.email },
  { key: 'role', header: 'Role', cell: (row: Member) => row.role },
]

const rows: Member[] = [
  { id: '1', email: 'ada@example.com', role: 'Owner' },
  { id: '2', email: 'grace@example.com', role: 'Member' },
]

describe('Table', () => {
  it('exposes its caption as the accessible name', () => {
    render(<Table caption="Members" columns={columns} rows={rows} rowKey={(r) => r.id} />)
    expect(screen.getByRole('table', { name: 'Members' })).toBeInTheDocument()
  })

  it('renders one header cell per column', () => {
    render(<Table caption="Members" columns={columns} rows={rows} rowKey={(r) => r.id} />)
    expect(screen.getAllByRole('columnheader')).toHaveLength(2)
  })

  it('renders one row per item with its cells', () => {
    render(<Table caption="Members" columns={columns} rows={rows} rowKey={(r) => r.id} />)
    const body = screen.getAllByRole('row').slice(1)
    expect(body).toHaveLength(2)
    expect(within(body[0]).getByText('ada@example.com')).toBeInTheDocument()
  })

  it('carries the column header on each cell so the mobile card stack stays labelled', () => {
    render(<Table caption="Members" columns={columns} rows={rows} rowKey={(r) => r.id} />)
    expect(screen.getByText('ada@example.com').closest('td')).toHaveAttribute('data-label', 'Email')
  })

  it('renders the empty slot instead of a table when there are no rows', () => {
    render(
      <Table caption="Members" columns={columns} rows={[]} rowKey={(r) => r.id} empty={<p>No members yet</p>} />,
    )
    expect(screen.getByText('No members yet')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})
