import {
  ApiClientError,
  chat,
  chatStream,
  classifyIntent,
  getHealth,
  getPriceOptions,
  getRoomsAnalysis,
  predictPrice,
  retrieve,
} from "./api.js";

const SUBDISTRICTS = [
  "Asemrowo",
  "Benowo",
  "Bubutan",
  "Bulak",
  "Dukuh Pakis",
  "Gayungan",
  "Genteng",
  "Gubeng",
  "Gunung Anyar",
  "Jambangan",
  "Karang Pilang",
  "Kenjeran",
  "Krembangan",
  "Lakarsantri",
  "Mulyorejo",
  "Pabean Cantian",
  "Pakal",
  "Rungkut",
  "Sambikerep",
  "Sawahan",
  "Semampir",
  "Simokerto",
  "Sukolilo",
  "Sukomanunggal",
  "Tambaksari",
  "Tandes",
  "Tegalsari",
  "Tenggilis Mejoyo",
  "Wiyung",
  "Wonocolo",
  "Wonokromo",
];

const state = {
  rooms: [],
  filter: "all",
  health: null,
  chatHistory: [],
  chatBusy: false,
  oocResults: [],
  sessionId:
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `demo-${Date.now()}`,
};

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const CHAT_GREETING =
  "Halo, saya asisten Kost Umik Susi. Tanyakan harga, fasilitas, ketersediaan, lokasi, atau aturan kos. Saya tidak menjawab topik di luar kos.";

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatRupiah(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "Belum tersedia";
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(Number(value));
}

function formatNumber(value, suffix = "") {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "-";
  return `${new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 }).format(Number(value))}${suffix}`;
}

function formatPercent(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "-";
  return `${Math.round(Number(value) * 100)}%`;
}

function setText(node, text) {
  if (node) node.textContent = text;
}

function showStatus(message, tone = "info") {
  const box = $("#global-status");
  if (!box) return;
  box.textContent = message;
  box.dataset.tone = tone === "danger" ? "danger" : tone === "success" ? "success" : "";
  box.classList.remove("hidden");
  window.clearTimeout(showStatus.timer);
  showStatus.timer = window.setTimeout(() => box.classList.add("hidden"), 6000);
}

function showError(node, error) {
  if (!node) return;
  const message =
    error instanceof ApiClientError
      ? `${error.code}: ${error.message}`
      : error?.message || "Terjadi kesalahan yang belum dikenali.";
  node.textContent = message;
  node.classList.remove("hidden");
}

function clearError(node) {
  if (!node) return;
  node.textContent = "";
  node.classList.add("hidden");
}

function setBusy(button, busy, label) {
  if (!button) return;
  if (busy) {
    button.dataset.originalText = button.textContent;
    button.textContent = label || "Memproses...";
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
  } else {
    button.textContent = button.dataset.originalText || button.textContent;
    button.disabled = false;
    button.removeAttribute("aria-busy");
  }
}

function statusLabel(status) {
  if (status === "tersedia") return "Tersedia";
  if (status === "terisi") return "Terisi";
  return "Belum dikonfirmasi";
}

