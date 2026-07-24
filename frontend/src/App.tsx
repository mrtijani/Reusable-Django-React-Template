import { lazy, Suspense } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router'

import { ProtectedRoute } from './auth/ProtectedRoute'
import { NotificationBell } from './notifications/NotificationBell'
import { HomePage } from './pages/HomePage'
import { ForgotPasswordPage } from './pages/auth/ForgotPasswordPage'
import { LoginPage } from './pages/auth/LoginPage'
import { RegisterPage } from './pages/auth/RegisterPage'
import { ResetPasswordPage } from './pages/auth/ResetPasswordPage'
import { VerifyEmailPage } from './pages/auth/VerifyEmailPage'
import { BillingPage } from './pages/billing/BillingPage'
import { CheckoutReturnPage } from './pages/billing/CheckoutReturnPage'
import { PreferencesPage } from './pages/notifications/PreferencesPage'
import { MemberListPage } from './pages/orgs/MemberListPage'
import { OrganizationSwitcher } from './pages/orgs/OrganizationSwitcher'
import { RoleEditorPage } from './pages/orgs/RoleEditorPage'

// Dev-only: guarded so neither the module nor the route reaches a production
// build. A generated product must not ship the template's kitchen sink.
const DesignShowcase = import.meta.env.DEV
  ? lazy(() => import('./pages/design/DesignShowcase').then((m) => ({ default: m.DesignShowcase })))
  : null

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify" element={<VerifyEmailPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <HomePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/orgs"
          element={
            <ProtectedRoute>
              <NotificationBell />
              <OrganizationSwitcher />
            </ProtectedRoute>
          }
        />
        <Route
          path="/orgs/:slug/members"
          element={
            <ProtectedRoute>
              <MemberListPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/orgs/:slug/roles"
          element={
            <ProtectedRoute>
              <RoleEditorPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/orgs/:slug/billing"
          element={
            <ProtectedRoute>
              <BillingPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/settings/notifications"
          element={
            <ProtectedRoute>
              <PreferencesPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/orgs/:slug/billing/return"
          element={
            <ProtectedRoute>
              <CheckoutReturnPage />
            </ProtectedRoute>
          }
        />
        {DesignShowcase !== null && (
          <Route
            path="/design"
            element={
              <Suspense fallback={null}>
                <DesignShowcase />
              </Suspense>
            }
          />
        )}
      </Routes>
    </BrowserRouter>
  )
}
