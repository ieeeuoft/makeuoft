(() => {
    const text = document.querySelector("[data-lcd-typewriter]");
    const board = text.closest(".lcd-board");
    const sentence = text.textContent.trim();

    landingMotion.onView(board, () => {
        const visible = document.createElement("span");
        visible.setAttribute("aria-hidden", "true");
        const accessible = document.createElement("span");
        accessible.className = "sr-only";
        accessible.textContent = sentence;
        text.replaceChildren(accessible, visible);
        board.classList.add("typing");
        const start = performance.now() + 250;
        function type(now) {
            const count = Math.max(0, Math.floor((now - start) / 46));
            if (landingMotion.enabled && count < sentence.length) {
                visible.textContent = sentence.slice(0, count);
                requestAnimationFrame(type);
            } else {
                board.classList.remove("typing");
                text.textContent = sentence;
            }
        }
        requestAnimationFrame(type);
    });
})();
