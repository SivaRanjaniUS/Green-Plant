document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("payment-start");
    const confirmForm = document.getElementById("payment-confirm");
    const feedback = document.getElementById("payment-feedback");
    const checkForm = document.getElementById("payment-check");
    if (!form || !confirmForm || !feedback) return;
    const button = form.querySelector("button");
    const say = (text) => { feedback.textContent = text; };
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (button.disabled) return;
        if (typeof window.Razorpay !== "function") {
            say("Payment checkout could not load. Check your connection and refresh the page.");
            return;
        }
        button.disabled = true;
        say("Preparing secure test checkout…");
        try {
            const response = await fetch(form.action, {
                method: "POST", body: new FormData(form), credentials: "same-origin",
                headers: {"Accept": "application/json"}
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Unable to start payment.");
            const cancel = form.closest(".checkout-summary").querySelector("details");
            if (cancel) cancel.hidden = true;
            if (checkForm) checkForm.hidden = false;
            let confirming = false;
            data.handler = (result) => {
                confirming = true;
                say("Verifying payment with the gateway…");
                for (const name of ["razorpay_payment_id", "razorpay_order_id", "razorpay_signature"]) {
                    confirmForm.elements[name].value = result[name] || "";
                }
                confirmForm.submit();
            };
            data.modal = {ondismiss: () => {
                if (confirming) return;
                say("Checkout closed. Checking payment status…");
                if (checkForm) checkForm.submit();
                else window.location.reload();
            }};
            const checkout = new Razorpay(data);
            checkout.on("payment.failed", async (event) => {
                say("Test payment not completed. Checking status with Razorpay…");
                // Only log non-sensitive diagnostic codes, never the entire payload.
                console.info("Razorpay payment outcome:", event?.error?.code, event?.error?.reason);
                if (checkForm) {
                    try {
                        const response = await fetch(checkForm.action, {
                            method: "POST", body: new FormData(checkForm),
                            credentials: "same-origin", headers: {"Accept": "application/json"}
                        });
                        const result = await response.json();
                        if (!response.ok) throw new Error(result.error || "Status unavailable.");
                        if (!confirming) say(result.message);
                    } catch {
                        if (!confirming) say("Check payment status after closing checkout.");
                    }
                }
            });
            say("Test checkout opened.");
            checkout.open();
        } catch (error) {
            say(error.message || "Payment could not be started. Check the order status.");
            button.disabled = false;
        }
    });
});
