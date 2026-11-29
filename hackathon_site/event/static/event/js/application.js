$(document).ready(function () {
    $("textarea[data-max-words]").each(function () {
        const field = $(this);
        const limit = Number(field.attr("data-max-words"));
        const counter = $('<span class="helper-text" aria-live="polite"></span>');
        field.parent().append(counter);

        function updateCount() {
            const words = field.val().trim().split(/\s+/).filter(Boolean).length;
            counter.text(`${words} / ${limit} words`);
            counter.toggleClass("red-text", words > limit);
        }

        field.on("input", updateCount);
        updateCount();
    });
});
