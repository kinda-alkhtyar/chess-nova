// Native forms remain functional without JavaScript. Enhance saved feedback only.
document.querySelectorAll('.toast').forEach((toast) => {
  toast.tabIndex = -1;
  toast.focus({ preventScroll: true });
});
