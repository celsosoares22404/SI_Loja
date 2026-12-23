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

const adminTabs = document.querySelectorAll('.admin-tab');
const adminPanels = document.querySelectorAll('.admin-tab-panel');

adminTabs.forEach((tab) => {
    tab.addEventListener('click', () => {
        adminTabs.forEach((item) => item.classList.remove('active'));
        adminPanels.forEach((panel) => panel.classList.remove('active'));

        tab.classList.add('active');
        document.querySelector(`[data-admin-panel="${tab.dataset.adminTab}"]`)?.classList.add('active');
    });
});

// Separadores da página inicial: o endereço (#servicos, #contactos) indica qual está aberto.
const tabLinks = document.querySelectorAll('[data-tab]');
const tabPanels = document.querySelectorAll('.tab-panel');

function showTab(hash) {
    const target = hash.length > 1 ? document.getElementById(hash.slice(1)) : null;
    const panel = target?.closest('.tab-panel') ?? tabPanels[0];

    tabPanels.forEach((item) => { item.hidden = item !== panel; });
    // O mapa só carrega com o separador visível; escondido, ficaria com o tamanho errado.
    panel.querySelectorAll('iframe[data-src]').forEach((frame) => {
        frame.src = frame.dataset.src;
        frame.removeAttribute('data-src');
    });
    tabLinks.forEach((link) => {
        const active = link.dataset.tab === panel.id;
        link.classList.toggle('active', active);
        if (active) {
            link.setAttribute('aria-current', 'page');
        } else {
            link.removeAttribute('aria-current');
        }
    });

    // Um separador abre no topo; uma secção interna (#novidades) abre no próprio sítio.
    if (target && target !== panel) {
        target.scrollIntoView();
    } else {
        window.scrollTo(0, 0);
    }
}

if (tabPanels.length) {
    tabLinks.forEach((link) => {
        link.addEventListener('click', (event) => {
            event.preventDefault();
            if (location.hash !== link.hash) {
                history.pushState(null, '', link.hash);
            }
            showTab(link.hash);
            menuButton?.classList.remove('open');
            nav?.classList.remove('open');
        });
    });
    window.addEventListener('popstate', () => showTab(location.hash));
    if (location.hash) {
        showTab(location.hash);
    } else {
        tabPanels.forEach((item, index) => { item.hidden = index !== 0; });
    }
}

// Galeria do produto: clicar numa miniatura troca a fotografia principal.
const mainPhoto = document.querySelector('#foto-principal');
const thumbs = document.querySelectorAll('.gallery-thumbs a');

thumbs.forEach((thumb) => {
    thumb.addEventListener('click', (event) => {
        event.preventDefault();
        mainPhoto.src = thumb.href;
        mainPhoto.alt = thumb.querySelector('img').alt;
        thumbs.forEach((item) => {
            item.classList.toggle('active', item === thumb);
            item.removeAttribute('aria-current');
        });
        thumb.setAttribute('aria-current', 'true');
    });
});
