/* ==========================================================================
   Dev Scroll — Full Visual Project Summary & Webpage README Viewer
   ========================================================================== */

(function () {
  const root = document.getElementById("repo-detail-root");

  function renderLanguageBreakdown(languages) {
    const entries = Object.entries(languages || {});
    if (!entries.length) {
      return `<p style="color:var(--text-muted);font-size:0.85rem;">Language breakdown unavailable.</p>`;
    }
    const total = entries.reduce((acc, [, bytes]) => acc + Number(bytes || 0), 0) || 1;

    const segments = entries
      .slice(0, 6)
      .map(([lang, bytes]) => {
        const pct = Math.max(1.5, (Number(bytes) / total) * 100);
        return `<span style="width:${pct.toFixed(1)}%;background:${getLanguageColor(lang)};" title="${escapeHtml(lang)}"></span>`;
      })
      .join("");

    const labels = entries
      .slice(0, 6)
      .map(([lang, bytes]) => {
        const pct = ((Number(bytes) / total) * 100).toFixed(1);
        return `
          <span class="lang-pill">
            <span class="lang-dot" style="background:${getLanguageColor(lang)}"></span>
            ${escapeHtml(lang)} <span style="color:var(--text-muted)">${pct}%</span>
          </span>
        `;
      })
      .join("");

    return `
      <div class="lang-bar">${segments}</div>
      <div class="pill-row">${labels}</div>
    `;
  }

  function renderDetail(repo) {
    document.title = `${repo.full_name} — Dev Scroll`;
    renderRepositoryDetailInto(root, repo, {
      backLabel: "← Back to Scroll Feed",
      onBack: () => {
        if (window.history.length > 1 && document.referrer && document.referrer.startsWith(window.location.origin)) {
          window.history.back();
        } else {
          window.location.href = "/index.html?restore=1";
        }
      },
    });
  }

  async function init() {
    const qs = new URLSearchParams(window.location.search);
    const fullName = (qs.get("repo") || "").trim();
    if (!fullName || !fullName.includes("/")) {
      root.innerHTML = `
        <div class="empty-state">
          <h3>No repository selected</h3>
          <p style="color:var(--text-secondary);margin:10px 0 20px;">Pick any project from the Dev Scroll feed or Explore page to read its documentation.</p>
          <a class="btn btn-primary" href="/index.html">Back to Dev Scroll</a>
        </div>
      `;
      return;
    }

    try {
      const [owner, repo] = fullName.split("/");
      const detail = await apiRequest(
        `/api/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(repo)}`
      );
      renderDetail(detail);
    } catch (err) {
      root.innerHTML = `
        <div class="empty-state">
          <h3>Could not load ${escapeHtml(fullName)}</h3>
          <p style="color:var(--text-secondary);margin:10px 0 20px;">${escapeHtml(err.message)}</p>
          <a class="btn btn-primary" href="/explore.html">Search Projects</a>
        </div>
      `;
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
