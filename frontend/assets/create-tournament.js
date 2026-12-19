import { api, setCsrf } from "./api.js";


// ======================================================
// ELEMENTS
// ======================================================

const $ = selector => document.querySelector(selector);

const form = $("#create-form");

const rounds = $("#round-editors");

const preview = $("#schedule-preview");

const status = form.querySelector(".form-status");

const submit = form.querySelector('[type="submit"]');


// ======================================================
// AVAILABLE MAPS
// ======================================================

const maps = [
    "Bermuda",
    "Purgatory",
    "Kalahari",
    "Alpine",
    "Nexterra"
];


// ======================================================
// HELPER FUNCTIONS
// ======================================================

const options = values => {

    return values.map(value => `

        <option>${value}</option>

    `).join("");

};


const pad = number => {

    return String(number).padStart(2, "0");

};


const clock = new Intl.DateTimeFormat("en-IN", {

    timeZone: "Asia/Kolkata",

    dateStyle: "medium",

    timeStyle: "short",

    hour12: true

});


// ======================================================
// ADD ROUND
// ======================================================

function addRound() {

    const el = document.createElement("div");

    el.className = "round-editor";


    el.innerHTML = `

        <div class="section-heading">

            <h3>
                Round configuration
            </h3>

            <button
                type="button"
                class="btn danger"
            >
                Remove
            </button>

        </div>


        <div class="fields">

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


            <label>

                Match date

                <input
                    name="date"
                    type="date"
                    required
                >

            </label>


            <label>

                Start time (IST)

                <span class="time-fields">

                    <select
                        name="hour"
                        aria-label="Hour"
                    >

                        ${options(
                            Array.from(
                                { length: 12 },
                                (_, i) => i + 1
                            )
                        )}

                    </select>


                    <select
                        name="minute"
                        aria-label="Minute"
                    >

                        ${options(
                            Array.from(
                                { length: 60 },
                                (_, i) => pad(i)
                            )
                        )}

                    </select>


                    <select
                        name="period"
                        aria-label="AM or PM"
                    >

                        ${options(["AM", "PM"])}

                    </select>

                </span>

            </label>


            <label>

                Number of matches

                <input
                    name="count"
                    type="number"
                    min="1"
                    max="100"
                    required
                    value="1"
                >

            </label>


            <label>

                Interval (minutes)

                <input
                    name="gap"
                    type="number"
                    min="1"
                    max="1440"
                    required
                    value="30"
                >

            </label>

        </div>


        <div class="fields match-maps"></div>

    `;


    // Remove round

    el.querySelector("button").onclick = () => {

        if (rounds.children.length === 1) {

            status.textContent =
                "Keep at least one round.";

            return;

        }

        el.remove();

        update();

    };


    // Add round to page

    rounds.append(el);

    update();

}


// ======================================================
// DYNAMIC MAP GENERATION AND SCHEDULE PREVIEW
// ======================================================

function update() {

    if (token) {
        status.textContent = "";
    }

    preview.replaceChildren();


    for (const el of rounds.children) {

        const input = el.querySelector(
            '[name="count"]'
        );


        if (!input.validity.valid) {

            continue;

        }


        const count = input.valueAsNumber;


        const box = el.querySelector(
            ".match-maps"
        );


        // ==============================================
        // GENERATE MAP DROPDOWNS
        // ==============================================

        while (box.children.length < count) {

            const matchNumber =
                box.children.length + 1;


            box.insertAdjacentHTML(

                "beforeend",

                `

                <label>

                    Match ${matchNumber} map

                    <select name="map" required>

                        <option value="">
                            Select map
                        </option>

                        ${options(maps)}

                    </select>

                </label>

                `

            );

        }


        // ==============================================
        // PRESERVE PREVIOUS MAP SELECTIONS
        // ==============================================

        [...box.children].forEach(

            (label, index) => {

                label.style.display =
                    index < count ? "" : "none";

                label.querySelector(
                    "select"
                ).disabled = index >= count;

            }

        );


        // ==============================================
        // READ ROUND
        // ==============================================

        const round = readRound(el);


        if (!round) {

            continue;

        }


        // ==============================================
        // CREATE SCHEDULE PREVIEW
        // ==============================================

        const title = document.createElement(
            "h3"
        );

        title.textContent = round.name;


        const wrap = document.createElement(
            "div"
        );

        wrap.className = "table-wrap";


        wrap.innerHTML = `

            <table>

                <thead>

                    <tr>

                        <th>Match</th>

                        <th>Start (IST)</th>

                        <th>Map</th>

                    </tr>

                </thead>

                <tbody></tbody>

            </table>

        `;


        round.matches.forEach(

            (match, index) => {

                const row = wrap.querySelector(
                    "tbody"
                ).insertRow();


                row.insertCell().textContent =
                    "Match " + (index + 1);


                row.insertCell().textContent =
                    clock.format(
                        new Date(match.starts_at)
                    );


                row.insertCell().textContent =
                    match.map || "Select map";

            }

        );


        preview.append(title, wrap);

    }


    // Maximum 20 rounds

    $("#add-round").disabled =
        rounds.children.length >= 20;

}


// ======================================================
// READ ROUND DETAILS
// ======================================================

