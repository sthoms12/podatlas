document.addEventListener(
  'error',
  function (evt) {
    var target = evt.target;
    if (target instanceof HTMLImageElement && target.hasAttribute('data-hide-on-error')) {
      target.style.display = 'none';
    }
  },
  true
);
