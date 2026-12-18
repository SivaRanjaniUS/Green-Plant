// Native details elements remain keyboard-accessible without JavaScript.
const dropdowns = document.querySelectorAll("details.nav-dropdown");

dropdowns.forEach((dropdown) => {
    dropdown.addEventListener("toggle", () => {
        if (dropdown.open) {
            dropdowns.forEach((other) => {
                if (other !== dropdown) other.open = false;
            });
        }
    });
});

document.addEventListener("click", (event) => {
    dropdowns.forEach((dropdown) => {
        if (!dropdown.contains(event.target)) dropdown.open = false;
    });
});

document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
        const opened = document.querySelector("details.nav-dropdown[open]");
        if (opened) {
            opened.open = false;
            opened.querySelector("summary")?.focus();
        }
    }
});

// Fall back when a database record exists but the uploaded file cannot load.
document.querySelectorAll("img[data-fallback]").forEach((image) => {
    const useFallback = () => {
        const fallback = image.dataset.fallback;
        if (fallback) {
            delete image.dataset.fallback;
            image.src = fallback;
        }
    };
    image.addEventListener("error", useFallback);
    if (image.complete && !image.naturalWidth) useFallback();
});

document.querySelectorAll("img[data-brand-image]").forEach((image) => {
    const showTextBrand = () => {
        image.hidden = true;
        const fallback = image.parentElement.querySelector(".brand-fallback");
        if (fallback) fallback.hidden = false;
    };
    image.addEventListener("error", showTextBrand);
    if (image.complete && !image.naturalWidth) showTextBrand();
});
