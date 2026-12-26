/* Article pages: the phone menu, and the name in the corner once you scroll. */
(() => {
  const nav = document.getElementById('nav'), menu = document.querySelector('.menu');
  document.documentElement.classList.add('js');
  const setMenu = open => {
    nav.classList.toggle('open', open);
    menu.setAttribute('aria-expanded', String(open));
    menu.textContent = open ? 'Close' : 'Menu';
  };
  menu.addEventListener('click', () => setMenu(!nav.classList.contains('open')));
  document.querySelectorAll('.links a').forEach(a => a.addEventListener('click', () => setMenu(false)));
  addEventListener('keydown', e => { if (e.key === 'Escape') setMenu(false); });
  const name = () => nav.classList.toggle('past', scrollY > innerHeight * .3);
  addEventListener('scroll', name, { passive: true });
  name();
})();
