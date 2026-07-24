import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Input } from '../Input/Input'
import { Field } from './Field'

describe('Field', () => {
  it('associates the label with the control', () => {
    render(
      <Field id="email" label="Email">
        {(props) => <Input {...props} type="email" />}
      </Field>,
    )
    expect(screen.getByLabelText('Email')).toHaveAttribute('id', 'email')
  })

  it('describes the control with the hint', () => {
    render(
      <Field id="email" label="Email" hint="We never share it.">
        {(props) => <Input {...props} />}
      </Field>,
    )
    expect(screen.getByLabelText('Email')).toHaveAccessibleDescription('We never share it.')
  })

  it('marks the control invalid and describes it with the error', () => {
    render(
      <Field id="email" label="Email" error="That address is not valid.">
        {(props) => <Input {...props} />}
      </Field>,
    )
    const input = screen.getByLabelText('Email')
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAccessibleDescription('That address is not valid.')
  })

  it('renders the error with role=alert so it is announced', () => {
    render(
      <Field id="email" label="Email" error="Required.">
        {(props) => <Input {...props} />}
      </Field>,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('Required.')
  })

  it('describes with both hint and error when both are present', () => {
    render(
      <Field id="email" label="Email" hint="Work address." error="Required.">
        {(props) => <Input {...props} />}
      </Field>,
    )
    expect(screen.getByLabelText('Email')).toHaveAccessibleDescription('Work address. Required.')
  })

  it('is not marked invalid when there is no error', () => {
    render(
      <Field id="email" label="Email">
        {(props) => <Input {...props} />}
      </Field>,
    )
    expect(screen.getByLabelText('Email')).not.toHaveAttribute('aria-invalid')
  })
})
