(() => {
  if (window.__MIHOMO_SUB_UI_LOADED__) return;
  window.__MIHOMO_SUB_UI_LOADED__ = true;

  const SESSION_SECRET_KEY = "__mihomo_sub_ui_secret__";
  const SIDEBAR_ITEM_ID = "mihomo-sub-nav-item";
  const HEADER_BTN_ID = "mihomo-sub-header-btn";

  const SUB_ICON_SVG = `
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"
      class="h-5 w-5 shrink-0">
      <path d="M4 11a9 9 0 0 1 9 9" />
      <path d="M4 4a16 16 0 0 1 16 16" />
      <circle cx="5" cy="19" r="1" />
    </svg>`;

  const SUB_ICON_SM_SVG = `
    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
      <path d="M4 11a9 9 0 0 1 9 9" />
      <path d="M4 4a16 16 0 0 1 16 16" />
      <circle cx="5" cy="19" r="1" />
    </svg>`;

  function readMetaCubeSecret() {
    try {
      const selectedId = localStorage.getItem("selectedEndpoint");
      const rawList = localStorage.getItem("endpointList");
      if (rawList) {
        const list = JSON.parse(rawList);
        if (Array.isArray(list)) {
          const active = list.find((item) => item && item.id === selectedId);
          if (active && active.secret) return String(active.secret);
          const sameOrigin = list.find(
            (item) =>
              item &&
              item.secret &&
              typeof item.url === "string" &&
              item.url.replace(/\/+$/, "") === window.location.origin
          );
          if (sameOrigin) return String(sameOrigin.secret);
          const firstWithSecret = list.find((item) => item && item.secret);
          if (firstWithSecret) return String(firstWithSecret.secret);
        }
      }
    } catch (_) {}
    try {
      const cached = sessionStorage.getItem(SESSION_SECRET_KEY);
      if (cached) return cached;
    } catch (_) {}
    return "";
  }

  function detectDarkTheme() {
    try {
      const bg = getComputedStyle(document.body).backgroundColor || "";
      const m = bg.match(/\d+/g);
      if (m && m.length >= 3) {
        const lum = 0.299 * +m[0] + 0.587 * +m[1] + 0.114 * +m[2];
        return lum < 128;
      }
    } catch (_) {}
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function init() {
    // 创建 Shadow DOM 承载弹窗，避免与 MetaCubeXD 样式冲突
    const host = document.createElement("div");
    host.id = "mihomo-sub-ui-host";
    document.body.appendChild(host);
    const shadow = host.attachShadow({ mode: "open" });

    shadow.innerHTML = `
      <style>
        :host {
          all: initial;
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
        }
        * { box-sizing: border-box; }
        .root {
          --bg: #ffffff;
          --bg-soft: #f3f4f6;
          --bg-card: #f9fafb;
          --text: #111827;
          --muted: #6b7280;
          --border: #e5e7eb;
          --primary: #2563eb;
          --primary-hover: #1d4ed8;
          --primary-soft: rgba(37, 99, 235, 0.1);
          --danger: #dc2626;
          --danger-bg: #fef2f2;
          --success: #16a34a;
          --success-bg: #f0fdf4;
          --shadow: 0 12px 36px rgba(0, 0, 0, 0.2);
        }
        .root.dark {
          --bg: #1f242d;
          --bg-soft: #2a303c;
          --bg-card: #252b36;
          --text: #f3f4f6;
          --muted: #9ca3af;
          --border: #374151;
          --primary: #3b82f6;
          --primary-hover: #2563eb;
          --primary-soft: rgba(59, 130, 246, 0.15);
          --danger: #f87171;
          --danger-bg: rgba(220, 38, 38, 0.15);
          --success: #4ade80;
          --success-bg: rgba(22, 163, 74, 0.15);
          --shadow: 0 14px 40px rgba(0, 0, 0, 0.55);
        }
        .backdrop {
          position: fixed;
          inset: 0;
          z-index: 99999;
          background: rgba(0, 0, 0, 0.52);
          backdrop-filter: blur(3px);
          display: none;
          align-items: center;
          justify-content: center;
          padding: 16px;
        }
        .backdrop.open { display: flex; }
        .modal {
          width: 100%;
          max-width: 600px;
          max-height: 88vh;
          display: flex;
          flex-direction: column;
          background: var(--bg);
          color: var(--text);
          border: 1px solid var(--border);
          border-radius: 14px;
          box-shadow: var(--shadow);
          overflow: hidden;
          font-size: 14px;
        }
        .modal-header {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          padding: 15px 20px;
          border-bottom: 1px solid var(--border);
          flex-shrink: 0;
        }
        .header-left {
          display: flex;
          align-items: center;
          gap: 10px;
          min-width: 0;
        }
        .modal-title {
          font-size: 16px;
          font-weight: 700;
          white-space: nowrap;
        }
        .active-pill {
          font-size: 12px;
          font-weight: 600;
          padding: 3px 9px;
          border-radius: 999px;
          background: var(--primary-soft);
          color: var(--primary);
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        .close-btn {
          border: none;
          background: transparent;
          color: var(--muted);
          font-size: 22px;
          line-height: 1;
          cursor: pointer;
          padding: 2px 6px;
          border-radius: 6px;
        }
        .close-btn:hover { background: var(--bg-soft); color: var(--text); }
        .modal-body {
          padding: 16px 20px;
          overflow-y: auto;
          display: flex;
          flex-direction: column;
          gap: 14px;
          flex: 1;
        }
        .toolbar {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 10px;
        }
        .toolbar-left {
          display: flex;
          align-items: center;
          gap: 8px;
          flex: 1;
          min-width: 190px;
        }
        .toolbar-label {
          font-size: 12.5px;
          color: var(--muted);
          white-space: nowrap;
        }
        .toolbar-actions {
          display: flex;
          align-items: center;
          gap: 8px;
        }
        .select, .input {
          padding: 8px 10px;
          border: 1px solid var(--border);
          border-radius: 8px;
          background: var(--bg-soft);
          color: var(--text);
          font-size: 13px;
          outline: none;
        }
        .select { max-width: 220px; }
        .input { width: 100%; }
        .input:focus, .select:focus { border-color: var(--primary); }
        .panel {
          padding: 14px;
          border-radius: 10px;
          background: var(--bg-card);
          border: 1px solid var(--border);
          display: flex;
          flex-direction: column;
          gap: 10px;
        }
        .panel-title {
          font-size: 13.5px;
          font-weight: 700;
        }
        .field {
          display: flex;
          flex-direction: column;
          gap: 5px;
        }
        .label {
          font-size: 12.5px;
          font-weight: 600;
          color: var(--text);
        }
        .hint {
          font-size: 11.5px;
          color: var(--muted);
        }
        .row {
          display: flex;
          align-items: center;
          gap: 8px;
        }
        .row-end {
          display: flex;
          align-items: center;
          justify-content: flex-end;
          gap: 8px;
          flex-wrap: wrap;
        }
        .sub-list {
          display: flex;
          flex-direction: column;
          gap: 9px;
        }
        .empty-box {
          text-align: center;
          padding: 24px 12px;
          color: var(--muted);
          font-size: 13px;
          border: 1px dashed var(--border);
          border-radius: 10px;
        }
        .sub-card {
          border: 1px solid var(--border);
          border-radius: 10px;
          background: var(--bg-card);
          padding: 12px 14px;
          transition: border-color 0.15s ease;
        }
        .sub-card.active {
          border-color: var(--primary);
          box-shadow: 0 0 0 1px var(--primary-soft);
        }
        .sub-main {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          flex-wrap: wrap;
        }
        .sub-info {
          min-width: 0;
          flex: 1;
          display: flex;
          flex-direction: column;
          gap: 4px;
        }
        .sub-title-row {
          display: flex;
          align-items: center;
          gap: 8px;
          min-width: 0;
        }
        .sub-name {
          font-weight: 700;
          font-size: 14px;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        .badge-active {
          font-size: 11px;
          font-weight: 700;
          padding: 2px 7px;
          border-radius: 999px;
          background: var(--success-bg);
          color: var(--success);
          flex-shrink: 0;
        }
        .sub-meta {
          font-size: 12px;
          color: var(--muted);
        }
        .sub-actions {
          display: flex;
          align-items: center;
          gap: 6px;
          flex-shrink: 0;
        }
        .edit-box {
          margin-top: 12px;
          padding-top: 12px;
          border-top: 1px solid var(--border);
          display: flex;
          flex-direction: column;
          gap: 9px;
        }
        .btn {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 5px;
          padding: 7px 13px;
          border-radius: 8px;
          border: 1px solid var(--border);
          background: var(--bg-soft);
          color: var(--text);
          font-size: 12.5px;
          font-weight: 600;
          cursor: pointer;
          white-space: nowrap;
        }
        .btn:hover:not(:disabled) { filter: brightness(0.95); }
        .btn-sm { padding: 5px 10px; font-size: 12px; }
        .btn-primary {
          background: var(--primary);
          border-color: var(--primary);
          color: #ffffff;
        }
        .btn-primary:hover:not(:disabled) { background: var(--primary-hover); }
        .btn-danger {
          color: var(--danger);
          border-color: rgba(220, 38, 38, 0.3);
          background: transparent;
        }
        .btn-danger:hover:not(:disabled) { background: var(--danger-bg); }
        .btn:disabled { opacity: 0.55; cursor: not-allowed; }
        .alert {
          padding: 10px 12px;
          border-radius: 8px;
          font-size: 13px;
          line-height: 1.5;
          display: none;
          word-break: break-word;
        }
        .alert.show { display: block; }
        .alert.error {
          background: var(--danger-bg);
          color: var(--danger);
          border: 1px solid rgba(220, 38, 38, 0.25);
        }
        .alert.success {
          background: var(--success-bg);
          color: var(--success);
          border: 1px solid rgba(22, 163, 74, 0.25);
        }
        .alert.info {
          background: var(--primary-soft);
          color: var(--primary);
          border: 1px solid rgba(37, 99, 235, 0.25);
        }
        .log-box {
          display: none;
          max-height: 150px;
          overflow: auto;
          padding: 10px;
          border-radius: 8px;
          background: var(--bg-soft);
          border: 1px solid var(--border);
          font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
          font-size: 12px;
          white-space: pre-wrap;
          color: var(--muted);
          margin: 0;
        }
        .log-box.show { display: block; }
        .modal-footer {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 10px;
          padding: 12px 20px;
          border-top: 1px solid var(--border);
          flex-shrink: 0;
        }
        .footer-note {
          font-size: 11.5px;
          color: var(--muted);
        }
        .hidden { display: none !important; }
      </style>

      <div class="root" id="root">
        <div class="backdrop" id="backdrop">
          <div class="modal" role="dialog" aria-modal="true" aria-label="订阅管理">
            <div class="modal-header">
              <div class="header-left">
                <div class="modal-title">订阅管理</div>
                <span class="active-pill hidden" id="activePill"></span>
              </div>
              <button class="close-btn" id="closeBtn" type="button" aria-label="关闭">&times;</button>
            </div>

            <div class="modal-body">
              <div class="panel hidden" id="secretPanel">
                <div class="panel-title">验证面板密钥</div>
                <div class="row">
                  <input class="input" id="secretInput" type="password" placeholder="输入面板密钥（默认 proxy123）" />
                  <button class="btn btn-primary" id="verifyBtn" type="button">验证</button>
                </div>
              </div>

              <div class="toolbar">
                <div class="toolbar-left">
                  <span class="toolbar-label">拉取方式</span>
                  <select class="select" id="modeSelect">
                    <option value="auto" selected>自动（代理优先/直连回退）</option>
                    <option value="direct">仅直连</option>
                    <option value="proxy">仅通过代理 (7890)</option>
                  </select>
                </div>
                <div class="toolbar-actions">
                  <button class="btn" id="toggleAddBtn" type="button">+ 新增订阅</button>
                  <button class="btn btn-primary" id="refreshCurrentBtn" type="button">更新当前</button>
                </div>
              </div>

              <div class="panel hidden" id="addPanel">
                <div class="panel-title">新增订阅</div>
                <div class="field">
                  <label class="label" for="addNameInput">订阅名称</label>
                  <input class="input" id="addNameInput" type="text" maxlength="64" placeholder="例如：主力机场 / 备用节点" />
                </div>
                <div class="field">
                  <label class="label" for="addUrlInput">订阅链接</label>
                  <input class="input" id="addUrlInput" type="url" placeholder="粘贴 http(s):// 订阅链接（保存后不会明文回显）" autocomplete="off" spellcheck="false" />
                </div>
                <div class="row-end">
                  <button class="btn btn-sm" id="addCancelBtn" type="button">取消</button>
                  <button class="btn btn-sm" id="addSaveOnlyBtn" type="button">仅保存</button>
                  <button class="btn btn-sm btn-primary" id="addSaveApplyBtn" type="button">保存并切换</button>
                </div>
              </div>

              <div class="sub-list" id="subList"></div>

              <div class="alert" id="alertBox"></div>
              <pre class="log-box" id="logBox"></pre>
            </div>

            <div class="modal-footer">
              <div class="footer-note">订阅链接仅保存在服务端，页面不回显</div>
              <div class="row">
                <button class="btn hidden" id="reloadPageBtn" type="button">刷新面板</button>
                <button class="btn" id="cancelBtn" type="button">关闭</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    `;

    const $ = (id) => shadow.getElementById(id);
    const root = $("root");
    const backdrop = $("backdrop");
    const closeBtn = $("closeBtn");
    const cancelBtn = $("cancelBtn");
    const activePill = $("activePill");
    const secretPanel = $("secretPanel");
    const secretInput = $("secretInput");
    const verifyBtn = $("verifyBtn");
    const modeSelect = $("modeSelect");
    const toggleAddBtn = $("toggleAddBtn");
    const refreshCurrentBtn = $("refreshCurrentBtn");
    const addPanel = $("addPanel");
    const addNameInput = $("addNameInput");
    const addUrlInput = $("addUrlInput");
    const addCancelBtn = $("addCancelBtn");
    const addSaveOnlyBtn = $("addSaveOnlyBtn");
    const addSaveApplyBtn = $("addSaveApplyBtn");
    const subList = $("subList");
    const alertBox = $("alertBox");
    const logBox = $("logBox");
    const reloadPageBtn = $("reloadPageBtn");

    let manualSecret = "";
    let busy = false;
    let state = { active_id: "", active_name: "", proxy_count: null, items: [] };
    let editingId = null;

    function getSecret() {
      return manualSecret || readMetaCubeSecret();
    }

    function authHeaders() {
      const headers = { "Content-Type": "application/json" };
      const sec = getSecret();
      if (sec) headers["Authorization"] = `Bearer ${sec}`;
      return headers;
    }

    function showAlert(type, text) {
      alertBox.className = `alert show ${type}`;
      alertBox.textContent = text;
    }

    function clearAlert() {
      alertBox.className = "alert";
      alertBox.textContent = "";
    }

    function showLog(text) {
      if (text) {
        logBox.textContent = text;
        logBox.classList.add("show");
      } else {
        logBox.textContent = "";
        logBox.classList.remove("show");
      }
    }

    function setBusy(flag, msg) {
      busy = flag;
      toggleAddBtn.disabled = flag;
      refreshCurrentBtn.disabled = flag || !state.active_id;
      modeSelect.disabled = flag;
      addSaveOnlyBtn.disabled = flag;
      addSaveApplyBtn.disabled = flag;
      if (flag && msg) {
        showAlert("info", msg);
      }
      renderList();
    }

    function updateHeaderPill() {
      if (state.active_name) {
        const countTxt = state.proxy_count != null ? ` · ${state.proxy_count} 节点` : "";
        activePill.textContent = `${state.active_name}${countTxt}`;
        activePill.classList.remove("hidden");
      } else {
        activePill.classList.add("hidden");
      }
      refreshCurrentBtn.disabled = busy || !state.active_id;
    }

    function renderList() {
      updateHeaderPill();
      const items = state.items || [];
      if (!items.length) {
        subList.innerHTML = `<div class="empty-box">暂无订阅，点击右上角「+ 新增订阅」添加</div>`;
        return;
      }

      subList.innerHTML = items
        .map((item) => {
          const isActive = !!item.active;
          const isEditing = editingId === item.id;
          const metaParts = [];
          metaParts.push(item.proxy_count != null ? `${item.proxy_count} 个节点` : "尚未拉取");
          if (item.updated_at) metaParts.push(`更新于 ${item.updated_at}`);

          const actionsHtml = isActive
            ? `
              <button class="btn btn-sm btn-primary" data-action="apply" data-id="${escapeHtml(item.id)}" ${busy ? "disabled" : ""}>更新</button>
              <button class="btn btn-sm" data-action="edit" data-id="${escapeHtml(item.id)}" ${busy ? "disabled" : ""}>编辑</button>
            `
            : `
              <button class="btn btn-sm btn-primary" data-action="apply" data-id="${escapeHtml(item.id)}" ${busy ? "disabled" : ""}>切换</button>
              <button class="btn btn-sm" data-action="edit" data-id="${escapeHtml(item.id)}" ${busy ? "disabled" : ""}>编辑</button>
              <button class="btn btn-sm btn-danger" data-action="delete" data-id="${escapeHtml(item.id)}" ${busy ? "disabled" : ""}>删除</button>
            `;

          const editHtml = isEditing
            ? `
              <div class="edit-box" data-edit-id="${escapeHtml(item.id)}">
                <div class="field">
                  <label class="label">订阅名称</label>
                  <input class="input" data-field="name" type="text" maxlength="64" value="${escapeHtml(item.name)}" />
                </div>
                <div class="field">
                  <label class="label">更换订阅链接（可选）</label>
                  <input class="input" data-field="url" type="url" placeholder="留空则保持原订阅链接不变" autocomplete="off" spellcheck="false" />
                </div>
                <div class="row-end">
                  <button class="btn btn-sm" data-action="cancel-edit" type="button" ${busy ? "disabled" : ""}>取消</button>
                  <button class="btn btn-sm btn-primary" data-action="save-edit" data-id="${escapeHtml(item.id)}" type="button" ${busy ? "disabled" : ""}>保存</button>
                </div>
              </div>
            `
            : "";

          return `
            <div class="sub-card ${isActive ? "active" : ""}">
              <div class="sub-main">
                <div class="sub-info">
                  <div class="sub-title-row">
                    <span class="sub-name" title="${escapeHtml(item.name)}">${escapeHtml(item.name)}</span>
                    ${isActive ? `<span class="badge-active">使用中</span>` : ""}
                  </div>
                  <div class="sub-meta">${escapeHtml(metaParts.join(" · "))}</div>
                </div>
                <div class="sub-actions">${actionsHtml}</div>
              </div>
              ${editHtml}
            </div>
          `;
        })
        .join("");
    }

    async function apiFetch(url, options = {}) {
      const res = await fetch(url, {
        ...options,
        headers: authHeaders(),
      });
      if (res.status === 401) {
        secretPanel.classList.remove("hidden");
        showAlert("error", "需要验证面板密钥（与 MetaCubeXD 登录密钥一致）。");
        return { unauthorized: true, res, data: {} };
      }
      const data = await res.json().catch(() => ({}));
      return { unauthorized: false, res, data };
    }

    async function loadSubscriptions(preserveAlert = false) {
      if (!preserveAlert) clearAlert();
      try {
        const { unauthorized, res, data } = await apiFetch("/_sub/api/subscriptions", {
          method: "GET",
        });
        if (unauthorized) return;
        if (!res.ok) {
          showAlert("error", data.error || `获取订阅列表失败 (HTTP ${res.status})`);
          return;
        }
        secretPanel.classList.add("hidden");
        state = {
          active_id: data.active_id || "",
          active_name: data.active_name || "",
          proxy_count: data.proxy_count ?? null,
          items: Array.isArray(data.items) ? data.items : [],
        };
        renderList();
      } catch (err) {
        showAlert("error", `无法连接到订阅服务: ${err.message || err}`);
      }
    }

    async function applySubscription(subId) {
      if (busy) return;
      const target = state.items.find((x) => x.id === subId);
      const label = target ? target.name : "订阅";
      const isSwitch = subId !== state.active_id;
      showLog("");
      reloadPageBtn.classList.add("hidden");
      setBusy(true, isSwitch ? `正在切换并拉取「${label}」...` : `正在更新「${label}」...`);

      try {
        const { unauthorized, res, data } = await apiFetch(
          `/_sub/api/subscriptions/${encodeURIComponent(subId)}/apply`,
          {
            method: "POST",
            body: JSON.stringify({ use_proxy: modeSelect.value }),
          }
        );
        if (unauthorized) return;
        if (data.log) showLog(data.log);
        if (!res.ok || !data.ok) {
          showAlert("error", data.error || `操作失败 (HTTP ${res.status})`);
          return;
        }
        state = {
          active_id: data.active_id || "",
          active_name: data.active_name || "",
          proxy_count: data.proxy_count ?? null,
          items: Array.isArray(data.items) ? data.items : state.items,
        };
        editingId = null;
        showAlert(
          "success",
          `${isSwitch ? "已切换到" : "已更新"}「${state.active_name}」（${data.download_method || "网络"}），共 ${data.proxy_count ?? "?"} 个节点并完成热重载。`
        );
        reloadPageBtn.classList.remove("hidden");
      } catch (err) {
        showAlert("error", `请求异常: ${err.message || err}`);
      } finally {
        setBusy(false);
      }
    }

    async function addSubscription(activate) {
      if (busy) return;
      const name = addNameInput.value.trim();
      const url = addUrlInput.value.trim();
      if (!name) {
        showAlert("error", "请输入订阅名称");
        addNameInput.focus();
        return;
      }
      if (!url) {
        showAlert("error", "请输入订阅链接");
        addUrlInput.focus();
        return;
      }

      clearAlert();
      showLog("");
      reloadPageBtn.classList.add("hidden");
      setBusy(true, activate ? `正在添加并切换到「${name}」...` : `正在保存「${name}」...`);

      try {
        const { unauthorized, res, data } = await apiFetch("/_sub/api/subscriptions", {
          method: "POST",
          body: JSON.stringify({
            name,
            url,
            activate,
            use_proxy: modeSelect.value,
          }),
        });
        if (unauthorized) return;
        if (data.log) showLog(data.log);
        if (Array.isArray(data.items)) {
          state = {
            active_id: data.active_id || "",
            active_name: data.active_name || "",
            proxy_count: data.proxy_count ?? null,
            items: data.items,
          };
        }
        if (!res.ok || !data.ok) {
          if (data.saved) {
            addNameInput.value = "";
            addUrlInput.value = "";
            addPanel.classList.add("hidden");
            showAlert("error", `订阅「${name}」已保存，但拉取失败（原订阅未受影响）：${data.error || "未知错误"}`);
          } else {
            showAlert("error", data.error || `添加失败 (HTTP ${res.status})`);
          }
          return;
        }

        addNameInput.value = "";
        addUrlInput.value = "";
        addPanel.classList.add("hidden");
        if (activate) {
          showAlert(
            "success",
            `已添加并切换到「${state.active_name}」（${data.download_method || "网络"}），共 ${data.proxy_count ?? "?"} 个节点。`
          );
          reloadPageBtn.classList.remove("hidden");
        } else {
          showAlert("success", `已添加订阅「${name}」，可随时点击「切换」启用。`);
        }
      } catch (err) {
        showAlert("error", `请求异常: ${err.message || err}`);
      } finally {
        setBusy(false);
      }
    }

    async function saveEdit(subId, boxEl) {
      if (busy) return;
      const nameEl = boxEl.querySelector('[data-field="name"]');
      const urlEl = boxEl.querySelector('[data-field="url"]');
      const name = nameEl ? nameEl.value.trim() : "";
      const url = urlEl ? urlEl.value.trim() : "";
      if (!name) {
        showAlert("error", "订阅名称不能为空");
        return;
      }

      clearAlert();
      setBusy(true, "正在保存修改...");
      try {
        const body = { name };
        if (url) body.url = url;
        const { unauthorized, res, data } = await apiFetch(
          `/_sub/api/subscriptions/${encodeURIComponent(subId)}`,
          {
            method: "PATCH",
            body: JSON.stringify(body),
          }
        );
        if (unauthorized) return;
        if (!res.ok || !data.ok) {
          showAlert("error", data.error || `保存失败 (HTTP ${res.status})`);
          return;
        }
        state = {
          active_id: data.active_id || "",
          active_name: data.active_name || "",
          proxy_count: data.proxy_count ?? null,
          items: Array.isArray(data.items) ? data.items : state.items,
        };
        editingId = null;
        showAlert(
          "success",
          url ? `已更新「${name}」的名称与链接，点击「更新/切换」即可拉取新节点。` : `已重命名为「${name}」。`
        );
      } catch (err) {
        showAlert("error", `请求异常: ${err.message || err}`);
      } finally {
        setBusy(false);
      }
    }

    async function deleteSubscription(subId) {
      if (busy) return;
      const target = state.items.find((x) => x.id === subId);
      if (!target) return;
      if (!window.confirm(`确定要删除订阅「${target.name}」吗？`)) return;

      clearAlert();
      setBusy(true, `正在删除「${target.name}」...`);
      try {
        const { unauthorized, res, data } = await apiFetch(
          `/_sub/api/subscriptions/${encodeURIComponent(subId)}`,
          { method: "DELETE" }
        );
        if (unauthorized) return;
        if (!res.ok || !data.ok) {
          showAlert("error", data.error || `删除失败 (HTTP ${res.status})`);
          return;
        }
        state = {
          active_id: data.active_id || "",
          active_name: data.active_name || "",
          proxy_count: data.proxy_count ?? null,
          items: Array.isArray(data.items) ? data.items : state.items,
        };
        if (editingId === subId) editingId = null;
        showAlert("success", `已删除订阅「${target.name}」。`);
      } catch (err) {
        showAlert("error", `请求异常: ${err.message || err}`);
      } finally {
        setBusy(false);
      }
    }

    function openModal() {
      // 若在移动端抽屉打开时点击，自动收起抽屉
      const drawerToggle = document.getElementById("main-drawer");
      if (drawerToggle && drawerToggle.checked) drawerToggle.checked = false;

      root.classList.toggle("dark", detectDarkTheme());
      backdrop.classList.add("open");
      addPanel.classList.add("hidden");
      addNameInput.value = "";
      addUrlInput.value = "";
      editingId = null;
      reloadPageBtn.classList.add("hidden");
      showLog("");
      loadSubscriptions(false);
    }

    function closeModal() {
      if (busy) return;
      backdrop.classList.remove("open");
    }

    closeBtn.addEventListener("click", closeModal);
    cancelBtn.addEventListener("click", closeModal);
    let backdropPointerDown = false;
    backdrop.addEventListener("pointerdown", (e) => {
      backdropPointerDown = e.target === backdrop;
    });
    backdrop.addEventListener("pointerup", (e) => {
      if (backdropPointerDown && e.target === backdrop) closeModal();
      backdropPointerDown = false;
    });
    backdrop.addEventListener("pointercancel", () => {
      backdropPointerDown = false;
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && backdrop.classList.contains("open")) closeModal();
    });

    verifyBtn.addEventListener("click", () => {
      manualSecret = secretInput.value.trim();
      try {
        sessionStorage.setItem(SESSION_SECRET_KEY, manualSecret);
      } catch (_) {}
      loadSubscriptions(false);
    });
    secretInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") verifyBtn.click();
    });

    toggleAddBtn.addEventListener("click", () => {
      const opening = addPanel.classList.contains("hidden");
      addPanel.classList.toggle("hidden", !opening);
      if (opening) {
        editingId = null;
        renderList();
        addNameInput.focus();
      }
    });
    addCancelBtn.addEventListener("click", () => {
      addPanel.classList.add("hidden");
      addNameInput.value = "";
      addUrlInput.value = "";
    });
    addSaveOnlyBtn.addEventListener("click", () => addSubscription(false));
    addSaveApplyBtn.addEventListener("click", () => addSubscription(true));
    refreshCurrentBtn.addEventListener("click", () => {
      if (state.active_id) applySubscription(state.active_id);
    });
    reloadPageBtn.addEventListener("click", () => window.location.reload());

    subList.addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-action]");
      if (!btn || busy) return;
      const action = btn.dataset.action;
      const id = btn.dataset.id;
      if (action === "apply" && id) {
        applySubscription(id);
      } else if (action === "edit" && id) {
        editingId = editingId === id ? null : id;
        addPanel.classList.add("hidden");
        renderList();
      } else if (action === "cancel-edit") {
        editingId = null;
        renderList();
      } else if (action === "save-edit" && id) {
        const box = btn.closest(".edit-box");
        if (box) saveEdit(id, box);
      } else if (action === "delete" && id) {
        deleteSubscription(id);
      }
    });

    // ====== 原生嵌入 MetaCubeXD 左侧导航栏 & 移动端顶栏 ======
    function syncSidebarItemStyle(li) {
      const sidePanel = li.closest("nav")?.parentElement;
      const collapsed = sidePanel ? sidePanel.classList.contains("lg:w-16") : false;
      const btn = li.querySelector("button");
      const label = li.querySelector(".mihomo-sub-label");
      if (!btn || !label) return;
      btn.className = [
        "relative flex w-full cursor-pointer items-center gap-3 rounded-lg border-none bg-transparent px-3 py-2.5 text-left text-sm font-medium text-[color-mix(in_oklch,var(--color-base-content)_70%,transparent)] no-underline transition-all duration-200 ease-in-out hover:bg-[var(--sidebar-hover)] hover:text-base-content",
        collapsed ? "lg:justify-center lg:px-0" : "",
      ].join(" ");
      btn.title = collapsed ? "订阅管理" : "";
      label.className = [
        "mihomo-sub-label flex-1 overflow-hidden text-ellipsis whitespace-nowrap",
        collapsed ? "lg:hidden" : "",
      ].join(" ");
    }

    function mountIntoLayout() {
      // 1. 左侧边栏菜单（桌面端 & 抽屉菜单）
      const sidebarList = document.querySelector(".drawer-side nav ul");
      if (sidebarList) {
        let li = document.getElementById(SIDEBAR_ITEM_ID);
        if (!li || !sidebarList.contains(li)) {
          if (li) li.remove();
          li = document.createElement("li");
          li.id = SIDEBAR_ITEM_ID;
          li.innerHTML = `
            <button type="button">
              <div class="flex shrink-0 items-center justify-center transition-transform duration-200 ease-in-out">
                ${SUB_ICON_SVG}
              </div>
              <span class="mihomo-sub-label">订阅管理</span>
            </button>
          `;
          li.querySelector("button").addEventListener("click", (e) => {
            e.preventDefault();
            openModal();
          });
          sidebarList.appendChild(li);
        }
        syncSidebarItemStyle(li);
      }

      // 2. 移动端顶部栏右侧（紧挨语言切换 & 主题切换按钮）
      const trafficSlot = document.getElementById("header-traffic-indicator");
      const headerRight = trafficSlot ? trafficSlot.parentElement : null;
      if (headerRight && !headerRight.querySelector(`#${HEADER_BTN_ID}`)) {
        const btn = document.createElement("button");
        btn.id = HEADER_BTN_ID;
        btn.type = "button";
        btn.title = "订阅管理";
        btn.setAttribute("aria-label", "订阅管理");
        btn.className =
          "flex h-8 w-8 cursor-pointer items-center justify-center rounded-full border-none bg-transparent text-base-content/70 transition-all duration-200 ease-in-out hover:bg-base-content/10 hover:text-base-content";
        btn.innerHTML = SUB_ICON_SM_SVG;
        btn.addEventListener("click", (e) => {
          e.preventDefault();
          openModal();
        });
        headerRight.insertBefore(btn, trafficSlot.nextSibling);
      }
    }

    let mountScheduled = false;
    function scheduleMount() {
      if (mountScheduled) return;
      mountScheduled = true;
      requestAnimationFrame(() => {
        mountScheduled = false;
        mountIntoLayout();
      });
    }

    mountIntoLayout();
    const observer = new MutationObserver(scheduleMount);
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["class"],
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
