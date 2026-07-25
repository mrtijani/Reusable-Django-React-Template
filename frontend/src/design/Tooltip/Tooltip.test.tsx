import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { Tooltip } from './Tooltip'

describe('Tooltip', () => {
  it('describes its child even before it is shown', () => {
    render(
      <Tooltip content="Copies the invite link">
        <button type="button">Copy</button>
      </Tooltip>,
    )
    expect(screen.getByRole('button', { name: 'Copy' })).toHaveAccessibleDescription('Copies the invite link')
  })

  it('reveals on keyboard focus, not only hover', async () => {
    const user = userEvent.setup()
    render(
      <Tooltip content="Copies the invite link">
        <button type="button">Copy</button>
      </Tooltip>,
    )
    await user.tab()
    expect(screen.getByRole('tooltip')).toBeVisible()
  })

  it('hides again on blur', async () => {
    const user = userEvent.setup()
    render(
      <>
        <Tooltip content="Copies the invite link">
          <button type="button">Copy</button>
        </Tooltip>
        <button type="button">Elsewhere</button>
      </>,
    )
    await user.tab()
    await user.tab()
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument()
  })
})
