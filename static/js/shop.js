// Корзина и избранное без перезагрузки. Без JS формы работают обычным POST.
(function () {
  const toasts = document.getElementById("toasts");

  function toast(text, kind) {
    const el = document.createElement("div");
    el.className = "toast" + (kind ? " toast--" + kind : "");
    el.textContent = text;
    toasts.appendChild(el);
    setTimeout(() => el.remove(), 3000);
  }
  // серверные сообщения тоже убираем через 3 секунды
  toasts.querySelectorAll(".toast").forEach((el) => setTimeout(() => el.remove(), 3500));

  function setBadge(selector, count) {
    const b = document.querySelector(selector);
    if (!b) return;
    b.textContent = count;
    b.hidden = !count;
    b.classList.remove("bump"); void b.offsetWidth; b.classList.add("bump");
  }

  async function send(form) {
    const res = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "fetch" },
    });
    return res.json();
  }

  document.addEventListener("submit", async (e) => {
    const form = e.target;
    if (form.matches("[data-cart]")) {
      e.preventDefault();
      const data = await send(form);
      if (data.ok) { setBadge("[data-cart-count]", data.count); toast("Добавлено: " + data.name); }
      else toast(data.error || "Ошибка", "error");
    } else if (form.matches("[data-fav]")) {
      e.preventDefault();
      const data = await send(form);
      form.querySelector("button").classList.toggle("is-on", data.added);
      setBadge("[data-fav-count]", data.count);
    }
  });

  // адрес нужен только для курьера
  const addr = document.querySelector("[data-address]");
  if (addr) {
    const sync = () => {
      const v = document.querySelector("input[name=delivery]:checked");
      addr.hidden = v && v.value === "pickup";
    };
    document.querySelectorAll("input[name=delivery]").forEach((r) => r.addEventListener("change", sync));
    sync();
  }
})();
