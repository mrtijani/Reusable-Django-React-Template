import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Alert } from '../Alert/Alert'
import { Badge } from '../Badge/Badge'
import { Card } from '../Card/Card'
import { EmptyState } from '../Feedback/EmptyState'
import { Skeleton } from '../Feedback/Skeleton'
import { Spinner } from '../Feedback/Spinner'

describe('presentational primitives', () => {
  it('Card renders its title as a heading and its children', () => {
    render(<Card title="Members">body</Card>)
    expect(screen.getByRole('heading', { name: 'Members' })).toBeInTheDocument()
    expect(screen.getByText('body')).toBeInTheDocument()
  })

  it('Card without a title renders no heading', () => {
    render(<Card>body</Card>)
    expect(screen.queryByRole('heading')).not.toBeInTheDocument()
  })

  it('Alert with tone=danger is an alert; other tones are status', () => {
    const { rerender } = render(<Alert tone="danger">Boom</Alert>)
    expect(screen.getByRole('alert')).toHaveTextContent('Boom')

    rerender(<Alert tone="success">Fine</Alert>)
    expect(screen.getByRole('status')).toHaveTextContent('Fine')
  })

  it('Alert renders a retry action when given one', async () => {
    const onRetry = vi.fn()
    const user = userEvent.setup()
    render(
      <Alert tone="danger" onRetry={onRetry}>
        Could not load.
      </Alert>,
    )
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(onRetry).toHaveBeenCalledOnce()
  })

  it('Badge renders its text', () => {
    render(<Badge tone="success">Active</Badge>)
    expect(screen.getByText('Active')).toBeInTheDocument()
  })

  it('Spinner exposes an accessible loading label', () => {
    render(<Spinner />)
    expect(screen.getByRole('status', { name: 'Loading…' })).toBeInTheDocument()
  })

  it('Skeleton is hidden from assistive technology and renders the asked-for lines', () => {
    const { container } = render(<Skeleton lines={4} />)
    expect(container.querySelectorAll('[data-skeleton-line]')).toHaveLength(4)
    expect(container.firstElementChild).toHaveAttribute('aria-hidden', 'true')
  })

  it('EmptyState renders a heading, description, and a working action', async () => {
    const onClick = vi.fn()
    const user = userEvent.setup()
    render(
      <EmptyState
        title="No members yet"
        description="Invite someone to get started."
        action={{ label: 'Invite a member', onClick }}
      />,
    )
    expect(screen.getByRole('heading', { name: 'No members yet' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Invite a member' }))
    expect(onClick).toHaveBeenCalledOnce()
  })
})
