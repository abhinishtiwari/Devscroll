/* ==========================================================================
   Dev Scroll — Mobile-First Continuous Vertical Scroll, 3D Tilt & Visual Summary
   ========================================================================== */

(function () {
  const state = {
    seed: Math.floor(Math.random() * 900000) + 100000,
    page: 1,
    perPage: 8,
    hasMore: true,
    loading: false,
    items: [],
    activeIndex: 0,
    enrichedSet: new Set(),
  };

  const viewport = document.getElementById("reels-viewport");
  const prevBtn = document.getElementById("step-prev");
  const nextBtn = document.getElementById("step-next");
  const drawerBackdrop = document.getElementById("drawer-backdrop");
  const quickDrawer = document.getElementById("quick-drawer");
  const drawerTitle = document.getElementById("drawer-title");
  const drawerBody = document.getElementById("drawer-body");
  const drawerGithubLink = document.getElementById("drawer-github-link");
  const drawerFullLink = document.getElementById("drawer-full-link");
  const drawerCloseBtn = document.getElementById("drawer-close");

  let slideObserver = null;
  let drawerAbort = null;

  function initObserver() {
    if (slideObserver) slideObserver.disconnect();
    slideObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          const slide = entry.target;
          if (entry.isIntersecting && entry.intersectionRatio >= 0.58) {
            slide.classList.add("is-active");
            onActiveSlideChanged(Number(slide.dataset.index || 0));
          } else {
            slide.classList.remove("is-active");
          }
        });
      },
      { root: viewport, threshold: [0.2, 0.6, 0.85] }
    );
  }

  function renderVisualSummaryHtml(repo) {
    const s = repo.summary || {};
    const features = (s.main_features || []).slice(0, 4);
    const translatedFrom = repo.translated_from || s.translated_from;

    return `
      <div class="visual-hero-summary">
        <div class="visual-eyebrow">
          <span>✦ What This Project Does</span>
          ${translatedFrom ? `<span style="margin-left:auto;color:var(--success-color);">🌐 Translated from ${escapeHtml(translatedFrom)}</span>` : ""}
        </div>
        <p class="reel-pitch">${escapeHtml(s.project_explanation || repo.description || "Open-source GitHub project.")}</p>
      </div>

      <div class="insight-grid">
        <div class="insight-box">
          <div class="insight-label">🎯 Purpose &amp; Problem Solved</div>
          <div class="insight-text">${escapeHtml(s.problem_solved || s.what_is_it || "")}</div>
        </div>
        <div class="insight-box">
          <div class="insight-label">⚙️ How It Works</div>
          <div class="insight-text">${escapeHtml(s.what_it_does || "")}</div>
        </div>
      </div>

      <div>
        <div class="insight-label" style="margin-bottom:6px;">⚡ Key Features</div>
        <div class="features-visual-grid">
          ${features
            .map(
              (f, idx) => `
              <div class="feature-visual-chip">
                <span class="feature-icon-badge">${idx + 1}</span>
                <span>${escapeHtml(f)}</span>
              </div>
            `
            )
            .join("")}
        </div>
      </div>

      ${
        repo.topics && repo.topics.length
          ? `<div class="topics-strip">
              ${repo.topics
                .slice(0, 5)
                .map(
                  (t) =>
                    `<a class="topic-chip" href="/explore.html?q=${encodeURIComponent(t)}">#${escapeHtml(t)}</a>`
                )
                .join("")}
             </div>`
          : ""
      }
    `;
  }

  function renderContributorsHtml(repo) {
    const contribs = repo.contributors || [];
    if (!contribs.length && !repo.contributors_count) return "";
    const avatars = contribs
      .slice(0, 4)
      .map(
        (c) =>
          `<img src="${escapeHtml(safeExternalUrl(c.avatar_url, ""))}" alt="${escapeHtml(c.login)}" title="@${escapeHtml(c.login)}" loading="lazy" />`
      )
      .join("");
    const countText = repo.contributors_count
      ? `${formatCompactNumber(repo.contributors_count)} contributors`
      : `${contribs.length} contributors`;
    return `
      <span class="stat-item" title="Top contributors">
        <span class="contrib-avatars">${avatars}</span>
        <span class="stat-muted">${escapeHtml(countText)}</span>
      </span>
    `;
  }

  function createReelSlideElement(repo, index) {
    const slide = document.createElement("section");
    slide.className = "reel-slide";
    slide.dataset.index = String(index);
    slide.dataset.fullName = repo.full_name;

    const langColor = getLanguageColor(repo.language);
    const ambientTint = getCardAmbientTint(repo.language);
    const diff = (repo.summary && repo.summary.difficulty_level) || "Intermediate";
    const detailUrl = `/repository.html?repo=${encodeURIComponent(repo.full_name)}`;
    const ghUrl = safeExternalUrl(repo.html_url);
    const ownerUrl = safeExternalUrl(repo.owner.html_url, ghUrl);

    slide.innerHTML = `
      <div class="reel-frame">
        <article class="reel-card" style="--card-tint: ${ambientTint};">
          <header class="reel-card-top">
            <div class="reel-meta-row">
              <a class="owner-badge" href="${escapeHtml(ownerUrl)}" target="_blank" rel="noopener noreferrer">
                <img class="owner-avatar" src="${escapeHtml(safeExternalUrl(repo.owner.avatar_url, ""))}" alt="${escapeHtml(repo.owner.login)}" loading="lazy" />
                <span class="owner-name">@${escapeHtml(repo.owner.login)}</span>
              </a>
              <div class="pill-row">
                ${
                  repo.language
                    ? `<span class="lang-pill"><span class="lang-dot" style="background:${langColor}"></span>${escapeHtml(repo.language)}</span>`
                    : ""
                }
                <span class="diff-pill diff-${escapeHtml(diff)}" data-role="diff-pill">${escapeHtml(diff)}</span>
              </div>
            </div>
            <h2 class="reel-repo-title">
              <a href="${detailUrl}">${escapeHtml(repo.name)}</a>
            </h2>
          </header>

          <div class="reel-body" data-role="summary-container">
            ${renderVisualSummaryHtml(repo)}
          </div>

          <footer class="reel-footer">
            <div class="stats-row">
              <div class="stats-metrics">
                <span class="stat-item stat-stars" title="${repo.stars.toLocaleString()} GitHub Stars">
                  <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2l2.9 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l7.1-1.01L12 2z"/></svg>
                  ${formatCompactNumber(repo.stars)}
                </span>
                <span class="stat-item stat-forks" title="${repo.forks.toLocaleString()} Forks">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><circle cx="18" cy="6" r="3"/><path d="M18 9v2c0 .6-.4 1-1 1H7c-.6 0-1-.4-1-1V9"/><path d="M12 12v3"/></svg>
                  ${formatCompactNumber(repo.forks)}
                </span>
                <span data-role="contributors-slot">${renderContributorsHtml(repo)}</span>
              </div>
              <span class="stat-muted">Updated ${formatRelativeDate(repo.pushed_at || repo.updated_at)}</span>
            </div>
          </footer>
        </article>

        <aside class="reel-actions" aria-label="Repository actions">
          <button type="button" class="action-btn" data-action="readme" data-repo="${escapeHtml(repo.full_name)}" title="Read Formatted Webpage README (R)">
            <span class="action-icon-circle">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
            </span>
            <span>README</span>
          </button>

          <a class="action-btn" href="${detailUrl}" title="Open Full Visual Summary & Details">
            <span class="action-icon-circle">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="3"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="9" y1="21" x2="9" y2="9"/></svg>
            </span>
            <span>Details</span>
          </a>

          <a class="action-btn" href="${escapeHtml(ghUrl)}" target="_blank" rel="noopener noreferrer" title="Open Original GitHub Repository">
            <span class="action-icon-circle">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
            </span>
            <span>GitHub</span>
          </a>
        </aside>
      </div>
    `;
    return slide;
  }

  function renderLoadingSkeleton() {
    viewport.innerHTML = `
      <section class="reel-slide is-active">
        <div class="reel-frame">
          <div class="reel-card">
            <div style="display:flex;gap:12px;align-items:center;">
              <div class="skeleton-pulse" style="width:34px;height:34px;border-radius:50%;"></div>
              <div class="skeleton-pulse" style="width:160px;height:18px;"></div>
            </div>
            <div class="skeleton-pulse" style="width:68%;height:32px;margin-top:12px;"></div>
            <div class="skeleton-pulse" style="width:100%;height:96px;margin-top:16px;"></div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px;">
              <div class="skeleton-pulse" style="height:95px;"></div>
              <div class="skeleton-pulse" style="height:95px;"></div>
            </div>
            <div class="skeleton-pulse" style="width:100%;height:100px;margin-top:12px;"></div>
            <div class="skeleton-pulse" style="width:100%;height:34px;margin-top:auto;"></div>
          </div>
        </div>
      </section>
    `;
  }

  async function lazyEnrichRepository(repo) {
    if (!repo || state.enrichedSet.has(repo.full_name)) return;
    state.enrichedSet.add(repo.full_name);

    const [owner, name] = repo.full_name.split("/");
    try {
      const data = await apiRequest(
        `/api/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(name)}/summary`
      );
      if (data.description) repo.description = data.description;
      if (data.translated_from) repo.translated_from = data.translated_from;
      if (data.summary) repo.summary = data.summary;
      if (data.contributors) repo.contributors = data.contributors;
      if (data.contributors_count !== undefined) repo.contributors_count = data.contributors_count;
      if (data.topics && data.topics.length) repo.topics = data.topics;

      const slide = viewport.querySelector(`.reel-slide[data-full-name="${CSS.escape(repo.full_name)}"]`);
      if (slide) {
        const sumEl = slide.querySelector('[data-role="summary-container"]');
        if (sumEl) sumEl.innerHTML = renderVisualSummaryHtml(repo);

        const diffEl = slide.querySelector('[data-role="diff-pill"]');
        if (diffEl && repo.summary && repo.summary.difficulty_level) {
          diffEl.className = `diff-pill diff-${repo.summary.difficulty_level}`;
          diffEl.textContent = repo.summary.difficulty_level;
        }

        const contribSlot = slide.querySelector('[data-role="contributors-slot"]');
        if (contribSlot) contribSlot.innerHTML = renderContributorsHtml(repo);
      }
    } catch (_) {}
  }

  const FEED_SNAPSHOT_KEY = "devscroll_feed_snapshot_v1";

  function saveFeedSnapshot() {
    try {
      sessionStorage.setItem(
        FEED_SNAPSHOT_KEY,
        JSON.stringify({
          seed: state.seed,
          page: state.page,
          hasMore: state.hasMore,
          items: state.items,
          activeIndex: state.activeIndex,
          enriched: Array.from(state.enrichedSet),
        })
      );
    } catch (_) {}
  }

  function tryRestoreFeedSnapshot(pinnedRepo) {
    if (pinnedRepo) return false;
    const navEntry = performance.getEntriesByType?.("navigation")?.[0];
    const navType = navEntry?.type || "";
    const qs = new URLSearchParams(window.location.search);
    const shouldRestore = navType === "back_forward" || qs.get("restore") === "1";
    if (!shouldRestore) return false;

    try {
      const raw = sessionStorage.getItem(FEED_SNAPSHOT_KEY);
      if (!raw) return false;
      const snap = JSON.parse(raw);
      if (!snap || !Array.isArray(snap.items) || !snap.items.length) return false;

      state.seed = snap.seed || state.seed;
      state.page = snap.page || 2;
      state.hasMore = Boolean(snap.hasMore);
      state.items = snap.items;
      state.activeIndex = Math.min(Math.max(0, Number(snap.activeIndex || 0)), snap.items.length - 1);
      state.enrichedSet = new Set(snap.enriched || []);

      initObserver();
      viewport.innerHTML = "";
      state.items.forEach((repo, idx) => {
        const slideEl = createReelSlideElement(repo, idx);
        if (idx === state.activeIndex) slideEl.classList.add("is-active");
        viewport.appendChild(slideEl);
        slideObserver.observe(slideEl);
      });

      if (qs.get("restore") === "1") {
        window.history.replaceState(null, "", "/index.html");
      }

      requestAnimationFrame(() => {
        const targetEl = viewport.querySelector(`.reel-slide[data-index="${state.activeIndex}"]`);
        if (targetEl) {
          viewport.style.scrollBehavior = "auto";
          targetEl.scrollIntoView({ behavior: "auto", block: "start" });
          requestAnimationFrame(() => {
            viewport.style.scrollBehavior = "";
          });
        }
        onActiveSlideChanged(state.activeIndex);
      });
      return true;
    } catch (_) {
      return false;
    }
  }

  function onActiveSlideChanged(index) {
    state.activeIndex = index;
    saveFeedSnapshot();

    if (state.items[index]) lazyEnrichRepository(state.items[index]);
    if (state.items[index + 1]) lazyEnrichRepository(state.items[index + 1]);

    if (state.hasMore && !state.loading && index >= state.items.length - 3) {
      loadMoreRepositories(false);
    }
  }

  async function loadMoreRepositories(reset = false) {
    if (state.loading || (!reset && !state.hasMore)) return;
    state.loading = true;

    if (reset) {
      state.seed = Math.floor(Math.random() * 900000) + 100000;
      state.page = 1;
      state.items = [];
      state.hasMore = true;
      state.activeIndex = 0;
      renderLoadingSkeleton();
      initObserver();
    }

    try {
      const res = await apiRequest(
        `/api/repositories?page=${state.page}&per_page=${state.perPage}&seed=${state.seed}`
      );
      if (reset) viewport.innerHTML = "";
      if (res.notice && reset) showToast(res.notice);

      const existingNames = new Set(state.items.map((r) => r.full_name.toLowerCase()));
      const freshItems = (res.items || []).filter((item) => !existingNames.has(item.full_name.toLowerCase()));

      const startIdx = state.items.length;
      freshItems.forEach((repo, offset) => {
        state.items.push(repo);
        const slideEl = createReelSlideElement(repo, startIdx + offset);
        viewport.appendChild(slideEl);
        slideObserver.observe(slideEl);
      });

      state.hasMore = Boolean(res.has_more);
      state.page += 1;
      saveFeedSnapshot();

      if (reset && viewport.firstElementChild) {
        viewport.scrollTop = 0;
        viewport.firstElementChild.classList.add("is-active");
        onActiveSlideChanged(0);
      }
    } catch (err) {
      if (state.items.length === 0) {
        viewport.innerHTML = `
          <section class="reel-slide is-active">
            <div class="empty-state" style="max-width:500px;">
              <h3>Could not load scroll feed</h3>
              <p style="color:var(--text-secondary);margin:10px 0 18px;">${escapeHtml(err.message)}</p>
              <button class="btn btn-primary" onclick="window.location.reload()">Retry</button>
            </div>
          </section>
        `;
      }
    } finally {
      state.loading = false;
    }
  }

  async function openQuickDrawer(fullName) {
    if (drawerAbort) drawerAbort.abort();
    drawerAbort = new AbortController();

    drawerBackdrop.classList.add("open");
    quickDrawer.classList.add("open");
    drawerTitle.textContent = fullName;
    if (drawerFullLink) drawerFullLink.href = `/repository.html?repo=${encodeURIComponent(fullName)}`;
    if (drawerGithubLink) drawerGithubLink.href = `https://github.com/${fullName}`;
    drawerBody.innerHTML = `<div class="skeleton-pulse" style="height:240px;"></div>`;

    try {
      const [owner, repo] = fullName.split("/");
      const detail = await apiRequest(
        `/api/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}`,
        { signal: drawerAbort.signal }
      );
      if (drawerAbort.signal.aborted) return;

      if (drawerGithubLink) drawerGithubLink.href = safeExternalUrl(detail.html_url);
      const s = detail.summary || {};

      drawerBody.innerHTML = `
        <div class="visual-hero-summary" style="margin-bottom:18px;">
          <div class="visual-eyebrow">
            <span>✦ Project Overview</span>
            ${detail.translated_from ? `<span style="margin-left:auto;color:var(--success-color);">🌐 Translated from ${escapeHtml(detail.translated_from)}</span>` : ""}
          </div>
          <p style="font-size:0.93rem;color:var(--text-primary);line-height:1.55;">
            ${escapeHtml(s.project_explanation || detail.description || "")}
          </p>
        </div>

        ${renderSafeMarkdown(detail.readme_content, detail.full_name, detail.default_branch)}
      `;
    } catch (err) {
      if (err && err.name === "AbortError") return;
      drawerBody.innerHTML = `<p style="color:var(--text-secondary);">${escapeHtml(err.message)}</p>`;
    }
  }

  function closeQuickDrawer() {
    if (drawerAbort) drawerAbort.abort();
    drawerBackdrop.classList.remove("open");
    quickDrawer.classList.remove("open");
  }

  function scrollToSlide(targetIdx) {
    if (targetIdx < 0 || targetIdx >= state.items.length) return;
    const el = viewport.querySelector(`.reel-slide[data-index="${targetIdx}"]`);
    if (el) el.scrollIntoView({ behavior: "smooth" });
  }

  async function init() {
    attach3DTilt(viewport);

    const qs = new URLSearchParams(window.location.search);
    const pinnedRepo = (qs.get("repo") || "").trim();

    if (!tryRestoreFeedSnapshot(pinnedRepo)) {
      await loadMoreRepositories(true);
    }

    if (pinnedRepo && pinnedRepo.includes("/") && !state.items.some((r) => r.full_name.toLowerCase() === pinnedRepo.toLowerCase())) {
      try {
        const [owner, repo] = pinnedRepo.split("/");
        const detail = await apiRequest(`/api/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}`);
        if (detail && detail.full_name) {
          state.enrichedSet.add(detail.full_name);
          state.items.unshift(detail);
          viewport.innerHTML = "";
          state.items.forEach((r, idx) => {
            const s = createReelSlideElement(r, idx);
            viewport.appendChild(s);
            slideObserver.observe(s);
          });
          if (viewport.firstElementChild) {
            viewport.firstElementChild.classList.add("is-active");
            onActiveSlideChanged(0);
          }
        }
      } catch (_) {}
    }

    viewport.addEventListener("click", (e) => {
      const btn = e.target.closest('[data-action="readme"]');
      if (btn) openQuickDrawer(btn.dataset.repo);
    });

    prevBtn?.addEventListener("click", () => scrollToSlide(state.activeIndex - 1));
    nextBtn?.addEventListener("click", () => scrollToSlide(state.activeIndex + 1));
    drawerCloseBtn?.addEventListener("click", closeQuickDrawer);
    drawerBackdrop?.addEventListener("click", closeQuickDrawer);

    document.addEventListener("keydown", (e) => {
      if (["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
      if (e.key === "Escape") {
        closeQuickDrawer();
        return;
      }
      if (quickDrawer.classList.contains("open")) return;

      if (e.key === "ArrowDown" || e.key === "j" || e.key === "J") {
        e.preventDefault();
        scrollToSlide(state.activeIndex + 1);
      } else if (e.key === "ArrowUp" || e.key === "k" || e.key === "K") {
        e.preventDefault();
        scrollToSlide(state.activeIndex - 1);
      } else if (e.key === "r" || e.key === "R") {
        const activeRepo = state.items[state.activeIndex];
        if (activeRepo) openQuickDrawer(activeRepo.full_name);
      }
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
