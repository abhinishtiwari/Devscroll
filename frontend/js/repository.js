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
    const s = repo.summary || {};
    const ghUrl = safeExternalUrl(repo.html_url);
    const ownerUrl = safeExternalUrl(repo.owner.html_url, ghUrl);
    const translatedFrom = repo.translated_from || s.translated_from;
    document.title = `${repo.full_name} — Dev Scroll`;

    root.innerHTML = `
      <div style="margin-bottom:18px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
        <a class="btn btn-secondary" href="/index.html?repo=${encodeURIComponent(repo.full_name)}">← Back to Scroll Feed</a>
        <a class="btn btn-primary" href="${escapeHtml(ghUrl)}" target="_blank" rel="noopener noreferrer">
          View Original on GitHub ↗
        </a>
      </div>

      <section class="detail-hero">
        <div class="reel-meta-row">
          <a class="owner-badge" href="${escapeHtml(ownerUrl)}" target="_blank" rel="noopener noreferrer">
            <img class="owner-avatar" src="${escapeHtml(safeExternalUrl(repo.owner.avatar_url, ""))}" alt="${escapeHtml(repo.owner.login)}" />
            <span class="owner-name">@${escapeHtml(repo.owner.login)} · ${escapeHtml(repo.owner.type)}</span>
          </a>
          <div class="pill-row">
            ${repo.language ? `<span class="lang-pill"><span class="lang-dot" style="background:${getLanguageColor(repo.language)}"></span>${escapeHtml(repo.language)}</span>` : ""}
            <span class="diff-pill diff-${escapeHtml(s.difficulty_level || "Intermediate")}">${escapeHtml(s.difficulty_level || "Intermediate")}</span>
            ${repo.license_name ? `<span class="lang-pill">${escapeHtml(repo.license_name)}</span>` : ""}
            ${translatedFrom ? `<span class="translated-pill">🌐 Translated from ${escapeHtml(translatedFrom)}</span>` : ""}
          </div>
        </div>

        <h1 class="page-title" style="margin-top:14px;">${escapeHtml(repo.full_name)}</h1>
        <p style="color:var(--text-secondary);font-size:1.03rem;margin-top:8px;">
          ${escapeHtml(repo.description || s.what_is_it || "")}
        </p>

        ${
          repo.topics && repo.topics.length
            ? `<div class="topics-strip" style="margin-top:14px;max-height:none;">
                ${repo.topics
                  .map(
                    (t) =>
                      `<a class="topic-chip" href="/explore.html?q=${encodeURIComponent(t)}">#${escapeHtml(t)}</a>`
                  )
                  .join("")}
               </div>`
            : ""
        }

        <div class="detail-stat-cards">
          <div class="mini-stat-card">
            <div class="mini-stat-value" style="color:var(--star-color);">★ ${repo.stars.toLocaleString()}</div>
            <div class="mini-stat-label">GitHub Stars</div>
          </div>
          <div class="mini-stat-card">
            <div class="mini-stat-value" style="color:var(--accent-secondary);">⑂ ${repo.forks.toLocaleString()}</div>
            <div class="mini-stat-label">Forks</div>
          </div>
          <div class="mini-stat-card">
            <div class="mini-stat-value">${repo.open_issues.toLocaleString()}</div>
            <div class="mini-stat-label">Open Issues</div>
          </div>
          <div class="mini-stat-card">
            <div class="mini-stat-value">${formatRelativeDate(repo.pushed_at || repo.updated_at)}</div>
            <div class="mini-stat-label">Last Updated</div>
          </div>
        </div>
      </section>

      <div class="detail-columns">
        <section class="panel-card">
          <div class="panel-title">
            <span>Visual Project Summary</span>
            <button type="button" class="regen-inline-btn" id="detail-regen-btn">↻ Refresh Summary</button>
          </div>

          <div style="display:flex;flex-direction:column;gap:13px;">
            <div class="visual-hero-summary">
              <div class="visual-eyebrow"><span>✦ Overview</span></div>
              <p style="font-size:0.95rem;color:var(--text-primary);line-height:1.55;">${escapeHtml(s.project_explanation || "")}</p>
            </div>

            <div class="insight-grid">
              <div class="insight-box">
                <div class="insight-label">🎯 Purpose &amp; Problem Solved</div>
                <div class="insight-text" style="-webkit-line-clamp:unset;">${escapeHtml(s.problem_solved || "")}</div>
              </div>
              <div class="insight-box">
                <div class="insight-label">⚙️ What It Actually Does</div>
                <div class="insight-text" style="-webkit-line-clamp:unset;">${escapeHtml(s.what_it_does || "")}</div>
              </div>
            </div>

            <div>
              <div class="insight-label" style="margin-bottom:8px;">⚡ Key Features</div>
              <div class="features-visual-grid">
                ${(s.main_features || [])
                  .map(
                    (f, idx) => `
                    <div class="feature-visual-chip">
                      <span class="feature-icon-badge">${idx + 1}</span>
                      <span style="-webkit-line-clamp:unset;">${escapeHtml(f)}</span>
                    </div>
                  `
                  )
                  .join("")}
              </div>
            </div>

            <div class="insight-box">
              <div class="insight-label">👥 Who Should Use It</div>
              <div class="insight-text" style="-webkit-line-clamp:unset;">${escapeHtml(s.target_audience || "")}</div>
            </div>
          </div>
        </section>

        <div style="display:flex;flex-direction:column;gap:20px;">
          <section class="panel-card">
            <div class="panel-title"><span>Languages &amp; Tech Stack</span></div>
            ${renderLanguageBreakdown(repo.languages)}
            ${
              s.technologies && s.technologies.length
                ? `<div style="margin-top:16px;">
                    <div class="insight-label" style="margin-bottom:8px;">Detected Stack</div>
                    <div class="pill-row">
                      ${s.technologies.map((t) => `<span class="lang-pill">${escapeHtml(t)}</span>`).join("")}
                    </div>
                   </div>`
                : ""
            }
          </section>

          <section class="panel-card">
            <div class="panel-title">
              <span>Top Contributors</span>
              ${repo.contributors_count ? `<span style="font-size:0.78rem;color:var(--text-muted);">${repo.contributors_count.toLocaleString()} total</span>` : ""}
            </div>
            ${
              repo.contributors && repo.contributors.length
                ? `<div style="display:flex;flex-direction:column;gap:9px;">
                    ${repo.contributors
                      .map(
                        (c) => `
                        <a href="${escapeHtml(safeExternalUrl(c.html_url, ghUrl))}" target="_blank" rel="noopener noreferrer" style="display:flex;align-items:center;justify-content:space-between;padding:6px 9px;border-radius:8px;background:var(--bg-soft-box);">
                          <span style="display:inline-flex;align-items:center;gap:10px;">
                            <img src="${escapeHtml(safeExternalUrl(c.avatar_url, ""))}" alt="${escapeHtml(c.login)}" style="width:26px;height:26px;border-radius:50%;" />
                            <span style="font-family:var(--font-mono);font-size:0.83rem;">@${escapeHtml(c.login)}</span>
                          </span>
                          <span style="font-size:0.75rem;color:var(--text-muted);">${c.contributions.toLocaleString()} commits</span>
                        </a>
                      `
                      )
                      .join("")}
                   </div>`
                : `<p style="color:var(--text-muted);font-size:0.85rem;">Contributor breakdown unavailable.</p>`
            }
          </section>
        </div>
      </div>

      <section class="panel-card">
        <div class="panel-title">
          <span>Project Documentation (README)</span>
          <a class="btn btn-secondary" href="${escapeHtml(ghUrl)}" target="_blank" rel="noopener noreferrer">
            Original Repository on GitHub ↗
          </a>
        </div>
        ${renderSafeMarkdown(repo.readme_content, repo.full_name, repo.default_branch)}
      </section>
    `;

    document.getElementById("detail-regen-btn")?.addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      btn.textContent = "Refreshing...";
      btn.disabled = true;
      try {
        const [owner, name] = repo.full_name.split("/");
        repo.summary = await apiRequest(
          `/api/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(name)}/summary`,
          { method: "POST" }
        );
        renderDetail(repo);
        showToast("Summary refreshed");
      } catch (err) {
        btn.textContent = "↻ Refresh Summary";
        btn.disabled = false;
        showToast(err.message);
      }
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
