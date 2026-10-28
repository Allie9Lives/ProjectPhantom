const menuButton = document.getElementById('menuButton');
const dropdownMenu = document.getElementById('dropdownMenu');


function setMenuOpen(open) {
    dropdownMenu.hidden = !open;
    menuButton.setAttribute('aria-expanded', String(open));

    if (open) {
        menuButton.setAttribute('aria-label', 'Close navigation');
    } else {
        menuButton.setAttribute('aria-label', 'Open navigation');
    }
}


menuButton.addEventListener('click', () => {
    setMenuOpen(dropdownMenu.hidden);
});


document.addEventListener('click', (event) => {
    if (
        !dropdownMenu.contains(event.target) &&
        !menuButton.contains(event.target)
    ) {
        setMenuOpen(false);
    }
});


dropdownMenu.addEventListener('click', (event) => {
    if (event.target.closest('a')) {
        setMenuOpen(false);
    }
});


document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !dropdownMenu.hidden) {
        setMenuOpen(false);
        menuButton.focus();
    }
});
