document.addEventListener('DOMContentLoaded', () => {
  // — Theme Toggle —
  const toggle = document.getElementById('theme-toggle');
  const icon = document.getElementById('theme-icon');
  const saved = localStorage.getItem('theme') || 'dark';
  document.documentElement.setAttribute('data-theme', saved);
  if (icon) icon.textContent = saved === 'dark' ? '🌙' : '☀️';

  if (toggle) {
    toggle.addEventListener('click', () => {
      const current = document.documentElement.getAttribute('data-theme');
      const next = current === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      localStorage.setItem('theme', next);
      if (icon) icon.textContent = next === 'dark' ? '🌙' : '☀️';
    });
  }

  // — Mobile Burger Menu —
  const burger = document.getElementById('nav-burger');
  const navLinks = document.getElementById('nav-links');
  if (burger && navLinks) {
    burger.addEventListener('click', () => {
      burger.classList.toggle('active');
      navLinks.classList.toggle('open');
    });
    navLinks.querySelectorAll('a').forEach(link => {
      link.addEventListener('click', () => {
        burger.classList.remove('active');
        navLinks.classList.remove('open');
      });
    });
  }

  // — Navbar shrink on scroll —
  const nav = document.getElementById('navbar');
  if (nav) {
    window.addEventListener('scroll', () => {
      nav.classList.toggle('scrolled', window.scrollY > 50);
    }, { passive: true });
  }

  // — Auto-dismiss toasts after 4.5s —
  document.querySelectorAll('.ik-toast').forEach(toast => {
    setTimeout(() => {
      toast.style.transition = 'opacity 0.5s, transform 0.5s';
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(100%)';
      setTimeout(() => toast.remove(), 500);
    }, 4500);
  });

  // — Scroll Reveal Animations —
  const reveals = document.querySelectorAll('.ik-reveal');
  if (reveals.length > 0) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
    reveals.forEach(el => observer.observe(el));
  }

  // — Copy payment message to clipboard —
  document.querySelectorAll('.ik-copy-msg').forEach(btn => {
    btn.addEventListener('click', async () => {
      const msg = btn.getAttribute('data-msg');
      if (!msg) return;
      try {
        await navigator.clipboard.writeText(msg);
        const original = btn.textContent;
        btn.textContent = '✓ Copiado';
        setTimeout(() => { btn.textContent = original; }, 2000);
      } catch {
        alert(msg);
      }
    });
  });

  // — Set minimum booking date to today —
  const fechaInput = document.getElementById('fecha-input');
  if (fechaInput) {
    const today = new Date();
    const yyyy = today.getFullYear();
    const mm = String(today.getMonth() + 1).padStart(2, '0');
    const dd = String(today.getDate()).padStart(2, '0');
    fechaInput.min = `${yyyy}-${mm}-${dd}`;
  }

  // — Suggest 30% deposit on budget input —
  const precioInput = document.getElementById('precio-input');
  const depositoInput = document.getElementById('deposito-input');
  const suggestBtn = document.getElementById('suggest-deposit-btn');
  if (precioInput && depositoInput && suggestBtn) {
    precioInput.addEventListener('input', () => {
      const val = parseFloat(precioInput.value);
      if (!isNaN(val) && val > 0) {
        const sugerido = Math.round((val * 0.3) / 1000) * 1000;
        suggestBtn.textContent = `Usar 30% ($${sugerido.toLocaleString('es-CO')})`;
        suggestBtn.dataset.amount = sugerido;
        suggestBtn.style.display = 'inline-flex';
      } else {
        suggestBtn.style.display = 'none';
      }
    });
    suggestBtn.addEventListener('click', () => {
      if (suggestBtn.dataset.amount) {
        depositoInput.value = suggestBtn.dataset.amount;
        depositoInput.focus();
      }
    });
  }

  // — Flash Gallery Lightbox Modal —
  const modal = document.getElementById('flash-modal');
  const modalImg = document.getElementById('flash-modal-img');
  const modalTitle = document.getElementById('flash-modal-title');
  const modalClose = document.getElementById('flash-modal-close');
  const modalBook = document.getElementById('flash-modal-book');
  const ideaInput = document.getElementById('idea-input');

  if (modal) {
    const closeModal = () => {
      modal.classList.remove('open');
      modal.setAttribute('aria-hidden', 'true');
    };

    document.querySelectorAll('.ik-flash-trigger').forEach(card => {
      const openCard = () => {
        const title = card.dataset.title || '';
        const img = card.dataset.img || '';
        modalImg.src = img;
        modalImg.alt = title;
        modalTitle.textContent = title;
        modal.classList.add('open');
        modal.setAttribute('aria-hidden', 'false');
      };
      card.addEventListener('click', openCard);
      card.addEventListener('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          openCard();
        }
      });
    });

    if (modalClose) modalClose.addEventListener('click', closeModal);
    modal.querySelector('.ik-modal__backdrop')?.addEventListener('click', closeModal);
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && modal.classList.contains('open')) closeModal();
    });

    if (modalBook && ideaInput) {
      modalBook.addEventListener('click', () => {
        ideaInput.value = `Flash: ${modalTitle.textContent}`;
        closeModal();
        document.getElementById('reservar')?.scrollIntoView({ behavior: 'smooth' });
        setTimeout(() => ideaInput.focus(), 500);
      });
    }
  }
});
