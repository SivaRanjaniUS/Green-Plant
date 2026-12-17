document.querySelectorAll("form").forEach((form) => {

    const button = form.querySelector('button[type="submit"]');

    if (!button) return;

    const originalText = button.textContent;

    form.addEventListener("submit", () => {

        button.disabled = true;
        button.textContent = "Please wait...";

    });

    window.addEventListener("pageshow", () => {

        button.disabled = false;
        button.textContent = originalText;

    });

});

document.querySelectorAll('input[type="password"]').forEach((input) => {

    const wrapper = document.createElement("div");
    wrapper.className = "password-wrapper";

    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);

    const toggle = document.createElement("button");

    toggle.type = "button";
    toggle.className = "password-toggle";
    toggle.textContent = "Show";
    toggle.setAttribute("aria-label", "Show password");

    wrapper.appendChild(toggle);

    toggle.addEventListener("click", () => {

        const isHidden = input.type === "password";

        input.type = isHidden ? "text" : "password";

        toggle.textContent = isHidden ? "Hide" : "Show";

        toggle.setAttribute(
            "aria-label",
            isHidden ? "Hide password" : "Show password"
        );

    });

});