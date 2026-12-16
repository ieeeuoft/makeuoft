// Search-as-you-type for the school field. Suggests schools from MLH's verified
// list (MLH reports participants by these names), shows the best matches in a
// short scrollable list, and still accepts any school typed in full.
(() => {
    const input = document.querySelector("input[data-school-search]");
    if (!input) return;

    const SOURCE =
        "https://raw.githubusercontent.com/MLH/mlh-policies/master/schools.csv";
    const MIN_QUERY = 2;
    const MAX_RESULTS = 50;
    // Short names people type, matched first. Each maps to the start of the
    // school's name as it is on MLH's list (lower case).
    const NICKNAMES = {
        uoft: "university of toronto",
        utsg: "university of toronto",
        utsc: "university of toronto scarborough",
        utm: "university of toronto mississauga",
        tmu: "toronto metropolitan university",
        uw: "university of waterloo",
        uwaterloo: "university of waterloo",
        uwo: "western university",
        mac: "mcmaster university",
        uottawa: "university of ottawa",
        yorku: "york university",
        ubc: "the university of british columbia",
        mit: "massachusetts institute of technology",
    };
    // Where most applicants study: listed first among equally good matches, so
    // "toronto" puts UofT and TMU above other schools with Toronto in the name
    const LOCAL = new Set([
        "university of toronto",
        "university of toronto scarborough",
        "university of toronto mississauga",
        "toronto metropolitan university",
        "york university",
        "ocad university",
        "ontario tech university",
        "university of waterloo",
        "wilfrid laurier university",
        "mcmaster university",
        "queen's university",
        "western university",
        "university of guelph",
        "university of ottawa",
        "carleton university",
        "humber college",
        "seneca polytechnic",
        "george brown college",
        "centennial college",
    ]);
    // Small words left out of initials, so "MIT" finds Massachusetts Institute of Technology
    const SMALL_WORDS = new Set(["of", "the", "and", "at", "de", "la", "&", "-"]);

    // Lower case without accents, so "montreal" finds "Montréal"
    const fold = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

    // Built once, on first use
    let schools = null;
    let loading = null;

    function load() {
        if (!loading) {
            loading = fetch(SOURCE)
                .then((response) => (response.ok ? response.text() : ""))
                .then((text) => {
                    const names = new Set();
                    // The first line describes the list
                    for (const line of text.split("\n").slice(1)) {
                        const name = line
                            .trim()
                            .replace(/^"|"$/g, "")
                            .replace(/""/g, '"');
                        if (name) names.add(name);
                    }
                    schools = [...names].map((name) => {
                        const key = fold(name);
                        const words = key.split(/[\s,–-]+/).filter(Boolean);
                        return {
                            name,
                            key,
                            words,
                            initials: words
                                .filter((word) => !SMALL_WORDS.has(word))
                                .map((word) => word[0])
                                .join(""),
                        };
                    });
                })
                .catch(() => {
                    // Typing the school in full always works, including offline
                    schools = [];
                });
        }
        return loading;
    }

    // Lower is better; null means no match
    function score(school, query, terms) {
        const { key, words, initials } = school;
        if (NICKNAMES[query] && key.startsWith(NICKNAMES[query])) return -1;
        if (key.startsWith(query)) return 0;
        if (initials === query.replace(/\s/g, "")) return 1;
        if (key.includes(" " + query)) return 2;
        if (terms.every((term) => words.some((word) => word.startsWith(term))))
            return 3;
        if (terms.every((term) => key.includes(term))) return 4;
        return null;
    }

    function search(value) {
        const query = fold(value).trim().replace(/\s+/g, " ");
        if (query.length < MIN_QUERY) return null;
        const terms = query.split(" ");
        const matches = [];
        for (const school of schools) {
            let rank = score(school, query, terms);
            if (rank === null) continue;
            // A local school matching every typed word goes to the top, so
            // "toronto" lists UofT and TMU before other schools named Toronto
            if (rank <= 3 && LOCAL.has(school.key)) rank = Math.min(rank, 0);
            matches.push({ school, rank });
        }
        matches.sort(
            (a, b) =>
                a.rank - b.rank ||
                LOCAL.has(b.school.key) - LOCAL.has(a.school.key) ||
                a.school.name.length - b.school.name.length ||
                a.school.name.localeCompare(b.school.name)
        );
        return { query, terms, matches };
    }

    // The combobox: the input stays a plain text field that's submitted as typed
    const wrapper = document.createElement("div");
    wrapper.className = "school-search";
    input.before(wrapper);
    wrapper.append(input);

    const popup = document.createElement("div");
    popup.className = "school-search-popup";
    popup.hidden = true;
    const list = document.createElement("ul");
    list.id = input.id + "-options";
    list.setAttribute("role", "listbox");
    list.setAttribute("aria-label", "Schools");
    const note = document.createElement("p");
    note.className = "school-search-note";
    popup.append(list, note);
    wrapper.append(popup);

    const status = document.createElement("span");
    status.className = "sr-only";
    status.setAttribute("aria-live", "polite");
    wrapper.append(status);

    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-controls", list.id);
    input.setAttribute("aria-expanded", "false");
    // The browser's own autofill list would cover this one
    input.setAttribute("autocomplete", "off");

    let options = [];
    let active = -1;
    let waiting = false;

    function open() {
        popup.hidden = false;
        input.setAttribute("aria-expanded", "true");
    }

    function close() {
        popup.hidden = true;
        input.setAttribute("aria-expanded", "false");
        input.removeAttribute("aria-activedescendant");
        list.replaceChildren();
        options = [];
        active = -1;
    }

    function setActive(index, scroll = true) {
        if (options[active]) options[active].setAttribute("aria-selected", "false");
        active = index;
        const option = options[active];
        if (option) {
            option.setAttribute("aria-selected", "true");
            input.setAttribute("aria-activedescendant", option.id);
            if (scroll) option.scrollIntoView({ block: "nearest" });
        } else {
            input.removeAttribute("aria-activedescendant");
        }
    }

    // The school's name, with the typed words in bold
    function label(name, terms) {
        const key = fold(name);
        const fragment = document.createDocumentFragment();
        // Folding can change the length of unusual names; don't bold those
        if (key.length !== name.length) {
            fragment.append(name);
            return fragment;
        }
        const bold = new Array(name.length).fill(false);
        for (const term of terms) {
            const at = key.indexOf(term);
            if (at >= 0) bold.fill(true, at, at + term.length);
        }
        let start = 0;
        for (let i = 1; i <= name.length; i++) {
            if (i === name.length || bold[i] !== bold[start]) {
                const text = name.slice(start, i);
                if (bold[start]) {
                    const mark = document.createElement("mark");
                    mark.textContent = text;
                    fragment.append(mark);
                } else {
                    fragment.append(text);
                }
                start = i;
            }
        }
        return fragment;
    }

    function render() {
        // The list finished loading after the applicant moved on
        if (document.activeElement !== input) {
            close();
            return;
        }
        if (!schools) {
            if (fold(input.value).trim().length >= MIN_QUERY) {
                list.replaceChildren();
                options = [];
                note.textContent = "Loading schools…";
                open();
            }
            if (!waiting) {
                waiting = true;
                load().then(render);
            }
            return;
        }
        const result = search(input.value);
        if (!result || !schools.length) {
            close();
            return;
        }
        const { terms, matches } = result;
        options = matches.slice(0, MAX_RESULTS).map(({ school }, index) => {
            const option = document.createElement("li");
            option.id = `${list.id}-${index}`;
            option.setAttribute("role", "option");
            option.setAttribute("aria-selected", "false");
            option.dataset.value = school.name;
            option.append(label(school.name, terms));
            return option;
        });
        list.replaceChildren(...options);
        list.scrollTop = 0;
        active = -1;
        input.removeAttribute("aria-activedescendant");

        if (!matches.length) {
            note.textContent =
                "No matching schools. You can type your school’s full name instead.";
        } else if (matches.length > MAX_RESULTS) {
            note.textContent = `Showing ${MAX_RESULTS} of ${matches.length.toLocaleString()} schools. Keep typing to narrow it down.`;
        } else {
            note.textContent = "Not listed? Type your school’s full name.";
        }
        status.textContent = matches.length
            ? `${matches.length.toLocaleString()} schools found`
            : "No matching schools";
        open();
    }

    function choose(option) {
        input.value = option.dataset.value;
        close();
        input.dispatchEvent(new Event("change", { bubbles: true }));
    }

    let timer = null;
    input.addEventListener("input", () => {
        clearTimeout(timer);
        timer = setTimeout(() => {
            timer = null;
            render();
        }, 60);
    });
    input.addEventListener("focus", () => load(), { once: true });
    input.addEventListener("blur", close);

    input.addEventListener("keydown", (event) => {
        // Act on what's typed now, not on results from a moment ago
        if (timer !== null && ["ArrowDown", "ArrowUp", "Enter"].includes(event.key)) {
            clearTimeout(timer);
            timer = null;
            render();
        }
        const isOpen = !popup.hidden;
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            if (!isOpen) {
                render();
                return;
            }
            if (!options.length) return;
            const step = event.key === "ArrowDown" ? 1 : -1;
            const next = active + step;
            setActive(next < 0 ? options.length - 1 : next % options.length);
        } else if (event.key === "Enter" && isOpen) {
            // Pick the highlighted school instead of submitting the form
            event.preventDefault();
            if (options[active]) choose(options[active]);
            else close();
        } else if (event.key === "Escape" && isOpen) {
            event.preventDefault();
            close();
        } else if (event.key === "Tab") {
            close();
        }
    });

    // Keep focus in the input while using the list (including its scrollbar), so
    // it doesn't close before a click lands. Scrolling it by touch is still fine.
    popup.addEventListener("mousedown", (event) => event.preventDefault());
    list.addEventListener("click", (event) => {
        const option = event.target.closest('[role="option"]');
        if (option) choose(option);
    });
    list.addEventListener("mousemove", (event) => {
        const option = event.target.closest('[role="option"]');
        const index = options.indexOf(option);
        if (index >= 0 && index !== active) setActive(index, false);
    });
})();
