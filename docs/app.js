(() => {
  const STORAGE_KEYS = {
    profile: "dailyEventRadar.profile.v1",
    done: "dailyEventRadar.done.v1",
    saved: "dailyEventRadar.saved.v1",
    dismissed: "dailyEventRadar.dismissed.v1",
    theme: "dailyEventRadar.theme.v1",
  };

  const state = {
    edition: null,
    editionsIndex: [],
    activeTab: "window", // "window" | "realtime"
    category: "all",
    onlyGuaranteed: false,
    onlyNonLottery: false,
    onlyUltra: false,
    onlyDirectForm: false,
    onlyClosingSoon: false,
    onlySaved: false,
    hideDone: false,
    search: "",
    sort: "guaranteed",
    doneMap: loadJSON(STORAGE_KEYS.done, {}),
    savedMap: loadJSON(STORAGE_KEYS.saved, {}),
    dismissedMap: loadJSON(STORAGE_KEYS.dismissed, {}),
    profile: loadJSON(STORAGE_KEYS.profile, {
      name: "",
      phone: "",
      email: "",
      comment: "유익한 정보 감사합니다! 앞으로도 좋은 활동 응원합니다.",
      autoCopyPhone: true,
    }),
  };

  const $ = (id) => document.getElementById(id);

  function loadJSON(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function saveJSON(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      showToast("브라우저 저장 공간에 기록할 수 없습니다.");
    }
  }

  let toastTimer = null;
  function showToast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2200);
  }

  async function copyText(text, label) {
    if (!text) {
      showToast(`${label} 정보가 비어 있어요. 먼저 [⚙️ 내 응모 정보]를 입력해 주세요!`);
      openProfileModal();
      return false;
    }
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
      }
      showToast(`📋 ${label} 복사 완료: ${text.length > 22 ? text.slice(0, 22) + "..." : text}`);
      return true;
    } catch {
      showToast("클립보드 복사에 실패했습니다.");
      return false;
    }
  }

  function getProfileField(field) {
    const p = state.profile;
    if (field === "name") return { val: (p.name || "").trim(), label: "이름" };
    if (field === "phone") return { val: (p.phone || "").trim(), label: "전화번호" };
    if (field === "phoneDigits") {
      return { val: (p.phone || "").replace(/\D/g, ""), label: "전화번호(숫자만)" };
    }
    if (field === "email") return { val: (p.email || "").trim(), label: "이메일" };
    if (field === "comment") return { val: (p.comment || "").trim(), label: "소감문구" };
    return { val: "", label: "" };
  }

  function updateDockHint() {
    const p = state.profile;
    const hint = $("dockProfileHint");
    if (p.name || p.phone) {
      const maskedPhone = p.phone ? p.phone.replace(/(\d{3})-?(\d{3,4})-?(\d{4})/, "$1-****-$3") : "번호미입력";
      hint.textContent = `${p.name || "이름미입력"} · ${maskedPhone}`;
    } else {
      hint.textContent = "설정하면 1초 복사 가능";
    }
  }

  function initTheme() {
    const saved = localStorage.getItem(STORAGE_KEYS.theme);
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    const theme = saved || (prefersDark ? "dark" : "light");
    applyTheme(theme);
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    $("themeToggle").textContent = theme === "dark" ? "☀️" : "🌙";
    localStorage.setItem(STORAGE_KEYS.theme, theme);
  }

  function currentEventsList() {
    if (!state.edition) return [];
    return state.activeTab === "realtime"
      ? (state.edition.after_cutoff_events || [])
      : (state.edition.events || []);
  }

  function updateHeaderAndStats() {
    if (!state.edition) return;
    const ed = state.edition;
    $("windowDisplay").textContent = ed.window?.display || "";
    $("updatedDisplay").textContent = `업데이트: ${ed.generated_display || ""}`;

    const winEvents = ed.events || [];
    const rtEvents = ed.after_cutoff_events || [];
    $("tabWindowCount").textContent = String(winEvents.length);
    $("tabRealtimeCount").textContent = String(rtEvents.length);
    $("tabRealtime").classList.toggle("hidden", rtEvents.length === 0);

    const activeEvents = currentEventsList();
    const total = activeEvents.length;
    const guaranteedCount = activeEvents.filter((e) => e.reward_type === "guaranteed").length;
    const firstComeCount = activeEvents.filter((e) => e.reward_type === "first_come").length;
    const ultra = activeEvents.filter((e) => e.simplicity_tier === "ultra_simple").length;
    const withForms = activeEvents.filter((e) => e.has_direct_form).length;
    const doneToday = activeEvents.filter((e) => Boolean(state.doneMap[e.id])).length;
    const totalDoneAllTime = Object.keys(state.doneMap).length;

    $("statGuaranteed").textContent = String(guaranteedCount + firstComeCount);
    $("statGuaranteedSub").textContent = `전원확정 ${guaranteedCount} · 선착순 ${firstComeCount}`;
    $("statUltra").textContent = String(ultra);
    $("statTotalSub").textContent = `전체 ${total}건 중 초간단`;
    $("statForms").textContent = String(withForms);
    $("statDone").textContent = `${doneToday} / ${total}`;
    $("statMonthly").textContent = `누적 ${totalDoneAllTime}건`;
    const pct = total > 0 ? Math.round((doneToday / total) * 100) : 0;
    $("doneProgressBar").style.width = `${pct}%`;
  }

  function getFilteredEvents() {
    const list = currentEventsList();
    const q = state.search.trim().toLowerCase();

    const filtered = list.filter((ev) => {
      if (state.dismissedMap[ev.id]) return false;
      if (state.category !== "all" && !(ev.categories || []).includes(state.category)) return false;
      if (state.onlyGuaranteed && ev.reward_type !== "guaranteed") return false;
      if (state.onlyNonLottery && ev.reward_type !== "guaranteed" && ev.reward_type !== "first_come") return false;
      if (state.onlyUltra && ev.simplicity_tier !== "ultra_simple") return false;
      if (state.onlyDirectForm && !ev.has_direct_form) return false;
      if (state.onlyClosingSoon && !(ev.days_left >= 0 && ev.days_left <= 2)) return false;
      if (state.onlySaved && !state.savedMap[ev.id]) return false;
      if (state.hideDone && state.doneMap[ev.id]) return false;
      if (q) {
        const hay = [
          ev.title,
          ev.summary,
          ev.source_name,
          ev.reward_label,
          ...(ev.prizes || []),
          ...(ev.required_info || []),
        ]
          .join(" ")
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const sorted = [...filtered];
    if (state.sort === "latest") {
      sorted.sort((a, b) => (b.published_at || "").localeCompare(a.published_at || ""));
    } else if (state.sort === "deadline") {
      sorted.sort((a, b) => (a.days_left ?? 99) - (b.days_left ?? 99) || (b.reward_rank ?? 1) - (a.reward_rank ?? 1) || b.simplicity_score - a.simplicity_score);
    } else if (state.sort === "recommended") {
      sorted.sort(
        (a, b) =>
          (b.simplicity_score - a.simplicity_score) ||
          ((b.reward_rank ?? 1) - (a.reward_rank ?? 1)) ||
          (Number(b.has_direct_form) - Number(a.has_direct_form)) ||
          (b.published_at || "").localeCompare(a.published_at || "")
      );
    } else {
      // guaranteed-first (default): guaranteed (3) > first_come (2) > lottery (1), then simplicity score
      sorted.sort(
        (a, b) =>
          ((b.reward_rank ?? 1) - (a.reward_rank ?? 1)) ||
          (b.simplicity_score - a.simplicity_score) ||
          (Number(b.has_direct_form) - Number(a.has_direct_form)) ||
          (b.published_at || "").localeCompare(a.published_at || "")
      );
    }
    return sorted;
  }

  function escapeHTML(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderEvents() {
    updateHeaderAndStats();
    const container = $("eventList");
    const allInTab = currentEventsList();
    const dismissedInTab = allInTab.filter((e) => state.dismissedMap[e.id]).length;
    const restoreBtn = $("restoreDismissedBtn");
    if (dismissedInTab > 0) {
      restoreBtn.textContent = `숨긴 이벤트 ${dismissedInTab}건 복구`;
      restoreBtn.classList.remove("hidden");
    } else {
      restoreBtn.classList.add("hidden");
    }

    const events = getFilteredEvents();
    $("visibleCountText").textContent = `총 ${allInTab.length}건 중 ${events.length}건 표시`;

    if (events.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">🔍</div>
          <h2>조건에 맞는 이벤트가 없습니다</h2>
          <p>필터를 조금 완화하거나 상단의 다른 날짜/구간 탭을 확인해 보세요.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = events
      .map((ev) => {
        const isDone = Boolean(state.doneMap[ev.id]);
        const isSaved = Boolean(state.savedMap[ev.id]);
        const rewardType = ev.reward_type || "lottery";
        const rewardBadgeClass =
          rewardType === "guaranteed"
            ? "badge-guaranteed"
            : rewardType === "first_come"
              ? "badge-first-come"
              : "badge-lottery";
        const rewardLabel =
          ev.reward_label ||
          (rewardType === "guaranteed"
            ? "💯 확정 지급 (전원/100%)"
            : rewardType === "first_come"
              ? "🏃 선착순 지급"
              : "🎲 추첨 지급");
        const rewardCardClass =
          rewardType === "guaranteed"
            ? "is-guaranteed"
            : rewardType === "first_come"
              ? "is-first-come"
              : "";
        const tierClass =
          ev.simplicity_tier === "ultra_simple"
            ? "badge-ultra"
            : ev.simplicity_tier === "simple"
              ? "badge-simple"
              : "badge-check";
        const deadlineClass = ev.days_left <= 1 ? "badge-urgent" : "badge-deadline";

        const prizesHTML = (ev.prizes || [])
          .map((p) => `<span class="prize-chip">🎁 ${escapeHTML(p)}</span>`)
          .join("");

        const winnerHTML = ev.winner_count
          ? `<span class="winner-chip">👥 ${escapeHTML(ev.winner_count)}</span>`
          : "";

        const reqHTML = (ev.required_info || [])
          .map((r) => `<span class="req-chip">${escapeHTML(r)}</span>`)
          .join("");

        const warnHTML = (ev.warnings || [])
          .map((w) => `<span class="warn-chip">⚠️ ${escapeHTML(w)}</span>`)
          .join("");

        const quizHTML = ev.quiz_hint
          ? `<div class="quiz-hint">💡 힌트: ${escapeHTML(ev.quiz_hint)}</div>`
          : "";

        const forms = ev.direct_form_urls || [];
        let formsHTML = "";
        if (forms.length > 1) {
          formsHTML = `<div class="direct-forms-list">${forms
            .slice(0, 6)
            .map(
              (u, idx) =>
                `<a class="form-jump-btn js-participate" href="${escapeHTML(u)}" target="_blank" rel="noopener noreferrer">🚀 바로 폼 #${idx + 1}</a>`
            )
            .join("")}</div>`;
        }

        const primaryBtnLabel =
          forms.length === 1 && !ev.is_roundup
            ? "🚀 바로 응모 폼 열기"
            : forms.length > 1
              ? "📄 모음글 전체 보기"
              : "🔗 이벤트 공고 열기";

        const secondaryLinkHTML =
          forms.length === 1 && !ev.is_roundup && ev.primary_url !== ev.source_url
            ? `<a class="btn-secondary" href="${escapeHTML(ev.source_url)}" target="_blank" rel="noopener noreferrer">안내글</a>`
            : "";

        return `
          <article class="event-card ${rewardCardClass} ${isDone ? "is-done" : ""}" data-id="${escapeHTML(ev.id)}">
            <div class="card-top">
              <div class="badge-row">
                <span class="badge ${rewardBadgeClass}">${escapeHTML(rewardLabel)}</span>
                <span class="badge ${tierClass}">${escapeHTML(ev.simplicity_label)}</span>
                <span class="badge ${deadlineClass}">⏰ ${escapeHTML(ev.deadline)}</span>
                ${ev.is_roundup ? '<span class="badge badge-roundup">📦 다중 모음글</span>' : ""}
              </div>
              <span class="posted-time">공고 ${escapeHTML(ev.published_display)}</span>
            </div>

            <h3 class="card-title">
              <a class="js-participate" href="${escapeHTML(ev.primary_url)}" target="_blank" rel="noopener noreferrer">
                ${escapeHTML(ev.title)}
              </a>
            </h3>

            <p class="card-summary">${escapeHTML(ev.summary)}</p>

            <div class="prize-row">
              ${prizesHTML}
              ${winnerHTML}
            </div>

            <div class="info-row">
              ${reqHTML}
              ${warnHTML}
            </div>

            ${quizHTML}
            ${formsHTML}

            <div class="card-source">출처: ${escapeHTML(ev.source_name)} · 간편점수 ${ev.simplicity_score}점</div>

            <div class="card-actions">
              <div class="card-actions-left">
                <a class="btn-primary js-participate" href="${escapeHTML(ev.primary_url)}" target="_blank" rel="noopener noreferrer">
                  ${primaryBtnLabel}
                </a>
                ${secondaryLinkHTML}
              </div>
              <div class="card-actions-right">
                <button class="mini-btn js-card-copy" data-copy="phone" type="button" title="전화번호 복사">📋 번호</button>
                <button class="mini-btn js-toggle-done ${isDone ? "active-done" : ""}" data-id="${escapeHTML(ev.id)}" type="button">
                  ${isDone ? "✅ 완료됨" : "응모 체크"}
                </button>
                <button class="mini-btn js-toggle-save ${isSaved ? "active-saved" : ""}" data-id="${escapeHTML(ev.id)}" type="button" title="즐겨찾기">
                  ${isSaved ? "⭐" : "☆"}
                </button>
                <button class="mini-btn js-dismiss" data-id="${escapeHTML(ev.id)}" type="button" title="목록에서 숨기기">✕</button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  }

  async function loadEdition(fileUrl) {
    try {
      const res = await fetch(`${fileUrl}?t=${Date.now()}`, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      state.edition = await res.json();
      // Default to strict 07:00~06:59 briefing; if empty and realtime has events, stay on window but make realtime obvious
      state.activeTab = "window";
      $("tabWindow").classList.add("active");
      $("tabRealtime").classList.remove("active");
      renderEvents();
    } catch (err) {
      $("eventList").innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">⚠️</div>
          <h2>데이터를 불러오지 못했습니다</h2>
          <p>${escapeHTML(err.message)} — 아직 첫 수집이 완료되지 않았거나 로컬 파일(file://)로 직접 열었을 수 있습니다.</p>
        </div>
      `;
    }
  }

  async function bootstrap() {
    initTheme();
    updateDockHint();

    try {
      const res = await fetch(`data/index.json?t=${Date.now()}`, { cache: "no-store" });
      if (res.ok) {
        const idx = await res.json();
        state.editionsIndex = idx.editions || [];
        const sel = $("editionSelect");
        sel.innerHTML = state.editionsIndex
          .map(
            (ed) =>
              `<option value="${escapeHTML(ed.file)}">${escapeHTML(ed.date)} (${ed.total}건)</option>`
          )
          .join("");
        if (state.editionsIndex.length > 0) {
          await loadEdition(state.editionsIndex[0].file);
          return;
        }
      }
    } catch {
      // fallback to latest.json
    }
    await loadEdition("data/latest.json");
  }

  function openProfileModal() {
    const p = state.profile;
    $("profName").value = p.name || "";
    $("profPhone").value = p.phone || "";
    $("profEmail").value = p.email || "";
    $("profComment").value = p.comment || "";
    $("profAutoCopyPhone").checked = Boolean(p.autoCopyPhone);
    $("profileDialog").showModal();
  }

  function bindEvents() {
    $("themeToggle").addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme");
      applyTheme(cur === "dark" ? "light" : "dark");
    });

    $("editionSelect").addEventListener("change", (e) => {
      loadEdition(e.target.value);
    });

    $("tabWindow").addEventListener("click", () => {
      state.activeTab = "window";
      $("tabWindow").classList.add("active");
      $("tabWindow").setAttribute("aria-selected", "true");
      $("tabRealtime").classList.remove("active");
      $("tabRealtime").setAttribute("aria-selected", "false");
      renderEvents();
    });

    $("tabRealtime").addEventListener("click", () => {
      state.activeTab = "realtime";
      $("tabRealtime").classList.add("active");
      $("tabRealtime").setAttribute("aria-selected", "true");
      $("tabWindow").classList.remove("active");
      $("tabWindow").setAttribute("aria-selected", "false");
      renderEvents();
    });

    document.querySelectorAll(".cat-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".cat-chip").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.category = btn.dataset.cat;
        renderEvents();
      });
    });

    $("onlyGuaranteed").addEventListener("change", (e) => {
      state.onlyGuaranteed = e.target.checked;
      renderEvents();
    });
    $("onlyNonLottery").addEventListener("change", (e) => {
      state.onlyNonLottery = e.target.checked;
      renderEvents();
    });
    $("onlyUltra").addEventListener("change", (e) => {
      state.onlyUltra = e.target.checked;
      renderEvents();
    });
    $("onlyDirectForm").addEventListener("change", (e) => {
      state.onlyDirectForm = e.target.checked;
      renderEvents();
    });
    $("onlyClosingSoon").addEventListener("change", (e) => {
      state.onlyClosingSoon = e.target.checked;
      renderEvents();
    });
    $("onlySaved").addEventListener("change", (e) => {
      state.onlySaved = e.target.checked;
      renderEvents();
    });
    $("hideDone").addEventListener("change", (e) => {
      state.hideDone = e.target.checked;
      renderEvents();
    });
    $("searchInput").addEventListener("input", (e) => {
      state.search = e.target.value;
      renderEvents();
    });
    $("sortSelect").addEventListener("change", (e) => {
      state.sort = e.target.value;
      renderEvents();
    });

    $("restoreDismissedBtn").addEventListener("click", () => {
      currentEventsList().forEach((ev) => delete state.dismissedMap[ev.id]);
      saveJSON(STORAGE_KEYS.dismissed, state.dismissedMap);
      showToast("숨긴 이벤트를 모두 복구했습니다.");
      renderEvents();
    });

    // Event card delegation
    $("eventList").addEventListener("click", (e) => {
      const doneBtn = e.target.closest(".js-toggle-done");
      if (doneBtn) {
        const id = doneBtn.dataset.id;
        if (state.doneMap[id]) {
          delete state.doneMap[id];
          showToast("응모 완료 체크를 해제했습니다.");
        } else {
          state.doneMap[id] = new Date().toISOString();
          showToast("✅ 응모 완료! 당첨을 응원합니다!");
        }
        saveJSON(STORAGE_KEYS.done, state.doneMap);
        renderEvents();
        return;
      }

      const saveBtn = e.target.closest(".js-toggle-save");
      if (saveBtn) {
        const id = saveBtn.dataset.id;
        if (state.savedMap[id]) {
          delete state.savedMap[id];
        } else {
          state.savedMap[id] = true;
          showToast("⭐ 즐겨찾기에 저장했습니다.");
        }
        saveJSON(STORAGE_KEYS.saved, state.savedMap);
        renderEvents();
        return;
      }

      const dismissBtn = e.target.closest(".js-dismiss");
      if (dismissBtn) {
        const id = dismissBtn.dataset.id;
        state.dismissedMap[id] = true;
        saveJSON(STORAGE_KEYS.dismissed, state.dismissedMap);
        showToast("해당 이벤트를 목록에서 숨겼습니다.");
        renderEvents();
        return;
      }

      const copyBtn = e.target.closest(".js-card-copy");
      if (copyBtn) {
        const { val, label } = getProfileField(copyBtn.dataset.copy);
        copyText(val, label);
        return;
      }

      const partLink = e.target.closest(".js-participate");
      if (partLink && state.profile.autoCopyPhone && state.profile.phone) {
        const { val, label } = getProfileField("phone");
        copyText(val, `${label} (자동복사)`);
      }
    });

    // Sticky copy dock
    document.querySelectorAll(".copy-pill[data-copy]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const { val, label } = getProfileField(btn.dataset.copy);
        copyText(val, label);
      });
    });

    // Profile modal
    $("openProfileBtn").addEventListener("click", openProfileModal);
    $("dockConfigBtn").addEventListener("click", openProfileModal);
    $("closeProfileBtn").addEventListener("click", () => $("profileDialog").close());
    $("cancelProfileBtn").addEventListener("click", () => $("profileDialog").close());

    $("profileForm").addEventListener("submit", (e) => {
      e.preventDefault();
      state.profile = {
        name: $("profName").value.trim(),
        phone: $("profPhone").value.trim(),
        email: $("profEmail").value.trim(),
        comment: $("profComment").value.trim(),
        autoCopyPhone: $("profAutoCopyPhone").checked,
      };
      saveJSON(STORAGE_KEYS.profile, state.profile);
      updateDockHint();
      $("profileDialog").close();
      showToast("🔒 내 응모 정보를 브라우저 로컬에 저장했습니다.");
    });

    $("clearProfileBtn").addEventListener("click", () => {
      state.profile = { name: "", phone: "", email: "", comment: "", autoCopyPhone: true };
      saveJSON(STORAGE_KEYS.profile, state.profile);
      updateDockHint();
      $("profileDialog").close();
      showToast("저장된 응모 정보를 삭제했습니다.");
    });
  }

  bindEvents();
  bootstrap();
})();
