(() => {
    const menu = document.querySelector(".menu-toggle");
    if (menu) {
        document.documentElement.classList.add("enhanced");
        const close = () => menu.setAttribute("aria-expanded", "false");
        menu.addEventListener("click", () => {
            menu.setAttribute(
                "aria-expanded",
                menu.getAttribute("aria-expanded") !== "true"
            );
        });
        document.addEventListener("click", (event) => {
            if (!menu.contains(event.target)) close();
        });
        document.addEventListener("keydown", (event) => {
            if (
                event.key === "Escape" &&
                menu.getAttribute("aria-expanded") === "true"
            ) {
                close();
                menu.focus();
            }
        });
        document.addEventListener("focusin", (event) => {
            if (!event.target.closest(".navigation")) close();
        });
    }
    document.querySelectorAll(".input-field,.check-field").forEach((group) => {
        const field = group.querySelector("input,select,textarea");
        const error = group.querySelector(".formFieldError");
        if (field && error) {
            error.id = field.id + "-error";
            field.setAttribute("aria-invalid", "true");
            field.setAttribute("aria-describedby", error.id);
        }
    });
})();
