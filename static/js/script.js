// JavaScript for MediCare Healthcare Management System

document.addEventListener('DOMContentLoaded', function() {
    // ── Auto-dismiss alerts after 5 seconds ───────────────────────────────
    const alerts = document.querySelectorAll('.alert:not(.alert-static)');
    alerts.forEach(function(alert) {
        setTimeout(function() {
            const closeButton = alert.querySelector('.btn-close');
            if (closeButton) {
                closeButton.click();
            }
        }, 5000);
    });

    // ── Initialize date fields with current date ──────────────────────────
    const dateInputs = document.querySelectorAll('input[type="date"]');
    const today = new Date().toISOString().split('T')[0];
    
    dateInputs.forEach(function(input) {
        if (!input.value && input.name === 'start_date') {
            input.value = today;
        }
    });

    // ── Floating Action Animations or micro-interactions ──────────────────
    const cards = document.querySelectorAll('.stat-card, .content-card, .feature-card');
    cards.forEach(card => {
        card.addEventListener('mouseenter', () => {
            card.style.transform = 'translateY(-2px)';
        });
        card.addEventListener('mouseleave', () => {
            card.style.transform = 'translateY(0)';
        });
    });
});
