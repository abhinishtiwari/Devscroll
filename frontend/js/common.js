/* ==========================================================================
   Dev Scroll — Shared Theme Engine, 3D Tilt, Safe Webpage README Renderer
   & API Client
   ========================================================================== */

const API_BASE = window.location.protocol === "file:" ? "http://127.0.0.1:8000" : "";
const THEME_STORAGE_KEY = "dev_scroll_theme";

const LANGUAGE_COLORS = {
  Python: "#3572A5",
  JavaScript: "#f1e05a",
  TypeScript: "#3178c6",
  Rust: "#dea584",
  Go: "#00ADD8",
  "C++": "#f34b7d",
  C: "#6b7280",
  "C#": "#178600",
  Java: "#b07219",
  Swift: "#F05138",
  Kotlin: "#A97BFF",
  Ruby: "#701516",
  PHP: "#4F5D95",
  Dart: "#00B4AB",
  Shell: "#89e051",
  HTML: "#e34c26",
  CSS: "#563d7c",
  Vue: "#41b883",
  Svelte: "#ff3e00",
  Zig: "#ec915c",
  Lua: "#3b82f6",
};

/* --------------------------------------------------------------------------
   Dark & Light Theme Controller
   -------------------------------------------------------------------------- */
function getInitialTheme() {
  try {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === "light" || stored === "dark") return stored;
  } catch (_) {}
  return window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches
    ? "light"
    : "dark";
}

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  try {
    localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch (_) {}
  document.querySelectorAll("[data-theme-label]").forEach((el) => {
    el.textContent = theme === "dark" ? "☀️ Light Mode" : "🌙 Dark Mode";
  });
  document.querySelectorAll("[data-theme-icon]").forEach((el) => {
    el.textContent = theme === "dark" ? "☀️" : "🌙";
  });
}

function toggleTheme() {
  const cur = document.documentElement.getAttribute("data-theme") || "dark";
  applyTheme(cur === "dark" ? "light" : "dark");
}

// Apply immediately before paint
applyTheme(getInitialTheme());

/* --------------------------------------------------------------------------
   Formatting & Security Helpers
   -------------------------------------------------------------------------- */
function getLanguageColor(lang) {
  if (!lang) return "#6366f1";
  return LANGUAGE_COLORS[lang] || "#6366f1";
}

function getCardAmbientTint(lang) {
  const hex = getLanguageColor(lang).replace("#", "");
  if (hex.length === 6) {
    const r = parseInt(hex.slice(0, 2), 16);
    const g = parseInt(hex.slice(2, 4), 16);
    const b = parseInt(hex.slice(4, 6), 16);
    return `rgba(${r}, ${g}, ${b}, 0.17)`;
  }
  return "rgba(99, 102, 241, 0.16)";
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function safeExternalUrl(url, fallback = "https://github.com") {
  if (!url || typeof url !== "string") return fallback;
  try {
    const parsed = new URL(url.trim());
    if (parsed.protocol === "https:" || parsed.protocol === "http:") {
      return parsed.href;
    }
  } catch (_) {}
  return fallback;
}

function formatCompactNumber(num) {
  const n = Number(num || 0);
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace(/\.0$/, "")}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1).replace(/\.0$/, "")}k`;
  return String(n);
}

function formatRelativeDate(isoStr) {
  if (!isoStr) return "Recently";
  const dt = new Date(isoStr);
  if (Number.isNaN(dt.getTime())) return "Recently";
  const diffSec = Math.max(0, Math.floor((Date.now() - dt.getTime()) / 1000));
  if (diffSec < 3600) return `${Math.max(1, Math.floor(diffSec / 60))}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  const days = Math.floor(diffSec / 86400);
  if (days < 30) return `${days}d ago`;
  const months = Math.floor(days / 30);
  if (months < 12) return `${months}mo ago`;
  return dt.toLocaleDateString(undefined, { year: "numeric", month: "short" });
}

/* --------------------------------------------------------------------------
   Subtle Interactive 3D Pointer Tilt (Desktop Only)
   -------------------------------------------------------------------------- */
