  // --- bioinformatics branding v3 ---
  // Independent home-panel collapse (degree instance only) and local logo fallback.
  (() => {
    const collapsePrefix = 'eduflow:home-panel:';
    const readPreference = (key) => {
      try { return window.localStorage.getItem(key); } catch (_) { return null; }
    };
    const writePreference = (key, value) => {
      try { window.localStorage.setItem(key, value); } catch (_) {}
    };
    const setCollapsed = (button, collapsed, persist = true) => {
      const body = document.getElementById(button.getAttribute('aria-controls') || '');
      if (!body) return;
      body.hidden = collapsed;
      button.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
      const label = collapsed
        ? button.dataset.expandLabel || '展开'
        : button.dataset.collapseLabel || '隐藏';
      const text = collapsed
        ? button.dataset.expandText || '展开'
        : button.dataset.collapseText || '隐藏';
      button.setAttribute('aria-label', label);
      button.title = label;
      const textNode = button.querySelector('[data-toggle-label]');
      if (textNode) textNode.textContent = text;
      if (persist) writePreference(collapsePrefix + button.dataset.collapseToggle, collapsed ? '1' : '0');
    };
    const collapseButtons = $$('[data-collapse-toggle]');
    collapseButtons.forEach((button) => {
      const key = collapsePrefix + button.dataset.collapseToggle;
      if (readPreference(key) === '1') setCollapsed(button, true, false);
      button.addEventListener('click', () => {
        const body = document.getElementById(button.getAttribute('aria-controls') || '');
        if (body) setCollapsed(button, !body.hidden);
      });
    });
    const attentionButton = collapseButtons.find((button) => button.dataset.collapseToggle === 'home-attention');
    const revealAttention = () => {
      if (attentionButton && window.location.hash === '#attention') setCollapsed(attentionButton, false);
    };
    window.addEventListener('hashchange', revealAttention);
    revealAttention();

    $$('[data-site-logo]').forEach((image) => {
      const extensions = (image.dataset.logoExtensions || 'png')
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean);
      const base = image.dataset.logoBase || '';
      if (!base || !extensions.length) return;
      let index = 0;
      const fallback = image.closest('.site-footer-logo-frame')?.querySelector('[data-logo-fallback]');
      const org = image.closest('.site-footer-org');
      const showFallback = () => {
        image.hidden = true;
        if (fallback) fallback.hidden = false;
        org?.classList.add('logo-missing');
      };
      image.addEventListener('load', () => {
        image.hidden = false;
        if (fallback) fallback.hidden = true;
        org?.classList.remove('logo-missing');
      });
      image.addEventListener('error', () => {
        index += 1;
        if (index < extensions.length) image.src = `${base}.${extensions[index]}`;
        else showFallback();
      });
      if (!image.getAttribute('src')) image.src = `${base}.${extensions[0]}`;
    });
  })();
