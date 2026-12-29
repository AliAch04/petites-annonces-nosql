const $ = id => document.getElementById(id);
const form = $('search'), fields = form.elements;

const labels = {
  category: 'Catégorie', city: 'Ville', brand: 'Marque', fuel: 'Carburant',
  transmission: 'Boîte', year: 'Année', storage_gb: 'Stockage (Go)', condition: 'État',
  material: 'Matière', furniture_type: 'Meuble', sector: 'Secteur', contract_type: 'Contrat',
  remote: 'Télétravail', model: 'Modèle', mileage: 'Kilométrage',
  voitures: 'Voitures', telephones: 'Téléphones', emploi: 'Emploi',
  meubles: 'Meubles', true: 'Oui', false: 'Non'
};

const CITY_COORDS = {
  Agadir: [30.4278, -9.5981],
  Casablanca: [33.5731, -7.5898],
  'Fès': [34.0331, -5.0003],
  Marrakech: [31.6295, -7.9811],
  'Meknès': [33.8935, -5.5473],
  Oujda: [34.6814, -1.9086],
  Rabat: [34.0209, -6.8416],
  Tanger: [35.7595, -5.8340]
};

const CATEGORY_ATTRS = {
  voitures: [
    { name: 'brand', label: 'Marque', type: 'text', placeholder: 'Ex. Peugeot' },
    { name: 'model', label: 'Modèle', type: 'text', placeholder: 'Ex. 208' },
    { name: 'year', label: 'Année', type: 'number', min: 1970, max: 2027, placeholder: 'Ex. 2020' },
    { name: 'mileage', label: 'Kilométrage (km)', type: 'number', min: 0, placeholder: 'Ex. 85000' },
    { name: 'fuel', label: 'Carburant', type: 'select', options: ['Essence', 'Diesel', 'Hybride', 'Électrique'] },
    { name: 'transmission', label: 'Boîte', type: 'select', options: ['Manuelle', 'Automatique'] }
  ],
  telephones: [
    { name: 'brand', label: 'Marque', type: 'text', placeholder: 'Ex. Apple' },
    { name: 'storage_gb', label: 'Stockage (Go)', type: 'number', min: 8, placeholder: 'Ex. 128' },
    { name: 'condition', label: 'État', type: 'select', options: ['Neuf', 'Très bon état', 'Bon état', 'Occasion'] }
  ],
  emploi: [
    { name: 'sector', label: 'Secteur', type: 'text', placeholder: 'Ex. Informatique' },
    { name: 'contract_type', label: 'Contrat', type: 'select', options: ['CDI', 'CDD', 'Stage', 'Freelance'] },
    { name: 'remote', label: 'Télétravail possible', type: 'checkbox' }
  ],
  meubles: [
    { name: 'furniture_type', label: 'Type de meuble', type: 'text', placeholder: 'Ex. Canapé' },
    { name: 'material', label: 'Matière', type: 'text', placeholder: 'Ex. Bois' },
    { name: 'condition', label: 'État', type: 'select', options: ['Neuf', 'Très bon état', 'Bon état', 'Occasion'] }
  ]
};

for (const city of Object.keys(CITY_COORDS)) {
  fields.city.add(new Option(city, city));
  $('pub-city').add(new Option(city, city));
}

let comparing = false, selected = {}, version = 0;

function node(tag, text = '', style = '') {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = style;
  return el;
}

function button(text, action, style = '') {
  const el = node('button', text, style);
  el.type = 'button';
  el.onclick = action;
  return el;
}

function highlighted(tag, row, key) {
  const el = node(tag);
  const fragment = row.highlight?.[key]?.[0];
  if (!fragment) el.textContent = row[key];
  else fragment.split(/(<mark>.*?<\/mark>)/gs).forEach(part => {
    el.append(part.startsWith('<mark>') ? node('mark', part.slice(6, -7)) : document.createTextNode(part));
  });
  return el;
}

