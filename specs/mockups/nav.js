// Mockup-only: set body[data-state] from the URL hash, e.g. review.html#diff source
const set=()=>{const s=(location.hash||'#'+(document.body.dataset.initial||'default')).slice(1).replace(/,/g,' ');document.body.dataset.state=s;
document.querySelectorAll('.mock-bar a[data-s]').forEach(a=>a.classList.toggle('on',a.dataset.s===s))};
addEventListener('hashchange',set);set();
