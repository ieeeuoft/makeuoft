(() => {
    const board = document.querySelector(".hackathonStats-board");
    const displays = Array.from(board.querySelectorAll("dd"), (display) => ({
        value: Number(display.querySelector(".hackathonStats-value").textContent),
        digits: display.querySelectorAll(".hackathonStats-digit"),
    }));

    // The real values stay in the description list for assistive technology.
    // A pulse travels along the bus, powering each seven-segment display in turn.
    let frame;
    function powerUp() {
        const start = performance.now();
        board.classList.add("powering");
        function update(now) {
            let finished = true;
            displays.forEach(({ digits, value }, i) => {
                const progress = landingMotion.enabled
                    ? Math.min(1, Math.max(0, (now - start - i * 250) / 1100))
                    : 1;
                if (progress < 1) finished = false;
                // Step the LEDs at a readable rate, independent of the refresh rate.
                const step = Math.floor(progress * 18) / 18;
                const number = Math.floor(value * (1 - (1 - step) ** 2));
                const text = String(number).padStart(digits.length, "0");
                digits.forEach((digit, j) => {
                    if (digit.dataset.digit !== text[j]) digit.dataset.digit = text[j];
                });
            });
            if (finished) board.classList.remove("powering");
            else frame = requestAnimationFrame(update);
        }
        update(start);
    }

    landingMotion.onView(board, powerUp, () => {
        cancelAnimationFrame(frame);
        board.classList.remove("powering");
        displays.forEach(({ digits, value }) => {
            digits.forEach((digit, j) => (digit.dataset.digit = String(value)[j]));
        });
    });
})();
