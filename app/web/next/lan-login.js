'use strict';

const form = document.querySelector('#lan-form');
const key = document.querySelector('#lan-key');
const status = document.querySelector('#lan-status');
const submit = form.querySelector('button');

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    submit.disabled = true;
    status.textContent = 'Comprobando…';
    try {
        const body = new URLSearchParams({ key: key.value });
        const reply = await fetch('/next/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body,
            credentials: 'same-origin',
            cache: 'no-store',
            redirect: 'error',
        });
        if (reply.status === 204) {
            key.value = '';
            const classic = window.location.pathname === '/clasico/'
                || window.location.pathname === '/clasico';
            window.location.replace((classic ? '/clasico/' : '/') + window.location.hash);
            return;
        }
        status.textContent = reply.status === 401 ? 'Clave incorrecta.'
            : reply.status === 429 ? 'Demasiados intentos. Vuelve a probar en un minuto.'
            : 'No se pudo iniciar sesión.';
    } catch {
        status.textContent = 'No se pudo conectar con la computadora.';
    } finally {
        key.value = '';
        submit.disabled = false;
        key.focus();
    }
});
submit.disabled = false;
