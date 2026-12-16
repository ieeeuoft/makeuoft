// Match the follow-up questions required by ApplicationForm.clean().
const followUps = {
    pronouns: ["other"],
    gender: ["prefer-to-self-describe"],
    sexual_identity: ["different-identity"],
    dietary_restrictions: ["allergies", "other"],
    highest_formal_education: ["other"],
};
for (const [name, options] of Object.entries(followUps)) {
    const select = document.getElementById("id_" + name);
    const answer = document.getElementById("id_free_response_" + name);
    function update() {
        const visible = options.includes(select.value);
        answer.closest(".input-field").hidden = !visible;
        answer.required = visible;
        answer.disabled = !visible;
    }
    select.addEventListener("change", update);
    window.addEventListener("pageshow", update);
    update();
}
document.querySelectorAll("textarea").forEach((field) => {
    const limit = Number(field.dataset.maxWords || field.maxLength);
    const counter = document.createElement("span");
    counter.className = "helper-text";
    counter.id = field.id + "-counter";
    field.after(counter);
    field.setAttribute(
        "aria-describedby",
        [field.getAttribute("aria-describedby"), counter.id].filter(Boolean).join(" ")
    );
    function update() {
        const words = field.hasAttribute("data-max-words");
        const count = words
            ? field.value.trim().split(/\s+/).filter(Boolean).length
            : field.value.length;
        counter.textContent =
            count + " / " + limit + (words ? " words" : " characters");
        counter.classList.toggle("formError", count > limit);
        field.setCustomValidity(
            count > limit ? "Please use no more than " + limit + " words." : ""
        );
    }
    field.addEventListener("input", update);
    update();
});
