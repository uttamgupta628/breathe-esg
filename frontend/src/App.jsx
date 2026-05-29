import { useState, useEffect } from 'react';
import './index.css';
import Login from './components/Login';
import Sidebar from './components/Sidebar';
import Dashboard from './pages/Dashboard';
import Upload from './pages/Upload';
import Review from './pages/Review';
import Batches from './pages/Batches';

const PAGES = { dashboard: Dashboard, upload: Upload, review: Review, batches: Batches };

export default function App() {
  const [user, setUser]   = useState(null);
  const [page, setPage]   = useState('dashboard');
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const token = localStorage.getItem('access');
    if (token) {
      import('./api').then(({ default: api }) => {
        api.get('/api/me/').then(r => setUser(r.data)).catch(() => localStorage.clear());
      });
    }
  }, []);

  const logout = () => { localStorage.clear(); setUser(null); };

  if (!user) return <Login onLogin={setUser} />;

  const Page = PAGES[page];

  return (
    <div style={{ display:'flex', minHeight:'100vh' }}>
      <Sidebar active={page} onNav={setPage} user={user} onLogout={logout} />
      <main style={{ flex:1, overflowY:'auto' }}>
        <Page key={page + refresh} onDone={() => setRefresh(r => r+1)} />
      </main>
    </div>
  );
}
