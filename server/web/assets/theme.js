// Before the first paint, so that the page never flashes in the other theme.
{ const t = localStorage.theme; if (t === 'light' || t === 'dark') document.documentElement.dataset.theme = t }
