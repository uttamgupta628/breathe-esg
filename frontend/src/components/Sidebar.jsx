const LINKS = [
  { href: '#dashboard', label: 'Dashboard',   icon: '📊' },
  { href: '#upload',    label: 'Upload Data', icon: '📤' },
  { href: '#review',    label: 'Review Rows', icon: '🔍' },
  { href: '#batches',   label: 'Batches',     icon: '📦' },
];

export default function Sidebar({ active, onNav, user, onLogout }) {
  return (
    <aside style={{
      width: 220, background: 'var(--surface)', borderRight: '1px solid var(--border)',
      display: 'flex', flexDirection: 'column', height: '100vh', position: 'sticky', top: 0,
    }}>
      <div style={{ padding: '22px 20px 16px', borderBottom: '1px solid var(--border)' }}>
        <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--accent)' }}>🌿 Breathe ESG</div>
        <div style={{ color: 'var(--muted)', fontSize: 11, marginTop: 2 }}>{user?.tenant_name}</div>
      </div>
      <nav style={{ flex: 1, padding: '12px 10px' }}>
        {LINKS.map(l => (
          <div key={l.href}
            onClick={() => onNav(l.href.slice(1))}
            style={{
              padding: '9px 12px', borderRadius: 'var(--radius)', marginBottom: 2, cursor: 'pointer',
              background: active === l.href.slice(1) ? 'var(--surface2)' : 'transparent',
              color: active === l.href.slice(1) ? 'var(--text)' : 'var(--muted)',
              display: 'flex', gap: 10, alignItems: 'center', fontSize: 13, fontWeight: 500,
              transition: 'all .15s',
            }}
          >
            <span>{l.icon}</span>{l.label}
          </div>
        ))}
      </nav>
      <div style={{ padding: '14px 20px', borderTop: '1px solid var(--border)' }}>
        <div style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 6 }}>
          {user?.first_name} {user?.last_name}<br />
          <span style={{ fontSize: 10, textTransform: 'uppercase', letterSpacing: '.05em' }}>{user?.role}</span>
        </div>
        <button className="btn-secondary" onClick={onLogout} style={{ width: '100%', fontSize: 12 }}>Logout</button>
      </div>
    </aside>
  );
}
