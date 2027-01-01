(() => {
  const AFFILIATE_HOSTS = [
    ['bookshop.org', 'bookshop'],
    ['amazon.com', 'amazon'],
    ['viator.com', 'viator'],
  ];

  document.addEventListener(
    'click',
    (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;
      const link = target.closest('a[href]');
      if (!(link instanceof HTMLAnchorElement)) return;
      let parsed;
      try {
        parsed = new URL(link.href);
      } catch {
        return;
      }
      const host = parsed.hostname.toLowerCase();
      const match = AFFILIATE_HOSTS.find(([domain]) => host === domain || host.endsWith(`.${domain}`));
      if (!match) return;
      const glass = window.glass;
      if (glass && typeof glass.capture === 'function') {
        glass.capture('click_affiliate', {
          partner: match[1],
          path: window.location.pathname,
        });
      }
    },
    { passive: true }
  );
})();
