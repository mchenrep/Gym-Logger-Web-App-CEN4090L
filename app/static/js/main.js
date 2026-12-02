/* ---- Alert Fade Out ---- */
function alertFadeOut() {
    // Find all success and info alert messages on the page
    const flashMessages = document.querySelectorAll(
        ".flash-messages .alert-success, .flash-messages .alert-info" // Danger/error are excluded so they stay visible
    );

    flashMessages.forEach((message) => {
        setTimeout(() => {
            message.classList.add("fade-out"); // Transition to the 0 opacity version

            message.addEventListener("transitionend", () => { 
                message.remove();
            });
        }, 4000); // Wait 4 seconds before fading out
    });
}

/* ---- Data Confirm Message ---- */
function dataConfirm() {
    // Find every form on the page that has a data-confirm attribute
    const confirmForms = document.querySelectorAll("form[data-confirm]");

    // Add confirmation popup to each matching form
    confirmForms.forEach((form) => {

        form.addEventListener("submit", (event) => {
            const message = form.dataset.confirm;

            // If the user clicks Cancel, prevent the form from submitting
            if (message && !window.confirm(message)) {
                event.preventDefault();
            }
        });
    });
}

function sidebarToggle() {
    const toggle = document.getElementById('sidebar-toggle');
    const root = document.documentElement;
    const backdrop = document.getElementById('sidebar-backdrop');
    const smallScreen = window.matchMedia('(max-width: 720px)');

    if (localStorage.getItem('sidebarCollapsed') === 'true') {
        root.classList.add('sidebar-collapsed');
    }

    toggle.addEventListener('click', () => {
        if (smallScreen.matches) {
            root.classList.toggle('sidebar-open');
        } 
        else {
            const collapsed = root.classList.toggle('sidebar-collapsed');
            localStorage.setItem('sidebarCollapsed', String(collapsed));
        }
    });

    backdrop.addEventListener('click', () => { 
        root.classList.remove('sidebar-open');
    });

    smallScreen.addEventListener('change', () => {
        root.classList.remove('sidebar-open');
    });
}

/* ---- Initialize JS Helpers ---- */
document.addEventListener("DOMContentLoaded", () => {
    alertFadeOut();
    dataConfirm();
    sidebarToggle();
});