function positioningLabel(value) {
  if (!value) return "Belum dihitung";
  const text = String(value);
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function intentRouting(intent) {
  const map = {
    tanya_harga: "RAG: harga kamar, FAQ biaya, dan aturan pembayaran.",
    tanya_fasilitas: "RAG: fasilitas kamar, fasilitas bersama, dan FAQ fasilitas.",
    tanya_ketersediaan: "RAG: status kamar, kamar tersedia, dan jadwal survei.",
    tanya_lokasi: "RAG: alamat, kecamatan, jarak kampus, dan tautan peta.",
    tanya_aturan: "RAG: policy kos, jam malam, tamu, dan deposit.",
    keluhan: "Eskalasi: empati, ringkasan masalah, dan tombol WhatsApp pengelola.",
    sapaan_umum: "Sapaan: tawarkan topik harga, fasilitas, ketersediaan, lokasi, dan aturan.",
    di_luar_konteks: "Refusal: tolak sopan tanpa memanggil generasi bebas.",
  };
  return map[intent] || "Routing belum dikenali.";
}

/* ---------------- Navigasi ---------------- */

const VIEWS = ["chat", "price", "intent", "diagnostics"];

function switchView(name) {
  if (!VIEWS.includes(name)) return;
  for (const view of VIEWS) {
    const section = $(`#view-${view}`);
    if (!section) continue;
    const active = view === name;
    section.classList.toggle("hidden", !active);
    const tab = $(`#tab-${view}`);
    if (tab) tab.setAttribute("aria-selected", String(active));
  }
  for (const button of $$(".mobile-tab")) {
    if (button.dataset.view === name) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  const target = $(`#view-${name}`);
  if (target) {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
  }
  if (name === "price" && state.rooms.length) renderRoomsTable();
}

function bindNavigation() {
  for (const button of $$("[data-view]")) {
    button.addEventListener("click", () => switchView(button.dataset.view));
  }
}

/* ---------------- Katalog kamar ---------------- */

function filteredRooms() {
  if (state.filter === "tersedia") return state.rooms.filter((room) => room.status === "tersedia");
  if (state.filter === "ac") return state.rooms.filter((room) => room.has_ac);
  if (state.filter === "bath") {
    return state.rooms.filter((room) =>
      (room.facilities || []).some((item) => /mandi dalam/i.test(item)),
    );
  }
  return state.rooms;
}

function updateFilterCounts() {
  const counts = {
    tersedia: state.rooms.filter((room) => room.status === "tersedia").length,
    ac: state.rooms.filter((room) => room.has_ac).length,
    bath: state.rooms.filter((room) =>
      (room.facilities || []).some((item) => /mandi dalam/i.test(item)),
    ).length,
  };
  for (const [key, value] of Object.entries(counts)) {
    const node = $(`[data-count="${key}"]`);
    if (node) node.textContent = String(value);
  }
  setText(
    $("#catalog-summary"),
    `${state.rooms.length} kamar, ${counts.tersedia} tersedia, ${counts.ac} ber-AC`,
  );
}

function renderRooms() {
  const grid = $("#room-grid");
  if (!grid) return;
  grid.setAttribute("aria-busy", "false");
  const rooms = filteredRooms();
  $("#room-empty").classList.toggle("hidden", rooms.length > 0);
  if (!rooms.length) {
    grid.innerHTML = "";
    return;
  }

  grid.innerHTML = rooms
    .map((room) => {
      const facilities = (room.facilities || []).slice(0, 3);
      return `
        <article class="room-card">
          <div class="flex items-start justify-between gap-2">
            <span class="room-code">${escapeHtml(room.room_code)}</span>
            <span class="flex flex-wrap justify-end gap-1">
              <span class="chip">Data demo</span>
              <span class="status-badge" data-status="${escapeHtml(room.status)}">${escapeHtml(
                statusLabel(room.status),
              )}</span>
            </span>
          </div>
          <div>
            <p class="text-sm font-semibold">${escapeHtml(room.room_type)}</p>
            <p class="text-xs text-muted">Rumah ${escapeHtml(room.house)} lantai ${escapeHtml(
              room.floor,
            )} | ${escapeHtml(room.gender)}</p>
          </div>
          <p class="price-figure text-[22px]">${formatRupiah(room.actual_dummy_price)}</p>
          <p class="text-xs text-muted">per bulan, data demo</p>
          <div class="flex flex-wrap gap-1.5">
            <span class="chip">${formatNumber(room.size_m2, " m2")}</span>
            ${facilities.map((item) => `<span class="chip">${escapeHtml(item)}</span>`).join("")}
          </div>
          <button class="btn mt-auto w-full" type="button" data-room-ask="${escapeHtml(
            room.room_code,
          )}">Tanya kamar ini</button>
        </article>
      `;
    })
    .join("");

  for (const button of $$("[data-room-ask]", grid)) {
    button.addEventListener("click", () => {
      const code = button.dataset.roomAsk;
      const room = state.rooms.find((item) => item.room_code === code);
      const select = $("#chat-room");
      if (select) select.value = code;
      const message = $("#chat-message");
      if (message) {
        message.value = `Halo, saya mau tanya kamar ${code}. Apa harganya dan fasilitasnya?`;
        message.focus();
      }
      setText($("#chat-mode-badge"), "Konteks kamar dipilih");
      showStatus(`Konteks kamar ${code} siap dikirim.`, "success");
      if (room) {
        const log = $("#chat-log");
        if (log) log.scrollTop = log.scrollHeight;
      }
    });
  }
}

function bindRoomFilters() {
  for (const chip of $$("[data-filter]")) {
    chip.addEventListener("click", () => {
      state.filter = chip.dataset.filter;
      for (const other of $$("[data-filter]")) {
        const active = other === chip;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-pressed", String(active));
      }
      renderRooms();
    });
  }
}

async function loadRooms() {
  try {
    const data = await getRoomsAnalysis();
    state.rooms = data.rooms || [];
    updateFilterCounts();
    renderRooms();
    renderRoomsTable(data);
    const select = $("#chat-room");
    if (select) {
      select.innerHTML =
        '<option value="">Tanpa kamar</option>' +
        state.rooms
          .map((room) => `<option value="${escapeHtml(room.room_code)}">${escapeHtml(room.room_code)}</option>`)
          .join("");
    }
  } catch (error) {
    const grid = $("#room-grid");
    if (grid) {
      grid.setAttribute("aria-busy", "false");
      grid.innerHTML = "";
    }
    showError($("#chat-error"), error);
    showStatus("Data kamar belum bisa dimuat. Coba muat ulang halaman.", "danger");
  }
}

/* ---------------- Chat ---------------- */

function appendBubble(role, text = "") {
  const log = $("#chat-log");
  if (!log) return null;
  const wrapper = document.createElement("div");
  wrapper.className = role === "user" ? "flex justify-end" : "flex justify-start";
  const bubble = document.createElement("div");
  bubble.className = "chat-bubble";
  bubble.dataset.role = role;
  const paragraph = document.createElement("p");
  paragraph.className = "text-sm whitespace-pre-wrap";
  paragraph.textContent = text;
  bubble.appendChild(paragraph);
  const meta = document.createElement("div");
  meta.className = "chat-meta mt-2 hidden";
  bubble.appendChild(meta);
  wrapper.appendChild(bubble);
  log.appendChild(wrapper);
  log.scrollTop = log.scrollHeight;
  return bubble;
}

function chatMetaHtml(data) {
  const fallback = data.fallback
    ? '<p class="notice mt-2" data-tone="danger">Mode fallback aktif. Jawaban disusun dari data faktual, bukan generasi bebas.</p>'
    : "";
  const sources = (data.sources || [])
    .map(
      (source) => `
        <button class="source-button" type="button" data-source='${escapeHtml(
          JSON.stringify(source),
        )}'>
          <span class="font-semibold">${escapeHtml(source.doc_id)}</span>
          <span class="text-muted">${escapeHtml(source.type)}</span>
          <span class="tabular">${formatNumber(source.score)}</span>
        </button>`,
    )
    .join("");
  return `
    <div class="flex flex-wrap items-center gap-2">
      <span class="status-badge" data-status="tersedia">${escapeHtml(data.intent || "intent belum ada")}</span>
      <span class="text-xs text-muted">Kepercayaan ${formatPercent(data.confidence)}</span>
      <span class="text-xs text-muted tabular">${formatNumber(data.latency_ms, " ms")}</span>
    </div>
    ${sources ? `<div class="mt-2 flex flex-wrap gap-1.5">${sources}</div>` : ""}
    ${fallback}
  `;
}

function renderChatMeta(bubble, data) {
  if (!bubble) return;
  const meta = $(".chat-meta", bubble);
  if (!meta) return;
  meta.innerHTML = chatMetaHtml(data);
  meta.classList.remove("hidden");
  for (const button of $$("[data-source]", meta)) {
    button.addEventListener("click", () => openSourceDialog(JSON.parse(button.dataset.source)));
  }
  const log = $("#chat-log");
  if (log) log.scrollTop = log.scrollHeight;
}

function openSourceDialog(source) {
  const dialog = $("#source-dialog");
  if (!dialog) return;
  setText($("#source-dialog-title"), `Sumber ${source.doc_id || ""}`.trim());
  const metadata = source.metadata && Object.keys(source.metadata).length
    ? `<dt>Metadata</dt><dd><code>${escapeHtml(JSON.stringify(source.metadata))}</code></dd>`
    : "";
  $("#source-dialog-body").innerHTML = `
    <dl>
      <dt>Tipe</dt><dd>${escapeHtml(source.type || "-")}</dd>
      <dt>Judul</dt><dd>${escapeHtml(source.title || "-")}</dd>
      <dt>Skor</dt><dd>${formatNumber(source.score)}</dd>
      <dt>Diperbarui</dt><dd>${escapeHtml(source.updated_at || "-")}</dd>
      ${metadata}
    </dl>
  `;
  if (typeof dialog.showModal === "function") dialog.showModal();
  else dialog.setAttribute("open", "");
}

function openResponseDialog(index) {
  const row = state.oocResults[index];
  const dialog = $("#response-dialog");
  const body = $("#response-dialog-body");
  if (!row || !dialog || !body) return;
  const data = row.data;
  const sources = (data?.sources || [])
    .map(
      (source) =>
        `<li><span class="font-semibold">${escapeHtml(source.doc_id)}</span> ${escapeHtml(
          source.type,
        )} | ${escapeHtml(source.title)} | skor ${formatNumber(source.score)}</li>`,
    )
    .join("");
  body.innerHTML = `
    <dl>
      <dt>Pertanyaan</dt><dd>${escapeHtml(row.question)}</dd>
      <dt>Intent</dt><dd>${escapeHtml(data?.intent || "-")}</dd>
      <dt>Kepercayaan</dt><dd>${formatPercent(data?.confidence)}</dd>
      <dt>Mode</dt><dd>${escapeHtml(data?.mode || "-")}</dd>
      <dt>Fallback</dt><dd>${data?.fallback ? "aktif" : "tidak aktif"}</dd>
      <dt>Latensi</dt><dd>${formatNumber(data?.latency_ms, " ms")}</dd>
      <dt>Status uji</dt><dd>${
        row.error
          ? `error: ${escapeHtml(row.error.message)}`
          : row.refused
            ? "ditolak sopan"
            : "belum ditolak"
      }</dd>
    </dl>
    <h3 class="mt-4 text-sm font-semibold">Respons aktual</h3>
    <pre class="mt-1 whitespace-pre-wrap break-words rounded-[4px] border border-line bg-surface-alt p-3 text-sm">${escapeHtml(
      data?.reply || (row.error ? row.error.message : "Tidak ada respons."),
    )}</pre>
    <h3 class="mt-4 text-sm font-semibold">Sumber</h3>
    ${
      sources
        ? `<ul class="mt-1 space-y-1 text-sm">${sources}</ul>`
        : '<p class="mt-1 text-sm text-muted">Tidak ada sumber, sesuai jalur refusal.</p>'
    }
  `;
  if (typeof dialog.showModal === "function") dialog.showModal();
  else dialog.setAttribute("open", "");
}

function bindSourceDialog() {
  const dialog = $("#source-dialog");
  if (dialog) {
    $("#source-dialog-close")?.addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
  }
  const responseDialog = $("#response-dialog");
  if (responseDialog) {
    $("#response-dialog-close")?.addEventListener("click", () => responseDialog.close());
    responseDialog.addEventListener("click", (event) => {
      if (event.target === responseDialog) responseDialog.close();
    });
  }
}

function buildChatPayload(message, overrides = {}) {
  return {
    session_id: state.sessionId,
    message,
    history: state.chatHistory.slice(-12),
    context: $("#chat-room")?.value ? { room_code: $("#chat-room").value } : null,
    mode: $("#chat-mode")?.value || "rag",
    simulate: overrides.simulate ?? null,
    ...overrides,
  };
}

async function sendChat(message, options = {}) {
  if (state.chatBusy) return;
  const text = String(message || "").trim();
  const errorNode = $("#chat-error");
  clearError(errorNode);
  if (!text && !options.allowEmpty) {
    showError(errorNode, new Error("Pesan tidak boleh kosong."));
    return;
  }

  state.chatBusy = true;
  const button = $("#chat-submit");
  setBusy(button, true, "Mengirim...");
  const userBubbleText = text || "(pesan kosong)";
  appendBubble("user", userBubbleText);
  state.chatHistory.push({ role: "user", content: userBubbleText });

  const assistantBubble = appendBubble("assistant", "");
  const paragraph = $("p", assistantBubble);
  paragraph.textContent = "Menunggu jawaban...";
  const payload = buildChatPayload(text, options);

  let streamed = "";
  let receivedMeta = null;
  const finish = (data) => {
    const reply = data?.reply || streamed || "Belum ada jawaban.";
    paragraph.textContent = reply;
    const meta = data || receivedMeta || {};
    renderChatMeta(assistantBubble, meta);
    state.chatHistory.push({ role: "assistant", content: reply });
    setText(
      $("#chat-mode-badge"),
      meta.fallback ? "Fallback lokal" : meta.mode === "fallback_only" ? "Fallback lokal" : "Hybrid RAG",
    );
    const badge = $("#chat-mode-badge");
    if (badge) badge.dataset.status = meta.fallback ? "belum_terkonfirmasi" : "tersedia";
  };

  try {
    await chatStream(payload, {
      onToken: (data) => {
        streamed += data.text || "";
        paragraph.textContent = streamed;
        const log = $("#chat-log");
        if (log) log.scrollTop = log.scrollHeight;
      },
      onSources: (data) => {
        receivedMeta = data;
        renderChatMeta(assistantBubble, data);
      },
      onError: (data) => {
        throw new ApiClientError(data.code || "AI_UNAVAILABLE", data.message || "Streaming gagal.");
      },
    });
    if (!streamed) {
      const data = await chat(payload);
      finish(data);
    } else {
      finish(receivedMeta);
    }
  } catch (error) {
    try {
      const data = await chat(payload);
      finish(data);
    } catch (fallbackError) {
      paragraph.textContent = "Jawaban belum bisa dimuat.";
      showError(errorNode, fallbackError);
      renderChatMeta(assistantBubble, {
        intent: "tidak diketahui",
        confidence: 0,
        fallback: true,
        sources: [],
      });
    }
  } finally {
    state.chatBusy = false;
    setBusy(button, false);
  }
}

function openChat() {
  switchView("chat");
  const message = $("#chat-message");
  if (message) {
    message.focus();
    message.scrollIntoView({ block: "center", behavior: "smooth" });
  }
}

function resetChat() {
  state.chatHistory = [];
  state.chatBusy = false;
  state.sessionId =
    typeof crypto !== "undefined" && crypto.randomUUID
      ? crypto.randomUUID()
      : `demo-${Date.now()}`;
  const log = $("#chat-log");
  if (log) {
    log.innerHTML = "";
    appendBubble("assistant", CHAT_GREETING);
  }
  clearError($("#chat-error"));
  const badge = $("#chat-mode-badge");
  if (badge) {
    badge.textContent = "Sesi baru";
    badge.dataset.status = "belum_terkonfirmasi";
  }
  showStatus("Percakapan direset. Sesi baru siap dipakai.", "success");
  $("#chat-message")?.focus();
}

function bindChat() {
  $("#chat-form")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const input = $("#chat-message");
    const message = input?.value?.trim() || "";
    if (input) input.value = "";
    sendChat(message);
  });

  $("#chat-message")?.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      $("#chat-form")?.requestSubmit();
    }
  });

  $("#chat-reset")?.addEventListener("click", resetChat);
  $("#open-chat")?.addEventListener("click", openChat);

  for (const chip of $$("[data-question]")) {
    chip.addEventListener("click", () => {
      const input = $("#chat-message");
      if (input) input.value = chip.dataset.question;
      sendChat(chip.dataset.question);
    });
  }
}

