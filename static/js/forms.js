document.addEventListener('DOMContentLoaded', () => {
  // Live Eligibility Checker on Apply page
  const applyForm = document.getElementById('applyForm');
  const candidateSelect = document.getElementById('candidate_id');
  const jobSelect = document.getElementById('job_id');
  const checkBtn = document.getElementById('checkEligibilityBtn');
  const container = document.getElementById('eligibilityResultContainer');

  const escapeHtml = (str) =>
    String(str ?? '').replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    }[ch]));

  async function runEligibilityCheck() {
    if (!applyForm || !candidateSelect || !jobSelect || !container) return;
    const cid = candidateSelect.value;
    const jid = jobSelect.value;
    if (!cid || !jid) {
      container.innerHTML = `
        <div class="empty-state">
          <strong>Select a Candidate &amp; Job</strong>
          <p>Eligibility rules will evaluate automatically and show exact pass/fail reasons.</p>
        </div>`;
      return;
    }

    const endpoint = applyForm.dataset.eligibilityUrl;
    container.innerHTML = `<div class="empty-state-sm">Evaluating eligibility rules...</div>`;

    try {
      const resp = await fetch(`${endpoint}?candidate_id=${encodeURIComponent(cid)}&job_id=${encodeURIComponent(jid)}`);
      const data = await resp.json();
      if (!resp.ok) {
        container.innerHTML = `<div class="verdict-banner verdict-fail"><strong>Error</strong><span>${escapeHtml(data.error)}</span></div>`;
        return;
      }

      const verdictClass = data.eligible ? 'verdict-pass' : 'verdict-fail';
      const verdictTitle = data.eligible ? 'ELIGIBLE' : 'NOT ELIGIBLE';
      const verdictSub = data.eligible
        ? `${escapeHtml(data.candidate.name)} satisfies all criteria for ${escapeHtml(data.job.title)}.`
        : escapeHtml(data.reasons.join('; '));

      const checksHtml = (data.checks || []).map((chk) => `
        <li class="rule-item ${chk.passed ? 'is-pass' : 'is-fail'}">
          <span class="rule-icon">${chk.passed ? '&#10003;' : '&#10007;'}</span>
          <div>
            <strong>${escapeHtml(chk.label)}</strong>
            <div class="muted small">${escapeHtml(chk.detail)}</div>
          </div>
        </li>
      `).join('');

      let skillHtml = '';
      if (data.skill_summary && data.skill_summary.required && data.skill_summary.required.length) {
        const matched = data.skill_summary.matched.length ? escapeHtml(data.skill_summary.matched.join(', ')) : 'None';
        const missing = data.skill_summary.missing_mandatory.length ? escapeHtml(data.skill_summary.missing_mandatory.join(', ')) : 'None';
        skillHtml = `
          <div class="callout callout-neutral mt-md">
            <strong>Skill Match Insight:</strong> Matched [${matched}] &bull; Missing Mandatory [${missing}]
          </div>`;
      }

      container.innerHTML = `
        <div class="verdict-banner ${verdictClass}">
          <strong>${verdictTitle}</strong>
          <span>${verdictSub}</span>
        </div>
        <ul class="rule-checklist">${checksHtml}</ul>
        ${skillHtml}
      `;
    } catch {
      container.innerHTML = `<div class="verdict-banner verdict-fail"><strong>Network Error</strong><span>Unable to verify eligibility right now.</span></div>`;
    }
  }

  candidateSelect?.addEventListener('change', runEligibilityCheck);
  jobSelect?.addEventListener('change', runEligibilityCheck);
  checkBtn?.addEventListener('click', runEligibilityCheck);

  // Client-side validation hints on form submit
  document.querySelectorAll('form[data-validate-form]').forEach((form) => {
    form.addEventListener('submit', (e) => {
      let valid = true;
      form.querySelectorAll('.field-error').forEach((el) => el.remove());
      form.querySelectorAll('.is-invalid').forEach((el) => el.classList.remove('is-invalid'));

      form.querySelectorAll('input[required], select[required]').forEach((input) => {
        if (!input.checkValidity()) {
          valid = false;
          input.classList.add('is-invalid');
          const msg = document.createElement('div');
          msg.className = 'field-error';
          msg.textContent = input.validationMessage || 'Please enter a valid value.';
          input.parentElement?.appendChild(msg);
        }
      });

      if (!valid) {
        e.preventDefault();
      }
    });
  });
});