function card(row) {
  const item = node('article'), meta = node('div', '', 'line');
  const dist = Number.isFinite(row.distance_m) ? ' · ' + (row.distance_m / 1000).toFixed(1) + ' km' : '';
  meta.append(node('span', labels[row.category] || row.category, 'tag'), node('span', row.city + dist));
  item.append(
    meta,
    highlighted('h2', row, 'title'),
    highlighted('p', row, 'description'),
    node('strong', Number(row.price).toLocaleString('fr-FR') + ' DH', 'price')
  );
  const details = node('details');
  details.append(
    node('summary', 'Détails'),
    node('p', row.description),
    node('p', Object.entries(row.attributes || {})
      .map(([k, v]) => (labels[k] || k) + ' · ' + (labels[v] ?? v)).join('\n'))
  );
  item.append(details);
  return item;
}

function facets(data) {
  const root = $('facets');
  root.replaceChildren();
  for (const [key, value] of Object.entries(selected)) {
    root.append(button((labels[key] || key) + ' · ' + (labels[value] || value) + ' ×', () => {
      delete selected[key]; run();
    }, 'selected'));
  }
  for (const [key, buckets] of Object.entries(data)) {
    if (!buckets.length || selected[key] || (fields[key] && fields[key].value)) continue;
    root.append(node('h3', labels[key] || key));
    for (const { value, count } of buckets) {
      const b = button(labels[value] || value, () => {
        if (key === 'category' || key === 'city') {
          if (key === 'category') selected = {};
          if (![...fields[key].options].some(o => o.value === value)) fields[key].add(new Option(value, value));
          fields[key].value = value;
        } else selected[key] = value;
        run();
      }, 'bucket');
      b.append(node('span', count));
      root.append(b);
    }
  }
}

async function request(engine, params) {
  const res = await fetch('/api/search/' + engine + '?' + params);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Error(typeof err.detail === 'string' ? err.detail : 'Erreur ' + res.status + ' · Vérifiez les filtres et la connexion.');
  }
  return res.json();
}

function panel(name, outcome, variant) {
  const col = node('section', '', 'panel panel-' + variant);
  col.append(node('h2', name));
  if (outcome.status === 'rejected') {
    col.append(node('p', outcome.reason.message));
    return col;
  }
  const data = outcome.value, score = node('strong');
  col.append(node('p', data.elapsed_ms + ' ms · ' + data.count + ' résultat(s) affiché(s)'), score);
  function update() {
    score.textContent = 'Précision à 5 · ' + col.querySelectorAll(':checked').length * 20 + ' %';
  }
  for (const row of data.results) {
    const el = card(row), label = node('label'), check = node('input');
    check.type = 'checkbox';
    check.onchange = update;
    label.append(check, ' Pertinente');
    el.append(label);
    col.append(el);
  }
  update();
  return col;
}

function distanceMeters(point, lat, lon) {
  const rad = Math.PI / 180;
  const a = Math.sin((point.lat - lat) * rad / 2) ** 2
    + Math.cos(lat * rad) * Math.cos(point.lat * rad)
    * Math.sin((point.lon - lon) * rad / 2) ** 2;
  return 2 * 6371008.8 * Math.asin(Math.sqrt(Math.min(1, a)));
}

