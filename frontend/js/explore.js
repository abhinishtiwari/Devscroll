/* ==========================================================================
   Dev Scroll — Streamlined Explore Search Page (Auto-Translated Results)
   ========================================================================== */

(function () {
  const state = {
    q: "",
    page: 1,
    perPage: 12,
    hasMore: false,
    items: [],
    reqId: 0,
  };

  const searchInput = document.getElementById("explore-search-input");
  const resultsGrid = document.getElementById("explore-results-grid");
  const resultsMeta = document.getElementById("explore-results-meta");
  const loadMoreWrap = document.getElementById("explore-load-more-wrap");
  const loadMoreBtn = document.getElementById("explore-load-more-btn");
  const noticeSlot = document.getElementById("explore-notice-slot");

  let debounceTimer = null;
  let activeAbort = null;

  function renderGridCard(repo) {
    const langColor = getLanguageColor(repo.language);
    const pitch =
      (repo.summary && repo.summary.project_explanation) ||
      repo.description ||
      "Open-source GitHub project.";
    const ghUrl = safeExternalUrl(repo.html_url);

    const card = document.createElement("article");
    card.className = "grid-repo-card";
    card.innerHTML = `
      <div>
        <div class="reel-meta-row">
          <span class="owner-badge">
            <img class="owner-avatar" style="width:24px;height:24px;" src="${escapeHtml(safeExternalUrl(repo.owner.avatar_url, ""))}" alt="${escapeHtml(repo.owner.login)}" loading="lazy" />
            <span class="owner-name">@${escapeHtml(repo.owner.login)}</span>
          </span>
          <div class="pill-row">
            ${
              repo.language
                ? `<span class="lang-pill"><span class="lang-dot" style="background:${langColor}"></span>${escapeHtml(repo.language)}</span>`
                : ""
            }
            ${repo.translated_from ? `<span class="translated-pill">🌐 EN</span>` : ""}
          </div>
        </div>
        <h3 class="grid-card-title">
          <a href="/repository.html?repo=${encodeURIComponent(repo.full_name)}">${escapeHtml(repo.name)}</a>
        </h3>
        <p class="grid-card-desc" style="margin-top:8px;">${escapeHtml(pitch)}</p>
      </div>

      <div>
        <div class="stats-metrics" style="margin-bottom:12px;font-size:0.8rem;">
          <span class="stat-item stat-stars">★ ${formatCompactNumber(repo.stars)}</span>
          <span class="stat-item stat-forks">⑂ ${formatCompactNumber(repo.forks)}</span>
          <span class="stat-muted">Updated ${formatRelativeDate(repo.pushed_at || repo.updated_at)}</span>
        </div>
        <div class="grid-card-actions">
          <a class="btn btn-secondary" style="flex:1;" href="/index.html?repo=${encodeURIComponent(repo.full_name)}">▶ Scroll</a>
          <a class="btn btn-secondary" style="flex:1;" href="/repository.html?repo=${encodeURIComponent(repo.full_name)}">README</a>
          <a class="btn btn-primary" style="flex:1;" href="${escapeHtml(ghUrl)}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>
        </div>
      </div>
    `;
    return card;
  }

  async function runSearch(reset = true) {
    if (reset) {
      if (activeAbort) activeAbort.abort();
      activeAbort = new AbortController();
      state.page = 1;
      state.items = [];
      state.reqId += 1;
      resultsGrid.innerHTML = Array.from({ length: 6 })
        .map(() => `<div class="skeleton-pulse" style="height:220px;"></div>`)
        .join("");
    } else if (loadMoreBtn) {
      loadMoreBtn.textContent = "Loading...";
      loadMoreBtn.disabled = true;
    }

    const currentReqId = state.reqId;

    try {
      const params = new URLSearchParams({
        page: String(state.page),
        per_page: String(state.perPage),
      });
      if (state.q) params.set("q", state.q);

      const res = await apiRequest(`/api/repositories/search?${params.toString()}`, {
        signal: activeAbort?.signal,
      });
      if (currentReqId !== state.reqId) return;

      if (noticeSlot) {
        noticeSlot.innerHTML = res.notice
          ? `<div class="notice-banner">${escapeHtml(res.notice)}</div>`
          : "";
      }

      if (reset) resultsGrid.innerHTML = "";

      const items = res.items || [];
      items.forEach((repo) => {
        state.items.push(repo);
        resultsGrid.appendChild(renderGridCard(repo));
      });

      if (state.items.length === 0) {
        resultsGrid.innerHTML = `
          <div class="empty-state" style="grid-column:1/-1;">
            <h3>No matching repositories found</h3>
            <p style="color:var(--text-secondary);margin-top:8px;">Try another keyword or project topic.</p>
          </div>
        `;
      }

      if (resultsMeta) {
        resultsMeta.textContent = state.q
          ? `Showing ${state.items.length} of ${res.total_count.toLocaleString()} public repositories for "${state.q}"`
          : `Showing ${state.items.length} active open-source projects — type above to search anything on GitHub`;
      }

      state.hasMore = Boolean(res.has_more);
      state.page += 1;
      if (loadMoreWrap) {
        loadMoreWrap.style.display = state.hasMore ? "block" : "none";
      }
    } catch (err) {
      if (err && err.name === "AbortError") return;
      resultsGrid.innerHTML = `
        <div class="empty-state" style="grid-column:1/-1;">
          <h3>Search unavailable</h3>
          <p style="color:var(--text-secondary);margin-top:8px;">${escapeHtml(err.message)}</p>
        </div>
      `;
    } finally {
      if (loadMoreBtn) {
        loadMoreBtn.textContent = "Load More Repositories";
        loadMoreBtn.disabled = false;
      }
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const qs = new URLSearchParams(window.location.search);
    if (qs.get("q")) {
      state.q = qs.get("q").trim();
      searchInput.value = state.q;
    }

    runSearch(true);

    searchInput.addEventListener("input", () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        state.q = searchInput.value.trim();
        const nextUrl = state.q ? `/explore.html?q=${encodeURIComponent(state.q)}` : "/explore.html";
        window.history.replaceState(null, "", nextUrl);
        runSearch(true);
      }, 320);
    });

    loadMoreBtn?.addEventListener("click", () => runSearch(false));
  });
})();
