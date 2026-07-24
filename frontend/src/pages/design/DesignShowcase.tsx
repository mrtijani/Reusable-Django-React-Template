import { useState } from 'react'

import {
  Alert,
  Badge,
  Button,
  Card,
  Checkbox,
  DropdownMenu,
  EmptyState,
  Field,
  Input,
  Modal,
  Pagination,
  Radio,
  Select,
  Skeleton,
  Spinner,
  Table,
  Tabs,
  Textarea,
  Tooltip,
  useToast,
} from '../../design'
import { ThemeToggle } from '../../theme/ThemeToggle'
import styles from './DesignShowcase.module.css'

interface DemoRow {
  id: string
  name: string
  role: string
}

const rows: DemoRow[] = [
  { id: '1', name: 'Ada Lovelace', role: 'Owner' },
  { id: '2', name: 'Grace Hopper', role: 'Admin' },
]

/**
 * The kitchen sink. Dev-only (see App.tsx): it exists so a human can look at
 * every primitive in every state and both themes at once — the check the
 * automated gates deliberately do not attempt.
 */
export function DesignShowcase() {
  const [modalOpen, setModalOpen] = useState(false)
  const [tab, setTab] = useState('overview')
  const [page, setPage] = useState(1)
  const { show } = useToast()

  return (
    <div className={styles.page}>
      <div className={styles.row}>
        <h1>Design system</h1>
        <ThemeToggle />
      </div>

      <section className={styles.section}>
        <h2>Buttons</h2>
        <div className={styles.row}>
          <Button variant="primary">Primary</Button>
          <Button variant="secondary">Secondary</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="danger">Danger</Button>
        </div>
        <div className={styles.row}>
          <Button size="sm">Small</Button>
          <Button disabled>Disabled</Button>
          <Button loading>Loading</Button>
          <Tooltip content="Tooltips open on focus too">
            <Button>With tooltip</Button>
          </Tooltip>
        </div>
      </section>

      <section className={styles.section}>
        <h2>Form controls</h2>
        <div className={styles.grid}>
          <Field id="demo-email" label="Email" hint="We never share it." required>
            {(props) => <Input {...props} type="email" placeholder="you@example.com" />}
          </Field>
          <Field id="demo-error" label="Email" error="That address is not valid.">
            {(props) => <Input {...props} type="email" defaultValue="nope" />}
          </Field>
          <Field id="demo-select" label="Plan">
            {(props) => (
              <Select {...props}>
                <option value="basic">Basic</option>
                <option value="pro">Pro</option>
              </Select>
            )}
          </Field>
          <Field id="demo-notes" label="Notes">
            {(props) => <Textarea {...props} />}
          </Field>
          <div className={styles.row}>
            <Checkbox label="Email me" defaultChecked />
            <Radio name="demo-interval" label="Monthly" defaultChecked />
            <Radio name="demo-interval" label="Annual" />
          </div>
        </div>
      </section>

      <section className={styles.section}>
        <h2>Feedback</h2>
        <Alert tone="info">An informational message.</Alert>
        <Alert tone="success">Saved successfully.</Alert>
        <Alert tone="warning">Your card expires soon.</Alert>
        <Alert tone="danger" onRetry={() => show({ message: 'Retried', tone: 'success' })}>
          Could not load the page.
        </Alert>
        <div className={styles.row}>
          <Badge>Neutral</Badge>
          <Badge tone="accent">Accent</Badge>
          <Badge tone="success">Active</Badge>
          <Badge tone="warning">Past due</Badge>
          <Badge tone="danger">Expired</Badge>
          <Spinner />
        </div>
        <Skeleton lines={3} />
        <div className={styles.row}>
          <Button onClick={() => show({ message: 'Saved', tone: 'success' })}>Toast: success</Button>
          <Button onClick={() => show({ message: 'Something broke', tone: 'danger' })}>Toast: danger</Button>
        </div>
        <EmptyState
          title="No members yet"
          description="Invite someone to get started."
          action={{ label: 'Invite a member', onClick: () => show({ message: 'Invite sent' }) }}
        />
      </section>

      <section className={styles.section}>
        <h2>Data</h2>
        <Card title="Members" actions={<Button size="sm">Invite</Button>}>
          <Table
            caption="Members"
            columns={[
              { key: 'name', header: 'Name', cell: (row: DemoRow) => row.name },
              { key: 'role', header: 'Role', cell: (row: DemoRow) => <Badge>{row.role}</Badge> },
            ]}
            rows={rows}
            rowKey={(row) => row.id}
          />
          <Pagination page={page} pageCount={4} onChange={setPage} />
        </Card>
        <Tabs
          label="Demo sections"
          activeKey={tab}
          onChange={setTab}
          tabs={[
            { key: 'overview', label: 'Overview', content: <p>Overview panel</p> },
            { key: 'invoices', label: 'Invoices', content: <p>Invoices panel</p> },
          ]}
        />
      </section>

      <section className={styles.section}>
        <h2>Overlays</h2>
        <div className={styles.row}>
          <Button onClick={() => setModalOpen(true)}>Open modal</Button>
          <DropdownMenu
            label="Account"
            items={[
              { key: 'profile', label: 'Profile', onSelect: () => show({ message: 'Profile' }) },
              { key: 'signout', label: 'Sign out', onSelect: () => show({ message: 'Signed out' }) },
            ]}
          />
        </div>
        <Modal
          open={modalOpen}
          onClose={() => setModalOpen(false)}
          title="Confirm"
          footer={
            <>
              <Button onClick={() => setModalOpen(false)}>Cancel</Button>
              <Button variant="danger" onClick={() => setModalOpen(false)}>
                Delete
              </Button>
            </>
          }
        >
          <p>This cannot be undone.</p>
        </Modal>
      </section>
    </div>
  )
}
