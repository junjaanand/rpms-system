document.addEventListener('DOMContentLoaded', () => {
  // Mobile sidebar drawer toggle
  const sidebar = document.getElementById('sidebar');
  const backdrop = document.getElementById('sidebarBackdrop');
  const menuBtn = document.getElementById('mobileMenuBtn');

  const closeSidebar = () => {
    sidebar?.classList.remove('is-open');
    backdrop?.classList.remove('is-open');
  };

  menuBtn?.addEventListener('click', () => {
    sidebar?.classList.toggle('is-open');
    backdrop?.classList.toggle('is-open');
  });

  backdrop?.addEventListener('click', closeSidebar);

  // Toast close buttons & gentle auto-dismiss
  document.querySelectorAll('.toast').forEach((toast) => {
    const closeBtn = toast.querySelector('.toast-close');
    closeBtn?.addEventListener('click', () => toast.remove());
    if (!toast.classList.contains('toast-error')) {
      setTimeout(() => toast.remove(), 5500);
    }
  });

  // Login screen demo credential quick-fill
  const usernameInput = document.getElementById('id_username');
  const passwordInput = document.getElementById('id_password');
  document.querySelectorAll('.demo-chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      if (usernameInput && passwordInput) {
        usernameInput.value = chip.dataset.user || '';
        passwordInput.value = chip.dataset.pass || '';
        usernameInput.focus();
      }
    });
  });

  // Accessible Confirmation Modal for forms with data-confirm
  const modal = document.getElementById('confirmModal');
  const modalMessage = document.getElementById('confirmModalMessage');
  const modalCancel = document.getElementById('confirmModalCancel');
  const modalOk = document.getElementById('confirmModalOk');
  let pendingForm = null;

  document.querySelectorAll('form[data-confirm]').forEach((form) => {
    form.addEventListener('submit', (e) => {
      if (form.dataset.confirmed === 'true') return;
      e.preventDefault();
      pendingForm = form;
      if (modalMessage) {
        modalMessage.textContent = form.dataset.confirm || 'Confirm this action?';
      }
      modal?.removeAttribute('hidden');
    });
  });

  const hideModal = () => {
    modal?.setAttribute('hidden', '');
    pendingForm = null;
  };

  modalCancel?.addEventListener('click', hideModal);
  modal?.addEventListener('click', (e) => {
    if (e.target === modal) hideModal();
  });
  modalOk?.addEventListener('click', () => {
    if (pendingForm) {
      pendingForm.dataset.confirmed = 'true';
      pendingForm.submit();
    }
    hideModal();
  });
});
