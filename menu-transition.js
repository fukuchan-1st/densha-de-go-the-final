const activeTransitions = new WeakMap();

export function animateMenuIn(element, direction = 1, {distance = 20, duration = 240} = {}) {
 if (!element?.animate) return;
 activeTransitions.get(element)?.cancel();
 if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
 const animation = element.animate([
  {opacity: .38, translate: `${direction * distance}px 0`},
  {opacity: 1, translate: '0 0'}
 ], {duration, easing: 'cubic-bezier(.22,.7,.24,1)'});
 activeTransitions.set(element, animation);
}
