import React, { useState, useEffect, useRef } from "react";
import { AnimatePresence, motion, MotionConfig } from "motion/react";
import { api } from "./api";
import { Icon, Avatar, Loading, ErrorMessage, ease } from "./components";
import {
  Auth,
  ProfileForm,
  Discover,
  Explore,
  LibraryPage,
  ModelLab,
  AssistantPage,
} from "./pages";
const navigation = [
  ["recommend", "For you", "compass"],
  ["search", "Explore", "search"],
  ["library", "Library", "bookmark"],
  ["evaluation", "Model lab", "chart"],
  ["assistant", "Research assistant", "message"],
];
const headings = {
  recommend: "Discover your next paper",
  search: "Explore the catalog",
  library: "Your research library",
  evaluation: "Model evaluation",
  assistant: "Research assistant",
  settings: "Profile settings",
};
function effectiveTheme(t) {
  return t === "dark" ||
    (t === "system" && matchMedia("(prefers-color-scheme: dark)").matches)
    ? "dark"
    : "light";
}
function Header({ user, tab, onNavigate, theme, onTheme, onLogout }) {
  const [menu, setMenu] = useState(false),
    account = useRef(null);
  useEffect(() => {
    const close = (e) => {
      if (!account.current?.contains(e.target)) setMenu(false);
    };
    const key = (e) => {
      if (e.key === "Escape") setMenu(false);
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", key);
    };
  }, []);
  return (
    <header>
      <div className="header-inner">
        <div className="wordmark">
          Research<span>Hub</span>
        </div>
        {user?.onboarded && (
          <nav className="top-nav" aria-label="Main navigation">
            {navigation.map(([id, label, icon]) => (
              <button
                key={id}
                id={id}
                onClick={() => onNavigate(id)}
                className={tab === id ? "on" : ""}
                aria-current={tab === id ? "page" : undefined}
              >
                <Icon name={icon} />
                {label}
                {tab === id && (
                  <motion.span
                    className="nav-line"
                    layoutId="nav-line"
                    transition={{ duration: 0.32, ease }}
                  />
                )}
              </button>
            ))}
          </nav>
        )}
        <div className="header-actions">
          <button
            id="theme-toggle"
            className="icon-button"
            aria-label={
              effectiveTheme(theme) === "dark"
                ? "Switch to light mode"
                : "Switch to dark mode"
            }
            onClick={() =>
              onTheme(effectiveTheme(theme) === "dark" ? "light" : "dark")
            }
          >
            <Icon name={effectiveTheme(theme) === "dark" ? "sun" : "moon"} />
          </button>
          {user?.onboarded && (
            <div className="account" ref={account}>
              <button
                id="profile-button"
                aria-expanded={menu}
                onClick={() => setMenu(!menu)}
              >
                <Avatar avatar={user.avatar} photo={user.photo} />
                <span className="username">{user.display_name}</span>
                <Icon name="chevron" size={14} />
              </button>
              <AnimatePresence>
                {menu && (
                  <motion.div
                    className="profile-menu"
                    initial={{ opacity: 0, y: -6, scale: 0.98 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: -5, scale: 0.98 }}
                    transition={{ duration: 0.18 }}
                  >
                    <button
                      id="settings"
                      onClick={() => {
                        setMenu(false);
                        onNavigate("settings");
                      }}
                    >
                      <Icon name="settings" />
                      Profile settings
                    </button>
                    <button
                      id="logout"
                      onClick={() => {
                        setMenu(false);
                        onLogout();
                      }}
                    >
                      <Icon name="logout" />
                      Sign out
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
export default function App() {
  const [user, setUser] = useState(null),
    [boot, setBoot] = useState(true),
    [loading, setLoading] = useState(""),
    [theme, setTheme] = useState(
      () => localStorage.getItem("rh-theme") || "system",
    ),
    [tab, setTab] = useState(() => window.history.state?.researchAssistant ? "assistant" : "recommend"),
    [seed, setSeed] = useState(""),
    [revision, setRevision] = useState(0),
    [error, setError] = useState(""),
    [dark, setDark] = useState(() => effectiveTheme(theme));
  useEffect(() => {
    window.history.replaceState({...window.history.state, researchAssistant:tab === "assistant"},"");
  },[tab]);
  const mounted = useRef(true);
  useEffect(() => {
    const m = matchMedia("(prefers-color-scheme: dark)"),
      apply = () => {
        const t = effectiveTheme(theme);
        document.documentElement.dataset.theme = t;
        localStorage.setItem("rh-theme", theme);
        setDark(t);
      };
    apply();
    m.addEventListener("change", apply);
    return () => m.removeEventListener("change", apply);
  }, [theme]);
  useEffect(() => {
    mounted.current = true;
    api("profile")
      .then((u) => {
        if (mounted.current) {
          setUser(u);
          setTheme(u.theme || "system");
        }
      })
      .catch((e) => {
        if (e.status !== 401 && mounted.current) setError(e.message);
      })
      .finally(() => {
        if (mounted.current) setBoot(false);
      });
    return () => {
      mounted.current = false;
    };
  }, []);
  async function refresh() {
    const next = await api("profile");
    setUser(next);
    setRevision((r) => r + 1);
    return next;
  }
  async function withLoading(label, work) {
    setLoading(label);
    const start = performance.now();
    try {
      await work();
    } finally {
      if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
        const remaining = 420 - (performance.now() - start);
        if (remaining > 0)
          await new Promise((resolve) => setTimeout(resolve, remaining));
      }
      setLoading("");
    }
  }
  async function authenticate(mode, body) {
    await withLoading(
      mode === "register"
        ? "Creating your account…"
        : "Preparing your workspace…",
      async () => {
        await api("auth/" + mode, { method: "POST", data: body });
        const next = await refresh();
        if (next.theme !== "system") setTheme(next.theme);
        setTab("recommend");
      },
    );
  }
  async function logout() {
    try {
      await api("logout", { method: "POST" });
      setUser(null);
      setTab("recommend");
      setError("");
      setSeed("");
    } catch (e) {
      setError(e.message);
    }
  }
  async function changeTheme(t) {
    setTheme(t);
    if (user?.onboarded) {
      try {
        await api("profile", {
          method: "PUT",
          data: {
            display_name: user.display_name,
            bio: user.bio,
            avatar: user.avatar,
            theme: t,
          },
        });
        setUser((u) => ({ ...u, theme: t }));
      } catch (e) {
        setError(e.message);
      }
    }
  }
  async function saveProfile(body, onboarding = false) {
    const work = async () => {
      await api(onboarding ? "onboarding" : "profile", {
        method: "PUT",
        data: body,
      });
      setTheme(body.theme);
      await refresh();
    };
    if (onboarding)
      await withLoading("Personalizing your recommendations…", work);
    else await work();
  }
  async function savePaper(id, saved) {
    await api("papers/" + id + "?saved=" + saved, { method: "PUT" });
    await refresh();
  }
  function navigate(next, query = "") {
    setSeed(query);
    setTab(next);
    window.scrollTo({
      top: 0,
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }
  const props = { user, revision, onRefresh: refresh, onSave: savePaper };
  return (
    <MotionConfig reducedMotion="user">
      <div className="app" data-mode={dark}>
        <Header
          user={user}
          tab={tab}
          onNavigate={navigate}
          theme={theme}
          onTheme={changeTheme}
          onLogout={logout}
        />
        {error && (
          <div className="global-error">
            <ErrorMessage error={error} />
            <button onClick={() => setError("")}>Dismiss</button>
          </div>
        )}
        <AnimatePresence mode="wait" initial={false}>
          {!boot && !user ? (
            <motion.div key="auth" exit={{ opacity: 0 }}>
              <Auth onAuth={authenticate} />
            </motion.div>
          ) : user && !user.onboarded ? (
            <motion.div
              key="onboard"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
            >
              <ProfileForm
                key={user.name}
                user={user}
                theme={theme}
                onboarding
                onSave={(body) => saveProfile(body, true)}
                onLogout={logout}
              />
            </motion.div>
          ) : user?.onboarded ? (
            <motion.main
              className="workspace"
              key="workspace"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
            >
              <div className="workspace-inner">
                <AnimatePresence mode="wait" initial={false}>
                  <motion.div
                    key={tab + (tab === "search" ? seed : "")}
                    initial={{ opacity: 0, y: 9 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -5 }}
                    transition={{ duration: 0.24, ease }}
                  >
                    <h1>{headings[tab]}</h1>
                    {tab === "recommend" && <Discover {...props} />}
                    {tab === "search" && <Explore {...props} seed={seed} />}
                    {tab === "library" && <LibraryPage {...props} />}
                    {tab === "settings" && (
                      <><ProfileForm
                        user={user}
                        theme={theme}
                        onSave={(body) => saveProfile(body)}
                      /><DangerZone onDeleted={()=>{setUser(null);setTab("recommend");setSeed("");}} /></>
                    )}
                    {tab === "evaluation" && <ModelLab {...props} />}
                    {tab === "assistant" && (
                      <AssistantPage user={user}
                        onExplore={(title) => navigate("search", title)}
                      />
                    )}
                  </motion.div>
                </AnimatePresence>
              </div>
            </motion.main>
          ) : null}
        </AnimatePresence>
        <AnimatePresence>
          {(boot || loading) && (
            <Loading label={loading || "Opening ResearchHub…"} />
          )}
        </AnimatePresence>
      </div>
    </MotionConfig>
  );
}


function DangerZone({onDeleted}) {
  const [open,setOpen]=useState(false), [password,setPassword]=useState(""),
    [error,setError]=useState(""), [busy,setBusy]=useState(false);
  async function remove(e) {
    e.preventDefault();
    if(!window.confirm("Permanently delete your account and all personal data? This cannot be undone.")) return;
    setBusy(true);setError("");
    try {await api("auth/account",{method:"DELETE",data:{password,confirm:true}});onDeleted();}
    catch(e){setError(e.message);setBusy(false);}
  }
  return <section className="panel danger-zone"><h2>Danger Zone</h2>
    <p>Deleting your account permanently removes your profile, library and conversations and signs you out everywhere.</p>
    {open ? <form onSubmit={remove}><label>Current password <input type="password" autoComplete="current-password" required value={password} onChange={e=>setPassword(e.target.value)}/></label>
    <button disabled={busy}>Confirm account deletion</button><button type="button" disabled={busy} onClick={()=>{setOpen(false);setPassword("");setError("");}}>Cancel</button><ErrorMessage error={error}/></form>
    : <button onClick={()=>setOpen(true)}>Delete My Account</button>}</section>;
}
