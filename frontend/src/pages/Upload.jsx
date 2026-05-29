import { useState } from 'react';
import api from '../api';

const SOURCES = [
  { value: 'sap_flat_file', label: 'SAP Flat File Export', desc: 'SE16N / ABAP query CSV export of material documents (MSEG). Accepts German or English column headers, comma or tab delimited.' },
  { value: 'utility_csv',   label: 'Utility Portal CSV',   desc: 'CSV export from utility portals (BESCOM, Tata Power, National Grid ESO etc.). Needs meter_id, billing period dates, consumption in kWh or MWh.' },
  { value: 'travel_csv',    label: 'Corporate Travel CSV', desc: 'Concur / Navan trip report export. Handles flights, hotel stays, ground transport. Distance inferred from airport codes when absent.' },
];

export default function Upload({ onDone }) {
  const [source, setSource] = useState('sap_flat_file');
  const [file, setFile]     = useState(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr]       = useState('');

  const submit = async () => {
    if (!file) { setErr('Select a file first'); return; }
    setErr(''); setLoading(true); setResult(null);
    const fd = new FormData();
    fd.append('source_type', source);
    fd.append('file', file);
    try {
      const { data } = await api.post('/api/upload/', fd);
      setResult(data);
      if (onDone) onDone();
    } catch (e) {
      setErr(e.response?.data?.error || 'Upload failed');
    } finally { setLoading(false); }
  };

  const chosen = SOURCES.find(s => s.value === source);

  return (
    <div style={{ padding: 28, maxWidth: 680 }}>
      <h1 style={{ fontSize: 22, fontWeight: 700, marginBottom: 24 }}>Upload Data</h1>

      <div className="card" style={{ marginBottom: 20 }}>
        <div style={{ fontWeight: 600, marginBottom: 14 }}>Source type</div>
        <div style={{ display:'flex', flexDirection:'column', gap: 10 }}>
          {SOURCES.map(s => (
            <label key={s.value} style={{
              display:'flex', gap:12, padding:'12px 14px', borderRadius:'var(--radius)',
              border: `1px solid ${source === s.value ? 'var(--accent)' : 'var(--border)'}`,
              background: source === s.value ? 'rgba(74,222,128,.06)' : 'transparent',
              cursor:'pointer',
            }}>
              <input type="radio" name="source" value={s.value} checked={source===s.value}
                onChange={() => setSource(s.value)} style={{ width:'auto', marginTop:3 }} />
              <div>
                <div style={{ fontWeight:600, fontSize:13 }}>{s.label}</div>
                <div style={{ color:'var(--muted)', fontSize:12, marginTop:2 }}>{s.desc}</div>
              </div>
            </label>
          ))}
        </div>
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <div style={{ fontWeight: 600, marginBottom: 10 }}>File</div>
        <input type="file" accept=".csv,.tsv,.txt"
          onChange={e => { setFile(e.target.files[0]); setResult(null); }} />
        {file && <div style={{ color:'var(--muted)', fontSize:12, marginTop:8 }}>{file.name} ({(file.size/1024).toFixed(1)} KB)</div>}
      </div>

      {err && <div style={{ color:'var(--danger)', marginBottom:12, fontSize:13 }}>{err}</div>}

      <button className="btn-primary" onClick={submit} disabled={loading || !file} style={{ padding:'10px 24px' }}>
        {loading ? 'Uploading…' : 'Upload & Parse'}
      </button>

      {result && (
        <div className="card" style={{ marginTop: 24, borderColor: 'var(--accent)' }}>
          <div style={{ color:'var(--accent)', fontWeight:700, marginBottom:10 }}>✓ Upload complete</div>
          <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:10 }}>
            <div><span style={{ color:'var(--muted)' }}>Rows ingested: </span><strong>{result.rows_ingested}</strong></div>
            <div><span style={{ color:'var(--muted)' }}>Parse errors: </span>
              <strong style={{ color: result.errors > 0 ? 'var(--danger)' : 'var(--muted)' }}>{result.errors}</strong>
            </div>
            <div><span style={{ color:'var(--muted)' }}>Batch ID: </span>
              <code style={{ fontSize:11 }}>{result.batch_id}</code>
            </div>
            <div><span style={{ color:'var(--muted)' }}>Status: </span>
              <span className="badge badge-pending">pending review</span>
            </div>
          </div>
        </div>
      )}

      {/* Sample data hints */}
      <div className="card" style={{ marginTop: 28, borderColor:'var(--border)' }}>
        <div style={{ fontWeight:600, marginBottom:12 }}>Sample column headers for <code style={{ color:'var(--accent2)' }}>{chosen.label}</code></div>
        {source === 'sap_flat_file' && (
          <div style={{ fontSize:12, color:'var(--muted)' }}>
            <div style={{ fontFamily:'monospace', background:'var(--surface2)', padding:10, borderRadius:6, lineHeight:1.8 }}>
              MBLNR (Document Number), BUDAT (Posting Date), MATNR (Material), MAKTX (Description),<br />
              MENGE (Quantity), MEINS (Unit), WERKS (Plant), BWART (Movement Type)<br />
              <em style={{ color:'#6b7280' }}>Accepts German or English headers, comma or tab delimited, German number formats (1.234,56)</em>
            </div>
          </div>
        )}
        {source === 'utility_csv' && (
          <div style={{ fontSize:12, color:'var(--muted)' }}>
            <div style={{ fontFamily:'monospace', background:'var(--surface2)', padding:10, borderRadius:6, lineHeight:1.8 }}>
              meter_id, site_name, billing_period_start, billing_period_end,<br />
              consumption_kwh, unit, tariff_code<br />
              <em style={{ color:'#6b7280' }}>Dates: YYYY-MM-DD or DD/MM/YYYY or DD.MM.YYYY | Units: kWh or MWh</em>
            </div>
          </div>
        )}
        {source === 'travel_csv' && (
          <div style={{ fontSize:12, color:'var(--muted)' }}>
            <div style={{ fontFamily:'monospace', background:'var(--surface2)', padding:10, borderRadius:6, lineHeight:1.8 }}>
              trip_id, travel_type (air/hotel/car/rail), origin, destination,<br />
              departure_date, return_date, cabin_class, distance_km, nights<br />
              <em style={{ color:'#6b7280' }}>distance_km optional — inferred from IATA airport codes when missing</em>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
