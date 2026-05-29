import { useState } from 'react';
import axios from 'axios';

export default function Login({ onLogin }) {
  const [form, setForm] = useState({ username: '', password: '' });
  const [err, setErr] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async e => {
    e.preventDefault();
    setErr(''); setLoading(true);
    try {
      const { data } = await axios.post('/api/token/', form);
      localStorage.setItem('access', data.access);
      localStorage.setItem('refresh', data.refresh);
      const me = await axios.get('/api/me/', { headers: { Authorization: `Bearer ${data.access}` } });
      onLogin(me.data);
    } catch {
      setErr('Invalid credentials');
    } finally { setLoading(false); }
  };

  return (
    <div style={{ display:'flex', alignItems:'center', justifyContent:'center', minHeight:'100vh', background:'var(--bg)' }}>
      <div className="card" style={{ width: 360 }}>
        <div style={{ marginBottom: 28, textAlign: 'center' }}>
          <div style={{ fontSize: 28, fontWeight: 700, color: 'var(--accent)', letterSpacing: '-0.5px' }}>🌿 Breathe ESG</div>
          <div style={{ color: 'var(--muted)', marginTop: 6, fontSize: 13 }}>Emissions Data Review Platform</div>
        </div>
        <form onSubmit={submit}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <input placeholder="Username" value={form.username} onChange={e => setForm(p => ({...p, username: e.target.value}))} autoFocus />
            <input type="password" placeholder="Password" value={form.password} onChange={e => setForm(p => ({...p, password: e.target.value}))} />
            {err && <div style={{ color: 'var(--danger)', fontSize: 12 }}>{err}</div>}
            <button className="btn-primary" disabled={loading} style={{ marginTop: 4 }}>
              {loading ? 'Signing in…' : 'Sign in'}
            </button>
          </div>
        </form>
        <div style={{ marginTop: 16, color: 'var(--muted)', fontSize: 11, textAlign: 'center' }}>
          Demo: analyst / analyst123
        </div>
      </div>
    </div>
  );
}
