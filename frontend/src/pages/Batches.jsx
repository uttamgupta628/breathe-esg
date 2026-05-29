import { useEffect, useState } from 'react';
import api from '../api';

export default function Batches() {
  const [batches, setBatches] = useState([]);
  const [errors, setErrors]   = useState(null);
  const [errBatch, setErrBatch] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/api/batches/').then(r => setBatches(r.data.results || r.data)).finally(()=>setLoading(false));
  }, []);

  const viewErrors = async b => {
    const { data } = await api.get(`/api/batches/${b.id}/errors/`);
    setErrors(data); setErrBatch(b);
  };

  if (loading) return <div style={{ padding:40, color:'var(--muted)' }}>Loading…</div>;

  return (
    <div style={{ padding:28 }}>
      <h1 style={{ fontSize:22, fontWeight:700, marginBottom:20 }}>Ingestion Batches</h1>

      <div style={{ overflowX:'auto', borderRadius:10, border:'1px solid var(--border)' }}>
        <table>
          <thead><tr>
            <th>Source</th><th>Filename</th><th>Rows</th><th>Errors</th>
            <th>Pending</th><th>Approved</th><th>Flagged</th>
            <th>Uploaded By</th><th>Uploaded At</th><th>Status</th><th></th>
          </tr></thead>
          <tbody>
            {batches.length === 0 ? (
              <tr><td colSpan={11} style={{ textAlign:'center', padding:30, color:'var(--muted)' }}>No batches yet</td></tr>
            ) : batches.map(b => (
              <tr key={b.id}>
                <td><code style={{ fontSize:11, color:'var(--accent2)' }}>{b.source_type}</code></td>
                <td style={{ fontSize:12, maxWidth:200, overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap' }}>{b.original_filename}</td>
                <td>{b.row_count}</td>
                <td style={{ color: b.error_count>0?'var(--danger)':'var(--muted)' }}>{b.error_count}</td>
                <td style={{ color:'var(--warn)'    }}>{b.status_counts?.pending  || 0}</td>
                <td style={{ color:'var(--accent)'  }}>{b.status_counts?.approved || 0}</td>
                <td style={{ color:'var(--danger)'  }}>{b.status_counts?.flagged  || 0}</td>
                <td style={{ fontSize:12, color:'var(--muted)' }}>{b.uploaded_by_name}</td>
                <td style={{ fontSize:11, color:'var(--muted)', whiteSpace:'nowrap' }}>{new Date(b.uploaded_at).toLocaleString()}</td>
                <td><span className={`badge badge-${b.status}`}>{b.status}</span></td>
                <td>
                  {b.error_count > 0 && (
                    <button className="btn-secondary" style={{ fontSize:11, padding:'3px 8px' }} onClick={() => viewErrors(b)}>
                      Errors
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {errors && (
        <div style={{ position:'fixed', inset:0, background:'rgba(0,0,0,.7)', display:'flex', alignItems:'center', justifyContent:'center', zIndex:100 }}
          onClick={()=>{setErrors(null);setErrBatch(null);}}>
          <div className="card" style={{ width:680, maxHeight:'70vh', overflow:'auto' }} onClick={e=>e.stopPropagation()}>
            <div style={{ display:'flex', justifyContent:'space-between', marginBottom:14 }}>
              <div style={{ fontWeight:700 }}>Parse Errors — {errBatch?.original_filename}</div>
              <button className="btn-secondary" style={{ padding:'4px 10px' }} onClick={()=>{setErrors(null);setErrBatch(null);}}>✕</button>
            </div>
            {errors.length === 0 ? <div style={{ color:'var(--muted)' }}>No errors</div> : (
              <table>
                <thead><tr><th>Row #</th><th>Error</th><th>Raw Data</th></tr></thead>
                <tbody>
                  {errors.map(e => (
                    <tr key={e.id}>
                      <td style={{ color:'var(--muted)' }}>{e.row_number}</td>
                      <td style={{ color:'var(--danger)', fontSize:12 }}>{e.error_message}</td>
                      <td><code style={{ fontSize:10, color:'var(--muted)' }}>{e.raw_data?.slice(0,80)}…</code></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