function attach3DTilt(container) {
  if (!container || !window.matchMedia || !window.matchMedia("(hover: hover) and (pointer: fine)").matches) {
    return;
  }
  let raf = null;
  container.addEventListener("pointermove", (e) => {
    const card = e.target.closest(".reel-slide.is-active .reel-card");
    if (!card) return;
    if (raf) cancelAnimationFrame(raf);
    raf = requestAnimationFrame(() => {
      const rect = card.getBoundingClientRect();
      const px = (e.clientX - rect.left) / rect.width;
      const py = (e.clientY - rect.top) / rect.height;
      const ry = ((px - 0.5) * 5).toFixed(2);
      const rx = ((0.5 - py) * 5).toFixed(2);
      card.style.setProperty("--rx", `${rx}deg`);
      card.style.setProperty("--ry", `${ry}deg`);
      card.style.setProperty("--glare-x", `${(px * 100).toFixed(1)}%`);
      card.style.setProperty("--glare-y", `${(py * 100).toFixed(1)}%`);
    });
  });

  container.addEventListener(
    "pointerleave",
    (e) => {
      const card = e.target.closest?.(".reel-card");
      if (card) {
        card.style.setProperty("--rx", "0deg");
        card.style.setProperty("--ry", "0deg");
      }
    },
    true
  );
}

/* --------------------------------------------------------------------------
   Webpage-Grade XSS-Safe README Renderer
   Converts Markdown + common GitHub HTML blocks into clean formatted webpage
   elements (headings, tables, alerts, figures, checklists & copyable code).
   -------------------------------------------------------------------------- */
