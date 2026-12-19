if (typeof fetch === "function") document.documentElement.classList.add("js-quantity");
let quantityRequestInProgress = false;
const feedbackTimers = new WeakMap();

function cancelFeedbackTimer(element) {
    clearTimeout(feedbackTimers.get(element));
    feedbackTimers.delete(element);
}

function dismissStorefrontAlert(alert) {
    cancelFeedbackTimer(alert);
    alert.hidden = true;
    const container = alert.closest(".site-messages");
    if (container && !container.querySelector(".site-alert:not([hidden])")) {
        container.hidden = true;
    }
}

function dismissStorefrontAlerts() {
    document.querySelectorAll(".site-messages .site-alert:not([hidden])")
        .forEach(dismissStorefrontAlert);
}

function makeFeedbackClose(onClose) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "feedback-close";
    button.setAttribute("aria-label", "Dismiss message");
    button.textContent = "×";
    button.addEventListener("click", onClose);
    return button;
}

// Django flash messages (adding/removing products) expire on the storefront.
document.querySelectorAll(".site-messages .site-alert").forEach(alert => {
    const urgent = alert.classList.contains("error") || alert.classList.contains("warning");
    alert.append(makeFeedbackClose(() => dismissStorefrontAlert(alert)));
    feedbackTimers.set(alert, setTimeout(() => dismissStorefrontAlert(alert), urgent ? 5000 : 3000));
});

function quantityFeedback(form, message, error = false, pending = false) {
    const status = form.querySelector(".quantity-status");
    if (!status) return;
    cancelFeedbackTimer(status);
    const clear = () => {
        cancelFeedbackTimer(status);
        status.textContent = "";
        status.classList.remove("error");
    };
    status.textContent = message;
    status.classList.toggle("error", error);
    if (!pending) {
        status.append(makeFeedbackClose(clear));
        feedbackTimers.set(status, setTimeout(clear, error ? 5000 : 3000));
    }
}

function stockLimitMessage(max) {
    if (Number(max) === 0) return "This product is currently out of stock.";
    if (Number(max) === 999) return "Maximum quantity per product is 999.";
    return "Only " + max + " units are available in stock.";
}

function quantityProblem(form) {
    const input = form.querySelector('input[name="quantity"]');
    const value = Number(input.value);
    if (input.value.trim() === "" || !Number.isInteger(value)) {
        return "Enter a valid whole-number quantity.";
    }
    if (value > Number(input.max)) {
        return stockLimitMessage(input.max);
    }
    if (value < Number(input.min)) {
        return "Minimum quantity is " + input.min + ".";
    }
    return "";
}

function rejectQuantity(form, message) {
    dismissStorefrontAlerts();
    form.querySelector('input[name="quantity"]').value = form.dataset.confirmed;
    quantityFeedback(form, message, true);
}

// Match the existing server-side maximum of 999, even for large inventories.
document.querySelectorAll('form[data-cart-quantity] input[name="quantity"]').forEach(input => {
    input.max = Math.min(999, Number(input.max));
});

function restoreShoppingForms() {
    quantityRequestInProgress = false;
    document.querySelectorAll("form[data-shopping-action]").forEach((form) => {
        delete form.dataset.submitting;
        form.querySelectorAll("[data-shopping-disabled]").forEach((element) => {
            element.disabled = false;
            element.removeAttribute("aria-busy");
            delete element.dataset.shoppingDisabled;
        });
    });
}

function updateCartUI(form, data) {
    const input = form.querySelector('input[name="quantity"]');
    input.value = data.quantity;
    input.max = Math.min(999, data.available);
    form.dataset.confirmed = data.quantity;
    document.querySelectorAll("[data-cart-subtotal]").forEach(el => { el.textContent = "₹" + data.subtotal; });
    document.querySelectorAll("[data-cart-line-total]").forEach(el => {
        if (el.dataset.cartLineTotal === form.dataset.productId) el.textContent = "₹" + data.line_total;
    });
    const row = form.closest("[data-cart-row]");
    const warning = row?.querySelector("[data-cart-stock-warning]");
    if (warning) warning.hidden = data.selected_valid;
    document.querySelectorAll("[data-checkout-link]").forEach(el => { el.hidden = !data.can_checkout; });
    document.querySelectorAll("[data-checkout-blocked]").forEach(el => { el.hidden = data.can_checkout; });
    document.querySelectorAll('a.shopping-icon[aria-label^="Cart,"]').forEach(link => {
        link.setAttribute("aria-label", "Cart, " + data.cart_count + " items");
        const badge = link.querySelector(".shopping-count");
        if (badge) badge.textContent = data.cart_count;
    });
}

