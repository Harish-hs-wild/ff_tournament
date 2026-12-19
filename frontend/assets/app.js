// ======================================================
// AVAILABLE FREE FIRE MAPS
// ======================================================

const maps = [
    "Bermuda",
    "Purgatory",
    "Kalahari",
    "Alpine",
    "Nexterra"
];


// ======================================================
// GENERATE DROPDOWN OPTIONS
// ======================================================

const opts = (values) => {

    return values.map(value => `

        <option value="${esc(value)}">
            ${esc(value)}
        </option>

    `).join("");

};


// ======================================================
// GENERATE INDIVIDUAL MATCH MAP DROPDOWN
// ======================================================

function mapField(matchNumber) {

    return `

        <label>

            Match ${matchNumber} map

            <select name="map" required>

                ${opts(maps)}

            </select>

        </label>

    `;

}


// ======================================================
// ROUND CONFIGURATION
// ======================================================

function roundEditor(remove = true) {

    const hours = Array.from(
        { length: 12 },
        (_, i) => i + 1
    );

    const minutes = Array.from(
        { length: 60 },
        (_, i) => String(i).padStart(2, "0")
    );

    return `

        <div class="round-editor">

            <div class="section-heading">

                <h3>
                    Round configuration
                </h3>

                ${
                    remove
                    ? `
                        <button
                            type="button"
                            class="btn danger"
                            data-remove-round
                        >
                            Remove
                        </button>
                    `
                    : ""
                }

            </div>


            <div class="fields">

                <!-- ROUND NAME -->

                <label>

                    Round name

                    <input
                        name="name"
                        type="text"
                        required
                        maxlength="100"
                        placeholder="Qualifiers"
                    >

                </label>


                <!-- MATCH DATE -->

                <label>

                    Match date

                    <input
                        name="date"
                        type="date"
                        required
                    >

                </label>


                <!-- START TIME -->

                <label>

                    Start time (IST)

                    <span class="time-fields">

                        <select
                            name="hour"
                            aria-label="Hour"
                        >

                            ${opts(hours)}

                        </select>


                        <select
                            name="minute"
                            aria-label="Minute"
                        >

                            ${opts(minutes)}

                        </select>


                        <select
                            name="period"
                            aria-label="AM or PM"
                        >

                            ${opts(["AM", "PM"])}

                        </select>

                    </span>

                </label>


                <!-- NUMBER OF MATCHES -->

                <label>

                    Number of matches

                    <input
                        name="count"
                        type="number"
                        min="1"
                        max="100"
                        value="1"
                        required
                    >

                </label>


                <!-- MATCH INTERVAL -->

                <label>

                    Interval (minutes)

                    <input
                        name="gap"
                        type="number"
                        min="1"
                        max="1440"
                        value="30"
                        required
                    >

                </label>

            </div>


            <!-- INDIVIDUAL MATCH MAP SELECTION -->

            <div class="fields match-maps">

                ${mapField(1)}

            </div>

        </div>

    `;

}


// ======================================================
// DYNAMIC MAP DROPDOWN GENERATION
// ======================================================

function syncMaps(editor) {

    if (!editor) {
        return;
    }


    // Get the number of matches

    const input = editor.querySelector(
        '[name="count"]'
    );


    // Get the map dropdown container

    const box = editor.querySelector(
        ".match-maps"
    );


    if (!input || !box) {
        return;
    }


    const count = input.valueAsNumber;


    // Validate match count

    if (

        !Number.isInteger(count) ||

        count < 1 ||

        count > 100

    ) {
        return;
    }


    // Generate additional dropdowns

    while (box.childElementCount < count) {

        const matchNumber = box.childElementCount + 1;

        box.insertAdjacentHTML(

            "beforeend",

            mapField(matchNumber)

        );

    }


    // Hide unused dropdowns
    // Preserve previously selected maps

    [...box.children].forEach((label, index) => {

        const shouldHide = index >= count;

        label.hidden = shouldHide;

        label.style.display = shouldHide
            ? "none"
            : "";

        const select = label.querySelector(
            "select"
        );

        select.disabled = shouldHide;

    });

}


// ======================================================
// DETECT NUMBER OF MATCHES CHANGES
// ======================================================

function onCount(event) {

    if (

        event.target.matches(
            '.round-editor input[name="count"]'
        )

    ) {

        const editor = event.target.closest(
            ".round-editor"
        );

        syncMaps(editor);

    }

}


// Update dropdowns while typing

document.addEventListener(

    "input",

    onCount,

    true

);


// Update dropdowns when changing values

document.addEventListener(

    "change",

    onCount,

    true

);


// ======================================================
// RESET MAP DROPDOWNS AFTER FORM RESET
// ======================================================

document.addEventListener("reset", event => {

    setTimeout(() => {

        event.target.querySelectorAll(
            ".round-editor"
        ).forEach(syncMaps);

        previewRounds();

    }, 0);

});


// ======================================================
// READ ROUND CONFIGURATION
// ======================================================

