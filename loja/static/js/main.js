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

document.querySelectorAll('.add-cart').forEach((button) => {
    button.addEventListener('click', () => {
        button.classList.add('added');
        setTimeout(() => button.classList.remove('added'), 900);
    });
});

document.querySelectorAll('.favorite').forEach((button) => {
    button.addEventListener('click', () => {
        button.classList.toggle('active');
        button.textContent = button.classList.contains('active') ? '♥' : '♡';
    });
});
