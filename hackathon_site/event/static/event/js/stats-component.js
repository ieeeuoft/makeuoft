function initStatsScroll() {
    const board = document.querySelector(".hackathonStats-board");
    if (!board) return;
    const section = board.closest(".hackathonStats");
    const digits = Array.from(board.querySelectorAll(".hackathonStats-digit"));
    const pins = Array.from(board.querySelectorAll(".hackathonStats-pin")).map(
        (pin) => {
            const boxDigits = pin
                .closest(".hackathonStats-stat")
                .querySelectorAll(".hackathonStats-digit");
            const isRight =
                pin.classList.contains("hackathonStats-pin--topRight") ||
                pin.classList.contains("hackathonStats-pin--bottomRight");
            return {
                element: pin,
                digitIndex: digits.indexOf(
                    boxDigits[isRight ? boxDigits.length - 1 : 0]
                ),
            };
        }
    );
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    const clamp = (value) => Math.max(0, Math.min(1, value));

    function clearLighting() {
        board.classList.remove("is-scroll-lit");
        pins.forEach(({ element }) => element.style.removeProperty("--pin-power"));
        digits.forEach((digit) => {
            digit.style.removeProperty("--stat-segment-color");
            digit.style.removeProperty("--stat-segment-glow");
        });
    }

    function paint() {
        if (reducedMotion.matches) {
            clearLighting();
            return;
        }

        board.classList.add("is-scroll-lit");
        const bounds = section.getBoundingClientRect();
        const travel = window.innerHeight + bounds.height;
        const distance = window.innerHeight - bounds.top;
        const lightProgress = clamp((distance / travel - 0.08) / 0.84);
        const brightnesses = digits.map((digit, index) => {
            const amount = clamp(lightProgress * digits.length - index);
            return amount * amount * (3 - 2 * amount);
        });
        digits.forEach((digit, index) => {
            const brightness = brightnesses[index];
            const channel = Math.round(240 * (1 - brightness));
            digit.style.setProperty(
                "--stat-segment-color",
                `rgb(${channel}, ${channel}, ${channel})`
            );
            digit.style.setProperty(
                "--stat-segment-glow",
                `0 0 5px rgba(245, 166, 35, ${brightness * 0.35})`
            );
        });
        pins.forEach(({ element, digitIndex }) => {
            element.style.setProperty("--pin-power", brightnesses[digitIndex]);
        });
    }

    window.addEventListener("scroll", paint, { passive: true });
    window.addEventListener("resize", paint);
    window.addEventListener("pageshow", paint);
    reducedMotion.addEventListener("change", paint);
    if (typeof ResizeObserver !== "undefined") {
        new ResizeObserver(paint).observe(section);
    }
    paint();
}

$(document).ready(initStatsScroll);