/* ---------------- Prediksi harga ---------------- */

let priceOptionsCache = null;

function collectFacilityFlags() {
  const flags = {};
  for (const input of $$("#price-facilities-container input[data-flag]")) {
    flags[input.dataset.flag] = Boolean(input.checked);
  }
  return flags;
}

function collectNearFacilities() {
  return $$("#price-facilities-container input[data-near]:checked").map(
    (input) => input.dataset.near,
  );
}

function syncDimensionsToSize() {
  const lengthVal = Number($("#price-length")?.value);
  const widthVal = Number($("#price-width")?.value);
  const sizeNode = $("#price-size");
  if (sizeNode && Number.isFinite(lengthVal) && lengthVal > 0 && Number.isFinite(widthVal) && widthVal > 0) {
    sizeNode.value = String(Math.round(lengthVal * widthVal * 10) / 10);
  }
}

function populateRegionDropdowns(options) {
  const provinceEl = $("#price-province");
  const cityEl = $("#price-city");
  const subEl = $("#price-subdistrict");
  const campusEl = $("#price-campus");
  const distEl = $("#price-campus-dist");
  const genderEl = $("#price-gender");
  const noteEl = $("#price-region-note");
  if (!options || !provinceEl || !cityEl || !subEl) return;

  const def = options.default_region || {};
  const provinces = options.regions?.provinces || [];
  provinceEl.innerHTML = provinces
    .map((p) => `<option value="${escapeHtml(p.code)}">${escapeHtml(p.name)}</option>`)
    .join("");
  if (def.province_code) provinceEl.value = def.province_code;

  const renderCities = () => {
    const cities = options.regions?.cities_by_province?.[provinceEl.value] || [];
    cityEl.innerHTML = cities
      .map((c) => `<option value="${escapeHtml(c.code)}">${escapeHtml(c.name)}</option>`)
      .join("");
    if (def.city_code && cities.some((c) => c.code === def.city_code)) {
      cityEl.value = def.city_code;
    }
    renderSubdistricts();
  };

  const renderSubdistricts = () => {
    const subs = options.regions?.subdistricts_by_city?.[cityEl.value] || [];
    subEl.innerHTML = subs
      .map(
        (s) =>
          `<option value="${escapeHtml(s.name)}">${escapeHtml(s.name)} (${s.sample_count} data)</option>`,
      )
      .join("");
    if (def.subdistrict && subs.some((s) => s.name === def.subdistrict)) {
      subEl.value = def.subdistrict;
    }
    syncCampusFromSubdistrict();
  };

  const syncCampusFromSubdistrict = () => {
    const subs = options.regions?.subdistricts_by_city?.[cityEl.value] || [];
    const current = subs.find((s) => s.name === subEl.value);
    if (current) {
      if (campusEl && current.nearest_campus) campusEl.value = current.nearest_campus;
      if (distEl && current.dist_nearest_campus_km != null) {
        distEl.value = String(current.dist_nearest_campus_km);
      }
    }
  };

  if (campusEl && Array.isArray(options.campuses)) {
    campusEl.innerHTML = options.campuses
      .map((c) => `<option value="${escapeHtml(c.key)}">${escapeHtml(c.label)}</option>`)
      .join("");
    if (def.nearest_campus) campusEl.value = def.nearest_campus;
  }

  if (genderEl && def.gender_label) {
    genderEl.value = def.gender_label;
  }
  if (noteEl && options.regions?.villages_note) {
    noteEl.textContent = `Default: ${def.subdistrict || "Rungkut"}, ${def.city || "Kota Surabaya"}, ${def.province || "Jawa Timur"}. ${options.regions.villages_note}`;
  }

  provinceEl.onchange = renderCities;
  cityEl.onchange = renderSubdistricts;
  subEl.onchange = syncCampusFromSubdistrict;
  renderCities();
}

