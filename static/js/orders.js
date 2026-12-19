// Prevent repeated clicks without replacing the server's idempotency checks.
document.querySelectorAll("form[data-order-submit]").forEach(form => {
    form.addEventListener("submit", event => {
        if (form.dataset.orderSubmitting) {
            event.preventDefault();
            return;
        }
        form.dataset.orderSubmitting = "true";
        if (event.submitter) {
            event.submitter.dataset.originalText = event.submitter.textContent;
            event.submitter.textContent = "Please wait…";
            event.submitter.disabled = true;
            event.submitter.setAttribute("aria-busy", "true");
        }
    });
});
window.addEventListener("pageshow", () => {
    document.querySelectorAll("form[data-order-submit]").forEach(form => {
        delete form.dataset.orderSubmitting;
        form.querySelectorAll("[data-original-text]").forEach(button => {
            button.disabled = false;
            button.textContent = button.dataset.originalText;
            button.removeAttribute("aria-busy");
            delete button.dataset.originalText;
        });
    });
});
