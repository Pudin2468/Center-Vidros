/* Catálogo público — filtros instantâneos, modal de detalhes, galeria e WhatsApp.
   JavaScript puro, sem dependências. Sem JS, tudo continua funcionando por links. */
(function () {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  /** Mesma normalização do servidor: minúsculas e sem acentos. */
  const normalize = (s) =>
    (s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

  /* ================= Filtros do catálogo ================= */
  function initCatalog() {
    const grid = $("[data-grid]");
    if (!grid) return;

    const cards = $$("[data-card]", grid);
    const search = $("[data-search]");
    const clearBtn = $("[data-search-clear]");
    const countEl = $("[data-count]");
    const labelEl = $("[data-count-label]");
    const empty = $("[data-empty]");
    const tabs = $$("[data-tab]");
    const subnavs = $$("[data-subtabs]");

    // estado inicial a partir da aba ativa renderizada pelo servidor
    const activeSub = $(".subtab.active");
    const activeTab = $(".tab.active");
    let state = {
      cat: (activeSub || activeTab)?.dataset.tab || "",
      slug: (activeSub || activeTab)?.dataset.slug || "",
      q: search ? search.value : "",
    };

    function topOf(catId) {
      // descobre a categoria principal de uma subcategoria
      const sub = subnavs.find((nav) => nav.querySelector(`[data-tab="${catId}"]`));
      return sub ? sub.dataset.subtabs : catId;
    }

    function apply() {
      const terms = normalize(state.q).split(" ").filter(Boolean);
      let visible = 0;
      for (const card of cards) {
        const okCat = !state.cat || card.dataset.cat === state.cat || card.dataset.parent === state.cat;
        const text = card.dataset.search;
        const okQ = terms.every((t) => text.includes(t));
        const show = okCat && okQ;
        card.hidden = !show;
        if (show) visible++;
      }
      countEl.textContent = visible;
      labelEl.textContent = visible === 1 ? "modelo" : "modelos";
      empty.hidden = visible > 0;
      if (clearBtn) clearBtn.hidden = !state.q;

      // abas
      const top = state.cat ? topOf(state.cat) : "";
      $$(".tab").forEach((t) => {
        const on = t.dataset.tab === top;
        t.classList.toggle("active", on);
        on ? t.setAttribute("aria-current", "true") : t.removeAttribute("aria-current");
      });
      subnavs.forEach((nav) => {
        nav.hidden = nav.dataset.subtabs !== top;
        $$(".subtab", nav).forEach((s) => s.classList.toggle("active", s.dataset.tab === state.cat));
      });

      // URL compartilhável
      const params = new URLSearchParams();
      if (state.slug) params.set("categoria", state.slug);
      if (state.q) params.set("q", state.q);
      const qs = params.toString();
      history.replaceState(history.state, "", location.pathname + (qs ? "?" + qs : ""));
      const hiddenCat = $("[data-search-cat]");
      if (hiddenCat) hiddenCat.value = state.slug;
    }

    tabs.forEach((tab) =>
      tab.addEventListener("click", (e) => {
        e.preventDefault();
        state.cat = tab.dataset.tab || "";
        state.slug = tab.dataset.slug || "";
        apply();
        tab.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "center" });
      })
    );

    if (search) {
      let timer;
      search.addEventListener("input", () => {
        clearTimeout(timer);
        timer = setTimeout(() => { state.q = search.value.trim(); apply(); }, 120);
      });
      search.form.addEventListener("submit", (e) => { e.preventDefault(); search.blur(); });
    }
    if (clearBtn) clearBtn.addEventListener("click", () => {
      search.value = ""; state.q = ""; apply(); search.focus();
    });
    const reset = $("[data-reset]");
    if (reset) reset.addEventListener("click", (e) => {
      e.preventDefault(); search.value = ""; state = { cat: "", slug: "", q: "" }; apply();
    });

    initModal(cards);
  }

  /* ================= Modal de detalhes ================= */
  function initModal(cards) {
    const modal = $("[data-modal]");
    const body = $("[data-modal-body]");
    if (!modal || typeof modal.showModal !== "function") return; // navegador antigo: abre a página

    let listUrl = null;

    async function open(url, push = true) {
      body.innerHTML = '<div class="modal-loading"><div class="spinner" role="status" aria-label="Carregando"></div></div>';
      if (!modal.open) modal.showModal();
      document.body.classList.add("modal-open");
      if (push) {
        listUrl = location.pathname + location.search;
        history.pushState({ modal: url }, "", url);
      }
      try {
        const res = await fetch(url + (url.includes("?") ? "&" : "?") + "partial=1", { headers: { Accept: "text/html" } });
        if (!res.ok) throw new Error(res.status);
        body.innerHTML = await res.text();
        const detail = $("[data-detail]", body);
        initDetail(detail);
        modal.scrollTop = 0;
        $("[data-modal-close]", body)?.focus({ preventScroll: true });
      } catch (err) {
        window.location.href = url; // em caso de erro, abre a página normal
      }
    }

    function close(fromHistory = false) {
      if (!modal.open) return;
      modal.close();
    }

    modal.addEventListener("close", () => {
      document.body.classList.remove("modal-open");
      body.innerHTML = "";
      if (history.state && history.state.modal) history.back();
      else if (listUrl) history.replaceState(null, "", listUrl);
    });
    modal.addEventListener("click", (e) => {
      if (e.target === modal || e.target.closest("[data-modal-close]")) close();
      // links internos dentro do modal (ex.: categoria) fecham o modal e navegam
      const link = e.target.closest("a.detail-cat");
      if (link) { e.preventDefault(); history.replaceState(null, "", link.href); location.href = link.href; }
    });
    window.addEventListener("popstate", () => {
      if (modal.open) { history.replaceState(null, "", location.href); modal.close(); }
    });

    cards.forEach((card) =>
      card.addEventListener("click", (e) => {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.button === 1) return; // nova aba
        e.preventDefault();
        open(card.getAttribute("href"));
      })
    );
  }

  /* ================= Galeria ================= */
  function initGallery(root) {
    const stage = $("[data-stage]", root);
    if (!stage) return;
    const slides = $$("[data-slide]", stage);
    const thumbs = $$("[data-thumb]", root);
    const counter = $("[data-counter]", root);
    if (slides.length < 2) return;

    let current = 0;
    const go = (i) => {
      i = (i + slides.length) % slides.length;
      stage.scrollTo({ left: slides[i].offsetLeft - stage.offsetLeft, behavior: "smooth" });
    };
    const update = () => {
      const i = Math.round(stage.scrollLeft / stage.clientWidth);
      if (i === current) return;
      current = i;
      if (counter) counter.textContent = `${i + 1} / ${slides.length}`;
      thumbs.forEach((t, k) => t.classList.toggle("active", k === i));
      thumbs[i]?.scrollIntoView({ block: "nearest", inline: "nearest" });
    };
    let raf;
    stage.addEventListener("scroll", () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(update); }, { passive: true });
    $("[data-prev]", root)?.addEventListener("click", () => go(current - 1));
    $("[data-next]", root)?.addEventListener("click", () => go(current + 1));
    thumbs.forEach((t) => t.addEventListener("click", () => go(+t.dataset.thumb)));
    stage.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") { e.preventDefault(); go(current + 1); }
      if (e.key === "ArrowLeft") { e.preventDefault(); go(current - 1); }
    });
  }

  /* ================= Orçamento via WhatsApp ================= */
  function initQuote(root) {
    const form = $("[data-quote]", root);
    const btn = $("[data-wa]", root);
    if (!form || !btn) return;

    const build = () => {
      const d = btn.dataset;
      const lines = [d.greeting || "Olá! Gostaria de solicitar um orçamento.", "", `*Produto:* ${d.title}`, `*Categoria:* ${d.category}`];
      $$("input[type=radio]:checked", form).forEach((r) => lines.push(`*${r.dataset.option}:* ${r.value}`));
      const m = $("[data-measures]", form)?.value.trim();
      if (m) lines.push(`*Medidas:* ${m}`);
      lines.push(`*Link:* ${d.url}`);
      btn.href = `${d.number}?text=${encodeURIComponent(lines.join("\n"))}`;
    };
    form.addEventListener("input", build);
    form.addEventListener("change", build);
    build();

    const share = $("[data-share]", root);
    if (share) share.addEventListener("click", async () => {
      const data = { title: share.dataset.title, url: share.dataset.url };
      try {
        if (navigator.share) await navigator.share(data);
        else {
          await navigator.clipboard.writeText(data.url);
          share.textContent = "Link copiado!";
          setTimeout(() => (share.textContent = "Compartilhar este modelo"), 2000);
        }
      } catch (_) { /* usuário cancelou */ }
    });
  }

  function initDetail(root) {
    if (!root) return;
    initGallery(root);
    initQuote(root);
  }

  document.addEventListener("DOMContentLoaded", () => {
    initCatalog();
    const pageDetail = document.querySelector(".page-product [data-detail]");
    if (pageDetail) initDetail(pageDetail);
  });
})();
