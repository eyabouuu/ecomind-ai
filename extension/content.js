// Widget EcoMind injecté dans ChatGPT / Claude / Gemini.
// Il lit le prompt tapé dans la page et propose de le traiter avec EcoMind.
(() => {
  if (window.__ecomindLoaded) return;
  window.__ecomindLoaded = true;

  // Champ de saisie de la page (les sites changent souvent : on essaie plusieurs sélecteurs)
  const SELECTORS = [
    "#prompt-textarea",
    'div.ProseMirror[contenteditable="true"]',
    "rich-textarea .ql-editor",
    'div[contenteditable="true"][role="textbox"]',
    "textarea",
    'div[contenteditable="true"]',
  ];
  function findInput() {
    for (const s of SELECTORS) {
      for (const el of document.querySelectorAll(s)) {
        const r = el.getBoundingClientRect();
        if (r.width > 40 && r.height > 10 && !el.closest("#ecomind-root")) return el;
      }
    }
    return null;
  }
  const readPrompt = () => {
    const el = findInput();
    return el ? String(el.value ?? el.innerText ?? "").trim() : "";
  };

  /* ---------- DOM (Shadow DOM : le style du site n'interfère pas) ---------- */
  const host = document.createElement("div");
  host.id = "ecomind-root";
  host.style.cssText = "all:initial;position:fixed;right:20px;bottom:20px;z-index:2147483647;";
  const root = host.attachShadow({ mode: "open" });
  root.innerHTML = `
  <style>
    *{box-sizing:border-box;font-family:system-ui,-apple-system,"Segoe UI",sans-serif}.panel,.fab{font-size:14px;line-height:1.45}
    button{font:inherit;color:inherit;cursor:pointer}
    .fab{width:52px;height:52px;border-radius:50%;border:1px solid rgba(255,255,255,.15);background:#0c1311;color:#36c56f;
      display:grid;place-items:center;box-shadow:0 6px 22px rgba(0,0,0,.45),0 0 18px rgba(54,197,111,.35)}
    .fab svg{width:26px;height:26px}
    .panel{position:absolute;right:0;bottom:64px;width:360px;max-height:70vh;overflow:auto;padding:14px;border-radius:16px;
      background:#0c1311;color:#e9f1ec;border:1px solid rgba(255,255,255,.1);box-shadow:0 14px 40px rgba(0,0,0,.55);display:none}
    .panel.open{display:block}
    h3{margin:0 0 10px;font-size:15px;display:flex;align-items:center;gap:8px}
    h3 svg{width:18px;height:18px;color:#36c56f}
    h3 small{margin-left:auto;color:#8d9d95;font-weight:400;font-size:11px}
    textarea{width:100%;resize:vertical;min-height:70px;max-height:160px;padding:10px 12px;border-radius:12px;
      background:rgba(0,0,0,.35);border:1px solid rgba(255,255,255,.14);color:#e9f1ec;font:inherit;outline:0}
    textarea:focus{border-color:#36c56f}
    .row{display:flex;gap:8px;margin-top:8px}
    .btn{padding:9px 14px;border-radius:10px;border:0;background:linear-gradient(180deg,#3ad07a,#25a15a);color:#fff;font-weight:600;font-size:13px}
    .btn:disabled{opacity:.55;cursor:wait}
    .ghost{background:transparent;border:1px solid rgba(255,255,255,.18);color:#c9d6cf;font-weight:500}
    .msg{margin:8px 0 0;font-size:12px;color:#8d9d95}.msg.err{color:#ff7a59}.msg:empty{display:none}
    .ans{margin-top:10px;white-space:pre-wrap;padding:10px 12px;border-radius:10px;background:rgba(0,0,0,.3);border:1px solid rgba(255,255,255,.08);font-size:13px;max-height:200px;overflow:auto}
    .tags{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0;padding:0;list-style:none}
    .tags li{padding:3px 9px;border-radius:999px;font-size:11px;background:rgba(54,197,111,.1);color:#bfeccf;border:1px solid rgba(54,197,111,.25)}
    .stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:10px}
    .stat{padding:8px 10px;border-radius:10px;background:#141e1a;border:1px solid rgba(255,255,255,.08);border-bottom:3px solid}
    .stat b{display:block;font-size:16px}.stat span{font-size:11px;color:#8d9d95}
    .w{border-bottom-color:#3b9eff}.e{border-bottom-color:#f4a62a}.c{border-bottom-color:#36c56f}
    .save{margin:10px 0 0;font-size:12px;color:#cfdcd5;text-align:center}.save b{color:#36c56f}
    .clar{margin-top:10px;padding:10px;border-radius:10px;background:rgba(244,166,42,.08);border:1px solid rgba(244,166,42,.35);font-size:12px}
    .clar p{margin:0 0 8px}.clar .list{display:flex;flex-direction:column;gap:6px;margin-bottom:8px}
    .clar .list button{text-align:left;padding:7px 10px;border-radius:8px;background:rgba(0,0,0,.3);border:1px solid rgba(255,255,255,.14)}
    .clar .list button:hover{border-color:#36c56f}
    [hidden]{display:none!important}
  </style>
  <div class="panel" id="panel" role="dialog" aria-label="EcoMind">
    <h3><svg viewBox="0 0 24 24"><use/></svg>EcoMind<small>Think smarter. Consume less.</small></h3>
    <textarea id="q" placeholder="Votre question (reprise automatiquement depuis la page)…"></textarea>
    <div class="row">
      <button class="btn" id="go">Optimiser avec EcoMind</button>
      <button class="btn ghost" id="grab" title="Relire le texte du champ de la page">Reprendre</button>
    </div>
    <p class="msg" id="msg"></p>
    <div class="clar" id="clar" hidden>
      <p id="clarMsg"></p><div class="list" id="clarList"></div>
      <button class="btn ghost" id="clarKeep">Envoyer tel quel</button>
    </div>
    <div id="res" hidden>
      <div class="ans" id="ans"></div>
      <ul class="tags" id="tags"></ul>
      <div class="stats">
        <div class="stat w"><b id="pw">—</b><span>d'eau</span></div>
        <div class="stat e"><b id="pe">—</b><span>d'énergie</span></div>
        <div class="stat c"><b id="pc">—</b><span>de carbone</span></div>
      </div>
      <p class="save">Vous économisez <b id="sv">—</b> d'eau par requête</p>
      <div class="row"><button class="btn ghost" id="copy">Copier la réponse</button></div>
    </div>
  </div>
  <button class="fab" id="fab" aria-label="Ouvrir EcoMind" title="EcoMind">
    <svg viewBox="0 0 24 24"><path fill="currentColor" d="M20.5 3.5c-8.3.2-14 3.6-14.7 10.6-.1 1.1 0 2.2.3 3.2L3 20.4l1.4 1.1 3.1-3.1c1 .4 2 .6 3.2.5 7-.7 10.3-6.5 9.8-15.4zM9 15.5c2.5-4.2 5.6-6.6 9-7.9-3 2.1-5.7 4.8-7.6 8.3-.5.1-1 .1-1.4-.4z"/></svg>
  </button>`;
  // Même feuille dans le titre du panneau
  root.querySelector("h3 svg").innerHTML = root.querySelector("#fab svg").innerHTML;

  const $ = (id) => root.getElementById(id);
  let answer = "";

  function setMsg(t, err = false) { $("msg").textContent = t; $("msg").className = "msg" + (err ? " err" : ""); }

  function togglePanel(force) {
    const open = force ?? !$("panel").classList.contains("open");
    $("panel").classList.toggle("open", open);
    if (open) { const p = readPrompt(); if (p) $("q").value = p; }
  }

  function showClarify(d) {
    $("clarMsg").textContent = d.raison;
    $("clarList").replaceChildren(...d.suggestions.map((sug) => {
      const b = document.createElement("button");
      b.textContent = sug;
      b.addEventListener("click", () => { $("q").value = sug; run(true); });
      return b;
    }));
    $("clar").hidden = false;
  }

  async function run(skipClarify = false) {
    const prompt = $("q").value.trim();
    if (!prompt) { setMsg("Écrivez d'abord une question dans la page ou ici.", true); return; }
    $("go").disabled = true; $("clar").hidden = true; setMsg("Cache, clarification, optimisation, routage…");
    try {
      const res = await Eco.send({ type: "route", prompt, skipClarify });
      if (res.statut === "clarification") { $("res").hidden = true; showClarify(res); setMsg(""); return; }
      const s = Eco.summarize(res);
      answer = res.reponse;
      $("ans").textContent = res.reponse;
      $("tags").replaceChildren(...s.tags.map((t) => Object.assign(document.createElement("li"), { textContent: t })));
      $("pw").textContent = s.pct.water; $("pe").textContent = s.pct.energy; $("pc").textContent = s.pct.carbon;
      $("sv").textContent = `≈ ${Eco.fmt(s.savedWater, 1)} mL`;
      $("res").hidden = false; setMsg("");
    } catch (e) { setMsg(e.message, true); }
    finally { $("go").disabled = false; }
  }

  $("fab").addEventListener("click", () => togglePanel());
  $("go").addEventListener("click", () => run());
  $("clarKeep").addEventListener("click", () => run(true));
  $("grab").addEventListener("click", () => { const p = readPrompt(); if (p) $("q").value = p; else setMsg("Aucun texte trouvé dans le champ de la page.", true); });
  $("q").addEventListener("keydown", (ev) => { if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) run(); ev.stopPropagation(); });
  $("q").addEventListener("keyup", (ev) => ev.stopPropagation());
  $("copy").addEventListener("click", async () => {
    await navigator.clipboard.writeText(answer);
    $("copy").textContent = "Copié !"; setTimeout(() => ($("copy").textContent = "Copier la réponse"), 1400);
  });
  document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") togglePanel(false); });

  document.documentElement.appendChild(host);
})();
