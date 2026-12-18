const $ = s => document.querySelector(s);
const S = { searchToken: 0, gender: "Women", photoId: null, body: null, profile: null, occasion: "college",
            filters: {}, outfits: [], cur: null, swapSlot: null, rated: 0 };

async function api(url, body) {
  const opt = body instanceof FormData ? { method: "POST", body }
            : body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  const r = await fetch(url, opt);
  const j = await r.json().catch(() => ({ error: "Server error" }));
  if (!r.ok) throw new Error(j.error || "Request failed");
  return j;
}
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(t._h); t._h = setTimeout(() => t.hidden = true, 2600); }
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pretty = s => s.replace(/_/g, " ");

// ---------- step 1: photo ----------
$("#photo").addEventListener("change", e => {
  const f = e.target.files[0]; if (!f) return;
  $("#preview").src = URL.createObjectURL(f); $("#preview").hidden = false; $("#drop-text").hidden = true;
  $("#analyze").disabled = false;
});
$("#gender").addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b) return;
  document.querySelectorAll("#gender button").forEach(x => x.classList.toggle("on", x === b));
  S.gender = b.dataset.v; fillShapes();
  if (S.profile) { S.profile.gender = S.gender; S.profile.body_shape = SHAPES[S.gender][0]; syncProfileForm(); }
});
function fillShapes() {
  $("#p-shape").innerHTML = SHAPES[S.gender].map(s => `<option value="${s}">${pretty(s)}</option>`).join("");
}
$("#analyze").addEventListener("click", async () => {
  const f = $("#photo").files[0]; if (!f) return;
  const fd = new FormData(); fd.append("photo", f); fd.append("gender", S.gender);
  $("#analyze").disabled = true; $("#analyze").textContent = "Analysing…";
  try {
    const r = await api("/api/analyze", fd);
    S.photoId = r.photo_id; S.body = r.body; S.profile = r.profile;
    showProfile(r);
  } catch (e) { toast(e.message); }
  $("#analyze").disabled = false; $("#analyze").textContent = "Analyse my photo";
});
$("#manual").addEventListener("click", () => {
  S.profile = { gender: S.gender, body_shape: SHAPES[S.gender][0], build: "average", skin_depth: "medium", undertone: "neutral" };
  S.body = null; showProfile(null);
});

// ---------- step 2: profile ----------
function showProfile(r) {
  fillShapes(); syncProfileForm();
  const notes = [];
  if (r) {
    if (r.body.ok) { $("#annotated").src = r.body.annotated; $("#annotated").hidden = false;
      notes.push(`Body: ${r.body.silhouette_method}, classifier: ${r.body.classifier}. Shoulder/hip ${r.body.features.shoulder_hip}, waist/hip ${r.body.features.waist_hip}.`);
    } else notes.push("Body: " + r.body.reason);
    if (r.skin.ok) { $("#skin-swatch").style.background = r.skin.skin_hex;
      notes.push(`Skin: ITA ${r.skin.ita}° (${r.skin.ita_class}), hue ${r.skin.hue_angle}°, via K-Means in LAB.`);
    } else notes.push("Skin: " + r.skin.reason + " Pick your tone below.");
  } else { $("#annotated").hidden = true; }
  $("#analysis-notes").textContent = notes.join(" ");
  $("#step-profile").hidden = false; $("#step-ask").hidden = false; $("#step-live").hidden = false;
  $("#step-profile").scrollIntoView({ behavior: "smooth" });
}
function syncProfileForm() {
  $("#p-shape").value = S.profile.body_shape; $("#p-build").value = S.profile.build;
  $("#p-depth").value = S.profile.skin_depth; $("#p-tone").value = S.profile.undertone;
}
[["#p-shape", "body_shape"], ["#p-build", "build"], ["#p-depth", "skin_depth"], ["#p-tone", "undertone"]].forEach(([sel, key]) =>
  $(sel).addEventListener("change", async e => {
    const before = S.profile[key]; S.profile[key] = e.target.value;
    if (key === "body_shape" && S.body && S.body.ok) {
      const r = await api("/api/profile/correct", { gender: S.gender, features: S.body.features,
        predicted_shape: S.body.body_shape, corrected_shape: e.target.value });
      toast(r.body_classifier ? `Body classifier retrained on ${r.body_classifier.samples} corrections` : "Correction saved for training");
    }
    if (S.outfits.length) recommend();
  }));

