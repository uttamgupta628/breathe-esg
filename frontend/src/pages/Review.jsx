import { useEffect, useState, useCallback } from 'react';
import api from '../api';

const SCOPES    = ['','1','2','3'];
const STATUSES  = ['','pending','approved','flagged','rejected'];
const CATS      = ['','fuel_combustion','purchased_electricity','business_travel_air','business_travel_ground','business_travel_hotel','purchased_goods'];

function RowModal({ row, onClose, onUpdate }) {
  const [note, setNote] = useState('');
  const [reason, setReason] = useState(row.flag_reason || '');
  const [loading, setLoading] = useState(false);

  const act = async (action, extra={}) => {
    setLoading(true);
    try {
      const { data } = await api.post(`/api/rows/${row.id}/${action}/`, { note, reason, ...extra });
      onUpdate(data);
      onClose();
    } catch(e) { alert(e.response?.data?.error || 'Error') }
    finally { setLoading(false); }
  };

  return (
    <div style={{
      position:'fixed', inset:0, background:'rgba(0,0,0,.7)', display:'flex',
      alignItems:'center', justifyContent:'center', zIndex:100,
    }} onClick={onClose}>
      <div className="card" style={{ width:580, maxHeight:'80vh', overflow:'auto', position:'relative' }}
        onClick={e => e.stopPropagation()}>
        <div style={{ display:'flex', justifyContent:'space-between', marginBottom:18 }}>
          <div style={{ fontWeight:700, fontSize:16 }}>Row Detail</div>
          <button className="btn-secondary" onClick={onClose} style={{ padding:'4px 10px' }}>✕</button>
        </div>

        <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:'8px 20px', fontSize:13, marginBottom:16 }}>
          {[
            ['Scope',    `Scope ${row.scope}`],
            ['Category', row.category_label || row.category],
            ['Subcategory', row.subcategory],
            ['Activity', `${Number(row.activity_value).toLocaleString()} ${row.activity_unit}`],
            ['CO₂e',     row.co2e_kg ? `${Number(row.co2e_kg).toFixed(2)} kg` : '—'],
            ['EF',       row.emission_factor ? `${row.emission_factor} ${row.emission_factor_unit}` : '—'],
            ['EF Source',row.emission_factor_source],
            ['Period',   `${row.period_start} → ${row.period_end}`],
            ['Location', row.location],
            ['Source Ref',row.source_ref],
            ['Batch',    row.batch?.slice(0,8)+'…'],
            ['Status',   <span key="s" className={`badge badge-${row.status}`}>{row.status}</span>],
          ].map(([k,v]) => (
            <div key={k}>
              <span style={{ color:'var(--muted)', fontSize:11 }}>{k}</span>
              <div style={{ marginTop:2, wordBreak:'break-all' }}>{v || '—'}</div>
            </div>
          ))}
        </div>

        {row.flag_reason && (
          <div style={{ background:'rgba(248,113,113,.1)', border:'1px solid rgba(248,113,113,.3)',
            borderRadius:6, padding:'8px 12px', fontSize:12, color:'var(--danger)', marginBottom:12 }}>
            ⚠ {row.flag_reason}
          </div>
        )}

        {row.raw_data && Object.keys(row.raw_data).length > 0 && (
          <details style={{ marginBottom:14 }}>
            <summary style={{ cursor:'pointer', color:'var(--muted)', fontSize:12, marginBottom:6 }}>Raw source data</summary>
            <pre style={{ background:'var(--surface2)', padding:10, borderRadius:6, fontSize:11,
              overflow:'auto', maxHeight:150, color:'var(--muted)' }}>
              {JSON.stringify(row.raw_data, null, 2)}
            </pre>
          </details>
        )}

        {row.status !== 'approved' && (
          <>
            <textarea value={note} onChange={e=>setNote(e.target.value)}
              placeholder="Review note (optional)…" rows={2} style={{ marginBottom:10 }} />
            <div style={{ display:'flex', gap:8 }}>
              <button className="btn-primary"  onClick={() => act('approve')} disabled={loading}>✓ Approve</button>
              <button className="btn-warn"     onClick={() => act('flag', { reason: reason || 'Manually flagged' })} disabled={loading}>⚑ Flag</button>
              <button className="btn-danger"   onClick={() => act('reject')} disabled={loading}>✕ Reject</button>
            </div>
          </>
        )}
        {row.reviewed_by_name && (
          <div style={{ marginTop:12, fontSize:11, color:'var(--muted)' }}>
            Reviewed by {row.reviewed_by_name} · {row.review_note}
          </div>
        )}
      </div>
    </div>
  );
}

