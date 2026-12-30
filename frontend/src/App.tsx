import { useCallback, useEffect, useState } from 'react';
import { api, ApiError, GymPublic, UserSummary } from './api/client';
import { AppHeader, ErrorState, LoadingState, OfflineBanner } from './components/ui';
import { RoleShell } from './components/RoleShell';
import { LoginScreen } from './pages/auth/LoginScreen';
import { OnlineJoiningScreen } from './pages/member/OnlineJoiningScreen';
import { hinglish } from './locales/hinglish';

export function App() {
  const [gym, setGym] = useState<GymPublic | null>(null);
  const [user, setUser] = useState<UserSummary | null>(null);
  const [booting, setBooting] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [offline, setOffline] = useState(!navigator.onLine);
  const [publicJoinOpen, setPublicJoinOpen] = useState(false);

  useEffect(() => {
    const onOnline = () => setOffline(false);
    const onOffline = () => setOffline(true);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, []);

  const loadGym = useCallback(async () => {
    const g = await api.getPublicGym();
    setGym(g);
    document.documentElement.style.setProperty('--accent', g.accent_color || '#C6F432');
    document.title = g.name;
    return g;
  }, []);

  const bootstrap = useCallback(async () => {
    setBooting(true);
    setError(null);
    try {
      await loadGym();
      try {
        const me = await api.me();
        setUser(me);
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          setUser(null);
        } else {
          throw err;
        }
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : hinglish.common.errorDefault);
    } finally {
      setBooting(false);
    }
  }, [loadGym]);

  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  const handleLogout = async () => {
    try {
      await api.logout();
    } finally {
      setUser(null);
    }
  };

  return (
    <div className="min-h-screen bg-bg flex justify-center">
      <div className="w-full max-w-[430px] min-h-screen bg-bg shadow-2xl border-x border-white/[0.04]">
        {booting && (
          <div className="pt-8">
            <OfflineBanner offline={offline} />
            <LoadingState />
          </div>
        )}

        {!booting && error && (
          <div className="pt-8">
            <OfflineBanner offline={offline} />
            <ErrorState message={error} onRetry={bootstrap} />
          </div>
        )}

        {!booting && !error && gym && !user && !publicJoinOpen && (
          <>
            <OfflineBanner offline={offline} />
            <LoginScreen
              gym={gym}
              onAuthenticated={setUser}
              onOpenJoin={() => setPublicJoinOpen(true)}
            />
          </>
        )}

        {!booting && !error && gym && publicJoinOpen && (
          <>
            <OfflineBanner offline={offline} />
            <AppHeader
              gymName={gym.name}
              roleLabel={hinglish.roles.member.label}
              title={hinglish.memberJoin.title}
              subtitle={hinglish.memberJoin.subtitle}
              demoMode={gym.demo_mode}
            />
            <OnlineJoiningScreen
              gym={gym}
              user={user}
              onAuthenticated={(u) => setUser(u)}
              onCompleted={() => setPublicJoinOpen(false)}
              onBackToLogin={() => setPublicJoinOpen(false)}
            />
          </>
        )}

        {!booting && !error && gym && user && !publicJoinOpen && (
          <RoleShell
            user={user}
            gym={gym}
            offline={offline}
            onGymUpdated={() => {
              loadGym().catch(() => {});
            }}
            onLogout={handleLogout}
          />
        )}
      </div>
    </div>
  );
}

export default App;
