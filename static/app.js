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
async function uploadPhoto(file, analyse = true) {  // sends the photo for analysis; also gives the server a copy for try-on
  const fd = new FormData(); fd.append("photo", file); fd.append("gender", S.gender);
  if (!analyse) fd.append("analyse", "0");  // copy only, no analysis: much faster
  const r = await api("/api/analyze", fd);
  S.photoFile = file; S.photoId = r.photo_id;
  return r;
}
$("#analyze").addEventListener("click", async () => {
  const f = $("#photo").files[0]; if (!f) return;
  $("#analyze").disabled = true; $("#analyze").textContent = "Analysing…";
  try {
    const r = await uploadPhoto(f);
    S.body = r.body; S.profile = r.profile; S.photoKey = r.photo_id;
    showProfile(r);
    addPhoto({ key: r.photo_id, src: await shrink(URL.createObjectURL(f)), gender: S.gender,
               analysis: { body: { ...r.body, annotated: undefined }, skin: r.skin, profile: r.profile } });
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
    $("#annotated").hidden = !r.body.annotated;
    if (r.body.annotated) $("#annotated").src = r.body.annotated;
    if (r.body.ok) {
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
        ${it.source === "live" ? "" : `<button class="btn-s real" data-real="${k}">Find real ones</button>`}
        <button class="btn-s wd ${inWardrobe(it.id) ? "on" : ""}" data-wd="${k}">${inWardrobe(it.id) ? "✓ In wardrobe" : "+ Wardrobe"}</button>
        <a class="btn-s" href="${esc(it.shop_url)}" target="_blank" rel="noopener" data-shop="${esc(it.id)}">${it.source === "live" ? "Shop ↗" : "Shop similar ↗"}</a>
      </div></div>`).join("");
}
function realQuery(it) {  // e.g. "lavender slim fit formal shirt"
  return it.name.toLowerCase();
}
$("#d-items").addEventListener("click", async e => {
  const sw = e.target.closest("[data-swap]");
  const sh = e.target.closest("[data-shop]");
  const rl = e.target.closest("[data-real]");
  const wd = e.target.closest("[data-wd]");
  if (sh) event_("shop", [sh.dataset.shop]);
  if (wd) { toggleWardrobe(S.cur.items[+wd.dataset.wd]); renderDetail(); return; }
  if (rl) {
    const k = +rl.dataset.real; const it = S.cur.items[k];
    if (!LIVE) { window.open(it.shop_url, "_blank", "noopener"); toast("Live search is off, so this opens Google Shopping"); return; }
    S.swapSlot = k; $("#alts").hidden = false;
    $("#alts-title").textContent = `Real ${it.article.toLowerCase()}s like this`;
    $("#alt-search").value = realQuery(it);
    $("#alts").scrollIntoView({ behavior: "smooth", block: "nearest" });
    return liveAlts(realQuery(it));
  }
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
// Try-on model picker: Runpod P-Image Edit by default, the choice is remembered
const TRYON_KEY = "stylist_tryon_model_v1";
function tryonModel() {
  const saved = localStorage.getItem(TRYON_KEY);
  if (TRYON_PROVIDERS.includes(saved)) return saved;
  return TRYON_PROVIDERS.includes("runpod") ? "runpod" : (TRYON_PROVIDERS[0] || "runpod");
}
document.querySelectorAll('input[name="tryon-model"]').forEach(r => {
  r.checked = r.value === tryonModel();
  r.addEventListener("change", () => { localStorage.setItem(TRYON_KEY, r.value);
    toast(`Try-on will use ${r.value === "runpod" ? "Runpod · P-Image Edit" : "Runware · Pruna Try-On"}`); });
});
$("#tryon-btn").addEventListener("click", async () => {
  if (!TRYON) {
    $("#tryon-box").innerHTML = `<div class="pics">${S.cur.items.map(it => `<img src="${esc(it.image)}" style="width:48%;margin:1%">`).join("")}</div>`;
    toast("Try-on is off. Showing the garments instead"); return;
  }
  if (!S.photoId && !S.photoFile) { toast("Upload your photo first to use try-on"); return; }
  const model = tryonModel();
  $("#tryon-box").innerHTML = `<div><div class="spinner"></div><span class="muted">Dressing you with ${model === "runpod" ? "Runpod · P-Image Edit… (about 5 s)" : "Runware · Pruna Try-On… (about 10 s)"}</span></div>`;
  const started = Date.now();
  const startJob = () => api("/api/tryon", { photo_id: S.photoId, item_ids: S.cur.items.map(x => x.id),
    items: S.cur.items.filter(x => x.source === "live"), profile: S.profile, occasion: S.occasion, provider: model });
  const fail = msg => { $("#tryon-box").innerHTML = `<span class="muted">Try-on failed: ${esc(msg)}. Press "Try it on" again.</span>`; };
  try {
    let job;
    if (!S.photoId) await uploadPhoto(S.photoFile, false);  // photo picked from history: give the server a copy
    try { ({ job } = await startJob()); }
    catch (e) {  // the free server restarts when idle and forgets uploads: send the photo again, then retry
      if (!S.photoFile || !/photo/i.test(e.message)) throw e;
      await uploadPhoto(S.photoFile, false); ({ job } = await startJob());
    }
    const poll = async () => {
      let s;
      try { s = await api(`/api/tryon/${job}`); } catch (e) { return fail(e.message); }
      if (s.status === "running") return Date.now() - started > 90000 ? fail("it took too long") : setTimeout(poll, 1000);
      if (s.status === "done") {
        const by = s.provider_label ? ` with ${s.provider_label}${s.fallback ? " (backup, the chosen model failed)" : ""}` : "";
        showTryon(s.image, `Done in ${s.seconds} s${by} · saved to your looks`);
        addLook({ image: s.image, outfit: JSON.parse(JSON.stringify(S.cur)), occasion: S.occasion, seconds: s.seconds, model: s.provider_label });
      }
      else fail(s.error);
    };
    poll();
  } catch (e) { fail(e.message); }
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
async function liveAlts(q) {
  clearTimeout(searchT); const token = ++S.searchToken;
  $("#alt-row").innerHTML = `<div class="spinner"></div>`;
  try {
    const r = await api(liveUrl(q, S.cur.items[S.swapSlot].slot));
    if (token !== S.searchToken) return;
    if (r.results.length) renderAlts(r.results);
    else $("#alt-row").innerHTML = `<span class="muted small">No real products found for "${esc(q)}". Try fewer words.</span>`;
  } catch (e) { $("#alt-row").innerHTML = `<span class="muted small">${esc(e.message)}</span>`; }
}
$("#alt-live").addEventListener("click", () => {
  const q = $("#alt-search").value.trim();
  if (!q) { toast("Type what you want first, e.g. black joggers"); return; }
  if (!LIVE) { toast("Live search is off: add SERPAPI_KEY or SERPER_API_KEY to .env"); return; }
  liveAlts(q);
});

// ---------- history: your photos and looks, kept in this browser ----------
const HKEY = "stylist_history_v1";
function loadH() { try { return JSON.parse(localStorage.getItem(HKEY)) || { photos: [], looks: [] }; } catch { return { photos: [], looks: [] }; } }
let H = loadH();
function saveH() {
  for (;;) {  // browser storage is ~5 MB: drop the oldest entries until it fits
    try { localStorage.setItem(HKEY, JSON.stringify(H)); break; }
    catch (e) { if (H.looks.length > 1) H.looks.pop(); else if (H.photos.length > 1) H.photos.pop(); else break; }
  }
  renderHistory();
}
async function shrink(src, max = 640) {  // small JPEG data URL, so many photos fit in storage
  const img = new Image(); img.crossOrigin = "anonymous"; img.src = src; await img.decode();
  const k = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
  const c = document.createElement("canvas"); c.width = Math.round(img.naturalWidth * k); c.height = Math.round(img.naturalHeight * k);
  c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
  return c.toDataURL("image/jpeg", 0.85);
}
async function keepImage(url) {  // try-on links can expire, so keep a copy when the browser allows it
  try { return await shrink(url, 900); } catch { return url; }
}
function addPhoto(p) {
  H.photos = [{ ...p, date: Date.now() }, ...H.photos.filter(x => x.key !== p.key)].slice(0, 8); saveH();
}
async function addLook(l) {
  const look = { ...l, id: Date.now().toString(36), date: Date.now(), photoKey: S.photoKey, image: await keepImage(l.image) };
  H.looks = [look, ...H.looks].slice(0, 20); saveH();
}
const when = t => new Date(t).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
function renderHistory() {
  $("#photo-history").hidden = !H.photos.length;
  $("#hist-photos").innerHTML = H.photos.map((p, i) => `
    <button class="hist" data-ph="${i}" title="${p.demo ? "Demo photo" : "Uploaded " + when(p.date)}">
      <img src="${esc(p.src)}" alt=""><span>${p.demo ? "Demo" : when(p.date)}</span></button>`).join("");
  $("#step-looks").hidden = !H.looks.length;
  $("#looks").innerHTML = H.looks.map((l, i) => `
    <div class="outfit look" data-look="${i}"><div class="pics one"><img src="${esc(l.image)}" alt="Try-on" loading="lazy"></div>
      <div class="meta"><span class="badge">${l.demo ? "Demo" : when(l.date)}</span>
        <div class="names">${l.outfit.items.map(it => esc(it.name)).join(" + ")}</div></div></div>`).join("");
}
async function usePhoto(p) {
  S.gender = p.gender;
  document.querySelectorAll("#gender button").forEach(x => x.classList.toggle("on", x.dataset.v === p.gender));
  $("#preview").src = p.src; $("#preview").hidden = false; $("#drop-text").hidden = true;
  const blob = await (await fetch(p.src)).blob();
  S.photoFile = new File([blob], "photo.jpg", { type: blob.type || "image/jpeg" });
  S.photoId = null; S.photoKey = p.key;
  S.body = p.analysis.body; S.profile = { ...p.analysis.profile };
  showProfile(p.analysis);
}
$("#hist-photos").addEventListener("click", e => { const b = e.target.closest("[data-ph]"); if (b) usePhoto(H.photos[+b.dataset.ph]); });
function openLook(l) {
  S.outfits.push(JSON.parse(JSON.stringify(l.outfit)));
  openOutfit(S.outfits.length - 1);
  showTryon(l.image, l.demo ? "Demo try-on, made earlier with these real products" : `Saved try-on · ${when(l.date)}`);
}
$("#looks").addEventListener("click", e => { const c = e.target.closest("[data-look]"); if (c) openLook(H.looks[+c.dataset.look]); });
$("#clear-history").addEventListener("click", () => {
  if (!confirm("Remove your saved photos and looks from this browser?")) return;
  H = { photos: [], looks: [], seeded: true }; saveH();
});

// ---------- full-size try-on viewer ----------
function showTryon(src, caption) {
  $("#tryon-box").innerHTML = `<img src="${esc(src)}" alt="Try-on result" class="zoomable" title="Tap to view full size">
    <div class="muted small">${esc(caption || "")} · tap to view full size</div>`;
}
$("#tryon-box").addEventListener("click", e => { const img = e.target.closest("img.zoomable"); if (img) openLightbox(img.src); });
function openLightbox(src) {
  $("#lb-img").src = src; $("#lb-dl").href = src; $("#lightbox").hidden = false;
}
$("#lightbox").addEventListener("click", e => { if (e.target.id !== "lb-dl") $("#lightbox").hidden = true; });
document.addEventListener("keydown", e => { if (e.key === "Escape") $("#lightbox").hidden = true; });

// ---------- demo: a stock photo with everything already done ----------
async function seedDemo() {
  if (H.seeded) return;
  try {
    const d = await api("/api/demo");
    H.photos.push({ key: "demo", demo: true, src: d.photo, gender: d.gender, analysis: d.analysis, date: 0 });
    H.looks.push({ id: "demo", demo: true, date: 0, photoKey: "demo", image: d.tryon, outfit: d.outfit, occasion: d.occasion });
    H.seeded = true; saveH();
  } catch (e) { console.warn("demo", e); }
}
$("#demo-btn").addEventListener("click", async () => {
  await seedDemo();
  const p = H.photos.find(x => x.demo), l = H.looks.find(x => x.demo);
  if (!p || !l) { toast("Demo isn't available"); return; }
  await usePhoto(p);
  const chip = document.querySelector(`#presets .chip[data-occ="${l.occasion}"]`);
  if (chip) chip.click();
  openLook(l);
});
seedDemo(); renderHistory();

// ---------- wardrobe: items you saved, kept in this browser ----------
const WKEY = "stylist_wardrobe_v1";
let W = (() => { try { return JSON.parse(localStorage.getItem(WKEY)) || []; } catch { return []; } })();
const inWardrobe = id => W.some(x => x.id === id);
function saveW() { try { localStorage.setItem(WKEY, JSON.stringify(W)); } catch { toast("Browser storage is full"); } renderWardrobe(); }
function toggleWardrobe(it) {
  if (inWardrobe(it.id)) { W = W.filter(x => x.id !== it.id); toast("Removed from your wardrobe"); }
  else { W = [{ ...it, added: Date.now() }, ...W]; toast("Added to your wardrobe"); }
  saveW();
}
const slotName = s => s === "onepiece" ? "Dresses" : s === "footwear" ? "Shoes" : s === "top" ? "Tops" : s === "bottom" ? "Bottoms" : s;
function renderWardrobe() {
  $("#step-wardrobe").hidden = !W.length;
  const slots = ["top", "bottom", "onepiece", "footwear"].filter(sl => W.some(x => x.slot === sl));
  $("#wardrobe").innerHTML = slots.map(sl => `
    <div class="wd-slot"><b>${slotName(sl)}</b><div class="wd-row">${W.filter(x => x.slot === sl).map(it => `
      <div class="wd-item ${S.wdPick?.[it.slot] === it.id ? "picked" : ""}" data-wid="${esc(it.id)}" title="Tap to pick for try-on">
        <img src="${esc(it.image)}" alt="" loading="lazy">
        <div class="t">${esc(it.name)}</div>
        <div class="muted small">${esc(it.price || (it.source === "live" ? "" : "Style idea"))}${it.store ? " · " + esc(it.store) : ""}</div>
        <div class="wd-acts"><a href="${esc(it.shop_url)}" target="_blank" rel="noopener">Shop ↗</a>
          <button class="link small" data-wdel="${esc(it.id)}">Remove</button></div>
      </div>`).join("")}</div></div>`).join("");
  const n = Object.values(S.wdPick || {}).filter(Boolean).length;
  $("#wd-tryon").disabled = !n;
  $("#wd-tryon").textContent = n ? `Wear these ${n} together` : "Tap items to wear them together";
}
$("#wardrobe").addEventListener("click", e => {
  const del = e.target.closest("[data-wdel]");
  if (del) { W = W.filter(x => x.id !== del.dataset.wdel); if (S.wdPick) for (const k in S.wdPick) if (S.wdPick[k] === del.dataset.wdel) delete S.wdPick[k]; saveW(); return; }
  if (e.target.closest("a")) return;
  const c = e.target.closest("[data-wid]"); if (!c) return;
  const it = W.find(x => x.id === c.dataset.wid); S.wdPick = S.wdPick || {};
  // one item per slot; a dress replaces top + bottom and the other way round
  if (S.wdPick[it.slot] === it.id) delete S.wdPick[it.slot];
  else {
    S.wdPick[it.slot] = it.id;
    if (it.slot === "onepiece") { delete S.wdPick.top; delete S.wdPick.bottom; }
    if (it.slot === "top" || it.slot === "bottom") delete S.wdPick.onepiece;
  }
  renderWardrobe();
});
$("#wd-tryon").addEventListener("click", () => {
  const items = ["top", "bottom", "onepiece", "footwear"].map(sl => S.wdPick?.[sl]).filter(Boolean)
    .map(id => W.find(x => x.id === id)).filter(Boolean);
  if (!items.length) return;
  if (!S.profile) { toast("Pick a photo first (or tap See a demo)"); $("#step-photo").scrollIntoView({ behavior: "smooth" }); return; }
  const score = items.reduce((a, x) => a + (+x.score || 4), 0) / items.length;
  S.outfits.push({ score, reasons: ["from your wardrobe"], items: JSON.parse(JSON.stringify(items)) });
  openOutfit(S.outfits.length - 1);
});
renderWardrobe();