export default function Review() {
  const [rows, setRows]         = useState([]);
  const [count, setCount]       = useState(0);
  const [loading, setLoading]   = useState(false);
  const [selected, setSelected] = useState(new Set());
  const [modal, setModal]       = useState(null);
  const [filters, setFilters]   = useState({ scope:'', status:'pending', category:'', search:'' });
  const [page, setPage]         = useState(1);

  const load = useCallback(async () => {
    setLoading(true);
    const params = { page };
    if (filters.scope)    params.scope    = filters.scope;
    if (filters.status)   params.status   = filters.status;
    if (filters.category) params.category = filters.category;
    if (filters.search)   params.search   = filters.search;
    try {
      const { data } = await api.get('/api/rows/', { params });
      setRows(data.results || data);
      setCount(data.count || (data.results||data).length);
    } finally { setLoading(false); }
  }, [filters, page]);

  useEffect(() => { load(); }, [load]);

  const updateRow = updated => {
    setRows(rs => rs.map(r => r.id === updated.id ? updated : r));
    setModal(updated);
  };

  const bulkAct = async action => {
    if (!selected.size) return;
    const ids = [...selected];
    await api.post(`/api/rows/bulk_${action}/`, { ids });
    setSelected(new Set());
    load();
  };

  const toggleSel = id => {
    setSelected(prev => {
      const n = new Set(prev);
      n.has(id) ? n.delete(id) : n.add(id);
      return n;
    });
  };
  const toggleAll = () => {
    setSelected(prev => prev.size === rows.length ? new Set() : new Set(rows.map(r=>r.id)));
  };

  const filt = (k, v) => { setFilters(p => ({...p, [k]:v})); setPage(1); };

  return (
    <div style={{ padding:28 }}>
      <div style={{ display:'flex', justifyContent:'space-between', alignItems:'center', marginBottom:20 }}>
        <h1 style={{ fontSize:22, fontWeight:700 }}>Review Rows <span style={{ color:'var(--muted)', fontSize:14, fontWeight:400 }}>({count} total)</span></h1>
        {selected.size > 0 && (
          <div style={{ display:'flex', gap:8 }}>
            <span style={{ color:'var(--muted)', fontSize:13, alignSelf:'center' }}>{selected.size} selected</span>
            <button className="btn-primary" onClick={() => bulkAct('approve')}>Bulk Approve</button>
            <button className="btn-danger"  onClick={() => bulkAct('reject')}>Bulk Reject</button>
          </div>
        )}
      </div>

      {/* Filters */}
      <div style={{ display:'flex', gap:10, marginBottom:16, flexWrap:'wrap' }}>
        <input placeholder="Search source ref / location…" value={filters.search}
          onChange={e => filt('search', e.target.value)} style={{ width:220 }} />
        <select value={filters.status} onChange={e => filt('status', e.target.value)} style={{ width:150 }}>
          <option value="">All statuses</option>
          {STATUSES.slice(1).map(s => <option key={s} value={s}>{s}</option>)}
        </select>
        <select value={filters.scope} onChange={e => filt('scope', e.target.value)} style={{ width:120 }}>
          {SCOPES.map(s => <option key={s} value={s}>{s ? `Scope ${s}` : 'All scopes'}</option>)}
        </select>
        <select value={filters.category} onChange={e => filt('category', e.target.value)} style={{ width:200 }}>
          {CATS.map(c => <option key={c} value={c}>{c || 'All categories'}</option>)}
        </select>
        <button className="btn-secondary" onClick={() => { setFilters({scope:'',status:'',category:'',search:''}); setPage(1); }}>
          Clear
        </button>
      </div>

      <div style={{ overflowX:'auto', borderRadius:10, border:'1px solid var(--border)' }}>
        <table>
          <thead>
            <tr>
              <th><input type="checkbox" onChange={toggleAll} checked={selected.size===rows.length && rows.length>0} style={{ width:'auto' }} /></th>
              <th>Scope</th><th>Category</th><th>Subcategory</th>
              <th>Activity</th><th>CO₂e (kg)</th>
              <th>Period</th><th>Location</th><th>Source Ref</th><th>Status</th><th></th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={11} style={{ textAlign:'center', padding:30, color:'var(--muted)' }}>Loading…</td></tr>
            ) : rows.length === 0 ? (
              <tr><td colSpan={11} style={{ textAlign:'center', padding:30, color:'var(--muted)' }}>No rows match filters</td></tr>
            ) : rows.map(row => (
              <tr key={row.id} style={{ cursor:'pointer' }}>
                <td onClick={e=>e.stopPropagation()}>
                  <input type="checkbox" checked={selected.has(row.id)} onChange={() => toggleSel(row.id)} style={{ width:'auto' }} />
                </td>
                <td onClick={() => setModal(row)}>
                  <span className={`tag-scope${row.scope}`} style={{ fontWeight:700 }}>S{row.scope}</span>
                </td>
                <td onClick={() => setModal(row)} style={{ fontSize:12 }}>{row.category?.replace(/_/g,' ')}</td>
                <td onClick={() => setModal(row)} style={{ color:'var(--muted)', fontSize:12 }}>{row.subcategory}</td>
                <td onClick={() => setModal(row)} style={{ fontVariantNumeric:'tabular-nums' }}>
                  {Number(row.activity_value).toLocaleString(undefined,{maximumFractionDigits:2})} <span style={{ color:'var(--muted)', fontSize:11 }}>{row.activity_unit}</span>
                </td>
                <td onClick={() => setModal(row)} style={{ fontVariantNumeric:'tabular-nums' }}>
                  {row.co2e_kg ? Number(row.co2e_kg).toLocaleString(undefined,{maximumFractionDigits:2}) : <span style={{ color:'var(--muted)' }}>—</span>}
                </td>
                <td onClick={() => setModal(row)} style={{ fontSize:11, color:'var(--muted)', whiteSpace:'nowrap' }}>{row.period_start}</td>
                <td onClick={() => setModal(row)} style={{ fontSize:11, maxWidth:140, overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>{row.location}</td>
                <td onClick={() => setModal(row)} style={{ fontSize:11, color:'var(--muted)', fontFamily:'monospace' }}>{row.source_ref?.slice(0,16)}</td>
                <td onClick={() => setModal(row)}><span className={`badge badge-${row.status}`}>{row.status}</span></td>
                <td>
                  <button className="btn-secondary" style={{ fontSize:11, padding:'3px 8px' }} onClick={() => setModal(row)}>View</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {count > 100 && (
        <div style={{ display:'flex', gap:8, marginTop:16, alignItems:'center' }}>
          <button className="btn-secondary" onClick={() => setPage(p=>Math.max(1,p-1))} disabled={page===1}>← Prev</button>
          <span style={{ color:'var(--muted)', fontSize:13 }}>Page {page} of {Math.ceil(count/100)}</span>
          <button className="btn-secondary" onClick={() => setPage(p=>p+1)} disabled={page>=Math.ceil(count/100)}>Next →</button>
        </div>
      )}

      {modal && <RowModal row={modal} onClose={() => setModal(null)} onUpdate={updateRow} />}
    </div>
  );
}
