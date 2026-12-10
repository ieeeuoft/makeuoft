// Change navbar color on scroll
$(document).scroll(function () {
    let $nav = $(".navbar");
    $nav.toggleClass("scrolled", $(this).scrollTop() > $nav.height());
});

// Pick a readable font colour (dark or light) for a given hex background, so the
// text colour is always derived from the section's actual background. This
// replaces a hard-coded per-index colour list, which silently desynced whenever
// a section was added/removed/reordered (e.g. leaving white text on a white panel).
function contrastFontColor(hex) {
    let c = (hex || "").replace("#", "");
    if (c.length === 3) {
        c = c.replace(/(.)/g, "$1$1"); // expand shorthand e.g. "fff" -> "ffffff"
    }
    if (c.length !== 6) {
        return "#333";
    }
    const r = parseInt(c.substr(0, 2), 16);
    const g = parseInt(c.substr(2, 2), 16);
    const b = parseInt(c.substr(4, 2), 16);
    // Perceived luminance (ITU-R BT.601); bright backgrounds get dark text.
    const luminance = 0.299 * r + 0.587 * g + 0.114 * b;
    return luminance > 150 ? "#333" : "#FFF";
}

// Background color changing
$(window)
    .scroll(function () {
        let $window = $(window),
            $wrapper = $(".wrapper"),
            $colorScrollPanel = $(".colorScroll");

        // Change 40% earlier than scroll position so colour is there when you arrive.
        let scroll = $window.scrollTop() + $window.height() * 0.4;
        if ($window.scrollTop() < 300) {
            $wrapper.css("background-color", "#fff");
        }
        $colorScrollPanel.each(function () {
            let $this = $(this);

            if (
                $this.position().top <= scroll &&
                $this.position().top + $this.height() > scroll
            ) {
                let bg = $this.attr("data-background-color");
                $wrapper.css("background-color", bg);
                $colorScrollPanel.css("color", contrastFontColor(bg));
            }
        });
    })
    .scroll();

$(document).ready(function () {
    // Materialize stuff
    $(".carousel").carousel({ dist: 0, padding: 600 });
    setInterval(function () {
        $(".carousel").carousel("next");
    }, 3000);

    $(".scrollspy").scrollSpy();
    $(".collapsible").collapsible({ accordion: false });

    // Countdown stuff
    // No countdown until the application opening date has been announced
    if (registrationOpenDate === null) {
        removeCountdown();
        return;
    }

    if (updateCountdown()) {
        // Refresh every second so the countdown stays accurate, and so it moves on
        // to the next milestone (or disappears) as soon as one passes
        const countdownInterval = setInterval(function () {
            if (!updateCountdown()) {
                clearInterval(countdownInterval);
            }
        }, 1000);
    }
});

// The next milestone to count down to, or null once the event has started. Like
// the server, applications are open from the opening date (inclusive) until the
// closing date (exclusive).
function getCountdownTarget(now) {
    if (now < registrationOpenDate) {
        return { date: registrationOpenDate, title: "Applications Open In" };
    }
    if (now < registrationCloseDate) {
        return { date: registrationCloseDate, title: "Applications Close In" };
    }
    if (now < eventStartDate) {
        return { date: eventStartDate, title: "Event Starts In" };
    }
    return null;
}

function removeCountdown() {
    $("#countdown").remove();
    $("#aboutText").removeClass("l7");
}

// Show the countdown for the current time. Returns false (after removing the
// countdown) once there is nothing left to count down to.
function updateCountdown() {
    const now = new Date();
    const target = getCountdownTarget(now);

    if (target === null) {
        removeCountdown();
        return false;
    }

    $("#countdownTitle").text(target.title);
    setCounter(target.date - now);
    return true;
}

// Show the time left (a positive number of milliseconds) in days, or in hours or
// minutes once it gets close
function setCounter(distance) {
    const days = Math.floor(distance / (1000 * 60 * 60 * 24));
    const hours = Math.floor(distance / (1000 * 60 * 60));
    let value;
    let unit;

    if (hours < 1) {
        // Show "1 Minute" rather than "0 Minutes" in the last minute, as the
        // milestone has not passed yet
        value = Math.max(1, Math.floor(distance / (1000 * 60)));
        unit = value === 1 ? "Minute" : "Minutes";
    } else if (days < 2) {
        value = hours;
        unit = hours === 1 ? "Hour" : "Hours";
    } else {
        value = days;
        unit = "Days";
    }

    // Only show the hundreds digit when it is needed
    const $hundreds = $("#day1").parent();
    $hundreds.toggle(value > 99);
    $("#day1").text(Math.floor(value / 100) % 10);
    $("#day2").text(Math.floor(value / 10) % 10);
    $("#day3").text(value % 10);
    $("#countdownUnit").text(unit);
}
