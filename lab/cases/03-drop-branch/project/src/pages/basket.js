import { html } from '../html.js';

export const basket = () => ({
  path: '/basket/',
  title: 'Your basket',
  scripts: ['basket-page.js'],
  body: html`
      <h1>Your basket</h1>
      <p id="empty" hidden>Your basket is empty. <a href="/plants/">Look at our plants</a></p>
      <form id="reserve" hidden>
        <table id="lines"></table>
        <p class="price">Total: <span id="total"></span>, to pay at the till</p>
        <h2>When will you collect?</h2>
        <label>Day <select name="day" required></select></label>
        <h2>Who are you?</h2>
        <label>Name <input name="name" maxlength="80" autocomplete="name" required></label>
        <label>Email <input type="email" name="email" maxlength="120" autocomplete="email" required></label>
        <label>Phone, in case something is wrong with a plant <input type="tel" name="phone" maxlength="30" autocomplete="tel"></label>
        <label>Notes <textarea name="notes" maxlength="400" rows="3"></textarea></label>
        <button>Reserve</button>
        <p id="problem" role="alert"></p>
      </form>`,
});

export const reservation = () => ({
  path: '/reservation/',
  title: 'Your reservation',
  scripts: ['reservation.js'],
  body: html`
      <h1>Your reservation</h1>
      <p id="status" role="status">One moment...</p>
      <ul id="items"></ul>
      <button id="cancel" hidden>Cancel this reservation</button>`,
});

export const staff = () => ({
  path: '/staff/',
  title: 'Reservations',
  scripts: ['staff.js'],
  body: html`
      <h1>Reservations</h1>
      <label class="check"><input type="checkbox" id="all"> Show collected and cancelled ones too</label>
      <div id="reservations"></div>`,
});
