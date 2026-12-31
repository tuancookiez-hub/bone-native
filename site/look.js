// Runs before the page is drawn, so that it does not flash in the other look.
try { const look = localStorage.getItem("bone-look"); if (look === "dark" || look === "light") document.documentElement.dataset.look = look; } catch { /* Then the look of the system stays. */ }
