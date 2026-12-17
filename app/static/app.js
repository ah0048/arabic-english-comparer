'use strict';
const $ = id => document.getElementById(id);
let mode = 'screen', busy = false, lastResponse = null, displayResults = [], activeFilter = 'all';
const examples = ['محمد علي', 'Mohammed Ali', 'Mohamed Aly', 'Omar Khalil', 'محمد علي حسن'];

function showError(message = '') {
  $('form-error').textContent = message;
  $('form-error').hidden = !message;
}
function updateCount() {
  try {
    const names = JSON.parse($('blacklist').value);
    $('name-count').textContent = Array.isArray(names) ? `${names.length} names` : '';
  } catch { $('name-count').textContent = ''; }
}
function setMode(next) {
  if (busy) return;
  mode = next;
  document.querySelectorAll('[data-mode]').forEach(button => {
    const selected = button.dataset.mode === mode;
    button.classList.toggle('active', selected);
    button.setAttribute('aria-pressed', String(selected));
  });
  $('screen-fields').hidden = mode !== 'screen';
  $('match-fields').hidden = mode !== 'match';
  $('comparison').required = mode === 'match';
  $('blacklist').required = mode === 'screen';
  $('input-title').textContent = mode === 'screen' ? 'Screen against a list' : 'Compare two names';
  $('input-subtitle').textContent = mode === 'screen' ? 'One application. Multiple blacklist names.' : 'Check a single name in either language.';
  $('submit-label').textContent = mode === 'screen' ? 'Screen names' : 'Compare names';
  resetResults(); showError();
}
function resetResults() {
  lastResponse = null; displayResults = [];
  $('empty-state').hidden = false; $('results-content').hidden = true;
  $('loading-state').hidden = true; $('export-button').disabled = true;
  $('results-subtitle').textContent = 'Your results will appear here.';
}
function loadExample() {
  if (busy) return;
  $('application').value = 'Mohammed Ali';
  $('blacklist').value = JSON.stringify(examples, null, 2);
  $('comparison').value = 'محمد علي';
  updateCount(); showError(); resetResults();
  $('application').focus();
}
function setBusy(value) {
  busy = value; $('form-fields').disabled = value;
  document.querySelectorAll('[data-mode]').forEach(button => button.disabled = value);
  $('empty-example').disabled = value;
  document.querySelector('.results-panel').setAttribute('aria-busy', String(value));
  $('submit-label').textContent = value ? 'Checking…' : mode === 'screen' ? 'Screen names' : 'Compare names';
}
function textElement(tag, text, className) {
  const element = document.createElement(tag); element.textContent = text;
  if (className) element.className = className;
  return element;
}
function renderRows() {
  const body = $('results-body'); body.replaceChildren();
  const filtered = displayResults.filter(r => activeFilter === 'all' ||
    (activeFilter === 'candidate' ? r.candidate_for_review === true : r.status === 'review_required'));
  $('no-filter-results').hidden = filtered.length > 0;
  for (const result of filtered) {
    const row = document.createElement('tr'), nameCell = document.createElement('td');
    const details = document.createElement('details');
    const summary = textElement('summary', result.name); summary.dir = 'auto';
    details.append(summary);
    const explanation = textElement('p', result.status === 'review_required' ? result.error :
      `Compared: ${result.application_compared || result.application_ar || ''} ↔ ${result.blacklist_compared || result.blacklist_ar || ''}`);
    explanation.dir = 'auto'; details.append(explanation); nameCell.append(details); row.append(nameCell);
    if (result.fallback_used) details.append(textElement('p', 'Includes approximate transliteration for an unknown name part.'));
    if (result.variants_truncated) details.append(textElement('p', 'Variant limit reached; other spellings were not checked.'));
    const scoreCell = document.createElement('td');
    if (result.score === null) scoreCell.append(textElement('span', '—', 'score-value'));
    else {
      scoreCell.append(textElement('span', Number(result.score).toFixed(1), 'score-value'));
      const track = document.createElement('div'); track.className = 'score-track';
      const fill = document.createElement('div'); fill.className = 'score-fill';
      fill.style.width = `${Math.max(0, Math.min(100, Number(result.score)))}%`;
      track.append(fill); scoreCell.append(track);
    }
    row.append(scoreCell);
    const statusCell = document.createElement('td');
    const unresolved = result.status === 'review_required';
    statusCell.append(textElement('span', unresolved ? 'Needs review' : result.candidate_for_review ?
      'Review candidate' : 'Below threshold', `badge ${unresolved ? 'unresolved' : result.candidate_for_review ? 'candidate' : ''}`));
    row.append(statusCell); body.append(row);
  }
}
function renderResults(data, requestedMode) {
  lastResponse = data;
  displayResults = requestedMode === 'screen' ? data.results : [{
    ...data,
    id: '1', name: data.blacklist_name, status: 'scored', blacklist_ar: data.blacklist_ar,
    score: data.score, candidate_for_review: data.candidate_for_review,
  }];
  $('result-application').textContent = data.application_name;
  $('result-canonical').textContent = data.application_ar || 'Compared in English';
  $('total-count').textContent = displayResults.length;
  $('candidate-count').textContent = displayResults.filter(r => r.candidate_for_review === true).length;
  $('unresolved-count').textContent = displayResults.filter(r => r.status === 'review_required').length;
  $('processing-time').replaceChildren(document.createTextNode(Number(data.processing_ms).toFixed(1) + ' '), textElement('small', 'ms'));
  $('result-method').textContent = `${data.strategy === 'english' ? 'English variants' : 'Arabic'} · ${data.scorer === 'full' ? 'Full name' : 'Partial'} · ≥ ${data.threshold}`;
  document.querySelector('.result-footer').replaceChildren(textElement('span', '', 'legend-dot'),
    document.createTextNode('Select a name to see the comparison and any transliteration limitations.'));
  $('results-subtitle').textContent = `Last run · ${new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}`;
  activeFilter = 'all';
  document.querySelectorAll('[data-filter]').forEach(button => {
    const selected = button.dataset.filter === 'all'; button.classList.toggle('active', selected);
    button.setAttribute('aria-pressed', String(selected));
  });
  $('empty-state').hidden = true; $('loading-state').hidden = true;
  $('results-content').hidden = false; $('export-button').disabled = false;
  renderRows();
}
function apiError(detail) {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map(e => `${e.loc.slice(1).join(' → ')}: ${e.msg}`).join('; ');
  return 'The service could not process this request.';
}
$('screen-form').addEventListener('submit', async event => {
  event.preventDefault(); if (busy) return;
  showError();
  const payload = {application_name: $('application').value.trim(),
    threshold: Number($('threshold').value), scorer: $('scorer').value, strategy: $('strategy').value};
  if (!payload.application_name) return showError('Enter an application name.');
  if ($('threshold').value === '' || !Number.isFinite(payload.threshold) || payload.threshold < 0 || payload.threshold > 100)
    return showError('Choose a threshold between 0 and 100.');
  if (mode === 'screen') {
    try { payload.blacklist = JSON.parse($('blacklist').value); }
    catch { showError('Enter a valid JSON array, for example: ["محمد علي", "Mohammed Ali"].'); return $('blacklist').focus(); }
    if (!Array.isArray(payload.blacklist) || !payload.blacklist.length || payload.blacklist.length > 500 ||
      payload.blacklist.some(name => typeof name !== 'string' || !name.trim() || name.trim().length > 256))
      return showError('Use an array of 1–500 non-empty names. Each name can contain up to 256 characters.');
  } else payload.blacklist_name = $('comparison').value.trim();
  const requestedMode = mode;
  setBusy(true); resetResults(); $('empty-state').hidden = true; $('loading-state').hidden = false;
  try {
    const response = await fetch(requestedMode === 'screen' ? '/screen' : '/match', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(apiError(data.detail));
    renderResults(data, requestedMode);
  } catch (error) {
    resetResults(); showError(error instanceof TypeError ? 'Unable to reach the service. Check that the API is running and try again.' : error.message);
  } finally { setBusy(false); }
});
document.querySelectorAll('[data-mode]').forEach(button => button.addEventListener('click', () => setMode(button.dataset.mode)));
document.querySelectorAll('[data-filter]').forEach(button => button.addEventListener('click', () => {
  activeFilter = button.dataset.filter;
  document.querySelectorAll('[data-filter]').forEach(item => {
    const selected = item === button; item.classList.toggle('active', selected); item.setAttribute('aria-pressed', String(selected));
  }); renderRows();
}));
$('example-button').addEventListener('click', loadExample); $('empty-example').addEventListener('click', loadExample);
$('clear-button').addEventListener('click', () => { $('screen-form').reset(); updateCount(); resetResults(); showError(); $('application').focus(); });
$('blacklist').addEventListener('input', updateCount);
$('threshold-range').addEventListener('input', () => { $('threshold').value = $('threshold-range').value; });
$('threshold').addEventListener('input', () => { $('threshold-range').value = $('threshold').value; });
$('export-button').addEventListener('click', () => {
  if (!lastResponse) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(lastResponse, null, 2)], {type:'application/json'}));
  const link = document.createElement('a'); link.href = url; link.download = 'name-screening-results.json';
  document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
});
async function checkHealth() {
  try {
    const response = await fetch('/health'); if (!response.ok) throw new Error();
    $('service-status').className = 'service-status ready'; $('service-label').textContent = 'Matching service ready';
  } catch { $('service-status').className = 'service-status offline'; $('service-label').textContent = 'Matching service unavailable'; }
}
setMode('screen'); checkHealth();

