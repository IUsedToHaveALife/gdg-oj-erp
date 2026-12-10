(() => {
  const root = document.documentElement;
  const darkStyles = document.getElementById('gdg-dark-style');
  const themeKey = 'gdg-oj-theme';
  let dark = false;
  try {
    dark = localStorage.getItem(themeKey) === 'dark';
  } catch {}

  function applyTheme() {
    root.classList.toggle('dark', dark);
    darkStyles.media = dark ? 'all' : 'not all';
    document.querySelector('meta[name="theme-color"]').content = getComputedStyle(root).getPropertyValue('--background').trim();
  }
  applyTheme();

  document.addEventListener('DOMContentLoaded', () => {
    const themeSwitch = document.querySelector('.gdg-theme-switch');
    themeSwitch.hidden = false;
    themeSwitch.setAttribute('aria-checked', String(dark));
    themeSwitch.addEventListener('click', () => {
      dark = !dark;
      applyTheme();
      themeSwitch.setAttribute('aria-checked', String(dark));
      try {
        localStorage.setItem(themeKey, dark ? 'dark' : 'light');
      } catch {}
    });

    const menu = document.getElementById('nav-list');
    const menuToggle = document.getElementById('gdg-menu-toggle');
    const menuIcon = menuToggle.querySelector('use');
    const sprite = menuIcon.getAttribute('href').split('#')[0];
    const filter = document.querySelector('.gdg-catalog-filter');
    const mobile = matchMedia('(max-width: 760px)');

    function setMenu(open) {
      menu.classList.toggle('gdg-open', open);
      menuToggle.setAttribute('aria-expanded', String(open));
      menuIcon.setAttribute('href', sprite + (open ? '#close' : '#menu'));
    }
    function updateLayout() {
      setMenu(false);
      if (filter) filter.open = !mobile.matches;
    }
    updateLayout();
    mobile.addEventListener('change', updateLayout);
    menuToggle.addEventListener('click', () => setMenu(!menu.classList.contains('gdg-open')));
    document.addEventListener('click', (event) => {
      if (!menu.contains(event.target) && !menuToggle.contains(event.target)) setMenu(false);
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && menu.classList.contains('gdg-open')) {
        setMenu(false);
        menuToggle.focus();
      }
    });

    const passwordToggle = document.querySelector('.gdg-password-toggle');
    if (passwordToggle) {
      const password = passwordToggle.parentElement.querySelector('input');
      passwordToggle.hidden = false;
      passwordToggle.addEventListener('click', () => {
        const show = password.type === 'password';
        password.type = show ? 'text' : 'password';
        passwordToggle.setAttribute('aria-pressed', String(show));
        passwordToggle.setAttribute('aria-label', show ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
        passwordToggle.querySelector('use').setAttribute('href', sprite + (show ? '#eyeoff' : '#eye'));
      });
    }
  });
})();