function resolveRepoAssetUrl(rawUrl, fullName, branch = "main") {
  if (!rawUrl) return null;
  const trimmed = rawUrl.trim();
  if (/^https?:\/\//i.test(trimmed)) {
    // Convert github.com/.../blob/... image links to raw.githubusercontent.com
    return trimmed.replace(
      /^https?:\/\/github\.com\/([^/]+\/[^/]+)\/blob\/([^?#]+)/i,
      "https://raw.githubusercontent.com/$1/$2"
    );
  }
  if (!fullName || trimmed.startsWith("data:") || trimmed.startsWith("javascript:")) {
    return null;
  }
  const cleanRel = trimmed.replace(/^\.?\//, "");
  return `https://raw.githubusercontent.com/${fullName}/${branch || "main"}/${cleanRel}`;
}

function isBadgeNoiseUrl(url) {
  if (!url) return true;
  return /shields\.io|badge\.fury|badgen\.net|codecov\.io|travis-ci|github\.com\/.+\/workflows\/.+\/badge|star-history\.com/i.test(
    url
  );
}

function normalizeHtmlBlocksInMarkdown(md) {
  return md
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/<h([1-4])[^>]*>([\s\S]*?)<\/h\1>/gi, (_, lvl, inner) => `\n${"#".repeat(Number(lvl))} ${inner.replace(/<[^>]+>/g, "").trim()}\n`)
    .replace(/<img[^>]*src=["']([^"']+)["'][^>]*>/gi, (_, src) => `\n![](${src})\n`)
    .replace(/<a[^>]*href=["'](https?:\/\/[^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi, (_, href, label) => {
      const cleanLabel = label.replace(/<[^>]+>/g, "").trim();
      return cleanLabel ? `[${cleanLabel}](${href})` : "";
    })
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<\/?(p|div|center|details|summary|picture|source|section|span|sub|sup|kbd|b|strong|i|em)[^>]*>/gi, " ");
}

function renderSafeMarkdown(rawMarkdown, fullName = "", defaultBranch = "main") {
  if (!rawMarkdown || !rawMarkdown.trim()) {
    return `<p style="color:var(--text-muted)">No README documentation available for this repository.</p>`;
  }

  const codeCards = [];
  let normalized = rawMarkdown.replace(/\r\n/g, "\n");

  // 1. Stash fenced code blocks first before normalizing HTML
  normalized = normalized.replace(/```([a-zA-Z0-9_+#.-]*)\n([\s\S]*?)```/g, (_, lang, code) => {
    const idx = codeCards.length;
    const cleanCode = code.replace(/\n$/, "");
    const encodedForCopy = escapeHtml(cleanCode);
    const langLabel = escapeHtml((lang || "code").toUpperCase());
    codeCards.push(`
      <div class="readme-code-card">
        <div class="readme-code-bar">
          <span>${langLabel}</span>
          <button type="button" class="readme-copy-btn" data-copy-code="1">Copy</button>
        </div>
        <pre><code>${encodedForCopy}</code></pre>
      </div>
    `);
    return `\n@@CODEBLOCK_${idx}@@\n`;
  });

  // 2. Clean common raw HTML layout tags in READMEs so they render as clean webpage blocks
  normalized = normalizeHtmlBlocksInMarkdown(normalized);

  const formatInline = (text) => {
    const inlineTokens = [];
    // Protect inline code spans first
    let working = escapeHtml(text).replace(/`([^`]+)`/g, (_, c) => {
      const i = inlineTokens.length;
      inlineTokens.push(`<code>${c}</code>`);
      return `@@INLINETOK_${i}@@`;
    });

    // Images ![alt](src) -> clean webpage figure (skipping tiny shields/badge clutter)
    working = working.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_, alt, rawSrc) => {
      const resolved = resolveRepoAssetUrl(rawSrc.replace(/&amp;/g, "&"), fullName, defaultBranch);
      if (!resolved || isBadgeNoiseUrl(resolved)) return "";
      const i = inlineTokens.length;
      inlineTokens.push(
        `<img class="readme-figure" src="${escapeHtml(resolved)}" alt="${alt}" loading="lazy" />`
      );
      return `@@INLINETOK_${i}@@`;
    });

    // Safe external links [label](https://...)
    working = working.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)"]+)\)/g, (_, label, href) => {
      const cleanHref = href.replace(/&amp;/g, "&");
      if (!label.trim()) return "";
      const i = inlineTokens.length;
      inlineTokens.push(
        `<a href="${escapeHtml(cleanHref)}" target="_blank" rel="noopener noreferrer">${label}</a>`
      );
      return `@@INLINETOK_${i}@@`;
    });

    // Strip internal anchor links [Section](#section) to clean prose text
    working = working.replace(/\[([^\]]+)\]\(#[^)]+\)/g, "$1");

    // Bold, italic, strikethrough
    working = working.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    working = working.replace(/\*([^*]+)\*/g, "<em>$1</em>");
    working = working.replace(/~~([^~]+)~~/g, "<del>$1</del>");

    return working.replace(/@@INLINETOK_(\d+)@@/g, (_, i) => inlineTokens[Number(i)] || "");
  };

  const lines = normalized.split("\n");
  const out = [];
  let listType = null;
  let tableRows = [];

  const closeList = () => {
    if (listType) {
      out.push(`</${listType}>`);
      listType = null;
    }
  };

  const flushTable = () => {
    if (!tableRows.length) return;
    if (tableRows.length >= 2) {
      const parseCells = (row) =>
        row
          .replace(/^\||\|$/g, "")
          .split("|")
          .map((c) => c.trim());

      const headers = parseCells(tableRows[0]);
      const bodyStart = /^[\s|:-]+$/.test(tableRows[1]) ? 2 : 1;
      const bodyRows = tableRows.slice(bodyStart).map(parseCells);

      out.push(
        `<div class="readme-table-wrap"><table><thead><tr>${headers
          .map((h) => `<th>${formatInline(h)}</th>`)
          .join("")}</tr></thead><tbody>${bodyRows
          .map((r) => `<tr>${r.map((c) => `<td>${formatInline(c)}</td>`).join("")}</tr>`)
          .join("")}</tbody></table></div>`
      );
    }
    tableRows = [];
  };

  for (const rawLine of lines) {
    const trimmed = rawLine.trim();
    if (!trimmed) {
      closeList();
      flushTable();
      continue;
    }

    // Markdown table row detection
    if (trimmed.startsWith("|") && trimmed.endsWith("|") && trimmed.split("|").length >= 3) {
      closeList();
      tableRows.push(trimmed);
      continue;
    } else {
      flushTable();
    }

    const cbMatch = trimmed.match(/^@@CODEBLOCK_(\d+)@@$/);
    if (cbMatch) {
      closeList();
      out.push(codeCards[Number(cbMatch[1])] || "");
      continue;
    }

    const hMatch = trimmed.match(/^(#{1,5})\s+(.+)$/);
    if (hMatch) {
      closeList();
      const level = hMatch[1].length;
      const headingHtml = formatInline(hMatch[2]);
      if (headingHtml.trim()) {
        out.push(`<h${level}>${headingHtml}</h${level}>`);
      }
      continue;
    }

    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      closeList();
      out.push('<hr style="border:none;border-top:1px solid var(--border-subtle);margin:1.3em 0;">');
      continue;
    }

    const ulMatch = trimmed.match(/^[-*+]\s+(.+)$/);
    if (ulMatch) {
      if (listType !== "ul") {
        closeList();
        out.push("<ul>");
        listType = "ul";
      }
      let itemText = ulMatch[1]
        .replace(/^\[x\]\s*/i, "☑ ")
        .replace(/^\[\s\]\s*/, "☐ ");
      const formattedLi = formatInline(itemText);
      if (formattedLi.trim()) out.push(`<li>${formattedLi}</li>`);
      continue;
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
    if (olMatch) {
      if (listType !== "ol") {
        closeList();
        out.push("<ol>");
        listType = "ol";
      }
      out.push(`<li>${formatInline(olMatch[1])}</li>`);
      continue;
    }

    if (trimmed.startsWith(">")) {
      closeList();
      const quoteBody = trimmed
        .replace(/^>\s*/, "")
        .replace(/^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*/i, "**$1:** ");
      const formattedQuote = formatInline(quoteBody);
      if (formattedQuote.trim()) {
        out.push(`<div class="readme-callout">${formattedQuote}</div>`);
      }
      continue;
    }

    closeList();
    const formatted = formatInline(trimmed);
    if (formatted.trim()) {
      out.push(`<p>${formatted}</p>`);
    }
  }

  closeList();
  flushTable();

  return `<div class="webpage-readme">${out.join("\n")}</div>`;
}

// Delegated copy handler for README code blocks
document.addEventListener("click", (e) => {
  const copyBtn = e.target.closest("[data-copy-code]");
  if (!copyBtn) return;
  const codeEl = copyBtn.closest(".readme-code-card")?.querySelector("code");
  if (!codeEl) return;
  navigator.clipboard?.writeText(codeEl.textContent || "").then(() => {
    const orig = copyBtn.textContent;
    copyBtn.textContent = "Copied ✓";
    setTimeout(() => {
      copyBtn.textContent = orig;
    }, 1500);
  });
});

/* --------------------------------------------------------------------------
   API Request & Shell Initialization
   -------------------------------------------------------------------------- */
async function apiRequest(path, options = {}) {
  const headers = {
    Accept: "application/json",
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(options.headers || {}),
  };
  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  let payload = null;
  try {
    payload = await resp.json();
  } catch (_) {
    payload = null;
  }
  if (!resp.ok) {
    const msg = (payload && payload.detail) || `Request failed (${resp.status})`;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return payload;
}

function showToast(message) {
  let container = document.getElementById("toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "toast-container";
    container.className = "toast-container";
    document.body.appendChild(container);
  }
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.2s ease";
    setTimeout(() => el.remove(), 220);
  }, 2400);
}

async function refreshShellStatus() {
  try {
    const status = await apiRequest("/api/status");
    const aiLabel = document.getElementById("nav-ai-status");
    if (aiLabel) {
      aiLabel.textContent = status.gemini_configured
        ? "Gemini + Auto-Translate"
        : "Universal English Active";
    }
  } catch (_) {}
}

function initCollapsibleSidebar() {
  const sideNav = document.querySelector(".side-nav");
  if (!sideNav) return;

  // Always hidden by default on load
  document.body.classList.remove("nav-open");

  // Wrap brand-link + close button cleanly inside side-nav top block
  const brandLink = sideNav.querySelector(".brand-link");
  if (brandLink && !sideNav.querySelector(".side-nav-close")) {
    const headerRow = document.createElement("div");
    headerRow.className = "side-nav-header-row";
    brandLink.parentNode.insertBefore(headerRow, brandLink);
    headerRow.appendChild(brandLink);

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "side-nav-close";
    closeBtn.title = "Hide sidebar (M)";
    closeBtn.setAttribute("aria-label", "Hide sidebar");
    closeBtn.innerHTML = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><polyline points="15 18 9 12 15 6"/></svg>`;
    closeBtn.addEventListener("click", () => {
      document.body.classList.remove("nav-open");
    });
    headerRow.appendChild(closeBtn);
  }

  // Floating top-left button to open sidebar when hidden
  if (!document.querySelector(".sidebar-toggle-fab")) {
    const openBtn = document.createElement("button");
    openBtn.type = "button";
    openBtn.className = "sidebar-toggle-fab";
    openBtn.title = "Open menu (M)";
    openBtn.setAttribute("aria-label", "Open navigation menu");
    openBtn.innerHTML = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1"><rect x="3" y="3" width="18" height="18" rx="3"/><line x1="9" y1="3" x2="9" y2="21"/></svg>`;
    openBtn.addEventListener("click", () => {
      document.body.classList.add("nav-open");
    });
    document.body.appendChild(openBtn);
  }

  // Click-away backdrop
  if (!document.querySelector(".side-nav-backdrop")) {
    const backdrop = document.createElement("div");
    backdrop.className = "side-nav-backdrop";
    backdrop.addEventListener("click", () => {
      document.body.classList.remove("nav-open");
    });
    document.body.appendChild(backdrop);
  }

  document.addEventListener("keydown", (e) => {
    if (["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
    if (e.key === "Escape" && document.body.classList.contains("nav-open")) {
      document.body.classList.remove("nav-open");
    } else if (e.key === "m" || e.key === "M") {
      document.body.classList.toggle("nav-open");
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  applyTheme(document.documentElement.getAttribute("data-theme") || getInitialTheme());
  document.querySelectorAll("[data-action='toggle-theme']").forEach((btn) => {
    btn.addEventListener("click", toggleTheme);
  });
  initCollapsibleSidebar();
  refreshShellStatus();
});