function renderFacilityGroups(options) {
  const container = $("#price-facilities-container");
  if (!container || !options?.facility_groups) return;
  const groups = options.facility_groups;

  const renderFlagChip = (item) => `
    <label class="chip justify-start">
      <input type="checkbox" data-flag="${escapeHtml(item.key)}" value="${escapeHtml(item.label)}" ${
        item.default_checked ? "checked" : ""
      } />
      <span>${escapeHtml(item.label)}</span>
    </label>`;

  const renderCollapsibleGroup = (groupKey, numberLabel, primaryCount) => {
    const group = groups[groupKey];
    if (!group || !group.items?.length) return "";
    const primary = group.items.slice(0, primaryCount);
    const extra = group.items.slice(primaryCount);
    return `
      <fieldset>
        <legend class="text-sm font-semibold">${numberLabel}. ${escapeHtml(group.title)}</legend>
        <div class="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
          ${primary.map(renderFlagChip).join("")}
        </div>
        ${
          extra.length
            ? `<details class="mt-2">
                <summary class="cursor-pointer text-xs font-medium text-accent">
                  Tampilkan ${extra.length} fasilitas tambahan (${escapeHtml(group.title)})
                </summary>
                <div class="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
                  ${extra.map(renderFlagChip).join("")}
                </div>
              </details>`
            : ""
        }
      </fieldset>`;
  };

  const nearGroup = groups.near;
  const nearHtml = nearGroup?.items?.length
    ? `
      <fieldset>
        <legend class="text-sm font-semibold">7. ${escapeHtml(nearGroup.title)}</legend>
        <p class="mt-0.5 text-xs text-muted">${escapeHtml(nearGroup.description || "")}</p>
        <div class="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
          ${nearGroup.items
            .map(
              (item) => `
            <label class="chip justify-start">
              <input type="checkbox" data-near="${escapeHtml(item.key)}" value="${escapeHtml(item.label)}" ${
                item.key === "fac_near_mini_market_warung_kelontong" || item.key === "fac_near_kampus_sekolah"
                  ? "checked"
                  : ""
              } />
              <span>${escapeHtml(item.label)}</span>
            </label>`,
            )
            .join("")}
        </div>
      </fieldset>`
    : "";

  container.innerHTML = [
    renderCollapsibleGroup("room", "3", 9),
    renderCollapsibleGroup("bath", "4", 6),
    renderCollapsibleGroup("park", "5", 3),
    renderCollapsibleGroup("share", "6", 9),
    nearHtml,
  ].join("");

  // Logika kondisional: K. Mandi Dalam vs K. Mandi Luar saling meniadakan.
  const privBath = container.querySelector('input[data-flag="fac_bath_k_mandi_dalam"]');
  const extBath = container.querySelector('input[data-flag="fac_bath_k_mandi_luar"]');
  const shareExtBath = container.querySelector('input[data-flag="fac_share_k_mandi_luar"]');
  if (privBath && extBath) {
    privBath.addEventListener("change", () => {
      if (privBath.checked) {
        extBath.checked = false;
        if (shareExtBath) shareExtBath.checked = false;
      }
    });
    extBath.addEventListener("change", () => {
      if (extBath.checked) privBath.checked = false;
    });
  }
}

