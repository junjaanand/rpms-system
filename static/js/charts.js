document.addEventListener('DOMContentLoaded', () => {
  // Apply server-provided percentages to progress bars smoothly
  document.querySelectorAll('.progress-fill[data-width-pct]').forEach((bar) => {
    const pct = Number(bar.dataset.widthPct || 0);
    bar.style.width = `${Math.max(0, Math.min(100, pct))}%`;
  });
});