function readRound(el) {

    const get = key => {

        return el.querySelector(
            `[name="${key}"]`
        ).value;

    };


    // Get round name

    const name = get("name").trim();


    // Get match interval

    const gap = Number(
        get("gap")
    );


    // Convert 12-hour time to 24-hour time

    const hour = Number(get("hour")) % 12 + (

        get("period") === "PM" ? 12 : 0

    );


    // Convert IST to UTC

    const start = Date.parse(

        get("date") +

        "T" +

        pad(hour) +

        ":" +

        get("minute") +

        ":00+05:30"

    );


    // Validate round information

    if (

        !name ||

        !Number.isFinite(start) ||

        !Number.isInteger(gap) ||

        gap < 1 ||

        gap > 1440

    ) {

        return null;

    }


    // ==============================================
    // GET INDIVIDUAL MATCH MAPS
    // ==============================================

    const selectedMaps = el.querySelectorAll(

        ".match-maps select:enabled"

    );


    const matches = [...selectedMaps].map(

        (select, index) => {

            return {

                map: select.value,

                starts_at: new Date(

                    start +

                    index * gap * 60000

                ).toISOString()

            };

        }

    );


    return {

        name: name,

        matches: matches

    };

}


// ======================================================
// SIDEBAR
// ======================================================

const mobile = window.matchMedia(
    "(max-width:760px)"
);


function sidebar(open) {

    document.body.classList.toggle(

        "nav-open",

        mobile.matches && open

    );


    document.body.classList.toggle(

        "sidebar-hidden",

        !mobile.matches && !open

    );


    $("#overlay").hidden = !(

        mobile.matches && open

    );


    $("#sidebar").inert = !open;


    $("#toggle-sidebar").setAttribute(

        "aria-expanded",

        String(open)

    );

}


$("#toggle-sidebar").onclick = () => {

    sidebar($("#sidebar").inert);

};


$("#close-sidebar").onclick = () => {

    sidebar(false);

};


$("#overlay").onclick = () => {

    sidebar(false);

};


mobile.addEventListener("change", () => {

    sidebar(!mobile.matches);

});


document.addEventListener("keydown", event => {

    if (

        event.key === "Escape" &&

        mobile.matches

    ) {

        sidebar(false);

    }

});


sidebar(!mobile.matches);


// ======================================================
// INITIALIZE TOURNAMENT FORM
// ======================================================

let token = "";


submit.disabled = true;


// Dynamically update maps while typing

rounds.oninput = update;


// Update schedule after dropdown changes

rounds.onchange = update;


// Add another round

$("#add-round").onclick = addRound;


// Automatically create first round

addRound();


// ======================================================
// CHECK ADMIN SESSION
// ======================================================

async function session() {

    const me = await api("/auth/me");


    if (

        me.role !== "admin" ||

        !me.csrf_token

    ) {

        throw new Error(

            "Admin login required. Sign in again."

        );

    }


    $("#session-name").textContent =

        me.full_name || me.name;


    token = me.csrf_token;


    setCsrf(token);


    submit.disabled = false;

}


session().catch(error => {

    status.textContent = error.message;

});


// ======================================================
// LOGOUT
// ======================================================

$("#logout").onclick = async () => {

    try {

        await api("/auth/logout", {

            method: "POST"

        });


        location.replace("/login");

    } catch (error) {

        status.textContent = error.message;

    }

};


// ======================================================
// CREATE TOURNAMENT
// ======================================================

form.onsubmit = async event => {

    event.preventDefault();


    // Check authentication and validation

    if (

        !token ||

        submit.disabled ||

        !form.reportValidity()

    ) {

        return;

    }


    update();


    const data = new FormData(form);


    // Collect all rounds

    const schedule = [...rounds.children].map(

        readRound

    );


    // ==============================================
    // VALIDATE MAPS AND ROUNDS
    // ==============================================

    if (

        schedule.some(round =>

            !round ||

            !round.matches.length ||

            round.matches.some(match =>

                !match.map

            )

        )

    ) {

        status.textContent =

            "Complete all round details and map selections.";

        return;

    }


    // ==============================================
    // VALIDATE MATCH TIMES
    // ==============================================

    let last = Date.now();


    for (const round of schedule) {

        for (const match of round.matches) {

            const time = Date.parse(
                match.starts_at
            );


            if (time <= last) {

                status.textContent =

                    "Schedule future matches in chronological order across all rounds.";

                return;

            }


            last = time;

        }

    }


    // Prevent double submission

    submit.disabled = true;


    status.textContent =

        "Creating tournament…";


    try {

        // ==========================================
        // SEND DATA TO FASTAPI
        // ==========================================

        const result = await api(

            "/tournaments",

            {

                method: "POST",

                body: {

                    name: data.get(
                        "tournament_name"
                    ).trim(),

                    type: data.get(
                        "type"
                    ),

                    capacity: Number(
                        data.get("capacity")
                    ),

                    registration_status: data.get(
                        "registration_status"
                    ),

                    rules: data.get(
                        "rules"
                    ).trim(),

                    rounds: schedule

                }

            }

        );


        // Check response

        if (!result?.id) {

            throw new Error(

                "Check the tournament list before retrying."

            );

        }


        // ==========================================
        // REDIRECT TO ROUNDS PAGE
        // ==========================================

        location.href =

            "/admin-rounds.html?tournament=" +

            encodeURIComponent(result.id);


    } catch (error) {

        status.textContent = error.message;


        submit.disabled = false;

    }

};