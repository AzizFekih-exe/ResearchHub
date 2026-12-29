import React, { useEffect, useId, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import {
  BookOpen,
  FlaskConical,
  Leaf,
  Atom,
  Globe,
  Cpu,
  Compass,
  PenLine,
  Search,
  Bookmark,
  BookmarkCheck,
  BarChart3,
  MessageSquare,
  Settings,
  LogOut,
  Moon,
  Sun,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ArrowRight,
  X,
  Check,
  Upload,
  UserRound,
  LoaderCircle,
} from "lucide-react";
import { api, defaultTopics, params } from "./api";
export const icons = {
  book: BookOpen,
  flask: FlaskConical,
  leaf: Leaf,
  atom: Atom,
  globe: Globe,
  cpu: Cpu,
  compass: Compass,
  pen: PenLine,
  search: Search,
  bookmark: Bookmark,
  chart: BarChart3,
  message: MessageSquare,
  settings: Settings,
  logout: LogOut,
  moon: Moon,
  sun: Sun,
  chevron: ChevronDown,
  arrow: ArrowRight,
  x: X,
  check: Check,
  upload: Upload,
  user: UserRound,
  loader: LoaderCircle,
};
export function Icon({ name, size = 18, ...props }) {
  const C = icons[name] || BookOpen;
  return <C size={size} strokeWidth={1.7} aria-hidden="true" {...props} />;
}
export const ease = [0.22, 1, 0.36, 1];
export function Entrance({ children, className = "", as = "div", ...props }) {
  const C = motion[as];
  const reduced = useReducedMotion();
  return (
    <C
      className={className}
      initial={reduced ? false : { opacity: 0, y: 9 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.32, ease }}
      {...props}
    >
      {children}
    </C>
  );
}
export function Avatar({ avatar, photo, large = false }) {
  return (
    <span className={"avatar" + (large ? " large-avatar" : "")}>
      {photo?.startsWith("data:image/jpeg;base64,") ? (
        <img src={photo} alt="" />
      ) : (
        <Icon name={avatar} size={large ? 30 : 19} />
      )}
    </span>
  );
}
export function Loading({ label = "Preparing your workspace…" }) {
  return (
    <motion.div
      className="loading-overlay"
      role="status"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
    >
      <div className="loading-card">
        <div className="wordmark">
          Research<span>Hub</span>
        </div>
        <div className="loader" aria-hidden="true" />
        <p>{label}</p>
      </div>
    </motion.div>
  );
}
export function Thinking({ label = "Thinking" }) {
  return (
    <div className="thinking" role="status">
      <span>{label}</span>
      <span className="thinking-dots" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
    </div>
  );
}
export function ErrorMessage({ error }) {
  return error ? (
    <p className="error" role="alert">
      {error}
    </p>
  ) : null;
}
export function Tags({
  value,
  onChange,
  max = Infinity,
  disabled = false,
  initial = false,
}) {
  const [query, setQuery] = useState(""),
    [options, setOptions] = useState([]),
    [open, setOpen] = useState(false),
    [error, setError] = useState(""),
    [highlight, setHighlight] = useState(-1);
  const id = useId(),
    wrap = useRef(null);
  useEffect(() => {
    if (!query.trim()) {
      setOptions(initial ? defaultTopics : []);
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(
      () =>
        api("tags?" + params({ q: query.trim() }), {
          signal: controller.signal,
        })
          .then(setOptions)
          .catch((e) => {
            if (e.name !== "AbortError") setOptions([]);
          }),
      130,
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, initial]);
  useEffect(() => {
    const fn = (e) => {
      if (!wrap.current?.contains(e.target)) setOpen(false);
    };
    document.addEventListener("pointerdown", fn);
    return () => document.removeEventListener("pointerdown", fn);
  }, []);
  const filtered = options.filter(
    (t) => !value.some((x) => x.toLowerCase() === t.toLowerCase()),
  );
  function choose(t) {
    t = t.trim().replace(/,/g, "");
    if (!t || value.some((x) => x.toLowerCase() === t.toLowerCase())) return;
    if (value.length >= max) {
      setError("Choose up to " + max + " interests for now.");
      return;
    }
    if ([...value, t].join(", ").length > 250) {
      setError("Choose shorter interests.");
      return;
    }
    onChange([...value, t]);
    setQuery("");
    setOpen(false);
    setHighlight(-1);
    setError("");
  }
  return (
    <div ref={wrap} className="tag-picker">
      <div className="selected-tags">
        <AnimatePresence initial={false}>
          {value.map((t) => (
            <motion.span
              layout
              key={t}
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.9 }}
              className="chip selected-chip"
            >
              {t}
              <button
                type="button"
                disabled={disabled}
                aria-label={"Remove " + t}
                onClick={() => {
                  onChange(value.filter((x) => x !== t));
                  setError("");
                }}
              >
                <Icon name="x" size={13} />
              </button>
            </motion.span>
          ))}
        </AnimatePresence>
      </div>
      <div className="tag-entry">
        <input
          id={initial ? "onboard-topic" : "interests"}
          disabled={disabled || value.length >= max}
          value={query}
          maxLength={80}
          placeholder={
            value.length >= max
              ? "Initial selection complete"
              : "Start typing a topic"
          }
          autoComplete="off"
          aria-label="Add research interest"
          role="combobox"
          aria-expanded={open && filtered.length > 0}
          aria-controls={id}
          aria-activedescendant={
            highlight >= 0 ? id + "-" + highlight : undefined
          }
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
            setHighlight(-1);
          }}
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              setOpen(false);
              return;
            }
            if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              setOpen(true);
              setHighlight((i) =>
                Math.max(
                  0,
                  Math.min(
                    filtered.length - 1,
                    i + (e.key === "ArrowDown" ? 1 : -1),
                  ),
                ),
              );
              return;
            }
            if (e.key === "Enter" || e.key === ",") {
              e.preventDefault();
              choose(filtered[highlight] || query);
            }
          }}
        />
        <AnimatePresence>
          {open && query.trim() && filtered.length > 0 && (
            <motion.div
              id={id}
              role="listbox"
              className="suggestions"
              initial={{ opacity: 0, y: -5 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -5 }}
            >
              {filtered.map((t, i) => (
                <button
                  key={t}
                  type="button"
                  role="option"
                  id={id + "-" + i}
                  aria-selected={highlight === i}
                  onClick={() => choose(t)}
                >
                  {t}
                </button>
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      {initial && (
        <div className="suggested-topics">
          {defaultTopics
            .filter((t) => !value.includes(t))
            .map((t) => (
              <button
                key={t}
                disabled={value.length >= max || disabled}
                type="button"
                onClick={() => choose(t)}
              >
                {t}
                <Icon name="check" size={12} />
              </button>
            ))}
        </div>
      )}
      {Number.isFinite(max) && (
        <p className="note">
          {value.length} / {max} interests selected. Add more later.
        </p>
      )}
      <ErrorMessage error={error} />
      {!initial && query.trim() && !filtered.length && (
        <button type="button" onClick={() => choose(query)}>
          Add “{query}”
        </button>
      )}
    </div>
  );
}
async function photoData(file) {
  if (!["image/jpeg", "image/png", "image/webp"].includes(file.type))
    throw Error("Choose a JPEG, PNG or WebP image.");
  if (file.size > 8 * 1024 * 1024)
    throw Error("Choose a photo smaller than 8 MB.");
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    if (!img.naturalWidth || img.naturalWidth * img.naturalHeight > 32_000_000)
      throw Error("Choose a smaller image.");
    const s = Math.min(img.naturalWidth, img.naturalHeight),
      canvas = document.createElement("canvas");
    canvas.width = canvas.height = 320;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, 320, 320);
    ctx.drawImage(
      img,
      (img.naturalWidth - s) / 2,
      (img.naturalHeight - s) / 2,
      s,
      s,
      0,
      0,
      320,
      320,
    );
    return canvas.toDataURL("image/jpeg", 0.87);
  } finally {
    URL.revokeObjectURL(url);
  }
}
export function AvatarEditor({ avatar, photo, onChange, onBusy = () => {} }) {
  const file = useRef(null),
    seq = useRef(0),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function upload(e) {
    const chosen = e.target.files?.[0];
    e.target.value = "";
    if (!chosen) return;
    const n = ++seq.current;
    setBusy(true);
    onBusy(true);
    setError("");
    try {
      const data = await photoData(chosen);
      if (n === seq.current) onChange(avatar, data);
    } catch (e) {
      if (n === seq.current) setError(e.message);
    } finally {
      if (n === seq.current) {
        setBusy(false);
        onBusy(false);
      }
    }
  }
  function choose(a) {
    seq.current++;
    setBusy(false);
    onBusy(false);
    setError("");
    onChange(a, "");
  }
  return (
    <div className="avatar-editor">
      <div className="photo-row">
        <Avatar avatar={avatar} photo={photo} large />
        <div>
          <div className="row">
            <button type="button" onClick={() => file.current.click()}>
              <Icon name="upload" /> {busy ? "Processing…" : "Upload photo"}
            </button>
            {photo && (
              <button type="button" onClick={() => choose(avatar)}>
                Remove photo
              </button>
            )}
          </div>
          <p className="note">JPEG, PNG or WebP · up to 8 MB</p>
        </div>
        <input
          ref={file}
          hidden
          type="file"
          accept="image/jpeg,image/png,image/webp"
          aria-label="Upload profile photo"
          onChange={upload}
        />
      </div>
      <div className="avatar-options">
        {[
          "book",
          "flask",
          "leaf",
          "atom",
          "globe",
          "cpu",
          "compass",
          "pen",
        ].map((a) => (
          <button
            type="button"
            key={a}
            className={
              "avatar-choice " + (!photo && a === avatar ? "active" : "")
            }
            aria-label={a + " icon"}
            aria-pressed={!photo && a === avatar}
            onClick={() => choose(a)}
          >
            <Icon name={a} size={22} />
          </button>
        ))}
      </div>
      <ErrorMessage error={error} />
    </div>
  );
}
export function PaperCard({ paper, rank, saved, onSave, lab = false }) {
  const [pending, setPending] = useState(false),
    [error, setError] = useState(""),
    [abstract, setAbstract] = useState(false),
    [signals, setSignals] = useState(false),
    reduce = useReducedMotion();
  const s = paper.signals;
  async function save() {
    setPending(true);
    setError("");
    try {
      await onSave(paper.id, !saved);
    } catch (e) {
      setError(e.message);
    } finally {
      setPending(false);
    }
  }
  return (
    <motion.article
      layout="position"
      initial={reduce ? false : { opacity: 0, y: 12 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.03 }}
      exit={{ opacity: 0, scale: 0.99 }}
      transition={{ duration: 0.36, ease }}
      className="paper-card"
    >
      <div className="paper-meta">
        <span className="rank">
          {rank != null
            ? "#" + String(rank).padStart(2, "0")
            : "Paper " + paper.id}
        </span>
        {paper.tags?.slice(0, 4).map((t, i) => (
          <span className="chip" key={i}>
            {t}
          </span>
        ))}
        {lab && s && <span className="score">Score {s.score.toFixed(3)}</span>}
      </div>
      <h2>{paper.title}</h2>
      {paper.why && (
        <div className="reason">
          <span>WHY THIS PAPER</span>
          <p>{paper.why}</p>
        </div>
      )}
      {s && (
        <Accordion
          label="Inspect recommendation signals"
          open={signals}
          onToggle={() => setSignals(!signals)}
        >
          <p className="note">
            Pre-reranking relevance {s.score.toFixed(3)} · {s.source} · rank{" "}
            {s.original_rank} → {s.rank}
          </p>
          {s.source !== "popularity" &&
            s.channels.map((c) => (
              <div className="signal" key={c.label}>
                <span>{c.label}</span>
                <div className="track">
                  <motion.div
                    className="fill"
                    animate={{
                      width:
                        Math.max(0, Math.min(100, 100 * c.contribution)) + "%",
                    }}
                    transition={{ duration: 0.4 }}
                  />
                </div>
                <span>
                  {c.contribution.toFixed(3)} ({Math.round(c.weight * 100)}%)
                </span>
              </div>
            ))}
          {s.related && (
            <p className="note">
              Strongest saved-paper link: {s.related.title} ·{" "}
              {s.related.shared_bookmarks} shared historical bookmarks.
            </p>
          )}
          <p className="note">
            Normalized ranking contributions, not probabilities. MMR may change
            the order.
          </p>
        </Accordion>
      )}
      <Accordion
        label="Read abstract"
        open={abstract}
        onToggle={() => setAbstract(!abstract)}
      >
        <p className="abstract">{paper.abstract}</p>
      </Accordion>
      {onSave && (
        <button
          className={saved ? "saved-button" : ""}
          disabled={pending}
          onClick={save}
        >
          {saved ? <BookmarkCheck size={17} /> : <Bookmark size={17} />}{" "}
          {pending ? "Saving…" : saved ? "Remove from library" : "Save paper"}
        </button>
      )}
      <ErrorMessage error={error} />
    </motion.article>
  );
}
function Accordion({ label, open, onToggle, children }) {
  return (
    <div className="accordion">
      <button type="button" aria-expanded={open} onClick={onToggle}>
        <motion.span animate={{ rotate: open ? 180 : 0 }}>
          <Icon name="chevron" size={15} />
        </motion.span>
        {label}
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.24, ease }}
            style={{ overflow: "hidden" }}
          >
            {children}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
export function Pagination({ total, page, onChange }) {
  const n = Math.ceil(total / 12);
  if (n <= 1) return null;
  const nums = [
    ...new Set([
      1,
      2,
      3,
      4,
      n,
      ...(page > 4 && page < n ? [page - 1, page, page + 1] : []),
    ]),
  ]
    .filter((i) => i <= n && i > 0)
    .sort((a, b) => a - b);
  return (
    <nav className="pagination" aria-label="Search pagination">
      <button disabled={page === 1} onClick={() => onChange(page - 1)}>
        <ChevronLeft size={16} />
        Previous
      </button>
      {nums.map((v, i) => (
        <React.Fragment key={v}>
          {i > 0 && v > nums[i - 1] + 1 && <span>…</span>}
          <button
            className={v === page ? "active" : ""}
            aria-current={v === page ? "page" : undefined}
            onClick={() => onChange(v)}
          >
            {v}
          </button>
        </React.Fragment>
      ))}
      <button disabled={page === n} onClick={() => onChange(page + 1)}>
        Next
        <ChevronRight size={16} />
      </button>
    </nav>
  );
}
