const searchToggle = document.querySelector('.search-toggle');
const searchPanel = document.querySelector('.search-panel');
const menuButton = document.querySelector('.menu-button');
const nav = document.querySelector('.main-nav');

searchToggle?.addEventListener('click', () => {
    searchPanel.classList.toggle('open');
    if (searchPanel.classList.contains('open')) {
        searchPanel.querySelector('input').focus();
    }
});

menuButton?.addEventListener('click', () => {
    menuButton.classList.toggle('open');
    nav.classList.toggle('open');
});

let cartCount = 0;
const countElement = document.querySelector('.cart-count');

document.querySelectorAll('.add-cart').forEach((button) => {
    button.addEventListener('click', () => {
        cartCount += 1;
        countElement.textContent = cartCount;
        button.classList.add('added');
        button.textContent = '✓';
        setTimeout(() => {
            button.classList.remove('added');
            button.textContent = '+';
        }, 900);
    });
});

document.querySelectorAll('.favorite').forEach((button) => {
    button.addEventListener('click', () => {
        button.classList.toggle('active');
        button.textContent = button.classList.contains('active') ? '♥' : '♡';
    });
});