// ---------- step 3: ask ----------
document.querySelectorAll("#presets .chip").forEach(c => c.addEventListener("click", () => {
  document.querySelectorAll("#presets .chip").forEach(x => x.classList.toggle("on", x === c));
  S.occasion = c.dataset.occ; S.filters = JSON.parse(c.dataset.filters || "{}"); syncFilters(); recommend();
}));
$("#ask-btn").addEventListener("click", ask);
$("#question").addEventListener("keydown", e => { if (e.key === "Enter") ask(); });
async function ask() {
  const text = $("#question").value.trim(); if (!text) return;
  const r = await api("/api/question", { text });
  S.occasion = r.occasion; S.filters = r.filters; syncFilters();
  if (!r.matched) toast("Didn't catch the occasion; showing everyday outfits");
  recommend();
}
function syncFilters() {
  $("#f-occ").value = S.occasion; $("#f-style").value = S.filters.style || "";
  $("#f-solid").checked = !!S.filters.solid_only;
  const avoid = new Set(S.filters.avoid_colours || []);
  document.querySelectorAll("#f-avoid .cdot").forEach(d => d.classList.toggle("on", avoid.has(d.dataset.c)));
}
$("#f-avoid").addEventListener("click", e => { const d = e.target.closest(".cdot"); if (d) d.classList.toggle("on"); });
$("#apply-filters").addEventListener("click", () => {
  S.occasion = $("#f-occ").value;
  S.filters = { style: $("#f-style").value || undefined, solid_only: $("#f-solid").checked || undefined,
    avoid_colours: [...document.querySelectorAll("#f-avoid .cdot.on")].map(d => d.dataset.c) };
  recommend();
});

// ---------- step 4: results ----------
async function recommend() {
  $("#results").hidden = false; $("#outfits").innerHTML = `<div class="spinner"></div>`;
  const r = await api("/api/recommend", { profile: S.profile, occasion: S.occasion, filters: S.filters });
  S.outfits = r.outfits;
  $("#results-meta").textContent = `${pretty(r.profile.body_shape)} · ${r.profile.build} · ${r.profile.skin_depth} skin, ${r.profile.undertone} undertone · ${S.occasion} · ranked by ${r.model}`;
  $("#outfits").innerHTML = r.outfits.length ? r.outfits.map((o, i) => `
    <div class="outfit" data-i="${i}">
      <div class="pics">${o.items.map(it => `<img src="${esc(it.image)}" alt="${esc(it.name)}" loading="lazy">`).join("")}</div>
      <div class="meta"><span class="badge">${o.score.toFixed(1)} / 5 predicted</span>
        <div class="names">${o.items.map(it => esc(it.name)).join(" + ")}</div>
        ${o.reasons[0] ? `<div class="why">✓ ${esc(o.reasons[0])}</div>` : ""}</div>
    </div>`).join("") : `<p class="muted">No outfits match these filters. Try removing some.</p>`;
  $("#results").scrollIntoView({ behavior: "smooth" });
}
$("#outfits").addEventListener("click", e => { const c = e.target.closest(".outfit"); if (c) openOutfit(+c.dataset.i); });