let variantResponse = null;
$('variant-form').addEventListener('submit', async event => {
  event.preventDefault();
  if ($('variant-fields').disabled) return;
  $('variant-error').hidden = true; $('variant-output').hidden = true; variantResponse = null;
  const maxVariants = Number($('variant-limit').value);
  const name = $('variant-name').value.trim();
  if (!name || !Number.isInteger(maxVariants) || maxVariants < 1 || maxVariants > 1000) return;
  $('variant-fields').disabled = true; $('variant-summary').textContent = 'Generating spellings…';
  try {
    const response = await fetch('/transliterate/arabic-to-english', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({name, max_variants:maxVariants}),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(apiError(data.detail));
    variantResponse = data;
    $('variant-summary').textContent = `${data.returned_count} unique spellings returned · ${data.total_combinations} combinations${data.truncated ? ' · limit reached' : ''} · ${Number(data.processing_ms).toFixed(1)} ms`;
    $('variant-parts').replaceChildren();
    for (const part of data.parts) {
      const section = document.createElement('details');
      const title = textElement('summary', `${part.arabic} · ${part.source === 'dictionary' ? 'Dictionary' : 'Approximate transliteration'} · ${part.variants.length} spelling(s)`);
      section.append(title, textElement('p', part.variants.join(' · '))); $('variant-parts').append(section);
    }
    $('variant-note').textContent = [...data.warnings, data.note].join(' ');
    $('variant-list').replaceChildren(...data.variants.map(name => textElement('li', name)));
    $('variant-output').hidden = false;
  } catch (error) {
    $('variant-summary').textContent = 'Spellings could not be generated.';
    $('variant-error').textContent = error instanceof TypeError ? 'Unable to reach the service. Check that the API is running.' : error.message;
    $('variant-error').hidden = false;
  } finally { $('variant-fields').disabled = false; }
});
$('variant-export').addEventListener('click', () => {
  if (!variantResponse) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(variantResponse, null, 2)], {type:'application/json'}));
  const link = document.createElement('a'); link.href = url; link.download = 'english-name-spellings.json';
  document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url),1000);
});
