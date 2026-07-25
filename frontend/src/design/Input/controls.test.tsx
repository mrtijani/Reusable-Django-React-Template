import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Checkbox } from './Checkbox'
import { Input } from './Input'
import { Radio } from './Radio'
import { Select } from './Select'
import { Textarea } from './Textarea'

describe('form controls', () => {
  it('Input forwards typing to onChange', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<Input aria-label="Name" value="" onChange={onChange} />)
    await user.type(screen.getByLabelText('Name'), 'a')
    expect(onChange).toHaveBeenCalled()
  })

  it('Textarea renders a textarea element', () => {
    render(<Textarea aria-label="Notes" />)
    expect(screen.getByLabelText('Notes').tagName).toBe('TEXTAREA')
  })

  it('Select reports the chosen value', async () => {
    const user = userEvent.setup()
    render(
      <Select aria-label="Plan" defaultValue="basic">
        <option value="basic">Basic</option>
        <option value="pro">Pro</option>
      </Select>,
    )
    await user.selectOptions(screen.getByLabelText('Plan'), 'pro')
    expect(screen.getByLabelText('Plan')).toHaveValue('pro')
  })

  it('Checkbox is labelled by its own text and toggles on click', async () => {
    const user = userEvent.setup()
    render(<Checkbox label="Email me" />)
    const box = screen.getByRole('checkbox', { name: 'Email me' })
    expect(box).not.toBeChecked()
    await user.click(box)
    expect(box).toBeChecked()
  })

  it('Radio groups by name', async () => {
    const user = userEvent.setup()
    render(
      <>
        <Radio name="interval" value="monthly" label="Monthly" />
        <Radio name="interval" value="annual" label="Annual" />
      </>,
    )
    await user.click(screen.getByRole('radio', { name: 'Annual' }))
    expect(screen.getByRole('radio', { name: 'Annual' })).toBeChecked()
    expect(screen.getByRole('radio', { name: 'Monthly' })).not.toBeChecked()
  })

  it('a disabled control cannot be typed into', async () => {
    const user = userEvent.setup()
    render(<Input aria-label="Name" disabled />)
    await user.type(screen.getByLabelText('Name'), 'abc')
    expect(screen.getByLabelText('Name')).toHaveValue('')
  })
})