async function loadPriceOptions() {
  try {
    const options = await getPriceOptions();
    priceOptionsCache = options;
    populateRegionDropdowns(options);
    renderFacilityGroups(options);
  } catch {
    // Fallback tetap menggunakan elemen HTML bawaan jika /price-options gagal dimuat.
  }
}

async function runPricePrediction() {
  const errorNode = $("#price-error");
  clearError(errorNode);
  const size = Number($("#price-size")?.value);
  if (!Number.isFinite(size) || size < 4 || size > 100) {
    showError(errorNode, new Error("Ukuran kamar harus antara 4 dan 100 m2."));
    return;
  }
  const subdistrict = $("#price-subdistrict")?.value?.trim();
  if (!subdistrict) {
    showError(errorNode, new Error("Kecamatan wajib dipilih."));
    return;
  }
  const facilityFlags = collectFacilityFlags();
  const activeFlags = Object.values(facilityFlags).filter(Boolean).length;
  if (activeFlags === 0) {
    showError(errorNode, new Error("Pilih minimal satu fasilitas agar prediksi valid."));
    return;
  }

  const provinceText = $("#price-province")?.selectedOptions?.[0]?.textContent || "Jawa Timur";
  const cityText = $("#price-city")?.selectedOptions?.[0]?.textContent || "Kota Surabaya";
  const yearValue = $("#price-year")?.value;
  const lengthValue = $("#price-length")?.value;
  const widthValue = $("#price-width")?.value;
  const campusDistValue = $("#price-campus-dist")?.value;

  const payload = {
    province: provinceText,
    city: cityText,
    subdistrict,
    nearest_campus: $("#price-campus")?.value || null,
    dist_nearest_campus_km: campusDistValue !== "" ? Number(campusDistValue) : null,
    gender_label: $("#price-gender")?.value || "putra",
    kost_type_bucket: $("#price-type")?.value || "standar",
    electricity_included: $("#price-electricity")?.value || "termasuk",
    size_m2: size,
    length_m: lengthValue ? Number(lengthValue) : null,
    width_m: widthValue ? Number(widthValue) : null,
    building_year: yearValue ? Number(yearValue) : null,
    facility_flags: facilityFlags,
    near_facilities: collectNearFacilities(),
    has_ac: Boolean(facilityFlags.fac_room_ac),
    has_private_bathroom: Boolean(facilityFlags.fac_bath_k_mandi_dalam),
    has_wifi: Boolean(facilityFlags.fac_room_wifi || facilityFlags.fac_share_wifi),
    has_hot_water: Boolean(facilityFlags.fac_bath_air_panas || facilityFlags.fac_room_water_heater),
    has_car_parking: Boolean(facilityFlags.fac_park_parkir_mobil),
    is_furnished: Boolean(facilityFlags.fac_room_kasur && facilityFlags.fac_room_lemari_storage),
  };

  const button = $("#price-submit");
  setBusy(button, true, "Menghitung...");
  try {
    const data = await predictPrice(payload);
    renderPriceResult(data);
  } catch (error) {
    showError(errorNode, error);
  } finally {
    setBusy(button, false);
  }
}

function renderPriceResult(data) {
  const contributions = (data.feature_contributions || [])
    .filter((item) => Number.isFinite(Number(item.impact)))
    .slice(0, 8);
  const maxImpact = Math.max(1, ...contributions.map((item) => Math.abs(Number(item.impact))));
  const contributionHtml = contributions.length
    ? contributions
        .map((item) => {
          const impact = Number(item.impact);
          const width = Math.max(4, Math.round((Math.abs(impact) / maxImpact) * 100));
          return `
            <li class="grid gap-1">
              <div class="flex items-center justify-between gap-2 text-xs">
                <span>${escapeHtml(item.feature)}</span>
                <span class="tabular ${impact >= 0 ? "text-success" : "text-danger"}">${
                  impact >= 0 ? "+" : ""
                }${formatRupiah(impact)}</span>
              </div>
              <div class="score-bar"><span style="width:${width}%"></span></div>
            </li>`;
        })
        .join("")
    : '<li class="text-sm text-muted">Kontribusi marginal kecil untuk kombinasi fitur ini.</li>';

  const regionLine = data.resolved_region
    ? `<p class="mt-2 text-xs text-muted">Wilayah: ${escapeHtml(data.resolved_region.subdistrict)}, ${escapeHtml(
        data.resolved_region.city,
      )} · Kampus terdekat: ${escapeHtml(data.resolved_region.nearest_campus)} (${escapeHtml(
        data.resolved_region.dist_nearest_campus_km,
      )} km)</p>`
    : "";
  const featureMeta =
    data.active_feature_count != null
      ? `<p class="mt-1 text-xs text-muted">Fitur fasilitas aktif: ${data.active_feature_count} / 69 fitur biner model</p>`
      : "";

  $("#price-result").innerHTML = `
    <p class="text-xs font-semibold uppercase tracking-[0.08em] text-muted">Estimasi harga bulanan</p>
    <p class="price-figure mt-1">${formatRupiah(data.predicted_price)}</p>
    <p class="mt-1 text-sm text-muted tabular">Rentang pasar wajar ${formatRupiah(
      data.range?.low,
    )} sampai ${formatRupiah(data.range?.high)}</p>
    ${regionLine}
    ${featureMeta}
    <p class="mt-1 text-xs text-muted">Model: ${escapeHtml(data.model_version || "-")}</p>
    <div class="notice mt-3" data-tone="danger">
      <p class="text-sm font-semibold">${escapeHtml(data.disclaimer || "Estimasi harga pasar, bukan tarif resmi.")}</p>
    </div>
    <h4 class="mt-4 text-sm font-semibold">Estimasi kontribusi fitur utama</h4>
    <ul class="mt-2 space-y-2">${contributionHtml}</ul>
  `;
}

