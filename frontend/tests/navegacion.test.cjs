// Navegación principal y perfil: «Mis cursos» siempre a mano y el cupo de dudas explicado.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const leer = f => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');

test('la barra de abajo lleva a «Mis cursos» desde todas las pantallas principales', () => {
  for (const pagina of ['montana.html', 'itinerario.html', 'repaso.html', 'cuenta.html', 'cursos.html']) {
    const barra = leer(pagina).match(/<nav class="tabbar"[\s\S]*?<\/nav>/);
    assert.ok(barra, `${pagina}: falta la barra de navegación`);
    assert.match(barra[0], /href="\/cursos\.html"/, `${pagina}: falta la pestaña Cursos`);
    assert.equal((barra[0].match(/<a /g) || []).length, 5, `${pagina}: la barra debe tener 5 pestañas`);
  }
  assert.match(leer('cursos.html'), /<a href="\/cursos\.html" aria-current="page"/);
  assert.match(leer('css/academy.css'), /\.tabbar \{[^}]*grid-template-columns: repeat\(5, 1fr\)/);
});

test('el perfil no enseña el cupo de dudas como si fuera un logro; lo explica en la tarjeta de la IA', () => {
  const html = leer('cuenta.html');
  const stats = html.match(/<div class="pf-stats"[\s\S]*?<\/div>\s*<\/div>/)[0];
  assert.doesNotMatch(stats, /dudas/);
  assert.match(html, /preguntas al profesor IA/);
});
