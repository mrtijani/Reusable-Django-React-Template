import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ThemeProvider } from '../../theme/ThemeProvider'
import { ToastProvider } from '../../design/Toast/ToastProvider'
import { DesignShowcase } from './DesignShowcase'

describe('DesignShowcase', () => {
  it('renders a section per primitive group', () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <DesignShowcase />
        </ToastProvider>
      </ThemeProvider>,
    )
    for (const heading of ['Buttons', 'Form controls', 'Feedback', 'Data', 'Overlays']) {
      expect(screen.getByRole('heading', { name: heading })).toBeInTheDocument()
    }
  })

  it('renders every Button variant', () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <DesignShowcase />
        </ToastProvider>
      </ThemeProvider>,
    )
    for (const name of ['Primary', 'Secondary', 'Ghost', 'Danger']) {
      expect(screen.getByRole('button', { name })).toBeInTheDocument()
    }
  })
})