function readRound(el) {

    // Support Create Tournament, Add Round
    // and Add Match forms

    const editor = el.closest(
        ".round-editor"
    ) || el.querySelector(
        ".round-editor"
    );


    if (!editor) {

        throw new Error(
            "Round configuration not found."
        );

    }


    // Get input values

    const get = (key) => {

        return editor.querySelector(
            `[name="${key}"]`
        ).value;

    };


    // Read round details

    const name = get("name").trim();

    const date = get("date");

    const count = Number(
        get("count")
    );

    const gap = Number(
        get("gap")
    );

    const hour = Number(
        get("hour")
    );

    const minute = get("minute");

    const period = get("period");


    // ==================================================
    // VALIDATE ROUND NAME
    // ==================================================

    if (!name) {

        throw new Error(
            "Enter the round name."
        );

    }


    // ==================================================
    // VALIDATE MATCH DATE
    // ==================================================

    if (!date) {

        throw new Error(
            "Select the match date."
        );

    }


    // ==================================================
    // VALIDATE MATCH COUNT
    // ==================================================

    if (

        !Number.isInteger(count) ||

        count < 1 ||

        count > 100

    ) {

        throw new Error(
            "Number of matches must be between 1 and 100."
        );

    }


    // ==================================================
    // VALIDATE INTERVAL
    // ==================================================

    if (

        !Number.isInteger(gap) ||

        gap < 1 ||

        gap > 1440

    ) {

        throw new Error(
            "Interval must be between 1 and 1440 minutes."
        );

    }


    // ==================================================
    // CONVERT AM/PM TO 24-HOUR FORMAT
    // ==================================================

    const convertedHour = (hour % 12) + (

        period === "PM" ? 12 : 0

    );


    // ==================================================
    // CALCULATE STARTING TIME IN IST
    // ==================================================

    const start = Date.parse(

        `${date}T${String(convertedHour)
            .padStart(2, "0")}:${minute}:00+05:30`

    );


    if (!Number.isFinite(start)) {

        throw new Error(
            "Invalid match date or time."
        );

    }


    // ==================================================
    // SYNCHRONIZE MAP DROPDOWNS
    // ==================================================

    syncMaps(editor);


    // ==================================================
    // GET INDIVIDUAL MATCH MAPS
    // ==================================================

    const selectedMaps = editor.querySelectorAll(

        ".match-maps select:enabled"

    );


    if (selectedMaps.length !== count) {

        throw new Error(
            "Map selection count does not match "
            + "the number of matches."
        );

    }


    // ==================================================
    // GENERATE MATCHES
    // ==================================================

    const matches = [];


    for (let i = 0; i < count; i++) {

        // Get individual map

        const selectedMap = selectedMaps[i].value;


        if (!selectedMap) {

            throw new Error(

                `Select a map for Match ${i + 1}.`

            );

        }


        // Validate selected map

        if (!maps.includes(selectedMap)) {

            throw new Error(

                `Invalid map for Match ${i + 1}.`

            );

        }


        // Calculate match time

        const matchTime = new Date(

            start + (i * gap * 60000)

        );


        // Store match details

        matches.push({

            starts_at: matchTime.toISOString(),

            map: selectedMap

        });

    }


    // ==================================================
    // RETURN ROUND DATA TO FASTAPI
    // ==================================================

    return {

        name: name,

        matches: matches

    };

}


// ======================================================
// LIVE TOURNAMENT SCHEDULE PREVIEW
// ======================================================

function previewRounds() {

    const box = document.getElementById(
        "schedule-preview"
    );


    if (!box) {
        return;
    }


    const editors = document.querySelectorAll(

        "#round-editors .round-editor"

    );


    box.innerHTML = [...editors].map(

        (editor, roundIndex) => {

            let round;


            // Skip incomplete rounds

            try {

                round = readRound(editor);

            } catch {

                return "";

            }


            return `

                <section class="panel">

                    <div class="panel-head">

                        <div>

                            <span class="muted">

                                Round ${roundIndex + 1}

                            </span>

                            <h3>

                                ${esc(round.name)}

                            </h3>

                            <p>

                                ${round.matches.length}
                                matches

                            </p>

                        </div>

                    </div>


                    <div class="table-wrap">

                        <table>

                            <thead>

                                <tr>

                                    <th>
                                        Match
                                    </th>

                                    <th>
                                        Start (IST)
                                    </th>

                                    <th>
                                        Map
                                    </th>

                                </tr>

                            </thead>


                            <tbody>

                                ${round.matches.map(

                                    (match, index) => `

                                        <tr>

                                            <td>

                                                Match ${index + 1}

                                            </td>


                                            <td>

                                                ${esc(
                                                    when(
                                                        match.starts_at
                                                    )
                                                )}

                                            </td>


                                            <td>

                                                ${esc(match.map)}

                                            </td>

                                        </tr>

                                    `

                                ).join("")}

                            </tbody>

                        </table>

                    </div>

                </section>

            `;

        }

    ).join("");

}