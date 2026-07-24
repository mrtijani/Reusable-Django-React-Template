import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import styles from './Toast.module.css'

export type ToastTone = 'info' | 'success' | 'danger'

export interface ToastInput {
  message: string
  tone?: ToastTone
  durationMs?: number
}

interface ToastRecord extends Required<Omit<ToastInput, 'durationMs'>> {
  id: number
}

interface ToastContextValue {
  show: (toast: ToastInput) => void
}

const ToastContext = createContext<ToastContextValue | null>(null)

const DEFAULT_DURATION_MS = 5000

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastRecord[]>([])
  const nextId = useRef(1)

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
  }, [])

  const show = useCallback(
    ({ message, tone = 'info', durationMs = DEFAULT_DURATION_MS }: ToastInput) => {
      const id = nextId.current
      nextId.current += 1
      setToasts((current) => [...current, { id, message, tone }])

      // A danger toast persists until dismissed: an error that disappears
      // before it can be read is worse than no error at all.
      if (tone !== 'danger') {
        window.setTimeout(() => dismiss(id), durationMs)
      }
    },
    [dismiss],
  )

  const value = useMemo<ToastContextValue>(() => ({ show }), [show])

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className={styles.region} data-testid="toast-region" role="status" aria-live="polite">
        {toasts.map((toast) => (
          <div key={toast.id} className={[styles.toast, styles[toast.tone]].join(' ')}>
            <span>{toast.message}</span>
            <Button variant="ghost" size="sm" aria-label="Dismiss notification" onClick={() => dismiss(toast.id)}>
              <span aria-hidden="true">×</span>
            </Button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast(): ToastContextValue {
  const value = useContext(ToastContext)
  if (value === null) {
    throw new Error('useToast must be used inside a ToastProvider')
  }
  return value
}
