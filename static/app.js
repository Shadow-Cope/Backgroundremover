const byId = id => document.getElementById(id);
const input = byId('file'), drop = byId('drop'), status = byId('status');
let selected = null, originalUrl = null, resultUrl = null, busy = false;
const presets = {
  sharp: {softness: 8, shift: -2},
  natural: {softness: 35, shift: 0},
  soft: {softness: 75, shift: 0}
};
function settings() {
  return {
    softness: Number(byId('softness').value),
    shift: Number(byId('shift').value),
    refine_edges: byId('refine').checked,
    clean_color: byId('clean').checked
  };
}
function syncSettings() {
  const current = settings();
  byId('soft-value').value = current.softness;
  byId('shift-value').value = current.shift > 0 ? '+' + current.shift : current.shift;
  document.querySelectorAll('[data-preset]').forEach(button => {
    const preset = presets[button.dataset.preset];
    button.setAttribute('aria-pressed', String(current.softness === preset.softness && current.shift === preset.shift));
  });
  if (resultUrl) {
    byId('remove').hidden = false;
    byId('remove').textContent = 'Update result';
    byId('download').hidden = true;
    status.textContent = 'Settings changed. Update the result to apply them.';
  }
}
function applyPreset(name, resetToggles = false) {
  byId('softness').value = presets[name].softness;
  byId('shift').value = presets[name].shift;
  if (resetToggles) {
    byId('refine').checked = true;
    byId('clean').checked = true;
  }
  syncSettings();
}
document.querySelectorAll('[data-preset]').forEach(button => {
  button.addEventListener('click', () => applyPreset(button.dataset.preset));
});
byId('reset').addEventListener('click', () => applyPreset('natural', true));
for (const id of ['softness', 'shift', 'refine', 'clean']) {
  byId(id).addEventListener('input', syncSettings);
}
syncSettings();
function selectFile(file) {
  if (!file || busy) return;
  if (!['image/jpeg','image/png','image/webp'].includes(file.type) || file.size > 20*1024*1024) {
    status.textContent = 'Choose a JPG, PNG or WebP image up to 20 MB.';
    return;
  }
  selected = file;
  if (originalUrl) URL.revokeObjectURL(originalUrl);
  if (resultUrl) URL.revokeObjectURL(resultUrl);
  resultUrl = null;
  originalUrl = URL.createObjectURL(file);
  byId('original').src = originalUrl;
  byId('result').removeAttribute('src');
  byId('result').hidden = true;
  byId('placeholder').hidden = false;
  byId('download').hidden = true;
  byId('remove').hidden = false;
  byId('remove').textContent = 'Remove background';
  byId('filename').textContent = file.name;
  drop.hidden = true;
  byId('editor').hidden = false;
  status.textContent = '';
}
function pick() { if (!busy) { input.value = ''; input.click(); } }
byId('choose').addEventListener('click', pick);
byId('replace').addEventListener('click', pick);
input.addEventListener('change', () => selectFile(input.files[0]));
for (const event of ['dragenter','dragover']) drop.addEventListener(event, e => {e.preventDefault();drop.classList.add('drag');});
for (const event of ['dragleave','drop']) drop.addEventListener(event, e => {e.preventDefault();drop.classList.remove('drag');});
drop.addEventListener('drop', e => {
  if (e.dataTransfer.files.length !== 1) {status.textContent = 'Choose one image at a time.';return;}
  selectFile(e.dataTransfer.files[0]);
});
window.addEventListener('dragover', e => e.preventDefault());
window.addEventListener('drop', e => e.preventDefault());
byId('remove').addEventListener('click', async () => {
  if (!selected || busy) return;
  busy = true;
  byId('remove').disabled = true;
  byId('replace').disabled = true;
  const controls = document.querySelectorAll('.settings button, .settings input');
  controls.forEach(control => control.disabled = true);
  status.textContent = 'Removing background…';
  try {
    const form = new FormData(); form.append('file', selected);
    for (const [key, value] of Object.entries(settings())) form.append(key, String(value));
    const response = await fetch('/api/remove', {method:'POST',body:form});
    if (!response.ok) {
      let message = 'Could not process the image. Please try again.';
      try { const body = await response.json(); if (typeof body.detail === 'string') message = body.detail; } catch {}
      throw new Error(message);
    }
    const blob = await response.blob();
    if (resultUrl) URL.revokeObjectURL(resultUrl);
    resultUrl = URL.createObjectURL(blob);
    byId('result').src = resultUrl;
    byId('result').hidden = false;
    byId('placeholder').hidden = true;
    byId('download').href = resultUrl;
    byId('download').download = selected.name.replace(/\.[^.]+$/, '') + '-no-background.png';
    byId('download').hidden = false;
    byId('remove').hidden = true;
    status.textContent = 'Background removed.';
  } catch (error) {status.textContent = error.message || 'Could not connect to the local server.';}
  finally {
    busy = false;
    byId('remove').disabled = false;
    byId('replace').disabled = false;
    controls.forEach(control => control.disabled = false);
  }
});