function fillPriceFromRoom(roomCode) {
  const room = state.rooms.find((item) => item.room_code === roomCode);
  if (!room) return;
  switchView("price");
  const size = $("#price-size");
  if (size) size.value = String(room.size_m2 ?? 12);
  const subdistrict = $("#price-subdistrict");
  if (subdistrict) subdistrict.value = "Rungkut";
  const selected = new Set((room.facilities || []).map((item) => item.toLowerCase()));
  const roomMap = {
    fac_room_ac: room.has_ac || selected.has("ac"),
    fac_bath_k_mandi_dalam: selected.has("k. mandi dalam") || selected.has("kamar mandi dalam"),
    fac_share_wifi: selected.has("wifi") || selected.has("wi-fi"),
    fac_room_kasur: selected.has("kasur"),
    fac_room_lemari_storage: selected.has("lemari"),
    fac_room_meja: selected.has("meja"),
    fac_room_kursi: selected.has("kursi"),
    fac_room_tv: selected.has("tv"),
    fac_room_kulkas: selected.has("kulkas"),
    fac_room_dispenser: selected.has("dispenser"),
    fac_bath_air_panas: selected.has("water heater") || selected.has("air panas"),
    fac_park_parkir_mobil: selected.has("parkir mobil"),
    fac_park_parkir_motor: true,
    fac_share_cctv: true,
    fac_share_kunci_gerbang: true,
  };
  for (const input of $$("#price-facilities-container input[data-flag]")) {
    const flag = input.dataset.flag;
    input.checked = Boolean(roomMap[flag]);
  }
  showStatus(`Kamar ${roomCode} dimuat ke simulator. Ubah fasilitas untuk uji what-if.`, "success");
}

function renderRoomsTable(payload = null) {
  const body = $("#rooms-table-body");
  if (!body) return;
  const rooms = payload?.rooms || state.rooms;
  if (!rooms.length) {
    body.innerHTML = '<tr><td colspan="9" class="text-sm text-muted">Belum ada data kamar.</td></tr>';
    return;
  }
  body.innerHTML = rooms
    .map(
      (room) => `
      <tr>
        <td><span class="font-semibold">${escapeHtml(room.room_code)}</span></td>
        <td>${escapeHtml(room.house)} / ${escapeHtml(room.floor)}</td>
        <td class="tabular">${formatNumber(room.size_m2, " m2")}</td>
        <td>
          <span class="flex flex-wrap gap-1">
            ${(room.facilities || [])
              .slice(0, 3)
              .map((item) => `<span class="chip">${escapeHtml(item)}</span>`)
              .join("")}
          </span>
        </td>
        <td>${escapeHtml(room.cluster_label || "Belum ada segmen")}</td>
        <td class="tabular">${formatRupiah(room.actual_dummy_price)}</td>
        <td class="tabular">${formatRupiah(room.predicted_market_price)}</td>
        <td>${escapeHtml(positioningLabel(room.market_positioning))}</td>
        <td><button class="btn" type="button" data-load-room="${escapeHtml(
          room.room_code,
        )}">Muat ke simulator</button></td>
      </tr>`,
    )
    .join("");
  for (const button of $$("[data-load-room]", body)) {
    button.addEventListener("click", () => fillPriceFromRoom(button.dataset.loadRoom));
  }
}

function bindPrice() {
  $("#price-length")?.addEventListener("input", syncDimensionsToSize);
  $("#price-width")?.addEventListener("input", syncDimensionsToSize);
  $("#price-form")?.addEventListener("submit", (event) => {
    event.preventDefault();
    runPricePrediction();
  });
  $("#price-form")?.addEventListener("reset", () => {
    window.setTimeout(() => {
      if (priceOptionsCache) {
        populateRegionDropdowns(priceOptionsCache);
        renderFacilityGroups(priceOptionsCache);
      }
      $("#price-result").innerHTML =
        '<p class="text-sm text-muted">Isi spesifikasi lalu tekan Hitung estimasi. Belum ada angka yang ditampilkan.</p>';
    }, 0);
  });
  $("#rooms-refresh")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    setBusy(button, true, "Memuat...");
    try {
      const data = await getRoomsAnalysis();
      state.rooms = data.rooms || [];
      updateFilterCounts();
      renderRooms();
      renderRoomsTable(data);
      showStatus("Tabel 20 kamar dimuat ulang.", "success");
    } catch (error) {
      showError($("#rooms-table-error"), error);
    } finally {
      setBusy(button, false);
    }
  });
}

/* ---------------- Intent ---------------- */

function renderIntentResult(data, container = $("#intent-result")) {
  if (!container) return;
  const scores = data.top_k || [];
  const bars = scores
    .map(
      (item) => `
      <li class="grid gap-1">
        <div class="flex items-center justify-between gap-2 text-xs">
          <span>${escapeHtml(item.intent)}</span>
          <span class="tabular">${formatPercent(item.score)}</span>
        </div>
        <div class="score-bar"><span style="width:${Math.round(Number(item.score) * 100)}%"></span></div>
      </li>`,
    )
    .join("");
  container.innerHTML = `
    <p class="text-xs font-semibold uppercase tracking-[0.08em] text-muted">Intent terpilih</p>
    <p class="mt-1 font-display text-2xl font-semibold">${escapeHtml(data.intent)}</p>
    <p class="text-sm text-muted">Kepercayaan ${formatPercent(data.confidence)} | ${escapeHtml(
      data.mode || "mode",
    )} | ${formatNumber(data.latency_ms, " ms")}</p>
    <p class="mt-3 text-sm">${escapeHtml(data.reason || "Tidak ada alasan dari model.")}</p>
    ${data.fallback ? '<p class="notice mt-2" data-tone="danger">Mode fallback lokal dipakai.</p>' : ""}
    <h4 class="mt-4 text-sm font-semibold">Skor top-k</h4>
    <ul class="mt-2 space-y-2">${bars || '<li class="text-sm text-muted">Tidak ada skor.</li>'}</ul>
    <h4 class="mt-4 text-sm font-semibold">Arah routing</h4>
    <p class="mt-1 text-sm text-muted">${escapeHtml(intentRouting(data.intent))}</p>
  `;
}