// ---------- outfit detail ----------
function openOutfit(i) {
  S.cur = JSON.parse(JSON.stringify(S.outfits[i])); S.curIndex = i; S.swapSlot = null;
  $("#alts").hidden = true; setStars(0);
  $("#tryon-box").innerHTML = `<span class="muted">Press "Try it on" to see this outfit on you</span>`;
  renderDetail(); $("#modal").hidden = false;
}
function renderDetail() {
  const o = S.cur;
  $("#d-score").textContent = `${o.score.toFixed(1)} / 5 predicted`;
  $("#d-reasons").textContent = o.reasons.join(" · ");
  $("#d-items").innerHTML = o.items.map((it, k) => `
    <div class="item"><img src="${esc(it.image)}" alt="">
      <div class="info"><div class="nm">${esc(it.name)}</div>
        <div class="muted small">${esc(it.article)} · ${pretty(it.fit)} · ${pretty(it.pattern)} · model score ${(+it.score).toFixed(1)}</div></div>
      <div class="acts">
        <button class="btn-s" data-swap="${k}">Change ${it.slot === "onepiece" ? "dress" : it.slot === "footwear" ? "shoes" : it.slot}</button>
        <a class="btn-s" href="${esc(it.shop_url)}" target="_blank" rel="noopener" data-shop="${esc(it.id)}">Shop similar ↗</a>
      </div></div>`).join("");
}
$("#d-items").addEventListener("click", async e => {
  const sw = e.target.closest("[data-swap]");
  const sh = e.target.closest("[data-shop]");
  if (sh) event_("shop", [sh.dataset.shop]);
  if (!sw) return;
  const k = +sw.dataset.swap; S.swapSlot = k; const it = S.cur.items[k];
  $("#alts").hidden = false; $("#alts-title").textContent = `Swap ${it.article.toLowerCase()}`;
  $("#alt-search").value = ""; $("#alt-row").innerHTML = `<div class="spinner"></div>`;
  const r = await api("/api/alternatives", { profile: S.profile, occasion: S.occasion, filters: S.filters,
    outfit_ids: S.cur.items.map(x => x.id), slot: it.slot });
  renderAlts(r.alternatives);
});
function renderAlts(list) {
  $("#alt-row").innerHTML = list.length ? list.map(a => `
    <button class="alt" data-alt='${esc(JSON.stringify(a))}'><img src="${esc(a.image)}" alt="">
      <div class="t">${esc(a.name)}</div><div class="muted small">${a.outfit_score ? a.outfit_score.toFixed(1) + " outfit" : ""}</div></button>`).join("")
    : `<span class="muted small">Nothing found</span>`;
}
let searchT;
$("#alt-search").addEventListener("input", e => {
  clearTimeout(searchT); const q = e.target.value.trim(); if (q.length < 2) return;
  const token = ++S.searchToken;
  searchT = setTimeout(async () => {
    const slot = S.cur.items[S.swapSlot].slot;
    const r = await api(`/api/search?q=${encodeURIComponent(q)}&gender=${S.profile.gender}&slot=${slot}`);
    if (token === S.searchToken) renderAlts(r.results);  // ignore answers that arrive after a newer search
  }, 250);
});
$("#alt-row").addEventListener("click", e => {
  const b = e.target.closest(".alt"); if (!b) return;
  const a = JSON.parse(b.dataset.alt); const old = S.cur.items[S.swapSlot];
  event_("swap_out", [old.id]); event_("swap_in", [a.id]);
  S.cur.items[S.swapSlot] = { ...a, score: a.score ?? old.score };
  if (a.outfit_score) S.cur.score = a.outfit_score;
  S.outfits[S.curIndex] = JSON.parse(JSON.stringify(S.cur));
  $("#alts-title").textContent = `Swap ${a.article.toLowerCase()}`;
  renderDetail(); toast("Swapped. Noted what you prefer");
});
$("#tryon-btn").addEventListener("click", async () => {
  if (!TRYON) {
    $("#tryon-box").innerHTML = `<div class="pics">${S.cur.items.map(it => `<img src="${esc(it.image)}" style="width:48%;margin:1%">`).join("")}</div>`;
    toast("Try-on is off. Showing the garments instead"); return;
  }
  if (!S.photoId) { toast("Upload your photo first to use try-on"); return; }
  $("#tryon-box").innerHTML = `<div><div class="spinner"></div><span class="muted">Dressing you… (10–40 s)</span></div>`;
  try {
    const { job } = await api("/api/tryon", { photo_id: S.photoId, item_ids: S.cur.items.map(x => x.id),
      profile: S.profile, occasion: S.occasion });
    const poll = async () => {
      const s = await api(`/api/tryon/${job}`);
      if (s.status === "running") return setTimeout(poll, 2000);
      if (s.status === "done") $("#tryon-box").innerHTML = `<img src="${esc(s.image)}" alt="Try-on result">`;
      else { $("#tryon-box").innerHTML = `<span class="muted">Try-on failed: ${esc(s.error)}</span>`; }
    };
    poll();
  } catch (e) { $("#tryon-box").innerHTML = `<span class="muted">${esc(e.message)}</span>`; }
});
function setStars(n) { document.querySelectorAll("#stars button").forEach(b => b.classList.toggle("on", +b.dataset.r <= n)); }
$("#stars").addEventListener("click", async e => {
  const b = e.target.closest("button"); if (!b) return; const r = +b.dataset.r; setStars(r);
  const res = await event_("rate", S.cur.items.map(x => x.id), r);
  toast(res && res.retraining ? "Thanks! The model is retraining with your rating" : "Thanks! Rating saved");
});
async function event_(action, ids, rating) {
  try { return await api("/api/event", { action, item_ids: ids, rating, profile: S.profile, occasion: S.occasion }); }
  catch (e) { console.warn(e); }
}
$("#close").addEventListener("click", () => { $("#modal").hidden = true; recommendRefreshCard(); });
$("#modal").addEventListener("click", e => { if (e.target.id === "modal") { $("#modal").hidden = true; recommendRefreshCard(); } });
function recommendRefreshCard() {
  const card = document.querySelector(`.outfit[data-i="${S.curIndex}"]`); if (!card) return;
  const o = S.outfits[S.curIndex];
  card.querySelector(".pics").innerHTML = o.items.map(it => `<img src="${esc(it.image)}" alt="">`).join("");
  card.querySelector(".names").textContent = o.items.map(it => it.name).join(" + ");
}
fillShapes();

