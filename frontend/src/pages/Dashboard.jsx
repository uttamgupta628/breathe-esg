import { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts';
import api from '../api';

const COLORS = ['#fb923c','#60a5fa','#c084fc'];

function StatCard({ label, value, sub, color }) {
  return (
    <div className="card" style={{ flex: 1 }}>
      <div style={{ color: 'var(--muted)', fontSize: 11, textTransform: 'uppercase', letterSpacing: '.06em', marginBottom: 8 }}>{label}</div>
      <div style={{ fontSize: 28, fontWeight: 700, color: color || 'var(--text)' }}>{value}</div>
      {sub && <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 4 }}>{sub}</div>}
    </div>
  );
}

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/api/dashboard/').then(r => setData(r.data)).finally(() => setLoading(false));
  }, []);

  if (loading) return <div style={{ padding: 40, color: 'var(--muted)' }}>Loading…</div>;
  if (!data)   return <div style={{ padding: 40, color: 'var(--danger)' }}>Failed to load dashboard.</div>;

  const { scope_totals, status_counts, total_co2e_kg, category_breakdown, recent_batches } = data;

  const scopeData = [
    { name: 'Scope 1', kg: scope_totals.scope1.co2e_kg },
    { name: 'Scope 2', kg: scope_totals.scope2.co2e_kg },
    { name: 'Scope 3', kg: scope_totals.scope3.co2e_kg },
  ];

  const catData = (category_breakdown || []).map(c => ({
    name: c.category.replace(/_/g,' ').replace(/business travel/i,'Travel'),
    kg: c.co2e_kg,
  }));

  return (
    <div style={{ padding: 28, maxWidth: 1100 }}>
      <h1 style={{ fontSize: 22, fontWeight: 700, marginBottom: 24 }}>Dashboard</h1>

      {/* KPI row */}
      <div style={{ display: 'flex', gap: 16, marginBottom: 24 }}>
        <StatCard label="Total CO₂e (approved)" value={`${(total_co2e_kg/1000).toFixed(2)} tCO₂e`} color="var(--accent)" />
        <StatCard label="Scope 1" value={`${(scope_totals.scope1.co2e_kg/1000).toFixed(2)} t`} color="#fb923c" sub="Direct combustion" />
        <StatCard label="Scope 2" value={`${(scope_totals.scope2.co2e_kg/1000).toFixed(2)} t`} color="var(--accent2)" sub="Purchased electricity" />
        <StatCard label="Scope 3" value={`${(scope_totals.scope3.co2e_kg/1000).toFixed(2)} t`} color="#c084fc" sub="Value chain" />
      </div>

      {/* Status row */}
      <div style={{ display: 'flex', gap: 16, marginBottom: 28 }}>
        {Object.entries(status_counts).map(([st, count]) => (
          <div key={st} className="card" style={{ flex: 1, textAlign: 'center' }}>
            <div style={{ fontSize: 24, fontWeight: 700 }}>{count}</div>
            <span className={`badge badge-${st}`}>{st}</span>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20, marginBottom: 28 }}>
        <div className="card">
          <div style={{ fontWeight: 600, marginBottom: 16 }}>Scope Breakdown (tCO₂e)</div>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={scopeData}>
              <XAxis dataKey="name" tick={{ fill:'var(--muted)', fontSize:11 }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill:'var(--muted)', fontSize:11 }} axisLine={false} tickLine={false} tickFormatter={v => `${(v/1000).toFixed(1)}t`} />
              <Tooltip formatter={v => [`${(v/1000).toFixed(3)} tCO₂e`]} contentStyle={{ background:'var(--surface2)', border:'1px solid var(--border)', borderRadius:6 }} />
              <Bar dataKey="kg" radius={[4,4,0,0]}>
                {scopeData.map((_, i) => <Cell key={i} fill={COLORS[i]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="card">
          <div style={{ fontWeight: 600, marginBottom: 16 }}>By Category (approved rows)</div>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={catData} layout="vertical">
              <XAxis type="number" tick={{ fill:'var(--muted)', fontSize:10 }} tickFormatter={v => `${(v/1000).toFixed(1)}t`} axisLine={false} tickLine={false} />
              <YAxis type="category" dataKey="name" width={100} tick={{ fill:'var(--muted)', fontSize:10 }} axisLine={false} tickLine={false} />
              <Tooltip formatter={v => [`${(v/1000).toFixed(3)} tCO₂e`]} contentStyle={{ background:'var(--surface2)', border:'1px solid var(--border)', borderRadius:6 }} />
              <Bar dataKey="kg" fill="var(--accent2)" radius={[0,4,4,0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Recent batches */}
      <div className="card">
        <div style={{ fontWeight: 600, marginBottom: 14 }}>Recent Batches</div>
        {recent_batches.length === 0 ? (
          <div style={{ color:'var(--muted)', fontSize:13 }}>No batches yet. Upload data to get started.</div>
        ) : (
          <table>
            <thead><tr>
              <th>Source</th><th>File</th><th>Rows</th><th>Errors</th><th>Uploaded</th><th>Status</th>
            </tr></thead>
            <tbody>
              {recent_batches.map(b => (
                <tr key={b.id}>
                  <td><code style={{ fontSize:11, color:'var(--accent2)' }}>{b.source_type}</code></td>
                  <td style={{ color:'var(--muted)', fontSize:12 }}>{b.original_filename}</td>
                  <td>{b.row_count}</td>
                  <td style={{ color: b.error_count > 0 ? 'var(--danger)' : 'var(--muted)' }}>{b.error_count}</td>
                  <td style={{ color:'var(--muted)', fontSize:12 }}>{new Date(b.uploaded_at).toLocaleString()}</td>
                  <td><span className={`badge badge-${b.status}`}>{b.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