async function saveQuantity(form) {
    if (form.dataset.submitting) return;
    const input = form.querySelector('input[name="quantity"]');
    dismissStorefrontAlerts();
    if (quantityRequestInProgress) {
        rejectQuantity(form, "Please wait for the current cart update.");
        return;
    }
    const problem = quantityProblem(form);
    if (problem) {
        rejectQuantity(form, problem);
        return;
    }
    if (!form.checkValidity()) return;
    const payload = new FormData(form);
    form.dataset.submitting = "true";
    quantityRequestInProgress = true;
    form.setAttribute("aria-busy", "true");
    quantityFeedback(form, "Updating…", false, true);
    const controls = [...form.querySelectorAll("button, input[type=number]")].filter(el => !el.disabled);
    controls.forEach(el => { el.disabled = true; el.dataset.shoppingDisabled = "true"; });

    try {
        const response = await fetch(form.action, {
            method: "POST",
            body: payload,
            credentials: "same-origin",
            headers: {"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"}
        });
        const data = await response.json();
        if (typeof data.quantity !== "number") throw new Error("Invalid server response");
        updateCartUI(form, data);
        quantityFeedback(form, data.message, !data.success);
        if (data.success && data.quantity === 0) location.reload();
    } catch (error) {
        input.value = form.dataset.confirmed;
        quantityFeedback(form, "Could not confirm the update. Refresh the page and try again.", true);
    } finally {
        quantityRequestInProgress = false;
        form.removeAttribute("aria-busy");
        delete form.dataset.submitting;
        controls.forEach(el => { el.disabled = false; delete el.dataset.shoppingDisabled; });
    }
}

document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-step]");
    if (!button) return;
    const form = button.closest("form[data-cart-quantity]");
    if (!form || form.dataset.submitting) return;
    const input = form.querySelector('input[name="quantity"]');
    const current = Number(input.value || form.dataset.confirmed);
    const step = Number(button.dataset.step);
    const wanted = current + step;
    const max = Number(input.max);
    const min = Number(input.min);

    if (max < min || (step > 0 && wanted > max)) {
        rejectQuantity(form, stockLimitMessage(max));
        return;
    }
    if (wanted < min) {
        rejectQuantity(form, "Minimum quantity is " + min + ".");
        return;
    }

    // If stock fell since the last update, decreasing may jump to the new limit.
    const next = Math.min(max, wanted);
    if (next !== current) {
        input.value = next;
        form.requestSubmit();
    }
});

document.addEventListener("change", (event) => {
    const input = event.target;
    if (input.matches('form[data-cart-quantity] input[name="quantity"]')) {
        const form = input.closest("form");
        const problem = quantityProblem(form);
        if (problem) {
            rejectQuantity(form, problem);
            return;
        }
        if (input.value !== form.dataset.confirmed) form.requestSubmit();
    }
});

// Handle Enter on invalid typed input before native validation blocks submission.
document.addEventListener("invalid", (event) => {
    const input = event.target;
    if (!input.matches('form[data-cart-quantity] input[name="quantity"]')) return;
    event.preventDefault();
    const form = input.closest("form");
    rejectQuantity(form, quantityProblem(form) || "Enter a valid quantity.");
}, true);

// A keyboard attempt at the maximum should give the same feedback as clicking +.
document.addEventListener("keydown", (event) => {
    const input = event.target;
    if (!input.matches('form[data-cart-quantity] input[name="quantity"]')) return;
    if (event.key === "ArrowUp" && Number(input.value) >= Number(input.max)) {
        event.preventDefault();
        rejectQuantity(input.closest("form"), stockLimitMessage(input.max));
    }
});

document.addEventListener("submit", (event) => {
    const form = event.target;
    if (form.matches("form[data-cart-quantity]") && typeof fetch === "function") {
        event.preventDefault();
        saveQuantity(form);
        return;
    }
    if (!form.matches("form[data-shopping-action]")) return;
    if (quantityRequestInProgress || form.dataset.submitting) {
        event.preventDefault();
        return;
    }
    form.dataset.submitting = "true";
    const button = event.submitter;
    if (button && !button.disabled) {
        button.dataset.shoppingDisabled = "true";
        button.setAttribute("aria-busy", "true");
        button.disabled = true;
    }
});

window.addEventListener("pageshow", restoreShoppingForms);
