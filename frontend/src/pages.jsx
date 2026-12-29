import React, { useState, useEffect, useRef } from "react";
import { AnimatePresence, motion } from "motion/react";
import { api, params, splitTopics } from "./api";
import {
  Icon,
  Entrance,
  AvatarEditor,
  Tags,
  PaperCard,
  Pagination,
  Thinking,
  ErrorMessage,
  ease,
} from "./components";
export function Auth({ onAuth }) {
  const [mode, setMode] = useState("login"),
    [name, setName] = useState(""),
    [password, setPassword] = useState(""),
    [confirm, setConfirm] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function submit(e) {
    e.preventDefault();
    setError("");
    if (mode === "register" && password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await onAuth(mode, { name: name.trim(), password });
      setPassword("");
      setConfirm("");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth-shell">
      <Entrance className="auth-card">
        <section className="auth-story">
          <div className="auth-copy">
            <p className="eyebrow">Academic discovery</p>
            <h1>
              Follow the ideas
              <br className="desktop-break" /> that matter.
            </h1>
            <p>
              Discover connections between papers, build your personal reading
              collection, and understand why each recommendation reaches you.
            </p>
          </div>
          <div className="catalog-stats">
            <div>
              <strong>16,980</strong>
              <span>Research papers</span>
            </div>
            <div>
              <strong>5,551</strong>
              <span>Reference researchers</span>
            </div>
          </div>
        </section>
        <section className="auth-form">
          <div
            className="auth-switch"
            role="group"
            aria-label="Authentication mode"
          >
            {[
              ["login", "Sign in"],
              ["register", "Create account"],
            ].map(([v, l]) => (
              <button
                key={v}
                disabled={busy}
                className={mode === v ? "active" : ""}
                type="button"
                onClick={() => {
                  setMode(v);
                  setError("");
                }}
              >
                {l}
                {mode === v && (
                  <motion.span
                    className="active-line"
                    layoutId="auth-line"
                    transition={{ duration: 0.35, ease }}
                  />
                )}
              </button>
            ))}
          </div>
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={mode}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18 }}
            >
              <h2>
                {mode === "login" ? "Welcome back." : "Create your account."}
              </h2>
              <p className="note">
                {mode === "login"
                  ? "Sign in to continue your research."
                  : "Start your personal research collection."}
              </p>
            </motion.div>
          </AnimatePresence>
          <form onSubmit={submit}>
            <label htmlFor="name">Username</label>
            <input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              autoComplete="username"
              pattern="[A-Za-z0-9_-]{2,32}"
              placeholder="Your username"
              required
              disabled={busy}
            />
            <label htmlFor="password">Password</label>
            <input
              id="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              type="password"
              minLength={8}
              maxLength={128}
              autoComplete={
                mode === "login" ? "current-password" : "new-password"
              }
              required
              placeholder="At least 8 characters"
              disabled={busy}
            />
            <AnimatePresence initial={false}>
              {mode === "register" && (
                <motion.div
                  initial={{ height: 0, opacity: 0 }}
                  animate={{ height: "auto", opacity: 1 }}
                  exit={{ height: 0, opacity: 0 }}
                  style={{ overflow: "hidden" }}
                >
                  <label htmlFor="confirm-password">Confirm password</label>
                  <input
                    id="confirm-password"
                    value={confirm}
                    onChange={(e) => setConfirm(e.target.value)}
                    type="password"
                    autoComplete="new-password"
                    minLength={8}
                    required
                    disabled={busy}
                  />
                </motion.div>
              )}
            </AnimatePresence>
            <ErrorMessage error={error} />
            <button
              id="auth-submit"
              className="primary wide"
              disabled={busy}
              type="submit"
            >
              {busy
                ? "Please wait…"
                : mode === "login"
                  ? "Sign in"
                  : "Create account"}
              <Icon name="arrow" />
            </button>
          </form>
          <p className="note privacy">
            Your reading history and interests stay with your account.
          </p>
        </section>
      </Entrance>
    </main>
  );
}
function OnboardModal({ children }) {
  const ref = useRef(null);
  useEffect(() => {
    const d = ref.current;
    d.showModal();
    return () => {
      if (d.open) d.close();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      id="onboarding"
      className="modal"
      aria-labelledby="onboard-title"
      onCancel={(e) => e.preventDefault()}
    >
      <Entrance>{children}</Entrance>
    </dialog>
  );
}
export function ProfileForm({
  user,
  theme,
  onSave,
  onLogout,
  onboarding = false,
}) {
  const [name, setName] = useState(user.display_name || user.name),
    [bio, setBio] = useState(user.bio || ""),
    [avatar, setAvatar] = useState(user.avatar || "book"),
    [photo, setPhoto] = useState(user.photo || ""),
    [appearance, setAppearance] = useState(theme),
    [username, setUsername] = useState(user.name),
    [topics, setTopics] = useState(splitTopics(user.interests)),
    [busy, setBusy] = useState(false),
    [photoBusy, setPhotoBusy] = useState(false),
    [error, setError] = useState(""),
    [status, setStatus] = useState("");
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setStatus("");
    try {
      await onSave({
        display_name: name.trim(),
        bio,
        avatar,
        theme: appearance,
        ...(photo !== user.photo || onboarding ? { photo } : {}),
        ...(onboarding ? { interests: topics } : { username, topics }),
      });
      setStatus("Profile saved.");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const form = (
    <form
      className={onboarding ? "onboard-form" : "panel settings-form"}
      onSubmit={submit}
    >
      <h2 id="onboard-title">
        {onboarding ? "Make ResearchHub yours" : "Your profile"}
      </h2>
      <p className="note">
        {onboarding
          ? "Set up your research profile. You can change everything later."
          : "Customize your name, photo and appearance."}
      </p>
      <label htmlFor={onboarding ? "onboard-name" : "display-name"}>
        {onboarding ? "Display username" : "Display name"}
      </label>
      <input
        id={onboarding ? "onboard-name" : "display-name"}
        value={name}
        onChange={(e) => setName(e.target.value)}
        required
        maxLength={80}
      />
      {onboarding && <p className="note">Sign-in username: {user.name}</p>}
      <label htmlFor={onboarding ? "onboard-bio" : "bio"}>
        Short bio (optional)
      </label>
      <textarea
        id={onboarding ? "onboard-bio" : "bio"}
        value={bio}
        onChange={(e) => setBio(e.target.value)}
        maxLength={400}
        rows={3}
        placeholder="Your field or research interests"
      />
      <label>Profile photo or icon</label>
      <AvatarEditor
        avatar={avatar}
        photo={photo}
        onChange={(a, p) => {
          setAvatar(a);
          setPhoto(p);
        }}
        onBusy={setPhotoBusy}
      />
      {onboarding ? (
        <>
          <label>Initial research interests</label>
          <Tags initial value={topics} onChange={setTopics} max={5} />
        </>
      ) : (
        <>
          <label htmlFor="login-name">Sign-in username</label>
          <input id="login-name" required pattern="[a-zA-Z0-9_\-]{2,32}" value={username}
            onChange={e => setUsername(e.target.value)} autoComplete="username" />
          <label>Research interests</label>
          <Tags value={topics} onChange={setTopics} />
          <label htmlFor="profile-theme">Appearance</label>
          <select
            id="profile-theme"
            value={appearance}
            onChange={(e) => setAppearance(e.target.value)}
          >
            <option value="system">System</option>
            <option value="light">Light</option>
            <option value="dark">Dark</option>
          </select>
        </>
      )}
      <ErrorMessage error={error} />
      <div className="row form-actions">
        <button className="primary" disabled={busy || photoBusy} type="submit">
          {busy
            ? "Saving…"
            : onboarding
              ? "Enter my workspace"
              : "Save profile"}
        </button>
        {onboarding && (
          <button type="button" onClick={onLogout}>
            Sign out
          </button>
        )}
      </div>
      {status && (
        <p role="status" className="note">
          {status}
        </p>
      )}
    </form>
  );
  return onboarding ? <OnboardModal>{form}</OnboardModal> : form;
}
function useRequest(path, deps, delay = 0) {
  const [data, setData] = useState(null),
    [pending, setPending] = useState(true),
    [error, setError] = useState("");
  useEffect(() => {
    if (!path) {
      setPending(false);
      return;
    }
    const ctrl = new AbortController();
    setPending(true);
    setError("");
    const timer = setTimeout(
      () =>
        api(path, { signal: ctrl.signal })
          .then((d) => {
            if (!ctrl.signal.aborted) setData(d);
          })
          .catch((e) => {
            if (!ctrl.signal.aborted) setError(e.message);
          })
          .finally(() => {
            if (!ctrl.signal.aborted) setPending(false);
          }),
      delay,
    );
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, deps);
  return { data, pending, error };
}
const models = [
  ["enhanced", "Validation-selected model"],
  ["hybrid", "Hybrid (original)"],
  ["content", "Content-based"],
  ["collaborative", "User-based collaborative"],
  ["item", "Item-based collaborative"],
];
export function Discover({ user, revision, onRefresh, onSave }) {
  const [tags, setTags] = useState(splitTopics(user.interests)),
    [mode, setMode] = useState("enhanced"),
    [explore, setExplore] = useState(false),
    [saving, setSaving] = useState(false),
    [error, setError] = useState("");
  const {
    data,
    pending,
    error: loadError,
  } = useRequest("recommend?" + params({ mode, explore }), [
    mode,
    explore,
    revision,
  ]);
  async function interests() {
    setSaving(true);
    setError("");
    try {
      await api("interests", {
        method: "PUT",
        data: { text: tags.join(", ") },
      });
      await onRefresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <>
      <div className="research-profile">
        <div className="stat">
          <span>Research profile</span>
          <strong className="state">
            {user.papers.length
              ? "Learning from bookmarks"
              : "Cold-start profile"}
          </strong>
          <div className="selected-tags">
            {user.keywords.slice(0, 6).map((k) => (
              <span className="chip" key={k}>
                {k}
              </span>
            ))}
          </div>
        </div>
        <div className="stat">
          <span>Saved papers</span>
          <strong>{user.papers.length}</strong>
          <p>Personal feedback</p>
        </div>
        <div className="stat">
          <span>Profile keywords</span>
          <strong>{user.keywords.length}</strong>
          <p>Top weighted terms</p>
        </div>
      </div>
      <section className="panel compact">
        <label className="field-label">Research interests</label>
        <Tags value={tags} onChange={setTags} />
        <div className="row">
          <button className="primary" onClick={interests} disabled={saving}>
            {saving ? "Saving…" : "Save interests"}
          </button>
        </div>
        <ErrorMessage error={error} />
        <p className="note">
          {user.themes.length
            ? "Related themes: " + user.themes.join(", ")
            : "Set interests or save papers to personalize your list."}
        </p>
      </section>
      <div className="panel row controls">
        <label htmlFor="mode">Ranking model</label>
        <select
          id="mode"
          value={mode}
          disabled={!user.papers.length}
          onChange={(e) => setMode(e.target.value)}
        >
          {models.map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </select>
        <label className="check-label">
          <input
            type="checkbox"
            checked={explore}
            onChange={(e) => setExplore(e.target.checked)}
            id="explore"
          />{" "}
          Reduce repetition (MMR)
        </label>
      </div>
      <p className="result-summary" aria-live="polite">
        {pending
          ? "Updating recommendations…"
          : user.papers.length
            ? "Based on your profile. Saved papers are excluded."
            : user.keywords.length
              ? "Starting with your interests. Save a paper to unlock all models."
              : "Popular starting papers. Save a paper to unlock all models."}
        {explore && !pending
          ? " Repeated topics are penalized using text similarity."
          : ""}
      </p>
      <ErrorMessage error={loadError} />
      <PaperList
        papers={data || []}
        user={user}
        onSave={onSave}
        pending={pending}
        ranked
      />
    </>
  );
}
export function PaperList({
  papers,
  user,
  onSave,
  pending,
  ranked = false,
  lab = false,
  empty = "No papers match those filters.",
}) {
  const saved = new Set(user.papers.map((p) => p.id));
  return (
    <motion.section
      id="list"
      className={"paper-list" + (pending ? " updating" : "")}
      aria-busy={!!pending}
      layout
    >
      <AnimatePresence initial={false}>
        {papers.map((p, i) => (
          <PaperCard
            key={p.id}
            paper={p}
            rank={ranked ? i + 1 : undefined}
            saved={saved.has(p.id)}
            onSave={onSave}
            lab={lab}
          />
        ))}
      </AnimatePresence>
      {!pending && !papers.length && <p className="empty">{empty}</p>}
    </motion.section>
  );
}
export function Explore({ user, revision, onSave, seed }) {
  const [fields, setFields] = useState({
      q: "",
      title: seed || "",
      tag: "",
      personal: true,
    }),
    [applied, setApplied] = useState(fields),
    [page, setPage] = useState(1);
  const { data, pending, error } = useRequest(
    "search?" + params({ ...applied, offset: (page - 1) * 12 }),
    [applied, page, revision],
  );
  function set(k, v) {
    setFields((s) => ({ ...s, [k]: v }));
  }
  function run(e) {
    e?.preventDefault();
    setPage(1);
    setApplied({ ...fields });
  }
  function jump(p) {
    setPage(p);
    window.scrollTo({
      top: 0,
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }
  return (
    <>
      <form className="panel row filters" onSubmit={run}>
        <input
          id="q"
          value={fields.q}
          onChange={(e) => set("q", e.target.value)}
          maxLength={180}
          placeholder="Keywords"
          aria-label="Keywords"
        />
        <input
          id="title"
          value={fields.title}
          onChange={(e) => set("title", e.target.value)}
          maxLength={120}
          placeholder="Title contains"
          aria-label="Title"
        />
        <input
          id="tag"
          value={fields.tag}
          onChange={(e) => set("tag", e.target.value)}
          maxLength={80}
          placeholder="Tag contains"
          aria-label="Tag"
        />
        <label className="check-label">
          <input
            id="personal"
            type="checkbox"
            checked={fields.personal}
            onChange={(e) => {
              const next = { ...fields, personal: e.target.checked };
              setFields(next);
              setApplied(next);
              setPage(1);
            }}
          />{" "}
          Personalize
        </label>
        <button id="go" className="primary">
          <Icon name="search" />
          Search
        </button>
      </form>
      <p className="result-summary" id="summary" aria-live="polite">
        {pending
          ? "Searching catalog…"
          : (data?.total.toLocaleString() || "0") + " matches · Page " + page}
      </p>
      <ErrorMessage error={error} />
      <PaperList
        papers={data?.papers || []}
        user={user}
        pending={pending}
        onSave={onSave}
      />
      <Pagination total={data?.total || 0} page={page} onChange={jump} />
    </>
  );
}
export function LibraryPage({ user, onSave }) {
  return (
    <>
      <p className="result-summary">
        {user.papers.length} saved{" "}
        {user.papers.length === 1 ? "paper" : "papers"}
      </p>
      <PaperList
        papers={user.papers}
        user={user}
        onSave={onSave}
        empty="Your collection is empty. Explore the catalog and save papers to start."
      />
    </>
  );
}
const modelNames = {
  content: "Content-based",
  collaborative: "User-based CF",
  hybrid: "Original hybrid",
  diverse: "Original hybrid + MMR",
  item: "Item-based CF",
  dual_cf: "Dual CF",
  balanced: "Balanced fusion",
  user_heavy: "User-heavy fusion",
  item_heavy: "Item-heavy fusion",
  text_item: "Text + item CF",
  hybrid_mmr: "Original hybrid + MMR",
  selected_mmr: "Selected model + MMR",
};
const metrics = [
  ["ndcg", "NDCG@10"],
  ["precision", "Precision@10"],
  ["recall", "Recall@10"],
  ["coverage", "Catalog coverage"],
  ["ild", "Intra-list diversity"],
  ["novelty", "Novelty (bits)"],
  ["ap", "MAP@10"],
  ["rr10", "MRR@10"],
];
export function ModelLab({ user, revision, onSave }) {
  const [raw, setRaw] = useState([20, 40, 40]),
    [mmr, setMmr] = useState(false),
    [lambda, setLambda] = useState(75),
    [split, setSplit] = useState("test"),
    [metric, setMetric] = useState("ndcg");
  const sum = raw.reduce((a, b) => a + b, 0),
    weights = raw.map((v) => (sum ? v / sum : 0));
  const {
    data: papers,
    pending,
    error,
  } = useRequest(
    sum
      ? "recommend?" +
          params({
            mode: "custom",
            text_weight: weights[0],
            user_weight: weights[1],
            item_weight: weights[2],
            explore: mmr,
            mmr_weight: lambda / 100,
          })
      : null,
    [...raw, mmr, lambda, revision],
    200,
  );
  const { data: evaluation, error: evalError } = useRequest("evaluation", []);
  const rows = evaluation?.[split] || [],
    max = Math.max(0, ...rows.map((r) => Number(r[metric]) || 0)) || 1;
  return (
    <>
      <section className="panel lab-panel">
        <h2>Live ranking workbench</h2>
        <p className="note">
          Adjust the importance of each signal. Weights are normalized to sum to
          1. The offline benchmark remains unchanged.
        </p>
        <div className="lab-grid">
          {["Content similarity", "User-based CF", "Item-based CF"].map(
            (name, i) => (
              <label key={name}>
                {name}
                <strong>{(weights[i] * 100).toFixed(1)}%</strong>
                <input
                  type="range"
                  aria-label={name}
                  min="0"
                  max="100"
                  value={raw[i]}
                  onChange={(e) =>
                    setRaw(raw.map((v, j) => (j === i ? +e.target.value : v)))
                  }
                />
              </label>
            ),
          )}
        </div>
        <div className="row">
          <label className="check-label">
            <input
              type="checkbox"
              checked={mmr}
              onChange={(e) => setMmr(e.target.checked)}
            />{" "}
            MMR diversification
          </label>
          <input
            type="range"
            aria-label="MMR relevance weight"
            min="0"
            max="100"
            value={lambda}
            onChange={(e) => setLambda(+e.target.value)}
          />
          <span>λ = {(lambda / 100).toFixed(2)}</span>
          <button
            onClick={() => {
              setRaw([20, 40, 40]);
              setLambda(75);
              setMmr(false);
            }}
          >
            Reset weights
          </button>
        </div>
        <p className="formula">
          Score = {weights[0].toFixed(2)} × content + {weights[1].toFixed(2)} ×
          user-CF + {weights[2].toFixed(2)} × item-CF
          {mmr ? " | MMR = λ × score − (1 − λ) × max similarity" : ""}
        </p>
        <p className="note">
          Content: cosine similarity of TF-IDF vectors. User-CF: weighted
          bookmarks from similar researchers. Item-CF: cosine of co-bookmark
          vectors, shrunk by support / (support + 3). Before fusion, each
          channel is scaled by its maximum. MMR trades relevance against
          similarity to already selected papers.
        </p>
        {!user.papers.length && (
          <p className="note">
            Save at least one paper to activate collaborative ranking. Cold
            profiles use interests or popularity.
          </p>
        )}
        <ErrorMessage
          error={!sum ? "Choose at least one positive weight." : error}
        />
        <div aria-live="polite" className="note">
          {pending
            ? "Updating live ranking…"
            : papers?.[0]?.signals?.source === "hybrid fallback"
              ? "Selected channels have no evidence; the original hybrid ranking is used."
              : "Live ranked papers"}
        </div>
        {sum > 0 && (
          <div className="lab-result">
            <PaperList
              papers={papers || []}
              user={user}
              ranked
              lab
              pending={pending}
              onSave={onSave}
            />
          </div>
        )}
      </section>
      <section className="panel">
        <h2>Offline model evaluation</h2>
        <p className="note">
          Compare models on the same held-out bookmarks. Different splits are
          not directly comparable.
        </p>
        <div className="row">
          <select
            aria-label="Experiment split"
            value={split}
            onChange={(e) => setSplit(e.target.value)}
          >
            <option value="test">Train / validation / test (v1.1)</option>
            <option value="baseline">Original split (v1.0)</option>
            <option value="validation">Validation candidates (v1.1)</option>
          </select>
          <select
            aria-label="Metric"
            value={metric}
            onChange={(e) => setMetric(e.target.value)}
          >
            {metrics.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </div>
        <ErrorMessage error={evalError} />
        {evaluation?.selection && split !== "baseline" && (
          <p className="selection">
            Validation-selected model:{" "}
            {modelNames[evaluation.selection.selected]} · weights{" "}
            {evaluation.selection.weights.join(" / ")} ·{" "}
            {evaluation.selection.users.toLocaleString()} researchers.
          </p>
        )}
        <div className="metric-chart">
          {[...rows]
            .sort((a, b) => b[metric] - a[metric])
            .map((r, i) => (
              <motion.div layout key={r.model} className="chart-row">
                <span>{modelNames[r.model] || r.model}</span>
                <div className="track">
                  <motion.div
                    className={"fill" + (i === 0 ? " best" : "")}
                    animate={{
                      width: (100 * (Number(r[metric]) || 0)) / max + "%",
                    }}
                    transition={{ duration: 0.45, ease }}
                  />
                </div>
                <strong>{Number(r[metric]).toFixed(4)}</strong>
              </motion.div>
            ))}
        </div>
        <p className="note">
          Bars normalize to the highest displayed value. Exact measured values
          appear at right.
        </p>
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                <th>Model</th>
                {metrics.map(([k, l]) => (
                  <th key={k}>{l}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.model}>
                  <td>{modelNames[r.model] || r.model}</td>
                  {metrics.map(([k]) => (
                    <td key={k}>{Number(r[k]).toFixed(4)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
function AnswerText({ message }) {
  return message.result.answer.split("\n\n").map((paragraph, index) => (
    <p key={index}>
      {paragraph.split(/(\[\d+\]|\*\*[^*]+\*\*)/g).map((part, i) => {
        const n = Number(part.slice(1, -1));
        if (/^\[\d+\]$/.test(part) && message.result.sources[n - 1])
          return <a key={i} href={"#ref-" + message.id + "-" + n}>{part}</a>;
        return part.startsWith("**") ? <strong key={i}>{part.slice(2,-2)}</strong> : part;
      })}
    </p>
  ));
}

export function AssistantPage({ onExplore, user }) {
  const [picked, setPicked] = useState([]);
  function select(s) {
    setPicked(old => old.some(x => x.paper_id === s.paper_id)
      ? old.filter(x => x.paper_id !== s.paper_id) : [...old, s].slice(0,2));
  }
  const [question, setQuestion] = useState(""),
    [intent, setIntent] = useState("answer"),
    [style, setStyle] = useState("professional"),
    [live, setLive] = useState(false),
    [history, setHistory] = useState([]),
    [pending, setPending] = useState(false);
  const [chats, setChats] = useState([]), [active,setActive] = useState(null),
    [collapsed,setCollapsed] = useState(false), [chatError,setChatError] = useState(""),
    [loadingChat,setLoadingChat] = useState(true);
  const key = "rh-chat-" + user.name;
  function showChat(id, turns) {
    setActive(id); setHistory(turns); setPicked([]); setQuestion("");
    setStyle(turns.at(-1)?.style || "professional");
    sessionStorage.setItem(key,id || "");
  }
  useEffect(() => {
    let mounted = true;
    async function restore() {
      const list = await api("conversations");
      const saved = sessionStorage.getItem(key);
      const id = list.find(c => c.id === saved)?.id || (saved === "" ? null : list[0]?.id);
      const turns = id ? await api("conversations/"+id) : [];
      if (mounted) {setChats(list); showChat(id || null,turns);}
    }
    restore().catch(e => mounted && setChatError(e.message)).finally(() => mounted && setLoadingChat(false));
    return () => {mounted=false;};
  }, [key]);
  async function manage(action,chat) {
    setLoadingChat(true); setChatError("");
    try {
      if(action === "open") showChat(chat.id,await api("conversations/"+chat.id));
      if(action === "rename") {
        const title = window.prompt("Conversation title",chat.title)?.trim();
        if(title) await api("conversations/"+chat.id,{method:"PATCH",data:{title}});
      }
      if(action === "delete" && window.confirm("Permanently delete this conversation and its messages?")) {
        await api("conversations/"+chat.id,{method:"DELETE"});
        if(chat.id === active) showChat(null,[]);
      }
      setChats(await api("conversations"));
    } catch(e){setChatError(e.message);} finally {setLoadingChat(false);}
  }
  const last = useRef(null);
  async function ask(e) {
    e.preventDefault();
    const q = question.trim();
    if (q.length < 3 || pending || loadingChat) return;
    const id = Date.now();
    const prior = history.findLast(m => m.result);
    const context = prior?.question || "";
    const refs = [...q.matchAll(/\[(\d+)\]/g)].map(m => prior?.result?.sources[+m[1]-1]?.paper_id);
    const recent = (prior?.result?.sources || []).filter(s => s.paper_id != null);
    const pair = /\b(these|both|them|those|their|two papers)\b/i.test(q) || (recent.length === 2 && /limitations?/i.test(q));
    const single = /\b(this paper|its|the first|the second)\b/i.test(q) || /^(what are the )?limitations?\??$/i.test(q);
    const paper_ids = picked.length ? picked.map(s => s.paper_id)
      : refs.length ? refs.map(id => id ?? -1)
      : pair ? recent.slice(0,2).map(s => s.paper_id)
      : single && recent.length ? [recent[/\bsecond\b/i.test(q) ? 1 : 0]?.paper_id ?? -1] : [];
    if (paper_ids.includes(-1) || paper_ids.length > 2 || new Set(paper_ids).size !== paper_ids.length) {
      setHistory(h => [...h, {id, question:q, error:"Choose one or two different local papers. For live records, open the DOI to review the source."}]);
      return;
    }
    setHistory((h) => [...h, { id, question: q }]);
    setQuestion("");
    setPending(true);
    try {
      const result = await api("assistant", {
        method: "POST",
        data: { question: q, context, style, intent, live, paper_ids, conversation_id:active },
      });
      setActive(result.conversation_id); sessionStorage.setItem(key,result.conversation_id);
      api("conversations").then(setChats).catch(e=>setChatError(e.message));
      setPicked([]);
      setHistory((h) => h.map((m) => (m.id === id ? { ...m, result } : m)));
    } catch (e) {
      setHistory((h) =>
        h.map((m) => (m.id === id ? { ...m, error: e.message } : m)),
      );
    } finally {
      setPending(false);
    }
  }
  useEffect(() => {
    if (history.length && last.current) {
      last.current.scrollIntoView({
        block: "nearest",
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "instant"
          : "smooth",
      });
    }
  }, [history.length]);
  return (
    <>
      <div className={"chat-layout"+(collapsed?" compact":"")}>
      <aside className="panel chat-history">
        <button aria-expanded={!collapsed} onClick={()=>setCollapsed(!collapsed)}>{collapsed?"Show history":"Hide history"}</button>
        {!collapsed && <><h2>Conversations</h2><button disabled={pending || loadingChat} onClick={()=>showChat(null,[])}>New Chat</button>
        {chats.map(chat=><div className="chat-entry" key={chat.id}>
          <button aria-current={chat.id===active?"page":undefined} disabled={pending || loadingChat} onClick={()=>manage("open",chat)}>{chat.title}</button>
          <small>{new Date(chat.created*1000).toLocaleDateString()}</small>
          <button disabled={pending || loadingChat} onClick={()=>manage("rename",chat)}>Rename</button>
          <button disabled={pending || loadingChat} onClick={()=>manage("delete",chat)}>Delete</button>
        </div>)}</>}
      </aside><section><ErrorMessage error={chatError}/>
      <form className="panel assistant-form" onSubmit={ask}>
        <h2>Ask the research catalog</h2>
        <p className="note">
          Answers use retrieved titles and abstracts. Live search sends your
          question to Crossref; a configured generation provider receives your
          question and passages. Interest searches stay local. Select one paper
          to focus or two to compare. Without a selection, “these papers” uses the first two local results.
        </p>
        {user.papers.length > 0 && <select aria-label="Choose from library" value="" disabled={picked.length >= 2}
          onChange={e => select({paper_id: +e.target.value, title: user.papers.find(p => p.id === +e.target.value).title})}>
          <option value="" disabled>Choose from library</option>
          {user.papers.filter(p => !picked.some(x => x.paper_id === p.id)).map(p => <option key={p.id} value={p.id}>{p.title}</option>)}
        </select>}
        {picked.map(s => <button type="button" key={s.paper_id} onClick={() => select(s)}>Remove · {s.title}</button>)}
        <p className="note">
          {picked.length > 0 && "Selection active for the next question. Live search paused."}
        </p>
        <textarea
          id="assistant-question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          maxLength={600}
          minLength={3}
          required
          placeholder="Compare methods for detecting protein interactions…"
        />
        <div className="row">
          <select
            aria-label="Task"
            value={intent}
            onChange={(e) => setIntent(e.target.value)}
          >
            <option value="answer">Answer / compare</option>
            <option value="discover">Find papers</option>
          </select>
          <select
            aria-label="Answer style"
            value={style}
            onChange={(e) => setStyle(e.target.value)}
          >
            <option value="professional">Professional</option>
            <option value="tutor">Tutor</option>
          </select>
          <label className="check-label">
            <input
              type="checkbox"
              checked={live && !picked.length} disabled={!!picked.length}
              onChange={(e) => setLive(e.target.checked)}
            />{" "}
            Include live online sources
          </label>
          <button className="primary" disabled={pending || loadingChat} type="submit">
            Ask <Icon name="arrow" />
          </button>

        </div>
      </form>
      <div className="conversation" aria-live="polite">
        {history.map((m) => (
          <div key={m.id}>
            <Entrance className="question-message">
              <span>Your question {m.asked && new Date(m.asked*1000).toLocaleString()}</span>
              <p>{m.question}</p>
            </Entrance>
            {m.error ? (
              <ErrorMessage error={m.error} />
            ) : m.result ? (
              <Entrance className="panel answer">
                <h2>
                  {m.result.generated
                    ? "Model-selected evidence"
                    : "Retrieved evidence"}
                </h2>
                <p className="note">{m.result.status}</p>
                <div className="answer-box"><AnswerText message={m} /></div>
                {m.result.sources.length > 0 && <h3>Sources</h3>}
                <ol className="source-list">
                  {m.result.sources.map((s, i) => (
                    <li key={i} id={"ref-" + m.id + "-" + s.citation} tabIndex={-1}>
                      <strong>{s.title}</strong>
                      <p className="note">{[s.origin, s.authors?.join(", "), s.year].filter(Boolean).join(" · ")}</p>
                      {s.abstract ? <details><summary>Preview abstract</summary><p>{s.abstract}</p></details> : <p>Metadata only</p>}
                      {s.paper_id != null && <button type="button" disabled={pending || (picked.length >= 2 && !picked.some(x => x.paper_id === s.paper_id))}
                        onClick={() => { select(s); document.getElementById("assistant-question").focus(); }}>
                        {picked.some(x => x.paper_id === s.paper_id) ? "Deselect" : "Select paper"}
                      </button>}{" "}
                      {s.url ? (
                        <a
                          href={s.url}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          Open DOI
                        </a>
                      ) : (
                        <button
                          type="button"
                          onClick={() => onExplore(s.title.slice(0, 120))}
                        >
                          Explore paper
                        </button>
                      )}
                    </li>
                  ))}
                </ol>
              </Entrance>
            ) : (
              <Thinking />
            )}
          </div>
        ))}
        <div ref={last} />
      </div></section></div>
    </>
  );
}
