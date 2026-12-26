/* Push notifications: this browser's subscription, and its controls on the preferences page. */
(function () {
  'use strict';
  const config = document.currentScript.dataset;
  const OWNER = 'cga-push-owner';
  const supported = window.isSecureContext && 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
  const owner = {
    get() { try { return localStorage.getItem(OWNER); } catch (e) { return null; } },
    set(value) { try { if (value) localStorage.setItem(OWNER, value); else localStorage.removeItem(OWNER); } catch (e) { /* private mode */ } },
  };

  async function post(url, data) {
    const token = JSON.parse(document.body.getAttribute('hx-headers') || '{}')['X-CSRFToken'] || '';
    const response = await fetch(url, {
      method: 'POST', credentials: 'same-origin', body: JSON.stringify(data || {}),
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token },
    });
    if (!response.ok || response.redirected) {
      const detail = await response.json().catch(() => ({}));
      throw new Error(detail.error || (response.status === 429 ? 'Trop d’essais. Réessayez dans une minute.'
        : 'Le serveur a refusé la demande. Rechargez la page puis réessayez.'));
    }
  }

  function keyBytes() {
    const text = atob(config.key.replace(/-/g, '+').replace(/_/g, '/'));
    return Uint8Array.from(text, (c) => c.charCodeAt(0));
  }

  async function current() {
    const registration = await navigator.serviceWorker.getRegistration('/');
    return registration ? registration.pushManager.getSubscription() : null;
  }

  async function turnOn() {
    await navigator.serviceWorker.register('/sw.js');
    const registration = await navigator.serviceWorker.ready;
    const key = keyBytes();
    let subscription = await registration.pushManager.getSubscription();
    const used = subscription && subscription.options.applicationServerKey;
    if (used && String(new Uint8Array(used)) !== String(key)) {      // the server's key was replaced
      await subscription.unsubscribe();
      subscription = null;
    }
    subscription = subscription || await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
    await post(config.save, subscription.toJSON());
    owner.set(config.user);
  }

  async function turnOff() {
    const subscription = await current();
    if (subscription) {
      await post(config.forget, { endpoint: subscription.endpoint });
      await subscription.unsubscribe();
    }
    owner.set(null);
  }

  async function keepInStep() {
    if (!supported || !owner.get()) return;
    if (owner.get() !== config.user) await turnOff();       // someone else signed in on this browser
    else if (Notification.permission === 'granted' && (!config.synced || !await current())) await turnOn();   // browsers can drop a subscription
  }

  function controls(panel) {
    const text = panel.querySelector('[data-push-text]');
    const buttons = { on: null, off: null, test: null };
    Object.keys(buttons).forEach((name) => { buttons[name] = panel.querySelector(`[data-push="${name}"]`); });

    async function show(message) {
      const active = supported && Notification.permission === 'granted' && owner.get() === config.user && Boolean(await current());
      const blocked = supported && Notification.permission === 'denied';
      buttons.on.hidden = !supported || blocked || active;
      buttons.off.hidden = buttons.test.hidden = !active;
      const phone = /iPhone|iPad/.test(navigator.userAgent);
      text.textContent = message || (active ? 'Activées sur cet appareil.'
        : blocked ? 'Votre navigateur bloque les notifications de ce site. Autorisez-les dans ses réglages, puis rechargez la page.'
          : supported ? 'Recevez une alerte sur cet appareil, même quand CGA est fermé.'
            : phone ? 'Sur iPhone et iPad, ajoutez d’abord CGA à l’écran d’accueil (Partager, puis « Sur l’écran d’accueil »), puis ouvrez-le depuis cette icône.'
              : 'Ce navigateur ne prend pas en charge les notifications, ou la connexion n’est pas en HTTPS.');
    }

    function bind(name, work, progress, done) {
      buttons[name].addEventListener('click', async () => {
        buttons[name].disabled = true;
        text.textContent = progress;
        let message = '';
        try {
          await work();
          message = done;
        } catch (error) {
          message = error.name === 'AbortError' ? 'Le service de notification du navigateur ne répond pas. Réessayez plus tard.' : error.message;
        }
        buttons[name].disabled = false;
        await show(message);
      });
    }

    bind('on', async () => {
      if (await Notification.requestPermission() !== 'granted') return;
      text.textContent = 'Activation en cours… Cela peut prendre une minute.';
      await turnOn();
      window.location.reload();       // the list of devices is drawn by the server
    }, 'Répondez à la demande de votre navigateur.', '');
    bind('off', async () => { await turnOff(); window.location.reload(); }, 'Désactivation…', '');
    bind('test', () => post(config.test), 'Envoi…', 'Essai envoyé : il arrive dans quelques secondes.');
    show('');
  }

  const panel = document.querySelector('[data-push-panel]');
  keepInStep().catch(() => {}).then(() => { if (panel) controls(panel); });
}());