async function run(page = 1) {
  const id = ++version, p = new URLSearchParams();
  for (const [k, v] of new FormData(form)) if (v.trim()) p.set(k, v.trim());
  const root = $('results'), status = $('status');
  root.replaceChildren();
  $('pages').replaceChildren();
  $('facets').replaceChildren();
  status.textContent = 'Recherche…';
  const feedback = $('filter-feedback');
  feedback.textContent = '';
  try {
    for (const input of fields) {
      if (!input.willValidate || input.validity.valid) continue;
      const rangeError = input.validity.rangeUnderflow || input.validity.rangeOverflow;
      const message = rangeError && input.min && input.max
        ? `${input.getAttribute('aria-label')} : entre ${input.min} et ${input.max}.`
        : input.validationMessage;
      throw Error(message);
    }
    if (p.has('lon') !== p.has('lat') || (p.has('radius_km') && !p.has('lon')))
      throw Error('Indiquez latitude et longitude pour le rayon.');
    if (p.has('min_price') && p.has('max_price') && +p.get('min_price') > +p.get('max_price'))
      throw Error('Le minimum dépasse le maximum.');
    if (comparing) {
      p.set('limit', 5);
      const other = new URLSearchParams(p);
      if (p.has('radius_km')) other.set('sort', 'distance');
      const pair = await Promise.allSettled([request('mongo', p), request('es', other)]);
      if (id !== version) return;
      status.textContent = 'Comparaison des cinq premiers résultats';
      root.append(panel('MongoDB', pair[0], 'mongo'), panel('Elasticsearch', pair[1], 'es'));
      return;
    }
    for (const [k, v] of Object.entries(selected)) p.append('facet', k + ':' + v);
    p.set('sort', $('order').value);
    p.set('limit', 10);
    p.set('page', page);
    p.set('with_facets', 'true');
    const data = await request('es', p);
    if (id !== version) return;
    status.textContent = data.total.toLocaleString('fr-FR') + ' annonces · ' + data.elapsed_ms + ' ms';
    if (p.has('radius_km')) {
      feedback.textContent = data.total.toLocaleString('fr-FR') + ' annonce' +
        (data.total === 1 ? '' : 's') + ' dans un rayon de ' + p.get('radius_km') + ' km';
      for (const row of data.results) {
        if (row.location) row.distance_m ??= distanceMeters(row.location, +p.get('lat'), +p.get('lon'));
      }
    }
    facets(data.facets);
    root.append(...data.results.map(card));
    if (!data.total) root.append(node('p', 'Aucun résultat. Essayez de retirer un filtre.'));
    if (data.total > 10) {
      const prev = button('← Retour', () => run(page - 1)), next = button('Suite →', () => run(page + 1));
      prev.disabled = page === 1;
      next.disabled = page * 10 >= Math.min(10000, data.total);
      $('pages').append(prev, node('span', 'Page ' + page + ' / ' + Math.min(1000, Math.ceil(data.total / 10))), next);
      if (data.total > 10000) $('pages').append(node('span', 'Affinez pour explorer au-delà de 10 000 résultats.'));
    }
  } catch (err) {
    if (id === version) {
      status.textContent = err.message;
      feedback.textContent = err.message;
      if (!comparing) facets({});
    }
  }
}

function mode(compare) {
  comparing = compare;
  $('heading').textContent = compare ? 'MongoDB ou Elasticsearch ?' : 'Que cherchez-vous ?';
  $('order').hidden = compare;
  $('hint').hidden = !compare;
  $('browse').setAttribute('aria-pressed', String(!compare));
  $('compare').setAttribute('aria-pressed', String(compare));
  selected = {};
  run();
}

$('browse').onclick = () => mode(false);
$('compare').onclick = () => mode(true);
// Validate in run() so a blocked submission cannot leave stale results visible.
form.noValidate = true;
form.onsubmit = e => { e.preventDefault(); run(); };
fields.category.onchange = () => { selected = {}; run(); };
fields.city.onchange = $('order').onchange = () => run();
$('clear').onclick = () => { form.reset(); selected = {}; $('order').value = 'relevance'; run(); };
$('gps').onclick = () => {
  const fail = () => { $('status').textContent = 'Position indisponible. Saisissez les coordonnées.'; };
  if (!navigator.geolocation) return fail();
  navigator.geolocation.getCurrentPosition(({ coords }) => {
    fields.lat.value = coords.latitude;
    fields.lon.value = coords.longitude;
    fields.radius_km.value ||= 20;
    run();
  }, fail, { timeout: 8000 });
};

/* ---------- Modale de publication ---------- */
const publishModal = $('publish-modal');
const publishForm = $('publish-form');
const publishFeedback = $('publish-feedback');
const dynamicAttrs = $('dynamic-attributes');
let closeTimer = null;

function setFeedback(message, type = '') {
  if (!message) {
    publishFeedback.hidden = true;
    publishFeedback.textContent = '';
    publishFeedback.className = 'feedback';
    return;
  }
  publishFeedback.textContent = message;
  publishFeedback.className = 'feedback is-' + type;
  publishFeedback.hidden = false;
}

function fillCityCoords(city) {
  const coords = CITY_COORDS[city];
  if (coords) {
    $('pub-lat').value = coords[0];
    $('pub-lon').value = coords[1];
  }
}

