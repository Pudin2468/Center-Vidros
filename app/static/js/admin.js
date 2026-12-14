/* Painel administrativo — melhorias progressivas (sem dependências). */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

  document.addEventListener("DOMContentLoaded", () => {
    // Confirmação antes de excluir
    $$("form[data-confirm]").forEach((form) =>
      form.addEventListener("submit", (e) => { if (!confirm(form.dataset.confirm)) e.preventDefault(); })
    );

    // Filtros enviam ao mudar o select
    $$("[data-autosubmit]").forEach((el) => el.addEventListener("change", () => el.form.submit()));

    initUploadPreview();
    initImageOrder();
    initSuggestions();
    initCategoryDrag();
    initSubmitGuard();
  });

  /* Pré-visualização das fotos escolhidas + arrastar e soltar */
  function initUploadPreview() {
    const input = $("[data-file-input]");
    const box = $("[data-previews]");
    const zone = $("[data-dropzone]");
    if (!input || !box) return;

    const render = () => {
      box.innerHTML = "";
      Array.from(input.files).forEach((file) => {
        const fig = document.createElement("figure");
        const img = document.createElement("img");
        img.src = URL.createObjectURL(file);
        img.onload = () => URL.revokeObjectURL(img.src);
        const cap = document.createElement("figcaption");
        cap.textContent = `${file.name} (${(file.size / 1024 / 1024).toFixed(1)} MB)`;
        fig.append(img, cap);
        box.append(fig);
      });
      const n = input.files.length;
      $("strong", zone).textContent = n ? `${n} foto${n > 1 ? "s" : ""} selecionada${n > 1 ? "s" : ""}` : "Toque para escolher fotos";
    };
    input.addEventListener("change", render);
    ["dragenter", "dragover"].forEach((ev) => zone.addEventListener(ev, () => zone.classList.add("drag")));
    ["dragleave", "drop"].forEach((ev) => zone.addEventListener(ev, () => zone.classList.remove("drag")));
  }

  /* Reordenar fotos existentes (a primeira é a capa) */
  function initImageOrder() {
    const list = $("[data-image-list]");
    const order = $("[data-image-order]");
    if (!list || !order) return;
    const sync = () => { order.value = $$("[data-image-id]", list).map((li) => li.dataset.imageId).join(","); };
    list.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-move]");
      if (!btn) return;
      const item = btn.closest("[data-image-id]");
      if (btn.dataset.move === "-1" && item.previousElementSibling) list.insertBefore(item, item.previousElementSibling);
      if (btn.dataset.move === "1" && item.nextElementSibling) list.insertBefore(item.nextElementSibling, item);
      sync();
      btn.focus();
    });
    list.addEventListener("change", (e) => {
      if (e.target.matches("input[type=checkbox][name^=remove_]"))
        e.target.closest("[data-image-id]").classList.toggle("removing", e.target.checked);
    });
  }

  /* Botões de sugestão de cores/acabamentos */
  function initSuggestions() {
    $$("[data-suggest]").forEach((box) => {
      const input = $(`[data-chip-input="${box.dataset.suggest}"]`);
      if (!input) return;
      const items = () => input.value.split(",").map((s) => s.trim()).filter(Boolean);
      const mark = () => {
        const current = items().map((s) => s.toLowerCase());
        $$("button", box).forEach((b) => b.classList.toggle("used", current.includes(b.dataset.add.toLowerCase())));
      };
      box.addEventListener("click", (e) => {
        const b = e.target.closest("[data-add]");
        if (!b) return;
        const list = items();
        const i = list.findIndex((s) => s.toLowerCase() === b.dataset.add.toLowerCase());
        if (i >= 0) list.splice(i, 1); else list.push(b.dataset.add);
        input.value = list.join(", ");
        mark();
      });
      input.addEventListener("input", mark);
      mark();
    });
  }

  /* Arrastar e soltar categorias (desktop). No celular, use as setas. */
  function initCategoryDrag() {
    const csrf = $("input[name=csrf_token]")?.value;
    $$("[data-sortable]").forEach((list) => {
      let dragged = null;
      const items = () => Array.from(list.children).filter((li) => li.matches(".cat-item"));
      items().forEach((li) => {
        const handle = $(":scope > .cat-row > .drag-handle", li);
        handle.addEventListener("mousedown", () => (li.draggable = true));
        li.addEventListener("dragstart", (e) => {
          e.stopPropagation(); dragged = li; li.classList.add("dragging");
          e.dataTransfer.effectAllowed = "move";
        });
        li.addEventListener("dragend", async (e) => {
          e.stopPropagation();
          li.draggable = false; li.classList.remove("dragging");
          items().forEach((x) => x.classList.remove("drop-target"));
          if (!dragged) return;
          dragged = null;
          const body = new URLSearchParams({ csrf_token: csrf, order: items().map((x) => x.dataset.id).join(",") });
          await fetch(list.dataset.sortUrl, { method: "POST", body }).catch(() => {});
          location.reload(); // atualiza setas e confirma a ordem salva
        });
        li.addEventListener("dragover", (e) => {
          if (!dragged || dragged.parentElement !== list || dragged === li) return;
          e.preventDefault(); e.stopPropagation();
          const rect = li.getBoundingClientRect();
          const after = e.clientY > rect.top + rect.height / 2;
          list.insertBefore(dragged, after ? li.nextSibling : li);
        });
      });
    });
  }

  /* Evita envio duplo e mostra progresso em uploads grandes */
  function initSubmitGuard() {
    const form = $("[data-product-form]");
    if (!form) return;
    form.addEventListener("submit", (e) => {
      // botões desabilitados não enviam valor: preserva o "Salvar e continuar"
      if (e.submitter && e.submitter.name) {
        const h = document.createElement("input");
        h.type = "hidden"; h.name = e.submitter.name; h.value = e.submitter.value; form.append(h);
      }
      setTimeout(() => $$("button[type=submit]", form).forEach((b) => {
        b.disabled = true;
        if (b.classList.contains("btn-primary")) b.textContent = "Salvando…";
      }), 0);
    });
  }
})();