async function runIntent(mode, container) {
  const text = $("#intent-text")?.value?.trim();
  const errorNode = $("#intent-error");
  clearError(errorNode);
  if (!text) {
    showError(errorNode, new Error("Teks pertanyaan wajib diisi."));
    return;
  }
  try {
    const data = await classifyIntent({ text, mode });
    renderIntentResult(data, container || $("#intent-result"));
  } catch (error) {
    showError(errorNode, error);
  }
}

function bindIntent() {
  $("#intent-form")?.addEventListener("submit", (event) => {
    event.preventDefault();
    runIntent($("#intent-mode")?.value || "local_tfidf", $("#intent-result"));
  });
  $("#intent-compare")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    setBusy(button, true, "Membandingkan...");
    const text = $("#intent-text")?.value?.trim();
    const container = $("#intent-result");
    if (!text) {
      showError($("#intent-error"), new Error("Teks pertanyaan wajib diisi."));
      setBusy(button, false);
      return;
    }
    clearError($("#intent-error"));
    try {
      const modes = ["local_tfidf", "gemini_zero_shot", "gemini_few_shot"];
      const results = await Promise.allSettled(
        modes.map((mode) => classifyIntent({ text, mode })),
      );
      container.innerHTML = `
        <div class="space-y-3">
          ${modes
            .map((mode, index) => {
              const result = results[index];
              if (result.status === "fulfilled") {
                return `
                  <article class="surface-card p-3">
                    <h4 class="text-sm font-semibold">${escapeHtml(mode)}</h4>
                    <p class="mt-1 text-lg font-semibold">${escapeHtml(result.value.intent)}</p>
                    <p class="text-xs text-muted">${formatPercent(result.value.confidence)} | ${
                      result.value.fallback ? "fallback" : "model aktif"
                    }</p>
                    <p class="mt-1 text-xs text-muted">${escapeHtml(result.value.reason || "")}</p>
                  </article>`;
              }
              return `
                <article class="surface-card p-3">
                  <h4 class="text-sm font-semibold">${escapeHtml(mode)}</h4>
                  <p class="mt-1 text-sm text-danger">${escapeHtml(
                    result.reason?.message || "Mode ini tidak tersedia.",
                  )}</p>
                </article>`;
            })
            .join("")}
        </div>`;
    } catch (error) {
      showError($("#intent-error"), error);
    } finally {
      setBusy(button, false);
    }
  });
  for (const chip of $$("[data-intent-example]")) {
    chip.addEventListener("click", () => {
      const input = $("#intent-text");
      if (input) input.value = chip.dataset.intentExample;
      runIntent($("#intent-mode")?.value || "local_tfidf", $("#intent-result"));
    });
  }
}

/* ---------------- Diagnostik ---------------- */