function renderDynamicAttributes(category) {
  dynamicAttrs.replaceChildren();
  $('attrs-legend').textContent = 'Caractéristiques · ' + (labels[category] || category);
  for (const field of CATEGORY_ATTRS[category] || []) {
    const wrap = node('div', '', field.type === 'checkbox' ? 'field checkbox-field' : 'field');
    const id = 'attr-' + field.name;
    const label = node('label', field.label);
    label.htmlFor = id;

    let input;
    if (field.type === 'select') {
      input = document.createElement('select');
      input.add(new Option('Non précisé', ''));
      for (const opt of field.options) input.add(new Option(opt, opt));
    } else {
      input = document.createElement('input');
      input.type = field.type;
      if (field.placeholder) input.placeholder = field.placeholder;
      if (field.min !== undefined) input.min = field.min;
      if (field.max !== undefined) input.max = field.max;
    }
    input.id = id;
    input.dataset.attr = field.name;
    if (field.type === 'checkbox') wrap.append(input, label);
    else wrap.append(label, input);
    dynamicAttrs.append(wrap);
  }
}

function openPublishModal() {
  clearTimeout(closeTimer);
  setFeedback('');
  if (!$('pub-lat').value || !$('pub-lon').value) fillCityCoords($('pub-city').value);
  publishModal.classList.add('is-open');
  publishModal.setAttribute('aria-hidden', 'false');
  document.body.classList.add('modal-open');
  requestAnimationFrame(() => $('pub-title').focus());
}

function closePublishModal() {
  clearTimeout(closeTimer);
  publishModal.classList.remove('is-open');
  publishModal.setAttribute('aria-hidden', 'true');
  document.body.classList.remove('modal-open');
  $('open-publish').focus();
}

$('open-publish').addEventListener('click', e => {
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
  e.preventDefault();
  openPublishModal();
});
$('close-publish').onclick = closePublishModal;
$('cancel-publish').onclick = closePublishModal;
publishModal.addEventListener('click', e => {
  if (e.target === publishModal) closePublishModal();
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && publishModal.classList.contains('is-open')) closePublishModal();
});

$('pub-category').onchange = e => renderDynamicAttributes(e.target.value);
$('pub-city').onchange = e => fillCityCoords(e.target.value);
$('publish-gps').onclick = () => {
  if (!navigator.geolocation) return setFeedback('Position indisponible.', 'error');
  navigator.geolocation.getCurrentPosition(({ coords }) => {
    $('pub-lat').value = coords.latitude.toFixed(6);
    $('pub-lon').value = coords.longitude.toFixed(6);
    setFeedback('');
  }, () => setFeedback('Position indisponible. Saisissez les coordonnées.', 'error'), { timeout: 8000 });
};

publishForm.onsubmit = async e => {
  e.preventDefault();
  setFeedback('');
  const submitBtn = $('submit-publish');
  const attributes = {};
  for (const el of dynamicAttrs.querySelectorAll('[data-attr]')) {
    if (el.type === 'checkbox') attributes[el.dataset.attr] = el.checked;
    else if (el.value.trim()) attributes[el.dataset.attr] = el.type === 'number' ? Number(el.value) : el.value.trim();
  }
  const payload = {
    title: $('pub-title').value.trim(),
    description: $('pub-description').value.trim(),
    category: $('pub-category').value,
    city: $('pub-city').value,
    price: Number($('pub-price').value),
    lat: Number($('pub-lat').value),
    lon: Number($('pub-lon').value),
    attributes
  };

  submitBtn.disabled = true;
  submitBtn.textContent = 'Publication…';
  try {
    const res = await fetch('/api/listings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      const msg = typeof err.detail === 'string'
        ? err.detail
        : 'Impossible de publier l’annonce (erreur ' + res.status + ').';
      throw Error(msg);
    }
    setFeedback('Annonce publiée ! Synchronisation vers Elasticsearch en cours…', 'success');
    publishForm.reset();
    renderDynamicAttributes($('pub-category').value);
    fillCityCoords($('pub-city').value);
    closeTimer = setTimeout(() => {
      closePublishModal();
      run(1);
    }, 1100);
  } catch (err) {
    setFeedback(err.message, 'error');
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = 'Publier l’annonce';
  }
};

renderDynamicAttributes($('pub-category').value);
fillCityCoords($('pub-city').value);
run();