// ---------- live shopping search ----------
function liveUrl(q, slot) {
  const p = new URLSearchParams({ q, ...S.profile, occasion: S.occasion });
  if (slot) p.set("slot", slot);
  return "/api/live_search?" + p;
}
$("#live-btn").addEventListener("click", liveSearch);
$("#live-q").addEventListener("keydown", e => { if (e.key === "Enter") liveSearch(); });
async function liveSearch() {
  const q = $("#live-q").value.trim(); if (!q) return;
  if (!LIVE) { toast("Live search is off: add SERPAPI_KEY or SERPER_API_KEY to .env"); return; }
  $("#live-results").innerHTML = `<div class="spinner"></div>`;
  try {
    const r = await api(liveUrl(q));
    S.live = r.results;
    $("#live-results").innerHTML = r.results.length ? r.results.map((it, i) => `
      <div class="outfit" data-live="${i}"><div class="pics one"><img src="${esc(it.image)}" alt=""></div>
        <div class="meta"><span class="badge">${it.score.toFixed(1)} / 5 for you</span>
          <div class="names">${esc(it.name)}</div>
          <div class="why">${esc(it.price || "")} ${it.store ? "· " + esc(it.store) : ""}</div></div></div>`).join("")
      : `<p class="muted">No results</p>`;
  } catch (e) { $("#live-results").innerHTML = `<p class="muted">${esc(e.message)}</p>`; }
}
$("#live-results").addEventListener("click", e => {
  const c = e.target.closest("[data-live]"); if (!c) return;
  const it = S.live[+c.dataset.live];
  S.outfits.push({ score: it.score, reasons: [`${it.price || ""} ${it.store ? "at " + it.store : ""}`.trim()], items: [it] });
  openOutfit(S.outfits.length - 1);
});
$("#alt-live").addEventListener("click", async () => {
  const q = $("#alt-search").value.trim();
  if (!q) { toast("Type what you want first, e.g. black joggers"); return; }
  if (!LIVE) { toast("Live search is off: add SERPAPI_KEY or SERPER_API_KEY to .env"); return; }
  clearTimeout(searchT); const token = ++S.searchToken;
  $("#alt-row").innerHTML = `<div class="spinner"></div>`;
  try { const r = await api(liveUrl(q, S.cur.items[S.swapSlot].slot)); if (token === S.searchToken) renderAlts(r.results); }
  catch (e) { $("#alt-row").innerHTML = `<span class="muted small">${esc(e.message)}</span>`; }
});
