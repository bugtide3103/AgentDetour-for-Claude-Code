const button = document.querySelector('#menu');
const menu = document.querySelector('nav');

function toggle(open) {
  menu.classList.toggle('open', open);
  button.setAttribute('aria-expanded', open);
  button.textContent = open ? 'Close' : 'Menu';
}

button.addEventListener('click', () => toggle(button.getAttribute('aria-expanded') !== 'true'));
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') toggle(false);
});
