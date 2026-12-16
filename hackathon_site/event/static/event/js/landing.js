// Decorative motion can stop independently of the real event time.
const landingMotion = (() => {
    const preference = matchMedia("(prefers-reduced-motion: reduce)");
    const toggle = document.querySelector(".motion-toggle");
    let paused = false;
    function sync() {
        toggle.hidden = preference.matches;
        const label = paused ? "Resume animations" : "Pause animations";
        toggle.title = label;
        toggle.setAttribute("aria-label", label);
        document.body.classList.toggle("motion-off", paused || preference.matches);
        document.dispatchEvent(new Event("motionchange"));
    }
    toggle.addEventListener("click", () => {
        paused = !paused;
        sync();
    });
    preference.addEventListener("change", sync);
    sync();

    if ("IntersectionObserver" in window) {
        const visibility = new IntersectionObserver((entries) => {
            for (const entry of entries) {
                entry.target.classList.toggle("offscreen", !entry.isIntersecting);
            }
        });
        document
            .querySelectorAll(".board, .lcd-definition, .faq-panel")
            .forEach((element) => visibility.observe(element));
    }

    // Keep the final text in the document until the display is actually in view.
    function onView(element, start, onExit) {
        if (!("IntersectionObserver" in window)) return;
        let active = false;
        const observer = new IntersectionObserver(
            (entries) => {
                for (const entry of entries) {
                    // Rearm only after a full exit so small scrolls don't restart a count.
                    if (!entry.isIntersecting) {
                        if (active) onExit();
                        active = false;
                    } else if (!active && entry.intersectionRatio >= 0.35) {
                        active = !document.body.classList.contains("motion-off");
                        if (active) start();
                        if (!onExit) return observer.disconnect();
                    }
                }
            },
            { threshold: [0, 0.35] }
        );
        observer.observe(element);
    }
    return {
        onView,
        get enabled() {
            return !document.body.classList.contains("motion-off");
        },
    };
})();