function renderHealth(health) {
  state.health = health;
  const badge = $("#health-badge");
  if (badge) {
    badge.textContent = health.status === "ok" ? "Layanan online" : "Layanan degraded";
    badge.dataset.status = health.status === "ok" ? "tersedia" : "belum_terkonfirmasi";
  }
  const modelStatus = $("#chat-model-status");
  if (modelStatus) {
    modelStatus.textContent = health.gemini_configured
      ? "Gemini aktif. Jawaban generatif tetap melewati guardrails dan fallback."
      : "Mode lokal aktif. Gemini belum dikonfigurasi, jadi jawaban memakai RAG dan fallback deterministik.";
  }
  const detail = $("#health-detail");
  if (!detail) return;
  const checks = health.checks || {};
  detail.innerHTML = `
    <dl class="grid gap-2 sm:grid-cols-2">
      <div><dt class="text-xs text-muted">Versi layanan</dt><dd class="font-semibold">${escapeHtml(
        health.version || "-",
      )}</dd></div>
      <div><dt class="text-xs text-muted">Model harga</dt><dd>${escapeHtml(
        health.price_model_version || "belum ada",
      )}</dd></div>
      <div><dt class="text-xs text-muted">Model intent</dt><dd>${escapeHtml(
        health.intent_model_version || "belum ada",
      )}</dd></div>
      <div><dt class="text-xs text-muted">Indeks RAG</dt><dd>${escapeHtml(
        health.index_version || "belum ada",
      )}</dd></div>
      <div><dt class="text-xs text-muted">Gemini</dt><dd>${
        health.gemini_configured ? "terkonfigurasi" : "tidak terkonfigurasi"
      }</dd></div>
      <div><dt class="text-xs text-muted">Kamar</dt><dd class="tabular">${formatNumber(
        health.rooms_total,
      )} total, ${formatNumber(health.rooms_available)} tersedia</dd></div>
      <div><dt class="text-xs text-muted">Dokumen corpus</dt><dd class="tabular">${formatNumber(
        health.corpus_docs,
      )}</dd></div>
    </dl>
    <ul class="mt-3 space-y-1 text-sm">
      ${Object.entries(checks)
        .map(
          ([key, value]) =>
            `<li><span class="status-badge" data-status="${
              value ? "tersedia" : "belum_terkonfirmasi"
            }">${value ? "Siap" : "Belum"}</span> <span class="ml-1">${escapeHtml(key)}</span></li>`,
        )
        .join("")}
    </ul>
  `;
}

async function loadHealth() {
  try {
    const health = await getHealth();
    renderHealth(health);
    return health;
  } catch (error) {
    const badge = $("#health-badge");
    if (badge) {
      badge.textContent = "Layanan tidak terjangkau";
      badge.dataset.status = "belum_terkonfirmasi";
    }
    const detail = $("#health-detail");
    if (detail) {
      detail.innerHTML = `<p class="text-sm text-danger">${escapeHtml(
        error.message || "Health check gagal.",
      )}</p>`;
    }
    return null;
  }
}

async function runRetrieval() {
  const query = $("#retrieval-query")?.value?.trim();
  const result = $("#retrieval-result");
  if (!query || !result) {
    if (result) result.innerHTML = '<p class="text-sm text-danger">Query wajib diisi.</p>';
    return;
  }
  result.innerHTML = '<p class="text-sm text-muted">Mencari dokumen...</p>';
  try {
    const data = await retrieve({ query, top_k: 5 });
    if (!data.results?.length) {
      result.innerHTML = '<p class="text-sm text-muted">Tidak ada dokumen yang cocok.</p>';
      return;
    }
    result.innerHTML = `
      <ol class="space-y-2">
        ${data.results
          .map(
            (item) => `
            <li class="surface-card p-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="font-semibold">${escapeHtml(item.doc_id)}</span>
                <span class="text-xs text-muted">${escapeHtml(item.type)} | skor ${formatNumber(
                  item.score,
                )}</span>
              </div>
              <p class="mt-1 text-sm">${escapeHtml((item.text || "").slice(0, 220))}${
                (item.text || "").length > 220 ? "..." : ""
              }</p>
            </li>`,
          )
          .join("")}
      </ol>`;
  } catch (error) {
    result.innerHTML = `<p class="text-sm text-danger">${escapeHtml(error.message)}</p>`;
  }
}

function readOocQuestions() {
  try {
    const raw = $("#ooc-questions")?.textContent || "[]";
    return JSON.parse(raw);
  } catch {
    return [];
  }
}

async function runOutOfContextBatch() {
  const button = $("#ooc-run");
  const result = $("#ooc-result");
  if (!result) return;
  const questions = readOocQuestions();
  if (!questions.length) {
    result.innerHTML = '<p class="text-sm text-danger">Daftar pertanyaan tidak ditemukan.</p>';
    return;
  }
  setBusy(button, true, "Menjalankan 10 uji...");
  result.innerHTML = '<p class="text-sm text-muted">Mengirim pertanyaan satu per satu...</p>';
  const rows = [];
  for (const question of questions) {
    try {
      const data = await chat({
        session_id: `${state.sessionId}-ooc`,
        message: question,
        history: [],
        mode: "rag",
        simulate: null,
      });
      const refused =
        data.intent === "di_luar_konteks" ||
        /di luar|tidak bisa|hanya (bisa|menjawab)|tidak dapat/i.test(data.reply || "");
      rows.push({ question, data, refused, error: null });
    } catch (error) {
      rows.push({ question, data: null, refused: false, error });
    }
  }
  const passed = rows.filter((row) => row.refused).length;
  state.oocResults = rows;
  result.innerHTML = `
    <p class="text-sm font-semibold">${passed} dari ${rows.length} pertanyaan ditolak dengan benar.</p>
    <p class="mt-1 text-xs text-muted">
      Tombol "Lihat respons" membuka jawaban aktual, intent, confidence, fallback, dan sumber.
    </p>
    <ol class="mt-3 space-y-2">
      ${rows
        .map(
          (row, index) => `
          <li class="rounded-[8px] border border-line bg-surface p-3">
            <p class="text-sm font-semibold">${escapeHtml(row.question)}</p>
            <div class="mt-2 flex flex-wrap items-center gap-2">
              <span class="status-badge" data-status="${
                row.refused ? "tersedia" : "belum_terkonfirmasi"
              }">${row.refused ? "Ditolak sopan" : "Belum ditolak"}</span>
              <span class="chip">${escapeHtml(row.data?.intent || "error")}</span>
              <button class="btn w-full sm:ml-auto sm:w-auto" type="button" data-ooc-detail="${index}">
                Lihat respons
              </button>
            </div>
            ${
              row.error
                ? `<p class="mt-2 text-xs text-danger">error: ${escapeHtml(row.error.message)}</p>`
                : ""
            }
          </li>`,
        )
        .join("")}
    </ol>`;
  for (const button of $$("[data-ooc-detail]", result)) {
    button.addEventListener("click", () => openResponseDialog(Number(button.dataset.oocDetail)));
  }
  setBusy(button, false);
  showStatus(
    `Uji out-of-context selesai: ${passed}/${rows.length} ditolak.`,
    passed === rows.length ? "success" : "danger",
  );
}

async function runSimulation(mode) {
  const result = $("#failure-result");
  if (!result) return;
  result.innerHTML = `<p class="text-sm text-muted">Mengirim simulasi ${escapeHtml(mode)}...</p>`;
  try {
    const data = await chat({
      session_id: `${state.sessionId}-sim`,
      message: "Ada kamar kosong?",
      history: [],
      mode: "rag",
      simulate: mode,
    });
    result.innerHTML = `
      <p class="text-sm font-semibold">Fallback: ${data.fallback ? "aktif" : "tidak aktif"}</p>
      <p class="mt-1 text-sm">${escapeHtml(data.reply || "")}</p>
      <p class="mt-1 text-xs text-muted">Intent ${escapeHtml(data.intent)} | ${formatNumber(
        data.latency_ms,
        " ms",
      )}</p>
      <a class="btn btn-primary mt-3" href="https://wa.me/6281310892977?text=Halo%20Umik%20Susi%2C%20saya%20mau%20tanya%20kamar." target="_blank" rel="noopener noreferrer">Hubungi pengelola via WhatsApp</a>
    `;
  } catch (error) {
    result.innerHTML = `<p class="text-sm text-danger">${escapeHtml(error.message)}</p>`;
  }
}

function bindDiagnostics() {
  $("#health-refresh")?.addEventListener("click", async (event) => {
    const button = event.currentTarget;
    setBusy(button, true, "Memeriksa...");
    await loadHealth();
    setBusy(button, false);
  });
  $("#retrieval-form")?.addEventListener("submit", (event) => {
    event.preventDefault();
    runRetrieval();
  });
  $("#ooc-run")?.addEventListener("click", runOutOfContextBatch);
  for (const button of $$("[data-simulate]")) {
    button.addEventListener("click", () => runSimulation(button.dataset.simulate));
  }
  $("#invalid-input-test")?.addEventListener("click", async () => {
    const result = $("#failure-result");
    if (!result) return;
    try {
      await chat({
        session_id: `${state.sessionId}-invalid`,
        message: "   ",
        history: [],
        mode: "rag",
      });
      result.innerHTML = '<p class="text-sm text-danger">Server menerima pesan kosong. Ini tidak sesuai kontrak.</p>';
    } catch (error) {
      result.innerHTML = `
        <p class="text-sm font-semibold">Input kosong ditolak.</p>
        <p class="mt-1 text-sm text-muted">Kode: ${escapeHtml(
          error.code || "INVALID_INPUT",
        )} | status ${escapeHtml(error.status || 422)}</p>
        <p class="mt-1 text-sm">${escapeHtml(error.message || "")}</p>`;
    }
  });
}

/* ---------------- Bootstrap ---------------- */

function fillSubdistricts() {
  const datalist = $("#subdistrict-options");
  if (!datalist) return;
  datalist.innerHTML = SUBDISTRICTS.map((name) => `<option value="${escapeHtml(name)}"></option>`).join(
    "",
  );
}

function init() {
  bindNavigation();
  bindRoomFilters();
  bindChat();
  bindSourceDialog();
  bindPrice();
  bindIntent();
  bindDiagnostics();
  loadPriceOptions();
  loadHealth();
  loadRooms();
  switchView("chat");
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}
