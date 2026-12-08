// "Changes waiting for votes" inside Manage Restaurant.
// Every add, edit, delete or restore needs votes from different logged-in users.
// Each person votes once per change; removing your vote never removes anyone else's.
const node = (tag, text, className) => {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (className) el.className = className;
  return el;
};

async function send(path, payload) {
  const response = await fetch(path, payload === undefined ? { cache: 'no-store' } : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  });
  let body = {};
  try { body = await response.json(); } catch (error) {}
  if (!response.ok) throw new Error(body.error || body.errors?.[0] || 'Something went wrong. Please try again.');
  return body;
}

const STATUS_TEXT = {
  applied: 'saved',
  outdated: 'not used — the restaurant had changed',
  expired: 'not used — 7-day duration limit reached',
};

export function changeVotes({ section, notice, onApplied, isBusy = () => false }) {
  let data = null;
  let working = false;
  let refreshing = false;
  let receivedAt = 0;

  function expiryLabel(change) {
    const expiresAt = Date.parse(change.expires_at);
    const serverNow = Date.parse(data.server_now);
    if (!Number.isFinite(expiresAt) || !Number.isFinite(serverNow)) return 'Expiry unavailable';
    const remaining = expiresAt - serverNow - (Date.now() - receivedAt);
    if (remaining <= 0) return 'Expiring…';
    const days = Math.ceil(remaining / 86_400_000);
    return `${days} ${days === 1 ? 'day' : 'days'} left`;
  }

  async function act(path, changeId, button) {
    if (working || isBusy()) return;
    working = true;
    button.disabled = true;
    try {
      const result = await send(path, { change_id: changeId });
      notice(result.message);
      if (result.applied) await onApplied();
    } catch (error) {
      notice(error.message);
    } finally {
      working = false;
      await refresh();
    }
  }

  function summary(change) {
    const lines = change.summary || [];
    const list = node('ul', null, 'change-summary');
    lines.slice(0, 4).forEach((line) => list.append(node('li', line)));
    if (lines.length <= 4) return list;
    const more = node('details', null, 'change-more');
    more.append(node('summary', `Show all ${lines.length} changes`));
    const rest = node('ul', null, 'change-summary');
    lines.slice(4).forEach((line) => rest.append(node('li', line)));
    more.append(rest);
    const wrap = node('div');
    wrap.append(list, more);
    return wrap;
  }

  function item(change) {
    const row = node('li', null, 'change-item');
    const head = node('div', null, 'change-head');
    head.append(node('span', change.action_label, `change-tag change-${change.action}`), node('strong', change.restaurant_name));
    const progress = node('div', null, 'change-progress');
    const bar = node('span', null, 'bar');
    const fill = node('span');
    fill.style.width = `${Math.min(100, (change.votes / data.needed) * 100)}%`;
    bar.append(fill);
    const countdown = node(
      'span',
      `${change.votes} of ${data.needed} votes (${expiryLabel(change)})`,
      'change-expiry',
    );
    countdown.dataset.changeId = String(change.id);
    progress.append(bar, countdown);
    const actions = node('div', null, 'change-actions');
    if (change.voted) {
      actions.append(node('span', '✓ You voted', 'change-done'));
      const undo = node('button', 'Remove my vote', 'change-undo');
      undo.type = 'button';
      undo.addEventListener('click', () => act('/api/manage/changes/withdraw', change.id, undo));
      actions.append(undo);
    } else {
      const vote = node('button', 'Vote for this change', 'button-primary');
      vote.type = 'button';
      vote.addEventListener('click', () => act('/api/manage/changes/vote', change.id, vote));
      actions.append(vote);
    }
    row.append(head, summary(change), progress, actions);
    return row;
  }

  function render() {
    const parts = [node('h3', 'Changes waiting for votes'),
      node('p', `A change happens only after ${data.needed} different users vote for it. Your own change counts as your vote. Each person can vote once.`, 'manage-help')];
    const list = node('ul', null, 'change-list');
    if (!data.pending.length) list.append(node('li', 'No changes are waiting for votes.', 'change-empty'));
    data.pending.forEach((change) => list.append(item(change)));
    parts.push(list);
    if (data.recent.length) {
      const recent = node('details', null, 'change-recent');
      recent.append(node('summary', 'Recently finished'));
      const done = node('ul');
      data.recent.forEach((change) => done.append(node('li', `${change.action_label} · ${change.restaurant_name} — ${STATUS_TEXT[change.status] || change.status}`)));
      recent.append(done);
      parts.push(recent);
    }
    section.replaceChildren(...parts);
    section.hidden = false;
  }

  async function refresh() {
    if (refreshing) return;
    refreshing = true;
    try {
      data = await send('/api/manage/changes');
      receivedAt = Date.now();
      render();
    } catch (error) {
      section.hidden = false;
      section.replaceChildren(node('h3', 'Changes waiting for votes'), node('p', error.message, 'manage-help'));
    } finally {
      refreshing = false;
    }
  }

  function updateCountdowns() {
    if (!data) return;
    const dialog = section.closest('dialog');
    if (dialog && !dialog.open) return;
    let due = false;
    data.pending.forEach((change) => {
      const countdown = section.querySelector(
        `.change-expiry[data-change-id="${change.id}"]`,
      );
      if (!countdown) return;
      const expiry = expiryLabel(change);
      countdown.textContent = `${change.votes} of ${data.needed} votes (${expiry})`;
      if (expiry === 'Expiring…') due = true;
    });
    if (due) refresh();
  }

  window.setInterval(updateCountdowns, 60_000);
  return { refresh };
}