(() => {
    const updates = document.getElementById("updates");
    if (updates) {
        function showForm() {
            updates.open = true;
            updates.scrollIntoView();
        }
        document.querySelectorAll('a[href="#updates"]').forEach((link) => {
            link.addEventListener("click", showForm);
        });
        if (updates.hasAttribute("data-feedback") || location.hash === "#updates")
            showForm();
    }

    const timer = document.querySelector(".timer");
    // Count down to each milestone in turn. Like the server, applications are open
    // from the opening date (inclusive) until the closing date (exclusive). The
    // application dates are left out until the opening date is announced.
    const milestones = [
        [timer.dataset.open, "Applications open in", timer.dataset.openCaption],
        [timer.dataset.close, "Applications close in", timer.dataset.closeCaption],
        [timer.dataset.start, timer.dataset.startTitle, timer.dataset.startCaption],
    ]
        .filter(([date]) => date)
        .map(([date, title, caption]) => ({ time: Date.parse(date), title, caption }));
    // Says what the countdown is counting down to
    const caption = timer.nextElementSibling;
    const displays = Array.from(timer.querySelectorAll(".flip-display"));
    let timeout;
    let visible = false;
    function setNumber(display, value, animate) {
        const field = display.nextElementSibling;
        const previous = field.textContent;
        if (previous === value && display.childElementCount) return;
        field.textContent = value;
        // Each flap has a fixed width. Only replace digits that actually turned.
        if (display.childElementCount !== value.length) display.replaceChildren();
        [...value].forEach((digit, i) => {
            const old = display.children[i];
            if (old && previous[i] === digit) return;
            const flap = document.createElement("span");
            flap.className = "flap";
            flap.textContent = digit;
            if (animate && old) {
                flap.dataset.from = previous[i];
                flap.dataset.to = digit;
                const bottom = document.createElement("span");
                bottom.textContent = previous[i];
                flap.append(bottom);
                // Discard the old face once the lower half has settled.
                function settle(event) {
                    if (event.animationName !== "fold-down") return;
                    bottom.remove();
                    delete flap.dataset.from;
                    delete flap.dataset.to;
                    flap.removeEventListener("animationend", settle);
                    flap.removeEventListener("animationcancel", settle);
                }
                flap.addEventListener("animationend", settle);
                flap.addEventListener("animationcancel", settle);
            }
            if (old) old.replaceWith(flap);
            else display.append(flap);
        });
    }
    function tick() {
        clearTimeout(timeout);
        const now = Date.now();
        const next = milestones.find((milestone) => now < milestone.time);
        const title = timer.previousElementSibling;
        if (!next) {
            timer.hidden = true;
            title.textContent = "MakeUofT 2027";
            caption.textContent = timer.dataset.startCaption;
            return;
        }
        const remaining = next.time - now;
        title.textContent = next.title;
        caption.textContent = next.caption;
        const live = landingMotion.enabled;
        const seconds = live
            ? Math.ceil(remaining / 1000)
            : Math.ceil(remaining / 60000) * 60;
        const parts = [
            Math.floor(seconds / 86400),
            Math.floor(seconds / 3600) % 24,
            Math.floor(seconds / 60) % 60,
            seconds % 60,
        ];
        displays.forEach((display, i) =>
            setNumber(display, String(parts[i]).padStart(2, "0"), visible && live)
        );
        timer.hidden = false;
        if (visible && !document.hidden) {
            const interval = live ? 1000 : 60000;
            timeout = setTimeout(tick, remaining % interval || interval);
        }
    }
    tick();
    if ("IntersectionObserver" in window) {
        new IntersectionObserver(([entry]) => {
            visible = entry.isIntersecting;
            tick();
        }).observe(timer);
    } else {
        visible = true;
        tick();
    }
    document.addEventListener("motionchange", tick);
    document.addEventListener("visibilitychange", tick);

    const video = document.querySelector(".video-cover");
    video.addEventListener("click", (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        const player = document.createElement("iframe");
        player.title = "MakeUofT highlights";
        player.allow = "autoplay; fullscreen";
        // YouTube won't play an embed without knowing which site it's on (error
        // 153), and the site's own referrer policy (same-origin) hides that
        player.referrerPolicy = "strict-origin-when-cross-origin";
        player.src = "https://www.youtube-nocookie.com/embed/KPeTfGlh9DE?autoplay=1";
        video.replaceWith(player);
        player.focus();
    });

    const photos = document.querySelectorAll(".gallery img");
    let index = 0;
    document.querySelectorAll(".gallery button").forEach((button, i) => {
        button.addEventListener("click", () => {
            photos[index].hidden = true;
            index = (index + (i ? 1 : -1) + photos.length) % photos.length;
            photos[index].hidden = false;
        });
    });

    // The bar follows the artwork at its lower edge. The active link follows
    // the reading position farther down the page.
    const header = document.querySelector(".masthead");
    const palette = getComputedStyle(header);
    const hero = document.querySelector(".hero");
    const circuit = document.querySelector(".pcb-edge");
    const faq = document.querySelector("#faq");
    const sunrise = document.querySelector(".sunrise");
    const gallery = document.querySelector(".showcase");
    const footer = document.querySelector("#contact");
    function rgb(name) {
        const hex = palette.getPropertyValue("--" + name).trim();
        return hex.match(/[a-f0-9]{2}/gi).map((pair) => parseInt(pair, 16));
    }
    let stops;
    function measureFades() {
        const edge = window.scrollY - header.offsetHeight;
        const top = (node) => node.getBoundingClientRect().top + edge;
        const lake = top(hero) + hero.offsetHeight;
        const skyline = parseFloat(getComputedStyle(hero, "::after").height);
        const end = document.documentElement.scrollHeight - window.innerHeight;
        // Use the visible edges of the waves, leaving the bar solid between them.
        stops = [
            [lake - skyline * 0.55, rgb("harbour")],
            [lake, rgb("lake")],
            [top(circuit), rgb("lake")],
            [top(circuit) + circuit.offsetHeight, rgb("deep-blue")],
            [top(faq) - 36, rgb("midnight")],
            [top(sunrise) + sunrise.offsetHeight * 0.29, rgb("midnight")],
            [top(sunrise) + sunrise.offsetHeight * 0.54, rgb("amber")],
            [top(sunrise) + sunrise.offsetHeight * 0.69, rgb("sunlight")],
            [top(gallery), rgb("sunlight")],
            [top(gallery) + gallery.offsetHeight, rgb("workbench")],
            // The footer is shorter than a viewport, so finish as it comes into view.
            [end - footer.offsetHeight, rgb("workbench")],
            [end, rgb("amber")],
        ];
        markSection();
    }
    // Switch halfway across each edge rather than mixing two scenes, which passes
    // through muddy steel blues and olives. The stylesheet eases the switch.
    function headerColour(y) {
        const next = stops.findIndex(([position]) => position > y);
        if (next === -1) return stops[stops.length - 1][1];
        if (next === 0) return stops[0][1];
        const [start, from] = stops[next - 1];
        const [end, to] = stops[next];
        return y - start < (end - start) / 2 ? from : to;
    }

    let lastColour;
    function paintHeader() {
        const colour = headerColour(window.scrollY);
        const background = "rgb(" + colour.join(",") + ")";
        if (background === lastColour) return;
        lastColour = background;
        // Use relative luminance so the navigation stays legible on every scene.
        const [r, g, b] = colour.map((v) => {
            const c = v / 255;
            return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
        });
        const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
        header.classList.toggle("on-light", luminance > 0.18);
        header.classList.toggle("mid-tone", luminance > 0.11 && luminance < 0.42);
        header.style.setProperty("--nav-color", background);
    }

    const links = Array.from(document.querySelectorAll('#nav-links a[href^="#"]'));
    // Track the section entering the reading area, including the unlinked gallery.
    const sections = [...document.querySelectorAll("main section[id], #contact")];
    function markSection() {
        const threshold = Math.min(330, window.innerHeight * 0.4);
        const atEnd =
            window.scrollY + window.innerHeight >=
            document.documentElement.scrollHeight - 2;
        let current = "welcome";
        for (const section of sections) {
            if (section.getBoundingClientRect().top > threshold) break;
            current = section.id;
        }
        if (atEnd) current = "contact";
        paintHeader();
        if (current === document.body.dataset.section) return;
        document.body.dataset.section = current;
        for (const link of links) {
            if (link.hash === "#" + current)
                link.setAttribute("aria-current", "location");
            else link.removeAttribute("aria-current");
        }
    }
    window.addEventListener("scroll", markSection, { passive: true });
    window.addEventListener("resize", measureFades);
    // Opening the interest form, FAQ answers or the sponsor grid moves the edges.
    if ("ResizeObserver" in window) {
        const layout = new ResizeObserver(measureFades);
        layout.observe(document.querySelector("main"));
        layout.observe(header);
    }
    measureFades();
})();
