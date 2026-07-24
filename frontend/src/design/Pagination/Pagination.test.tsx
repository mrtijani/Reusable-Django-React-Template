import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Pagination } from './Pagination'

describe('Pagination', () => {
  it('reports the current position', () => {
    render(<Pagination page={2} pageCount={5} onChange={vi.fn()} />)
    expect(screen.getByText('Page 2 of 5')).toBeInTheDocument()
  })

  it('moves forward and back', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<Pagination page={2} pageCount={5} onChange={onChange} />)

    await user.click(screen.getByRole('button', { name: 'Next page' }))
    expect(onChange).toHaveBeenCalledWith(3)

    await user.click(screen.getByRole('button', { name: 'Previous page' }))
    expect(onChange).toHaveBeenCalledWith(1)
  })

  it('disables previous on the first page and next on the last', () => {
    const { rerender } = render(<Pagination page={1} pageCount={3} onChange={vi.fn()} />)
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled()

    rerender(<Pagination page={3} pageCount={3} onChange={vi.fn()} />)
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled()
  })

  it('renders nothing when there is only one page', () => {
    const { container } = render(<Pagination page={1} pageCount={1} onChange={vi.fn()} />)
    expect(container).toBeEmptyDOMElement()
  })
})
