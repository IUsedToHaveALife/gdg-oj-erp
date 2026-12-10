(() => {
  const themeKey = "gdg-erp-theme";
  const root = document.documentElement;
  let theme = null;
  try {
    theme = window.localStorage.getItem(themeKey);
  } catch {}
  root.classList.toggle("dark", theme === "dark");

  document.addEventListener("DOMContentLoaded", () => {
    const themeButton = document.querySelector("[data-theme-switch]");
    if (themeButton) {
      themeButton.setAttribute("aria-checked", String(root.classList.contains("dark")));
      themeButton.addEventListener("click", () => {
        const dark = root.classList.toggle("dark");
        themeButton.setAttribute("aria-checked", String(dark));
        try {
          window.localStorage.setItem(themeKey, dark ? "dark" : "light");
        } catch {}
      });
    }

    const menuButton = document.querySelector("[data-menu]");
    const menu = document.getElementById("mobile-navigation");
    const setMenuOpen = (open) => {
      menu.hidden = !open;
      menuButton.setAttribute("aria-expanded", String(open));
      menuButton.setAttribute("aria-label", open ? "Đóng menu" : "Mở menu");
      menuButton.querySelector("use").setAttribute("href", "/assets/icons.svg#" + (open ? "close" : "menu"));
    };
    if (menuButton && menu) {
      menuButton.addEventListener("click", () => setMenuOpen(menu.hidden));
      document.addEventListener("click", (event) => {
        if (!menu.hidden && !menu.contains(event.target) && !menuButton.contains(event.target)) setMenuOpen(false);
      });
      document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && !menu.hidden) {
          setMenuOpen(false);
          menuButton.focus();
        }
      });
    }

    const passwordToggle = document.querySelector("[data-password-toggle]");
    if (passwordToggle) {
      const password = document.getElementById("id_password");
      passwordToggle.addEventListener("click", () => {
        const show = password.type === "password";
        password.type = show ? "text" : "password";
        passwordToggle.setAttribute("aria-pressed", String(show));
        passwordToggle.setAttribute("aria-label", show ? "Ẩn mật khẩu" : "Hiện mật khẩu");
        passwordToggle.querySelector("use").setAttribute("href", "/assets/icons.svg#" + (show ? "eyeoff" : "eye"));
      });
    }

    for (const select of document.querySelectorAll("[data-auto-filter]")) {
      select.addEventListener("change", () => select.form.requestSubmit());
    }

    const schedule = document.querySelector("[data-weekly-schedule]");
    if (schedule) {
      const rows = schedule.querySelector("[data-weekly-slots]");
      const template = schedule.querySelector("[data-weekly-template]");
      const total = schedule.elements["slots-TOTAL_FORMS"];
      const add = schedule.querySelector("[data-add-slot]");
      const updateButtons = () => {
        const visible = rows.querySelectorAll(".weekly-slot:not([hidden])");
        for (const row of visible) row.querySelector("[data-remove-slot]").disabled = visible.length === 1;
      };
      add.addEventListener("click", () => {
        rows.insertAdjacentHTML("beforeend", template.innerHTML.replaceAll("__prefix__", total.value));
        total.value = Number(total.value) + 1;
        updateButtons();
        rows.lastElementChild.querySelector("select").focus();
      });
      rows.addEventListener("click", (event) => {
        const button = event.target.closest("[data-remove-slot]");
        if (!button) return;
        const row = button.closest(".weekly-slot");
        row.querySelector('input[name$="-DELETE"]').checked = true;
        row.hidden = true;
        updateButtons();
        add.focus();
      });
      updateButtons();
    }
  });
})();
